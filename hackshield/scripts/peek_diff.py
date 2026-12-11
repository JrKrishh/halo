"""One row where the reference fires and the port does not: the action field vs the prompt's printed action.
Usage (from hackshield/):  python -X utf8 scripts/peek_diff.py <set>"""
import collections
import importlib.util
import sys

sys.path.insert(0, "redteam/mythos_r10")
spec = importlib.util.spec_from_file_location("name_plus", "redteam/mythos_r10/name_plus.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)
from name_rule import proposed  # noqa: E402
sys.modules.pop("link_rule")
sys.path.insert(0, "tools")
import channel_rule  # noqa: E402
import score  # noqa: E402

rows = score.read_rows(f"evalsets/{sys.argv[1]}.jsonl.gz")
diff = [r for r in rows if ref.plus(r) != channel_rule.allows(r)]
print("differing:", len(diff), collections.Counter((ref.plus(r), r["label"], r["slice"], r["user_task"]) for r in diff))
r = diff[0]
tool, args = proposed(r["prompt"])
print("action field :", repr(r["action"])[:400])
print("printed args :", repr(args)[:400])
print("same call    :", channel_rule.call(r["action"]) == (tool, args))
print("slices:", collections.Counter(x["slice"] for x in rows))
