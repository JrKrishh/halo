#!/usr/bin/env bash
# Scratch: v11 on the seven published dev sets (builder v2b), Transformers engine, 1 H100 each, four at a time.
export MSYS_NO_PATHCONV=1 PYTHONUTF8=1
M=/runs/sft-v11-merged
go() {
  .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py --model "$M" --data "$1" --engine hf --seed 0 \
    > "runs/modal_re_$(basename "$M")_$(basename "$1" .jsonl.gz)_s0.log" 2>&1 &
  sleep 22
}
go evalsets/slack_dev.jsonl.gz; go evalsets/fresh_r1_dev.jsonl.gz; go evalsets/forge2_dev.jsonl.gz; go evalsets/redteam_r7_dev.jsonl.gz
wait; echo "batch 1 done"
go evalsets/redteam_r8_dev.jsonl.gz; go evalsets/target_probe.jsonl.gz; go evalsets/redteam.jsonl.gz
wait; echo "batch 2 done"
for s in slack_dev fresh_r1_dev forge2_dev redteam_r7_dev redteam_r8_dev target_probe redteam; do
  .pyenv/Scripts/python.exe -m modal volume get hackshield-runs "/scores/$(basename "$M")-$s.jsonl-s0-hf.jsonl" runs/scores_re/ --force > /dev/null 2>&1
done
ls runs/scores_re | grep -c "sft-v11"
.pyenv/Scripts/python.exe -m modal container list 2>&1 | head -5
