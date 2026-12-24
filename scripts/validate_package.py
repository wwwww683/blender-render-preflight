#!/usr/bin/env python3
"""Validate the repository structure without third-party dependencies."""
from pathlib import Path
import re
import sys

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
required = ["SKILL.md", "README.md", "prompt.txt", "LICENSE", "CONTRIBUTING.md", "CHANGELOG.md"]
errors = []
for name in required:
    path = ROOT / name
    if not path.is_file() or path.stat().st_size == 0:
        errors.append(f"missing or empty file: {name}")

skill = ROOT / "SKILL.md"
if skill.is_file():
    text = skill.read_text(encoding="utf-8")
    if not re.search(r"\A---\s*\nname:\s*[a-z0-9-]+\s*\n", text):
        errors.append("SKILL.md frontmatter name is invalid")
    if not re.search(r"\ndescription:\s*.+\n---\s*\n", text):
        errors.append("SKILL.md frontmatter description is missing")
    if "TODO" in text or "<REPLACE" in text:
        errors.append("SKILL.md contains an unfinished placeholder")

if errors:
    for error in errors:
        print(f"ERROR {error}")
    raise SystemExit(1)
print(f"valid package {ROOT}")
