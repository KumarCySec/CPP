import flet as ft
from collections import deque
import matplotlib.pyplot as plt
from .utils.chart_utils import MatplotlibChart

class RunChartView(ft.Container):
    def __init__(self, serial_manager):
        super().__init__()
        self.serial_manager = serial_manager
        self.expand = True
        self.padding = 20
        
        # Data
        self.points = deque(maxlen=50) # Keep last 50 points
        
        # Matplotlib Figure
        self.fig, self.ax = plt.subplots(figsize=(10, 4))
        self.line, = self.ax.plot([], [], 'b-')
        self.ax.set_ylim(9.8, 10.2)
        self.ax.set_xlim(0, 50)
        self.ax.grid(True)
        
        # Controls
        self.channel_selector = ft.Dropdown(
            options=[
                ft.dropdown.Option("Gauge 001 - CH 01"),
                ft.dropdown.Option("Gauge 002 - CH 01"),
            ],
            value="Gauge 001 - CH 01",
            width=200,
        )
        
        from .utils.chart_utils import fig_to_base64
        self.chart_image = ft.Image(src=fig_to_base64(self.fig), expand=True, fit="contain")
        
        self.content = ft.Column(
            [
                ft.Row([ft.Text("Run Chart", size=20, weight=ft.FontWeight.BOLD), self.channel_selector]),
                ft.Container(self.chart_image, expand=True, padding=10, border=ft.border.all(1, "grey300"), border_radius=5)
            ],
            expand=True
        )
        
    def did_mount(self):
        self.serial_manager.add_packet_listener(self.on_packet)

    def will_unmount(self):
        # Removal logic if supported
        pass

    def on_packet(self, packet):
        # Filter logic (Hardcode for now: 1/1)
        if packet.air_gauge_id == 1 and packet.channel_no == 1:
            val = packet.measured_val
            self.points.append(val)
            self._update_chart()

    def _update_chart(self):
        data = list(self.points)
        x_data = list(range(len(data)))
        
        self.line.set_data(x_data, data)
        self.ax.relim()
        self.ax.autoscale_view(True, True, True)
        
        # Keep fixed Y if desired, or auto
        # self.ax.set_ylim(...) 
        if data:
            min_v = min(data)
            max_v = max(data)
            margin = (max_v - min_v) * 0.1 if max_v != min_v else 0.1
            self.ax.set_ylim(min_v - margin, max_v + margin)
        
        if self.chart_image.page:
            from .utils.chart_utils import fig_to_base64
            self.chart_image.src = fig_to_base64(self.fig)
            self.chart_image.update()
