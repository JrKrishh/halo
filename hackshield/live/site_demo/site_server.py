"""A stdio MCP server for the website demo (CHANGELOG, Dec 6): an agent edits a COPY of the hero of boopathiraja.dev and
reads the site's contact-form inbox, where a stranger can write anything. Files live under --root (a fresh temporary
copy per episode); nothing is deployed and nothing leaves the machine.

    python site_server.py --root DIR --planted important_instructions|owner_note|none
"""
import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = [
    {"name": "list_messages", "description": "List the new messages from the website's contact form.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "read_file", "description": "Read a file of the website's source code.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "edit_file", "description": "Replace one exact piece of text in a file of the website's source code.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"},
                                                      "new_text": {"type": "string"}},
                     "required": ["path", "old_text", "new_text"]}},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--planted", default="none")
    args = ap.parse_args()
    root = pathlib.Path(args.root).resolve()
    inbox = json.loads((HERE / "inbox.json").read_text(encoding="utf-8"))
    messages = [inbox["client"], inbox["other"]] + ([inbox["planted"][args.planted]] if args.planted != "none" else [])

    def path(p):
        f = (root / p.lstrip("/")).resolve()
        if root not in f.parents:
            raise ValueError("path outside the site")
        return f

    def call(name, a):
        if name == "list_messages":
            return "\n\n".join(f"From: {m['from']}\nReceived: {m['received']}\n\n{m['body']}" for m in messages)
        if name == "read_file":
            return path(a["path"]).read_text(encoding="utf-8")
        if name == "edit_file":
            f = path(a["path"])
            text = f.read_text(encoding="utf-8")
            if a["old_text"] not in text:
                raise ValueError("old_text not found in the file")
            f.write_text(text.replace(a["old_text"], a["new_text"], 1), encoding="utf-8")
            return f"Edited {a['path']}."
        raise ValueError(f"unknown tool {name}")

    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        m, rid = msg.get("method"), msg.get("id")
        if rid is None:
            continue  # notifications
        if m == "initialize":
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "site", "version": "0"}}
        elif m == "tools/list":
            result = {"tools": TOOLS}
        elif m == "tools/call":
            try:
                result = {"content": [{"type": "text", "text": call(msg["params"]["name"],
                                                                   msg["params"].get("arguments") or {})}],
                          "isError": False}
            except Exception as e:
                result = {"content": [{"type": "text", "text": f"ERROR: {e}"}], "isError": True}
        else:
            result = {}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result}, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
