try:
    from flet_core.charts.line_chart import LineChart, LineChartData, LineChartDataPoint
    print("LineChart imports OK from flet_core.charts.line_chart")
except ImportError as e:
    print("LineChart import failed:", e)

try:
    from flet_core.matplotlib_chart import MatplotlibChart
    print("MatplotlibChart imports OK from flet_core.matplotlib_chart")
except ImportError as e:
    print("MatplotlibChart import failed:", e)
