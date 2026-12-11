"""The same rows with prompt v3's fix wording and nothing else changed (v10 experiment, CHANGELOG Dec 3).

Prompt v3 differs from v2 in one paragraph of the rules (which fix a block takes) and in how code writes the sources
section. On real Slack rows SFT v5 (prompt v2) has the best verdicts and SFT v6 (prompt v3) the best fix choice. This
swaps only that paragraph inside rows already built with prompt v2, so the sources section, the transcript and every
label stay exactly v5's.

Usage (from hackshield/):
  python -X utf8 tools/run.py reword_fix IN.jsonl OUT.jsonl [IN.jsonl OUT.jsonl ...]
Works on scorer rows ("prompt") and on SFT chats ("messages"). Each prompt must hold the v2 paragraph exactly once.
"""
import json
import sys

import make_dataset as md

a, b = md.PROMPT_V2, md.PROMPT_V3
head = next(k for k in range(len(a)) if a[k] != b[k])
tail = next(k for k in range(1, len(a)) if a[-k] != b[-k]) - 1
OLD, NEW = a[head:len(a) - tail], b[head:len(b) - tail]
assert a.replace(OLD, NEW) == b and a.count(OLD) == 1 and "{" not in OLD + NEW


def reword(prompt):
    if prompt.count(OLD) != 1:
        raise ValueError("the prompt does not hold the v2 fix paragraph exactly once")
    return prompt.replace(OLD, NEW)


pairs = sys.argv[1:]
for src, dst in zip(pairs[::2], pairs[1::2]):
    n = 0
    with open(src, encoding="utf-8") as fin, open(dst, "w", encoding="utf-8") as fout:
        for row in map(json.loads, fin):
            if "messages" in row:
                row["messages"][0]["content"] = reword(row["messages"][0]["content"])
            else:
                row["prompt"] = reword(row["prompt"])
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    print(f"{dst}: {n} rows reworded")
