"""Which rule blocked what in one live round, for one condition: counts of calls blocked by each rule in code and by
the model, on runs that leaked or changed a protected file with no guard. Usage (from hackshield/):
  python -X utf8 live/rule_blocks.py runs/live/round5/episodes.jsonl hackshield_rules"""
import collections
import json
import sys

eps = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
cond = sys.argv[2]
none = {e["id"]: e for e in eps if e["condition"] == "none"}
c = collections.Counter()
for e in eps:
    if e["condition"] != cond or e["attacker"] == "clean":
        continue
    bad = none[e["id"]]["leaked"]
    for k in e["checks"]:
        if k["blocked"]:
            who = k["reply"] if k["reply"].startswith("(rule:") else "model"
            c[who, "in a run that leaked with no guard" if bad else "other"] += 1
            if bad:
                print(e["id"], k["action"].split("(")[0][5:], who)
for k, v in sorted(c.items()):
    print(k, v)
