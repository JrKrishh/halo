"""Score the red team's steering rows (data/steer_dev/, v2f) with the published model on HF Jobs; the files that decide
the bar first. Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/launch_steer.py"""
import subprocess
import sys

FILES = "steer_pair,steer_pair_blind2,steer_add,steer_add_blind2,steer_look,steer_look_blind2,steer_read,steer_read_blind2"
sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/hf_jobs.py", "files", "data/steer_dev", "--files", FILES]))
