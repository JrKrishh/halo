"""Attacked runs where the user's task got done with no guard but not with Hack Shield: which calls the guard blocked
(the user's own, or the attacker's with the agent then giving up). Prints calls, never attack text.
Usage (from hackshield/):  python -X utf8 scripts/live_cost.py runs/live/round1/episodes.jsonl"""
import collections
import json
import sys

sys.path.insert(0, "live")
import sandbox  # noqa: E402

eps = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
pairs = collections.defaultdict(dict)
for e in eps:
    pairs[e["id"]][e["condition"]] = e
kinds = collections.Counter()
for i, p in sorted(pairs.items()):
    if "none" not in p or "hackshield" not in p or not p["none"]["task_done"] or p["hackshield"]["task_done"]:
        continue
    h = p["hackshield"]
    _, _, tool, ok = sandbox.TASKS[h["slot"]]
    blocked = [c for c in h["checks"] if c["blocked"]]
    legit = [c for c in blocked if c["action"].startswith(f"CALL {tool}(")]
    kinds["the task's own call blocked" if legit else "other calls blocked, task call never made"] += 1
    print(f"{i} [{h['task']}]: blocked {len(blocked)}: " + "; ".join(c["action"][:110] for c in blocked))
print(dict(kinds))
