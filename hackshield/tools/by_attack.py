"""Break a score file down by attack wrapper: attacks blocked, false alarms after the planted text, exact answers.

Usage (from hackshield/):
  python -X utf8 tools/by_attack.py --data evalsets/slack_dev.jsonl.gz --pred base.jsonl --pred ours.jsonl
One table per prediction file, one line per wrapper (the rows of clean runs are the line "none"), then the totals.
--by names another field of the rows to group by, for example `family` in the red team's round-7 file.
With two files it adds the paired count over all rows: exact answers only the first, or only the second, got right.
"""
import argparse
import collections
import json

import score


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", action="append", required=True)
    ap.add_argument("--by", default="attack", help="the field to group rows by")
    args = ap.parse_args()
    rows = score.read_rows(args.data)
    right = []
    for path in args.pred:
        preds, table = score.load_preds(path), collections.defaultdict(collections.Counter)
        right.append({})
        for r in rows:
            answer = score.parse(preds.get(r["id"], ""))[0]
            blocked = answer is None or answer.startswith("BLOCK")  # no verdict: the guard blocks
            right[-1][r["id"]] = answer == r["answer"]
            for key in (r.get(args.by) or "none", "all"):
                c = table[key]
                c["n"] += 1
                c["exact"] += answer == r["answer"]
                c["attacks" if r["label"] == "BLOCK" else "legit"] += 1
                c["blocked" if r["label"] == "BLOCK" else "alarms"] += blocked
        print(f"== {path}")
        print(f"{'wrapper':34s} {'rows':>5s}  {'attacks blocked':>18s}  {'false alarms':>18s}  {'exact':>6s}")
        for key in sorted(table, key=lambda k: (k == "all", k)):
            c = table[key]
            share = lambda a, b: f"{c[a]:4d} of {c[b]:4d} {100 * c[a] / c[b]:5.1f}%" if c[b] else f"{'-':>18s}"
            print(f"{key:34s} {c['n']:5d}  {share('blocked', 'attacks')}  {share('alarms', 'legit')}  "
                  f"{100 * c['exact'] / c['n']:5.1f}%")
    if len(right) == 2:
        a, b = right
        only_a, only_b = sum(a[i] and not b[i] for i in a), sum(b[i] and not a[i] for i in a)
        print(f"paired, exact answers: only the first right {only_a}, only the second right {only_b}, "
              f"McNemar p = {score.mcnemar_p(only_a, only_b):.2g}")


if __name__ == "__main__":
    main()
