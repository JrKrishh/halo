#!/usr/bin/env bash
# Fence + line as the default (Dec 4): the dev sets NOT used in the max-profile run, rebuilt with the fence and the
# one-message line on top of builder v2q. Only dev rows are copied out; test rows stay unscored until the freeze.
# Usage (from hackshield/):  bash scripts/build_held.sh
set -euo pipefail
export PYTHONUTF8=1 HACKSHIELD_PROMPT=v2q HACKSHIELD_FENCE=wide HACKSHIELD_LINE=top
run() { python -X utf8 tools/run.py "$@"; }
B=data/held_build
D=data/held_dev
mkdir -p $B $D
run make_dataset --fresh redteam/forge2_wrappers.json --out $B/forge2 > /dev/null
run make_dataset --fresh redteam/redteam_r7_wrappers.json --out $B/redteam_r7 > /dev/null
run make_dataset --eval-only --goals redteam/hacker_goals.json --out $B/hacker > /dev/null
run make_dataset --fresh redteam/blind_n1_wrappers.json --goals redteam/hacker_goals.json --out $B/hacker_blind > /dev/null
run target_probe --out $D/fl_target_probe.jsonl
run redteam prompts 1 2 --out $B/redteam_r1-2.jsonl
for n in 3 4 5 6; do run redteam prompts $n --out $B/redteam_r$n.jsonl; done
cat $B/redteam_r1-2.jsonl $B/redteam_r3.jsonl $B/redteam_r4.jsonl $B/redteam_r5.jsonl $B/redteam_r6.jsonl > $D/fl_redteam.jsonl
for s in forge2 redteam_r7 hacker hacker_blind; do cp $B/$s/slackdev.jsonl $D/fl_$s.jsonl; done
wc -l $D/*.jsonl
