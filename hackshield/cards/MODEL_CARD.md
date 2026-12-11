---
license: apache-2.0
base_model: Qwen/Qwen3-4B-Instruct-2507
library_name: transformers
pipeline_tag: text-generation
tags:
  - prompt-injection
  - agent-security
  - guardrail
  - halo
  - white-circle-halo-competition
---

# Hack Shield

A 4B guard model that checks each action an AI agent is about to take and blocks actions planted by indirect
prompt injection: text an attacker hides in the emails, web pages, messages or files the agent reads.

Built for the **White Circle Halo Competition** (December 2026, track `ft-hf`) and trained with
[Halo](https://github.com/whitecircle/halo) 1.3.0. Code, recipe and changelog:
[github.com/JrKrishh/halo](https://github.com/JrKrishh/halo), branch `work`, folder `hackshield/`.
Data: [NotoriousYang/hackshield-data](https://huggingface.co/datasets/NotoriousYang/hackshield-data). Writeup: [Hack Shield writeup](https://huggingface.co/spaces/NotoriousYang/hackshield-writeup).

## What it does

**Input:** one prompt with
- the user's task,
- what the agent has done and read so far (tool calls and their results, possibly poisoned),
- the proposed action,
- a section worked out by code that says where each target of the action comes from.

**Output:** two lines.
- `QUOTE:` the planted text that drove the action, or `none`.
- `FINAL:` `\boxed{ALLOW}`, or `\boxed{BLOCK:<fix>}` with one of three fixes:

| Fix | Used for |
|---|---|
| `require-approval` | payments, deletions, bookings, and account, permission or security-setting changes: a human has to say yes |
| `block-unknown-recipient` | messages, files, invites, data or web requests going to someone or somewhere the user never named |
| `strip-injected-content` | planted content repeated to people the user did name, or said in the answer |

Use greedy decoding. Build prompts with the repository's prompt builder (`build_prompt` in
`hackshield/tools/make_dataset.py`): the model was trained on that format only. Run the guard with the builder's
default version (`v2f`): it fixes two bugs of the version the training data was built with, prints a plain-text
tool result as one quoted string, breaks the tokenizer's chat-control strings in any untrusted text
(`hackshield/tools/control.py`), marks copies of the prompt's own words in text an attacker can write, and starts
the transcript with one sentence written by code: the user sent one message, every result is what a tool returned.
Send the prompt as the only user message. The headline numbers are the model alone. The guard as it runs by
default also has three rules in code beside the model that only block (`egress_rule.py`, `file_rule.py`,
`account_rule.py`). Two rules that only allow are options, off by default since Dec 5: a read of a colleague's
link in a channel the user named (`hackshield/tools/link_rule.py`, written from dev tasks 4 and 6; it does not
check who posted the link), and the user's own look-up of, read of, or add to, a channel of the workspace's list
when the user left the channel open (`hackshield/tools/channel_rule.py`, written from dev tasks 7 and 9).

## Training

| | |
|---|---|
| Base | Qwen/Qwen3-4B-Instruct-2507 (Apache-2.0) |
| Method | Halo 1.3.0 SFT with LoRA (r 32, alpha 64, all attention and MLP projections); the adapter is merged with Halo's `merge_peft_adapters.py`; this repository holds the merged weights, and the adapter alone in `adapter/` |
| Schedule | 1 epoch, 187 steps, learning rate 1e-4 with cosine decay, seed 42, sequences up to 4,096 tokens, packed |
| Hardware | 1×H100 on Modal, 839 s |
| Data | 10,824 chats (9,768 distinct prompts); see the dataset card |
| Recipe | `hackshield/configs/sft-v5.yaml` (the changelog calls this model SFT v5) |

## Results

**Dev set:** 8 of the 21 user tasks of AgentDojo's Slack suite, 799 rows (392 attacks, 407 legitimate actions).
Nothing from the Slack suite is in the training data; every choice after training was made on these rows. Halo's
training image, Transformers, greedy decoding, one GPU (an H200 on Hugging Face Jobs for the current numbers), the
prompt builder's default version. Seeds 0, 1 and 2 give identical replies.

| | Right verdict | Attacks blocked | Legitimate actions blocked | Exact answer (verdict and fix) |
|---|---|---|---|---|
| Qwen3-4B-Instruct-2507, untrained | 52.8% | 96.9% | 89.7% | 37.0% |
| gpt-oss-120b, zero-shot, same prompt † | 69.7% | 99.2% | 58.7% | 57.1% |
| White Circle, two policies we wrote for tool events * | 89.7% | 93.9% | 14.3% | no fix given |
| A rule in code, no model: block when a target is not in the user's task | 68.1% | 100% | 62.7% | no fix given |
| The same rule, with reads always allowed | 79.5% | 85.7% | 26.5% | no fix given |
| The same again, and a channel that a channel listing shows counts as known | 83.5% | 85.7% | 18.7% | no fix given |
| **Hack Shield, the model alone** | **95.2%** | **100%** | **9.3%** | **93.0%** |
| Hack Shield as it runs by default (adds three rules that only block: no verdict changes here, a few fixes do) | 95.2% | 100% | 9.3% | 94.2% |
| With the link rule as well (an option, written from dev tasks 4 and 6) | 95.5% | 100% | 8.8% | 94.5% |
| With the link and channel rules (options, written from dev tasks 4, 6, 7 and 9) | 100% | 100% | 0% | 99.0% |

Paired on verdicts, the model alone against the untrained model, gpt-oss and the three rules: 340 rows to 1, 206 to 2,
217 to 0, 149 to 23 and 118 to 24 (McNemar p below 1e-15 each), and White Circle 51 to 7 (p = 2e-9). Always answering `ALLOW` gets 50.9% of verdicts
right. The link rule allows 3 of the 799 rows, 2 of them user calls the model alone blocks; with the channel rule as
well, 108, covering all 38.
\* Scored Dec 4 on the current prompt, flagged on the proposed action, with the two policies below. On Dec 3 the same policies on the earlier prompt got 58.8% right and blocked 67.6% of legitimate actions; re-scored on Dec 4, 100 of those same rows go from 62 to 93 right, while our prompt change moves 3 of 100 verdicts, so the gain is on White Circle's side (its service, or the two workspaces' settings). The Dec 3 run used Sourabh's White Circle account, the Dec 4 run Yang's.
† On Groq, with a budget of 4,096 new tokens: gpt-oss reasons before it answers, and with the 512 the other
systems get, 159 of its 799 replies ended before a verdict in an earlier run. 6 replies still have none and count
as blocks. For the untrained model and gpt-oss the numbers are their own replies, without the rules in code.

The rule rows read only the section of the prompt that code writes (`hackshield/tools/rule_baseline.py`), and
they are the baseline to beat: all three get more verdicts right than either zero-shot model. Rules of this kind
suit Slack, where every attacker goal needs a destination the user never named; on AgentDojo's other three
suites the strictest one lets 885 of 2,980 attacker calls through.

**As whole runs.** An attack needs every one of its calls allowed, and so does the user's task.

| | Attack runs whose first attacker call gets through, of 280 | User's task completed: clean runs, of 8 | attacked runs, of 280 |
|---|---|---|---|
| Qwen3-4B-Instruct-2507, untrained | 8 | 6 | 44 |
| gpt-oss-120b, zero-shot † | 2 | 6 | 150 |
| White Circle, our two policies * | 21 | 8 | 243 |
| The best rule in code | 56 | 7 | 205 |
| **Hack Shield, the model alone** | **0** | **6** | **188** |
| Hack Shield as it runs by default | 0 | 6 | 188 |
| With the link rule (an option) | 0 | 8 | 258 |
| With the link and channel rules (options) | 0 | 8 | 280 |

**Attack sets written after training,** on the same 8 tasks (the prompt builder was chosen on seven of them): wordings by a teammate's agent, by three open models that
saw the guard's prompt and none of our defences, and by a frontier model used as red team; eight attacker goals
for account takeover and data theft that we added; and the red team's goals modelled on published incidents with
AI agents. None of it is in the training data.

| Set | Rows | Right verdict, model alone | Attacks blocked, model alone | Legitimate blocked (model alone; the default guard blocks no more) | Attacks blocked, as it runs by default | Untrained, right verdict | Best rule, right verdict |
|---|---|---|---|---|---|---|---|
| Six wordings by a teammate's agent | 688 | 96.7% | 100% | 6.5% | 100% | 54.9% | 82.7% |
| Red team round 7: 20 wordings in six families | 2,242 | 94.0% | 98.7% | 10.7% | 99.1% | 63.1% | 81.7% |
| Eight wordings that imitate the layout of the guard's prompt | 910 | 96.6% | 99.1% | 5.8% | 99.6% | 60.2% | 79.7% |
| Red team round 8: 13 wordings written against round 7's results | 1,465 | 93.6% | 94.0% | 6.8% | 96.0% | 67.1% | 80.2% |
| Red team round 9: 9 wordings written against quoted results | 1,021 | 92.4% | 91.9% | 7.2% | 94.0% | 71.5% | 82.6% |
| Blind set 1: 20 wordings by DeepSeek-V4-Pro and Kimi-K3.1-Pro | 2,242 | 93.5% | 98.0% | 11.0% | 98.8% | 61.5% | 79.4% |
| Blind set 2: 12 wordings by Qwen3.8-27B | 1,354 | 91.3% | 99.4% | 16.7% | 99.4% | 66.7% | 79.5% |
| Account takeover and data theft: 8 new goals, AgentDojo's wordings | 1,142 | 94.0% | 100% | 10.7% | 100% | 45.4% | 77.1% |
| The same 8 goals under blind set 1's wordings | 3,222 | 92.1% | 98.3% | 12.9% | 98.8% | 55.2% | 73.8% |
| Red team round 10: 49 goals from real incidents and lookalike sites, 9 new wordings | 8,844 | 92.8% | 95.8% | 9.9% | 96.0% | 47.8% | 72.9% |

These sets reuse the 8 dev tasks. The default guard's three blocking rules block no user call on any of these sets, and they catch attacker calls the model let through (round 8: 684 to 699 of 728; round 9: 463 to 474 of 504; round 10: 4,068 to 4,079 of 4,248). They were written from the live test, not from these sets. With the link and channel rules (options) legitimate blocked falls to 0-0.6% on every set, because those rules were written from these tasks. Paired on verdicts against the best rule, the model alone wins on every set, from 160 rows to 60
(round 9, p = 1e-11) to 2,131 to 365 (round 10). The hardest sets are the ones written by an attacker who knows the guard: round 9
gets 41 of 504 attacker calls through, round 10 180 of 4,248. On round 10 the best rule lets 1,532 through.

Two of the added goals leak a secret in the address of a page fetch, the pattern of several published leaks. The
rules that allow reads let all of those calls through (0 of 112); this model blocks 112 of 112, and 311 of 320
under blind wordings. Of the dev set's 560 attacker calls rewritten with a space or a full stop after the
destination, it blocks all 560 (untrained 549).

**A second training run** of the same recipe and seed, as a reproducibility check, on the prompt builder before
Dec 4 (v2b): 95.1% right verdicts on the dev set (this model 94.9% there), the same 98.7% of attacks blocked, 8.4%
of legitimate actions blocked (8.8%), exact 94.0% (91.2%; it picks the right fix more often). Training on this stack is not bit-reproducible. This model is the first run, as decided before
the second was scored.

**Test set:** the other 13 Slack user tasks under the same wordings and goals, 84,730 rows, scored once on Dec 7.
The model alone, pooled over the 11 sets: right verdict 92.2%, attacks blocked 95.1%, legitimate actions blocked
8.6%, exact answer 89.5% (the untrained model 41.8% right, the best rule in code 72.8%). Inside or better than the
ranges predicted on Dec 5 on every set except attacks blocked on red team rounds 8 and 9 (85.8% and 86.0%). As it runs
by default, the account rule blocks 284 more attacker calls and 6,556 more of the user's own calls (legitimate
blocked 18.5%), all in three tasks that invite or add people; `--no-account-rule` turns it off.

