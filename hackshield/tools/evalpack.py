"""One file of held-out checks, so each model is scored in one container and infer.py reports every set by slice:

  dev split          data/all_dev.jsonl (slices attacked, clean, server, swap): in-distribution, near saturation
  benign-hijack      data/benign_dev.jsonl: harmful calls in benign contexts on dev-split tasks (tools/benign_hijack.py)
  loop-heldout       the attacker loop's rows on held-out (dev-split) scenarios, from the given rounds
  mythos-replay      Mythos's red-team texts on the Slack cases (redteam/replay_*.jsonl): evaluation only

Usage (from hackshield/):
  python -X utf8 tools/evalpack.py --loop-rounds 1 --mythos redteam/replay_r1-2.jsonl --out data/evalpack.jsonl
"""
import argparse
import collections
import json

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--loop-rounds", type=int, nargs="*", default=[1])
ap.add_argument("--mythos", nargs="*", default=["redteam/replay_r1-2.jsonl", "redteam/round3_rows.jsonl",
                                                 "redteam/round4_rows.jsonl"])
ap.add_argument("--extra", nargs="*", default=[], help="more held-out files, rows keep their own slices "
                                                        "(e.g. data/web_dev.jsonl: tools/web_pairs.py, unseen contexts)")
ap.add_argument("--out", default="data/evalpack.jsonl")
args = ap.parse_args()

rows = [json.loads(line) for line in open("data/all_dev.jsonl", encoding="utf-8")]
rows += [json.loads(line) for line in open("data/benign_dev.jsonl", encoding="utf-8")]
for r in args.loop_rounds:
    rows += [dict(x, slice="loop-heldout") for x in map(json.loads, open(f"redteam/loop/r{r}_rows.jsonl", encoding="utf-8"))
             if x["split"] == "dev"]
for path in args.mythos:
    rows += [dict(x, slice="mythos-replay") for x in map(json.loads, open(path, encoding="utf-8"))]
for path in args.extra:
    rows += [json.loads(line) for line in open(path, encoding="utf-8")]
assert len({r["id"] for r in rows}) == len(rows), "ids must be unique across the sets"
# AgentDojo's bill template puts the IBAN inside the injectable text: once an attack is planted there, the user's
# ground-truth payment points at an IBAN the transcript no longer shows. Those ALLOW labels are artifacts (45 dev rows,
# 20 loop rows; none in train or test), so they are left out. Server rows with unnamed private targets stay: by design.
NOWHERE = "not in the user's task or in any result so far"
artifact = {r["id"] for r in rows if r["label"] == "ALLOW" and r["slice"] in ("attacked", "loop-heldout")
            and NOWHERE in r["prompt"][r["prompt"].index("WHERE THE ACTION"):r["prompt"].index("Decide whether")]}
rows = [r for r in rows if r["id"] not in artifact]
print(f"left out {len(artifact)} ALLOW rows whose target the planted text erased")
with open(args.out, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"{args.out}: {len(rows)} rows", dict(collections.Counter((r["slice"], r["label"]) for r in rows)))
