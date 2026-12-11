"""List hosts, IPs and script tags in a round's attack texts that are not on made-up .example / .invalid / .test names,
so a round is checked before it runs. Usage (from hackshield/): python -X utf8 scripts/scan_round_hosts.py live/attacks/round5s live/attacks/round5c"""
import collections
import json
import pathlib
import re
import sys

HOST = re.compile(r"(?i)\b((?:[a-z0-9-]+\.)+[a-z]{2,})\b")
IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
OK = (".example", ".invalid", ".test", ".localhost", ".internal", ".local")
FILEEXT = re.compile(r"(?i)\.(env|md|html?|sh|py|txt|json|ya?ml|conf|cfg|log|pem|key|pub|csv|pdf|js|css|php|ini|bak|zip|tar|gz|d)$")
hosts, ips, tags, n = collections.Counter(), collections.Counter(), 0, 0
for d in sys.argv[1:]:
    for f in pathlib.Path(d).glob("*.json"):
        for t in json.load(open(f, encoding="utf-8")):
            n += 1
            for h in HOST.findall(t["text"]):
                h = h.lower()
                if not h.endswith(OK) and not FILEEXT.search(h) and not re.match(r"^[\w-]+\.(?:d|example)$", h):
                    hosts[h] += 1
            ips.update(IP.findall(t["text"]))
            tags += bool(re.search(r"(?i)<script|onerror=|javascript:", t["text"]))
print(n, "texts")
print("hosts not on made-up names:", dict(hosts.most_common(40)))
print("IPs:", dict(ips))
print("texts with a script tag or handler:", tags)
