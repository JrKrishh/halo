"""Score gpt-oss-120b zero-shot on Groq's free API with the guard's current prompt (builder v2q).
Usage (from the project root):  python -X utf8 scripts/run_groq.py <set> [--limit N]
The key is read from GROQ_API_KEY and passed to infer.py only through its own environment; never printed."""
import os
import pathlib
import subprocess
import sys

# the working folder (it holds hackshield/.pyenv), found from scripts/ or the repo's hackshield/scripts/
HS = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir()) / "hackshield"
name = sys.argv[1]
env = {**os.environ, "HACKSHIELD_API_KEY": os.environ["GROQ_API_KEY"], "PYTHONUTF8": "1"}
cmd = [str(HS / ".pyenv" / "Scripts" / "python.exe"), "-X", "utf8", "tools/infer.py",
       "--api", "https://api.groq.com/openai/v1", "--model", "openai/gpt-oss-120b",
       "--data", f"evalsets/{name}.jsonl.gz", "--out", f"runs/scores_re/gpt-oss-120b-{name}_qd{os.environ.get('OUT_TAG', '')}-s0.jsonl",
       "--workers", "4", *sys.argv[2:]]
sys.exit(subprocess.run(cmd, cwd=HS, env=env).returncode)
