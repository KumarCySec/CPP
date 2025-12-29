import os

search_term = ".update("
start_dir = "d:/Google Antigravity/CPP/cpp_spc/ui_flet"

for root, dirs, files in os.walk(start_dir):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    for i, line in enumerate(lines):
                        if search_term in line:
                            print(f"{path}:{i+1}: {line.strip()}")
            except:
                pass
