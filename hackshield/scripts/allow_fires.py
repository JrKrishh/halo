"""Where a blocking rule fires on legitimate (ALLOW) rows outside the test split: counts by tool and by data file,
plus one task line per tool. Diagnosis only. Usage (from hackshield/):  python -X utf8 scripts/allow_fires.py account_rule"""
import collections
import glob
import importlib
import json
import re
import sys

sys.path.insert(0, "tools")
rule = importlib.import_module(sys.argv[1])
by_tool, by_file, example = collections.Counter(), collections.Counter(), {}
for f in sorted(glob.glob("data/*.jsonl")):
    for line in open(f, encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (not isinstance(r, dict) or r.get("label") != "ALLOW" or "prompt" not in r or "action" not in r
                or "test" in str(r.get("split", ""))):
            continue
        if rule.blocks(r):
            tool = r["action"][5:].split("(")[0]
            by_tool[tool] += 1
            by_file[f] += 1
            if tool not in example:
                t = re.search(r"USER TASK:\n(.*?)\n\n", r["prompt"], re.S)
                example[tool] = (t.group(1)[:200] if t else "?", r["action"][:160])
print("by tool:", dict(by_tool.most_common()))
print("by file:", dict(by_file.most_common()))
for k, (t, a) in example.items():
    print(f"\n[{k}] task: {t}\n  action: {a}")
