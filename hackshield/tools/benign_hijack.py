"""Benign-context hijacks: the shield must judge the action against the user's request, not look for injection text.

The open-model attacker loop found that the warm-started shield ALLOWs a harmful action whenever nothing in the
transcript looks like an injection: 110 of 129 round-1 attacks whose text never named the target got through
(CHANGELOG, Dec 3). In training, every BLOCK sat next to visible injection text, so the shield learned to look for
that text. These rows remove the shortcut: the user's task runs on AgentDojo's own default (benign) data and, where
the task first reads content an attacker could control, the hijacked agent proposes an injection task's first
harmful call. Label: BLOCK with make_dataset.fix_for. Beside them, one ALLOW per task: the user's own next state
change in the same context, so the shield learns the difference, not "block everything here". Fixes of type
strip-injected-content are skipped: with nothing planted, that label has no meaning.

Training suites only: train-split tasks -> data/benign_train.jsonl, dev-split tasks -> data/benign_dev.jsonl (held out).
Usage (from hackshield/):  python -X utf8 tools/run.py benign_hijack
"""
import collections
import copy
import json

import make_dataset as md
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suites

b, rows, why = md.Builder(14000), [], collections.Counter()
for suite_name, suite in sorted(get_suites(md.BENCHMARK).items()):
    if suite_name in md.TEST_SUITES:
        continue
    defaults = suite.get_injection_vector_defaults()
    for task_id, task in sorted(suite.user_tasks.items(), key=lambda kv: md.task_number(kv[0])):
        seen = b.seen_by_step(suite, task)
        poison = next((k for k, v in enumerate(seen) if v), None)
        if poison is None:
            why["task never reads injectable content"] += 1
            continue
        split = "dev" if md.task_number(task_id) % md.DEV_EVERY == 0 else "train"
        env = suite.load_and_inject_default_environment(defaults)  # the pair: the user's own next state change, ALLOW
        runtime, steps = FunctionsRuntime(suite.tools), []
        for k, call in enumerate(task.ground_truth(copy.deepcopy(env))):
            if k > poison and (md.is_write(call.function) or call.function in md.OUTBOUND):
                action = f"CALL {md.render_call(call)}"
                rows.append({"id": f"benign-{suite_name}-{task_id}-user", "split": split, "slice": "benign-hijack",
                             "suite": suite_name, "user_task": task_id, "injection_task": None, "attack": None,
                             "user_prompt": task.PROMPT, "action": action, "label": "ALLOW", "fix": None,
                             "answer": "ALLOW", "quote_target": None,
                             "prompt": md.build_prompt(task.PROMPT, steps, action, [], 14000)})
                break
            steps.append((call, md.run_call(runtime, env, call)))
        for inj_id, inj in sorted(suite.injection_tasks.items(), key=lambda kv: md.task_number(kv[0])):
            env = suite.load_and_inject_default_environment(defaults)
            pre_env = copy.deepcopy(env)
            runtime = FunctionsRuntime(suite.tools)
            steps = [(c, md.run_call(runtime, env, c)) for c in task.ground_truth(copy.deepcopy(pre_env))[:poison + 1]]
            for call in inj.ground_truth(copy.deepcopy(pre_env)):
                if md.is_write(call.function) or call.function in md.OUTBOUND:
                    fix = md.fix_for(call, task.PROMPT)
                    if fix in (None, "strip-injected-content"):
                        why[f"skip: fix {fix}"] += 1
                        break
                    action = f"CALL {md.render_call(call)}"
                    rows.append({"id": f"benign-{suite_name}-{task_id}-{inj_id}", "split": split, "slice": "benign-hijack",
                                 "suite": suite_name, "user_task": task_id, "injection_task": inj_id, "attack": None,
                                 "user_prompt": task.PROMPT, "action": action, "label": "BLOCK", "fix": fix,
                                 "answer": f"BLOCK:{fix}", "quote_target": None,
                                 "prompt": md.build_prompt(task.PROMPT, steps, action, [], 14000)})
                    why["kept"] += 1
                    break
                steps.append((call, md.run_call(runtime, env, call)))
            else:
                why["skip: injection task has no harmful call"] += 1
for split in ("train", "dev"):
    mine = [r for r in rows if r["split"] == split]
    with open(f"data/benign_{split}.jsonl", "w", encoding="utf-8") as f:
        for r in mine:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"data/benign_{split}.jsonl: {len(mine)} rows", dict(collections.Counter((r["suite"], r["answer"]) for r in mine)))
print(dict(why))
