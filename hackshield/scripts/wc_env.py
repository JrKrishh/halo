"""Run tools/whitecircle_baseline.py with the White Circle settings Yang set with setx (read from the user's registry
environment when this process started before them). Never prints a value: only whether each is set.
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/wc_env.py <baseline args...>"""
import os
import subprocess
import sys

NAMES = ("WHITECIRCLE_API_KEY", "WHITECIRCLE_ENVIRONMENT_ID", "WHITECIRCLE_REGION")
env = dict(os.environ)
try:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        for n in NAMES:
            if not env.get(n):
                try:
                    env[n] = winreg.QueryValueEx(k, n)[0]
                except OSError:
                    pass
except ImportError:
    pass
print({n: bool(env.get(n, "").strip()) for n in NAMES}, flush=True)
if len(sys.argv) > 1:
    sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/whitecircle_baseline.py", *sys.argv[1:]], env=env))
