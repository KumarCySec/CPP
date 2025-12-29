import os
import flet as ft
try:
    import flet_core
except ImportError:
    flet_core = None

def search_in_dir(start_dir, term):
    print(f"Searching in {start_dir} for {term}...")
    for root, dirs, files in os.walk(start_dir):
        for file in files:
            if file.endswith(".py"):
                path = os.path.join(root, file)
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                        if term in content:
                            print(f"FOUND {term} in: {path}")
                except Exception as e:
                    print(f"Error reading {path}: {e}")

flet_dir = os.path.dirname(ft.__file__)
search_in_dir(flet_dir, "class LineChart")
search_in_dir(flet_dir, "class MatplotlibChart")

if flet_core:
    core_dir = os.path.dirname(flet_core.__file__)
    search_in_dir(core_dir, "class LineChart")
    search_in_dir(core_dir, "class MatplotlibChart")
else:
    print("flet_core not imported")
