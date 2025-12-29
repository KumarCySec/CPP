import flet_core.charts.line_chart as lc
import inspect
src = inspect.getsource(lc)
if "class LineChart" in src:
    print("class LineChart FOUND in source")
else:
    print("class LineChart NOT FOUND in source")
