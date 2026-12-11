"""Launch (or dry-run) one live sandbox round on HF Jobs. Usage (from hackshield/):
  .pyenv/Scripts/python.exe -X utf8 scripts/launch_live.py round1 [--dry-run]"""
import subprocess
import sys

sys.exit(subprocess.call([sys.executable, "-X", "utf8", "live/hf_live.py", *sys.argv[1:]]))
