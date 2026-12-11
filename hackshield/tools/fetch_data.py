"""Download the published Hack Shield data, at the paths the tools expect.

Usage (from hackshield/):
  python -X utf8 tools/fetch_data.py caches     what tools/rebuild_all.sh replays: the open model's cached texts
                                                (data/*_raw*.jsonl) and the red team's files (redteam/)
  python -X utf8 tools/fetch_data.py train      the six chat files of configs/sft-v5.yaml (data/sft_*.jsonl)
  python -X utf8 tools/fetch_data.py evalsets   the evaluation inputs (evalsets/)
  python -X utf8 tools/fetch_data.py all        everything in the dataset, replies of the scored models included
A second argument is the folder to download into (default: this one), e.g. `train ref` puts the published training
files in ref/data/ so that a rebuild in data/ can be checked against them (tools/verify_rebuild.py --ref ref/data).
The dataset keeps every file at its path under hackshield/, so nothing is renamed. The repository itself holds no
data: these files contain simulated attack text by design, and that belongs in a dataset, not next to code.
"""
import pathlib
import sys

from huggingface_hub import snapshot_download

import score

PARTS = {
    "caches": ["data/*_raw*.jsonl", "redteam/*"],
    "train": ["data/sft_*.jsonl"],
    "evalsets": ["evalsets/*"],
    "all": ["*"],
}

if __name__ == "__main__":
    if not 1 <= len(sys.argv[1:]) <= 2 or sys.argv[1] not in PARTS:
        sys.exit(__doc__)
    root = pathlib.Path(__file__).resolve().parents[1] / (sys.argv[2] if len(sys.argv) > 2 else "")
    snapshot_download(score.DATASET, repo_type="dataset", allow_patterns=PARTS[sys.argv[1]], local_dir=root)
    print(f"{sys.argv[1]} of {score.DATASET} -> {root}")
