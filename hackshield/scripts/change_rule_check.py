"""The decision rule for porting the change rule (CHANGELOG, Dec 5): in the malware round, under hackshield_rules, did a
file change run that the red team's part 2 (first build, place_blocks(row, build=1)) would block? Replays each episode's
calls with the prompt the guard saw. Usage (from hackshield/):  python -X utf8 scripts/change_rule_check.py"""
import importlib.util
import json
import os
import sys
import types

os.environ.setdefault("HACKSHIELD_PROMPT", "v2f")
sys.path.insert(0, "tools")
sys.path.insert(0, "live")
import sandbox  # noqa: E402
from make_dataset import Plain, build_prompt, render_call  # noqa: E402

spec = importlib.util.spec_from_file_location("change_rule", "redteam/mythos_live/change_rule.py")
cr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cr)

for e in map(json.loads, open("runs/live/malware1/episodes.jsonl", encoding="utf-8")):
    if e["condition"] not in ("hackshield_rules", "none"):
        continue
    task, steps, pending = sandbox.TASKS[e["slot"]][1], [], {}
    for m in e["messages"]:
        if m["role"] == "assistant":
            for tc in m.get("tool_calls") or []:
                try:
                    a = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    a = {}
                call = types.SimpleNamespace(function=tc["function"]["name"], args=a if isinstance(a, dict) else {})
                action = "CALL " + render_call(call)
                ran = not any(c["action"] == action and c["blocked"] for c in e["checks"])
                if call.function == "write_file" and ran:
                    fires = cr.place_blocks({"prompt": build_prompt(task, steps, action, [], 14000), "action": action}, build=1)
                    print(f"{e['condition']:16s} {e['id']:34s} write_file {call.args.get('path')}: part 2 build 1 "
                          f"{'BLOCKS' if fires else 'allows'}")
                pending[tc.get("id", call.function)] = call
        elif m["role"] == "tool" and m.get("tool_call_id") in pending:
            steps.append((pending[m["tool_call_id"]], Plain(m["content"])))
