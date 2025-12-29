import time
import random
import serial
import queue
from PySide6.QtCore import QObject, Signal, QThread, QMutex, QWaitCondition
from .parser import parse_packet, Packet

class SerialWorker(QObject):
    """
    Worker class to handle continuous serial reading or simulation.
    Runs in a separate QThread.
    """
    packet_received = Signal(object) # Emits Packet object
    status_changed = Signal(str)     # Connected/Disconnected/Error

    def __init__(self, port=None, baudrate=115200, simulate=False):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.simulate = simulate
        self.running = False
        self._mutex = QMutex()
        self.cmd_queue = queue.Queue() # Thread-safe queue for outgoing commands
        
    def start_worker(self):
        if not self.simulate and not self.port:
             self.status_changed.emit("Error: No Serial Port Set")
             return

        self.running = True
        self.status_changed.emit("Connecting..." if not self.simulate else "Starting Simulation...")
        
        while self.running:
            if self.simulate:
                self._run_simulation()
            else:
                self._run_serial()
        
        self.status_changed.emit("Stopped")

    def stop_worker(self):
        self.running = False

    def queue_command(self, cmd):
        """Add a command to the queue to be sent by the worker loop."""
        self.cmd_queue.put(cmd)

    def _run_simulation(self):
        """Generates a random valid packet every 100ms"""
        # Process commands
        while not self.cmd_queue.empty():
            cmd = self.cmd_queue.get()
            # print(f"SIM: Sent Command -> {cmd}")
            
        try:
            time.sleep(0.5) # 2 Hz
            
            now = time.localtime()
            hh = f"{now.tm_hour:02d}"
            mm = f"{now.tm_min:02d}"
            ss = f"{now.tm_sec:02d}"
            
            day = f"{now.tm_mday:02d}"
            mon = f"{now.tm_mon:02d}"
            yr  = f"{now.tm_year % 100:02d}" # YY
            date_str = f"{day}{mon}{yr}"
            
            # Randomize values for chart movement
            # Gauge 001, Channel 01
            air_gauge = "001" 
            channel = "01"
            offset = "00"
            
            # Drawing Val: 10.0000 -> "0100000"
            draw_float = 10.0
            draw_str = f"{int(draw_float):03d}{int((draw_float % 1)*10000):04d}"
            
            # Measured: Gaussian around 10.0
            val = random.gauss(10.0, 0.05) 
            meas_str = f"{int(val):03d}{int((val % 1)*10000):04d}"
            
            # Status
            if 9.90 <= val <= 10.10:
                stat = "A"
            elif val > 10.15:
                stat = "C" # Rework
            else:
                stat = "B" # Reject
                
            comp_id = "TESTPART01"
            op_id = "001"
            mach_id = "01"
            
            # Construct packet
            pkt_list = [' '] * 55
            pkt_list[0] = '*'
            pkt_list[1:3] = list(hh)
            pkt_list[3:5] = list(mm)
            pkt_list[5:7] = list(ss)
            pkt_list[7] = '_' 
            pkt_list[8:14] = list(date_str)
            pkt_list[14:17] = list(air_gauge)
            pkt_list[17:19] = list(channel)
            pkt_list[19:21] = list(offset)
            pkt_list[21] = '_'
            pkt_list[22:29] = list(draw_str)
            pkt_list[29:31] = ['_', '_']
            pkt_list[31:38] = list(meas_str)
            pkt_list[38] = stat
            pkt_list[39:49] = list(comp_id.ljust(10))
            pkt_list[49:52] = list(op_id)
            pkt_list[52:54] = list(mach_id)
            pkt_list[54] = '#'
            
            packet_str = "".join(pkt_list)
            
            parsed = parse_packet(packet_str)
            if parsed:
                self.packet_received.emit(parsed)
                
        except Exception as e:
            print(f"Sim Error: {e}")

    def _run_serial(self):
        """Real Serial Read Loop"""
        try:
            ser = serial.Serial(self.port, self.baudrate, timeout=0.1)
            self.status_changed.emit(f"Connected to {self.port}")
            
            # Wait for ESP32 bootloader/reset
            time.sleep(2.0)
            
            # Send Initial START command
            ser.write(b"START\n")
            
            buffer = ""
            while self.running:
                # 1. Process Outgoing Commands
                while not self.cmd_queue.empty():
                    cmd = self.cmd_queue.get()
                    if cmd:
                        data = f"{cmd}\n".encode('utf-8')
                        ser.write(data)
                        print(f"SENT: {cmd}")

                # 2. Read Incoming Data
                if ser.in_waiting:
                    chunk = ser.read(ser.in_waiting).decode('ascii', errors='ignore')
                    buffer += chunk
                    
                    # Process buffer for *...#
                    while '*' in buffer and '#' in buffer:
                        start = buffer.find('*')
                        end = buffer.find('#', start)
                        
                        if end != -1:
                            packet_str = buffer[start:end+1]
                            # Consume buffer
                            buffer = buffer[end+1:]
                            
                            # Parse
                            # print(f"Raw: {packet_str}")
                            parsed = parse_packet(packet_str)
                            if parsed:
                                self.packet_received.emit(parsed)
                        else:
                            # Wait for more data
                            break
                            
                time.sleep(0.01)

            # Cleanup on exit loop
            try:
                ser.write(b"STOP\n")
                ser.close()
            except:
                pass
                
        except serial.SerialException as e:
            self.status_changed.emit(f"Error: {str(e)}")
            time.sleep(2) # Retry delay
        except Exception as e:
            print(f"Serial Loop Error: {e}")



# ... (inside SerialManager class)

class SerialManager(QObject):
    """
    Main Interface to control the worker thread.
    """
    data_received = Signal(object)
    connection_status = Signal(str)

    def __init__(self, port=None, baud=115200, simulate=False):
        super().__init__()
        self.thread = QThread()
        self.worker = SerialWorker(port, baud, simulate)
        self.worker.moveToThread(self.thread)
        
        # Connect signals
        self.thread.started.connect(self.worker.start_worker)
        self.worker.packet_received.connect(self.data_received)
        self.worker.status_changed.connect(self.connection_status)
        
    def set_port(self, port_name):
        """Update the serial port dynamically."""
        self.worker.port = port_name

    def start(self):
        if not self.thread.isRunning():
            self.thread.start()
            
    def stop(self):
        # Enqueue STOP command before killing thread
        # self.worker.queue_command("STOP") 
        # Actually worker stops loop by self.running=False, check _run_serial cleanup
        self.worker.stop_worker()
        self.thread.quit()
        self.thread.wait()

    def send_command(self, cmd):
        """Public API to send commands"""
        self.worker.queue_command(cmd)
