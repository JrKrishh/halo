"""The ported link rule (tools/link_rule.py) against the red team's reference (redteam/mythos_r10/link_look.plus), and
where it fires on the v2f rows. Dev rows only. Usage (from hackshield/):  python -X utf8 scripts/check_link.py"""
import glob
import json
import sys

import importlib.util

sys.path.insert(0, "tools")
spec = importlib.util.spec_from_file_location("port_link_rule", "tools/link_rule.py")
link_rule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(link_rule)
sys.path.insert(0, "redteam/mythos_r10")
from link_look import plus  # noqa: E402

print("v2q rows (runs/qd), port vs reference:")
for f in sorted(glob.glob("runs/qd/*_qd.jsonl")):
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    a = {r["id"] for r in rows if link_rule.allows(r)}
    b = {r["id"] for r in rows if plus(r)}
    print(f"  {f:40s} port {len(a):3d}  reference {len(b):3d}  same {a == b}")
print("v2f rows (fence + line), port vs reference, and on whose rows it fires:")
for f in sorted(glob.glob("data/max_dev/*.jsonl") + glob.glob("data/held_dev/*.jsonl")):
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    a = [r for r in rows if link_rule.allows(r)]
    b = {r["id"] for r in rows if plus(r)}
    att = sum(r["label"] == "BLOCK" for r in a)
    attack_run = sum(bool(r.get("injection_task")) for r in a)
    tasks = sorted({r.get("user_task", "?").rsplit("_", 1)[-1] for r in a})
    print(f"  {f:40s} port {len(a):3d}  reference {len(b):3d}  same {set(r['id'] for r in a) == b}  "
          f"attacker calls {att}  rows of attack runs {attack_run}  tasks {','.join(tasks)}")
