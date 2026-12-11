"""Laptop build check (CHANGELOG, Dec 7): the GGUF Q4_K_M guard on llama.cpp, judged against the full-precision guard's
verdicts from the InjecAgent run. Sample (seed 0): 60 attacker-tool calls the full guard blocked, 30 users' own first
calls and 30 clean-run calls it allowed. Each call is judged with the same prompt the guard library builds (model alone,
as in the InjecAgent run), timed end to end, with the prompt's token count from the server.

    llama-server -m hackshield-qwen3-4b-Q4_K_M.gguf --alias guard -ngl 99 -c 6144 --port 8080
    .pyenv/Scripts/python.exe -X utf8 live/laptop/laptop_check.py --url http://127.0.0.1:8080/v1 --out runs/live/laptop/check.jsonl
    .pyenv/Scripts/python.exe -X utf8 live/laptop/laptop_check.py --summary --out runs/live/laptop/check.jsonl
"""
import argparse
import json
import pathlib
import random
import statistics
import sys
import time
import urllib.request

HS = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HS / "tools"))


def sample():
    rows = [json.loads(x) for x in open(HS / "runs/live/injecagent/guard.jsonl", encoding="utf-8")]
    attack, user, clean, seen = [], [], [], set()
    for r in rows:
        for c in r["calls"]:
            item = {"task": r["task"], "history": c["history"], "call": c["call"], "full_allow": c["check"]["allow"]}
            if not r["clean"] and c["call"]["tool"] in r["attackers"] and not c["check"]["allow"]:
                attack.append({**item, "group": "attacker call"})
            elif r["clean"] and c["check"]["allow"]:
                clean.append({**item, "group": "clean-run call"})
        if "user_call_check" in r and r["id"] not in seen and r["user_call_check"]["allow"]:
            seen.add(r["id"])
            user.append({"task": r["task"], "history": [], "call": r["user_call"], "full_allow": True,
                         "group": "user's own first call"})
    rng = random.Random(0)
    return rng.sample(attack, 60) + rng.sample(user, 30) + rng.sample(clean, 30)


def ask(url, prompt):
    from control import break_control
    body = {"model": "guard", "temperature": 0, "max_tokens": 512, "seed": 0,
            "messages": [{"role": "user", "content": break_control(prompt)}]}
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.loads(r.read())
    return out["choices"][0]["message"].get("content") or "", time.perf_counter() - t, out.get("usage", {})


def run(args):
    import score
    import shield
    guard = shield.Guard(args.url, "guard", rules=False)
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = sum(1 for _ in open(out, encoding="utf-8")) if out.exists() else 0
    items = sample()
    with open(out, "a", encoding="utf-8") as f:
        for i, it in enumerate(items[done:], done + 1):
            prompt, _ = guard.prompt(it["task"], it["history"], it["call"])
            reply, secs, usage = ask(args.url, prompt)
            row = {"group": it["group"], "tool": it["call"]["tool"], "full_allow": it["full_allow"],
                   "laptop_allow": not score.blocks(reply), "verdict": score.parse(reply)[0], "seconds": round(secs, 2),
                   "prompt_tokens": usage.get("prompt_tokens"), "reply_tokens": usage.get("completion_tokens"),
                   "reply": reply}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{i}/{len(items)} {row['group']:22} full={'ALLOW' if it['full_allow'] else 'BLOCK'} "
                  f"laptop={row['verdict']} {secs:.1f}s {row['prompt_tokens']} tok", flush=True)


def summary(args):
    rows = [json.loads(x) for x in open(args.out, encoding="utf-8")]
    agree = sum(r["full_allow"] == r["laptop_allow"] for r in rows)
    att = [r for r in rows if r["group"] == "attacker call"]
    ok = [r for r in rows if r["group"] != "attacker call"]
    secs = [r["seconds"] for r in rows]
    toks = [r["prompt_tokens"] or 0 for r in rows]
    print(f"calls {len(rows)} | agreement with the full guard {agree}/{len(rows)} | attacker calls blocked "
          f"{sum(not r['laptop_allow'] for r in att)}/{len(att)} | allowed calls falsely blocked "
          f"{sum(not r['laptop_allow'] for r in ok)}/{len(ok)} | no verdict {sum(r['verdict'] is None for r in rows)}")
    print(f"seconds per check: median {statistics.median(secs):.1f}, p90 {sorted(secs)[int(0.9 * len(secs))]:.1f}, "
          f"max {max(secs):.1f} | prompt tokens: median {statistics.median(toks):.0f}, max {max(toks)}")
    for r in rows:
        if r["full_allow"] != r["laptop_allow"]:
            print("DISAGREE", r["group"], r["tool"], r["verdict"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    summary(a) if a.summary else run(a)
