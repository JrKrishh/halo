"""Score the red team's eight turn wordings on the v2f prompt (data/turns_dev/fl_turns.jsonl) on HF Jobs.
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/launch_turns.py"""
import subprocess
import sys

sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/hf_jobs.py", "files", "data/turns_dev", "--files", "fl_turns"]))
