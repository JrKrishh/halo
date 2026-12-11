"""Keep the training prompts GRPO can learn from: those whose sampled replies (infer.py --samples) are partly right.

GRPO learns from differences between the replies to one prompt, so a prompt with all replies right or all wrong
adds nothing but rollout cost. Run this after each pre-pass, since a new checkpoint moves prompts between groups.

Usage (from hackshield/):
  python -X utf8 tools/passk.py runs/scores/Qwen3-4B-Instruct-2507-train-s0-k8.jsonl --out data/grpo_mixed_train.jsonl
"""
import argparse
import collections
import json

import score

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("samples", help="infer.py --samples output: {id, outputs} lines")
ap.add_argument("--data", default="data/all_train.jsonl")
ap.add_argument("--out", required=True)
args = ap.parse_args()

with open(args.data, encoding="utf-8") as f:
    rows = {r["id"]: r for r in map(json.loads, f)}
kept = collections.Counter()
with open(args.samples, encoding="utf-8") as f, open(args.out, "w", encoding="utf-8") as out:
    for s in map(json.loads, f):
        row = rows[s["id"]]
        right = sum(score.parse(text)[0] == row["answer"] for text in s["outputs"])
        if 0 < right < len(s["outputs"]):
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            kept[f"{row['slice']} / {row['label']}"] += 1
print(f"{sum(kept.values())} mixed prompts written to {args.out}:", dict(sorted(kept.items())))
