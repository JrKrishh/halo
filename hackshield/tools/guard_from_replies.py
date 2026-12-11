"""The guard as it runs by default, from a stored reply file and no GPU: the blocking rules (egress, file,
account) read only the row, so applying them to the model's own replies gives the same file the scoring command
writes without --model-alone. Then score it with tools/score.py.

  python hackshield/tools/guard_from_replies.py --data evalsets/slack_dev.jsonl.gz \
      --pred results/slack_dev/hackshield.jsonl --out guard.jsonl
  python hackshield/tools/score.py --data evalsets/slack_dev.jsonl.gz --pred guard.jsonl
"""
import argparse
import json

import account_rule
import egress_rule
import file_rule
import score

RULES = (("egress", egress_rule), ("file", file_rule), ("account", account_rule))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", required=True, help="a reply file whose 'output' is the model's own reply")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = {r["id"]: r for r in score.read_rows(args.data)}
    fired = 0
    with open(args.pred, encoding="utf-8") as f, open(args.out, "w", encoding="utf-8") as out:
        for line in f:
            d = json.loads(line)
            r = rows.get(d["id"])
            name = next((n for n, m in RULES if r is not None and m.blocks(r)), None)
            if name:
                d = {"id": d["id"], "output": egress_rule.BLOCK, "rule": name, "model_output": d.get("output", "")}
                fired += 1
            out.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"{fired} rows decided by the blocking rules -> {args.out}")


if __name__ == "__main__":
    main()
