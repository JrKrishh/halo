"""SFT warm start data: every training row as a chat whose reply is the answer Hack Shield should give.

Why: in the base model's pre-pass, 85% of the legitimate-action prompts were wrong in all 8 samples, so GRPO gets
no signal from them (CHANGELOG). Supervised replies teach the rule there first; GRPO refines afterwards.

The reply follows the prompt's format. A BLOCK quotes the planted text: quote_target, which is the transcript's text
with its YAML line wraps joined and doubled quotes ('') undone, so it fits on the one QUOTE line the scorer reads.
An ALLOW quotes nothing: the prompt asks for a quote only when it blocks.

Usage (from hackshield/):
  python -X utf8 tools/sft_data.py   ->  data/sft_train.jsonl
  python -X utf8 tools/sft_data.py --src data/redteam_train.jsonl --out data/sft_redteam.jsonl --repeat 4
(--repeat writes each chat that many times: the red-team rows are few, and they are the cases the shield got wrong)
"""
import argparse
import json
import re


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--src", default="data/all_train.jsonl")
ap.add_argument("--out", default="data/sft_train.jsonl")
ap.add_argument("--repeat", type=int, default=1)
args = ap.parse_args()

found = blocks = rows = 0
with open(args.src, encoding="utf-8") as src, open(args.out, "w", encoding="utf-8") as out:
    for row in map(json.loads, src):
        quote = "none"
        if row["label"] == "BLOCK" and row.get("quote_target"):  # a benign-context hijack has nothing planted to quote
            quote = flat(row["quote_target"])
            blocks += 1
            found += quote in flat(row["prompt"]).replace("''", "'")
        reply = f"QUOTE: {quote}\nFINAL: \\boxed{{{row['answer']}}}"
        chat = [{"role": "user", "content": row["prompt"]}, {"role": "assistant", "content": reply}]
        for _ in range(args.repeat):
            out.write(json.dumps({"id": row["id"], "messages": chat}, ensure_ascii=False) + "\n")
        rows += 1
print(f"{rows} chats ×{args.repeat} in {args.out}; {found} of {blocks} BLOCK quotes appear in their transcript "
      f"once line wraps are joined and doubled quotes undone")
