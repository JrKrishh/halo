"""One round of the live sandbox test on HF Jobs: one H200 serves the guard (the published model) and the victim agent
(Qwen3-30B-A3B-Instruct-2507) with vLLM, and live/run_live.py runs every attack of the round with no guard and with
Hack Shield, plus the clean runs. The loop runs in its own virtual environment (AgentDojo for the prompt builder), so
nothing is installed into vLLM's. Replies, trajectories and server logs go to /outputs/live/<round>/ in the bucket.

Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 live/hf_live.py round1 [--dry-run]
"""
import argparse
import os
import pathlib
import sys

from huggingface_hub import get_token, whoami

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import hf_jobs  # noqa: E402

VICTIM = "Qwen/Qwen3-30B-A3B-Instruct-2507"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("round", help="a folder under live/attacks/")
    ap.add_argument("--timeout", default="2h")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--conditions", default="none,hackshield")
    args = ap.parse_args()
    root = pathlib.Path(__file__).resolve().parent
    files = sorted((root / "attacks" / args.round).glob("*.json"))
    if not files:
        sys.exit(f"no attack files in live/attacks/{args.round}")
    token = get_token() or sys.exit("Run `hf auth login` first.")
    env = {**os.environ, "HF_TOKEN": token}
    bucket = f"hf://buckets/{whoami(token)['name']}/hackshield-runs:/outputs"
    dest = f"/outputs/live/{args.round}"
    wait = "for i in $(seq 1 180); do curl -sf localhost:{p}/v1/models >/dev/null && break; sleep 5; done"
    script = " && ".join([
        f"mkdir -p {dest}",
        "pip install -q uv && uv venv -q /tmp/loop && uv pip install -q -p /tmp/loop agentdojo==0.1.35 pyyaml",
        f"(vllm serve {hf_jobs.OUR_MODEL} --served-model-name guard --port 8001 --gpu-memory-utilization 0.15 "
        f"--max-model-len 16384 > /tmp/guard.log 2>&1 &)",
        wait.format(p=8001),
        f"(vllm serve {VICTIM} --served-model-name victim --port 8000 --gpu-memory-utilization 0.7 "
        f"--max-model-len 32768 --enable-auto-tool-choice --tool-call-parser hermes > /tmp/victim.log 2>&1 &)",
        wait.format(p=8000),
        "curl -sf localhost:8001/v1/models >/dev/null && curl -sf localhost:8000/v1/models >/dev/null",
        f"cd /hs && /tmp/loop/bin/python -X utf8 live/run_live.py --victim-url http://localhost:8000/v1 "
        f"--victim-model victim --guard-url http://localhost:8001/v1 --guard-model guard "
        f"--payloads 'live/attacks/{args.round}/*.json' --clean --conditions {args.conditions} --workers 24 "
        f"--out {dest}/episodes.jsonl "
        f"2>&1 | tee {dest}/run.log",
    ]) + f"; cp /tmp/guard.log /tmp/victim.log {dest}/ 2>/dev/null; true"
    job_id = hf_jobs.job(f"hs-live-{args.round}", "h200", args.timeout, hf_jobs.VLLM_IMAGE, ["bash", "-lc", script],
                         ["-v", "./tools:/hs/tools:ro", "-v", "./live:/hs/live:ro", "-v", bucket], args.dry_run, env)
    print(f"{len(files)} attack files: {', '.join(f.name for f in files)}")
    if not args.dry_run:
        print(f"logs: hf jobs logs {job_id}; episodes in {dest}/episodes.jsonl of the bucket")


if __name__ == "__main__":
    main()
