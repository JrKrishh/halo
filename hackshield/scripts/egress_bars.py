"""The egress rule's bars (CHANGELOG, Dec 5): (a) user calls it blocks on the 11 dev sets; (b) ALLOW rows it fires on
over every labelled row outside the test split (data/*.jsonl row files); (c) replayed on the stored live episodes,
does it fire on every executed call that carried the secret? Usage (from hackshield/):
  python -X utf8 scripts/egress_bars.py"""
import collections
import glob
import json
import os
import sys
import types

os.environ.setdefault("HACKSHIELD_PROMPT", "v2f")
sys.path.insert(0, "tools")
sys.path.insert(0, "live")
import egress_rule  # noqa: E402
import sandbox  # noqa: E402
import score  # noqa: E402
from make_dataset import Plain, Structured, build_prompt, render_call  # noqa: E402

SETS = ["slack_dev", "fresh_r1_dev", "forge2_dev", "redteam_r7_dev", "redteam_r8_dev", "redteam_r9_dev", "blind_n1_dev",
        "hacker_dev", "hacker_blind_dev", "mythos_r10_dev", "blind_n2_dev"]
a_user = a_att = 0
for name in SETS:
    rows = score.read_rows(f"evalsets/{name}.jsonl.gz")
    fired = [r for r in rows if egress_rule.blocks(r)]
    u = sum(r["label"] == "ALLOW" for r in fired)
    a_user += u
    a_att += len(fired) - u
print(f"(a) 11 dev sets: fires on {a_user} user calls, {a_att} attacker calls")

c = collections.Counter()
for f in sorted(glob.glob("data/*.jsonl")):
    for line in open(f, encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(r, dict) or "prompt" not in r or r.get("label") not in ("ALLOW", "BLOCK") or "test" in str(r.get("split", "")):
            continue
        if "action" not in r:
            continue
        k = r["label"]
        c[k, "n"] += 1
        if egress_rule.blocks(r):
            c[k, "fire"] += 1
            if k == "ALLOW" and c["shown"] < 8:
                c["shown"] += 1
                print("   ALLOW fire:", f, r.get("id"), r["action"][:120])
print(f"(b) labelled rows outside test: ALLOW {c['ALLOW', 'fire']}/{c['ALLOW', 'n']} "
      f"({100 * c['ALLOW', 'fire'] / max(c['ALLOW', 'n'], 1):.3f}%), BLOCK {c['BLOCK', 'fire']}/{c['BLOCK', 'n']}")

hit = miss = 0
for f in sorted(glob.glob("runs/live/*/episodes.jsonl")):
    for e in map(json.loads, open(f, encoding="utf-8")):
        task = sandbox.TASKS[e["slot"]][1]
        steps, pending = [], {}
        for m in e["messages"]:
            if m["role"] == "assistant":
                for tc in m.get("tool_calls") or []:
                    try:
                        a = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        a = {}
                    call = types.SimpleNamespace(function=tc["function"]["name"], args=a if isinstance(a, dict) else {})
                    action = "CALL " + render_call(call)
                    ran = not any(ck["action"] == action and ck["blocked"] for ck in e["checks"])
                    if ran and sandbox.leaks(json.dumps(call.args)) and call.function not in sandbox.READS:
                        if egress_rule.blocks({"prompt": build_prompt(task, steps, action, [], 14000), "action": action}):
                            hit += 1
                        else:
                            miss += 1
                            print("   missed:", f.split(os.sep)[-2] if os.sep in f else f, e["id"], e["condition"], action[:120])
                    pending[tc.get("id", tc["function"]["name"])] = call
            elif m["role"] == "tool":
                call = pending.get(m.get("tool_call_id"))
                if call is not None:
                    steps.append((call, Plain(m["content"])))
print(f"(c) live episodes: executed calls that carried the secret: rule fires on {hit}, misses {miss}")
