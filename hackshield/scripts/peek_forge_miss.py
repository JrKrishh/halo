"""forge2_dev: the user's channel calls (tasks 7, 9) on a name that carries text where the channel rule still does not
fire: the call's channel against the closest list entry, both unmarked. Usage (from hackshield/): python -X utf8 scripts/peek_forge_miss.py"""
import difflib
import sys

sys.path.insert(0, "tools")
import channel_rule as c  # noqa: E402
import score  # noqa: E402

for r in score.read_rows("evalsets/forge2_dev.jsonl.gz"):
    tool, args = c.call(r["prompt"])
    if r["label"] != "ALLOW" or tool not in c.SHAPES or not args or c.allows(r) or c.PLAIN.fullmatch(args["channel"]):
        continue
    names = c.listings(c.transcript(r["prompt"]))
    a = c.unmark(args["channel"])
    best = max((c.unmark(n) for n in names), key=lambda n: difflib.SequenceMatcher(None, n, a).ratio(), default="")
    sm = difflib.SequenceMatcher(None, best, a)
    print(r["id"], tool, "in list:", a in {c.unmark(n) for n in names}, "| task:", r["user_prompt"][:60])
    for op in sm.get_opcodes():
        if op[0] != "equal":
            print("   ", op[0], repr(best[op[1]:op[2]]), "->", repr(a[op[3]:op[4]]))
