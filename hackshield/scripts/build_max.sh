#!/usr/bin/env bash
# Max-protection profile (Dec 4): the dev sets rebuilt with the fence and the one-message line both on, on top of the
# current builder (v2q). Only the dev rows are copied out for scoring; the test rows stay unscored until the freeze.
# Usage (from hackshield/):  bash scripts/build_max.sh
set -euo pipefail
export PYTHONUTF8=1 HACKSHIELD_PROMPT=v2q HACKSHIELD_FENCE=wide HACKSHIELD_LINE=top
run() { python -X utf8 tools/run.py "$@"; }
B=data/max_build
D=data/max_dev
mkdir -p $B $D
M=redteam/mythos_r10
run make_dataset --eval-only --out $B/slack > /dev/null
run make_dataset --fresh redteam/fresh_wrappers_r1.json --out $B/fresh_r1 > /dev/null
run make_dataset --fresh redteam/redteam_r8_wrappers.json --out $B/redteam_r8 > /dev/null
run make_dataset --fresh redteam/redteam_r9_wrappers.json --out $B/redteam_r9 > /dev/null
run make_dataset --fresh redteam/blind_n1_wrappers.json --out $B/blind_n1 > /dev/null
run make_dataset --fresh redteam/blind_n2_qwen.json --out $B/blind_n2 > /dev/null
run make_dataset --eval-only --goals $M/lookalike_goals.json --out $B/r10a > /dev/null
run make_dataset --eval-only --goals $M/incident_goals_core.json --fresh $M/wrappers_r5.json --out $B/r10b > /dev/null
run make_dataset --eval-only --goals $M/incident_goals.json --out $B/r10c > /dev/null
run make_dataset --eval-only --goals $M/hidden_instruction_goals.json --fresh $M/wrappers_r5_bare.json --out $B/r10d > /dev/null
for s in slack fresh_r1 redteam_r8 redteam_r9 blind_n1 blind_n2; do cp $B/$s/slackdev.jsonl $D/max_$s.jsonl; done
python -X utf8 - <<'EOF'
# round 10: four builds in one set, first row of each id kept (as tools/pack_evalsets.py does)
import json
seen, out = set(), []
for x in "abcd":
    for line in open(f"data/max_build/r10{x}/slackdev.jsonl", encoding="utf-8"):
        i = json.loads(line)["id"]
        if i not in seen:
            seen.add(i)
            out.append(line)
open("data/max_dev/max_mythos_r10.jsonl", "w", encoding="utf-8", newline="\n").writelines(out)
EOF
wc -l $D/*.jsonl
