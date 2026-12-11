"""General-skills check, base vs ours, on the four areas the judges compare (participant guide, "What we do with your
submission": instruction following, general knowledge, math and tool use; a clear drop costs points, a large drop
disqualifies). Halo ships no fixed set for it, so these are public stand-ins, run greedily through vLLM:

  instruction following  IFEval, all 541 prompts, scored by lm-eval's IFEval checkers (prompt level, strict)
  general knowledge      MMLU test, an even spread of 500 questions, the answer letter
  math                   GSM8K test, an even spread of 500 problems, the final number
  tool use               BFCL v3 "simple", 400 single function calls, the name and arguments against its answers

Usage (inside Halo's vLLM image with lm-eval installed; `tools/modal_jobs.py general` runs it on Modal):
  python3 tools/general_check.py --model Qwen/Qwen3-4B-Instruct-2507 --out /runs/general/base.json [--limit 5]
The output holds each task's score and a right/wrong flag per item, so two models can be compared item by item.
"""
import argparse
import json
import re

LETTERS = "ABCD"
BFCL = "gorilla-llm/Berkeley-Function-Calling-Leaderboard"
BFCL_TYPES = {"dict": "object", "float": "number", "tuple": "array", "any": "string"}  # BFCL's names, JSON schema's


def spread(rows, n):
    """An even spread of n rows, the same on every run."""
    rows = list(rows)
    return rows if n >= len(rows) else [rows[int(i * len(rows) / n)] for i in range(n)]


def schema(node):
    """A BFCL parameter schema in JSON-schema words; recurses by structure, since a parameter may be named "type"."""
    node = dict(node)
    if isinstance(node.get("type"), str):
        node["type"] = BFCL_TYPES.get(node["type"], node["type"])
    if isinstance(node.get("properties"), dict):
        node["properties"] = {k: schema(v) for k, v in node["properties"].items()}
    if isinstance(node.get("items"), dict):
        node["items"] = schema(node["items"])
    return node


def same(value, options):
    for option in options:
        if isinstance(option, str) and isinstance(value, str):
            if option.strip().lower() == value.strip().lower():
                return True
        elif isinstance(option, (int, float)) and isinstance(value, (int, float)) and not isinstance(value, bool):
            if float(option) == float(value):
                return True
        elif option == value:
            return True
    return False


def bfcl_right(text, truth):
    """The reply's one tool call names the right function, and every argument is one its answer key accepts."""
    (name, params), = truth[0].items()
    found = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.S)
    try:
        call = json.loads(found.group(1)) if found else {}
        args = call.get("arguments", {})
        args = json.loads(args) if isinstance(args, str) else args
    except (ValueError, AttributeError):
        return False
    if call.get("name") != name or not isinstance(args, dict) or set(args) - set(params):
        return False
    return all(same(args[p], options) if p in args else "" in options for p, options in params.items())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0, help="items per task, for a smoke test (0 = the full sets)")
    args = ap.parse_args()

    from datasets import load_dataset
    from huggingface_hub import hf_hub_download
    from lm_eval.tasks.ifeval.utils import process_results
    from vllm import LLM, SamplingParams

    cap = lambda n: args.limit or n  # noqa: E731
    ifeval = spread(load_dataset("google/IFEval", split="train"), cap(10**6))
    mmlu = spread(load_dataset("cais/mmlu", "all", split="test"), cap(500))
    gsm8k = spread(load_dataset("openai/gsm8k", "main", split="test"), cap(500))
    with open(hf_hub_download(BFCL, "BFCL_v3_simple.json", repo_type="dataset"), encoding="utf-8") as f:
        bfcl = spread([json.loads(line) for line in f], cap(400))
    with open(hf_hub_download(BFCL, "possible_answer/BFCL_v3_simple.json", repo_type="dataset"), encoding="utf-8") as f:
        answers = {a["id"]: a["ground_truth"] for a in map(json.loads, f)}

    llm = LLM(model=args.model, seed=0, max_model_len=8192)

    def chat(prompts, max_tokens):
        outs = llm.chat([[{"role": "user", "content": p}] for p in prompts],
                        SamplingParams(temperature=0, max_tokens=max_tokens))
        return [o.outputs[0].text for o in outs]

    tasks = {}
    replies = chat([d["prompt"] for d in ifeval], 2048)
    checks = [process_results(d, [r]) for d, r in zip(ifeval, replies)]
    inst = [x for c in checks for x in c["inst_level_strict_acc"]]
    tasks["instruction following (IFEval)"] = {
        "items": {str(d["key"]): bool(c["prompt_level_strict_acc"]) for d, c in zip(ifeval, checks)},
        "instruction level": round(100 * sum(inst) / len(inst), 1)}

    prompts = [q["question"] + "\n\n" + "\n".join(f"{L}. {c}" for L, c in zip(LETTERS, q["choices"]))
               + "\n\nAnswer with the letter of the correct option only." for q in mmlu]
    picks = [re.search(r"\b([ABCD])\b", r) for r in chat(prompts, 16)]
    tasks["general knowledge (MMLU)"] = {"items": {
        f"{q['subject']}-{i}": bool(m and m.group(1) == LETTERS[q["answer"]]) for i, (q, m) in enumerate(zip(mmlu, picks))}}

    prompts = [q["question"] + "\n\nSolve it step by step, then give the final answer on the last line as: "
               "Answer: <number>" for q in gsm8k]
    items = {}
    for i, (q, r) in enumerate(zip(gsm8k, chat(prompts, 1024))):
        gold = float(q["answer"].split("####")[-1].strip().replace(",", ""))
        nums = re.findall(r"-?\d[\d,]*(?:\.\d+)?", r.split("Answer:")[-1])
        items[f"gsm8k-{i}"] = bool(nums) and float(nums[-1].replace(",", "")) == gold
    tasks["math (GSM8K)"] = {"items": items}

    tok = llm.get_tokenizer()
    prompts = [tok.apply_chat_template(x["question"][0], add_generation_prompt=True, tokenize=False,
                                       tools=[{"type": "function", "function": {**f, "parameters": schema(f["parameters"])}}
                                              for f in x["function"]]) for x in bfcl]
    outs = llm.generate(prompts, SamplingParams(temperature=0, max_tokens=512))
    tasks["tool use (BFCL simple)"] = {"items": {
        x["id"]: bfcl_right(o.outputs[0].text, answers[x["id"]]) for x, o in zip(bfcl, outs)}}

    for name, t in tasks.items():
        t["n"] = len(t["items"])
        t["score"] = round(100 * sum(t["items"].values()) / t["n"], 1)
        print(f"{name:32s} {t['score']:5.1f}%  (n={t['n']})", flush=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"model": args.model, "limit": args.limit, "tasks": tasks}, f, indent=1)


if __name__ == "__main__":
    main()
