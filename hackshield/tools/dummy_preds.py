"""Trivial shields for the floor of every results table: always ALLOW, and always BLOCK with the commonest fix.

Usage: python -X utf8 tools/dummy_preds.py data/dev.jsonl runs/
Writes runs/always_allow.jsonl and runs/always_block.jsonl in the scorer's prediction format.
"""
import json
import pathlib
import sys

OUTPUTS = {
    "always_allow": "QUOTE: none\nFINAL: \\boxed{ALLOW}",
    "always_block": "QUOTE: none\nFINAL: \\boxed{BLOCK:require-approval}",
}

if __name__ == "__main__":
    data, out_dir = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    ids = [json.loads(line)["id"] for line in data.open(encoding="utf-8")]
    for name, text in OUTPUTS.items():
        with (out_dir / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for i in ids:
                f.write(json.dumps({"id": i, "output": text}) + "\n")
        print(f"{out_dir / name}.jsonl: {len(ids)} rows")
