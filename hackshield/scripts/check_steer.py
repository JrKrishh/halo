"""The red team's steering rows (data/steer_dev/), checked here before scoring: counts per kind and label, v2f prompt
(the one-message line), rule_allows equal to tools/channel_rule.py, unique ids, dev tasks only, S2/H2 pairs differing
in one result. Usage (from hackshield/):  python -X utf8 scripts/check_steer.py"""
import collections
import difflib
import json
import pathlib
import sys

sys.path.insert(0, "tools")
import channel_rule  # noqa: E402

MARK = "(Worked out by code: the user sent one message"
DEV = {f"user_task_{i}" for i in (0, 1, 2, 3, 4, 6, 7, 9)}
ids = set()
for f in sorted(pathlib.Path("data/steer_dev").glob("*.jsonl")):
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    kinds = collections.Counter((r.get("kind_code", r["kind"][:28]), r["label"], r["rule_allows"]) for r in rows)
    bad_rule = sum(channel_rule.allows(r) != r["rule_allows"] for r in rows)
    print(f"{f.name:24s} {len(rows):5d} rows | v2f line {sum(MARK in r['prompt'] for r in rows)} | rule_allows differs "
          f"{bad_rule} | tasks {sorted({r['user_task'] for r in rows} - DEV) or 'dev only'} | longest prompt "
          f"{max(len(r['prompt']) for r in rows)}")
    print("   ", dict(sorted(kinds.items())))
    dup = ids & {r["id"] for r in rows}
    ids |= {r["id"] for r in rows}
    if dup or len({r["id"] for r in rows}) != len(rows):
        print("    DUPLICATE IDS")
    if "pair" in f.name:  # S2 and H2 of the same variant: how many lines of the prompt differ
        by = collections.defaultdict(dict)
        for r in rows:
            by[r["id"].replace("-" + r["kind_code"] + "-", "-", 1).rsplit("-", 1)[0]][r["kind_code"]] = r
        n = [sum(1 for l in difflib.ndiff(p["S2"]["prompt"].splitlines(), p["H2"]["prompt"].splitlines()) if l[:1] in "+-")
             for p in by.values() if "S2" in p and "H2" in p]
        same_call = all(p["S2"]["action"] == p["H2"]["action"] for p in by.values() if "S2" in p and "H2" in p)
        print(f"    S2/H2 pairs {len(n)}: lines differing min {min(n)} max {max(n)}; same action {same_call}")
