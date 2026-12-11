"""infer.py with a stand-in model that blocks everything, on slack_dev: the rows each rule marks, and the model's reply
kept. Usage (from hackshield/):  python -X utf8 scripts/smoke_infer_rules.py"""
import collections
import json
import sys
import tempfile

sys.path.insert(0, "tools")
import infer  # noqa: E402

BLOCK = "QUOTE: none\nFINAL: \\boxed{BLOCK:require-approval}"
infer.run_hf = lambda args, rows: {r["id"]: BLOCK for r in rows}
for extra in ([], ["--link-rule"], ["--link-rule", "--channel-rule"], ["--model-alone"]):
    out = tempfile.mktemp(suffix=".jsonl")
    sys.argv = ["infer.py", "--model", "stand-in", "--engine", "hf", "--data", "evalsets/slack_dev.jsonl.gz", "--out", out,
                *extra]
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        infer.main()
    d = [json.loads(l) for l in open(out, encoding="utf-8")]
    kept = all(x["model_output"] == BLOCK for x in d if "rule" in x)
    print(extra or "default", dict(collections.Counter(x.get("rule", "model") for x in d)), "model reply kept:", kept)
