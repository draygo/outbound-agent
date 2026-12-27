#!/usr/bin/env python3
"""Rules for a first-touch draft. Usage: python3 checks.py runs/<slug>/email.md

email.md format:
  Subject: <subject line>
  Hook-source: <url that must be one of the sources in research.json>
  <blank line>
  <body>
"""
import json, re, sys
from pathlib import Path

BANNED = ["leverage", "crucial", "showcase", "seamless", "delve", "robust",
          "elevate", "synergy", "i hope this finds you well", "thoughts?"]
MAX_WORDS = 90


def parse_email(text):
    head, _, body = text.partition("\n\n")
    fields = {}
    for line in head.splitlines():
        k, _, v = line.partition(":")
        fields[k.strip().lower()] = v.strip()
    return fields.get("subject", ""), fields.get("hook-source", ""), body.strip()


def check(email_path):
    """Return a list of problems. Empty list means the draft passes."""
    email_path = Path(email_path)
    text = email_path.read_text()
    subject, hook, body = parse_email(text)
    problems = []
    if not subject:
        problems.append("missing Subject line")
    n = len(body.split())
    if n > MAX_WORDS:
        problems.append(f"body is {n} words, limit is {MAX_WORDS}")
    if "\u2014" in text or "\u2013" in text:
        problems.append("contains an em or en dash")
    low = text.lower()
    for w in BANNED:
        if w in low:
            problems.append(f"banned phrase: {w}")
    if body.count("?") != 1:
        problems.append(f"body needs exactly one question mark, found {body.count('?')}")
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        problems.append("contains an email address (never guess addresses)")
    research = email_path.parent / "research.json"
    if not research.exists():
        problems.append("research.json not found next to email.md")
        return problems
    facts = json.loads(research.read_text()).get("facts", [])
    match = [f for f in facts if f.get("source_url") == hook]
    if not hook or not match:
        problems.append("Hook-source is not a source URL in research.json")
    else:
        phrase = match[0].get("hook_text", "")
        if not phrase or phrase.lower() not in body.lower():
            problems.append(f"body does not contain the hook text: {phrase!r}")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    probs = check(sys.argv[1])
    if probs:
        print("FAIL")
        for p in probs:
            print(" -", p)
        sys.exit(1)
    print("PASS")
