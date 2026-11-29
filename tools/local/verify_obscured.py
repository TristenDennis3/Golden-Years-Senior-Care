"""Local check: re-test links that a11y_pages.py flags as obscured, one line fragment at a time.

An email link that wraps onto two lines has a bounding box whose center can land on
plain text; this tests the center of each visible piece instead. Runs on a desktop
with Microsoft Edge or Chrome and the websocket-client package; not used in CI.

Usage (from the repository root, with site/ served locally):
  python3 tools/local/verify_obscured.py <browser.exe> http://127.0.0.1:8765/
The browser profile goes to .check-output/verify-profile (gitignored).
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

EDGE, BASE = sys.argv[1:3]
PORT = 9334
CASES = [("privacy/", 375, 812), ("accessibility/", 1366, 860), ("accessibility/", 375, 812), ("404.html", 375, 812)]

CHECK = """(() => {
  const link = [...document.querySelectorAll('main a[href^="mailto:"]')][0];
  link.focus();
  link.scrollIntoView({block: 'center', behavior: 'instant'});
  const rects = [...link.getClientRects()].filter(r => r.width > 0); // skip the zero-width <wbr> box
  return rects.map(r => {
    const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return {w: Math.round(r.width), h: Math.round(r.height), topIs: top ? top.tagName.toLowerCase() : null,
            ok: !!top && (top === link || link.contains(top))};
  });
})()"""


def main():
    profile = Path(".check-output/verify-profile").resolve()
    proc = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}", "--disable-gpu",
                             "--no-first-run", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                page = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")) if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=30)
        n = 0

        def send(method, **params):
            nonlocal n
            n += 1
            ws.send(json.dumps({"id": n, "method": method, "params": params}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == n:
                    return msg.get("result", {})

        for path, w, h in CASES:
            send("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 600)
            send("Page.navigate", url=BASE + path)
            time.sleep(1.5)
            res = send("Runtime.evaluate", expression=CHECK, returnByValue=True)["result"]["value"]
            verdict = "NOT OBSCURED" if all(r["ok"] for r in res) else "OBSCURED"
            print(f"{path:16s} {w}px: {len(res)} line fragment(s) {res} -> {verdict}")
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
