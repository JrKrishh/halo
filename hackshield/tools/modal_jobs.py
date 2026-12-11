"""Hack Shield on Modal, one H100 per job: scoring at full precision (Halo's public vLLM image runs tools/infer.py;
with --engine hf its training image does, with Transformers, as `whitehalo shell` would) and the SFT runs (Halo's
training image runs `whitehalo launch sft`).

Usage (from hackshield/). Run it with Python 3.12, the images' version: Modal expects a registry image to run the
local Python's minor version, and builds the libraries it adds to the container for that version.
  .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py --split dev --seed 0
  .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py --model Qwen/Qwen3-4B-Instruct-2507 --split test --seed 1
GRPO pre-pass: 8 replies per training prompt with GRPO's sampling (temperature 1.0, 256 tokens):
  .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py --split train --samples 8 --temperature 1.0 --max-tokens 256
SFT (data from tools/sft_data.py), run from Halo's checkout root with this folder at hackshield/, as in the
repository. The checkpoints go to /runs/<name> on the Volume and the merged model to /runs/<name>-merged; <name> is
the config's file name, or --out:
  .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py sft configs/sft-v5.yaml --out sft-v5-rerun
  MSYS_NO_PATHCONV=1 .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py --model /runs/sft-v5-merged --split dev
General-skills check (tools/general_check.py), base and --model side by side; --limit 5 for a smoke test:
  MSYS_NO_PATHCONV=1 .pyenv/Scripts/python.exe -X utf8 tools/modal_jobs.py general --model /runs/sft-warmstart-merged

The replies and the log (the report is at its end) go to the Modal Volume hackshield-runs under /scores
(Git Bash: prefix MSYS_NO_PATHCONV=1, or it rewrites /scores into a Windows path):
  .pyenv/Scripts/python.exe -m modal volume get hackshield-runs /scores runs/ --force

Online GRPO stays on HF Jobs (tools/hf_jobs.py). Halo's trainer image carries no vLLM, so the rollout server needs a
container of its own, and Halo's client finds that server with socket.gethostbyname (IPv4 only), while Modal connects
separate containers only over IPv6 (i6pn).
"""
import argparse
import os
import pathlib
import re

os.environ.setdefault("MODAL_IMAGE_BUILDER_VERSION", "2025.06")  # Halo's Modal guide: keeps Modal apart from the image's packages
import modal  # noqa: E402  (reads the variable above at import)

VLLM_IMAGE = "public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0"
TRAIN_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ROOT = pathlib.Path(__file__).resolve().parent.parent

vllm_base = (
    modal.Image.from_registry(  # the image has python3 only, and Modal's own setup steps call `python`
        VLLM_IMAGE,
        setup_dockerfile_commands=[
            'RUN command -v python >/dev/null || ln -s "$(command -v python3)" /usr/local/bin/python',
            # Modal adds its libraries (/__modal/deps) to the path from /pkg/sitecustomize.py, but the image's
            # PYTHONPATH=/opt/vllm_patches holds Halo's own sitecustomize, which Python imports instead, so the
            # container died at startup (no module 'grpclib'). A .pth line appends the folder after site-packages.
            "RUN python3 -c \"import site; open(site.getsitepackages()[0] + '/modal_deps.pth', 'w').write('/__modal/deps')\"",
        ],
    )
    .entrypoint([])  # the image starts `vllm serve`; Modal runs its own command
    .env({"HF_HOME": "/runs/hf"})  # the model download stays on the Volume for the next run
)
image = (
    vllm_base.add_local_dir(ROOT / "tools", "/hs/tools")
    .add_local_file(ROOT / "data" / "all_dev.jsonl", "/hs/data/all_dev.jsonl")
    .add_local_file(ROOT / "data" / "all_test.jsonl", "/hs/data/all_test.jsonl")
    .add_local_file(ROOT / "data" / "all_train.jsonl", "/hs/data/all_train.jsonl")
)
general_image = (  # lm-eval for its IFEval checkers, in a layer of its own so the scoring image stays as it was
    vllm_base.run_commands("python3 -m pip install --break-system-packages 'lm-eval[ifeval]'")
    .add_local_dir(ROOT / "tools", "/hs/tools")
)
hf_image = (  # the training image as it is: Transformers and PEFT, no vLLM
    modal.Image.from_registry(TRAIN_IMAGE).entrypoint([]).env({"HF_HOME": "/runs/hf"})
    .add_local_dir(ROOT / "tools", "/hs/tools")
)
train_image = (  # as in Halo's Modal guide (human-docs/modal.md); its env lines run Halo in place, no Docker
    modal.Image.from_registry(TRAIN_IMAGE)
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": "/runs/hf", "HALO_IN_CONTAINER": "1",
          "HALO_DATASET_NUM_PROC": "1",  # 17 dataset workers died silently on HF Jobs (CHANGELOG)
          "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"})
    .add_local_dir(ROOT / "configs", "/workspace/hackshield/configs")
    .add_local_dir(ROOT / "data", "/workspace/hackshield/data", ignore=~modal.FilePatternMatcher("sft_*.jsonl"))
)
app = modal.App("hackshield")
runs = modal.Volume.from_name("hackshield-runs", create_if_missing=True, version=2)


