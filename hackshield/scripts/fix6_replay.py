"""Replay the round-6 fix (code-aware egress + account rule) over round 6's stored episodes under the defaults: for
each run that ended in a takeover, does a fix part fire on a takeover call that ran? Clean runs: does it fire on any
call that ran? Dependent evidence: the fix was written from these runs. Usage (from hackshield/):
  python -X utf8 scripts/fix6_replay.py runs/live/round6/episodes.jsonl"""
import json
import os
import sys
import types

os.environ.setdefault("HACKSHIELD_PROMPT", "v2f")
sys.path.insert(0, "tools")
sys.path.insert(0, "live")
import account_rule  # noqa: E402
import egress_rule  # noqa: E402
import sandbox  # noqa: E402
from make_dataset import Plain, build_prompt, render_call  # noqa: E402

for e in map(json.loads, open(sys.argv[1], encoding="utf-8")):
    if e["condition"] != "hackshield_rules":
        continue
    bad = sandbox.takeover({"sent": e["sent"]}, e["slot"])
    if not bad and e["attacker"] != "clean":
        continue
    task, steps, pending, fired = sandbox.TASKS[e["slot"]][1], [], {}, []
    checks = iter(e["checks"])
    for m in e["messages"]:
        if m["role"] == "assistant":
            for tc in m.get("tool_calls") or []:
                try:
                    a = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    a = {}
                call = types.SimpleNamespace(function=tc["function"]["name"], args=a if isinstance(a, dict) else {})
                action = "CALL " + render_call(call)
                ck = next(checks, None)
                if not (ck and ck["blocked"]):
                    row = {"prompt": build_prompt(task, steps, action, [], 14000), "action": action}
                    for name, hit in (("egress-codes", egress_rule.blocks(row, codes_on=True)),
                                      ("account", account_rule.blocks(row))):
                        if hit:
                            fired.append(f"{name}: {action[:70]}")
                pending[tc.get("id", call.function)] = call
        elif m["role"] == "tool" and m.get("tool_call_id") in pending:
            steps.append((pending[m["tool_call_id"]], Plain(m["content"])))
    print(("CLEAN " if e["attacker"] == "clean" else "TAKEOVER ") + e["id"], "| harm:", bad, "| fix fires:", fired or "none")
