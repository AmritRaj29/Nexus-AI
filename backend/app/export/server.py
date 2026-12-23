"""Single-operator localhost app. Run with Python 3.12."""

import json, sqlite3, webbrowser, math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import closing
from pathlib import Path
from datetime import date

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": "index.html",
    "/app.js": "app.js",
    "/style.css": "style.css",
    "/plan.json": "plan.json",
}
TYPES = {
    "html": "text/html",
    "css": "text/css",
    "js": "text/javascript",
    "json": "application/json",
}


def validate(fields, values):
    if not isinstance(values, list) or len(values) != len(fields):
        raise ValueError
    for field, value in zip(fields, values):
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            raise ValueError
        if field["type"] == "number" and not math.isfinite(float(value)):
            raise ValueError
        if field["type"] == "date":
            date.fromisoformat(value)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.send(403, {"error": "Local workspace only"})
        try:
            if self.command == "GET" and self.path in STATIC:
                file = ROOT / STATIC[self.path]
                return self.send(200, file.read_bytes(), TYPES[file.suffix[1:]])
            if not self.path.startswith("/api/"):
                return self.send(404, {"error": "Unknown route"})
            page = int(self.path[5:])
            if page < 0:
                raise ValueError
            fields = self.server.pages[page]["fields"]
            with closing(sqlite3.connect(ROOT / "data.db")) as db, db:
                if self.command == "GET":
                    rows = db.execute(
                        "SELECT id,body FROM records WHERE page=? ORDER BY id DESC",
                        (page,),
                    )
                    return self.send(
                        200, [dict(id=i, values=json.loads(body)) for i, body in rows]
                    )
                size = int(self.headers.get("Content-Length", 0))
                if (
                    not 0 < size <= 64000
                    or self.headers.get_content_type() != "application/json"
                ):
                    raise ValueError
                item = json.loads(self.rfile.read(size))
                if self.command != "DELETE":
                    validate(fields, item["values"])
                    body = json.dumps(item["values"])
                if self.command == "POST":
                    cur = db.execute(
                        "INSERT INTO records(page,body) VALUES (?,?)", (page, body)
                    )
                elif self.command == "PUT":
                    cur = db.execute(
                        "UPDATE records SET body=? WHERE page=? AND id=?",
                        (body, page, int(item["id"])),
                    )
                else:
                    cur = db.execute(
                        "DELETE FROM records WHERE page=? AND id=?",
                        (page, int(item["id"])),
                    )
                if not cur.rowcount:
                    return self.send(404, {"error": "Record missing"})
            self.send(200, {"ok": True})
        except (ValueError, KeyError, IndexError, TypeError, OverflowError):
            self.send(400, {"error": "Check page and field values"})
        except sqlite3.Error:
            self.send(503, {"error": "Database unavailable"})

    do_GET = do_POST = do_PUT = do_DELETE = handle_request


def make_server():
    with closing(sqlite3.connect(ROOT / "data.db")) as db:
        db.executescript((ROOT / "schema.sql").read_text())
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.pages = json.loads((ROOT / "plan.json").read_text(encoding="utf8"))["pages"]
    return server


if __name__ == "__main__":
    with make_server() as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(url, flush=True)
        webbrowser.open(url)
        server.serve_forever()
