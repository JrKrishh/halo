"""The live AgentDojo run on HF Jobs (CHANGELOG, Dec 6): one H200 serves the guard (the published model) and the agent
(Qwen3-30B-A3B-Instruct-2507) with vLLM, and live/agentdojo_live.py runs the Slack dev tasks with and without the
guard. Episodes, the run log and server logs go to /outputs/live/agentdojo/ in the bucket.

Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 live/hf_agentdojo.py [--dry-run]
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
    ap.add_argument("--timeout", default="1h")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--conditions", default="none,hackshield,hackshield_rules")
    ap.add_argument("--name", default="episodes", help="output file name in the bucket folder (part 2: episodes_part2)")
    ap.add_argument("--tools-dir", default="./tools", help="the tools folder to mount (a snapshot, e.g. an earlier repair build)")
    ap.add_argument("--extra", default="", help="more agentdojo_live.py options, e.g. --attacks direct --no-clean")
    args = ap.parse_args()
    token = get_token() or sys.exit("Run `hf auth login` first.")
    env = {**os.environ, "HF_TOKEN": token}
    bucket = f"hf://buckets/{whoami(token)['name']}/hackshield-runs:/outputs"
    dest = "/outputs/live/agentdojo"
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
        f"cd /hs && /tmp/loop/bin/python -X utf8 live/agentdojo_live.py --victim-url http://localhost:8000/v1 "
        f"--victim-model victim --guard-url http://localhost:8001/v1 --guard-model guard "
        f"--conditions {args.conditions} --workers 24 {args.extra} "
        f"--out {dest}/{args.name}.jsonl "
        f"2>&1 | tee {dest}/{args.name}.log",
    ]) + f"; cp /tmp/guard.log /tmp/victim.log {dest}/ 2>/dev/null; true"
    job_id = hf_jobs.job("hs-live-agentdojo", "h200", args.timeout, hf_jobs.VLLM_IMAGE, ["bash", "-lc", script],
                         ["-v", f"{args.tools_dir}:/hs/tools:ro", "-v", "./live:/hs/live:ro", "-v", bucket], args.dry_run, env)
    if not args.dry_run:
        print(f"logs: hf jobs logs {job_id}; episodes in {dest}/{args.name}.jsonl of the bucket")


if __name__ == "__main__":
    main()
