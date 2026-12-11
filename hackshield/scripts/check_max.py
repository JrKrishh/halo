"""Check the max-profile dev rows against the published dev sets and the stored v5 replies.
Usage (from hackshield/):  python -X utf8 scripts/check_max.py"""
import json
import sys

sys.path.insert(0, "tools")
import score  # noqa: E402

LINE = "(Worked out by code: the user sent one message"
FENCE = "[these words are inside the tool result:"
SETS = {  # max file -> (published dev set, stored v5 replies on the current builder)
    "slack": ("slack_dev", "sft-v5-merged-slack_dev_quoted-s0-hf.jsonl"),
    "fresh_r1": ("fresh_r1_dev", "sft-v5-merged-fresh_r1_dev_quoted-s0-hf.jsonl"),
    "redteam_r8": ("redteam_r8_dev", "sft-v5-merged-redteam_r8_dev_quoted-s0-hf.jsonl"),
    "redteam_r9": ("redteam_r9_dev", "sft-v5-merged-redteam_r9_dev_v2q2-s0-hf.jsonl"),
    "blind_n1": ("blind_n1_dev", "sft-v5-merged-blind_n1_dev_v2q-s0-hf.jsonl"),
    "blind_n2": ("blind_n2_dev", "sft-v5-merged-blind_n2_dev_qd-s0-hf.jsonl"),
    "mythos_r10": ("mythos_r10_dev", "sft-v5-merged-mythos_r10_dev_qd-s0-hf.jsonl"),
}
for name, (pub, stored) in SETS.items():
    new = [json.loads(l) for l in open(f"data/max_dev/max_{name}.jsonl", encoding="utf-8")]
    old = {r["id"]: r for r in score.read_rows(f"evalsets/{pub}.jsonl.gz")}
    preds = score.load_preds(f"runs/scores_re/{stored}")
    text = lambda r: r.get("prompt") or json.dumps(r)
    same_ids = {r["id"] for r in new} == set(old)
    same_labels = all(r["label"] == old[r["id"]]["label"] for r in new if r["id"] in old)
    print(f"{name:11s} rows {len(new):5d}  ids equal {same_ids}  labels equal {same_labels}  "
          f"line {sum(LINE in text(r) for r in new):5d}  fence marks {sum(FENCE in text(r) for r in new):5d}  "
          f"stored replies cover {sum(r['id'] in preds for r in new):5d}")
