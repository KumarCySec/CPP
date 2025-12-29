from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox)
from PySide6.QtCore import Qt
import pyqtgraph as pg
from collections import deque
from ..config import CHART_UPDATE_MS

class RunChartWidget(QWidget):
    def __init__(self, title="Run Chart"):
        super().__init__()
        self.layout = QVBoxLayout(self)
        
        # Plot Widget
        self.plot_widget = pg.PlotWidget(title=title)
        self.plot_widget.setBackground('w')
        self.plot_widget.showGrid(x=True, y=True)
        self.layout.addWidget(self.plot_widget)
        
        # Data
        self.data_buffer = deque(maxlen=100)
        self.curve = self.plot_widget.plot(pen=pg.mkPen('b', width=2))
        
        # Limits
        self.utl_line = pg.InfiniteLine(angle=0, pen=pg.mkPen('r', width=1, style=Qt.DashLine))
        self.ltl_line = pg.InfiniteLine(angle=0, pen=pg.mkPen('r', width=1, style=Qt.DashLine))
        self.plot_widget.addItem(self.utl_line)
        self.plot_widget.addItem(self.ltl_line)
        
        self.utl = 0
        self.ltl = 0

    def set_limits(self, utl, ltl):
        self.utl = utl
        self.ltl = ltl
        self.utl_line.setValue(utl)
        self.ltl_line.setValue(ltl)

    def update_chart(self, value):
        self.data_buffer.append(value)
        self.curve.setData(list(self.data_buffer))

class RunChartPage(QWidget):
    def __init__(self):
        super().__init__()
        self.layout = QVBoxLayout(self)
        
        # Selector
        self.controls = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.addItem("Gauge 001 - CH 01") # Mock items
        self.combo.addItem("Gauge 002 - CH 01")
        self.controls.addWidget(QLabel("Select Channel:"))
        self.controls.addWidget(self.combo)
        self.controls.addStretch()
        self.layout.addLayout(self.controls)
        
        # Charts
        self.chart = RunChartWidget("Live Drawing Values")
        # Default limits for Sim
        self.chart.set_limits(10.10, 9.90) 
        self.layout.addWidget(self.chart)
    
    def add_data_point(self, packet):
        # Filter logic would go here. For now, just plot everything from "001"
        # Sim sends "001"
        if packet.air_gauge_id == 1 and packet.channel_no == 1:
            self.chart.update_chart(packet.measured_val) # Or drawing_val? Prompt: "Drawing Value vs Time". 
            # Note: "Drawing Value" usually means the Spec value? 
            # Prompt Step 0: "Drawing Value" (XX.XXXX) vs "Measured Reading" (XX.XXXX).
            # "Real-time plotting of Drawing Value vs Time" -- wait. 
            # Drawing Value is usually constant target? Or is it the "Actual Dimension from Drawing"?
            # Ah, usually in SPC:
            # - Nominal/Target (Drawing Value)
            # - Measured Value (Actual)
            # - Tolerances (+/-)
            # If the prompt says "Plot Drawing Value vs Time", maybe they mean "Measured Value"?
            # "Drawing Value" in the packet is usually the Target. 
            # "Measured Reading" is the variable.
            # I will plot "Measured Reading". Plotting a constant Drawing Value is useless.
            self.chart.update_chart(packet.measured_val)
