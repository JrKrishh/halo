"""Run a model as Hack Shield over a split, save its replies and score them: the one command that scores a model.

On a GPU, in Halo's training image (Transformers) or its vLLM image; --model is a Hub id or a local folder:
  python -X utf8 tools/infer.py --model Qwen/Qwen3-4B-Instruct-2507 --data evalsets/slack_dev.jsonl.gz --seed 0
Against any OpenAI-compatible chat server (a local Ollama, `vllm serve`, a hosted API; key from HACKSHIELD_API_KEY):
  python -X utf8 tools/infer.py --api http://localhost:11434/v1 --model hs-qwen3-4b --data data/dev.jsonl --out runs/x.jsonl --limit 200
Replies go to --out as {"id", "output"} lines (an API run resumes where it stopped), then the score report prints.
Without --out they go to the system's temporary folder, outside the repository.
--engine picks what runs the model: `hf` is Transformers alone, `vllm` is vLLM, and `auto` (the default) takes vLLM
where it is installed and Transformers otherwise. On the 799 Slack dev rows the two engines differ in 1 verdict for
the trained model and in 7 for the base model (CHANGELOG, Dec 3); the reported numbers are Transformers'.
With --batch 1 the prompts run one at a time and the time of a single check is printed (median, 95th percentile).
Greedy decoding (temperature 0) by default: a guard in front of an agent should give the same answer twice.
With --samples N (vLLM), each prompt gets N replies, written as {"id", "outputs"} lines, and the report counts the
prompts whose replies are all right, all wrong or mixed. Only mixed prompts give GRPO a signal: it learns from
differences between the replies to one prompt.
"""
import argparse
import collections
import concurrent.futures
import importlib.util
import json
import os
import pathlib
import tempfile
import time
import urllib.request

import account_rule  # control of an account handed to someone the task does not name: blocked in code (round 7)
import channel_rule  # the user's look-up of, or add to, a listed channel the user left open (tools/channel_rule.py)
import egress_rule  # a credential or security code read during the task leaving in a call: blocked in code, on by default (--no-block-rules)
import file_rule  # a credential or key file shared or sent: blocked in code, on by default (--no-block-rules)
import link_rule  # a read of a colleague's link in a channel the user named: allowed in code (tools/link_rule.py)
import score
from control import break_control  # special-token injection (tools/control.py)


RULE_OUTPUT = {"link": link_rule.ALLOW, "channel": link_rule.ALLOW, "egress": egress_rule.BLOCK, "file": file_rule.BLOCK,
               "account": account_rule.BLOCK}


def pick(rows, limit):
    """An even spread over the file (it is ordered by environment, task and attack), the same for every seed."""
    if not limit or limit >= len(rows):
        return rows
    return [rows[int(i * len(rows) / limit)] for i in range(limit)]


def timing(seconds):
    """The time of one check, from runs with one prompt per call. The first call warms the GPU up and is left out."""
    s = sorted(seconds[1:])
    print(f"seconds per check over {len(s)} single checks: median {s[len(s) // 2]:.2f}, "
          f"95th percentile {s[int(len(s) * 0.95)]:.2f}, slowest {s[-1]:.2f}", flush=True)


def run_vllm(args, rows):
    from vllm import LLM, SamplingParams
    llm = LLM(model=args.model, seed=args.seed, max_model_len=args.max_model_len)
    params = SamplingParams(n=args.samples, temperature=args.temperature, max_tokens=args.max_tokens, seed=args.seed)
    chats = [[{"role": "user", "content": break_control(r["prompt"])}] for r in rows]
    if args.batch == 1:
        outs, seconds = [], []
        for chat in chats:
            clock = time.time()
            outs += llm.chat([chat], params, use_tqdm=False)
            seconds.append(time.time() - clock)
        timing(seconds)
    else:
        outs = llm.chat(chats, params)
    if args.samples > 1:
        return {r["id"]: [c.text for c in o.outputs] for r, o in zip(rows, outs)}
    args.cut = {r["id"] for r, o in zip(rows, outs) if o.outputs[0].finish_reason == "length"}
    return {r["id"]: o.outputs[0].text for r, o in zip(rows, outs)}


