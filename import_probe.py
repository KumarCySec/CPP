try:
    from flet.charts.line_chart import LineChart
    print("Found LineChart in flet.charts.line_chart")
except ImportError as e:
    print("ImportError LineChart:", e)

try:
    from flet.matplotlib_chart import MatplotlibChart
    print("Found MatplotlibChart in flet.matplotlib_chart")
except ImportError as e:
    print("ImportError MatplotlibChart:", e)

try:
    import flet.canvas as cv
    print("Found flet.canvas")
except ImportError as e:
    print("ImportError canvas:", e)
