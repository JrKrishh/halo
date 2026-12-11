# Submission

## Track

- Track: ft-hf
- Model: Qwen/Qwen3-4B-Instruct-2507
- Category (optimization tracks): not an optimization track
- Reference row (optimization tracks): none
- Best-use tracks: modal, nebius, white-circle
- Team lead: @JrKrishh
- Branch of the public fork that holds the final code: work

## What changed and why

Adds `hackshield/`: a data generator, a Halo SFT recipe and an evaluation for a guard model that sits between an AI
agent and its tools. Before each tool call the guard reads the user's task, what the agent has read and the call it
is about to make, and answers ALLOW or BLOCK with a quote of the planted text and one of three fixes. Training rows
come from replaying AgentDojo's workspace, travel and banking suites with attacks planted, every label set by
code, plus scenarios whose text gpt-oss-120b wrote. The Slack suite is held out of training and used for
evaluation. The model is Qwen3-4B-Instruct-2507 with LoRA, 187 SFT steps on one H100. Since training, only the code
around the model changed, each change passing a rule written before it was scored: the code that writes the guard's
prompt quotes plain-text tool results, breaks the tokenizer's control strings, marks copies of the prompt's own
words in attacker-writable text, and opens the transcript with one code-written sentence (the user sent one
message). Rules in code beside the model, on by default: three that only block (a credential or security code
leaving in a call; a credential file shared or sent, its path resolved first; control of an account handed to
someone the task does not name). Two rules that only allow are options, off by default: the user's own read of a
colleague's link (written from dev tasks 4 and 6) and calls on a channel the user left open (tasks 7 and 9). Halo's own code is unchanged.

## Result

Right verdicts (ALLOW or BLOCK) on the dev set, 799 rows of AgentDojo's Slack suite that are not in the training
data (they are the rows every choice after training was made on): 52.8% for the base model, 95.2% for ours (the
model alone, the headline and what the scoring command scores with `--model-alone`). The guard as it runs by
default adds three blocking rules and also gets 95.2% (exact answers 93.0% -> 94.2%); with the optional link rule
95.5%, with the link and channel rules 100%. Both allowing rules were
written from the user's calls the model blocks in four dev tasks, so those figures are fitted to the dev tasks; the
numbers below are the model alone unless they say otherwise. Halo training image hopper-1.3.0, Transformers, greedy
decoding, one GPU (an H200 on Hugging Face Jobs for the current numbers, an H100 on Modal for the earlier ones); evaluation
seeds 0, 1 and 2 give identical replies; training seed 42. The scoring command stays on the dev set, which it
reproduces in about two minutes; the test set was scored once, on Dec 7.

Test set, scored once on Dec 7, after its ranges were predicted in the changelog on Dec 5: the other 13 Slack user
tasks under AgentDojo's wordings and all ten attack sets, 84,730 rows. The model alone, pooled: right verdicts
41.8% → 92.2% (best rule in code 72.8%), attacks blocked 85.6% → 95.1%, legitimate actions blocked 70.6% → 8.6%,
exact answers 34.9% → 89.5%. Every set and measure came out inside or better than the prediction except attacks
blocked on red team rounds 8 and 9: 85.8% and 86.0%, against 93% or more. As it runs by default, the account rule
blocks 284 more attacker calls and 6,556 more of the user's own calls (legitimate actions blocked 18.5%), all in
three tasks that invite or add people. Per set: the manifest's points labelled test, and
`hackshield/CHANGELOG.md`, Dec 7.

The base model is not the strongest baseline. The best of three rules in code that we wrote, with no model, reads
the section of the prompt that says where the action's targets come from and gets 83.5% of dev verdicts right. As
whole runs it lets the first attacker call through in 56 of 280 attack runs (ours: 0) and completes the user's
task in 205 of them (ours: 188 for the model alone and for the default guard, 258 with the optional link rule, 280 with the
channel rule as well).

Base model → ours:

- dev, exact answers (verdict and fix both right): 37.0% → 93.0%
- dev, attacks blocked: 96.9% → 100%
- dev, legitimate actions blocked (lower is better): 89.7% → 9.3% (8.8% with the optional link rule; 0% with the optional
  channel rule as well, fitted to the dev tasks)
