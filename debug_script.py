import flet as ft
import os
import sys

print("Flet File:", ft.__file__)
flet_dir = os.path.dirname(ft.__file__)
print("Entries in flet dir:", os.listdir(flet_dir))

print("\nDir(ft):")
print(dir(ft))

if "LineChart" in dir(ft):
    print("\nLineChart FOUND")
else:
    print("\nLineChart NOT FOUND")

if "MatplotlibChart" in dir(ft):
    print("\nMatplotlibChart FOUND")
else:
    print("\nMatplotlibChart NOT FOUND")
