from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, 
    QDateEdit, QPushButton, QGroupBox, QFormLayout, QMessageBox
)
from PySide6.QtCore import QDate, Qt
from ..database.db_manager import DatabaseManager

class ReportPage(QWidget):
    def __init__(self):
        super().__init__()
        self.db_manager = DatabaseManager()
        self.layout = QVBoxLayout(self)
        
        # --- Filter Section ---
        self.filter_group = QGroupBox("Report Filters")
        self.filter_layout = QFormLayout()
        self.filter_group.setLayout(self.filter_layout)
        
        # Date Range
        self.date_layout = QHBoxLayout()
        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        # Default to 365 days ago to ensure we catch test data
        self.start_date.setDate(QDate.currentDate().addDays(-365)) 
        
        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDate(QDate.currentDate())
        
        self.date_layout.addWidget(QLabel("From:"))
        self.date_layout.addWidget(self.start_date)
        self.date_layout.addWidget(QLabel("To:"))
        self.date_layout.addWidget(self.end_date)
        
        self.filter_layout.addRow("Date Range:", self.date_layout)
        
        # Dropdowns
        self.customer_combo = QComboBox()
        self.part_combo = QComboBox()
        self.machine_combo = QComboBox()
        
        self.filter_layout.addRow("Customer:", self.customer_combo)
        self.filter_layout.addRow("Part / Item:", self.part_combo)
        self.filter_layout.addRow("Machine:", self.machine_combo)
        
        self.layout.addWidget(self.filter_group)
        
        # --- Actions ---
        self.action_layout = QHBoxLayout()
        
        self.load_btn = QPushButton("Load Data")
        self.load_btn.setCursor(Qt.PointingHandCursor)
        self.load_btn.clicked.connect(self.load_data)
        
        self.analyze_btn = QPushButton("Analyse & Report")
        self.analyze_btn.setCursor(Qt.PointingHandCursor)
        self.analyze_btn.setEnabled(False) # Enable only after loading
        self.analyze_btn.clicked.connect(self.open_analysis)
        
        self.action_layout.addWidget(self.load_btn)
        self.action_layout.addWidget(self.analyze_btn)
        
        self.layout.addLayout(self.action_layout)

        # Styling
        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', sans-serif;
                font-size: 14px;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 8px;
                margin-top: 20px;
                font-weight: bold;
                background-color: #f9f9f9;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #333;
            }
            QLabel {
                color: #333;
            }
            QComboBox, QDateEdit {
                border: 1px solid #aaa;
                border-radius: 4px;
                padding: 4px;
                background-color: white;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666;
            }
        """)
        
        # --- Status / Result ---
        self.status_label = QLabel("Ready. Select filters and click Load Data.")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-weight: bold; color: #555;")
        self.layout.addWidget(self.status_label)
        
        self.layout.addStretch()
        
        # Initial Population
        self.populate_dropdowns()
        
        # Internal Data Storage
        self.current_measurements = []

    def populate_dropdowns(self):
        # Customers
        customers = self.db_manager.get_all_customers()
        self.customer_combo.clear()
        self.customer_combo.addItem("All Customers", None)
        for c in customers:
            self.customer_combo.addItem(c.name, c.id)
            
        # Parts
        parts = self.db_manager.get_all_parts()
        self.part_combo.clear()
        self.part_combo.addItem("Select Part...", None) # Force selection usually?
        for p in parts:
            self.part_combo.addItem(f"{p.item_code} - {p.item_name}", p.id)
            
        # Machines
        machines = self.db_manager.get_all_machines()
        self.machine_combo.clear()
        self.machine_combo.addItem("All Machines", None)
        for m in machines:
            self.machine_combo.addItem(f"{m.machine_code} - {m.name}", m.id)

    def load_data(self):
        # Get Filter Values
        start = self.start_date.date().toPython()
        end = self.end_date.date().toPython()
        
        # For querying, we need datetime, but date is fine if DB handles it or we convert
        # Let's start of day and end of day? 
        # For now, just passing date objects might work if SQLAlchemy handles it, 
        # but better to assume 00:00:00 to 23:59:59
        import datetime
        start_dt = datetime.datetime.combine(start, datetime.time.min)
        end_dt = datetime.datetime.combine(end, datetime.time.max)
        
        part_id = self.part_combo.currentData()
        machine_id = self.machine_combo.currentData()
        
        if not part_id:
            QMessageBox.warning(self, "Selection Required", "Please select a Part to analyze.")
            return

        self.status_label.setText("Loading data...")
        try:
            data = self.db_manager.fetch_report_data(start_dt, end_dt, part_id, machine_id)
            self.current_measurements = data
            count = len(data)
            self.status_label.setText(f"Loaded {count} measurements.")
            
            if count > 0:
                self.analyze_btn.setEnabled(True)
            else:
                self.analyze_btn.setEnabled(False)
                
        except Exception as e:
            self.status_label.setText(f"Error: {str(e)}")
            print(e)

    def open_analysis(self):
        if not self.current_measurements:
            return
            
        # Open Report Window (TODO)
        from .report_window import ReportWindow
        self.report_window = ReportWindow(
            self.current_measurements, 
            self.part_combo.currentData(),
            machine_id=self.machine_combo.currentData(),
            start_date=self.start_date.date().toPython(),
            end_date=self.end_date.date().toPython()
        )
        self.report_window.show()
        # QMessageBox.information(self, "Analysis", "Opening Report Window...")
