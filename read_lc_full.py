import flet_core.charts.line_chart as lc
import inspect

# Print first 20 lines of source
src = inspect.getsource(lc)
print(src[:2000])
