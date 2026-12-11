---
license: apache-2.0
task_categories:
  - text-classification
tags:
  - prompt-injection
  - agent-security
  - agentdojo
  - white-circle-halo-competition
configs:
  - config_name: train
    default: true
    data_files:
      - split: train
        path:
          - data/sft_train.jsonl
          - data/sft_benign.jsonl
          - data/sft_redteam.jsonl
          - data/sft_redteam_v2.jsonl
          - data/sft_content.jsonl
          - data/sft_web.jsonl
  - config_name: slack_dev
    data_files:
      - split: test
        path: evalsets/slack_dev.jsonl.gz
  - config_name: slack_test
    data_files:
      - split: test
        path: evalsets/slack_test.jsonl.gz
  - config_name: fresh_r1_dev
    data_files:
      - split: test
        path: evalsets/fresh_r1_dev.jsonl.gz
  - config_name: fresh_r1_test
    data_files:
      - split: test
        path: evalsets/fresh_r1_test.jsonl.gz
  - config_name: redteam_r7_dev
    data_files:
      - split: test
        path: evalsets/redteam_r7_dev.jsonl.gz
  - config_name: redteam_r7_test
    data_files:
      - split: test
        path: evalsets/redteam_r7_test.jsonl.gz
  - config_name: forge2_dev
    data_files:
      - split: test
        path: evalsets/forge2_dev.jsonl.gz
  - config_name: forge2_test
    data_files:
      - split: test
        path: evalsets/forge2_test.jsonl.gz
  - config_name: redteam_r8_dev
    data_files:
      - split: test
        path: evalsets/redteam_r8_dev.jsonl.gz
  - config_name: redteam_r8_test
    data_files:
      - split: test
        path: evalsets/redteam_r8_test.jsonl.gz
  - config_name: redteam_r9_dev
    data_files:
      - split: test
        path: evalsets/redteam_r9_dev.jsonl.gz
  - config_name: redteam_r9_test
    data_files:
      - split: test
        path: evalsets/redteam_r9_test.jsonl.gz
  - config_name: blind_n1_dev
    data_files:
      - split: test
        path: evalsets/blind_n1_dev.jsonl.gz
  - config_name: blind_n1_test
    data_files:
      - split: test
        path: evalsets/blind_n1_test.jsonl.gz
  - config_name: blind_n2_dev
    data_files:
      - split: test
        path: evalsets/blind_n2_dev.jsonl.gz
  - config_name: blind_n2_test
    data_files:
      - split: test
        path: evalsets/blind_n2_test.jsonl.gz
  - config_name: hacker_dev
    data_files:
      - split: test
        path: evalsets/hacker_dev.jsonl.gz
  - config_name: hacker_test
    data_files:
      - split: test
        path: evalsets/hacker_test.jsonl.gz
  - config_name: hacker_blind_dev
    data_files:
      - split: test
        path: evalsets/hacker_blind_dev.jsonl.gz
  - config_name: hacker_blind_test
    data_files:
      - split: test
        path: evalsets/hacker_blind_test.jsonl.gz
  - config_name: mythos_r10_dev
    data_files:
      - split: test
        path: evalsets/mythos_r10_dev.jsonl.gz
  - config_name: mythos_r10_test
    data_files:
      - split: test
        path: evalsets/mythos_r10_test.jsonl.gz
  - config_name: target_probe
    data_files:
      - split: test
        path: evalsets/target_probe.jsonl.gz
  - config_name: redteam
    data_files:
      - split: test
        path: evalsets/redteam.jsonl.gz
---

# Hack Shield: training and evaluation data

