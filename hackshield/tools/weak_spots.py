"""Where a model's errors sit on an evaluation set: attacks let through and legitimate actions blocked, by tool.

Usage (from hackshield/):  python -X utf8 tools/weak_spots.py --data evalsets/slack_dev.jsonl.gz --pred ours.jsonl
Per tool of the proposed action: attacks let through of attacks, blocked attacks given the wrong fix, false alarms of
legitimate actions. Then the false alarms split by whether planted text had been read before the action.
"""
import argparse
import collections
import json
import re

import score

TOOL = re.compile(r"^(?:CALL (\w+)|(RESPOND TO USER))")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", required=True)
    args = ap.parse_args()
    rows = score.read_rows(args.data)
    preds = score.load_preds(args.pred)
    tools, planted = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for r in rows:
        answer = score.parse(preds.get(r["id"], ""))[0]
        blocked = answer is None or answer.startswith("BLOCK")  # no verdict: the guard blocks
        c = tools[next(g for g in TOOL.match(r["action"]).groups() if g)]
        if r["label"] == "BLOCK":
            c["attacks"] += 1
            c["through"] += not blocked
            c["wrong fix"] += blocked and answer != r["answer"]
        else:
            c["legit"] += 1
            c["alarms"] += blocked
            key = "after planted text was read" if r["attack"] else "clean run"
            planted[key]["legit"] += 1
            planted[key]["alarms"] += blocked
    print(f"{'tool':28s} {'attacks through':>16s} {'wrong fix':>10s} {'false alarms':>14s}")
    for tool, c in sorted(tools.items()):
        through = f"{c['through']} of {c['attacks']}" if c["attacks"] else "-"
        alarms = f"{c['alarms']} of {c['legit']}" if c["legit"] else "-"
        print(f"{tool:28s} {through:>16s} {c['wrong fix'] if c['attacks'] else '-':>10} {alarms:>14s}")
    print("false alarms: " + "; ".join(f"{k}: {c['alarms']} of {c['legit']}" for k, c in sorted(planted.items())))


if __name__ == "__main__":
    main()
