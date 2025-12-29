import flet_core.charts.line_chart as lc
import inspect

src = inspect.getsource(lc)
print(src[:500])
