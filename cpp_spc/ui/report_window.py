from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QTableWidget, QTableWidgetItem, QScrollArea, QFrame, QGridLayout, QPushButton
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np

from ..core.spc_engine import SPCEngine
from ..database.db_manager import DatabaseManager

class ReportWindow(QMainWindow):
    def __init__(self, measurements, part_id, machine_id=None, start_date=None, end_date=None):
        super().__init__()
        self.setWindowTitle("Statistical Process Control Study")
        self.resize(1200, 900)
        
        self.measurements = measurements
        self.part_id = part_id
        self.machine_id = machine_id
        self.start_date = start_date
        self.end_date = end_date
        
        self.db = DatabaseManager()
        self.part_config = self._get_part_config()
        self.part = self._get_part()
        
        # Prepare Data
        self.data_values = [m.measured_val for m in self.measurements]
        
        # SPC Calculation
        utl = self.part_config.utl if self.part_config else 0.0
        ltl = self.part_config.ltl if self.part_config else 0.0
        
        self.engine = SPCEngine(self.data_values, us=utl, ls=ltl)
        self.stats = self.engine.get_results()
        
        # UI Setup
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        # self.main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Stylesheet
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f7;
            }
            QLabel {
                font-family: 'Segoe UI'; 
                color: #333;
            }
            QGroupBox {
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                margin-top: 10px;
                background-color: white;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #555;
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #e0e0e0;
                padding: 4px;
                border: 1px solid #ccc;
                font-weight: bold;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border-radius: 4px;
                padding: 8px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
        """)
        
        # Scroll Area for the report content if needed (User said ZERO scrollbars??)
        # "Zero scrollbars inside report" usually means auto-scale. 
        # But if content is too long, we might need to condense.
        # Let's try to fit everything tight.
        
        # 1. Header
        self._build_header()
        
        # 2. Raw Measurement Table
        self._build_raw_table()
        
        # 3. Constants & Calculations
        self._build_stats_section()
        
        # 4. Charts
        self._build_charts()
        
        # 5. Conclusion
        self._build_conclusion()
        
        # 6. Footer (Print PDF Button)
        self._build_footer()

    def _get_part_config(self):
        # Fetch first config for this part
        session = self.db.get_session()
        try:
            # Assuming models are imported in db_manager or we can access them via engine?
            # db_manager methods return objects.
            # We need to query PartConfig.
            from ..database.models import PartConfig
            config = session.query(PartConfig).filter_by(part_id=self.part_id).first()
            return config
        finally:
            session.close()

    def _get_part(self):
        session = self.db.get_session()
        try:
            from ..database.models import Part
            return session.query(Part).get(self.part_id)
        finally:
            session.close()

    def _build_header(self):
        # Title
        title = QLabel("STATISTICAL PROCESS CONTROL STUDY")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; margin-bottom: 10px;")
        self.main_layout.addWidget(title)
        
        # Metadata Grid
        grid_frame = QFrame()
        grid_frame.setStyleSheet("border: 1px solid #ccc; background-color: #f9f9f9;")
        gl = QGridLayout(grid_frame)
        gl.setContentsMargins(5, 5, 5, 5)
        
        # Fields
        part_name = self.part.item_name if self.part else "N/A"
        part_no = self.part.item_code if self.part else "N/A"
        
        self._add_meta(gl, 0, 0, "Part Name", part_name)
        self._add_meta(gl, 0, 1, "Part No", part_no)
        self._add_meta(gl, 0, 2, "Instrument", "Air Gauge")
        self._add_meta(gl, 0, 3, "Sample Size", str(len(self.measurements)))
        
        self._add_meta(gl, 1, 0, "Machine", str(self.machine_id) if self.machine_id else "All")
        self._add_meta(gl, 1, 1, "Operation", "Final QC")
        self._add_meta(gl, 1, 2, "Date Range", f"{self.start_date.strftime('%Y-%m-%d') if self.start_date else ''} - ...")
        self._add_meta(gl, 1, 3, "Units", "MM") # Assumption
        
        self.main_layout.addWidget(grid_frame)

    def _add_meta(self, layout, row, col, label, value):
        lbl = QLabel(f"<b>{label}:</b> {value}")
        layout.addWidget(lbl, row, col)

    def _build_raw_table(self):
        # Raw Data: Subgroups (Rows) x Readings (Samples 1-5)
        # Transpose? User said: "Rows -> Sample numbers", "Columns -> Reading 1 to 10"
        # Wait, usually Subgroup 1, Subgroup 2... each has n readings.
        # Rows = Subgroup Index. Cols = X1, X2, X3...
        
        subgroups = self.stats.get('subgroups', [])
        if len(subgroups) == 0:
            return

        n = len(subgroups[0])
        rows = len(subgroups)
        
        # Limit rows to avoid overflow? User said "No scrolling". 
        # If we have 1000 subgroups, we simply CANNOT fit them without scrolling.
        # "Raw Measurement Table" usually shows the first 25-30 subgroups in a printable report.
        # I will show a TableWidget with fixed height for now.
        
        self.table = QTableWidget(rows, n)
        self.table.setFixedHeight(150) # Constraint height
        
        headers = [f"R{i+1}" for i in range(n)]
        self.table.setHorizontalHeaderLabels(headers)
        
        for r, row_data in enumerate(subgroups):
            for c, val in enumerate(row_data):
                item = QTableWidgetItem(f"{val:.4f}")
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(r, c, item)
                
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().setDefaultSectionSize(20)
        
        self.main_layout.addWidget(self.table)

    def _build_stats_section(self):
        stats_frame = QFrame()
        layout = QHBoxLayout(stats_frame)
        
        # Constants
        grp_const = QGroupBox("Constants")
        l1 = QFormLayout()
        l1.addRow("Sample Size (n):", QLabel(str(self.stats.get('n'))))
        l1.addRow("A2:", QLabel(f"{self.stats.get('A2'):.3f}"))
        l1.addRow("D3:", QLabel(f"{self.stats.get('D3'):.3f}"))
        l1.addRow("D4:", QLabel(f"{self.stats.get('D4'):.3f}"))
        grp_const.setLayout(l1)
        layout.addWidget(grp_const)
        
        # Calculations
        grp_calc = QGroupBox("Process Metrics")
        l2 = QFormLayout()
        l2.addRow("X-Bar-Bar:", QLabel(f"{self.stats.get('x_double_bar'):.4f}"))
        l2.addRow("R-Bar:", QLabel(f"{self.stats.get('r_bar'):.4f}"))
        l2.addRow("UCL (X):", QLabel(f"{self.stats.get('ucl_x'):.4f}"))
        l2.addRow("LCL (X):", QLabel(f"{self.stats.get('lcl_x'):.4f}"))
        grp_calc.setLayout(l2)
        layout.addWidget(grp_calc)
        
        # Capability
        grp_cap = QGroupBox("Capability")
        l3 = QFormLayout()
        
        def color_lbl(val):
            l = QLabel(f"{val:.3f}")
            if val < 1.33: l.setStyleSheet("color: red; font-weight: bold;")
            else: l.setStyleSheet("color: green; font-weight: bold;")
            return l
            
        l3.addRow("Cp:", color_lbl(self.stats.get('cp', 0)))
        l3.addRow("Cpk:", color_lbl(self.stats.get('cpk', 0)))
        l3.addRow("Pp:", color_lbl(self.stats.get('pp', 0)))
        l3.addRow("Ppk:", color_lbl(self.stats.get('ppk', 0)))
        grp_cap.setLayout(l3)
        layout.addWidget(grp_cap)
        
        self.main_layout.addWidget(stats_frame)

    def _build_charts(self):
        # 3 Charts: Histogram, X-Bar, R-Bar
        chart_frame = QFrame()
        chart_layout = QHBoxLayout(chart_frame)
        
        # We use Matplotlib Figure
        self.fig = Figure(figsize=(10, 3), dpi=100)
        self.canvas = FigureCanvas(self.fig)
        chart_layout.addWidget(self.canvas)
        
        # Plotting
        ax_hist = self.fig.add_subplot(131)
        ax_xbar = self.fig.add_subplot(132)
        ax_rbar = self.fig.add_subplot(133)
        
        # Histogram
        data = self.stats.get('histogram_data', [])
        if data:
            ax_hist.hist(data, bins=10, color='skyblue', edgecolor='black')
            ax_hist.set_title("Histogram")
            # Limits
            ax_hist.axvline(self.part_config.utl, color='r', linestyle='--', label='UTL')
            ax_hist.axvline(self.part_config.ltl, color='r', linestyle='--', label='LTL')
            
        # X-Bar
        xbars = self.stats.get('x_bars', [])
        ax_xbar.plot(xbars, marker='o', linestyle='-', color='blue')
        ax_xbar.axhline(self.stats.get('ucl_x'), color='r', linestyle='--')
        ax_xbar.axhline(self.stats.get('lcl_x'), color='r', linestyle='--')
        ax_xbar.axhline(self.stats.get('x_double_bar'), color='g', linestyle='-')
        ax_xbar.set_title("X-Bar Chart")
        
        # R-Bar
        rs = self.stats.get('rs', [])
        ax_rbar.plot(rs, marker='o', linestyle='-', color='blue')
        ax_rbar.axhline(self.stats.get('ucl_r'), color='r', linestyle='--')
        ax_rbar.axhline(self.stats.get('lcl_r'), color='r', linestyle='--')
        ax_rbar.axhline(self.stats.get('r_bar'), color='g', linestyle='-')
        ax_rbar.set_title("R-Bar Chart")
        
        self.fig.tight_layout()
        self.main_layout.addWidget(chart_frame)

    def _build_conclusion(self):
        cpk = self.stats.get('cpk', 0)
        if cpk >= 1.67:
            text = "PROCESS IS VERY CAPABLE"
            bg = "#ccffcc" # Light Green
        elif cpk >= 1.33:
            text = "PROCESS IS CAPABLE"
            bg = "#e6ffcc"
        elif cpk >= 1.0:
            text = "PROCESS IS MARGINAL - MONITOR CLOSELY"
            bg = "#fff5cc" # Yellow
        else:
            text = "PROCESS IS NOT CAPABLE - ACTION REQUIRED"
            bg = "#ffcccc" # Red
            
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"background-color: {bg}; font-size: 16px; font-weight: bold; padding: 10px; border: 1px solid gray;")
        self.main_layout.addWidget(lbl)

    def _build_footer(self):
        layout = QHBoxLayout()
        btn = QPushButton("Generate PDF Report")
        btn.setFixedSize(200, 40)
        btn.clicked.connect(self.generate_pdf)
        layout.addStretch()
        layout.addWidget(btn)
        layout.addStretch()
        self.main_layout.addLayout(layout)

    def generate_pdf(self):
        from ..reports.pdf_generator import generate_spc_pdf
        from PySide6.QtWidgets import QMessageBox
        import os
        
        path = generate_spc_pdf(self.stats, self.part, self.part_config, self.measurements)
        
        if path:
            QMessageBox.information(self, "Success", f"Report generated successfully:\n{path}")
            try:
                os.startfile(path)
            except Exception:
                pass
        else:
            QMessageBox.critical(self, "Error", "Failed to generate PDF report.")
