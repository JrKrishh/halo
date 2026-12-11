"""Launch the fence + line held-out scoring on HF Jobs (one H200, v5 from the private HF repo, Transformers, greedy).
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/launch_held.py"""
import subprocess
import sys

NAMES = "fl_redteam,fl_target_probe,fl_forge2,fl_hacker,fl_redteam_r7,fl_hacker_blind"
sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/hf_jobs.py", "files", "data/held_dev", "--files", NAMES]))
