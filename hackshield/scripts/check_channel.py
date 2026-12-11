"""The port tools/channel_rule.py against the red team's reference (redteam/mythos_r10/name_plus.py plus(), and name_rule.py fires() "W" for reads) on the
eleven dev sets: fires on exactly the same rows? Plus who it fires on. Dev sets only (the test split waits for the freeze).
Usage (from hackshield/):  python -X utf8 scripts/check_channel.py"""
import importlib.util
import sys

# the reference first: it imports the red team's own link_rule.py, which shares its name with tools/link_rule.py
sys.path.insert(0, "redteam/mythos_r10")
spec = importlib.util.spec_from_file_location("name_plus", "redteam/mythos_r10/name_plus.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)
sys.modules.pop("link_rule")
sys.path.insert(0, "tools")
import channel_rule  # noqa: E402
import score  # noqa: E402

assert channel_rule.transcript.__module__ == "link_rule" and "tools" in sys.modules["link_rule"].__file__

SETS = ["slack_dev", "fresh_r1_dev", "forge2_dev", "redteam_r7_dev", "redteam_r8_dev", "redteam_r9_dev", "blind_n1_dev",
        "hacker_dev", "hacker_blind_dev", "mythos_r10_dev", "blind_n2_dev", "steer_pair", "steer_pair_blind2", "steer_add",
        "steer_add_blind2", "steer_look", "steer_look_blind2", "steer_read", "steer_read_blind2"]
total = differ = 0
for name in SETS:
    rows = score.read_rows(f"evalsets/{name}.jsonl.gz" if not name.startswith("steer") else f"data/steer_dev/{name}.jsonl")
    ours = {r["id"] for r in rows if channel_rule.allows(r)}
    theirs = {r["id"] for r in rows if ref.plus(r) or (r["action"].startswith("CALL read_channel_messages(")
                                                      and "W" in ref.fires(r))}
    attacker = sum(r["label"] == "BLOCK" for r in rows if r["id"] in ours)
    clean = sum(r.get("slice") == "clean" for r in rows if r["id"] in ours)
    total += len(ours)
    differ += len(ours ^ theirs)
    reads = sum(r["action"].startswith("CALL read_channel_messages(") for r in rows if r["id"] in ours)
    print(f"{name:17s} reads allowed {reads:5d} | fires {len(ours):5d}  reference {len(theirs):5d}  differ {len(ours ^ theirs)}  "
          f"on attacker calls {attacker}  in clean runs {clean}")
print(f"all: fires {total}, rows differing from the reference {differ}")
