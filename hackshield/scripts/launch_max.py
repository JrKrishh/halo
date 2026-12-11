"""Launch the max-profile scoring on HF Jobs (one H200, v5 from the private HF repo, Transformers, greedy).
Usage (from hackshield/):  python -X utf8 scripts/launch_max.py"""
import subprocess
import sys

NAMES = "max_slack,max_fresh_r1,max_redteam_r8,max_redteam_r9,max_blind_n2,max_blind_n1,max_mythos_r10"
sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/hf_jobs.py", "files", "data/max_dev", "--files", NAMES]))
