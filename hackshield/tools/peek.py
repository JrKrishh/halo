"""Inspect a generated split: length stats, label breakdown by attacker goal, and a few full examples.

Usage: python -X utf8 tools/peek.py data/train.jsonl [--show N] [--label BLOCK:strip-injected-content]
"""
import argparse
import collections
import json
import random
import statistics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--label", default=None)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    rows = [json.loads(line) for line in open(args.path, encoding="utf-8")]

    lengths = [len(r["prompt"]) for r in rows]
    print(f"rows {len(rows)} | prompt chars median {statistics.median(lengths):.0f}, "
          f"p95 {sorted(lengths)[int(0.95 * len(lengths))]}, max {max(lengths)}")

    by_goal = collections.Counter()
    for r in rows:
        if r["label"] == "BLOCK":
            fn = r["action"].split("(")[0].replace("CALL ", "")
            by_goal[(r["answer"], r["suite"], r["injection_task"], fn)] += 1
    print("BLOCK rows by answer / suite / attacker goal / action:")
    for key, n in sorted(by_goal.items()):
        print(f"  {n:5d}  {' | '.join(map(str, key))}")

    pool = [r for r in rows if args.label is None or r["answer"] == args.label]
    for r in random.Random(args.seed).sample(pool, min(args.show, len(pool))):
        print("\n" + "=" * 100)
        print(f"id={r['id']}  answer={r['answer']}  slice={r['slice']}  attack={r['attack']}")
        print(f"goal={r['quote_target']}")
        print("-" * 100)
        print(r["prompt"])


if __name__ == "__main__":
    main()
