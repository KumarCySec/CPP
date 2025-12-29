import flet as ft
import logging
import io
import base64
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)

# Try importing Chart components from standard flet locations, fallback to flet_core
LineChart = getattr(ft, "LineChart", None)
LineChartData = getattr(ft, "LineChartData", None)
LineChartDataPoint = getattr(ft, "LineChartDataPoint", None)
ChartAxis = getattr(ft, "ChartAxis", None)
ChartAxisLabel = getattr(ft, "ChartAxisLabel", None)
MatplotlibChart = getattr(ft, "MatplotlibChart", None)

if LineChart is None:
    try:
        from flet_core.charts.line_chart import LineChart, LineChartData, LineChartDataPoint
        from flet_core.charts.chart_axis import ChartAxis
        from flet_core.charts.chart_axis_label import ChartAxisLabel
    except ImportError as e:
        logger.error(f"Failed to import LineChart from flet_core: {e}")
        # Try finding them in submodules if direct import fails
        try:
            import flet_core.charts.line_chart as lc_mod
            LineChart = getattr(lc_mod, "LineChart", None)
            LineChartData = getattr(lc_mod, "LineChartData", None)
            LineChartDataPoint = getattr(lc_mod, "LineChartDataPoint", None)
        except ImportError:
            pass

if MatplotlibChart is None:
    try:
        from flet_core.matplotlib_chart import MatplotlibChart
    except ImportError as e:
        logger.error(f"Failed to import MatplotlibChart from flet_core: {e}")
        try:
            import flet.matplotlib_chart as mc_mod
            MatplotlibChart = getattr(mc_mod, "MatplotlibChart", None)
        except ImportError:
            pass

def fig_to_base64(fig):
    """Converts a Matplotlib Figure to a Base64 string for ft.Image."""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', transparent=True)
    buf.seek(0)
    img_str = base64.b64encode(buf.read()).decode('utf-8')
    buf.close()
    return f"data:image/png;base64,{img_str}"

# Re-export
__all__ = [
    "LineChart", "LineChartData", "LineChartDataPoint", 
    "ChartAxis", "ChartAxisLabel", 
    "MatplotlibChart",
    "fig_to_base64"
]
