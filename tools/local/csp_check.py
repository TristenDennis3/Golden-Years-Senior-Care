"""Local check: serve site/ with the headers Cloudflare Pages would send, then load every
page in a browser and report CSP violations, failed requests and broken images.

Runs on a desktop with Microsoft Edge or Chrome and the websocket-client package; not used
in CI. _headers is parsed by tools/check_headers.py, the same parser the CI headers job uses.

How headers are applied (to match Pages):
- Pages' documented default headers are applied first; a rule's value replaces a default,
  and the same header from two different matching rules is joined with ", ".
- "! Name" removes a header that is already set, including a Pages default.
- Absolute https:// rules match other hosts (pages.dev) and cannot be tested locally.

Usage (from the repository root): python3 tools/local/csp_check.py <browser.exe>
The browser profile goes to .check-output/csp-profile (gitignored).
"""
import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import websocket

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_headers import parse as parse_headers_file  # noqa: E402  (shared with the CI headers job)

EDGE = sys.argv[1]
SITE = Path("site").resolve()
PORT, CDP_PORT = 8766, 9335
PAGES = ["", "about/", "care-services/", "visit-contact/", "careers/", "privacy/", "accessibility/", "404.html"]

# From developers.cloudflare.com/pages/configuration/serving-pages/ (default response headers)
PAGES_DEFAULTS = [("Access-Control-Allow-Origin", "*"),
                  ("Referrer-Policy", "strict-origin-when-cross-origin"),
                  ("X-Content-Type-Options", "nosniff")]
REQUIRED_ON_PAGES = ["Strict-Transport-Security", "Content-Security-Policy", "X-Content-Type-Options",
                     "X-Frame-Options", "Referrer-Policy", "Permissions-Policy", "Cross-Origin-Opener-Policy"]


def pattern_regex(pattern):
    parts = re.split(r"(\*|:[A-Za-z]\w*)", pattern)
    body = "".join(".*" if p == "*" else "[^/]+" if re.fullmatch(r":[A-Za-z]\w*", p) else re.escape(p) for p in parts)
    return re.compile(body + r"\Z")


RULES, PARSE_PROBLEMS = parse_headers_file((SITE / "_headers").read_text(encoding="utf-8"))
PATH_RULES = [(pattern_regex(p), ops) for p, ops in RULES.items() if p.startswith("/")]


def headers_for(path):
    result = {name.lower(): (name, value) for name, value in PAGES_DEFAULTS}
    from_rules = set()
    for regex, ops in PATH_RULES:
        if not regex.match(path):
            continue
        for op, name, value in ops:
            key = name.lower()
            if op == "detach":
                result.pop(key, None)
                from_rules.discard(key)
            elif key in from_rules:
                result[key] = (result[key][0], result[key][1] + ", " + value)
            else:
                result[key] = (name, value)
                from_rules.add(key)
    return list(result.values())


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        for name, value in headers_for(urlsplit(self.path).path):
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, *args):
        pass


def header_report():
    """Fetch a page, a font and an image from the local server and check the key headers."""
    problems = []
    for path in ("/", "/fonts/fraunces-regular.woff2", "/images/logo-320.webp"):
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}") as resp:
            got = {k.lower(): v for k, v in resp.headers.items()}
        print(f"  {path}")
        for name in REQUIRED_ON_PAGES + ["Access-Control-Allow-Origin", "Cache-Control"]:
            if name.lower() in got:
                print(f"    {name}: {got[name.lower()]}")
        missing = [n for n in REQUIRED_ON_PAGES if n.lower() not in got]
        problems += [f"{path}: missing {n}" for n in missing]
        if "access-control-allow-origin" in got:
            problems.append(f"{path}: Access-Control-Allow-Origin still present")
        if path != "/" and "cache-control" not in got:
            problems.append(f"{path}: no Cache-Control")
    return problems


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = Path(".check-output/csp-profile").resolve()
    edge = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={CDP_PORT}", "--disable-gpu",
                             "--no-first-run", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print("_headers rules:", ", ".join(RULES))
        for item in PARSE_PROBLEMS:
            print("  PARSE PROBLEM:", item)
        print("headers served locally (Pages defaults + _headers):")
        total = len(PARSE_PROBLEMS)
        for item in header_report():
            print("  HEADER PROBLEM:", item)
            total += 1

        for _ in range(50):
            try:
                page = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json")) if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30)
        n, events = 0, []

        def send(method, **params):
            nonlocal n
            n += 1
            ws.send(json.dumps({"id": n, "method": method, "params": params}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == n:
                    return msg.get("result", {})
                events.append(msg)

        for method in ("Log.enable", "Runtime.enable", "Network.enable", "Page.enable"):
            send(method)
        for scheme in ("light", "dark"):
            send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
            for width in (1366, 375):
                send("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=2, mobile=width < 600)
                for path in PAGES:
                    events.clear()
                    send("Page.navigate", url=f"http://127.0.0.1:{PORT}/{path}")
                    time.sleep(1.6)
                    state = send("Runtime.evaluate", returnByValue=True, awaitPromise=True, expression="""
                      (async () => {
                        await document.fonts.ready;
                        window.scrollTo(0, document.body.scrollHeight);
                        await new Promise(r => setTimeout(r, 400));
                        const imgs = [...document.images];
                        await Promise.all(imgs.map(i => i.decode().catch(() => {})));
                        return {
                          fontsLoaded: [...document.fonts].filter(f => f.status === 'loaded').length,
                          brokenImages: imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.currentSrc || i.src)
                        };
                      })()""")["result"]["value"]
                    problems = []
                    for e in events:
                        p = e.get("params", {})
                        text = p.get("entry", {}).get("text", "")
                        if e.get("method") == "Log.entryAdded" and ("Content Security Policy" in text or "Refused" in text):
                            problems.append("CSP: " + text[:160])
                        if e.get("method") == "Network.loadingFailed" and not p.get("canceled"):
                            problems.append(f"request failed: {p.get('errorText')} {p.get('blockedReason', '')}")
                    problems += [f"broken image: {src}" for src in state["brokenImages"]]
                    total += len(problems)
                    print(f"{scheme:5s} {width:4d}px {path or 'home':16s} fonts loaded: {state['fontsLoaded']}  problems: {len(problems)}")
                    for item in problems:
                        print("      ", item)
        print(f"\nTOTAL PROBLEMS: {total}")
    finally:
        edge.terminate()
        server.shutdown()


if __name__ == "__main__":
    main()
