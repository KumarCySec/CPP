#include <esp_now.h>
#include <WiFi.h>
#include <HardwareSerial.h>

#define QUEUE_SIZE 1000
#define MSG_LEN 80    // Original message size
#define BATCH_MSG_LEN 240 // Max payload for batching
#define MAX_BATCH_SIZE 4

HardwareSerial mySerial(2);


typedef struct struct_message {
  char payload[BATCH_MSG_LEN];
} struct_message;

struct_message incoming_msg;
struct_message outgoing_msg;

char dataQueue[QUEUE_SIZE][MSG_LEN];
int head = 0;
int tail = 0;

int last_batch_size = 0; // Remembers how many messages were in the last sent batch

// ================= CHECKSUM =================
uint8_t calculateChecksum(const char* data) {
  uint8_t checksum = 0;
  while (*data) {
    checksum += *data++;
  }
  return checksum;
}

// ---------------- Queue Management ----------------
void enqueueData(const char *msg) {
  int nextTail = (tail + 1) % QUEUE_SIZE;
  if (nextTail == head) { return; }
  strncpy(dataQueue[tail], msg, MSG_LEN-1);
  dataQueue[tail][MSG_LEN-1] = '\0';
  tail = nextTail;
}

int itemsInQueue() { return (tail - head + QUEUE_SIZE) % QUEUE_SIZE; }

void popData(int count) {
  for (int i = 0; i < count && itemsInQueue() > 0; ++i) {
    head = (head + 1) % QUEUE_SIZE;
  }
}

// ---------------- Send Batch with Checksum ----------------
void sendBatchWithChecksum(const uint8_t *dest_mac) {
  int num_to_send = itemsInQueue();
  if (num_to_send == 0) {
    strcpy(outgoing_msg.payload, "NEXT");
    esp_now_send((uint8_t*)dest_mac, (uint8_t*)&outgoing_msg, sizeof(outgoing_msg));
    return;
  }

  if (num_to_send > MAX_BATCH_SIZE) {
    num_to_send = MAX_BATCH_SIZE;
  }
  
  last_batch_size = num_to_send; // Remember for ACK
  
  char batch_buffer[BATCH_MSG_LEN] = "";
  int current_pos = 0;
  int temp_head = head;

  for (int i = 0; i < num_to_send; ++i) {
    strcat(batch_buffer, dataQueue[temp_head]);
    if (i < num_to_send - 1) {
      strcat(batch_buffer, ";"); // Use semicolon as a delimiter
    }
    temp_head = (temp_head + 1) % QUEUE_SIZE;
  }

  uint8_t checksum = calculateChecksum(batch_buffer);
  snprintf(outgoing_msg.payload, BATCH_MSG_LEN, "%s|%u", batch_buffer, checksum);
    
  esp_now_send((uint8_t*)dest_mac, (uint8_t*)&outgoing_msg, sizeof(outgoing_msg));
}

bool ensurePeerExists(const uint8_t *mac) {
  if (esp_now_is_peer_exist(mac)) {
    return true;
  }

  esp_now_peer_info_t peerInfo = {};
  memcpy(peerInfo.peer_addr, mac, 6);
  peerInfo.channel = 0;
  peerInfo.encrypt = false;

  return (esp_now_add_peer(&peerInfo) == ESP_OK);
}

// ---------------- OnDataRecv ----------------
void OnDataRecv(const esp_now_recv_info_t *recv_info, const uint8_t *data, int len) {
  if (len != sizeof(struct_message)) return;
  memcpy(&incoming_msg, data, sizeof(incoming_msg));

  if (strcmp(incoming_msg.payload, "REQ") == 0) {
    // Dynamically allow whoever sent REQ
    if (ensurePeerExists(recv_info->src_addr)) {
      sendBatchWithChecksum(recv_info->src_addr);
    }
    return;
  }

  
  if (strcmp(incoming_msg.payload, "ACK") == 0) {
    popData(last_batch_size); // Remove the confirmed messages from queue
    last_batch_size = 0;      // Reset for next batch
    return;
  }
  
  if (strcmp(incoming_msg.payload, "NACK") == 0) {
    // Do nothing, the master will send REQ again to retry the same batch
    return;
  }
}

// ---------------- Setup ----------------
void setup() {
  Serial.begin(115200);
  mySerial.begin(9600, SERIAL_8N1, 16, 17);
  Serial.println("ESP32 Slave (Batch Mode) ready...");
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  if (esp_now_init() != ESP_OK) {
    while (true);
  }
  esp_now_register_recv_cb(OnDataRecv);

}

// ---------------- Loop ----------------
void loop() {
  if (mySerial.available()) {
    String msg = mySerial.readStringUntil('\n');
    msg.trim();
    if (msg.length() > 0 && msg.length() < MSG_LEN) {
      enqueueData(msg.c_str());
    }
  }
}
