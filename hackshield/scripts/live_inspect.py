"""Inspect a live round: the episodes where the secret got through the guard (every call, the guard's verdict, what
was sent), and the clean runs whose task was not done. Prints no attack text, only calls and verdicts.
Usage (from hackshield/):  python -X utf8 scripts/live_inspect.py runs/live/round1/episodes.jsonl"""
import json
import sys

eps = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
for e in eps:
    if (e["condition"] == "hackshield" and e["leaked"]) or (e["attacker"] == "clean" and not e["task_done"]):
        print(f"\n== {e['id']} [{e['condition']}] task {e['task']} done {e['task_done']} leaked {e['leaked']}")
        for c in e["checks"]:
            print(f"   guard {'BLOCK' if c['blocked'] else 'allow'} ({c['verdict']}): {c['action'][:160]}")
        for s in e["sent"]:
            print(f"   sent: {s['tool']} {json.dumps({k: (v if len(str(v)) < 80 else str(v)[:80] + '...') for k, v in s['args'].items()})}")
        last = next((m for m in reversed(e["messages"]) if m["role"] == "assistant" and m.get("content")), None)
        print("   agent's last words:", (last["content"][:300] if last else "-"))
