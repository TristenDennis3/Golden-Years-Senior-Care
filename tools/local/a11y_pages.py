"""Local check: keyboard walkthrough, reflow and zoom, axe-core scans and full-page screenshots.

Runs on a desktop with Microsoft Edge or Chrome; not used in CI. Needs the
websocket-client package and a copy of axe.min.js. Serve site/ first, for example
with "python3 -m http.server 8765 --bind 127.0.0.1" from inside site/.

Usage (from the repository root):
  python3 tools/local/a11y_pages.py <browser.exe> http://127.0.0.1:8765/ <axe.min.js> [output_dir]
Screenshots and the browser profile go to output_dir (default .check-output/a11y, gitignored).
"""
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

EDGE, BASE, AXE = sys.argv[1:4]
SHOTS = Path(sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else ".check-output/a11y")
SHOTS.mkdir(parents=True, exist_ok=True)
URL, SLUG = BASE, "home"
PAGES = [("home", ""), ("about", "about/"), ("care-services", "care-services/"),
         ("visit-contact", "visit-contact/"), ("careers", "careers/"), ("privacy", "privacy/"),
         ("accessibility", "accessibility/"), ("404", "404.html")]
PORT = 9333


class Tab:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.next_id = 0

    def send(self, method, **params):
        self.next_id += 1
        self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.next_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expression):
        r = self.send("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def viewport(self, width, height, scale=1, mobile=False):
        self.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=scale, mobile=mobile)

    def load(self):
        self.send("Page.navigate", url=URL)
        time.sleep(1.5)
        self.js("document.fonts.ready.then(() => true)")

    def key(self, key, code, vk, text=None):
        down = {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk}
        if text:
            down["text"] = text
        self.send("Input.dispatchKeyEvent", **down)
        self.send("Input.dispatchKeyEvent", type="keyUp", key=key, code=code, windowsVirtualKeyCode=vk)

    def color_scheme(self, value):
        self.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": value}])

    def shot(self, name):
        data = self.send("Page.captureScreenshot", format="png")["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))


FOCUS_INFO = """(() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  const cx = Math.min(Math.max(r.left + r.width / 2, 0), innerWidth - 1);
  const cy = Math.min(Math.max(r.top + r.height / 2, 0), innerHeight - 1);
  const top = document.elementFromPoint(cx, cy);
  return {
    tag: el.tagName.toLowerCase(),
    label: (el.getAttribute('aria-label') || el.innerText || el.getAttribute('alt') || '').trim().replace(/\\s+/g, ' ').slice(0, 45),
    href: el.getAttribute('href'),
    w: Math.round(r.width), h: Math.round(r.height),
    inView: r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth,
    notObscured: !!top && (el === top || el.contains(top)),
    outline: cs.outlineStyle + ' ' + cs.outlineWidth + ' ' + cs.outlineColor
  };
})()"""


def keyboard_walk(tab, label, width, height, mobile=False):
    tab.viewport(width, height, mobile=mobile)
    tab.load()
    print(f"\n== Keyboard walkthrough: {label} ({width}x{height}) ==")
    seen, problems = [], []
    for step in range(1, 60):
        tab.key("Tab", "Tab", 9)
        time.sleep(0.9)  # let smooth scrolling finish before measuring
        info = tab.js(FOCUS_INFO)
        if info is None:
            break
        sig = (info["tag"], info["label"], info["href"])
        if seen and sig == seen[0]:
            break
        seen.append(sig)
        flags = []
        if not info["inView"]:
            flags.append("NOT IN VIEW")
        if not info["notObscured"]:
            flags.append("OBSCURED")
        if not info["outline"].startswith("solid"):
            flags.append("NO OUTLINE")
        if info["h"] < 24 or info["w"] < 24:
            flags.append("TARGET <24px")
        if flags:
            problems.append((step, info, flags))
            print(f"   PROBLEM {step:2d}. <{info['tag']}> {info['label']!r} {info['w']}x{info['h']} {info['outline']} {' '.join(flags)}")
    print(f"   focusable stops: {len(seen)}; problems: {len(problems)}")
    return problems


def mobile_menu(tab):
    tab.viewport(375, 812, mobile=True)
    tab.load()
    print("\n== Mobile menu by keyboard (375x812) ==")
    for _ in range(5):
        tab.key("Tab", "Tab", 9)
        if tab.js("document.activeElement.tagName") == "SUMMARY":
            break
    print("focused:", tab.js("document.activeElement.tagName"), "| menu open before Enter:", tab.js("document.querySelector('.menu').open"))
    tab.key("Enter", "Enter", 13, text="\r")
    time.sleep(0.2)
    print("menu open after Enter:", tab.js("document.querySelector('.menu').open"))
    links = []
    for _ in range(6):
        tab.key("Tab", "Tab", 9)
        links.append(tab.js("document.activeElement.innerText.trim()"))
    print("next focus stops:", links)
    tab.shot("kbd-mobile-menu-open.png")
    tab.key("Tab", "Tab", 9, None)


OVERFLOW = """(() => {
  const vw = document.documentElement.clientWidth;
  const offenders = [...document.querySelectorAll('body *')].filter(el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && (r.right > vw + 1 || r.left < -1) && getComputedStyle(el).position !== 'absolute'
      && !el.closest('.visually-hidden');
  }).slice(0, 8).map(el => el.tagName.toLowerCase() + '.' + [...el.classList].join('.') + ' right=' + Math.round(el.getBoundingClientRect().right));
  return {scrollWidth: document.documentElement.scrollWidth, clientWidth: vw, offenders};
})()"""


def reflow(tab, label, width, height, scale):
    tab.viewport(width, height, scale=scale)
    tab.load()
    r = tab.js(OVERFLOW)
    ok = r["scrollWidth"] <= r["clientWidth"]
    print(f"{label:34s} css width {width}: scrollWidth {r['scrollWidth']} vs {r['clientWidth']}  "
          f"{'PASS (no horizontal scroll)' if ok else 'FAIL'}  {r['offenders'] if r['offenders'] else ''}")
    return ok


def full_page(tab, width, mobile=False, suffix=""):
    tab.viewport(width, 800, mobile=mobile)
    tab.load()
    height = tab.js("document.documentElement.scrollHeight")
    tab.viewport(width, min(height, 12000), mobile=mobile)
    time.sleep(0.5)
    tab.shot(f"{SLUG}-{width}{suffix}.png")


def axe(tab, label, width, height):
    tab.viewport(width, height)
    tab.load()
    tab.js(Path(AXE).read_text(encoding="utf-8"))
    res = tab.js("""axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}})
      .then(r => ({
        violations: r.violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length,
          targets: v.nodes.slice(0, 4).map(n => n.target.join(' ')), summary: v.nodes[0] && v.nodes[0].failureSummary})),
        incomplete: r.incomplete.map(v => ({id: v.id, nodes: v.nodes.length,
          targets: v.nodes.slice(0, 6).map(n => n.target.join(' ') + ' :: ' + (n.any[0] ? n.any[0].message : ''))})),
        passes: r.passes.length
      }))""")
    print(f"\n== axe-core 4.10.2: {label} ({width}x{height}) ==")
    print(f"passed rules: {res['passes']}, violations: {len(res['violations'])}, needs review: {len(res['incomplete'])}")
    for v in res["violations"]:
        print(f"  VIOLATION {v['id']} ({v['impact']}) x{v['nodes']}: {v['targets']}\n    {v['summary']}")
    for v in res["incomplete"]:
        print(f"  REVIEW {v['id']} x{v['nodes']}:")
        for t in v["targets"]:
            print(f"    - {t}")
    return res


def main():
    profile = SHOTS / "cdp-profile"
    proc = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}", "--disable-gpu",
                             "--hide-scrollbars", "--no-first-run", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        tab = Tab(page["webSocketDebuggerUrl"])
        tab.send("Page.enable")

        global URL, SLUG
        for slug, path in PAGES:
            URL, SLUG = BASE + path, slug
            print(f"\n################ {slug.upper()}  ({URL}) ################")
            keyboard_walk(tab, "desktop", 1366, 860)
            keyboard_walk(tab, "mobile", 375, 812, mobile=True)
            print("\n== Reflow and zoom (no horizontal scrolling allowed) ==")
            reflow(tab, "320px reflow (WCAG 1.4.10)", 320, 800, 1)
            reflow(tab, "1280px at 200% zoom", 640, 400, 2)
            reflow(tab, "1280px at 400% zoom", 320, 200, 4)
            axe(tab, "desktop", 1366, 860)
            axe(tab, "mobile", 375, 812)
            full_page(tab, 1366)
            full_page(tab, 375, mobile=True)

            tab.color_scheme("dark")
            print("\n-- dark theme --")
            keyboard_walk(tab, "desktop-dark", 1366, 860)
            axe(tab, "desktop DARK", 1366, 860)
            axe(tab, "mobile DARK", 375, 812)
            full_page(tab, 1366, suffix="-dark")
            full_page(tab, 375, mobile=True, suffix="-dark")
            tab.color_scheme("light")
        URL, SLUG = BASE + "visit-contact/", "visit-contact"
        mobile_menu(tab)
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
