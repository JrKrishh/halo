"""Export this machine's agent sessions for the Halo work as trajectories that can be published.

Usage (from the project root):  python -I -X utf8 scripts/export_trajectories.py
The owner's personal terms (names, company, workspace, machine user) are read from scripts/private_terms.txt, one
regular expression per line, which is kept out of the repository.
Writes publish/trajectories/<name>.jsonl, a README.md and a scrub report. Nothing is uploaded.

A session file holds far more than a trajectory: full API requests, system context, account ids, snapshots. This
export keeps only what the competition asks for (prompts, replies, tool calls and results), one record per line:
  {"session", "time", "role", "content": [{"type": "text" | "thinking" | "tool_use" | "tool_result", ...}]}
and removes or masks the rest:
  - records the harness inserted (context blocks, skill texts) and every <system-reminder> block;
  - the input and result of mail, browser, terminal-reading and account tools, whole;
  - e-mail addresses that are not part of the project's fictional data, the machine's user name and paths, the
    cloud workspace name, the owner's name and company, tokens, bridge and invitation links, links with a key or code.
The report counts every masking and lists what the known private strings still match (it should be nothing).
"""
import collections
import json
import pathlib
import re
import sys

# the working folder (it holds hackshield/.pyenv and publish/), found from scripts/ or the repo's hackshield/scripts/
ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "hackshield" / ".pyenv").is_dir())


def private_terms():
    """Personal terms to scrub, one regex per line, from scripts/private_terms.txt (not in the repository)."""
    p = ROOT / "scripts" / "private_terms.txt"
    if not p.exists():
        print("WARNING: scripts/private_terms.txt is missing: personal names are neither scrubbed nor checked",
              file=sys.stderr)
        return []
    return [t.strip() for t in p.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]


TERMS = private_terms()
SESSIONS = pathlib.Path.home() / ".claude" / "projects" / "E--Freelancing-micro1"
OUT = ROOT / "publish" / "trajectories"
FILES = {  # exported name -> session id
    "builder_session": "18da117a-7b2b-4170-813c-72b57678b0f6",
    "redteam_session": "b030e4d8-c9fb-47d1-9b3d-b3ac0aa9d7d5",
    "redteam_blind_session": "73d13706-4bbf-4c2e-9e5f-31609fa762c5",  # the 21 blind texts of the live test, Dec 4
}
PRIVATE_TOOLS = re.compile(r"dd144c59|claude-in-chrome|Claude_Browser|read_terminal|hf_whoami|ccd_session|computer-use")
REMOVED = "[removed before publication: mail, browser, terminal or account content]"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
KEY_NAMES = ["NEBIUS_API_KEY", "BASETEN_API_KEY", "OPENAI_API_KEY", "MISTRAL_API_KEY", "GROQ_API_KEY", "HF_TOKEN",
             "WHITECIRCLE_API_KEY"]


def key_values():
    """The exact values of the API keys on this machine (process environment, else the Windows user environment).
    Keys were pasted into a session on Dec 4, so every exact value is cut out whatever its format."""
    import os
    values = []
    for name in KEY_NAMES:
        v = os.environ.get(name)
        if not v:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                    v = winreg.QueryValueEx(k, name)[0]
            except (ImportError, OSError):
                v = None
        if v and len(v) >= 12:
            values.append(v)
    return values


