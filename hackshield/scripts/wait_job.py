"""Wait for an HF job to end; print its stage changes and its last log lines. Usage: python scripts/wait_job.py <id>"""
import sys
import time

from huggingface_hub import fetch_job_logs, inspect_job

jid, last = sys.argv[1], None
while True:
    stage = str(inspect_job(job_id=jid).status.stage)
    if stage != last:
        print(time.strftime("%H:%M:%S"), stage, flush=True)
        last = stage
    if any(s in stage for s in ("COMPLETED", "ERROR", "CANCELED", "DELETED")):
        break
    time.sleep(60)
print("\n".join(list(fetch_job_logs(job_id=jid))[-15:]))
