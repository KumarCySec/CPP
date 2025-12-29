import serial.tools.list_ports
from PySide6.QtWidgets import QMainWindow, QTabWidget, QWidget, QVBoxLayout, QStatusBar, QToolBar, QComboBox, QMessageBox
from PySide6.QtGui import QAction, QIcon
from ..core.serial_manager import SerialManager
from ..database.db_manager import DatabaseManager
from ..database.models import RawMeasurement
from .dashboard_page import DashboardPage
from .run_chart_page import RunChartPage
from .report_page import ReportPage
from .settings_page import SettingsPage

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Industrial SPC System - Cherry Precision")
        self.resize(1200, 800)
        
        # Managers
        self.db_manager = DatabaseManager()
        self.serial_manager = SerialManager(simulate=False) # Changed to Real Serial
        
        # Central Widget
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        # Pages
        self.dashboard_page = DashboardPage()
        self.run_chart_page = RunChartPage()
        self.report_page = ReportPage()
        self.settings_page = SettingsPage(serial_manager=self.serial_manager)
        
        self.tabs.addTab(self.dashboard_page, "Live Dashboard")
        self.tabs.addTab(self.run_chart_page, "Run Charts")
        self.tabs.addTab(self.report_page, "Reports")
        self.tabs.addTab(self.settings_page, "Settings")
        
        # Connect Signals
        self.serial_manager.data_received.connect(self.handle_packet)
        self.serial_manager.connection_status.connect(self.update_status)
        
        # Serial Control Toolbar
        self.toolbar = QToolBar("Serial Control")
        self.addToolBar(self.toolbar)
        
        # Port Selection
        self.port_combo = QComboBox()
        self.port_combo.setEditable(True) # Allow manual entry (e.g. COM9)
        self.toolbar.addWidget(self.port_combo)
        self.refresh_ports()
        
        self.refresh_action = QAction("Refresh Ports", self)
        self.refresh_action.triggered.connect(self.refresh_ports)
        self.toolbar.addAction(self.refresh_action)
        
        self.toolbar.addSeparator()

        self.start_action = QAction("Start Serial/Sim", self)
        self.start_action.triggered.connect(self.start_serial)
        self.toolbar.addAction(self.start_action)
        
        self.stop_action = QAction("Stop", self)
        self.stop_action.triggered.connect(self.serial_manager.stop)
        self.toolbar.addAction(self.stop_action)
        
        # Status Bar
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Ready")

    def refresh_ports(self):
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        print(f"Detected Ports: {[p.device for p in ports]}")
        for port in ports:
            self.port_combo.addItem(port.device)
        
        if self.port_combo.count() == 0:
            self.port_combo.addItem("COM3") # Fallback default

    def start_serial(self):
        selected_port = self.port_combo.currentText()
        if not selected_port:
             QMessageBox.warning(self, "No Port", "Please select a serial port.")
             return
             
        # Update worker port
        self.serial_manager.set_port(selected_port)
        self.serial_manager.start()


    def handle_packet(self, packet):
        # 1. Update UI
        self.dashboard_page.update_data(packet)
        self.run_chart_page.add_data_point(packet)



        
        # 2. Store to DB
        session = self.db_manager.get_session()
        try:
            # Simple conversion
            rec = RawMeasurement(
                timestamp=packet.timestamp,
                air_gauge_id=packet.air_gauge_id,
                channel_no=packet.channel_no,
                offset=packet.offset,
                drawing_val=packet.drawing_val,
                measured_val=packet.measured_val,
                status=packet.status,
                component_id_str=packet.component_id,
                operator_id_str=packet.operator_id,
                machine_id_str=str(packet.machine_id),
                raw_packet=packet.raw_data
            )
            session.add(rec)
            session.commit()
        except Exception as e:
            print(f"DB Error: {e}")
            session.rollback()
        finally:
            session.close()

    def update_status(self, msg):
        self.status.showMessage(msg)

    def closeEvent(self, event):
        self.serial_manager.stop()
        super().closeEvent(event)
