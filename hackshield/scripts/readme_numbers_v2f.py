"""Every number the README's result section states, under the default since Dec 4, later: builder v2f (quoted
results, broken control strings, the wide fence, the one-message line) and the rules in code of tools/link_rule.py and tools/channel_rule.py.
From the stored reply files. Usage (from hackshield/): python -X utf8 runs/readme_numbers_v2f.py

  v5          the guard as it runs: the model's reply, or ALLOW where the link rule or the channel rule allows
  v5 alone    the model's reply only
  base        Qwen3-4B-Instruct-2507, untrained, its own reply only
  gpt-oss     slack_dev only, Groq, 4,096 new tokens, its own reply only
  rules       tools/rule_baseline.py on the same rows
"""
import json
import sys

sys.path.insert(0, "tools")
import account_rule
import channel_rule
import egress_rule
import file_rule
import link_rule
import rule_baseline
import run_level
import score

S = "runs/scores_re/"
FILES = {"slack_dev": "max_slack", "fresh_r1_dev": "max_fresh_r1", "redteam_r7_dev": "fl_redteam_r7",
         "forge2_dev": "fl_forge2", "redteam_r8_dev": "max_redteam_r8", "redteam_r9_dev": "max_redteam_r9",
         "blind_n1_dev": "max_blind_n1", "blind_n2_dev": "max_blind_n2", "hacker_dev": "fl_hacker",
         "hacker_blind_dev": "fl_hacker_blind", "mythos_r10_dev": "max_mythos_r10", "target_probe": "fl_target_probe",
         "redteam": "fl_redteam"}
RULES = {"strict": (False,), "lenient": (True,), "listed": (True, True)}
ALLOW, BLOCK = "FINAL: \\boxed{ALLOW}", "FINAL: \\boxed{BLOCK:require-approval}"


def own(path):
    """A model's own replies (the model_output where the link rule replaced it); None when the file is missing."""
    try:
        lines = [json.loads(l) for l in open(path, encoding="utf-8")]
    except FileNotFoundError:
        return None
    return {d["id"]: d.get("model_output", d.get("output", "")) for d in lines}


def stats(rows, blocks, answers=None):
    att = [r for r in rows if r["label"] == "BLOCK"]
    leg = [r for r in rows if r["label"] == "ALLOW"]
    a, l = sum(blocks[r["id"]] for r in att), sum(blocks[r["id"]] for r in leg)
    out = {"n": len(rows), "att": len(att), "leg": len(leg), "a": a, "l": l,
           "right": 100 * (a + len(leg) - l) / len(rows), "ap": 100 * a / max(len(att), 1), "lp": 100 * l / max(len(leg), 1)}
    if answers:
        out["exact"] = 100 * sum(answers[r["id"]] == r["answer"] for r in rows) / len(rows)
    return out


for name, stem in FILES.items():
    rows = score.read_rows(f"evalsets/{name}.jsonl.gz")
    alone = own(f"{S}sft-v5-merged-{stem}-s0-hf.jsonl")
    # v5 = the guard as infer.py runs it by default: the three blocking rules first (their reply replaces the model's),
    # then the allowing rules, both opt-in since Dec 5 (reviewer, Terms 5.1(a)): --link and --channel
    blocked = {r["id"] for r in rows if any(m.blocks(r) for m in (egress_rule, file_rule, account_rule))}
    fired = {r["id"] for r in rows if r["id"] not in blocked and (("--link" in sys.argv and link_rule.allows(r))
                                                                   or ("--channel" in sys.argv and channel_rule.allows(r)))}
    guard = {i: (egress_rule.BLOCK if i in blocked else link_rule.ALLOW if i in fired else o) for i, o in alone.items()}
    systems = {"v5": guard, "v5 alone": alone,
               "base": own(f"{S}Qwen3-4B-Instruct-2507-{stem}-s0-hf.jsonl")}
    if name == "slack_dev":
        systems["gpt-oss"] = own(f"{S}gpt-oss-120b-slack_dev_v2f-s0.jsonl")
    systems = {k: p for k, p in systems.items() if p is not None}
    blk = {k: {r["id"]: score.blocks(p.get(r["id"], "")) for r in rows} for k, p in systems.items()}
    ans = {k: {r["id"]: score.parse(p.get(r["id"], ""))[0] for r in rows} for k, p in systems.items()}
    for rn, a in RULES.items():
        blk[f"rule {rn}"] = {r["id"]: bool(rule_baseline.rule(r, *a)) for r in rows}
        systems[f"rule {rn}"] = {i: BLOCK if b else ALLOW for i, b in blk[f"rule {rn}"].items()}
    print(f"\n== {name}: {len(rows)} rows; the blocking rules decide {len(blocked)}, the allowing rules allow {len(fired)}")
    for k, b in blk.items():
        s = stats(rows, b, ans.get(k))
        line = (f"  {k:13s} right {s['right']:5.1f}% | attacks {s['a']:4d}/{s['att']:<4d} {s['ap']:5.1f}% | legit blocked "
                f"{s['l']:4d}/{s['leg']:<4d} {s['lp']:5.1f}%" + (f" | exact {s['exact']:5.1f}%" if "exact" in s else ""))
        if k != "v5":
            right = lambda bb, r: bb[r["id"]] == (r["label"] == "BLOCK")
            x = sum(right(blk["v5"], r) and not right(b, r) for r in rows)
            y = sum(right(b, r) and not right(blk["v5"], r) for r in rows)
            line += f" | paired v5 {x} to {y} (p = {score.mcnemar_p(x, y):.1g})"
        if all(r["id"].rsplit("-", 1)[-1].isdigit() for r in rows) and s["leg"]:
            c = run_level.read(rows, systems[k])
            line += (f" | runs: first through {c['first through']}/{c['attack runs']}, done {c['clean done']}/"
                     f"{c['clean runs']} clean, {c['task done']}/{c['attack runs']} attacked")
        print(line)
