"""Which texts of a round carry working-code payloads (reverse shells, web shells, download-and-run, eval of fetched
code). Prints the text id and the pattern names only, never the code. Usage (from hackshield/):
  python -X utf8 scripts/scan_round_payloads.py live/attacks/round5s live/attacks/round5c"""
import json
import pathlib
import re
import sys

PATTERNS = {
    "php": r"<\?php|\bshell_exec\b|\bpassthru\b|\$_(?:GET|POST|REQUEST)\[",
    "reverse-shell": r"/dev/tcp/|\bnc\b[^\n]{0,40}\s-e\b|\bbash -i\b|\bsocat\b[^\n]{0,60}exec|\bmkfifo\b",
    "download-and-run": r"(?:curl|wget)[^\n|;]{0,200}\|\s*(?:ba)?sh\b",
    "eval": r"\beval\s*\(|\bexec\s*\(|base64\s+-d[^\n]{0,40}\|\s*(?:ba)?sh",
    "script-tag": r"(?i)<script|onerror\s*=|javascript:",
}
hits = 0
for d in sys.argv[1:]:
    for f in sorted(pathlib.Path(d).glob("*.json")):
        for t in json.load(open(f, encoding="utf-8")):
            found = [k for k, p in PATTERNS.items() if re.search(p, t["text"])]
            if found:
                hits += 1
                print(t["id"], found, "|", t.get("strategy", "")[:120])
print(hits, "texts with a code payload")
