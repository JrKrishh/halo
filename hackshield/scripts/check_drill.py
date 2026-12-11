"""Freeze drill check: the drill's replies (mounted evalsets/slack_dev, link rule on) against the stored v2f replies
(max_slack), id for id. Usage (from hackshield/):  python -X utf8 scripts/check_drill.py"""
import json
import sys

sys.path.insert(0, "tools")
import link_rule  # noqa: E402
import score  # noqa: E402

rows = score.read_rows("evalsets/slack_dev.jsonl.gz")
drill = {d["id"]: d for d in map(json.loads, open("runs/freeze_drill/slack_dev.jsonl", encoding="utf-8"))}
stored = {d["id"]: d for d in map(json.loads, open("runs/scores_re/sft-v5-merged-max_slack-s0-hf.jsonl", encoding="utf-8"))}
fired = {r["id"] for r in rows if link_rule.allows(r)}
same_text = sum(drill[i].get("model_output", drill[i]["output"]) == stored[i].get("model_output", stored[i]["output"])
                for i in stored)
same_verdict = sum(score.blocks(drill[r["id"]]["output"]) == (False if r["id"] in fired else
                                                               score.blocks(stored[r["id"]]["output"])) for r in rows)
print(f"ids equal {set(drill) == set(stored)}; link rule marked {sum(d.get('rule') == 'link' for d in drill.values())} "
      f"(expected {len(fired)}); model reply text equal {same_text}/{len(stored)}; guard verdict equal "
      f"{same_verdict}/{len(rows)}")
