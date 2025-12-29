import subprocess
import sys

with open("crash.log", "wb") as f:
    try:
        subprocess.check_call([sys.executable, "main_flet.py"], stderr=subprocess.STDOUT, stdout=f)
    except subprocess.CalledProcessError:
        pass
    except Exception as e:
        f.write(str(e).encode())
