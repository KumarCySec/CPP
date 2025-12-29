import threading
import time
import queue
import serial
import random
from ...core.parser import parse_packet

class SerialManagerFlet:
    """
    Thread-based Serial Manager for Flet (No Qt dependency).
    Mimics the interface of the original SerialManager.
    """
    def __init__(self, port=None, baud=115200, simulate=False):
        self.port = port
        self.baud = baud
        self.simulate = simulate
        self.running = False
        self.thread = None
        self.cmd_queue = queue.Queue()
        
        # Callbacks (Observers)
        self.on_packet_received = [] # List[Callable[[Packet], None]]
        self.on_status_changed = []  # List[Callable[[str], None]]

    def add_packet_listener(self, callback):
        self.on_packet_received.append(callback)

    def add_status_listener(self, callback):
        self.on_status_changed.append(callback)

    def _emit_packet(self, packet):
        for cb in self.on_packet_received:
            try:
                cb(packet)
            except Exception as e:
                print(f"Callback Error: {e}")

    def _emit_status(self, status):
        for cb in self.on_status_changed:
            try:
                cb(status)
            except Exception as e:
                print(f"Status Callback Error: {e}")

    def set_port(self, port_name):
        self.port = port_name

    def start(self):
        if self.thread and self.thread.is_alive():
            return
            
        self.running = True
        self.thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=1.0)

    def send_command(self, cmd):
        self.cmd_queue.put(cmd)

    def _worker_loop(self):
        self._emit_status("Connecting..." if not self.simulate else "Starting Simulation...")
        
        while self.running:
            if self.simulate:
                self._run_simulation_step()
            else:
                self._run_serial_step()
        
        self._emit_status("Stopped")

    def _run_simulation_step(self):
        # Process commands
        while not self.cmd_queue.empty():
            cmd = self.cmd_queue.get()
            # print(f"SIM: Sent {cmd}")
            
        time.sleep(0.5) # 2Hz
        
        try:
            # Generate Random Packet (Logic copied from original SerialWorker)
            now = time.localtime()
            hh, mm, ss = f"{now.tm_hour:02d}", f"{now.tm_min:02d}", f"{now.tm_sec:02d}"
            day, mon, yr = f"{now.tm_mday:02d}", f"{now.tm_mon:02d}", f"{now.tm_year % 100:02d}"
            date_str = f"{day}{mon}{yr}"
            
            air_gauge = "001"
            channel = "01"
            offset = "00"
            
            draw_float = 10.0
            draw_str = f"{int(draw_float):03d}{int((draw_float % 1)*10000):04d}"
            
            val = random.gauss(10.0, 0.05)
            meas_str = f"{int(val):03d}{int((val % 1)*10000):04d}"
            
            if 9.90 <= val <= 10.10: stat = "A"
            elif val > 10.15: stat = "C"
            else: stat = "B"
            
            comp_id = "TESTPART01"
            op_id = "001"
            mach_id = "01"
            
            # Construct
            pkt = [' '] * 55
            pkt[0] = '*'
            pkt[1:3] = list(hh)
            pkt[3:5] = list(mm)
            pkt[5:7] = list(ss)
            pkt[7] = '_'
            pkt[8:14] = list(date_str)
            pkt[14:17] = list(air_gauge)
            pkt[17:19] = list(channel)
            pkt[19:21] = list(offset)
            pkt[21] = '_'
            pkt[22:29] = list(draw_str)
            pkt[29:31] = ['_','_']
            pkt[31:38] = list(meas_str)
            pkt[38] = stat
            pkt[39:49] = list(comp_id.ljust(10))
            pkt[49:52] = list(op_id)
            pkt[52:54] = list(mach_id)
            pkt[54] = '#'
            
            packet_str = "".join(pkt)
            parsed = parse_packet(packet_str)
            if parsed:
                self._emit_packet(parsed)
                
        except Exception as e:
            print(f"Sim Error: {e}")

    def _run_serial_step(self):
        try:
            ser = serial.Serial(self.port, self.baud, timeout=0.1)
            self._emit_status(f"Connected to {self.port}")
            time.sleep(2.0)
            ser.write(b"START\n")
            
            buffer = ""
            while self.running:
                while not self.cmd_queue.empty():
                    cmd = self.cmd_queue.get()
                    if cmd:
                        ser.write(f"{cmd}\n".encode('utf-8'))
                
                if ser.in_waiting:
                    chunk = ser.read(ser.in_waiting).decode('ascii', errors='ignore')
                    buffer += chunk
                    
                    while '*' in buffer and '#' in buffer:
                        start = buffer.find('*')
                        end = buffer.find('#', start)
                        if end != -1:
                            pkt_str = buffer[start:end+1]
                            buffer = buffer[end+1:]
                            parsed = parse_packet(pkt_str)
                            if parsed:
                                self._emit_packet(parsed)
                        else:
                            break
                time.sleep(0.01)
                
            ser.write(b"STOP\n")
            ser.close()
            
        except serial.SerialException as e:
            self._emit_status(f"Error: {e}")
            time.sleep(2)
        except Exception as e:
            print(f"Serial Error: {e}")
            self._emit_status(f"Error: {e}")
            time.sleep(1)

