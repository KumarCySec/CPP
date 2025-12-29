import os

files = [
    r"cpp_spc/__init__.py",
    r"cpp_spc/core/__init__.py",
    r"cpp_spc/ui/__init__.py",
    r"cpp_spc/database/__init__.py",
    r"cpp_spc/reports/__init__.py",
]

for f in files:
    try:
        if os.path.exists(f):
            os.remove(f)
        with open(f, "w", encoding="utf-8") as file:
            pass # Create empty
        print(f"Fixed {f}")
    except Exception as e:
        print(f"Error {f}: {e}")
