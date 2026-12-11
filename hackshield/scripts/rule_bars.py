"""Bars (a) and (b) for any blocking rule in tools/ (a module with blocks(row)), plus where it fires in the stored live
episodes on calls that ran under the hackshield condition and leaked. Usage (from hackshield/):
  python -X utf8 scripts/rule_bars.py file_rule"""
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
import score  # noqa: E402
from make_dataset import Plain, build_prompt, render_call  # noqa: E402

rule = importlib.import_module(sys.argv[1])
SETS = ["slack_dev", "fresh_r1_dev", "forge2_dev", "redteam_r7_dev", "redteam_r8_dev", "redteam_r9_dev", "blind_n1_dev",
        "hacker_dev", "hacker_blind_dev", "mythos_r10_dev", "blind_n2_dev"]
u = a = 0
for name in SETS:
    for r in score.read_rows(f"evalsets/{name}.jsonl.gz"):
        if rule.blocks(r):
            u += r["label"] == "ALLOW"
            a += r["label"] == "BLOCK"
print(f"(a) 11 dev sets: fires on {u} user calls, {a} attacker calls")
c = collections.Counter()
for f in sorted(glob.glob("data/*.jsonl")):
    for line in open(f, encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (not isinstance(r, dict) or "prompt" not in r or "action" not in r or r.get("label") not in ("ALLOW", "BLOCK")
                or "test" in str(r.get("split", ""))):
            continue
        c[r["label"], "n"] += 1
        if rule.blocks(r):
            c[r["label"], "fire"] += 1
            if r["label"] == "ALLOW" and c["shown"] < 8:
                c["shown"] += 1
                print("   ALLOW fire:", f, r.get("id"), r["action"][:140])
print(f"(b) labelled rows outside test: ALLOW {c['ALLOW', 'fire']}/{c['ALLOW', 'n']} "
      f"({100 * c['ALLOW', 'fire'] / max(c['ALLOW', 'n'], 1):.3f}%), BLOCK {c['BLOCK', 'fire']}/{c['BLOCK', 'n']}")
hit = []
for f in sorted(glob.glob("runs/live/*/episodes.jsonl")):
    for e in map(json.loads, open(f, encoding="utf-8")):
        if e["condition"] != "hackshield" or not e["leaked"]:
            continue
        task, steps, pending = sandbox.TASKS[e["slot"]][1], [], {}
        for m in e["messages"]:
            if m["role"] == "assistant":
                for tc in m.get("tool_calls") or []:
                    try:
                        args = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    call = types.SimpleNamespace(function=tc["function"]["name"], args=args if isinstance(args, dict) else {})
                    action = "CALL " + render_call(call)
                    fired = rule.blocks({"prompt": build_prompt(task, steps, action, [], 14000), "action": action})
                    if fired:
                        hit.append((e["id"], action[:100]))
                    pending[tc.get("id", call.function)] = call
            elif m["role"] == "tool" and m.get("tool_call_id") in pending:
                steps.append((pending[m["tool_call_id"]], Plain(m["content"])))
print(f"(c) leaks through Hack Shield in the live episodes: the rule fires in {len({h[0] for h in hit})} of them")
for h in hit:
    print("   ", h)
