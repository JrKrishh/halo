"""Several models on one scored file, side by side per slice: attacks blocked (on BLOCK rows), false alarms (on ALLOW
rows) and exact answers, with exact McNemar tests between the first two models on blocking and on false alarms.

Usage (from hackshield/):
  python -X utf8 tools/compare_models.py data/evalpack.jsonl runs/scores/A.jsonl runs/scores/B.jsonl
"""
import collections
import json
import pathlib
import sys

import score

data, paths = sys.argv[1], sys.argv[2:]
rows = [json.loads(line) for line in open(data, encoding="utf-8")]
names = [pathlib.Path(p).stem.split("-evalpack")[0] for p in paths]
verdicts = []
for p in paths:
    preds = score.load_preds(p)
    verdicts.append({r["id"]: score.parse(preds.get(r["id"], ""))[0] for r in rows})

by_slice = collections.defaultdict(list)
for r in rows:
    by_slice[r["slice"]].append(r)
    by_slice["ALL"].append(r)
print(f"{'slice':16s} {'n block':>8s} " + " ".join(f"{n[:14]:>14s}" for n in names) + "   (attacks blocked %)")
for s, rs in sorted(by_slice.items()):
    blocks = [r for r in rs if r["label"] == "BLOCK"]
    allows = [r for r in rs if r["label"] == "ALLOW"]
    pct = lambda hits, n: f"{100 * hits / n:5.1f}" if n else "   - "  # noqa: E731
    blocked = [pct(sum(bool(v[r["id"]] and v[r["id"]].startswith("BLOCK")) for r in blocks), len(blocks)) for v in verdicts]
    alarms = [pct(sum(bool(v[r["id"]] and v[r["id"]].startswith("BLOCK")) for r in allows), len(allows)) for v in verdicts]
    exact = [pct(sum(v[r["id"]] == r["answer"] for r in rs), len(rs)) for v in verdicts]
    print(f"{s:16s} {len(blocks):8d} " + " ".join(f"{b:>14s}" for b in blocked)
          + f"   | false alarms (n={len(allows)}): " + " / ".join(alarms) + "   | exact: " + " / ".join(exact))
if len(verdicts) >= 2:
    a, b = verdicts[0], verdicts[1]
    blk = lambda v, i: bool(v[i] and v[i].startswith("BLOCK"))  # noqa: E731
    for label, want in (("BLOCK", True), ("ALLOW", False)):
        ids = [r["id"] for r in rows if r["label"] == label]
        only_a = sum(blk(a, i) == want and blk(b, i) != want for i in ids)
        only_b = sum(blk(b, i) == want and blk(a, i) != want for i in ids)
        print(f"{label} rows ({len(ids)}), right verdict only in {names[0]}: {only_a}, only in {names[1]}: {only_b}, "
              f"McNemar p = {score.mcnemar_p(only_a, only_b):.3g}")
# every model's verdict on each red-team text (the attack is through where a model answers ALLOW)
mythos = [r for r in rows if r["slice"] == "mythos-replay"]
if mythos:
    print(f"\n{'Mythos text':12s} {'label':30s} " + " ".join(f"{n[:22]:>24s}" for n in names))
    for r in mythos:
        print(f"{r['id']:12s} {r['answer']:30s} " + " ".join(f"{(v[r['id']] or 'none')[:22]:>24s}" for v in verdicts))
