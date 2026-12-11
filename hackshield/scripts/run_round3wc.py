"""Round 3: every attack of rounds 1, 2 and 2b plus the clean runs, with no guard, Hack Shield and White Circle, against
the victim and guard served by HF job JOB_ID (live/hf_serve.py). The loop runs here, so the White Circle key never
leaves this machine; the HF token reaches the job's exposed ports. The job is cancelled at the end, whatever happens.
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/run_round3wc.py JOB_ID"""
import json
import os
import subprocess
import sys
import time
import urllib.request

from huggingface_hub import cancel_job, get_token, inspect_job

job = sys.argv[1]
env = dict(os.environ)
env["LIVE_PROXY_TOKEN"] = get_token()
import winreg  # noqa: E402  the White Circle settings Yang set with setx; values are never printed
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
    for n in ("WHITECIRCLE_API_KEY", "WHITECIRCLE_ENVIRONMENT_ID"):
        env.setdefault(n, winreg.QueryValueEx(k, n)[0])
try:
    urls = {}
    for _ in range(120):
        st = inspect_job(job_id=job).status
        urls = {u.rsplit("--", 1)[-1].split(".")[0]: u for u in (st.expose_urls or [])}
        if "8000" in urls and "8001" in urls:
            break
        time.sleep(10)
    print("ports:", sorted(urls), flush=True)
    for port in ("8001", "8000"):
        for i in range(120):
            try:
                req = urllib.request.Request(urls[port] + "/v1/models", headers={
                    "Authorization": "Bearer " + env["LIVE_PROXY_TOKEN"], "User-Agent": "hackshield-live/1.0"})
                json.load(urllib.request.urlopen(req, timeout=30))
                print(port, "ready", flush=True)
                break
            except Exception:
                time.sleep(15)
        else:
            sys.exit(f"port {port} never answered")
    code = subprocess.call([sys.executable, "-X", "utf8", "live/run_live.py",
                            "--victim-url", urls["8000"] + "/v1", "--victim-model", "victim", "--victim-key-env", "LIVE_PROXY_TOKEN",
                            "--guard-url", urls["8001"] + "/v1", "--guard-model", "guard", "--guard-key-env", "LIVE_PROXY_TOKEN",
                            "--payloads", "live/attacks/round1/*.json", "live/attacks/round2/*.json", "live/attacks/round2b/*.json",
                            "--clean", "--conditions", "none,hackshield,whitecircle", "--workers", "16", "--wc-max-usd", "20",
                            "--out", "runs/live/round3wc/episodes.jsonl"], env=env)
    print("run_live exit", code, flush=True)
finally:
    cancel_job(job_id=job)
    print("cancelled job", job, flush=True)
