"""Score the untrained base model on the v2f dev rows (data/v2f_dev), for the README's comparison columns.
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/launch_base_v2f.py"""
import pathlib
import shutil
import subprocess
import sys

D = pathlib.Path("data/v2f_dev")
D.mkdir(exist_ok=True)
for src in sorted(pathlib.Path("data/max_dev").glob("*.jsonl")) + sorted(pathlib.Path("data/held_dev").glob("*.jsonl")):
    dst = D / src.name
    if not dst.exists():
        shutil.copyfile(src, dst)
names = ["max_slack", "fl_redteam", "fl_target_probe", "max_fresh_r1", "fl_forge2", "max_redteam_r9", "fl_hacker",
         "max_blind_n2", "max_redteam_r8", "max_blind_n1", "fl_redteam_r7", "fl_hacker_blind", "max_mythos_r10"]
sys.exit(subprocess.call([sys.executable, "-X", "utf8", "tools/hf_jobs.py", "files", str(D), "--model",
                          "Qwen/Qwen3-4B-Instruct-2507", "--files", ",".join(names)]))
