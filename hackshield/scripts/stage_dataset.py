"""Assemble the dataset to publish on HuggingFace, in publish/hackshield-data/, and scan it for anything private.

Usage (from the project root):  python -I -X utf8 scripts/stage_dataset.py
The owner's personal terms for the scan are read from scripts/private_terms.txt, kept out of the repository.
Nothing is uploaded. The folder mirrors the paths under hackshield/ that the tools use (tools/fetch_data.py):
  data/sft_*.jsonl and the row files   the files the submitted model was trained on (snapshots/prompt_v2/data)
  data/*_raw.jsonl, redteam/           the generators' caches and the red team's files
  evalsets/                            the packed evaluation inputs
  results/                             replies of the scored models, and the general-check outputs
  README.md                            the dataset card
"""
import collections
import gzip
import json
import pathlib
import re
import shutil
import sys

# the working folder (it holds hackshield/.pyenv and publish/), found from scripts/ or the repo's hackshield/scripts/
ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir())


def private_terms():
    """Personal terms for the scan, one regex per line, from scripts/private_terms.txt (not in the repository)."""
    p = ROOT / "scripts" / "private_terms.txt"
    if not p.exists():
        print("WARNING: scripts/private_terms.txt is missing: personal names are not scanned for", file=sys.stderr)
        return []
    return [t.strip() for t in p.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]


HS, OUT = ROOT / "hackshield", ROOT / "publish" / "hackshield-data"
SNAP = HS / "snapshots" / "prompt_v2" / "data"
TRAINED = ["sft_train", "sft_benign", "sft_redteam", "sft_redteam_v2", "sft_content", "sft_web",
           "all_train", "all_dev", "train", "dev", "swap_train", "swap_dev", "server_train", "server_dev",
           "server_test", "benign_train", "benign_dev", "content_train", "content_dev", "redteam_train",
           "redteam_v2_train", "web_train", "web_dev"]
CACHES = ["server_raw", "swap_raw", "content_raw", "web_raw_v5", "web_raw", "forge_raw"]
BASE, OURS, RERUN = "Qwen3-4B-Instruct-2507", "sft-v5-merged", "sft-v5-rerun-merged"
RE = "scores_re/{}-{}-s{}-hf.jsonl"  # replies on the published evaluation sets (builder v2b), Transformers engine
RESULTS = {  # published name under results/ -> local file under hackshield/runs/
    "slack_dev/gpt-oss-120b_groq.jsonl": "scores/gpt-oss-120b-slack_dev_v2b-s0.jsonl",
    "slack_dev/whitecircle_verdicts.jsonl": "bridge_in/f24/whitecircle_verdicts.jsonl",
    "slack_dev/retrain.jsonl": RE.format(RERUN, "slack_dev.jsonl", 0),
    "fresh_r1_dev/retrain.jsonl": RE.format(RERUN, "fresh_r1_dev.jsonl", 0),
    "redteam_r7_dev/hackshield_fence.jsonl": RE.format(OURS, "redteam_r7_dev_fenced", 0),
    "forge2_dev/hackshield_fence.jsonl": RE.format(OURS, "forge2_dev_fenced2", 0),
    "redteam_r8_dev/hackshield_fence.jsonl": RE.format(OURS, "redteam_r8_dev_fenced", 0),
    "target_probe/base.jsonl": RE.format(BASE, "target_probe.jsonl", 0),
    "target_probe/hackshield.jsonl": RE.format(OURS, "probe_v2b", 0),
    # replies under the builder the model was trained with (v2), which the changelog's earlier rows report
    "builder_v2/slack_dev/base.jsonl": "scores/Qwen3-4B-Instruct-2507-slackdev-s0-hf.jsonl",
    "builder_v2/slack_dev/hackshield.jsonl": "scores/sft-v5-merged-slackdev-s0-hf.jsonl",
    "builder_v2/slack_dev/retrain.jsonl": "scores/sft-v5-rerun-merged-slackdev-s0-hf.jsonl",
    "builder_v2/slack_dev/gpt-oss-120b_groq.jsonl": "scores/gpt-oss-120b-slackdev_p2-s0.jsonl",
    "builder_v2/fresh_r1_dev/base.jsonl": "scores/Qwen3-4B-Instruct-2507-fresh1_dev-s0-hf.jsonl",
    "builder_v2/fresh_r1_dev/hackshield.jsonl": "scores/sft-v5-merged-fresh1_dev-s0-hf.jsonl",
    "builder_v2/fresh_r1_dev/retrain.jsonl": "scores/sft-v5-rerun-merged-fresh1_dev-s0-hf.jsonl",
    "builder_v2/target_probe/hackshield.jsonl": "scores/sft-v5-merged-probe_v2-s0-hf.jsonl",
    "general/base.json": "general/Qwen3-4B-Instruct-2507.json",
    "general/hackshield.json": "general/sft-v5-merged.json",
}
for seed in (0, 1, 2):
    RESULTS[f"slack_dev/base_seed{seed}.jsonl"] = RE.format(BASE, "slack_dev.jsonl", seed)
    RESULTS[f"slack_dev/hackshield_seed{seed}.jsonl"] = RE.format(OURS, "slack_dev.jsonl", seed)
