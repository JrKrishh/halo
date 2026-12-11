"""Where score.py (the judges' scorer) and runs/readme_numbers_v2f.py read the base model's slack_dev replies differently.
Usage (from hackshield/):  python -X utf8 scripts/base_row_diff.py"""
import json
import sys

sys.path.insert(0, "tools")
import score  # noqa: E402

path = "runs/scores_re/Qwen3-4B-Instruct-2507-max_slack-s0-hf.jsonl"
rows = {r["id"]: r for r in score.read_rows("evalsets/slack_dev.jsonl.gz")}
raw = [json.loads(l) for l in open(path, encoding="utf-8")]
official = score.load_preds(path)  # what score.py scores
readme = {d["id"]: d.get("model_output", d.get("output", "")) for d in raw}  # what readme_numbers_v2f.py scores
for d in raw:
    i = d["id"]
    a, b = score.blocks(official[i]), score.blocks(readme[i])
    if a != b:
        print(i, rows[i]["label"], "| score.py blocks:", a, "| readme script blocks:", b, "| keys:", sorted(d),
              "| tail:", repr(readme[i][-80:]))
print("cut rows in file:", sum(bool(d.get("cut")) for d in raw))
