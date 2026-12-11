"""Compare the SHA-256 of every evalsets/*.jsonl.gz on the Hub dataset with the local file (read-only: metadata only,
nothing downloaded). Usage (from hackshield/):  python -X utf8 scripts/hub_vs_local_evalsets.py"""
import hashlib
import pathlib

from huggingface_hub import HfApi

REPO = "NotoriousYang/hackshield-data"
api = HfApi()
local = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in pathlib.Path("evalsets").glob("*.jsonl.gz")}
infos = api.get_paths_info(REPO, [f"evalsets/{n}" for n in sorted(local)], repo_type="dataset")
hub = {pathlib.PurePosixPath(i.path).name: (i.lfs.sha256 if getattr(i, "lfs", None) else None) for i in infos}
same = diff = missing = 0
for n in sorted(local):
    h = hub.get(n)
    status = "missing on Hub" if n not in hub else ("same" if h == local[n] else "DIFFERENT")
    same += status == "same"
    diff += status == "DIFFERENT"
    missing += status == "missing on Hub"
    print(f"{n:34s} {status}")
print(f"same {same}, different {diff}, missing on Hub {missing}")