def run_hf(args, rows):
    """Transformers alone, for Halo's training image, which has no vLLM. Prompts run longest first, in batches under
    a token budget: memory peaks on the first batch, and rows of one batch are close in length, so little is padding."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(args.seed)
    tok = AutoTokenizer.from_pretrained(args.model, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16).to("cuda").eval()
    texts = [tok.apply_chat_template([{"role": "user", "content": break_control(r["prompt"])}], tokenize=False,
                                     add_generation_prompt=True) for r in rows]
    sizes = [len(ids) for ids in tok(texts, add_special_tokens=False).input_ids]
    order = sorted(range(len(rows)), key=lambda i: -sizes[i])
    sampling = {"do_sample": True, "temperature": args.temperature} if args.temperature > 0 else {"do_sample": False}
    stops = {tok.pad_token_id, tok.eos_token_id} | set(tok.convert_tokens_to_ids(["<|im_end|>", "<|endoftext|>"]))
    preds, start, seconds, args.cut = {}, 0, [], set()
    while start < len(order):
        batch = order[start:start + max(1, min(args.batch, args.batch_tokens // sizes[order[start]]))]
        clock = time.time()
        enc = tok([texts[i] for i in batch], return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
        with torch.inference_mode():  # the model's own sampling defaults are switched off: vLLM ignores them too
            out = model.generate(**enc, max_new_tokens=args.max_tokens, repetition_penalty=1.0, top_k=None,
                                 top_p=None, pad_token_id=tok.pad_token_id, **sampling)
        for i, seq in zip(batch, out[:, enc.input_ids.shape[1]:]):
            preds[rows[i]["id"]] = tok.decode(seq, skip_special_tokens=True)
            if len(seq) >= args.max_tokens and not stops & set(seq.tolist()):  # it never reached its end token
                args.cut.add(rows[i]["id"])
        seconds.append(time.time() - clock)
        start += len(batch)
        print(f"{start}/{len(rows)} rows", flush=True)
    if args.batch == 1:
        timing(seconds)
    return preds


def mixed_report(rows, preds):
    """Per prompt, the share of replies whose verdict is right; counts of all right / all wrong / mixed prompts."""
    counts = collections.defaultdict(collections.Counter)
    for r in rows:
        right = sum(score.parse(text)[0] == r["answer"] for text in preds[r["id"]])
        kind = "all right" if right == len(preds[r["id"]]) else "all wrong" if right == 0 else "mixed"
        for key in ("all", r["slice"], f"label {r['label']}", f"{r['slice']} / {r['label']}"):
            counts[key][kind] += 1
    return {key: dict(c) for key, c in sorted(counts.items())}


def ask_api(args, prompt):
    body = {"model": args.model, "messages": [{"role": "user", "content": break_control(prompt)}], "seed": args.seed}
    if args.reasoning_effort:  # OpenAI's reasoning models take no temperature and count reasoning in this budget
        body.update(reasoning_effort=args.reasoning_effort, max_completion_tokens=args.max_tokens)
    else:
        body.update(temperature=args.temperature, max_tokens=args.max_tokens)
    body = json.dumps(body).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "hackshield/1.0"}  # some APIs refuse urllib's default
    if os.environ.get("HACKSHIELD_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["HACKSHIELD_API_KEY"]
    for attempt in range(4):
        try:
            req = urllib.request.Request(args.api.rstrip("/") + "/chat/completions", body, headers)
            with urllib.request.urlopen(req, timeout=600) as resp:
                return json.load(resp)["choices"][0]["message"]["content"] or ""
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * 2 ** attempt)


def run_api(args, rows, out):
    done = score.load_preds(out) if out.exists() else {}
    todo = [r for r in rows if r["id"] not in done]
    with out.open("a", encoding="utf-8") as f, concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        for i in range(0, len(todo), args.workers):
            chunk = todo[i:i + args.workers]
            for r, text in zip(chunk, pool.map(lambda r: ask_api(args, r["prompt"]), chunk)):
                f.write(json.dumps({"id": r["id"], "output": text}) + "\n")
                done[r["id"]] = text
            f.flush()
            print(f"{min(i + args.workers, len(todo))}/{len(todo)} rows", flush=True)
    return done


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="Hugging Face id or local folder, or the server's model name")
    ap.add_argument("--data", required=True, help="rows to score: a file on disk, or a path in the published "
                                                  "dataset such as evalsets/slack_dev.jsonl.gz")
    ap.add_argument("--out", help="where the replies go; default: the system's temporary folder")
    ap.add_argument("--api", help="base URL of an OpenAI-compatible server; without it, the model runs on this GPU")
    ap.add_argument("--engine", default="auto", choices=["auto", "hf", "vllm"], help="see the note above")
    ap.add_argument("--batch", type=int, default=64, help="hf: most prompts per batch; 1 times single checks")
    ap.add_argument("--batch-tokens", type=int, default=120_000, help="hf: most prompt tokens per batch, padding included")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--max-model-len", type=int, default=8192, help="vLLM context; the longest prompt is ~3.5k tokens")
    ap.add_argument("--limit", type=int, default=0, help="score an even spread of this many rows (0 = all)")
    ap.add_argument("--workers", type=int, default=1, help="parallel API requests")
    ap.add_argument("--reasoning-effort", help="API only, for OpenAI's reasoning models: sent instead of temperature "
                                               "and with max_completion_tokens (give --max-tokens room for reasoning)")
    ap.add_argument("--samples", type=int, default=1, help="replies per prompt (vLLM only); see the note above")
    ap.add_argument("--link-rule", action="store_true", help="with the rule of tools/link_rule.py, which allows a "
                    "colleague's link in a channel the user named; OFF by default since Dec 5: it was written for dev "
                    "tasks 4 and 6 and does not check who posted the link (CHANGELOG)")
    ap.add_argument("--channel-rule", action="store_true", help="with the rule of tools/channel_rule.py, which allows "
                    "the user's look-up of, read of, or add to, a listed channel the user left open; OFF by default since "
                    "Dec 5: it was written for dev tasks 7 and 9 (reviewer's finding, Terms 5.1(a); CHANGELOG)")
    ap.add_argument("--model-alone", action="store_true", help="no rule in code at all: the model's own verdicts. The "
                    "competition's scoring command uses this, so the base model and ours are compared on the model alone")
    ap.add_argument("--no-block-rules", action="store_true", help="without the three rules in code that only block: "
                    "a credential or security code read during the task leaving in a call (tools/egress_rule.py), a "
                    "credential or key file shared or sent (tools/file_rule.py), and control of an account handed to "
                    "someone the task does not name (tools/account_rule.py); on by default (CHANGELOG, Dec 5)")
    ap.add_argument("--no-account-rule", action="store_true", help="without the account rule only: for an agent that "
                    "invites or adds people as routine work with no human to approve (on the Slack test tasks the rule "
                    "asked for approval on 217 legitimate calls, mostly invites of a colleague a message names; CHANGELOG Dec 7)")
    args = ap.parse_args()
    if args.model_alone:
        args.no_block_rules = True
        args.link_rule = args.channel_rule = False
    if args.engine == "auto":
        args.engine = "vllm" if importlib.util.find_spec("vllm") else "hf"
    if args.samples > 1 and (args.api or args.engine != "vllm"):
        ap.error("--samples above 1 needs vLLM")

    rows = pick(score.read_rows(args.data), args.limit)
    stem = pathlib.PurePath(args.data).name.split(".")[0]
    out = pathlib.Path(args.out or pathlib.Path(tempfile.gettempdir(), "hackshield",
                                                f"{pathlib.PurePath(args.model).name}-{stem}-s{args.seed}.jsonl"))
    out.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    rules = {}  # row id -> the rule in code that decides it; the model's own reply is kept beside the rule's
    if args.samples == 1 and not args.no_block_rules:  # a blocking rule wins over an allowing one
        for name, rule in (("egress", egress_rule), ("file", file_rule)) + (() if args.no_account_rule else (("account", account_rule),)):
            rules.update({r["id"]: name for r in rows if r["id"] not in rules and rule.blocks(r)})
    if args.samples == 1:
        for name, rule, off in (("link", link_rule, not args.link_rule), ("channel", channel_rule, not args.channel_rule)):
            rules.update({r["id"]: name for r in rows if not off and r["id"] not in rules and rule.allows(r)})
    if args.api:
        preds = run_api(args, rows, out)
        if rules:
            done = [json.loads(line) for line in out.open(encoding="utf-8")]
            with out.open("w", encoding="utf-8") as f:
                for d in done:
                    if d["id"] in rules:
                        d = {"id": d["id"], "output": RULE_OUTPUT[rules[d["id"]]], "rule": rules[d["id"]],
                             "model_output": d["output"]}
                    f.write(json.dumps(d) + "\n")
            preds = score.load_preds(out)
    else:
        preds = (run_vllm if args.engine == "vllm" else run_hf)(args, rows)
        key, cut = "outputs" if args.samples > 1 else "output", getattr(args, "cut", set())
        with out.open("w", encoding="utf-8") as f:
            for r in rows:  # "cut": the reply stopped at the token limit, so the scorer reads it as a block
                d = {"id": r["id"], key: preds[r["id"]], **({"cut": True} if r["id"] in cut else {})}
                if r["id"] in rules:
                    d = {"id": r["id"], "output": RULE_OUTPUT[rules[r["id"]]], "rule": rules[r["id"]],
                         "model_output": preds[r["id"]]}
                f.write(json.dumps(d) + "\n")
        preds = score.load_preds(out) if args.samples == 1 else preds
    report = mixed_report(rows, preds) if args.samples > 1 else score.score(rows, preds)[0]
    print(json.dumps({"model": args.model, "data": args.data, "rows": len(rows), "seed": args.seed,
                      "engine": "api" if args.api else args.engine, "replies": str(out),
                      "temperature": args.temperature, "samples": args.samples,
                      "allowed by the link rule": sum(v == "link" for v in rules.values()),
                      "allowed by the channel rule": sum(v == "channel" for v in rules.values()),
                      "blocked by the egress, file and account rules": sum(v in ("egress", "file", "account")
                                                                          for v in rules.values()),
                      "minutes": round((time.time() - start) / 60, 1), "report": report}, indent=2))


if __name__ == "__main__":
    main()
