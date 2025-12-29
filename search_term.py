import os

search_term = "CALENDAR_MONTH"
start_dir = "d:/Google Antigravity/CPP"

for root, dirs, files in os.walk(start_dir):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if search_term in f.read():
                        print(f"Found in {path}")
            except:
                pass