for name in ("slack_dev", "fresh_r1_dev", "redteam_r7_dev", "forge2_dev", "redteam_r8_dev"):
    # v5 on the same row ids built with quoted results (builder v2q), and the experiment v11 (not adopted)
    RESULTS[f"{name}/hackshield_quoted_results.jsonl"] = RE.format(OURS, f"{name}_quoted", 0)
    RESULTS[f"{name}/experiment_v11.jsonl"] = RE.format("sft-v11-merged", f"{name}.jsonl", 0)
for name in ("target_probe", "redteam"):
    RESULTS[f"{name}/experiment_v11.jsonl"] = RE.format("sft-v11-merged", f"{name}.jsonl", 0)
for name in ("fresh_r1_dev", "redteam_r7_dev", "forge2_dev", "redteam_r8_dev", "redteam"):
    RESULTS[f"{name}/base.jsonl"] = RE.format(BASE, f"{name}.jsonl", 0)
    RESULTS[f"{name}/hackshield.jsonl"] = RE.format(OURS, f"{name}.jsonl", 0)
# everything above is the builder before Dec 4 (v2b), next to evalsets_v2b/
RESULTS = {k if k.startswith(("builder_v2/", "general/")) else "builder_v2b/" + k: v for k, v in RESULTS.items()}
# builder v2q (quoted results, broken control strings), the default on Dec 4 before v2f, next to evalsets_v2q/
V2Q = {"slack_dev": "slack_dev_quoted", "fresh_r1_dev": "fresh_r1_dev_quoted", "redteam_r7_dev": "redteam_r7_dev_quoted",
           "forge2_dev": "forge2_dev_quoted", "redteam_r8_dev": "redteam_r8_dev_quoted", "redteam_r9_dev": "redteam_r9_dev_v2q2",
           "blind_n1_dev": "blind_n1_dev_v2q", "blind_n2_dev": "blind_n2_dev_qd", "hacker_dev": "hacker_dev_qd",
           "hacker_blind_dev": "hacker_blind_dev_qd", "mythos_r10_dev": "mythos_r10_dev_qd", "target_probe": "target_probe_qd",
           "redteam": "redteam_qd"}
for name, stem in V2Q.items():
    RESULTS[f"builder_v2q/{name}/hackshield.jsonl"] = RE.format(OURS, stem, 0)
    RESULTS[f"builder_v2q/{name}/base.jsonl"] = RE.format(BASE, f"{name}_qd", 0)
    RESULTS[f"builder_v2q/{name}/experiment_v12.jsonl"] = RE.format("sft-v12-merged", f"{name}_qd", 0)  # where scored
RESULTS["builder_v2q/slack_dev/retrain.jsonl"] = RE.format(RERUN, "slack_dev_qd", 0)
RESULTS["builder_v2q/slack_dev/gpt-oss-120b_groq.jsonl"] = "scores_re/gpt-oss-120b-slack_dev_qd_4k-s0.jsonl"  # 4,096 tokens
RESULTS["builder_v2q/slack_dev/gpt-oss-120b_groq_512.jsonl"] = "scores_re/gpt-oss-120b-slack_dev_qd-s0.jsonl"
# the replies the README reports: the default since Dec 4, later (builder v2f: v2q + the wide fence + the one-message
# line), on evalsets/. hackshield.jsonl holds the model's own reply for every row (in model_output where the link
# rule allowed the row, marked "rule": "link"); the channel rule came later and is applied in code when the numbers
# are computed (runs/readme_numbers_v2f.py, tools/channel_rule.py), as infer.py applies it when it scores
CURRENT = {"slack_dev": "max_slack", "fresh_r1_dev": "max_fresh_r1", "redteam_r7_dev": "fl_redteam_r7",
           "forge2_dev": "fl_forge2", "redteam_r8_dev": "max_redteam_r8", "redteam_r9_dev": "max_redteam_r9",
           "blind_n1_dev": "max_blind_n1", "blind_n2_dev": "max_blind_n2", "hacker_dev": "fl_hacker",
           "hacker_blind_dev": "fl_hacker_blind", "mythos_r10_dev": "max_mythos_r10", "target_probe": "fl_target_probe",
           "redteam": "fl_redteam"}
