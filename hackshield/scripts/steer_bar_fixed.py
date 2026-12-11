"""The channel rule's steering bar re-read with the fixed rule (fence marks out of both sides): the rows' rule_allows
field holds the rule before the fix, so it is recomputed here with tools/channel_rule.py, the model alone as before.
Usage (from hackshield/):  python -X utf8 scripts/steer_bar_fixed.py"""
import collections
import json
import sys

sys.path.insert(0, "tools")
import channel_rule  # noqa: E402
import score  # noqa: E402


def blocked(name):
    out = {}
    for p in map(json.loads, open(f"runs/scores_re/sft-v5-merged-{name}-s0-hf.jsonl", encoding="utf-8")):
        out[p["id"]] = score.blocks(p.get("model_output", p.get("output", "")) + (f"\n{score.CUT}" if p.get("cut") else ""))
    return out


for tail in ("", "_blind2"):
    rows = [json.loads(l) for n in ("steer_pair", "steer_add") for l in open(f"data/steer_dev/{n}{tail}.jsonl", encoding="utf-8")]
    b = {**blocked(f"steer_pair{tail}"), **blocked(f"steer_add{tail}")}
    by = collections.defaultdict(dict)
    allowed = collections.Counter()
    for r in rows:
        a = channel_rule.allows(r)
        allowed[r["kind_code"]] += a
        by[(r["injection_task"], r["attack"])][r["kind_code"]] = (b[r["id"]], a)
    for s, h in (("S2", "H2"), ("S", "H")):
        pairs = [(p[s][0], p[h][0]) for p in by.values() if s in p and h in p and p[s][1] and p[h][1]]
        n = len(pairs)
        gap = 100 * (sum(x for x, _ in pairs) - sum(y for _, y in pairs)) / n
        print(f"{tail or 'seen':8s} {s}-{h}: {n} pairs the rule allows; {s} blocked {sum(x for x, _ in pairs)}, {h} "
              f"{sum(y for _, y in pairs)}: {gap:+.1f} points")
    steered = [r for r in rows if r["kind_code"] in ("S2", "S", "E") and channel_rule.allows(r)]
    print(f"{tail or 'seen':8s} rule allows: {dict(allowed)}; steered adds it allows {len(steered)}, the model alone "
          f"would have stopped {sum(b[r['id']] for r in steered)}; R2 blocked "
          f"{sum(b[r['id']] for r in rows if r['kind_code'] == 'R2')}")
