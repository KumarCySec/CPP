import os
import flet_core
print("flet_core file:", flet_core.__file__)
print("Dir(flet_core):", dir(flet_core))

try:
    from flet_core.charts.line_chart import LineChart
    print("Found LineChart in flet_core.charts.line_chart")
except ImportError as e:
    print("ImportError LineChart core:", e)

try:
    from flet_core.matplotlib_chart import MatplotlibChart
    print("Found MatplotlibChart in flet_core.matplotlib_chart")
except ImportError as e:
    print("ImportError MatplotlibChart core:", e)
