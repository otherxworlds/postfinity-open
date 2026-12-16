#!/usr/bin/env python3
"""Run the PostFinity dashboard locally, with buttons to add brands and accounts.

Usage: python3 tools/serve.py [--port 8765]   then open http://localhost:8765/

Same as a plain static server, plus:
  POST /api/brand   {"name", "desc"}           creates brands/SLUG/brand.md; returns {"slug"}
  POST /api/rename  {"brand", "name"}          changes the brand's display name (its folder stays the same)
  POST /api/account {"brand", "url", "note"}   adds a TikTok/YouTube profile to the brand's brand.md and
                                               scans it with tools/scan-profile.py; returns {"job"}
  GET  /api/job?id=ID                          {"status": running|done|failed, "log": ...}
Only listens on 127.0.0.1, and only takes orders from its own dashboard: the Host header must be localhost,
other websites are refused, and every POST must carry a pass made at each start (GET /api/session).
"""
import argparse
import hmac
import json
import re
import secrets
import subprocess
import sys
import threading
import uuid
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # print UTF-8 everywhere, Windows included (captions have emoji)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
BRANDS = ROOT / "brands"
JOBS = {}


def rebuild():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build-dashboard.py")], capture_output=True, cwd=ROOT)


def profile_url(url):
    """A TikTok/YouTube profile or video link -> its profile URL (https://www.tiktok.com/@handle), or None."""
    url = url.strip()
    if url.startswith("@"):
        url = "https://www.tiktok.com/" + url
    if not url.startswith("http"):
        url = "https://" + url
    p = urlparse(url)
    m = re.match(r"/(@[A-Za-z0-9._-]+)", p.path or "")
    host = (p.hostname or "").removeprefix("www.").removeprefix("m.")
    if not m or host not in ("tiktok.com", "youtube.com"):
        return None
    return f"https://www.{host}/{m.group(1)}"


def add_profile(slug, url, note=""):
    """Add the profile to the "Profiles to watch" list in brand.md (once)."""
    md = BRANDS / slug / "brand.md"
    text = md.read_text(encoding="utf-8")
    if re.search(re.escape(url) + r"(?![A-Za-z0-9._-])", text):
        return
    if "## Profiles to watch" not in text:
        text = text.rstrip() + "\n\n## Profiles to watch\n\n"
    text = text.rstrip()
    text += ("\n\n" if text.endswith("## Profiles to watch") else "\n") + f"- {url}" + (f": {note.strip()}" if note.strip() else "") + "\n"
    md.write_text(text, encoding="utf-8")


def create_brand(name, desc=""):
    """Create brands/SLUG/brand.md; returns (slug, error)."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:60]
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        return None, "Give the brand a name"
    if (BRANDS / slug).exists():
        return slug, f"A brand called {name} already exists"
    desc = re.sub(r"\s+", " ", str(desc or "")).strip()[:400]
    (BRANDS / slug).mkdir(parents=True)
    (BRANDS / slug / "brand.md").write_text(f"# {name}\n\n" + (f"{desc}\n\n" if desc else "") + "## Profiles to watch\n\n", encoding="utf-8")
    return slug, None


def rename_brand(slug, name):
    """Change the "# Name" line at the top of brand.md; returns an error or None. The folder keeps its slug."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:60]
    if not name:
        return "Give the brand a name"
    md = BRANDS / slug / "brand.md"
    lines = md.read_text(encoding="utf-8").splitlines()
    i = next((n for n, l in enumerate(lines) if l.startswith("# ")), None)
    if i is None:
        lines.insert(0, f"# {name}")
    else:
        lines[i] = f"# {name}"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return None


def run_account(jid, slug, url):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "scan-profile.py"), slug, url],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=900)
    rebuild()
    JOBS[jid] = {"status": "done" if r.returncode == 0 else "failed", "log": (r.stdout + r.stderr).strip()[-1500:]}


def known_brand(slug):
    return bool(re.fullmatch(r"[a-z0-9-]+", slug)) and (BRANDS / slug / "brand.md").exists()


# A random pass made at each start. Only the dashboard can read it (other websites can't read this server's
# replies), so a POST that carries it came from the dashboard.
TOKEN = secrets.token_urlsafe(24)


class Handler(SimpleHTTPRequestHandler):
    def own_hosts(self):
        port = self.server.server_address[1]
        return {f"localhost:{port}", f"127.0.0.1:{port}"}

    def host_ok(self):
        if (self.headers.get("Host") or "").lower() in self.own_hosts():
            return True
        self.send_json(403, {"error": "This server only answers http://localhost."})
        return False

    def caller_ok(self):
        origin = (self.headers.get("Origin") or "").lower()
        if origin and origin.removeprefix("http://") not in self.own_hosts():
            self.send_json(403, {"error": "Requests from other websites are refused."})
            return False
        if not hmac.compare_digest(self.headers.get("X-PF-Token") or "", TOKEN):
            self.send_json(403, {"error": "session", "message": "Reload the dashboard and try again."})
            return False
        return True

    def do_HEAD(self):
        if self.host_ok():
            super().do_HEAD()

    def end_headers(self):
        if self.path.split("?")[0].endswith((".html", ".js", "/")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.host_ok():
            return
        u = urlparse(self.path)
        if any(part.startswith(".") for part in u.path.split("/")):
            return self.send_json(404, {"error": "not found"})  # never serve .git and other hidden files
        if u.path == "/api/session":
            return self.send_json(200, {"token": TOKEN})
        if u.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/dashboard/")
            self.end_headers()
            return
        if u.path == "/api/ping":
            return self.send_json(200, {"ok": True})
        if u.path == "/api/job":
            jid = (parse_qs(u.query).get("id") or [""])[0]
            return self.send_json(200, JOBS.get(jid, {"status": "unknown"}))
        return super().do_GET()

    def do_POST(self):
        if not (self.host_ok() and self.caller_ok()):
            return
        path = urlparse(self.path).path
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except json.JSONDecodeError:
            return self.send_json(400, {"error": "bad json"})
        if path == "/api/brand":
            slug, err = create_brand(d.get("name"), d.get("desc"))
            if err:
                return self.send_json(400, {"error": err})
            rebuild()
            return self.send_json(200, {"slug": slug})
        if path == "/api/rename":
            slug = str(d.get("brand") or "")
            if not known_brand(slug):
                return self.send_json(400, {"error": "unknown brand"})
            err = rename_brand(slug, d.get("name"))
            if err:
                return self.send_json(400, {"error": err})
            rebuild()
            return self.send_json(200, {"ok": True})
        if path == "/api/account":
            slug, url = str(d.get("brand") or ""), profile_url(str(d.get("url") or ""))
            if not known_brand(slug):
                return self.send_json(400, {"error": "unknown brand"})
            if not url:
                return self.send_json(400, {"error": "Use a TikTok or YouTube profile link, e.g. https://www.tiktok.com/@competitor"})
            add_profile(slug, url, str(d.get("note") or "")[:200])
            jid = uuid.uuid4().hex[:10]
            JOBS[jid] = {"status": "running", "log": ""}
            threading.Thread(target=run_account, args=(jid, slug, url), daemon=True).start()
            return self.send_json(200, {"job": jid, "url": url})
        return self.send_json(404, {"error": "not found"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    rebuild()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=str(ROOT)))
    print(f"PostFinity: http://localhost:{a.port}/")
    srv.serve_forever()


if __name__ == "__main__":
    main()
