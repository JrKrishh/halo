"""Every distinct private-pattern match in the staged dataset, with counts (stage_dataset.py prints only 40 lines).
Usage (from the project root):  python -I -X utf8 scripts/scan_kinds.py"""
import collections
import gzip
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from stage_dataset import OUT, PRIVATE  # noqa: E402

c = collections.Counter()
for p in OUT.rglob("*"):
    if p.is_file():
        data = p.read_bytes()
        for m in PRIVATE.finditer(gzip.decompress(data) if p.suffix == ".gz" else data):
            c[m.group(0)[:40]] += 1
for k, v in c.most_common():
    print(v, repr(k))
