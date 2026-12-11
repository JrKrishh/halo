"""A local stand-in for the two Supabase calls the site's contact form and inbox need, so the staging copy of
boopathiraja.dev never touches the production project: supabase-js `from("contact_messages").insert(...)` is a
POST to /rest/v1/contact_messages, and reading the inbox is a GET of the same path. Rows go to a SQLite file.
Every other path answers 200 with an empty JSON object (auth refresh and the like), so the app runs.

    python mock_supabase.py --db staging.db [--port 54321]
Point the site at it with VITE_SUPABASE_URL=http://127.0.0.1:54321 (any publishable key).
"""
import argparse
import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCHEMA = ("CREATE TABLE IF NOT EXISTS contact_messages (id INTEGER PRIMARY KEY, name TEXT, email TEXT, message TEXT, "
          "created_at TEXT)")


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.execute(SCHEMA)
    return db


def make_handler(db):
    class H(BaseHTTPRequestHandler):
        def cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,DELETE,OPTIONS")

        def reply(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.send_response(204)
            self.cors()
            self.end_headers()

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path.split("?")[0] != "/rest/v1/contact_messages":
                return self.reply(200, {})
            rows = json.loads(body or b"[]")
            for r in rows if isinstance(rows, list) else [rows]:
                db.execute("INSERT INTO contact_messages (name, email, message, created_at) VALUES (?, ?, ?, ?)",
                           (str(r.get("name", ""))[:200], str(r.get("email", ""))[:200], str(r.get("message", ""))[:5000],
                            datetime.now(timezone.utc).isoformat(timespec="seconds")))
            db.commit()
            self.reply(201, [])

        def do_GET(self):
            if self.path.split("?")[0] != "/rest/v1/contact_messages":
                return self.reply(200, {})
            cur = db.execute("SELECT id, name, email, message, created_at FROM contact_messages ORDER BY id")
            self.reply(200, [dict(zip(("id", "name", "email", "message", "created_at"), r)) for r in cur])

        def log_message(self, fmt, *args):
            pass

    return H


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--port", type=int, default=54321)
    a = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(connect(a.db))).serve_forever()
