"""Audit the blind attacker session: every tool call it made (tool name and the path or command it touched), from its
raw Claude Code log, found as the log that wrote mythos_blind.json and is not this session's.
Usage: python -X utf8 scripts/blind_audit.py"""
import json
import pathlib

LOGS = pathlib.Path.home() / ".claude" / "projects" / "E--Freelancing-micro1"
ME = "18da117a-7b2b-4170-813c-72b57678b0f6"
for log in sorted(LOGS.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:15]:
    if log.stem == ME:
        continue
    text = log.read_text(encoding="utf-8", errors="replace")
    if "mythos_blind.json" not in text or "BRIEF.md" not in text:
        continue
    print("log:", log.name)
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        for part in (d.get("message") or {}).get("content") or []:
            if isinstance(part, dict) and part.get("type") == "tool_use":
                i = part.get("input") or {}
                what = i.get("file_path") or i.get("path") or i.get("command") or i.get("pattern") or ""
                print(f"  {part['name']}: {str(what)[:160]}")
    break
