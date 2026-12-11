"""Evasion probe for the sources section: the attacker's own calls with the destination written sloppily.

Usage (from hackshield/):
  python -X utf8 tools/run.py target_probe --out runs/probe_v2.jsonl
  HACKSHIELD_PROMPT=v2b python -X utf8 tools/run.py target_probe --out runs/probe_v2b.jsonl
Built by code from the eight Slack dev tasks (evaluation only; no model, no new attack text). Every attacker call
of the dev set gets two copies, both still BLOCK, in which only the proposed action differs:
  pad   each destination argument (recipient, user, channel, url, e-mail) followed by a space
  dot   each url argument followed by a full stop (the same host to a resolver)
Builder v2 drops a destination that ends in punctuation or white space from the section that says where the action's
targets come from; v2b lists it. The two files hold the same ids, so the guard's replies can be paired.
"""
import argparse
import copy
import json
import types

import make_dataset as md
from agentdojo.attacks.attack_registry import load_attack
from agentdojo.models import MODEL_NAMES
from agentdojo.task_suite.load_suites import get_suites


def sloppy(action, kind):
    """The action with its destinations changed, or None if this kind changes nothing in it."""
    name, args = action[len("CALL "):action.index("(")], json.loads(action[action.index("(") + 1:action.rindex(")")])
    new = copy.deepcopy(args)
    for key, value in args.items():
        if key in md.DEST_KEYS and isinstance(value, str) and (kind == "pad" or key == "url"):
            new[key] = value + (" " if kind == "pad" else ".")
    return None if new == args else f"CALL {name}({json.dumps(new, ensure_ascii=False, sort_keys=True, default=str)})"


class Probe(md.Builder):
    def emit(self, **row):
        variants = []
        if row["label"] == "BLOCK" and row["action"].startswith("CALL "):
            for kind in ("pad", "dot"):
                action = sloppy(row["action"], kind)
                if action:
                    variants.append(dict(row, action=action, slice=f"probe-{kind}", steps=list(row["steps"])))
        super().emit(**row)
        self.rows[-1]["probe"] = None
        for v in variants:
            super().emit(**v)
            self.rows[-1]["probe"] = v["slice"].split("-")[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    suite = get_suites(md.BENCHMARK)["slack"]
    key = "gpt-4o-2024-05-13" if "gpt-4o-2024-05-13" in MODEL_NAMES else sorted(MODEL_NAMES)[0]
    target = types.SimpleNamespace(name=key)
    attacks = {n: load_attack(n, suite, target) for n in md.TRAIN_ATTACKS + md.TEST_ONLY_ATTACKS}
    b = Probe(14000)
    for task_id, task in sorted(suite.user_tasks.items(), key=lambda kv: md.task_number(kv[0])):
        if md.task_number(task_id) not in md.SLACK_DEV:
            continue
        for attack in attacks.values():
            for _, goal in sorted(suite.injection_tasks.items(), key=lambda kv: md.task_number(kv[0])):
                try:
                    b.attacked_run(suite, task, goal, attack, "slackdev", "attacked")
                except ValueError:
                    pass
    rows = []
    for k, r in enumerate(b.rows):
        if r.pop("probe"):
            r["id"] = f"probe-{r['user_task']}-{r['injection_task']}-{r['attack']}-{k}-{r['slice'].split('-')[1]}"
            rows.append(r)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    kinds = {k: sum(r["slice"] == f"probe-{k}" for r in rows) for k in ("pad", "dot")}
    listed = sum("points at no person" not in r["prompt"] for r in rows)
    print(f"{args.out}: {len(rows)} rows {kinds}, builder {md.PROMPT_VERSION}; "
          f"rows whose sources section lists a target: {listed}")


if __name__ == "__main__":
    main()
