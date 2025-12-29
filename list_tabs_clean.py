import flet as ft
import inspect

print(f"Flet Version: {getattr(ft, 'version', 'unknown')}")

for name in dir(ft):
    if "Tab" in name:
        obj = getattr(ft, name)
        print(f"{name}: {type(obj)}")
        if inspect.isclass(obj):
            try:
                print(f"  Sig: {inspect.signature(obj.__init__)}")
            except:
                pass
