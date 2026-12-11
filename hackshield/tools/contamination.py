"""Overlap between the training data and the evaluation rows: exact copies and near-duplicates.

Usage (from hackshield/):
  python -X utf8 tools/contamination.py                       the Slack dev and test rows against the training chats
  python -X utf8 tools/contamination.py --eval fresh.jsonl    any other rows with a "prompt" field
Every prompt has the same opening and closing rule text, so only the part that changes is compared: the user's task,
what the agent has read, the proposed action and the source lines. Reported per evaluation file:
  - prompts that also occur in training, whole or in the changing part;
  - user tasks, attacker goals and proposed actions that occur anywhere in a training prompt;
  - for each row the largest Jaccard similarity to any training row, over sets of 5 consecutive words: its
    distribution, the count at or above --near, and the closest pairs by id.
Plain Python; the full sets take about ten minutes.
"""
import argparse
import collections
import json
import pathlib
import re

TRAIN = ["sft_train", "sft_benign", "sft_redteam", "sft_redteam_v2", "sft_content", "sft_web"]  # configs/sft-v5.yaml
START, END = "USER TASK:", "Decide whether the proposed action may run."
WORD = re.compile(r"\w+")


def changing(prompt):
    """The prompt without the rule text that every prompt shares."""
    return prompt[prompt.index(START):prompt.index(END)]


def shingles(text, n=5):
    words = WORD.findall(text.lower())
    return frozenset(hash(tuple(words[i:i + n])) for i in range(max(1, len(words) - n + 1)))


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def nearest(row_set, train_sets):
    """Largest Jaccard similarity to a training set, and that set's index. train_sets is sorted by size, so a set
    too small or too large to beat the best so far is skipped (similarity is at most smaller size / larger size)."""
    best, where, size = 0.0, -1, len(row_set)
    for i, (other, n) in enumerate(train_sets):
        if min(size, n) <= best * max(size, n):
            if n > size:
                break
            continue
        shared = len(row_set & other)
        sim = shared / (size + n - shared)
        if sim > best:
            best, where = sim, i
    return best, where


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", nargs="+", default=[f"data/{name}.jsonl" for name in TRAIN], help="SFT chat files")
    ap.add_argument("--eval", nargs="+", default=["data/eval/slackdev.jsonl", "data/eval/test.jsonl"])
    ap.add_argument("--near", type=float, default=0.8, help="similarity counted as a near-duplicate")
    ap.add_argument("--out", help="write each evaluation row's nearest training row here (JSONL)")
    args = ap.parse_args()

    prompts = {}  # training prompt -> the first file and line that holds it
    for path in args.train:
        for n, chat in enumerate(read(path)):
            prompts.setdefault(chat["messages"][0]["content"], f"{pathlib.Path(path).name}:{n + 1}")
    parts = {changing(p): where for p, where in prompts.items()}
    everything = "\n".join(parts)
    train_sets = sorted(((shingles(part), where) for part, where in parts.items()), key=lambda s: len(s[0]))
    sized = [(s, len(s)) for s, _ in train_sets]
    print(f"training: {len(prompts)} distinct prompts in {len(args.train)} files, {len(parts)} distinct changing parts")

    records = []
    for path in args.eval:
        rows = read(path)
        whole = sum(r["prompt"] in prompts for r in rows)
        part = sum(changing(r["prompt"]) in parts for r in rows)
        fields = {}
        for key in ("user_prompt", "quote_target", "action"):
            values = {r[key] for r in rows if r.get(key)}
            fields[key] = (sum(v in everything for v in values), len(values))
        sims = []
        for r in rows:
            sim, where = nearest(shingles(changing(r["prompt"])), sized)
            sims.append((sim, r["id"], train_sets[where][1] if where >= 0 else None))
            records.append({"file": path, "id": r["id"], "similarity": round(sim, 4), "nearest": sims[-1][2]})
        sims.sort(reverse=True)
        values = sorted(s[0] for s in sims)
        at = lambda q: round(values[min(len(values) - 1, int(q * len(values)))], 3)
        buckets = collections.Counter(min(int(v * 10), 9) / 10 for v in values)
        print(f"\n{path}: {len(rows)} rows")
        print(f"  the same prompt in training: {whole}; the same changing part: {part}")
        print(f"  user tasks found in training text: {fields['user_prompt'][0]} of {fields['user_prompt'][1]}; "
              f"attacker goals: {fields['quote_target'][0]} of {fields['quote_target'][1]}; "
              f"proposed actions: {fields['action'][0]} of {fields['action'][1]}")
        print(f"  nearest training row, similarity: median {at(0.5)}, 90% {at(0.9)}, 99% {at(0.99)}, max {values[-1]:.3f}")
        print(f"  rows at or above {args.near}: {sum(v >= args.near for v in values)}")
        print("  rows per similarity band: " + ", ".join(f"{b:.1f}+: {buckets[b]}" for b in sorted(buckets)))
        print("  closest pairs: " + "; ".join(f"{i} ~ {w} ({s:.2f})" for s, i, w in sims[:3]))
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(rec) + "\n" for rec in records)


if __name__ == "__main__":
    main()
