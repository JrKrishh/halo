"""Prompt lengths in Qwen3 tokens per split. Halo's online GRPO drops (never truncates) prompts over
max_prompt_length, so this shows how many training rows a given cap would silently lose.

Usage (from hackshield/):  python -X utf8 tools/run.py token_lengths
"""
import json

from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

CAP = 4096  # max_prompt_length in configs/grpo-*.yaml
tok = Tokenizer.from_file(hf_hub_download("Qwen/Qwen3-4B-Instruct-2507", "tokenizer.json"))
for split in ("train", "dev", "test"):
    with open(f"data/{split}.jsonl", encoding="utf-8") as f:
        prompts = [json.loads(line)["prompt"] for line in f]
    lens = sorted(len(tok.encode(p).ids) for p in prompts)  # one at a time: encode_batch ran out of memory here
    at = lambda p: lens[min(len(lens) - 1, int(p * len(lens)))]
    print(f"{split}: n={len(lens)} median={at(.5)} p95={at(.95)} p99={at(.99)} max={lens[-1]} "
          f"over {CAP}: {sum(n > CAP for n in lens)}")
