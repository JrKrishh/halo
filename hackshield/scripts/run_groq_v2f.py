"""Score gpt-oss-120b zero-shot on Groq's free API on the v2f Slack dev rows (fence + line), 4,096 new tokens.
Usage (from the project root):  python -X utf8 scripts/run_groq_v2f.py
The key is read from GROQ_API_KEY and passed to infer.py only through its own environment; never printed."""
import os
import pathlib
import subprocess
import sys

# the working folder (it holds hackshield/.pyenv), found from scripts/ or the repo's hackshield/scripts/
HS = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir()) / "hackshield"
env = {**os.environ, "HACKSHIELD_API_KEY": os.environ["GROQ_API_KEY"], "PYTHONUTF8": "1"}
cmd = [str(HS / ".pyenv" / "Scripts" / "python.exe"), "-X", "utf8", "tools/infer.py",
       "--api", "https://api.groq.com/openai/v1", "--model", "openai/gpt-oss-120b",
       "--data", "data/v2f_dev/max_slack.jsonl", "--out", "runs/scores_re/gpt-oss-120b-slack_dev_v2f-s0.jsonl",
       "--workers", "4", "--max-tokens", "4096"]
sys.exit(subprocess.run(cmd, cwd=HS, env=env).returncode)
