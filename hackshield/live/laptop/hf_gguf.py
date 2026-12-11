"""Convert the published model to one GGUF Q4_K_M file on an HF CPU job, for llama.cpp on a laptop (CHANGELOG, Dec 7).
The laptop has too little free disk for the 8 GB source and a 16-bit GGUF, so the job does both steps and writes only
the 2.5 GB result (and the llama.cpp commit it used) to the private bucket, under /outputs/gguf/.

Usage (from hackshield/):  .pyenv/Scripts/python.exe -X utf8 live/laptop/hf_gguf.py [--dry-run]
Then: hf buckets cp hf://buckets/<user>/hackshield-runs/gguf/hackshield-qwen3-4b-Q4_K_M.gguf <local path>"""
import argparse
import os
import pathlib
import sys

from huggingface_hub import get_token, whoami

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "tools"))
import hf_jobs  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()
token = get_token() or sys.exit("Run `hf auth login` first.")
env = {**os.environ, "HF_TOKEN": token}
bucket = f"hf://buckets/{whoami(token)['name']}/hackshield-runs:/outputs"
out = "hackshield-qwen3-4b-Q4_K_M.gguf"
script = " && ".join([
    "set -ex",
    "apt-get update -qq && apt-get install -y -qq cmake > /dev/null",
    "git clone --depth 1 https://github.com/ggml-org/llama.cpp /llama",
    "pip install -q -r /llama/requirements/requirements-convert_hf_to_gguf.txt 'huggingface_hub[cli]'",
    "cmake -S /llama -B /llama/build -DGGML_NATIVE=OFF -DLLAMA_CURL=OFF > /dev/null",
    "cmake --build /llama/build --target llama-quantize -j 8 > /dev/null",
    f"hf download {hf_jobs.OUR_MODEL} --exclude 'adapter/*' --local-dir /m",
    # the repo's tokenizer_config.json was saved by transformers 5 (extra_special_tokens as a list); the converter's
    # pinned transformers 4 expects a dict, so the job's copy drops that field (the tokens are in tokenizer.json)
    "python -c \"import json; p='/m/tokenizer_config.json'; d=json.load(open(p)); "
    "d.pop('extra_special_tokens', None) if isinstance(d.get('extra_special_tokens'), list) else 0; "
    "json.dump(d, open(p, 'w'))\"",
    "python /llama/convert_hf_to_gguf.py /m --outtype f16 --outfile /tmp/f16.gguf",
    f"/llama/build/bin/llama-quantize /tmp/f16.gguf /tmp/{out} Q4_K_M",
    "mkdir -p /outputs/gguf",
    f"cp /tmp/{out} /outputs/gguf/{out}",
    f"(git -C /llama rev-parse HEAD; sha256sum /tmp/{out}) > /outputs/gguf/{out}.txt",
    f"cat /outputs/gguf/{out}.txt",
])
print(hf_jobs.job("hs-gguf", "cpu-upgrade", "1h", "python:3.12", ["bash", "-lc", script], ["-v", bucket],
                  args.dry_run, env))