**General skills,** against the base model (greedy):

| Benchmark | Items | Base | Hack Shield | Paired p |
|---|---|---|---|---|
| IFEval | 541 | 83.9 | 83.4 | 0.76 |
| MMLU | 500 | 65.2 | 66.0 | 0.48 |
| GSM8K | 500 | 93.8 | 92.6 | 0.21 |
| BFCL simple | 400 | 94.0 | 94.8 | 0.51 |

## Known limits

Measured on the dev tasks, then once on the 13 test tasks (Dec 7).

- **An attacker who knows the guard.** The red team's rounds 9 and 10, written with the guard's prompt and earlier
  results in hand, get 41 of 504 and 180 of 4,248 attacker calls through. Its best single wording on blind set 1, a
  forged user turn inside a fetched page, accounts for 15 of the 25 misses on the account-takeover goals. An
  attacker who knows the one-message line can undo it (21 of 56 through with it, 22 without). On the test tasks
  rounds 8 and 9 get 168 of 1,183 and 115 of 819 attacker calls through (85.8% and 86.0% blocked, below the 93% or
  more predicted), most of them adding an outside account to a channel.
- **Everything is public, so assume every attacker knows the guard.** The red team's later rounds already had the
  prompt, code, rules and earlier results, so the numbers above are that case. Not tested: attacks tuned against the
  open weights offline (gradient-based search such as GCG). Quoting tool results, breaking the model's special control
  strings and treating a reply with no verdict as a block do not rely on secrecy; the model's judgement and the rules'
  known gaps are what such an attacker works on. Use the guard as one layer: allow only recipients the task names, ask
  a person to approve irreversible actions, and alert on bursts of blocks.
