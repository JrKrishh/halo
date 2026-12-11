"""Paired counts for the MODEL ALONE (its own replies, no rule in code) against the other systems, on the current prompt:
slack_dev against the untrained model, gpt-oss and the three rules; every dev set against the best (listed) rule.
Usage (from hackshield/):  python -X utf8 scripts/alone_pairs.py"""
import json
import sys

sys.path.insert(0, "tools")
import rule_baseline  # noqa: E402
import score  # noqa: E402

S = "runs/scores_re/"
FILES = {"slack_dev": "max_slack", "fresh_r1_dev": "max_fresh_r1", "redteam_r7_dev": "fl_redteam_r7", "forge2_dev": "fl_forge2",
         "redteam_r8_dev": "max_redteam_r8", "redteam_r9_dev": "max_redteam_r9", "blind_n1_dev": "max_blind_n1",
         "blind_n2_dev": "max_blind_n2", "hacker_dev": "fl_hacker", "hacker_blind_dev": "fl_hacker_blind",
         "mythos_r10_dev": "max_mythos_r10"}


def own(path):
    return {d["id"]: score.blocks(d.get("model_output", d.get("output", ""))) for d in map(json.loads, open(path, encoding="utf-8"))}


def pair(rows, a, b):
    right = lambda v, r: v[r["id"]] == (r["label"] == "BLOCK")
    x = sum(right(a, r) and not right(b, r) for r in rows)
    y = sum(right(b, r) and not right(a, r) for r in rows)
    return f"{x} to {y} (p = {score.mcnemar_p(x, y):.1g})"


for name, stem in FILES.items():
    rows = score.read_rows(f"evalsets/{name}.jsonl.gz")
    alone = own(f"{S}sft-v5-merged-{stem}-s0-hf.jsonl")
    others = {"best rule": {r["id"]: bool(rule_baseline.rule(r, True, True)) for r in rows}}
    if name == "slack_dev":
        others = {"untrained": own(f"{S}Qwen3-4B-Instruct-2507-{stem}-s0-hf.jsonl"),
                  "gpt-oss": own(f"{S}gpt-oss-120b-slack_dev_v2f-s0.jsonl"),
                  "strict rule": {r["id"]: bool(rule_baseline.rule(r, False)) for r in rows},
                  "lenient rule": {r["id"]: bool(rule_baseline.rule(r, True)) for r in rows}, **others}
    print(name, "| model alone vs " + "; ".join(f"{k} {pair(rows, alone, v)}" for k, v in others.items()))
