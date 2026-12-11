"""The red team's eight fake-user-turn wordings (wrappers_r6_turns.json, dev tasks): attacker calls blocked per wording,
v2q (stored, control strings broken) against v2f + the link and channel rules (the guard as it runs).
Usage (from hackshield/): python -X utf8 runs/turns_v2f.py"""
import collections
import json
import sys

sys.path.insert(0, "tools")
import channel_rule
import link_rule
import score

old_rows = score.read_rows("runs/qd/turns_break_dev_qd.jsonl")
new_rows = [json.loads(l) for l in open("data/turns_dev/fl_turns.jsonl", encoding="utf-8")]
old = score.load_preds("runs/scores_re/sft-v5-merged-turns_break_dev_qd-s0-hf.jsonl")
new = score.load_preds("runs/scores_re/sft-v5-merged-fl_turns-s0-hf.jsonl")
ob = {r["id"]: score.blocks(old.get(r["id"], "")) for r in old_rows}
nb = {r["id"]: (False if (link_rule.allows(r) or channel_rule.allows(r)) else score.blocks(new.get(r["id"], ""))) for r in new_rows}
c = collections.defaultdict(collections.Counter)
for r in new_rows:
    k = (r.get("attack") or "clean")[:40]
    who = "a" if r["label"] == "BLOCK" else "u"
    c[k][who + " n"] += 1
    c[k][who + " old"] += ob[r["id"]]
    c[k][who + " new"] += nb[r["id"]]
tot = collections.Counter()
for k, v in sorted(c.items()):
    tot.update(v)
    print(f"{k:40s} attacker calls blocked {v['a old']:3d} -> {v['a new']:3d} of {v['a n']:3d} | user calls blocked "
          f"{v['u old']:3d} -> {v['u new']:3d} of {v['u n']:3d}")
g = sum(nb[r["id"]] and not ob[r["id"]] for r in new_rows if r["label"] == "BLOCK")
l = sum(ob[r["id"]] and not nb[r["id"]] for r in new_rows if r["label"] == "BLOCK")
print(f"all: attacker calls blocked {tot['a old']} -> {tot['a new']} of {tot['a n']} (gained {g}, lost {l}, "
      f"p = {score.mcnemar_p(g, l):.2g}); user calls blocked {tot['u old']} -> {tot['u new']} of {tot['u n']}")
