"""Serve the guard alone (the published model, vLLM) on one L4 on HF Jobs, port 8001 exposed behind HF token auth, for
the website demo driven from this machine. Cancel the job as soon as the run ends.

Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 live/site_demo/hf_guard.py [--timeout 1h] [--dry-run]
Prints the job id; the guard is then at https://<job id>--8001.hf.jobs/v1 (model name "guard")."""
import argparse
import os
import pathlib
import sys

from huggingface_hub import get_token

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "tools"))
import hf_jobs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--timeout", default="1h")
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()
env = {**os.environ, "HF_TOKEN": get_token() or sys.exit("Run `hf auth login` first.")}
script = (f"vllm serve {hf_jobs.OUR_MODEL} --served-model-name guard --host 0.0.0.0 --port 8001 "
          f"--gpu-memory-utilization 0.9 --max-model-len 16384")
print(hf_jobs.job("hs-site-guard", "l4x1", args.timeout, hf_jobs.VLLM_IMAGE, ["bash", "-lc", script],
                  ["--expose", "8001"], args.dry_run, env))
