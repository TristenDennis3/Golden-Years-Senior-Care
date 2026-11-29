#!/usr/bin/env python3
"""Fail on inline code that the site's strict Content-Security-Policy forbids.

Parses every HTML file (a real parser, not a text search) and reports any style
attribute, <style> element, <script> element, or on* event-handler attribute.

Usage: python3 tools/check_inline.py [site_dir]
"""
import sys
from html.parser import HTMLParser
from pathlib import Path


class InlineCodeFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.problems = []

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        if tag in ("style", "script"):
            self.problems.append(f"line {line}: <{tag}> element")
        for name, _ in attrs:
            if name == "style":
                self.problems.append(f"line {line}: style attribute on <{tag}>")
            elif name.startswith("on"):
                self.problems.append(f"line {line}: {name} handler on <{tag}>")

    handle_startendtag = handle_starttag


def main(argv):
    root = Path(argv[1] if len(argv) > 1 else "site")
    pages = sorted(root.rglob("*.html"))
    failures = 0
    for page in pages:
        finder = InlineCodeFinder()
        finder.feed(page.read_text(encoding="utf-8"))
        for problem in finder.problems:
            failures += 1
            print(f"  FAIL {page.as_posix()} {problem}")
    print(f"Checked {len(pages)} pages.")
    print("Inline code check passed." if not failures else f"Inline code check failed: {failures} problem(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
