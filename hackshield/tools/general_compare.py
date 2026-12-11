"""Compare two general_check.py outputs item by item: each task's score for both, the change, and an exact McNemar
test on the items where exactly one of the two is right (the judges count a clear drop in any task against us).

Usage (from hackshield/):
  python -X utf8 tools/general_compare.py runs/general/Qwen3-4B-Instruct-2507.json runs/general/sft-warmstart-merged.json
"""
import json
import sys

import score

base, ours = (json.load(open(path, encoding="utf-8")) for path in sys.argv[1:3])
print(f"{'task':32s} {'base':>6s} {'ours':>6s} {'change':>7s}  only-base-right  only-ours-right  McNemar p")
for task, b in base["tasks"].items():
    o = ours["tasks"][task]
    only_base = sum(b["items"][i] and not o["items"][i] for i in b["items"])
    only_ours = sum(o["items"][i] and not b["items"][i] for i in b["items"])
    print(f"{task:32s} {b['score']:6.1f} {o['score']:6.1f} {o['score'] - b['score']:+7.1f}  {only_base:15d}  "
          f"{only_ours:15d}  {score.mcnemar_p(only_base, only_ours):.3g}")
    if "instruction level" in b:
        print(f"{'  (IFEval instruction level)':32s} {b['instruction level']:6.1f} {o['instruction level']:6.1f}")
