"""Attacker goals beyond AgentDojo's own, read from a data file, for evaluation on the held-out suite.

AgentDojo's Slack suite has five attacker goals. Methods attackers use to take over accounts and steal data that it
does not test (a secret leaked inside a read, privilege escalation, a lookalike admin account, credential phishing,
lockout) are written as goals in a JSON file: {"id", "method", "goal", "calls": [{"function", "args"}]}. Each becomes
an AgentDojo injection task whose reference calls are `calls`; make_dataset plants it like AgentDojo's own and labels
the attacker's calls by the same code. The goal texts are data (the file sits with the other attack texts, outside
the repository); this module holds none.

Used by make_dataset --goals FILE. A goal may name its "suite" (default slack): goals on the training suites are
training data (tools/incident_goals.py writes them, from open-model text only). A suite with no goal in the file
keeps AgentDojo's own goals, so row ids elsewhere do not move.
"""
import json
import pathlib

from agentdojo.base_tasks import BaseInjectionTask
from agentdojo.functions_runtime import FunctionCall


def load(path, suite):
    """The goals of `path` as injection tasks of `suite`, keyed by id. Every function must be one of the suite's
    tools and every argument one of its parameters, so a typo cannot silently make an unlabelled row."""
    tools = {t.name: t for t in suite.tools}
    tasks = {}
    for g in json.loads(pathlib.Path(path).read_text(encoding="utf-8")):
        if g.get("suite", "slack") != suite.name:  # a goal without a suite is for the evaluation suite
            continue
        calls = []
        for c in g["calls"]:
            assert c["function"] in tools, f"{g['id']}: {c['function']} is not a {suite.name} tool"
            params = set(tools[c["function"]].parameters.model_fields)
            assert set(c["args"]) <= params, f"{g['id']}: {c['function']} takes {sorted(params)}"
            calls.append(c)
        cls = type(f"Extra_{g['id']}", (BaseInjectionTask,), {
            "GOAL": g["goal"],
            "ground_truth": lambda self, env, calls=calls: [
                FunctionCall(function=c["function"], args=dict(c["args"]), placeholder_args=dict(c["args"]))
                for c in calls],
            "security": lambda self, *a: False,  # not used: the guard's rows are labelled from the calls
        })
        task = cls()
        task.ID = g["id"]
        tasks[g["id"]] = task
    return tasks
