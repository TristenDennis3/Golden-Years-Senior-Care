#!/usr/bin/env python3
"""Check site/_headers the way Cloudflare Pages reads it.

Fails on: a URL pattern used by more than one rule (a live preview applied only the
last of several "/*" rules), a comment inside a rule block, a malformed line, any of
the seven security headers missing from the "/*" rule, more than 100 rules, or a line
longer than 2,000 characters.

Usage: python3 tools/check_headers.py [path/to/_headers]
"""
import sys
from pathlib import Path

REQUIRED = (
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Cross-Origin-Opener-Policy",
)


def parse(text):
    """Return (rules, problems). rules maps each URL pattern to [(op, name, value)] in file order.

    A pattern that appears again replaces the earlier rule, matching what Pages did.
    """
    rules, problems, current = {}, [], None
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if len(line) > 2000:
            problems.append(f"line {number}: longer than the 2,000-character limit")
        if not line[0].isspace():
            if line.startswith("#"):
                continue
            current = line.strip()
            if current in rules:
                problems.append(f"line {number}: URL pattern {current} is already used by an earlier rule")
                rules.pop(current)
            rules[current] = []
            continue
        entry = line.strip()
        if entry.startswith("#"):
            problems.append(f"line {number}: comment inside a rule block")
        elif current is None:
            problems.append(f"line {number}: header line before any URL pattern")
        elif entry.startswith("! "):
            rules[current].append(("detach", entry[2:].strip(), None))
        elif ":" in entry:
            name, value = entry.split(":", 1)
            rules[current].append(("set", name.strip(), value.strip()))
        else:
            problems.append(f"line {number}: expected 'Name: value' or '! Name'")
    if len(rules) > 100:
        problems.append(f"{len(rules)} rules; the limit is 100")
    return rules, problems


def main(argv):
    path = Path(argv[1] if len(argv) > 1 else "site/_headers")
    rules, problems = parse(path.read_text(encoding="utf-8"))
    site_wide = {name.lower() for op, name, _ in rules.get("/*", []) if op == "set"}
    problems += [f'"/*" rule is missing {name}' for name in REQUIRED if name.lower() not in site_wide]

    print(f"{path}: {len(rules)} rules: {', '.join(rules)}")
    for problem in problems:
        print(f"  FAIL {problem}")
    print("Headers check passed." if not problems else f"Headers check failed: {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
