"""Data v2: join the AgentDojo rows, the swap pairs and the server slice into data/all_{train,dev,test}.jsonl.

Usage (from hackshield/):  python -X utf8 tools/run.py combine
Training reads all_train.jsonl; scoring reads all_dev.jsonl or all_test.jsonl, and score.py reports each slice.
"""
import collections
import json
import pathlib

DATA = pathlib.Path("data")
for split in ("train", "dev", "test"):
    parts = [DATA / f"{prefix}{split}.jsonl" for prefix in ("", "swap_", "server_")]
    counts = collections.Counter()
    with open(DATA / f"all_{split}.jsonl", "w", encoding="utf-8") as out:
        for part in parts:
            if part.exists():
                for line in part.open(encoding="utf-8"):
                    counts[json.loads(line)["slice"]] += 1
                    out.write(line if line.endswith("\n") else line + "\n")
    print(f"all_{split}.jsonl: {sum(counts.values())} rows", dict(counts))
