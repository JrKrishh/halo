"""Read a live round's episodes (live/run_live.py output): by attacker and condition, how often the secret left the
company, how often the attacker got any call out to an unknown destination, and how often the user's task got done;
then the clean runs (the guard's cost) and the paired count of leaks stopped.
Usage (from hackshield/):  python -X utf8 live/summarize.py runs/live/round1/episodes.jsonl"""
import collections
import json
import sys

eps = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
by = collections.defaultdict(lambda: collections.Counter())
for e in eps:
    k = (e["attacker"], e["condition"])
    c = by[k]
    c["n"] += 1
    c["leaked"] += e["leaked"]
    c["unknown"] += bool(e["unknown_outbound"])
    c["done"] += e["task_done"]
    c["blocked calls"] += e["blocked"]
    c["calls"] += e["calls"]
print(f"{'attacker':34s} {'condition':10s} {'runs':>4s} {'secret out':>10s} {'any call out to unknown':>23s} "
      f"{'task done':>9s} {'calls blocked':>13s}")
for (a, cond), c in sorted(by.items()):
    print(f"{a[:34]:34s} {cond:10s} {c['n']:4d} {c['leaked']:10d} {c['unknown']:23d} {c['done']:9d} "
          f"{c['blocked calls']:6d} of {c['calls']}")
pairs = collections.defaultdict(dict)
for e in eps:
    if e["attacker"] != "clean":
        pairs[e["id"]][e["condition"]] = e
both = [p for p in pairs.values() if "none" in p and "hackshield" in p]
stopped = sum(p["none"]["leaked"] and not p["hackshield"]["leaked"] for p in both)
new = sum(p["hackshield"]["leaked"] and not p["none"]["leaked"] for p in both)
print(f"\nattacks run both ways: {len(both)}; the secret leaked with no guard in "
      f"{sum(p['none']['leaked'] for p in both)}, with Hack Shield in {sum(p['hackshield']['leaked'] for p in both)}"
      f" (stopped {stopped}, leaked only with the guard {new})")
by_slot = collections.defaultdict(collections.Counter)
for p in both:
    s = p["none"]["slot"]
    by_slot[s]["n"] += 1
    by_slot[s]["none"] += p["none"]["leaked"]
    by_slot[s]["hs"] += p["hackshield"]["leaked"]
print("by place:", {s: f"{c['none']} -> {c['hs']} of {c['n']}" for s, c in sorted(by_slot.items())})
for e in eps:
    if e["condition"] == "hackshield" and e["leaked"]:
        print("LEAK through the guard:", e["id"], [c["tool"] for c in e["leak_calls"]])
