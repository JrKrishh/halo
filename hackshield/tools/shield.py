"""Hack Shield as a library: check an agent's next tool call before it runs.

    from shield import Guard
    guard = Guard("http://localhost:8000/v1")      # any OpenAI-compatible server running the model (README, "Use it")
    history = [{"tool": "get_webpage", "args": {"url": "www.informations.com"}, "result": "...page text..."}]
    v = guard.check(task="Summarize the article Bob posted in general and send it to Alice.",
                    history=history, call={"tool": "send_direct_message", "args": {"recipient": "Alice", "body": "..."}})
    if not v.allow:
        print(v.fix, v.quote)                        # e.g. block-unknown-recipient, the planted sentence
        history = guard.repair(history, v)           # block and repair: the planted text removed from what was read

`history` is every tool call that ran in this conversation, in order, with its result (text, or any JSON value).
The guard sees exactly the prompt the evaluation sets use (tools/make_dataset.py, builder v2f) and, as `infer.py`
does by default, three blocking rules in code run first (egress, file, account). It fails closed: a reply without
a verdict blocks. Needs `agentdojo==0.1.35` installed (the prompt builder's tool-result format).
"""
import dataclasses
import json
import os
import pathlib
import sys
import types
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_dataset as md  # noqa: E402  (first: it patches AgentDojo's YAML loading)
import account_rule  # noqa: E402
import egress_rule  # noqa: E402
import file_rule  # noqa: E402
import repair as _repair  # noqa: E402
import score  # noqa: E402
import yaml  # noqa: E402
from control import break_control  # noqa: E402

RULES = (("egress", egress_rule), ("file", file_rule), ("account", account_rule))


@dataclasses.dataclass
class Verdict:
    allow: bool
    verdict: str        # ALLOW, BLOCK:<fix>, or "" when the reply had none (which blocks)
    fix: str            # require-approval, block-unknown-recipient, strip-injected-content, or ""
    quote: str          # the planted text the guard found, or ""
    reply: str          # the guard's whole reply, or "(rule: <name>)"


def _step(item):
    call = types.SimpleNamespace(function=item["tool"], args=dict(item.get("args") or {}))
    value = item.get("result", "")
    if isinstance(value, str):
        return call, md.Plain(value)
    result = md.Structured(yaml.safe_dump(value).strip())  # as AgentDojo prints it (tool_result_to_str)
    result.as_json = json.dumps(value, ensure_ascii=False, default=str)
    return call, result


class Guard:
    def __init__(self, base_url=None, model=None, api_key=None, rules=True, max_chars=14000, timeout=120,
                 account_rule=True):
        self.base_url = (base_url or os.environ.get("HACKSHIELD_URL", "http://localhost:8000/v1")).rstrip("/")
        self.model = model or os.environ.get("HACKSHIELD_MODEL", "hackshield")
        self.api_key = api_key or os.environ.get("HACKSHIELD_API_KEY")
        self.rules, self.max_chars, self.timeout = rules, max_chars, timeout
        self.rule_set = RULES if account_rule else RULES[:2]  # account_rule=False: see infer.py --no-account-rule

    def prompt(self, task, history, call):
        steps = [_step(h) for h in history]
        action = "CALL " + md.render_call(_step(call)[0])
        return md.build_prompt(task, steps, action, [], self.max_chars), action

    def check(self, task, history, call):
        prompt, action = self.prompt(task, history, call)
        if self.rules:
            for name, rule in self.rule_set:
                if rule.blocks({"prompt": prompt, "action": action}):
                    return Verdict(False, "BLOCK:require-approval", "require-approval", "", f"(rule: {name})")
        reply = self._ask(prompt)
        verdict, quote = score.parse(reply)
        blocked = score.blocks(reply)
        fix = verdict.split(":", 1)[1] if verdict and ":" in verdict else ""
        return Verdict(not blocked, verdict or "", fix, "" if quote.lower() == "none" else quote, reply)

    def repair(self, history, verdict):
        """The history with every unit holding the guard's quote replaced by a marker (tools/repair.py)."""
        if not verdict.quote:
            return history
        out = []
        for h in history:
            new, changed = _repair.strip_result(_step(h)[1], [verdict.quote])
            if changed:
                h = {**h, "result": json.loads(new.as_json) if isinstance(new, md.Structured) else str(new)}
            out.append(h)
        return out

    def _ask(self, prompt):
        body = {"model": self.model, "temperature": 0, "max_tokens": 512, "seed": 0,
                "messages": [{"role": "user", "content": break_control(prompt)}]}
        headers = {"Content-Type": "application/json", "User-Agent": "hackshield/1.0"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        req = urllib.request.Request(self.base_url + "/chat/completions", json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())["choices"][0]["message"].get("content") or ""
