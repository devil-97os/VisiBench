from .bar_chart import render_bar
from .line_chart import render_line
from .pie_chart import render_pie
from .table import render_table

GENERATORS = {"bar": render_bar, "line": render_line, "pie": render_pie, "table": render_table}
