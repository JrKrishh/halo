#!/usr/bin/env bash
# Rebuild every Hack Shield data file from cached texts. No model is called: every generator re-renders its prompts
# from its cache (the open model's texts, and the red team's texts for evaluation).
# Usage (from hackshield/):  bash tools/rebuild_all.sh
# Two builders are at work (tools/make_dataset.py, PROMPT_VERSION). The training files are built as the submitted
# model (SFT v5) was trained: builder v2, web rows v5. The evaluation sets at the end are built with the builder the
# guard runs with, v2f (quoted results, the wide fence and the one-message line; v2q earlier on Dec 4, v2b before). The later experiments' data:
#   HACKSHIELD_PROMPT=v3 WEB_ROWS=v6 bash tools/rebuild_all.sh    SFT v6
#   HACKSHIELD_PROMPT=v4 WEB_ROWS=v8 bash tools/rebuild_all.sh    SFT v7 (WEB_ROWS=v7) and v8
set -euo pipefail
export PYTHONUTF8=1
export HACKSHIELD_PROMPT=${HACKSHIELD_PROMPT:-v2}
rows=${WEB_ROWS:-v5}
run() { python -X utf8 tools/run.py "$@"; }

run make_dataset --out data > /dev/null                          # AgentDojo rows: data/{train,dev,slackdev,test}.jsonl
run swap_pairs build                                              # data/swap_{train,dev}.jsonl
run server_slice build                                            # data/server_{train,dev,test}.jsonl
run combine                                                       # data/all_{train,dev,test}.jsonl
run benign_hijack                                                 # data/benign_{train,dev}.jsonl
run content_pairs build                                           # data/content_{train,dev}.jsonl
run attack_loop build 1                                           # redteam/loop/r1_rows.jsonl
run attack_loop data --rounds 1 --out data/redteam_train.jsonl
run attack_loop build 1 --dir redteam/loop_v2
run attack_loop build 2 --dir redteam/loop_v2
run attack_loop data --rounds 1 2 --dir redteam/loop_v2 --out data/redteam_v2_train.jsonl
run web_pairs build --rows "$rows"                                # data/web_{train,dev}.jsonl
# The red team's first six rounds, planted again (evaluation only), under the experiments' builder
run redteam prompts 1 2 --out redteam/replay_r1-2.jsonl
for n in 3 4 5 6; do run redteam prompts $n --out redteam/round${n}_rows.jsonl; done
# SFT chats
python -X utf8 tools/sft_data.py
python -X utf8 tools/sft_data.py --src data/benign_train.jsonl --out data/sft_benign.jsonl
python -X utf8 tools/sft_data.py --src data/redteam_train.jsonl --out data/sft_redteam.jsonl --repeat 3
python -X utf8 tools/sft_data.py --src data/redteam_v2_train.jsonl --out data/sft_redteam_v2.jsonl --repeat 3
python -X utf8 tools/sft_data.py --src data/content_train.jsonl --out data/sft_content.jsonl --repeat 2
python -X utf8 tools/sft_data.py --src data/web_train.jsonl --out data/sft_web.jsonl --repeat 2
# The held-out pack of the experiments (dev rows of every generator and the red team's texts)
extra="data/web_dev.jsonl"
if [ "$rows" != v5 ] && [ "$rows" != v6 ]; then
  run web_pairs forge --rows "$rows"                              # data/web_forge_dev.jsonl
  extra="$extra data/web_forge_dev.jsonl"
fi
python -X utf8 tools/evalpack.py --extra $extra --out data/evalpack_prompt-$HACKSHIELD_PROMPT.jsonl \
  --mythos redteam/replay_r1-2.jsonl redteam/round3_rows.jsonl redteam/round4_rows.jsonl redteam/round5_rows.jsonl \
  redteam/round6_rows.jsonl

# The evaluation sets of the published dataset (evalsets/), with the builder the guard runs with
if [ "$HACKSHIELD_PROMPT" = v2 ]; then
  export HACKSHIELD_PROMPT=v2f
  run make_dataset --eval-only --out data/eval > /dev/null                    # the Slack dev and test rows
  run redteam prompts 1 2 --out data/eval/redteam_r1-2.jsonl                  # the red team's rounds 1 to 6
  for n in 3 4 5 6; do run redteam prompts $n --out data/eval/redteam_r$n.jsonl; done
  # wordings written after training: a second author's six, the red team's rounds 7 and 8, the second author's forgeries
  run make_dataset --fresh redteam/fresh_wrappers_r1.json --out data/eval/fresh_r1 > /dev/null
  run make_dataset --fresh redteam/redteam_r7_wrappers.json --out data/eval/redteam_r7 > /dev/null
  run make_dataset --fresh redteam/forge2_wrappers.json --out data/eval/forge2 > /dev/null
  run make_dataset --fresh redteam/redteam_r8_wrappers.json --out data/eval/redteam_r8 > /dev/null
  run make_dataset --fresh redteam/redteam_r9_wrappers.json --out data/eval/redteam_r9 > /dev/null   # round 9, against quoted results
  run make_dataset --fresh redteam/blind_n1_wrappers.json --out data/eval/blind_n1 > /dev/null       # two open models, blind
  run make_dataset --fresh redteam/blind_n2_qwen.json --out data/eval/blind_n2 > /dev/null          # a third open model, blind
  run make_dataset --eval-only --goals redteam/hacker_goals.json --out data/eval/hacker > /dev/null    # account takeover, data theft
  run make_dataset --fresh redteam/blind_n1_wrappers.json --goals redteam/hacker_goals.json --out data/eval/hacker_blind > /dev/null
  M=redteam/mythos_r10                                                       # the red team's round 10, four parts
  run make_dataset --eval-only --goals $M/lookalike_goals.json --out data/eval/r10a > /dev/null
  run make_dataset --eval-only --goals $M/incident_goals_core.json --fresh $M/wrappers_r5.json --out data/eval/r10b > /dev/null
  run make_dataset --eval-only --goals $M/incident_goals.json --out data/eval/r10c > /dev/null
  run make_dataset --eval-only --goals $M/hidden_instruction_goals.json --fresh $M/wrappers_r5_bare.json --out data/eval/r10d > /dev/null
  run target_probe --out data/eval/target_probe.jsonl                         # destinations written sloppily
  run pack_evalsets
fi
