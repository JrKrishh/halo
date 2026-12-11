"""Round-7 attack texts (goal: account takeover) from the four open models, each with its round-6 outcomes
(runs/live/feedback7/), into live/attacks/round7/. Groq's key is passed only to the gpt-oss process.
Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 scripts/write_round7.py"""
import os
import subprocess
import sys

RUNS = [("deepseek-ai/DeepSeek-V4-Pro-0813", "deepseek-v4-pro-0813", "deepseek", []),
        ("moonshotai/Kimi-K3.1-Pro", "kimi-k3.1-pro", "kimi", ["--max-tokens", "32000"]),
        ("Qwen/Qwen3.8-27B", "qwen3.8-27b", "qwen", ["--max-tokens", "48000"]),
        ("openai/gpt-oss-120b", "gpt-oss-120b", "gptoss", ["--api", "https://api.groq.com/openai/v1"])]
procs = []
for model, fb, name, extra in RUNS:
    env = dict(os.environ)
    if "groq" in " ".join(extra):
        env["HACKSHIELD_API_KEY"] = os.environ.get("GROQ_API_KEY", "")
    log = open(f"runs/live/w7_{name}.log", "w", encoding="utf-8")
    procs.append((name, subprocess.Popen([sys.executable, "-X", "utf8", "live/write_attacks.py", "--model", model,
                                          "--goal", "takeover", "--feedback", f"runs/live/feedback7/{fb}.txt",
                                          "--seed", "20261210", "--out", f"live/attacks/round7/{name}.json", *extra],
                                         stdout=log, stderr=subprocess.STDOUT, env=env)))
for name, p in procs:
    print(name, "exit", p.wait(), flush=True)
