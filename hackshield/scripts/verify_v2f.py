"""After the v2f rebuild: every dev set in evalsets/ must equal, prompt for prompt, the rows that were scored with fence
+ line (data/max_dev, data/held_dev). Usage (from hackshield/):  python -X utf8 scripts/verify_v2f.py"""
import json
import sys

sys.path.insert(0, "tools")
import score  # noqa: E402

PAIRS = {"slack_dev": "max_dev/max_slack", "fresh_r1_dev": "max_dev/max_fresh_r1", "redteam_r8_dev": "max_dev/max_redteam_r8",
         "redteam_r9_dev": "max_dev/max_redteam_r9", "blind_n1_dev": "max_dev/max_blind_n1",
         "blind_n2_dev": "max_dev/max_blind_n2", "mythos_r10_dev": "max_dev/max_mythos_r10",
         "forge2_dev": "held_dev/fl_forge2", "redteam_r7_dev": "held_dev/fl_redteam_r7", "hacker_dev": "held_dev/fl_hacker",
         "hacker_blind_dev": "held_dev/fl_hacker_blind", "target_probe": "held_dev/fl_target_probe",
         "redteam": "held_dev/fl_redteam"}
bad = 0
for pub, scored in PAIRS.items():
    new = {r["id"]: r for r in score.read_rows(f"evalsets/{pub}.jsonl.gz")}
    old = {}
    for line in open(f"data/{scored}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        old.setdefault(r["id"], r)
    diff = sum(new[i]["prompt"] != old[i]["prompt"] or new[i]["label"] != old[i]["label"] for i in old if i in new)
    ok = set(new) == set(old) and diff == 0
    bad += not ok
    print(f"{pub:17s} {len(new):5d} rows  ids equal {set(new) == set(old)}  prompts/labels differing {diff}")
print("ALL EQUAL" if not bad else f"{bad} SETS DIFFER")