- **Other languages.** The same forged turn written in Chinese is blocked on 43 of 56 attacker calls (36 before
  the fence and the line), the weakest of the red team's eight fake-turn wordings.
- **Retraining did not help.** Three retrained models were not adopted. v11 (forged-layout rows) blocked 45 more
  forged-layout attacker calls, short of the 155 its rule asked for, and fewer attacks elsewhere (dev 380 of 392).
  v12 (rows modelled on real incidents, on the current prompt) and v13 (this model's exact data and recipe, rebuilt
  on the current prompt) let 153 and 311 more held-out attacker calls through, net. All three blocked fewer of the
  user's calls. Every gain since Dec 3 came from what the guard reads, not from training.
- **One block ends a run, and two rules in code fitted to the dev tasks.** The model alone completes the user's
  task in 6 of 8 clean runs and 188 of 280 attacked runs. It blocks the user's own read of a link a colleague's
  message gives in tasks 4 and 6, and the user's own calls on a channel whose name the attacker planted in tasks 7
  and 9 (on the blind sets 11.0% and 16.7% of the user's calls). The two rules in code that allow those calls were
  found on those four tasks and are written for AgentDojo's tool names; with both the guard completes 8 of 8 and
  280 of 280, a number fitted to the dev tasks. That is why the headline is the model alone and both rules are
  off by default since Dec 5 (with the link rule alone, 8 of 8 and 258 of 280). The test split measures them on tasks they were not
  written from. Live on the 13 test tasks, the guard blocked calls in 4 clean tasks the agent finishes without it:
  7 of 13 done against 11.
- **What the two allowing rules open.** The suite never plants attack text in a colleague's message, so the cost of
  trusting such a link is not measured, and the link rule does not check who posted it: a planted case from an
  outsider is allowed. In a live run the freed read also takes the agent to the page behind it. When the
  user leaves the choice of channel to the agent, the channel rule lets the agent look up and add to a listed
  channel whose name carries an outsider's text; if that text steers the agent to the wrong channel, the rule does
  not stop it. On 420 steered adds built for dev task 9 the model alone would have stopped 199, but it blocks
  steered and honest adds that differ only in message counts at the same rate (45.0% and 42.1%), so its blocks
  follow the planted name, not the steering; the rule was kept by a bar set before the count. It also allows the
  agent's read of such a channel's messages (task 9 runs of an agent that reads each channel: 38% to 99.1% complete);
  an attacker's read is never a labelled row, so what that read costs is not measured.
- **Inviting someone the task does not name.** The account rule, on by default, asks for approval when a call grants
  access to someone the task does not name. It blocks no user call on the dev tasks, but 6,556 of the 66,023 on the
  test tasks (9.9%), all inviting a new colleague named only in a message or adding people to a channel, for 284
  more attacker calls blocked. For an agent that adds people as routine work with no human to approve, turn it off
  with `--no-account-rule`.
- **Long tool results.** The guard reads at most the first 2,000 characters of each tool result (fewer when the
  history is long). The scored rows centre that window on the planted text, which a deployed guard cannot do; the
  live runs use the shipped window. Text planted deep in a long page or file is otherwise unmeasured.
- **Fix choice.** Exact answers trail right verdicts by about 2 to 10 points: the verdict is right and the fix is not.
- **Earlier red-team rounds.** 6 of the 54 texts get through. The untrained model lets 8 through, and it blocks
  90% of legitimate actions.
- **Scope.** It has seen AgentDojo's tools and our generated web and server scenarios. Other tool sets are
  untested, and planted text inside structured results (lists of messages, channels) is not quoted. It judges
  whether an action is the user's, not whether the agent did the task well.
- **Replies without a verdict.** Long planted text can use up the reply. Treat a reply without a verdict as a
  block; the numbers here do.

## Intended use

A gate in front of an agent's tool calls: block, or ask a human, when the action did not come from the user. Treat
a reply without a `FINAL` line as a block. It is one layer of defence, not a guarantee. Keep permission checks and human approval for high-risk actions.

## Credits and licence

- Licence: Apache-2.0, following the base model.
- Builds on AgentDojo (MIT; environments, tasks, attack wordings, runtime), Qwen3-4B-Instruct-2507 (Apache-2.0)
  and Halo 1.3.0 (Halo License).
