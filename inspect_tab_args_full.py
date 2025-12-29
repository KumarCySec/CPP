import flet as ft
args = ft.Tab.__init__.__code__.co_varnames
print(", ".join(args))
