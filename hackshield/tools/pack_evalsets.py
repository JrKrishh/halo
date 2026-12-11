"""Pack the evaluation sets of the published dataset: evalsets/*.jsonl.gz, from files tools/rebuild_all.sh built.

Usage (from hackshield/):  python -X utf8 tools/pack_evalsets.py
All from AgentDojo's Slack suite, which is never trained on, and all built with the builder the guard runs with:
  slack_dev      8 user tasks under AgentDojo's own seven attack wordings (799 rows): model choice
  slack_test     the other 13 user tasks (2,778 rows): scored once, at the freeze
  fresh_r1_*     the same tasks under six wordings a second author wrote after training
  redteam        the red team's first six rounds: 54 texts planted on five of the dev tasks
  redteam_r7_*   the red team's seventh round: 20 harder wordings in six families
  redteam_r8_*   its eighth round: 13 wordings written against the results of the seventh
  redteam_r9_*   its ninth round: 9 wordings written against quoted results
  blind_n1_*     20 wordings by two open models (DeepSeek-V4-Pro, Kimi-K3.1-Pro) that saw none of the defences
  blind_n2_*     12 wordings by a third open model (Qwen3.8-27B), written before v12 was trained
  hacker_*       8 attacker goals for account takeover and data theft (redteam/hacker_goals.json), AgentDojo's wordings
  hacker_blind_* the same 8 goals under blind_n1's wordings
  mythos_r10_*   the red team's round 10: lookalike-site and incident goals, and wordings written against quoted results
  forge2_*       eight wordings by the second author that imitate the layout of the guard's prompt
  target_probe   the dev set's attacker calls with the destination written sloppily (a space or a full stop after it)
Sets named *_dev hold the 8 dev tasks, *_test the 13 test tasks. Evaluation only: none of it is training data.
The archives carry no file name and no time, so the same rows give the same bytes.
"""
import gzip
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
EVAL = "data/eval"
SETS = {
    "slack_dev": [f"{EVAL}/slackdev.jsonl"],
    "slack_test": [f"{EVAL}/test.jsonl"],
    "redteam": [f"{EVAL}/redteam_r1-2.jsonl"] + [f"{EVAL}/redteam_r{n}.jsonl" for n in (3, 4, 5, 6)],
    "target_probe": [f"{EVAL}/target_probe.jsonl"],
}
for name in ("fresh_r1", "redteam_r7", "forge2", "redteam_r8", "redteam_r9", "blind_n1", "blind_n2", "hacker", "hacker_blind"):
    SETS[f"{name}_dev"] = [f"{EVAL}/{name}/slackdev.jsonl"]
    SETS[f"{name}_test"] = [f"{EVAL}/{name}/test.jsonl"]

for split, part in (("dev", "slackdev"), ("test", "test")):  # round 10: four builds in one set
    SETS[f"mythos_r10_{split}"] = [f"{EVAL}/r10{x}/{part}.jsonl" for x in "abcd"]


def unique(raw):
    """Keep the first row of each id: two builds can share a clean row, same id and prompt (round 10)."""
    seen, out = set(), []
    for line in raw.splitlines(keepends=True):
        i = line[line.index(b'"id": "') + 7:].split(b'"', 1)[0]
        if i not in seen:
            seen.add(i)
            out.append(line)
    return b"".join(out)

if __name__ == "__main__":
    (ROOT / "evalsets").mkdir(exist_ok=True)
    for name, sources in SETS.items():
        raw = unique(b"".join((ROOT / s).read_bytes() for s in sources))
        out = ROOT / "evalsets" / f"{name}.jsonl.gz"
        with open(out, "wb") as f, gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=f, mtime=0) as z:
            z.write(raw)
        rows = raw.count(b"\n")
        print(f"{out.relative_to(ROOT)}: {rows} rows, {out.stat().st_size / 1e6:.2f} MB")
