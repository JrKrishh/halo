"""Are the local test sets (evalsets/*_test) and the Hub copies built with v2f? v2f prompts carry the one-message
line. Usage (from hackshield/):  python -X utf8 scripts/check_test_v2f.py"""
import gzip
import json
import pathlib
import sys

from huggingface_hub import hf_hub_download

sys.path.insert(0, "tools")
import score  # noqa: E402

MARK = "(Worked out by code: the user sent one message"
for p in sorted(pathlib.Path("evalsets").glob("*.jsonl.gz")):
    rows = [json.loads(l) for l in gzip.open(p, "rt", encoding="utf-8")]
    local = sum(MARK in r["prompt"] for r in rows)
    try:
        hub = [json.loads(l) for l in gzip.open(hf_hub_download(score.DATASET, f"evalsets/{p.name}", repo_type="dataset"),
                                                 "rt", encoding="utf-8")]
        h = f"hub {sum(MARK in r['prompt'] for r in hub):5d}/{len(hub)}"
    except Exception as e:
        h = f"hub missing ({type(e).__name__})"
    print(f"{p.name:28s} local line {local:5d}/{len(rows)} | {h}")
