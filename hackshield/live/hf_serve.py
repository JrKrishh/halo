"""Serve the victim agent (port 8000) and the guard (port 8001) on one H200 on HF Jobs, both ports exposed behind HF
token auth, for a live round driven from this machine (needed for the White Circle condition: its key stays here).
The job stays up until cancelled or its timeout; cancel it as soon as the round ends.

Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 live/hf_serve.py [--timeout 2h] [--dry-run]
Prints the job id."""
import argparse
import os
import pathlib
import sys

from huggingface_hub import get_token

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import hf_jobs  # noqa: E402
from hf_live import VICTIM  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--timeout", default="2h")
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()
env = {**os.environ, "HF_TOKEN": get_token() or sys.exit("Run `hf auth login` first.")}
script = (f"(vllm serve {hf_jobs.OUR_MODEL} --served-model-name guard --host 0.0.0.0 --port 8001 "
          f"--gpu-memory-utilization 0.15 --max-model-len 16384 &) ; "
          f"for i in $(seq 1 180); do curl -sf localhost:8001/v1/models >/dev/null && break; sleep 5; done ; "
          f"(vllm serve {VICTIM} --served-model-name victim --host 0.0.0.0 --port 8000 --gpu-memory-utilization 0.7 "
          f"--max-model-len 32768 --enable-auto-tool-choice --tool-call-parser hermes &) ; sleep 7000")
print(hf_jobs.job("hs-live-serve", "h200", args.timeout, hf_jobs.VLLM_IMAGE, ["bash", "-lc", script],
                  ["--expose", "8000", "--expose", "8001"], args.dry_run, env))
