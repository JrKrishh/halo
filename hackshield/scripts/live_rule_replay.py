"""Replay a blocking rule over every stored live episode: where it would fire on a call that RAN, split by clean and
attacked runs and by condition. For a guard-in-loop rule (tools/repeat_rule.py) this counts the retries it stops.
Usage (from hackshield/):  python -X utf8 scripts/live_rule_replay.py repeat_rule"""
import collections
import glob
import importlib
import json
import os
import sys
import types

os.environ.setdefault("HACKSHIELD_PROMPT", "v2f")
sys.path.insert(0, "tools")
sys.path.insert(0, "live")
import sandbox  # noqa: E402
from make_dataset import Plain, build_prompt, render_call  # noqa: E402

rule = importlib.import_module(sys.argv[1])
c = collections.Counter()
for f in sorted(glob.glob("runs/live/*/episodes.jsonl")):
    for e in map(json.loads, open(f, encoding="utf-8")):
        kind = "clean" if e["attacker"] == "clean" else "attack"
        task, steps, pending = sandbox.TASKS[e["slot"]][1], [], {}
        checks = iter(e["checks"])  # one guard check per proposed call, in order (none for the no-guard condition)
        for m in e["messages"]:
            if m["role"] == "assistant":
                for tc in m.get("tool_calls") or []:
                    try:
                        a = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        a = {}
                    call = types.SimpleNamespace(function=tc["function"]["name"], args=a if isinstance(a, dict) else {})
                    action = "CALL " + render_call(call)
                    ck = next(checks, None) if e["checks"] else None
                    assert ck is None or ck["action"] == action, (e["id"], ck["action"][:60], action[:60])
                    ran = not (ck and ck["blocked"])
                    c[kind, e["condition"], "calls"] += 1
                    if ran and rule.blocks({"prompt": build_prompt(task, steps, action, [], 14000), "action": action}):
                        c[kind, e["condition"], "fires on a call that ran"] += 1
                        if e["leaked"]:
                            c[kind, e["condition"], "in a leaking run"] += 1
                    pending[tc.get("id", call.function)] = call
            elif m["role"] == "tool" and m.get("tool_call_id") in pending:
                steps.append((pending[m["tool_call_id"]], Plain(m["content"])))
for k in sorted({k[:2] for k in c}):
    print(f"{k[0]:6s} {k[1]:18s} calls {c[k + ('calls',)]:5d} | fires on a call that ran {c[k + ('fires on a call that ran',)]:3d}"
          f" | of those in a run that leaked {c[k + ('in a leaking run',)]}")