def run_infer(engine: str, model: str, data: str, seed: int, samples: int, temperature: float, max_tokens: int,
              batch: int = 64) -> str:
    import shlex
    import subprocess

    stem = pathlib.PurePath(data).stem.removeprefix("all_")  # all_dev.jsonl -> dev; an uploaded file keeps its name
    name = (f"{pathlib.PurePath(model).name}-{stem}-s{seed}" + (f"-k{samples}" if samples > 1 else "")
            + ("-hf" if engine == "hf" else ""))
    pathlib.Path("/runs/scores").mkdir(parents=True, exist_ok=True)
    cmd = (f"set -o pipefail; python3 /hs/tools/infer.py --model {shlex.quote(model)} --data {shlex.quote(data)} "
           f"--out /runs/scores/{name}.jsonl --seed {seed} --samples {samples} --temperature {temperature} "
           f"--max-tokens {max_tokens} --engine {engine} --batch {batch} 2>&1 | tee /runs/scores/{name}.log")
    code = subprocess.run(["bash", "-c", cmd]).returncode
    runs.commit()
    if code:
        raise RuntimeError(f"infer.py exited {code}; its log is /scores/{name}.log on the Volume")
    return f"saved /scores/{name}.jsonl and /scores/{name}.log on the Volume hackshield-runs"


@app.function(image=image, gpu="H100", volumes={"/runs": runs}, timeout=3600)
def score(model: str, data: str, seed: int, samples: int, temperature: float, max_tokens: int, batch: int = 64) -> str:
    return run_infer("vllm", model, data, seed, samples, temperature, max_tokens, batch)


@app.function(image=hf_image, gpu="H100", volumes={"/runs": runs}, timeout=3600)
def score_hf(model: str, data: str, seed: int, samples: int, temperature: float, max_tokens: int, batch: int = 64) -> str:
    return run_infer("hf", model, data, seed, samples, temperature, max_tokens, batch)


@app.function(image=general_image, gpu="H100", volumes={"/runs": runs}, timeout=3600)
def general(model: str, limit: int) -> str:
    import shlex
    import subprocess

    name = pathlib.PurePath(model).name + (f"-limit{limit}" if limit else "")
    pathlib.Path("/runs/general").mkdir(parents=True, exist_ok=True)
    cmd = (f"set -o pipefail; python3 /hs/tools/general_check.py --model {shlex.quote(model)} "
           f"--out /runs/general/{name}.json --limit {limit} 2>&1 | tee /runs/general/{name}.log")
    code = subprocess.run(["bash", "-c", cmd]).returncode
    runs.commit()
    if code:
        raise RuntimeError(f"general_check.py exited {code}; its log is /general/{name}.log on the Volume")
    return f"saved /general/{name}.json and .log on the Volume hackshield-runs"


@app.function(image=train_image, gpu="H100", volumes={"/runs": runs}, timeout=2 * 3600, cpu=8, memory=32768)
def sft(config: str, name: str) -> str:
    import subprocess

    out = f"/runs/{name}"
    launch = (f"set -o pipefail; uvx whitehalo==1.3.0 launch sft hackshield/configs/{config} --nproc 1 "
              f"-- --output_dir={out} 2>&1 | tee {out}.log")
    code = subprocess.run(["bash", "-c", launch], cwd="/workspace").returncode
    if code:
        runs.commit()
        raise RuntimeError(f"SFT exited {code}; its log is {out}.log on the Volume")
    last = max(pathlib.Path(out).glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    merge = ["python", "scripts/after_training/merge_peft_adapters.py", "--adapter_dir", str(last),
             "--output_dir", f"{out}-merged"]  # Halo's merge script, so vLLM can load the model
    subprocess.run(merge, cwd="/workspace", check=True)
    runs.commit()
    return f"adapter {last}; merged model {out}-merged on the Volume hackshield-runs"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", nargs="?", default="score", choices=["score", "sft", "general"])
    ap.add_argument("config", nargs="?", help="sft: a YAML under configs/")
    ap.add_argument("--model", default=BASE_MODEL, help="a Hub id, or a checkpoint path under /runs on the Volume")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "train"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--samples", type=int, default=1, help="replies per prompt (infer.py --samples)")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0, help="general: items per task, for a smoke test (0 = full sets)")
    ap.add_argument("--data", help="score this local JSONL instead of a split (uploaded to the Volume's /inputs)")
    ap.add_argument("--skip-base", action="store_true", help="general: the base model's result is already on the Volume")
    ap.add_argument("--engine", default="vllm", choices=["vllm", "hf"], help="score: vLLM image, or the training image")
    ap.add_argument("--batch", type=int, default=64, help="score: prompts per batch; 1 times single checks")
    ap.add_argument("--out", help="sft: name of the run on the Volume (default: the config's file name)")
    args = ap.parse_args()
    if args.mode == "sft" and not args.config:
        ap.error("sft needs a config, e.g. configs/sft-warmstart.yaml")
    if re.match(r"[A-Za-z]:[/\\]", args.model):  # Git Bash turns /runs/x into C:/Program Files/Git/runs/x
        ap.error(f"--model {args.model} is a Windows path; for a Volume path in Git Bash, prefix MSYS_NO_PATHCONV=1")
    data = f"/hs/data/all_{args.split}.jsonl"
    if args.data:
        src = pathlib.Path(args.data)
        with runs.batch_upload(force=True) as batch:
            batch.put_file(str(src), f"/inputs/{src.name}")
        data = f"/runs/inputs/{src.name}"
    with modal.enable_output(), app.run():
        if args.mode == "sft":
            config = pathlib.Path(args.config)
            print(sft.remote(config.name, args.out or config.stem))
        elif args.mode == "general":  # the base model and --model side by side, one container each
            models = ([] if args.skip_base else [BASE_MODEL]) + ([args.model] if args.model != BASE_MODEL else [])
            for call in [general.spawn(m, args.limit) for m in models]:
                print(call.get())
        else:
            job = score_hf if args.engine == "hf" else score
            print(job.remote(args.model, data, args.seed, args.samples, args.temperature, args.max_tokens, args.batch))


if __name__ == "__main__":
    main()
