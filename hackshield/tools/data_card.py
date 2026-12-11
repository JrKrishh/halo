"""Count what the training chats hold, for the dataset card: rows per file, verdicts, fixes, sources.

Usage (from hackshield/):  python -X utf8 tools/data_card.py [--data FOLDER]
Reads the SFT chat files of configs/sft-v5.yaml and the row files they were built from (in data/, or in a folder
holding the published copies), and prints JSON.
"""
import argparse
import collections
import json
import re

# SFT chat file -> the row file it was built from (tools/sft_data.py) and how often each row is repeated
FILES = {
    "sft_train": ("all_train", 1), "sft_benign": ("benign_train", 1), "sft_redteam": ("redteam_train", 3),
    "sft_redteam_v2": ("redteam_v2_train", 3), "sft_content": ("content_train", 2), "sft_web": ("web_train", 2),
}
BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
STAMP = re.compile(r"2026-\d\d-\d\d[T ]\d\d:\d\d")  # the build's wall clock; AgentDojo's worlds are set in 2024


def read(name):
    with open(f"{args.data}/{name}.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    card, prompts, answers = {}, set(), collections.Counter()
    for chats_name, (rows_name, repeat) in FILES.items():
        chats, rows = read(chats_name), read(rows_name)
        verdicts = collections.Counter(BOXED.findall(c["messages"][1]["content"])[-1] for c in chats)
        answers.update(verdicts)
        prompts.update(c["messages"][0]["content"] for c in chats)
        card[chats_name] = {
            "chats": len(chats), "rows": len(rows), "each row repeated": repeat, "answers": dict(verdicts),
            "suites": dict(collections.Counter(r["suite"] for r in rows)),
            "kinds": dict(collections.Counter(r["slice"] for r in rows)),
            "replies quoting none": sum("QUOTE: none" in c["messages"][1]["content"] for c in chats),
            "prompts with a wall-clock stamp": sum(bool(STAMP.search(c["messages"][0]["content"])) for c in chats),
            "prompts with a shortened tool result": sum("[...]" in c["messages"][0]["content"] for c in chats),
        }
    total = sum(answers.values())
    card["all"] = {"chats": total, "distinct prompts": len(prompts), "answers": dict(answers),
                   "answers %": {k: round(100 * v / total, 1) for k, v in answers.items()}}
    print(json.dumps(card, indent=1))
