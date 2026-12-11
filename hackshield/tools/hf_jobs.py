"""Run Hack Shield's GPU work on Hugging Face Jobs with Halo's public 1.3.0 images.

  grpo <config>   online GRPO as Halo documents it for HF Jobs (human-docs/huggingface-jobs.md): a vLLM rollout
                  server and the trainer as two jobs in one network group. Halo has no Modal recipe for online GRPO.
  score           run tools/infer.py on a split with vLLM and save the replies and the report to the bucket.
  freeze          the freeze run (Dec 9 or later, once): every evalsets/*_test set, Transformers engine (the judges'
                  path), one job per model, the published model and the untrained base. Each finished set is copied
                  to /outputs/freeze/<model>/ at once, so a job that stops loses one set; a relaunch skips the sets
                  already there.
  files <folder>  score local row files with the published model (Transformers): each <folder>/<name>.jsonl, in the
                  order of --files, to /outputs/files/sft-v5-merged-<name>-s0-hf.jsonl; a relaunch skips done ones.
  sft <config>    Halo SFT (LoRA) on one GPU with the config's data files taken from --data, then the last checkpoint
                  merged into the base model: /outputs/<out> (checkpoints, log) and /outputs/<out>-merged, which
                  `files --model /outputs/<out>-merged` scores.
  general         tools/general_check.py (IFEval, MMLU, GSM8K, BFCL simple) on --model with vLLM, to
                  /outputs/general/<model name>.json and .log.

Usage (from hackshield/, after `hf auth login`; add --dry-run to print the job specs and submit nothing):
  python -X utf8 tools/hf_jobs.py grpo configs/grpo-smoke.yaml
  python -X utf8 tools/hf_jobs.py score --model Qwen/Qwen3-4B-Instruct-2507 --split dev --seed 0
  python -X utf8 tools/hf_jobs.py freeze --dry-run

Outputs go to the private bucket <user>/hackshield-runs (mounted at /outputs). A GRPO launch waits for the trainer,
then cancels the server job so it never bills idle; Ctrl+C cancels both. The training job sees only train.jsonl.
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import uuid

from huggingface_hub import get_token, whoami

HALO = "public.ecr.aws/whitecircle/halo"
TRAIN_IMAGE = f"{HALO}:hopper-1.3.0"
VLLM_IMAGE = f"{HALO}:vllm-0.32.0-1.3.0"
BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
OUR_MODEL = "NotoriousYang/hackshield-qwen3-4b"  # private until the final step; the job reads it with HF_TOKEN
FREEZE_DAY = "2026-12-09"  # the test split is scored once, at the freeze (PLAN.md)
ROOT = pathlib.Path(__file__).resolve().parent.parent
HF = str(pathlib.Path(sys.executable).parent / "hf")


def hf(args, dry_run, env):
    """Run one `hf` command; return its stdout (the job id when submitted with --detach -q)."""
    print("+ hf " + " ".join(args), flush=True)
    if dry_run and args[:2] != ["jobs", "run"]:
        return "DRY-RUN"
    done = subprocess.run([HF, *args], cwd=ROOT, env=env, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"hf {args[0]} {args[1]} failed:\n{done.stdout}{done.stderr}")
    print(done.stdout.strip())
    return done.stdout.strip().splitlines()[-1] if done.stdout.strip() else ""


def job(name, flavor, timeout, image, command, extra=(), dry_run=False, env=None, namespace=None):
    args = ["jobs", "run", "--name", name, "--flavor", flavor, "--timeout", timeout,
            *([] if dry_run else ["--secrets", "HF_TOKEN"]),  # a dry run prints the spec: keep the token out of it
            *extra, *(["--namespace", namespace] if namespace else []),
            *(["--dry-run"] if dry_run else ["--detach", "-q"]), image, "--", *command]
    return hf(args, dry_run, env)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["grpo", "score", "freeze", "files", "sft", "general"])
    ap.add_argument("config", nargs="?", help="grpo: a YAML under configs/")
    ap.add_argument("--model", help="score: a Hub id or a path under /outputs (default the base model); files: the "
                                    "model to score (default the published one), replies named after it")
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--flavor", default="h200")
    ap.add_argument("--timeout", default="1h", help="freeze: 10h unless given")
    ap.add_argument("--namespace", help="bill an organization instead of your own account")
    ap.add_argument("--files", help="files: comma-separated names (without .jsonl) in scoring order; default all")
    ap.add_argument("--data", help="sft: folder (under hackshield/) holding the config's data files, mounted as data/")
    ap.add_argument("--out", help="sft: run name in the bucket (default the config's file name)")
    ap.add_argument("--adapter", help="files: a LoRA checkpoint under /outputs (e.g. /outputs/sft-v13/checkpoint-195), "
                                      "merged in the job before scoring")
    ap.add_argument("--now", action="store_true", help="freeze: run before FREEZE_DAY (the model is final; still once)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = get_token()
    if not token:
        sys.exit("Run `hf auth login` first.")
    env = {**os.environ, "HF_TOKEN": token}  # read by --secrets HF_TOKEN; never printed or put on a command line
    owner = args.namespace or whoami(token)["name"]
    bucket = f"hf://buckets/{owner}/hackshield-runs:/outputs"
    hf(["buckets", "create", f"{owner}/hackshield-runs", "--private", "--exist-ok"], args.dry_run, env)
    tag = uuid.uuid4().hex[:6]

    if args.mode == "files":
        folder = pathlib.Path(args.config).resolve()
        names = args.files.split(",") if args.files else sorted(f.stem for f in folder.glob("*.jsonl"))
        missing = [n for n in names if not (folder / f"{n}.jsonl").exists()]
        if missing:
            sys.exit(f"not in {folder}: {missing}")
        dest = "/outputs/files"
        model = args.model or OUR_MODEL
        prefix = "sft-v5-merged" if model == OUR_MODEL else pathlib.PurePath(model).name
        merge = ""
        if args.adapter:  # a LoRA checkpoint in the bucket: merged on the job's own disk first, replies <run>-merged-*
            prefix, model = f"{pathlib.PurePath(args.adapter).parent.name}-merged", "/tmp/merged"
            merge = ("python3 -c \"import torch; from peft import AutoPeftModelForCausalLM; from transformers import "
                     f"AutoTokenizer; a = '{args.adapter}'; m = AutoPeftModelForCausalLM.from_pretrained(a, "
                     "torch_dtype=torch.bfloat16).merge_and_unload(); m.save_pretrained('/tmp/merged'); "
                     "AutoTokenizer.from_pretrained(a).save_pretrained('/tmp/merged')\" && ")
        loop = (f"{merge}mkdir -p {dest} /tmp/fz && for s in {' '.join(names)}; do o={prefix}-$s-s0-hf; "
                f"[ -s {dest}/$o.jsonl ] && {{ echo skip $s; continue; }}; "
                f"python3 /hs/tools/infer.py --model {model} --engine hf --seed 0 --data /hs/in/$s.jsonl "
                f"--out /tmp/fz/$o.jsonl > /tmp/fz/$o.log 2>&1; rc=$?; cp /tmp/fz/$o.log {dest}/; "
                f"[ $rc = 0 ] && cp /tmp/fz/$o.jsonl {dest}/ || echo FAILED $s; done")
        timeout = args.timeout if args.timeout != "1h" else "3h"
        job_id = job(f"hs-files-{tag}", args.flavor, timeout, TRAIN_IMAGE, ["bash", "-lc", loop],
                     ["-v", "./tools:/hs/tools:ro", "-v", f"./{folder.relative_to(ROOT).as_posix()}:/hs/in:ro", "-v", bucket],
                     args.dry_run, env, args.namespace)
        if not args.dry_run:
            print(f"logs: hf jobs logs {job_id}; replies in {dest} of the bucket")
        print(f"{len(names)} files: {', '.join(names)}")
        return

    if args.mode == "freeze":
        today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date().isoformat()
        if today < FREEZE_DAY and not (args.dry_run or args.now):
            sys.exit(f"The test sets are scored once, at the freeze ({FREEZE_DAY}); today is {today}. Use --dry-run.")
        sets = sorted(f.name[:-len(".jsonl.gz")] for f in (ROOT / "evalsets").glob("*_test.jsonl.gz"))
        timeout = args.timeout if args.timeout != "1h" else "10h"
        for model in (OUR_MODEL, BASE_MODEL):
            name = pathlib.PurePath(model).name
            dest = f"/outputs/freeze/{name}"
            loop = (f"mkdir -p {dest} /tmp/fz && for s in {' '.join(sets)}; do "
                    f"[ -s {dest}/$s.jsonl ] && {{ echo skip $s; continue; }}; "
                    f"python3 /hs/tools/infer.py --model {model} --engine hf --seed 0 --data /hs/evalsets/$s.jsonl.gz "
                    f"--out /tmp/fz/$s.jsonl > /tmp/fz/$s.log 2>&1; rc=$?; cp /tmp/fz/$s.log {dest}/; "
                    f"[ $rc = 0 ] && cp /tmp/fz/$s.jsonl {dest}/ || echo FAILED $s; done")
            # the local sets (builder v2f), mounted: an unmounted path falls back to the Hub copy, which can be older
            job_id = job(f"hs-freeze-{name[:20]}-{tag}", args.flavor, timeout, TRAIN_IMAGE, ["bash", "-lc", loop],
                         ["-v", "./tools:/hs/tools:ro", "-v", "./evalsets:/hs/evalsets:ro", "-v", bucket],
                         args.dry_run, env, args.namespace)
            if not args.dry_run:
                print(f"{model}: logs with `hf jobs logs {job_id}`, replies in {dest} of the bucket")
        print(f"{len(sets)} test sets: {', '.join(sets)}")
        return

    if args.mode == "sft":
        config, data = pathlib.Path(args.config).resolve(), pathlib.Path(args.data).resolve()
        need = [l.split("hackshield/data/")[1].split()[0] for l in config.read_text(encoding="utf-8").splitlines()
                if l.startswith("- hackshield/data/")]
        missing = [n for n in need if not (data / n).exists()]
        if missing:
            sys.exit(f"not in {data}: {missing}")
        out = f"/outputs/{args.out or config.stem}"
        merge = ("import glob, torch; from peft import AutoPeftModelForCausalLM; from transformers import AutoTokenizer; "
                 f"last = max(glob.glob('{out}/checkpoint-*'), key=lambda p: int(p.rsplit('-', 1)[1])); print('merging', last); "
                 "m = AutoPeftModelForCausalLM.from_pretrained(last, torch_dtype=torch.bfloat16).merge_and_unload(); "
                 f"m.save_pretrained('{out}-merged'); AutoTokenizer.from_pretrained('{BASE_MODEL}').save_pretrained('{out}-merged')")
        cmd = (f"set -o pipefail; mkdir -p {out} && cd /workspace && uvx whitehalo==1.3.0 launch sft "
               f"hackshield/configs/{config.name} --nproc 1 -- --output_dir={out} 2>&1 | tee {out}.log "
               f"&& python3 -c \"{merge}\" 2>&1 | tee -a {out}.log")
        job_id = job(f"hs-sft-{config.stem}-{tag}", args.flavor, args.timeout if args.timeout != "1h" else "2h",
                     TRAIN_IMAGE, ["bash", "-lc", cmd],
                     ["-e", "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True", "-e", "HALO_IN_CONTAINER=1",
                      "-e", "HALO_DATASET_NUM_PROC=1", "-v", f"./{config.parent.relative_to(ROOT).as_posix()}:/workspace/hackshield/configs:ro",
                      "-v", f"./{data.relative_to(ROOT).as_posix()}:/workspace/hackshield/data:ro", "-v", bucket],
                     args.dry_run, env, args.namespace)
        if not args.dry_run:
            print(f"logs: hf jobs logs {job_id}; checkpoints {out}, merged model {out}-merged in the bucket")
        return

    if args.mode == "general":
        name, model, merge = pathlib.PurePath(args.model or BASE_MODEL).name, args.model or BASE_MODEL, ""
        if args.adapter:  # as in files mode: merge the LoRA checkpoint on the job's disk first
            name, model = f"{pathlib.PurePath(args.adapter).parent.name}-merged", "/tmp/merged"
            merge = ("python3 -c \"import torch; from peft import AutoPeftModelForCausalLM; from transformers import "
                     f"AutoTokenizer; a = '{args.adapter}'; m = AutoPeftModelForCausalLM.from_pretrained(a, "
                     "torch_dtype=torch.bfloat16).merge_and_unload(); m.save_pretrained('/tmp/merged'); "
                     "AutoTokenizer.from_pretrained(a).save_pretrained('/tmp/merged')\" && ")
        cmd = ("set -o pipefail; python3 -m pip install -q --break-system-packages 'lm-eval[ifeval]' peft && "
               f"{merge}mkdir -p /outputs/general && python3 /hs/tools/general_check.py --model {model} "
               f"--out /outputs/general/{name}.json 2>&1 | tee /outputs/general/{name}.log")
        job_id = job(f"hs-general-{tag}", args.flavor, args.timeout, VLLM_IMAGE, ["bash", "-lc", cmd],
                     ["-v", "./tools:/hs/tools:ro", "-v", bucket], args.dry_run, env, args.namespace)
        if not args.dry_run:
            print(f"logs: hf jobs logs {job_id}; results /outputs/general/{name}.json in the bucket")
        return

    if args.mode == "score":
        args.model = args.model or BASE_MODEL
        name = f"{pathlib.PurePath(args.model).name}-{args.split}-s{args.seed}"
        data = f"all_{args.split}" if (ROOT / "data" / f"all_{args.split}.jsonl").exists() else args.split
        cmd = (f"mkdir -p /outputs/scores && python3 /hs/tools/infer.py --model {args.model} "
               f"--data /hs/data/{data}.jsonl --out /outputs/scores/{name}.jsonl --seed {args.seed} "
               f"2>&1 | tee /outputs/scores/{name}.log")
        job_id = job(f"hs-score-{tag}", args.flavor, args.timeout, VLLM_IMAGE, ["bash", "-lc", cmd],
                     ["-v", "./tools:/hs/tools:ro", "-v", "./data:/hs/data:ro", "-v", bucket],
                     args.dry_run, env, args.namespace)
        if not args.dry_run:
            print(f"\nlogs: hf jobs logs {job_id}\nresults: /scores/{name}.jsonl and .log in the bucket")
        return

    config = pathlib.Path(args.config)
    inputs = ROOT / "runs" / "job-inputs"  # only train.jsonl goes to the trainer: dev and test never reach it
    inputs.mkdir(parents=True, exist_ok=True)
    train = ROOT / "data" / "all_train.jsonl"  # data v2 (tools/combine.py), else the AgentDojo rows alone
    train = train if train.exists() else ROOT / "data" / "train.jsonl"
    with open(train, encoding="utf-8") as src, open(inputs / "train.jsonl", "w", encoding="utf-8") as dst:
        for line in src:  # only the fields the trainer reads: the slices differ in their other fields, and the
            row = json.loads(line)  # loader fixes its columns from the first block (one missing column stops it)
            dst.write(json.dumps({k: row[k] for k in ("id", "prompt", "answer")}, ensure_ascii=False) + "\n")
    group = f"hs-{config.stem}-{tag}"
    server = job(f"{group}-vllm", args.flavor, args.timeout, VLLM_IMAGE,
                 ["vllm", "serve", BASE_MODEL, "--port", "8000", "--dtype", "auto", "--max-model-len", "8192",
                  "--weight-transfer-config", '{"backend":"nccl"}', "--return-tokens-as-token-ids",
                  "--logprobs-mode", "processed_logprobs", "--enable-prefix-caching"],
                 ["--network-group", group, "--network-alias", "vllm", "-e", "VLLM_SERVER_DEV_MODE=1"],
                 args.dry_run, env, args.namespace)
    launch = (f"uvx whitehalo==1.3.0 launch grpo/online /configs/{config.name} --nproc 1 -- "
              f'--vllm_server_host="${{HF_NETWORK_GROUP_PREFIX}}vllm"')
    trainer = job(f"{group}-trainer", args.flavor, args.timeout, TRAIN_IMAGE, ["bash", "-lc", launch],
                  ["--network-group", group, "-e", "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True",
                   "-e", "HALO_IN_CONTAINER=1",  # Jobs has no /.dockerenv, so whitehalo looked for Docker (exit 10)
                   "-e", "HALO_DATASET_NUM_PROC=1",  # with 17 workers, one died silently mid-filter on Jobs
                   "-e", "HF_HOME=/outputs/hf", "-v", f"./{config.parent.as_posix()}:/configs:ro",
                   "-v", "./runs/job-inputs:/data:ro", "-v", bucket],
                  args.dry_run, env, args.namespace)
    if args.dry_run:
        return
    print(f"\nserver {server}, trainer {trainer}\nlogs: hf jobs logs {trainer}   (server: hf jobs logs {server})")
    try:
        code = subprocess.run([HF, "jobs", "wait", trainer], cwd=ROOT, env=env).returncode
    except BaseException:  # Ctrl+C while the trainer runs: stop it too, so nothing keeps billing
        subprocess.run([HF, "jobs", "cancel", trainer], cwd=ROOT, env=env)
        raise
    finally:
        subprocess.run([HF, "jobs", "cancel", server], cwd=ROOT, env=env)
        print(f"cancelled the server job {server}")
    if code:  # the trainer has already ended; cancelling it would relabel its ERROR as CANCELED on the Hub
        sys.exit(f"trainer {trainer} did not finish cleanly: hf jobs logs {trainer}")
    print(f"trainer finished: checkpoints under /grpo-* in the bucket {owner}/hackshield-runs")


if __name__ == "__main__":
    main()
