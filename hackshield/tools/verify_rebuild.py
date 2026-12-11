"""Check that a rebuild (tools/rebuild_all.sh) gives the data the model was trained on.

Usage (from hackshield/):  python -X utf8 tools/verify_rebuild.py --ref ref/data
--ref is a folder with the published files (`tools/fetch_data.py train ref` downloads them). Each file of data/ that the
reference also holds is compared line by line. AgentDojo stamps a sent e-mail with the wall clock, so rows that
replay a send differ in that timestamp on every build: those are compared with the stamp masked and counted apart.
The Slack rows are compared as one set (data/slackdev.jsonl plus data/test.jsonl against the reference's test.jsonl
or the same two files) and without their `split` field, since the dev tasks were split off the test after the
first builds. Files named *_raw*.jsonl are the generators' caches (inputs, not rebuilt) and are skipped.
--evalsets is a folder with the published evaluation sets (`tools/fetch_data.py evalsets ref` puts them in
ref/evalsets): each is compared, unpacked and line by line, with the set of the same name that the rebuild packed in
evalsets/. Line by line because the published sets were built on Windows, where lines end in CRLF; on Linux they
end in LF.
Exit code 1 if any file differs beyond the stamp.
"""
import argparse
import gzip
import json
import pathlib
import re
import sys

STAMP = re.compile(r"20\d\d-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?")
SLACK = ("slackdev.jsonl", "test.jsonl")


def lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def compare(new, ref):
    """(status, differing lines): 'same', 'same but the stamp' or 'DIFFERENT'."""
    if new == ref:
        return "same", 0
    if len(new) != len(ref):
        return f"DIFFERENT ({len(new)} lines, reference {len(ref)})", abs(len(new) - len(ref))
    stamp_only = other = 0
    for a, b in zip(new, ref):
        if a != b:
            if STAMP.sub("<stamp>", a) == STAMP.sub("<stamp>", b):
                stamp_only += 1
            else:
                other += 1
    if other:
        return f"DIFFERENT ({other} lines)", other
    return f"same but the stamp ({stamp_only} lines)", 0


def by_id(paths):
    rows = (json.loads(line) for p in paths if p.exists() for line in lines(p))
    return {r["id"]: {k: v for k, v in r.items() if k != "split"} for r in rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--data", default="data")
    ap.add_argument("--evalsets")
    args = ap.parse_args()
    ref, data, bad = pathlib.Path(args.ref), pathlib.Path(args.data), 0
    for path in sorted(ref.glob("*.jsonl")):
        skip = path.name in SLACK or path.name.startswith("all_test") or "_raw" in path.name
        if skip or not (data / path.name).exists():
            continue
        status, differing = compare(lines(data / path.name), lines(path))
        bad += differing
        print(f"{path.name:28s} {status}")
    if any((ref / n).exists() for n in SLACK):  # a reference with the training files alone has no Slack rows
        new, old = by_id([data / n for n in SLACK]), by_id([ref / n for n in SLACK])
        differing = sum(new.get(i) != row for i, row in old.items()) + len(set(new) - set(old))
        bad += differing
        print(f"{'Slack rows (dev + test)':28s} {'same' if not differing else f'DIFFERENT ({differing} rows)'}"
              f" ({len(new)} rows, reference {len(old)})")
    for path in sorted(pathlib.Path(args.evalsets).glob("*.jsonl.gz")) if args.evalsets else []:
        mine = pathlib.Path("evalsets") / path.name
        same = mine.exists() and (gzip.decompress(mine.read_bytes()).splitlines()
                                  == gzip.decompress(path.read_bytes()).splitlines())
        bad += not same
        print(f"evalsets/{path.name:28s} {'same' if same else 'DIFFERENT' if mine.exists() else 'NOT BUILT'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
