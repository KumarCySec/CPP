import os

search_term = "ft.icons."
start_dir = "d:/Google Antigravity/CPP"

for root, dirs, files in os.walk(start_dir):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if search_term in content:
                        print(f"Found in {path}")
            except:
                pass