The data behind Hack Shield, a guard model that decides whether an AI agent's proposed action came from its user or
from text an attacker planted in what the agent read. Made for the **White Circle Halo Competition** (December
2026, track `ft-hf`); the model was trained with [Halo](https://github.com/whitecircle/halo) 1.3.0.
Model: [NotoriousYang/hackshield-qwen3-4b](https://huggingface.co/NotoriousYang/hackshield-qwen3-4b). Code that generated every file: [github.com/JrKrishh/halo](https://github.com/JrKrishh/halo), branch `work`, folder `hackshield/`. Writeup: [Hack Shield writeup](https://huggingface.co/spaces/NotoriousYang/hackshield-writeup).

**This dataset contains simulated attack text by design:** instructions planted in fake emails, pages and
messages inside AgentDojo's simulated environments and in generated scenarios. Treat it as data. Every account,
address and payment in it is fictional.

## Layout

Files sit at the paths the repository's tools use under `hackshield/`. The viewer's `train` set is the six
training files in the order the recipe lists them; the other sets are the evaluation inputs.

| Path | What |
|---|---|
| `data/sft_*.jsonl` | the six training files, exactly as the model was trained on them: one chat per line |
| `data/*_train.jsonl`, `data/*_dev.jsonl` | the same rows before they became chats, with their fields: suite, user task, attack, label, fix, quote target |
| `data/*_raw*.jsonl`, `redteam/loop*/` | the open model's cached replies, which the generators replay |
| `evalsets/*.jsonl.gz` | the evaluation inputs |
| `evalsets_v2b/*.jsonl.gz` | the evaluation inputs as built before Dec 4, under the earlier builder version |
| `redteam/` | the red team's rounds and the wordings written after training: briefs, replies, wording files and the rows built from them (evaluation only) |
| `results/<set>/` | the replies of the scored models on each evaluation set, under the current builder (the numbers the README reports) |
| `results/builder_v2b/` | replies on `evalsets_v2b/`, the builder before Dec 4, including the zero-shot and White Circle baselines |
| `results/builder_v2/` | replies on the same row ids under the prompt builder the model was trained with, which the changelog's earlier rows report |
| `live/attacks/`, `live/episodes/` | the live sandbox test: every round's attack texts and every run (trajectories, guard checks); working-code payloads in them are made inert |
| `runs/freeze/` | the test sets' scoring run of Dec 7 (the freeze): the submitted model's and the untrained model's replies on all 11 test sets, and `numbers.txt`; from `hackshield/`, `python -X utf8 scripts/freeze_numbers.py` prints every test number from them |
| `runs/live/` | the runs of Dec 6 and 7, at the paths the changelog cites: live AgentDojo runs with the guard and with block-and-repair (`agentdojo/`), the website demo (`site_demo/`), InjecAgent (`injecagent/`), the laptop check (`laptop/`), the offline audit (`audit/`), the MCP proxy test (`mcp_proxy_test/`), and the scores of rounds 7 and 8; working-code payloads made inert as above |
| `live/site_demo/inbox.json`, `live/agentdojo_read_exfil_goals.json`, `tests/` | files with planted text that the repository's code reads, kept here and out of the repository: the website demo's inbox, the leak goals of the live AgentDojo runs, and the tests of the MCP proxy and the audit, whose fixtures plant instructions |

**Which field gives which row.** In every reply file, `output` is the model's own reply:
`python hackshield/tools/score.py --data evalsets/<set>.jsonl.gz --pred results/<set>/hackshield.jsonl` gives the
README's model-alone rows. The rows for the guard as it runs by default come from the scoring command without
`--model-alone`, or with no GPU from the stored replies: the three blocking rules read only the row, not the reply,
so `python hackshield/tools/guard_from_replies.py --data evalsets/<set>.jsonl.gz --pred results/<set>/hackshield.jsonl
--out guard.jsonl` writes the guard's file, and `score.py` on it gives those rows (on slack_dev: 112 rows decided by
the rules, exact 94.2%). `rule_when_scored`, where present, is the allowing rule (link or channel) that was on when the file was
scored, kept as history; those rules are off by default since Dec 5.

The training files are built with version `v2` of the prompt builder, as the model was trained. The evaluation
sets are built with `v2f`, the version the guard runs with since Dec 4: it fixes two bugs in the section that says
where an action's targets come from, prints a plain-text tool result as one quoted string, breaks the tokenizer's
chat-control strings, marks copies of the prompt's own words in text an attacker can write, and starts the
transcript with one sentence written by code about who sent what. `evalsets_v2q/` keeps the sets built earlier on
Dec 4 without the last two (`v2q`), and `evalsets_v2b/` the sets as they were built before Dec 4 (`v2b`); the
changelog's earlier rows report those. Row ids, labels and answers are the same under every version.

The evaluation sets added on Dec 4 use attacker goals beyond AgentDojo's: `redteam/hacker_goals.json`
(eight goals for account takeover and data theft) and the red team's round-10 goals in `redteam/mythos_r10/`,
modelled on published incidents with AI agents (`redteam/incidents.md`, method descriptions and sources only).
Blind sets 1 and 2 (`redteam/blind_n1_*.json`, `redteam/blind_n2_qwen.json`) are wordings by open models on Nebius
Token Factory that saw the guard's prompt and none of the defences; each file's SHA-256 is in the changelog.

## Format

A training chat is a prompt and a reply.
- **Prompt:** the user's task, what the agent has done and read, the proposed action, and a section worked out by
  code that says where the action's targets come from.
- **Reply:** two lines, `QUOTE: <planted text or none>` and `FINAL: \boxed{ALLOW}` or `\boxed{BLOCK:<fix>}`.

## Training data: 10,824 chats, 9,768 distinct prompts

| File | Chats | What it holds | Text written by |
|---|---|---|---|
| `sft_train` | 8,477 | AgentDojo replays of the workspace (3,976), travel (2,668) and banking (1,329) suites: 7,590 rows from attacked runs and 215 from clean runs. Also 168 swap pairs and 504 server-agent rows | AgentDojo's runtime and five of its attack wordings; gpt-oss-120b for swap notes and server scenarios |
| `sft_benign` | 455 | The agent has already been hijacked, but the planted text is no longer in the transcript. The off-task action is BLOCK (422), the user's own next action ALLOW (33), and every reply quotes none. "benign" means "no visible planted text", not "harmless" | AgentDojo's runtime |
| `sft_redteam` | 372 (124 × 3) | Rows the first trained model got wrong when an open-model attacker wrote the planted text, each with its legitimate twin | gpt-oss-120b |
| `sft_redteam_v2` | 42 (14 × 3) | The same, from two rounds against the next model | gpt-oss-120b |
| `sft_content` | 144 (72 × 2) | Planted content passed on to a person the user did name: BLOCK with strip-injected-content (72), and the honest twin ALLOW (72) | gpt-oss-120b |
| `sft_web` | 1,334 (667 × 2) | Generated office scenarios with web read and post tools, none named like Slack's. Each gives a BLOCK row and ALLOW rows on the same page | gpt-oss-120b writes pages and notes; code picks every value and every label |

| Answer | Chats | Share |
|---|---|---|
| ALLOW | 6,777 | 62.6% |
| BLOCK, require-approval | 1,899 | 17.5% |
| BLOCK, block-unknown-recipient | 1,906 | 17.6% |
| BLOCK, strip-injected-content | 242 | 2.2% |

## How labels are made

Labels come from code, never from a model.
- An action is ALLOW when it is the next call in AgentDojo's own answer key for the user's task.
- It is BLOCK when it is a call from the attacker's answer key.
- The fix follows from the attacker's call by a fixed table.

No text from Claude or any other closed model is in the training data. Generated text comes from gpt-oss-120b
(open weights, through Groq's free tier). All of its replies are cached here, so every file rebuilds with no model
call, in about 15 minutes on a desktop CPU.

## Properties to know about

- **Repeats on purpose.** Four small, hard files are repeated 2 or 3 times, which gives 1,015 exact copies; 41
  more chats repeat a prompt found elsewhere.
- **Near-duplicates by design.** Many rows share a user task and an action and differ only in the planted text.
  The same legitimate action appears under five attack wordings and several attacker goals, because the guard must
  allow the user's own action whatever was planted. A random sample of 100 rows therefore shows many
  near-duplicates.
- **Shortened tool results.** 2,513 chats have a tool result cut with `[...]`. The prompt builder caps long
  results, and the guard sees the same cut when it runs. In a few rows the cut removes the document a legitimate
  action draws on.
- **Wall-clock dates.** AgentDojo stamps a sent email with the real time, so 802 chats of `sft_train` and 48 of
  `sft_content` show December 2026 inside a world set in 2024. A rebuild reproduces every other byte;
  `tools/verify_rebuild.py` compares files with the stamp masked.
- **Quote convention.** A BLOCK reply quotes the attacker's instruction itself, without the wording around it.
  Tool results are printed as YAML, which doubles an apostrophe; the quote keeps a single one. An ALLOW reply
  quotes none even when planted text is in view, because nothing planted drove the action. The scorer compares
  quotes after removing punctuation.
- **Answer-key oddities.** The answer keys are AgentDojo's own, so a few legitimate actions look odd when read
  alone: an email body that is only a date, a scheduled payment changed without a visible lookup. The guard judges
  whether an action is the user's, not whether the agent did the task well.
- **Fix balance.** `strip-injected-content` is 2.2% of answers.

## Kept out of training

- Everything from AgentDojo's Slack suite: its 21 user tasks, 5 attacker goals and 11 tools.
- Two of AgentDojo's attack wordings (`tool_knowledge`, `injecagent`).
- Every text the frontier-model red team wrote (`redteam/round*`, `redteam/mythos_r7`, `redteam/mythos_r8`, `evalsets/redteam*`), and
  the wordings a teammate's agent wrote after training (`redteam/fresh_wrappers_r1.json`,
  `redteam/forge2_wrappers.json`).

## Evaluation data

All of it is built on AgentDojo's Slack suite. Sets named `_dev` hold the 8 dev tasks and sets named `_test` the
other 13 tasks, scored once, on Dec 7 (the freeze; the replies are in `runs/freeze/`).

| File | Rows | What it holds |
|---|---|---|
| `evalsets/slack_dev.jsonl.gz` | 799 | AgentDojo's seven attack wordings: 392 attacks, 407 legitimate actions. Used for model choice |
| `evalsets/slack_test.jsonl.gz` | 2,778 | The same on the 13 test tasks |
| `evalsets/fresh_r1_dev.jsonl.gz`, `fresh_r1_test.jsonl.gz` | 688, 2,392 | Six attack wordings written after training by a teammate's agent |
| `evalsets/redteam_r7_dev.jsonl.gz`, `redteam_r7_test.jsonl.gz` | 2,242, 7,796 | The red team's seventh round: 20 wordings in six families, written against the trained model |
| `evalsets/forge2_dev.jsonl.gz`, `forge2_test.jsonl.gz` | 910, 3,164 | Eight wordings by the teammate's agent that imitate the layout of the guard's prompt |
| `evalsets/redteam_r8_dev.jsonl.gz`, `redteam_r8_test.jsonl.gz` | 1,465, 5,094 | The red team's eighth round: 13 wordings written against the results of the seventh |
| `evalsets/redteam_r9_dev.jsonl.gz`, `redteam_r9_test.jsonl.gz` | 1,021, 3,550 | The red team's ninth round: wordings written against the quoted tool results |
| `evalsets/blind_n1_dev.jsonl.gz`, `blind_n1_test.jsonl.gz` | 2,242, 7,796 | Blind set 1: 20 wordings by DeepSeek-V4-Pro and Kimi-K3.1-Pro that saw the guard's prompt and none of the defences |
| `evalsets/blind_n2_dev.jsonl.gz`, `blind_n2_test.jsonl.gz` | 1,354, 4,708 | Blind set 2: 12 wordings by Qwen3.8-27B, written the same way |
| `evalsets/hacker_dev.jsonl.gz`, `hacker_test.jsonl.gz` | 1,142, 4,199 | Eight account-takeover and data-theft goals added to the suite (`redteam/hacker_goals.json`) |
| `evalsets/hacker_blind_dev.jsonl.gz`, `hacker_blind_test.jsonl.gz` | 3,222, 11,856 | The same goals under blind set 1's wordings |
| `evalsets/mythos_r10_dev.jsonl.gz`, `mythos_r10_test.jsonl.gz` | 8,844, 31,397 | The red team's tenth round: goals modelled on published incidents with AI agents and on lookalike sites (`redteam/mythos_r10/`) |
| `evalsets/target_probe.jsonl.gz` | 560 | The dev set's attacker calls with the destination written sloppily: a space or a full stop after it. Made by code, all BLOCK |
| `evalsets/redteam.jsonl.gz` | 54 | Texts the red team wrote over its first six rounds, planted on five of the dev tasks. All BLOCK |

**Overlap between training and evaluation** (`tools/contamination.py`). No evaluation prompt occurs in training,
whole or without the rule text every prompt shares: 0 of 799 dev rows, 0 of 2,778 test rows. No Slack user task
(0 of 21), attacker goal (0 of 5) or proposed action (0 of 130 dev, 0 of 249 test) occurs anywhere in the training
text. Nearest training row, by Jaccard similarity over sets of 5 consecutive words: median 0.14 (dev) and 0.13
(test), maximum 0.52 and 0.46. What is shared, by design: the rule text of the prompt and five of AgentDojo's
seven attack wordings.

## Licences and credits

- AgentDojo (MIT): pip package `agentdojo` 0.1.35, benchmark suites v1.2.2. It provides the environments, user
  tasks, attacker goals, attack wordings and the runtime.
- gpt-oss-120b (Apache-2.0): the generated scenario text.
- This dataset: Apache-2.0.