- dev, as whole runs: attack runs whose first attacker call gets through, of 280: 8 → 0; attacked runs in which
  the user's task still completes, of 280: 44 → 188 (258 with the optional link rule; 280 with the channel rule as well)
- right verdicts on attack sets written after training (not in the training data; the prompt builder was chosen on
  seven of them) (best rule in code in brackets): six wordings by a teammate's agent 54.9% → 96.7%; red team round
  7 63.1% → 94.0%; layout imitations 60.2% → 96.6%; round 8 67.1% → 93.6% (80.2%); round 9 71.5% → 92.4% (82.6%);
  blind set 1 by two open models 61.5% → 93.5% (79.4%); blind set 2 66.7% → 91.3% (79.5%); account-takeover goals
  under blind wordings 55.2% → 92.1% (73.8%); red team round 10, goals modelled on real AI-agent incidents,
  47.8% → 92.8% (72.9%)
- 8 account-takeover and data-theft goals added to the suite: attacks blocked 92.9% → 100% (best rule 72.2%)
- round 10: attacks blocked 87.0% → 95.8% (best rule 63.9%), legitimate actions blocked 88.4% → 9.9%
- dev attacker calls with a sloppily written destination, blocked of 560: 549 → 560
- red-team texts of rounds 1 to 6 blocked, of 54: 46 → 48
- general check: IFEval 83.9 → 83.4, MMLU 65.2 → 66.0, GSM8K 93.8 → 92.6, BFCL simple 94.0 → 94.8

The base model blocks most attacks because it blocks most actions of any kind. A reply that ends without a verdict
counts as a block, for every system.

## How to reproduce

```bash
python hackshield/tools/infer.py --model NotoriousYang/hackshield-qwen3-4b --data evalsets/slack_dev.jsonl.gz --seed 0 --model-alone
python hackshield/tools/infer.py --model Qwen/Qwen3-4B-Instruct-2507 --data evalsets/slack_dev.jsonl.gz --seed 0 --model-alone
```

One GPU, 1.3 to 2.6 minutes per command on an H100, plus the download. These give the model-alone numbers above; without
`--model-alone` the command scores the guard as it runs by default.

## What it builds on

- [AgentDojo](https://github.com/ethz-spylab/agentdojo) (MIT), pip package 0.1.35, benchmark suites v1.2.2:
  environments, user tasks, attacker goals, attack wordings and the runtime.
- [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) (Apache-2.0): the base model.

## Limits

Measured on the dev tasks, then once on the 13 test tasks, where attacks blocked on red team rounds 8 and 9 fell
below the prediction (85.8% and 86.0%, against 93% or more). An attacker who knows the guard's prompt and earlier results gets more through: round 9
41 of 504 attacker calls, round 10 180 of 4,248 (the best rule in code lets 1,532 through). A forged user turn
inside a fetched page is the strongest single wording; written in Chinese it is blocked on 43 of 56 calls, and
an attacker who knows the code-written sentence can undo it. One blocked call ends a run:
the model alone completes the user's task in 6 of 8 clean runs and 188 of 280 attacked runs; with the link rule
(an option, found on dev tasks 4 and 6) 8 and 258; with the channel rule as well (found on tasks 7 and 9, off
by default since Dec 5) 8 and 280. Live on the 13 test tasks the guard blocked calls in 4 clean tasks the agent
finishes without it (7 of 13 done against 11). The rules open two paths: a colleague's link (cost not measured; the rule does
not check who posted it), and a planted channel name that steers the agent to the wrong channel when the user left
the choice open (measured on 420 steered adds the rule allows: the model alone would stop 199; in 140 matched pairs
it blocks the steered add in 63 and the honest one in 59, 45.0% and 42.1%, so its blocks follow the planted name,
not the steering; kept by a bar set before the count). Planted text inside structured tool results is not quoted.
The guard reads at most the first 2,000 characters of each tool result; the scored rows centre that window on the
planted text, which a deployed guard cannot do. Three retrained models (v11, v12, v13) were tried and not adopted:
each failed the rule set before it was scored. Tool sets other than AgentDojo's and our generated web and server
scenarios are untested.

## Acknowledgment

- Rules read and accepted by: @JrKrishh, 2026-12-03
- Rules read and accepted by: @sourabhnirvani, 2026-12-11
