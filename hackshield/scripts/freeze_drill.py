"""Freeze drill: the exact freeze-mode job (mounted evalsets, Transformers, the published model, link rule on) on one
dev set, slack_dev, into /outputs/freeze_drill/. Its replies must equal the stored v2f ones (max_slack).
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/freeze_drill.py"""
import os
import sys

sys.path.insert(0, "tools")
import hf_jobs  # noqa: E402
from huggingface_hub import get_token  # noqa: E402

env = {**os.environ, "HF_TOKEN": get_token()}
dest, s, model = "/outputs/freeze_drill", "slack_dev", hf_jobs.OUR_MODEL
loop = (f"mkdir -p {dest} /tmp/fz && python3 /hs/tools/infer.py --model {model} --engine hf --seed 0 "
        f"--data /hs/evalsets/{s}.jsonl.gz --out /tmp/fz/{s}.jsonl > /tmp/fz/{s}.log 2>&1; rc=$?; "
        f"cp /tmp/fz/{s}.log {dest}/; [ $rc = 0 ] && cp /tmp/fz/{s}.jsonl {dest}/ || echo FAILED {s}")
print(hf_jobs.job("hs-freeze-drill", "h200", "1h", hf_jobs.TRAIN_IMAGE, ["bash", "-lc", loop],
                  ["-v", "./tools:/hs/tools:ro", "-v", "./evalsets:/hs/evalsets:ro",
                   "-v", "hf://buckets/NotoriousYang/hackshield-runs:/outputs"], False, env))