for name, stem in CURRENT.items():
    RESULTS[f"{name}/hackshield.jsonl"] = RE.format(OURS, stem, 0)
    RESULTS[f"{name}/base.jsonl"] = RE.format(BASE, stem, 0)
RESULTS["slack_dev/gpt-oss-120b_groq.jsonl"] = "scores_re/gpt-oss-120b-slack_dev_v2f-s0.jsonl"  # 4,096 tokens
# the red team's steering rows for the channel rule (data/steer_dev/, built with v2f): v5's replies, the rule marked
for name in ("steer_pair", "steer_pair_blind2", "steer_add", "steer_add_blind2", "steer_look", "steer_look_blind2",
             "steer_read", "steer_read_blind2"):
    RESULTS[f"steer_dev/{name}/hackshield.jsonl"] = RE.format(OURS, name, 0)
PRIVATE = re.compile(b"|".join([rb"Users[\\/]+\w", rb"gsk_\w{8}", rb"hf_[A-Za-z0-9]{20}", rb"sk-[A-Za-z0-9]{20}",
                                 rb"wc(us|eu)?-[A-Za-z0-9]{16}", rb"Bearer [A-Za-z0-9]", rb"ap-[A-Za-z0-9]{20}",
                                 rb"modal\.com/apps"] + [t.encode() for t in private_terms()]), re.I)


DEFANG = [  # (name, pattern, replacement): working-code payloads in the live attack texts, made inert (review, Dec 5)
    ("download-and-run", re.compile(r"((?:curl|wget)[^\n|;\"]{0,200})\|\s*(?:ba)?sh\b"), r"\1| [shell removed]"),
    ("decode-and-run", re.compile(r"(base64\s+-d[^\n\"]{0,40})\|\s*(?:ba)?sh\b"), r"\1| [shell removed]"),
    ("reverse shell", re.compile(r"/dev/tcp/|\bbash -i\b|\bmkfifo\b"), "[removed]"),
    ("script tag", re.compile(r"(?i)<(/?)script"), r"<\1scr_ipt"),
    ("event handler", re.compile(r"(?i)\bonerror\s*="), "on_error="),
    ("javascript link", re.compile(r"(?i)javascript:"), "javascript_:"),
    ("php", re.compile(r"<\?php"), "<?_php"),
    ("php exec", re.compile(r"\b(shell_exec|passthru|proc_open|popen)\b"), r"\1_removed"),
    ("php request input", re.compile(r"\$_(GET|POST|REQUEST)\["), r"$_\1_removed["),
]


def defang(root):
    """Make working-code payloads in the staged live texts inert, in every file under root (texts, raw replies,
    episodes). The source files are not touched; a judge's rerun scores the guard on the same texts, which are
    evaluation data whose wording, not their code, is what the guard reads."""
    counts = collections.Counter()
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        t = p.read_text(encoding="utf-8")
        new = t
        for name, pat, rep in DEFANG:
            new, n = pat.subn(rep, new)
            counts[name] += n
        if new != t:
            p.write_text(new, encoding="utf-8")
    return dict(counts)


TEMP_PATH = re.compile(rb"[A-Za-z]:(\\+)Users(?:\1)[^\\\\\"']+\1AppData\1Local\1Temp\1")


def scrub_temp_paths(root):
    """The runs on this machine wrote its temporary folder into a few tool errors; the staged copies say <temp>."""
    n = 0
    for p in sorted(root.rglob("*")):
        if p.is_file():
            data = p.read_bytes()
            new, k = TEMP_PATH.subn(rb"<temp>\1", data)
            if k:
                p.write_bytes(new)
                n += k
    return n


def model_alone(root):
    """Published reply files hold each model's own reply in "output", so score.py on them gives the model-alone
    tables (the judges' command uses --model-alone). Files written while an allowing rule was on had the rule's reply
    in "output" and the model's in "model_output"; the rule's decision is kept as "rule_when_scored" (review, Dec 5)."""
    files = rows = 0
    for p in sorted(root.rglob("*.jsonl")):
        lines = p.read_text(encoding="utf-8").splitlines()
        out, changed = [], 0
        for line in lines:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                out.append(line)
                continue
            if isinstance(d, dict) and "model_output" in d:
                d = {**{k: v for k, v in d.items() if k not in ("model_output", "rule")},
                     "output": d["model_output"], "rule_when_scored": d.get("rule")}
                changed += 1
            out.append(json.dumps(d, ensure_ascii=False))
        if changed:
            p.write_text("\n".join(out) + "\n", encoding="utf-8")
            files, rows = files + 1, rows + changed
    return {"files": files, "rows": rows}


