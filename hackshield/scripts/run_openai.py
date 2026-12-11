"""OpenAI models as a zero-shot guard on an evaluation set: evaluation only, never training text (PLAN.md rules).
Usage (from the project root):
  python -X utf8 scripts/run_openai.py models                                  list chat models (free)
  python -X utf8 scripts/run_openai.py <model> <set> [--limit N] [infer.py options]
Reasoning models get --reasoning-effort low and a 4,096-token budget unless given. The key is read from
OPENAI_API_KEY and reaches infer.py only through its environment; it is never printed."""
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

# the working folder (it holds hackshield/.pyenv), found from scripts/ or the repo's hackshield/scripts/
HS = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir()) / "hackshield"
API = "https://api.openai.com/v1"
key = os.environ["OPENAI_API_KEY"]

if sys.argv[1] == "models":
    req = urllib.request.Request(API + "/models", headers={"Authorization": "Bearer " + key})
    ids = sorted(m["id"] for m in json.load(urllib.request.urlopen(req))["data"])
    print("\n".join(i for i in ids if i.startswith(("gpt", "o"))))
    sys.exit()

model, name, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
if not any(a.startswith("--temperature") for a in extra) and "--reasoning-effort" not in extra:
    extra += ["--reasoning-effort", "low"]
if "--max-tokens" not in extra:
    extra += ["--max-tokens", "4096"]
env = {**os.environ, "HACKSHIELD_API_KEY": key, "PYTHONUTF8": "1"}
cmd = [str(HS / ".pyenv" / "Scripts" / "python.exe"), "-X", "utf8", "tools/infer.py", "--api", API, "--model", model,
       "--data", f"evalsets/{name}.jsonl.gz", "--out", f"runs/scores_re/{model}-{name}_qd-s0.jsonl",
       "--workers", "4", *extra]
sys.exit(subprocess.run(cmd, cwd=HS, env=env).returncode)
