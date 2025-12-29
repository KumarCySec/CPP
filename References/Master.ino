#include <esp_now.h>
#include <WiFi.h>
#include <Preferences.h>

#define MAX_RETRIES 4
#define MSG_LEN 240
#define DATA_TIMEOUT 500 // ms

Preferences prefs; // Flash storage

bool requestEnabled = false;

typedef struct struct_message {
  char payload[MSG_LEN];
} struct_message;

struct_message outgoing_msg;
struct_message incoming_msg;
volatile bool data_ready = false;

std::vector<std::array<uint8_t, 6>> slaveList;

// ================= CHECKSUM =================
uint8_t calculateChecksum(const char* data) {
  uint8_t checksum = 0;
  while (*data) checksum += *data++;
  return checksum;
}

// ================= CALLBACK =================
void OnDataRecv(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
  if (len == sizeof(struct_message)) {
    memcpy(&incoming_msg, data, sizeof(incoming_msg));
    data_ready = true;
  }
}

// ================= MAC STORAGE HELPERS =================
String macToString(const uint8_t *mac) {
  char buf[18];
  sprintf(buf, "%02X:%02X:%02X:%02X:%02X:%02X",
          mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  return String(buf);
}

bool parseMAC(const String &macStr, uint8_t *mac) {
  int values[6];
  if (sscanf(macStr.c_str(), "%x:%x:%x:%x:%x:%x",
             &values[0], &values[1], &values[2],
             &values[3], &values[4], &values[5]) == 6) {
    for (int i = 0; i < 6; ++i) mac[i] = (uint8_t)values[i];
    return true;
  }
  return false;
}

void saveMACsToFlash() {
  String macs = "";
  for (size_t i = 0; i < slaveList.size(); i++) {
    macs += macToString(slaveList[i].data());
    if (i < slaveList.size() - 1) macs += ",";
  }
  prefs.putString("mac_list", macs);
}

void loadMACsFromFlash() {
  slaveList.clear();
  String macs = prefs.getString("mac_list", "");
  if (macs.length() == 0) return;

  int start = 0;
  while (true) {
    int comma = macs.indexOf(',', start);
    String macStr = (comma == -1) ? macs.substring(start) : macs.substring(start, comma);
    macStr.trim();
    if (macStr.length() > 0) {
      uint8_t mac[6];
      if (parseMAC(macStr, mac)) {
        slaveList.push_back({mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]});
      }
    }
    if (comma == -1) break;
    start = comma + 1;
  }
}

void addPeer(const uint8_t *mac) {
  esp_now_peer_info_t peerInfo = {};
  memcpy(peerInfo.peer_addr, mac, 6);
  peerInfo.channel = 0;
  peerInfo.encrypt = false;
  esp_now_add_peer(&peerInfo);
}

void rebuildPeerList() {
  esp_now_del_peer(nullptr); // remove all peers
  for (auto &mac : slaveList) addPeer(mac.data());
}

// ================= REQUEST & VERIFY =================
bool requestAndVerify(uint8_t *slave_mac) {
  int attempts = 0;

  while (attempts < MAX_RETRIES) {
    memset(&incoming_msg, 0, sizeof(incoming_msg));
    data_ready = false;

    strcpy(outgoing_msg.payload, "REQ");
    esp_now_send(slave_mac, (uint8_t*)&outgoing_msg, sizeof(outgoing_msg));

    unsigned long t0 = millis();
    while (!data_ready && millis() - t0 < DATA_TIMEOUT);

    if (!data_ready) {
      attempts++;
      continue;
    }

    if (strcmp(incoming_msg.payload, "NEXT") == 0) {
      Serial.println("No new data from slave");
      return true;
    }

    char received_batch[MSG_LEN];
    strcpy(received_batch, incoming_msg.payload);

    char* data_part = strtok(received_batch, "|");
    char* checksum_part = strtok(NULL, "|");

    if (data_part && checksum_part) {
      uint8_t received_checksum = atoi(checksum_part);
      uint8_t calculated_checksum = calculateChecksum(data_part);

      if (received_checksum == calculated_checksum) {
        strcpy(outgoing_msg.payload, "ACK");
        esp_now_send(slave_mac, (uint8_t*)&outgoing_msg, sizeof(outgoing_msg));

        char* single_message = strtok(data_part, ";");
        while (single_message != NULL) {
          String final_data = String(single_message);
          if (!final_data.endsWith("#")) final_data += "#";
          Serial.println(final_data);
          single_message = strtok(NULL, ";");
        }
        return true;
      }
    }

    strcpy(outgoing_msg.payload, "NACK");
    esp_now_send(slave_mac, (uint8_t*)&outgoing_msg, sizeof(outgoing_msg));
    attempts++;
    delay(50);
  }

  Serial.println("Failed to get valid data after retries");
  return false;
}

// ================= COMMAND HANDLER =================
String cmdBuffer = "";

void handleCommand(String cmd) {
  cmd.trim();

  if (cmd == "START") {
    requestEnabled = true;
    Serial.println("Master: START received");
    return;
  }
  if (cmd == "STOP") {
    requestEnabled = false;
    Serial.println("Master: STOP received");
    return;
  }

  if (cmd.startsWith("ADD_MAC")) {
    String macStr = cmd.substring(7);
    macStr.trim();

    uint8_t mac[6];
    if (parseMAC(macStr, mac)) {
      bool exists = false;
      for (auto &m : slaveList)
        if (memcmp(m.data(), mac, 6) == 0) exists = true;

      if (!exists) {
        slaveList.push_back({mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]});
        addPeer(mac);
        saveMACsToFlash();
        Serial.println("MAC Added and Saved: " + macStr);
      } else {
        Serial.println("MAC already exists: " + macStr);
      }
    }
    return;
  }

  if (cmd.startsWith("DEL_MAC")) {
    String macStr = cmd.substring(7);
    macStr.trim();

    uint8_t mac[6];
    if (parseMAC(macStr, mac)) {
      for (auto it = slaveList.begin(); it != slaveList.end(); ++it) {
        if (memcmp(it->data(), mac, 6) == 0) {
          esp_now_del_peer(mac);
          slaveList.erase(it);
          saveMACsToFlash();
          Serial.println("MAC Deleted and Flash Updated: " + macStr);
          return;
        }
      }
      Serial.println("MAC not found: " + macStr);
    }
    return;
  }
}

// ================= SETUP =================
void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed!");
    return;
  }

  esp_now_register_recv_cb(OnDataRecv);

  prefs.begin("macstore", false);
  loadMACsFromFlash();
  rebuildPeerList();

  Serial.println("Master ready. Loaded MACs:");
  for (auto &mac : slaveList)
    Serial.println(macToString(mac.data()));

  Serial.println("Waiting for GUI commands...");
}

// ================= LOOP =================
void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      handleCommand(cmdBuffer);
      cmdBuffer = "";
    } else {
      cmdBuffer += c;
    }
  }

  if (requestEnabled) {
    for (auto &mac : slaveList) {
      requestAndVerify(mac.data());
      delay(50);
    }
  }
}