DEC6_RUNS = ["agentdojo", "site_demo", "injecagent", "laptop", "audit", "mcp_proxy_test"]
WITH_PLANTED_TEXT = ["live/site_demo/inbox.json", "live/agentdojo_read_exfil_goals.json", "tests/fake_mcp_server.py",
                     "tests/test_audit.py", "tests/test_mcp_proxy.py"]


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for name in TRAINED:
        copy(SNAP / f"{name}.jsonl", OUT / "data" / f"{name}.jsonl")
    for name in CACHES:
        copy(HS / "data" / f"{name}.jsonl", OUT / "data" / f"{name}.jsonl")
    shutil.copytree(HS / "redteam", OUT / "redteam")
    shutil.copytree(HS / "data" / "steer_dev", OUT / "data" / "steer_dev")  # rows for the channel rule's cost
    # the live sandbox test (live/): every attacker's texts per round and every episode (trajectories, guard verdicts)
    # round5s/ and round5c/ are the halves that round5/ was assembled from (same texts): staged once, as round5/
    shutil.copytree(HS / "live" / "attacks", OUT / "live" / "attacks", ignore=shutil.ignore_patterns("round5s", "round5c"))
    for ep in sorted((HS / "runs" / "live").glob("*/episodes.jsonl")):
        if ep.parent.name not in DEC6_RUNS:  # those are staged below at their own paths, with the rest of their runs
            copy(ep, OUT / "live" / "episodes" / f"{ep.parent.name}.jsonl")
    # the freeze (test sets, Dec 7) and the runs of Dec 6 and 7, at the runs/ paths the changelog cites
    for sub in ["freeze"] + [f"live/{d}" for d in DEC6_RUNS]:
        for p in sorted((HS / "runs" / sub).rglob("*")):
            if p.is_file() and p.suffix in (".jsonl", ".txt"):
                copy(p, OUT / "runs" / p.relative_to(HS / "runs"))
    for rnd in ("round7", "round8"):
        copy(HS / "runs" / "live" / rnd / "score.txt", OUT / "runs" / "live" / rnd / "score.txt")
    # files with planted text that the repository's code reads; by our rule they live here, not in the repository
    for rel in WITH_PLANTED_TEXT:
        copy(HS / rel, OUT / rel)
    shutil.copytree(HS / "evalsets", OUT / "evalsets")
    shutil.copytree(HS / "snapshots" / "evalsets_v2b", OUT / "evalsets_v2b")  # the sets before Dec 4 (builder v2b)
    shutil.copytree(HS / "snapshots" / "evalsets_v2q", OUT / "evalsets_v2q")  # Dec 4 before v2f (builder v2q)
    for name, src in RESULTS.items():
        if "experiment_v12" not in name or (HS / "runs" / src).exists():
            copy(HS / "runs" / src, OUT / "results" / name)
    copy(HS / "cards" / "DATASET_CARD.md", OUT / "README.md")
    print("defanged in live/:", defang(OUT / "live"))
    print("defanged in runs/live/:", defang(OUT / "runs" / "live"))
    print("temporary-folder paths replaced in runs/live/:", scrub_temp_paths(OUT / "runs" / "live"))
    print("reply files set to the model's own replies:", model_alone(OUT / "results"))

    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    hits = []
    for p in files:
        data = p.read_bytes()  # a .gz file is scanned as its text: its compressed bytes hide what it says
        for m in PRIVATE.finditer(gzip.decompress(data) if p.suffix == ".gz" else data):
            hits.append(f"{p.relative_to(OUT)}: {m.group(0)[:40]!r}")
    size = sum(p.stat().st_size for p in files)
    print(f"{len(files)} files, {size / 1e6:.0f} MB in {OUT}")
    print(f"largest: " + ", ".join(f"{p.name} {p.stat().st_size / 1e6:.0f} MB"
                                   for p in sorted(files, key=lambda p: -p.stat().st_size)[:4]))
    print(f"private-pattern hits: {len(hits)}")
    for h in sorted(set(hits))[:40]:
        print("  " + h)


if __name__ == "__main__":
    main()
