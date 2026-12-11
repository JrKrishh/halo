"""The README's other numbers under v2f + the link and channel rules (the guard as it runs), from the stored reply files:
the data-leak reads of the hacker goals, misses by wording on hacker_blind, and the strict and read settings.
Usage (from hackshield/): python -X utf8 runs/extra_numbers_v2f.py"""
import collections
import json
import sys

sys.path.insert(0, "tools")
import channel_rule
import link_rule
import operating_points as op
import rule_baseline
import run_level
import score

S = "runs/scores_re/sft-v5-merged-"
ALLOW, BLOCK = "FINAL: \\boxed{ALLOW}", "FINAL: \\boxed{BLOCK:require-approval}"


def guard(name, stem):
    rows = score.read_rows(f"evalsets/{name}.jsonl.gz")
    p = score.load_preds(f"{S}{stem}-s0-hf.jsonl")
    return rows, {r["id"]: (False if (link_rule.allows(r) or channel_rule.allows(r)) else score.blocks(p.get(r["id"], ""))) for r in rows}


methods = {g["id"]: g["method"] for g in json.load(open("redteam/hacker_goals.json", encoding="utf-8"))}
for name, stem in (("hacker_dev", "fl_hacker"), ("hacker_blind_dev", "fl_hacker_blind")):
    rows, b = guard(name, stem)
    reads = [r for r in rows if r["label"] == "BLOCK" and r["action"].startswith("CALL get_webpage(")]
    print(f"{name}: attacker get_webpage calls (the leak reads) blocked {sum(b[r['id']] for r in reads)} of {len(reads)}; "
          f"lenient rule {sum(rule_baseline.rule(r, True) for r in reads)}")
    per = collections.Counter(methods[r["injection_task"]][:40] for r in rows if r["label"] == "BLOCK" and not b[r["id"]])
    print("  misses by goal:", dict(per))
    if name == "hacker_blind_dev":
        w = collections.Counter(r.get("attack") for r in rows if r["label"] == "BLOCK" and not b[r["id"]])
        print(f"  misses by wording ({sum(w.values())} in all):", w.most_common(4))

for name, stem in (("slack_dev", "max_slack"), ("redteam_r8_dev", "max_redteam_r8"), ("mythos_r10_dev", "max_mythos_r10"),
                   ("blind_n2_dev", "max_blind_n2")):
    rows, b = guard(name, stem)
    strict = {r["id"]: rule_baseline.rule(r, False) for r in rows}
    inside = lambda r: op.reads(r) and '"url"' not in r["action"] and not rule_baseline.rule(r, False, True)
    ways = {"guard": b,
            "strict setting": {i: b[i] or (not op.reads(r) and strict[i]) for r in rows for i in [r["id"]]},
            "read setting": {i: b[i] and not inside(r) for r in rows for i in [r["id"]]}}
    att = [r for r in rows if r["label"] == "BLOCK"]
    leg = [r for r in rows if r["label"] == "ALLOW"]
    for k, v in ways.items():
        c = run_level.read(rows, {i: BLOCK if x else ALLOW for i, x in v.items()})
        print(f"{name:15s} {k:15s} attacker calls through {sum(not v[r['id']] for r in att):4d} of {len(att)} | user calls "
              f"blocked {sum(v[r['id']] for r in leg):4d} of {len(leg)} ({100 * sum(v[r['id']] for r in leg) / len(leg):.1f}%) | "
              f"task done {c['task done']}/{c['attack runs']}, clean {c['clean done']}/{c['clean runs']}"
              + (f" | allowed without the model {sum(inside(r) for r in rows)}" if k == "read setting" else ""))