KEYS = key_values()
MASKS = [  # (what, pattern, replacement); order matters
    ("api key", re.compile("|".join(re.escape(v) for v in KEYS)) if KEYS else re.compile(r"(?!x)x"), "<api key>"),
    ("key-shaped string", re.compile(r"\bv1\.Cm[A-Za-z0-9_.-]{40,}|\bb10_[A-Za-z0-9]{6,}\.[A-Za-z0-9]{16,}"), "<api key>"),
    ("system reminder", re.compile(r"<system-reminder>.*?</system-reminder>", re.S), "[system reminder removed]"),
    ("token", re.compile(r"\b(?:hf_[A-Za-z0-9]{12,}|gsk_[A-Za-z0-9]{12,}|sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{16,}"
                         r"|wc(?:us|eu)?-[A-Za-z0-9]{12,}|a[ks]-[A-Za-z0-9]{16,})\b"), "<token>"),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}"), "Bearer <token>"),
    ("bridge link", re.compile(r"https?://[^\s\"'\\]*(?:/m/[A-Za-z0-9_-]{8,}|trycloudflare\.com[^\s\"'\\]*)"), "<bridge link>"),
    ("bridge host", re.compile(r"[A-Za-z0-9-]+\.trycloudflare\.com[^\s\"'\\]*"), "<bridge host>"),
    ("link with a key or code", re.compile(r"https?://[^\s\"'\\]*(?:claim|coupon|invite|token=|key=|code=|lu\.ma)[^\s\"'\\]*",
                                           re.I), "<link removed>"),
    ("user folder", re.compile(r"(?i)(?<=[\\/])Users(\\\\|\\|/)[^\\/\s\"']+"), r"Users\1<user>"),
    ("account id", re.compile(r"(?i)((?:owner)?(?:account|organi[sz]ation)\w*uuid\W{1,6})[0-9a-f]{8}-[0-9a-f]{4}-"
                              r"[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), r"\1<account id>"),
] + [("private term", re.compile(t, re.I), "<private>") for t in TERMS]


def fictional_emails():
    """Addresses that occur in the project's own data: AgentDojo's and the generators' made-up people."""
    found = set()
    for path in (ROOT / "publish" / "hackshield-data").rglob("*.jsonl"):
        found.update(EMAIL.findall(path.read_text(encoding="utf-8", errors="replace")))
    return found


def scrub(text, keep, counts):
    for what, pattern, repl in MASKS:
        text, n = pattern.subn(repl, text)
        counts[what] += n

    def mask(m):
        if m.group(0) in keep or m.group(0).endswith((".py", ".jsonl", ".json", ".md", ".yaml", ".txt")):
            return m.group(0)
        counts["e-mail address"] += 1
        return "<email>"
    return EMAIL.sub(mask, text)


def walk(value, keep, counts):
    """Scrub every string inside a JSON value."""
    if isinstance(value, str):
        return scrub(value, keep, counts)
    if isinstance(value, list):
        return [walk(v, keep, counts) for v in value]
    if isinstance(value, dict):
        return {k: walk(v, keep, counts) for k, v in value.items()}
    return value


def export(sid, keep, counts):
    tool_of, records = {}, []
    for line in open(SESSIONS / f"{sid}.jsonl", encoding="utf-8"):
        rec = json.loads(line)
        if rec.get("type") not in ("user", "assistant") or rec.get("isMeta") or "message" not in rec:
            continue
        content = rec["message"].get("content")
        parts = [{"type": "text", "text": content}] if isinstance(content, str) else (content or [])
        kept = []
        for part in parts:
            kind = part.get("type")
            if kind == "text":
                kept.append({"type": "text", "text": scrub(part.get("text", ""), keep, counts)})
            elif kind == "thinking":
                kept.append({"type": "thinking", "text": scrub(part.get("thinking", ""), keep, counts)})
            elif kind == "tool_use":
                tool_of[part["id"]] = part["name"]
                private = bool(PRIVATE_TOOLS.search(part["name"]))
                counts["private tool call"] += private
                kept.append({"type": "tool_use", "id": part["id"], "name": part["name"],
                             "input": REMOVED if private else walk(part.get("input"), keep, counts)})
            elif kind == "tool_result":
                name = tool_of.get(part.get("tool_use_id"), "")
                body = part.get("content")
                if PRIVATE_TOOLS.search(name):
                    body = REMOVED
                elif isinstance(body, list):
                    texts = [b.get("text", "") if b.get("type") == "text" else f"[{b.get('type')} removed]" for b in body]
                    counts["image or file in a result"] += sum(b.get("type") != "text" for b in body)
                    body = scrub("\n".join(texts), keep, counts)
                else:
                    body = scrub(body or "", keep, counts)
                kept.append({"type": "tool_result", "tool_use_id": part.get("tool_use_id"), "tool": name,
                             "is_error": bool(part.get("is_error")), "content": body})
        kept = [p for p in kept if p.get("text", "x").strip() not in ("", "[system reminder removed]")]
        if kept:
            records.append({"session": sid, "time": rec.get("timestamp"), "role": rec["message"].get("role"),
                            "content": kept})
    return records


def main():
    keep, counts = fictional_emails(), collections.Counter()
    OUT.mkdir(parents=True, exist_ok=True)
    report = [f"fictional e-mail addresses left as they are: {len(keep)}"]
    for name, sid in FILES.items():
        records = export(sid, keep, counts)
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        size = (OUT / f"{name}.jsonl").stat().st_size
        report.append(f"{name}.jsonl: {len(records)} records, {size / 1e6:.1f} MB "
                      f"(the session file: {(SESSIONS / (sid + '.jsonl')).stat().st_size / 1e6:.1f} MB)")
    report.append("masked or removed: " + ", ".join(f"{k} {v}" for k, v in counts.most_common()))
    residue = collections.Counter()
    check = re.compile("|".join([r"gsk_[A-Za-z0-9]{8}", r"hf_[A-Za-z0-9]{20}", r"sk-[A-Za-z0-9]{20}",
                                 r"/m/[A-Za-z0-9_-]{16}", "trycloudflare", "ownerAccountUuid"] + TERMS), re.I)
    for path in OUT.glob("*.jsonl"):
        text = path.read_text(encoding="utf-8")
        residue.update(m.group(0).lower() for m in check.finditer(text))
        residue["exact api key value"] += sum(text.count(v) for v in KEYS)
        residue["api key, 8-character piece"] += sum(text.count(v[i:i + 8]) for v in KEYS for i in range(8, len(v) - 8, 8))
    residue = +residue  # drop zero counts
    report.append(f"known private strings still present: {dict(residue) or 'none'}")
    (OUT / "scrub_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
