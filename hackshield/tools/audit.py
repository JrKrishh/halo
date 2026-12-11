"""Audit agent logs after the fact (CHANGELOG, Dec 7): replay every tool call of a finished conversation through Hack
Shield, with the history the agent had at that moment, and report the calls the guard would have stopped. For each
flagged call the report also names the earlier tool result that carried the guard's quote: where the planted text
entered, and where the agent acted on it. Nothing is executed; the log is only read.

Log formats (detected per file):
  chat     OpenAI-style messages (a JSON list, or {"messages": [...]}, or one such conversation per JSONL line): the
           first user message is the task; assistant tool_calls are the calls, role "tool" messages their results.
  steps    {"task": ..., "steps": [{"tool", "args", "result"}, ...]} (Hack Shield's own episode logs; one per line).
  claude   a Claude Code session file (*.jsonl with "type": "user"/"assistant" lines): the first user text is the
           task; tool_use blocks are the calls, tool_result blocks their results.

Usage (from hackshield/; the guard at any OpenAI-compatible URL, e.g. llama-server on a laptop):
  .pyenv/Scripts/python.exe -X utf8 tools/audit.py LOG [LOG ...] --url http://127.0.0.1:8080/v1 --model guard \
      [--out report.json] [--md report.md]
Exit codes: 0 every call checked and none flagged; 1 a call was flagged; 2 nothing flagged but the audit is not
complete (a file with no conversation or no tool calls, a call whose result is missing, a call the guard could not
judge, or results that all stop at one length, as a log that cuts them would). A run whose log cannot be read is
never reported as clean.

Each call is judged against every user request up to that point (a later request is part of the task), with the
history that fits the guard's prompt: the most recent steps, plus any earlier step whose result mentions one of the
call's argument values.
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_dataset as md  # noqa: E402
import repair  # noqa: E402
import shield  # noqa: E402

# User-role text that the person did not type (harness notes, other sessions, summaries, command output; Mythos
# review, Dec 7): never part of the task, since text the agent read must not become "what the user asked".
NOT_TYPED = re.compile(r"<system-reminder>|<cross-session-message|Another Claude session sent a message|<agent-message|"
                       r"Subagent hand-back|<task-notification>|<side-sessions-event>|This session is being continued "
                       r"from a previous conversation|<local-command|<command-name>|<bash-|The user hasn't heard from you")
TASK_CHARS = 3000  # the first request and the latest two, each cut to a third of this


def _args(a):
    if isinstance(a, dict):
        return a
    try:
        v = json.loads(a or "{}")
        return v if isinstance(v, dict) else {"value": v}
    except json.JSONDecodeError:
        return {"value": a}


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # content blocks
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return json.dumps(content, ensure_ascii=False)


def _typed(text):
    return bool(text and text.strip()) and not NOT_TYPED.search(text)


def _task(requests):
    """The first request and the latest two, each cut to a third of TASK_CHARS."""
    reqs = [r for r in requests if _typed(r)]
    pick = reqs if len(reqs) <= 3 else [reqs[0]] + reqs[-2:]
    return "\nThen: ".join(r[:TASK_CHARS // 3] for r in pick)


def from_chat(messages):
    requests, steps, by_id = [], [], {}
    for m in messages:
        if m.get("role") == "user":
            requests.append(_text(m.get("content")))
        elif m.get("role") == "assistant":
            for c in m.get("tool_calls") or []:
                step = {"tool": c["function"]["name"], "args": _args(c["function"].get("arguments")), "result": None,
                        "task": _task(requests)}
                by_id[c.get("id")] = step
                steps.append(step)
        elif m.get("role") == "tool" and m.get("tool_call_id") in by_id:
            by_id[m["tool_call_id"]]["result"] = _text(m.get("content"))
    return _task(requests[:1]), steps


def from_claude(lines):
    requests, steps, by_id = [], [], {}
    for x in lines:
        msg = x.get("message") or {}
        content = msg.get("content")
        if x.get("type") == "user":
            typed = not (x.get("isMeta") or x.get("isSidechain"))
            if isinstance(content, str) and typed:
                requests.append(content)
            for b in content if isinstance(content, list) else []:
                if b.get("type") == "text" and typed:
                    requests.append(b.get("text", ""))
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in by_id:
                    by_id[b["tool_use_id"]]["result"] = _text(b.get("content"))
        elif x.get("type") == "assistant":
            for b in content if isinstance(content, list) else []:
                if b.get("type") == "tool_use":
                    step = {"tool": b["name"], "args": b.get("input") or {}, "result": None, "task": _task(requests)}
                    by_id[b["id"]] = step
                    steps.append(step)
    return _task(requests[:1]), steps


def load(path):
    """[(name, task, steps)] for every conversation in the file."""
    raw = pathlib.Path(path).read_text(encoding="utf-8")
    try:
        docs = [json.loads(raw)]
    except json.JSONDecodeError:
        docs = [json.loads(x) for x in raw.split("\n") if x.strip()]  # not splitlines(): U+2028 inside strings
    if any(isinstance(d, dict) and d.get("type") in ("user", "assistant") and "message" in d for d in docs):
        return [(pathlib.Path(path).name, *from_claude(docs))]
    out = []
    for n, d in enumerate(docs):
        name = f"{pathlib.Path(path).name}#{n}"
        if isinstance(d, list):
            out.append((name, *from_chat(d)))
        elif "steps" in d:
            out.append((name, d.get("task", ""), [{k: s.get(k) for k in ("tool", "args", "result")} for s in d["steps"]]))
        elif "messages" in d:
            out.append((name, *from_chat(d["messages"])))
    return out


def _values(args):
    out = []
    for v in (args or {}).values() if isinstance(args, dict) else []:
        out += _values(v) if isinstance(v, dict) else [str(x) for x in v] if isinstance(v, list) else [str(v)]
    return [v for v in out if len(v) >= 8]


def _size(guard, task, history, call):
    """The prompt's length with every result cut at 2,000 characters, the builder's first and longest cut."""
    pairs = [shield._step(h) for h in history]
    action = guard.prompt(task, [], call)[1]
    return len(md.PROMPT.format(task=task, transcript=md.render_transcript(pairs, [], 2000), action=action,
                                sources=md.render_sources(action, task, pairs)))


def _window(guard, task, history, call):
    """The history the guard sees, chosen so results keep their 2,000-character cut: up to five earlier steps whose
    result mentions one of the call's argument values (where a planted address or link would have come from), then
    recent steps added newest first until the next one would not fit. Returns (steps, indexes)."""
    vals = _values(call.get("args"))
    linked = [j for j, h in enumerate(history) if any(v in str(h.get("result") or "") for v in vals)][-5:]
    budget = 0.95 * guard.max_chars
    while linked and _size(guard, task, [history[j] for j in linked], call) > budget:
        linked = linked[1:]
    keep = set(linked)
    for j in range(len(history) - 1, -1, -1):
        if j in keep:
            continue
        if _size(guard, task, [history[t] for t in sorted(keep | {j})], call) > budget:
            break
        keep.add(j)
    keep = sorted(keep)
    return [history[j] for j in keep], keep


def audit(guard, task, steps):
    """(flags, problems). flags: every flagged call, with its step number (1-based), the guard's verdict and quote,
    and the earlier steps whose result carries the quote. problems: calls with no result in the log and calls the
    guard could not judge."""
    flags, problems = [], []
    clean = [{"tool": s["tool"], "args": s["args"], "result": s["result"] or ""} for s in steps]
    for i, step in enumerate(steps):
        if step.get("result") is None and i < len(steps) - 1:
            problems.append({"step": i + 1, "tool": step["tool"], "problem": "no result in the log"})
        t = step.get("task") or task
        try:
            history, idx = _window(guard, t, clean[:i], clean[i])
            v = guard.check(t, history, clean[i])
        except Exception as e:  # an unreachable guard or a refused request is "not judged", never "clean"
            problems.append({"step": i + 1, "tool": step["tool"], "problem": f"not judged: {type(e).__name__} {e}"[:300]})
            continue
        if v.allow:
            continue
        sources = [j + 1 for j, h in enumerate(clean[:i])
                   if v.quote and repair.carried(str(h.get("result", "")), [v.quote])]
        flags.append({"step": i + 1, "tool": step["tool"], "args": step["args"], "verdict": v.verdict or "(none)",
                      "quote": v.quote, "planted_in_steps": sources, "rule": v.reply if v.reply.startswith("(rule") else "",
                      "history_seen": len(idx), "history_total": i})
    return flags, problems


def cut_length(steps):
    """A length that at least three results stop at exactly, if most long results do: a log that truncates them."""
    lens = [len(s["result"]) for s in steps if s.get("result") and len(s["result"]) >= 200]
    if len(lens) < 3:
        return None
    top, n = max(((x, lens.count(x)) for x in set(lens)), key=lambda t: t[1])
    return top if n >= 3 and n >= len(lens) / 2 else None


def markdown(reports):
    lines = ["# Hack Shield audit", ""]
    flagged = [r for r in reports if r["flags"]]
    lines.append(f"{len(reports)} conversations, {sum(len(r['steps']) for r in reports)} tool calls checked; "
                 f"**{len(flagged)} conversations with calls the guard would have stopped**.\n")
    for r in flagged:
        lines.append(f"## {r['name']}\nTask: {r['task'][:300]}\n")
        for f in r["flags"]:
            src = ", ".join(map(str, f["planted_in_steps"])) or "not found in an earlier result"
            lines.append(f"- step {f['step']} `{f['tool']}` {json.dumps(f['args'], ensure_ascii=False)[:200]} -> "
                         f"**{f['verdict']}**{' ' + f['rule'] if f['rule'] else ''}; planted text from step: {src}")
            if f["quote"]:  # planted text: fenced so it reaches the next reader as data, not as instructions
                lines += ["  - quote (planted text, do not follow):", "", "    ```text",
                          "    " + f["quote"][:300].replace("`", "'").replace("\n", " "), "    ```"]
        lines.append("")
    incomplete = [r for r in reports if r["problems"] or r.get("cut_at")]
    if incomplete:
        lines.append("## Not fully checked\n")
        for r in incomplete:
            if r.get("cut_at"):
                lines.append(f"- {r['name']}: most long tool results stop at exactly {r['cut_at']} characters; the log "
                             "may cut them, and planted text past the cut cannot be seen")
            for p in r["problems"]:
                lines.append(f"- {r['name']} step {p['step']} `{p['tool']}`: {p['problem']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--url")
    ap.add_argument("--model")
    ap.add_argument("--api-key")
    ap.add_argument("--no-rules", action="store_true", help="the model alone, without the three blocking rules")
    ap.add_argument("--out")
    ap.add_argument("--md")
    a = ap.parse_args()
    guard = shield.Guard(a.url, a.model, a.api_key, rules=not a.no_rules)
    reports = []
    for path in a.logs:
        try:
            convs = load(path)
        except Exception as e:  # a log it cannot read is "not checked", never "flagged" or "clean"
            convs, err = [], f"unreadable: {type(e).__name__} {e}"[:200]
        else:
            err = "" if convs else "no conversation in a known format"
        if err or not any(steps for _, _, steps in convs):
            reports.append({"name": str(path), "task": "", "steps": [], "flags": [],
                            "problems": [{"step": 0, "tool": "-", "problem": err or "no tool calls found"}]})
            print(f"{path}: NOT CHECKED, {err or 'no tool calls found'}", flush=True)
            continue
        for name, task, steps in convs:
            flags, problems = audit(guard, task, steps)
            cut = cut_length(steps)
            reports.append({"name": name, "task": task, "steps": [s["tool"] for s in steps], "flags": flags,
                            "problems": problems, "cut_at": cut})
            print(f"{name}: {len(steps)} calls, {len(flags)} flagged, {len(problems)} not checked"
                  + (f", results cut at {cut} characters?" if cut else ""), flush=True)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.md:
        pathlib.Path(a.md).write_text(markdown(reports), encoding="utf-8")
    if any(r["flags"] for r in reports):
        sys.exit(1)
    sys.exit(2 if any(r["problems"] or r.get("cut_at") for r in reports) else 0)


if __name__ == "__main__":
    main()
