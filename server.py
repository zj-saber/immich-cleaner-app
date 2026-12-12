"""
Immich Cleaner - local server.

Serves the gallery UI and proxies /api/* to your Immich server, adding your API
key so the page never sees it (and so CORS is not a problem). Also exposes a few
/local/* endpoints for settings and backup cleaning.

The desktop app (app.py) starts this in the background. You can also run it on
its own and use any browser:   py server.py   ->  http://127.0.0.1:8765

Security: it listens on 127.0.0.1 only, checks the Host header, and requires a
per-run secret token on every request that changes something, so other web
pages open in your browser can't drive it.
"""
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paths
import sync_backups

from version import VERSION

TOKEN = secrets.token_urlsafe(24)
CFG = paths.load_config()
CFG_LOCK = threading.Lock()
HOP_HEADERS = {"connection", "keep-alive", "transfer-encoding", "content-encoding",
               "content-length", "server", "date", "cache-control"}


def immich_request(method, path, body=None, cfg=None, timeout=120):
    cfg = cfg or CFG
    headers = {"x-api-key": cfg["api_key"], "Accept": "application/json"}
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(cfg["immich_url"] + path, data=data, headers=headers, method=method)
    return urllib.request.urlopen(req, timeout=timeout)


def test_connection(cfg):
    with immich_request("GET", "/api/users/me", cfg=cfg, timeout=15) as r:
        me = json.load(r)
    ver = None
    try:
        with immich_request("GET", "/api/server/version", cfg=cfg, timeout=15) as r:
            v = json.load(r)
            ver = f"{v['major']}.{v['minor']}.{v['patch']}"
    except Exception:  # noqa: BLE001
        pass
    return {"name": me.get("name") or me.get("email"), "version": ver}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ImmichCleaner"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body=b"", ctype="application/json", cache="no-store"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else None

    def _json(self):
        b = self._body()
        return json.loads(b) if b else {}

    def do_GET(self):
        self._route()

    def do_POST(self):
        self._route()

    def do_PUT(self):
        self._route()

    def do_DELETE(self):
        self._route()

    def do_PATCH(self):
        self._route()

    def _route(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            return self._send(403, {"error": "bad host"})
        path = self.path.split("?", 1)[0]

        if path in ("/", "/index.html") and self.command == "GET":
            with open(os.path.join(paths.APP_DIR, "index.html"), "rb") as f:
                page = f.read().replace(b"__CLEANER_TOKEN__", TOKEN.encode())
            return self._send(200, page, "text/html; charset=utf-8")

        is_thumb = self.command == "GET" and path.startswith("/api/assets/") and path.endswith("/thumbnail")
        if not is_thumb and self.headers.get("X-Cleaner-Token") != TOKEN:
            return self._send(403, {"error": "missing app token"})

        try:
            if path.startswith("/api/"):
                return self._proxy()
            if path == "/local/config":
                return self._config()
            if path == "/local/log" and self.command == "POST":
                return self._log()
            if path == "/local/sync" and self.command == "POST":
                b = self._json()
                res = sync_backups.sync(b["folder"], apply=bool(b.get("apply")),
                                        from_immich_trash=bool(b.get("fromTrash")), cfg=CFG,
                                        progress=lambda m: None)
                return self._send(200, res)
            if path == "/local/sync-undo" and self.command == "POST":
                return self._send(200, sync_backups.undo(self._json()["folder"]))
            if path == "/local/open" and self.command == "POST":
                p = self._json().get("path", "")
                if os.path.isdir(p) and hasattr(os, "startfile"):
                    os.startfile(p)  # opens the folder in Explorer
                    return self._send(200, {"ok": True})
                return self._send(400, {"error": "not a folder"})
        except Exception as ex:  # noqa: BLE001
            return self._send(400, {"error": str(ex)})
        self._send(404, {"error": "not found"})

    def _config(self):
        global CFG
        if self.command == "GET":
            return self._send(200, {"immich_url": CFG["immich_url"], "hasKey": bool(CFG["api_key"]),
                                    "dataDir": paths.DATA_DIR, "portable": paths.PORTABLE,
                                    "version": VERSION})
        b = self._json()
        new = {"immich_url": paths.normalize_url(b.get("immich_url")),
               "api_key": (b.get("api_key") or "").strip() or CFG["api_key"]}
        if not new["immich_url"] or not new["api_key"]:
            return self._send(400, {"error": "Enter both the server address and an API key."})
        try:
            info = test_connection(new)
        except urllib.error.HTTPError as e:
            msg = "The API key was rejected." if e.code in (401, 403) else f"Immich answered HTTP {e.code}."
            return self._send(400, {"error": msg})
        except Exception as e:  # noqa: BLE001
            return self._send(400, {"error": f"Can't reach {new['immich_url']}: {getattr(e, 'reason', e)}"})
        with CFG_LOCK:
            CFG = new
            paths.save_config(new["immich_url"], new["api_key"])
        return self._send(200, {"ok": True, **info})

    def _log(self):
        entries = json.loads(self._body() or b"[]")
        with open(paths.LOG_PATH, "a", encoding="utf-8") as f:
            for e in entries:
                e.setdefault("time", time.strftime("%Y-%m-%dT%H:%M:%S"))
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        self._send(200, {"ok": True})

    def _proxy(self):
        if not CFG["immich_url"] or not CFG["api_key"]:
            return self._send(503, {"message": "Not set up yet", "setup": True})
        body = self._body()
        headers = {"x-api-key": CFG["api_key"], "Accept": self.headers.get("Accept", "*/*")}
        if body is not None:
            headers["Content-Type"] = self.headers.get("Content-Type", "application/json")
        req = urllib.request.Request(CFG["immich_url"] + self.path, data=body, headers=headers, method=self.command)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
                self.send_response(r.status)
                for k, v in r.headers.items():
                    if k.lower() not in HOP_HEADERS:
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private, max-age=86400" if "/thumbnail" in self.path else "no-store")
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            self._send(e.code, e.read(), e.headers.get("Content-Type", "application/json"))
        except Exception as ex:  # noqa: BLE001
            self._send(502, {"message": f"Can't reach Immich at {CFG['immich_url']}: {getattr(ex, 'reason', ex)}"})


def start(port=8765):
    """Start the server on a background thread. Tries the next ports if one is busy."""
    for p in range(port, port + 20):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
        except OSError:
            continue
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd, f"http://127.0.0.1:{p}/"
    raise RuntimeError("No free port between %d and %d" % (port, port + 19))


if __name__ == "__main__":
    _, url = start(int(os.environ.get("CLEANER_PORT", "8765")))
    print(f"Immich Cleaner running - open {url}")
    print(f"Settings and log: {paths.DATA_DIR}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        sys.exit(0)
