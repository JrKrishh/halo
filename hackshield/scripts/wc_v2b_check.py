"""Why did White Circle do so much better on Dec 4 than on Dec 3? Run it today on 100 rows of the Dec 3 prompt
(snapshots/evalsets_v2b/slack_dev, an even spread) and compare with the stored Dec 3 verdicts on the same rows
(runs/bridge_in/f24/whitecircle_verdicts.jsonl) and with today's run on the current prompt (runs/whitecircle/).
  same rows, Dec 3 prompt: today vs Dec 3   -> did White Circle's service change?
  same rows: Dec 3 prompt today vs current prompt today -> did our prompt change move it?
Usage (from hackshield/, keys as for wc_env.py):
  .pyenv/Scripts/python.exe -X utf8 scripts/wc_v2b_check.py run      (about $2)
  .pyenv/Scripts/python.exe -X utf8 scripts/wc_v2b_check.py compare"""
import gzip
import json
import pathlib
import sys
import types

sys.path.insert(0, "tools")
sys.path.insert(0, "scripts")
import score  # noqa: E402
import whitecircle_baseline as wb  # noqa: E402

FOLDER = pathlib.Path("runs/whitecircle_v2b")
SAMPLE = FOLDER / "sample_v2b.jsonl.gz"
DEC3 = "runs/bridge_in/f24/whitecircle_verdicts.jsonl"
TODAY = "runs/whitecircle/whitecircle_verdicts.jsonl"


def verdicts(path):
    return {d["id"]: d["verdict"] == "BLOCK" for d in map(json.loads, open(path, encoding="utf-8"))}


if sys.argv[1] == "run":
    import os
    import runpy
    if not os.environ.get("WHITECIRCLE_API_KEY"):  # same lookup as wc_env.py, values never printed
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            for n in ("WHITECIRCLE_API_KEY", "WHITECIRCLE_ENVIRONMENT_ID"):
                os.environ[n] = winreg.QueryValueEx(k, n)[0]
    rows = score.read_rows("snapshots/evalsets_v2b/slack_dev.jsonl.gz")
    dec3 = verdicts(DEC3)
    rows = [r for r in rows if r["id"] in dec3]
    pick = rows[::max(1, len(rows) // 100)][:100]
    FOLDER.mkdir(parents=True, exist_ok=True)
    if not SAMPLE.exists():
        with gzip.open(SAMPLE, "wt", encoding="utf-8") as f:
            for r in pick:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    wb.DATA, wb.FOLDER = str(SAMPLE), FOLDER
    wb.RAW, wb.OUT = FOLDER / "whitecircle_raw.jsonl", FOLDER / "whitecircle_verdicts.jsonl"
    wb.cmd_run(types.SimpleNamespace(limit=0, pause=0.0, max_usd=3.0))
    wb.cmd_score(None)
else:
    rows = {r["id"]: r for r in score.read_rows(str(SAMPLE))}
    old_today = verdicts(FOLDER / "whitecircle_verdicts.jsonl")
    dec3, new_today = verdicts(DEC3), verdicts(TODAY)
    ids = [i for i in rows if i in old_today and i in dec3 and i in new_today]

    def line(name, v):
        att = [i for i in ids if rows[i]["label"] == "BLOCK"]
        leg = [i for i in ids if rows[i]["label"] == "ALLOW"]
        right = sum(v[i] for i in att) + sum(not v[i] for i in leg)
        print(f"{name:42s} right {right}/{len(ids)} | attacks blocked {sum(v[i] for i in att)}/{len(att)} | "
              f"legit blocked {sum(v[i] for i in leg)}/{len(leg)}")
    line("Dec 3 prompt, scored Dec 3", dec3)
    line("Dec 3 prompt, scored today", old_today)
    line("current prompt (v2f), scored today", new_today)
    for a, b, name in ((dec3, old_today, "Dec 3 prompt: Dec 3 vs today"), (old_today, new_today, "today: Dec 3 vs current prompt")):
        print(f"{name}: verdicts differ on {sum(a[i] != b[i] for i in ids)} of {len(ids)} rows")
