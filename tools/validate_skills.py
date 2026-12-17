#!/usr/bin/env python3
"""Checks skills.json with the same rules GemGPT applies when it reads it."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
FILE = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$")
ICON = re.compile(r"^[a-z0-9-]{1,40}$")


def problems(data):
    out = []
    items = data.get("skills") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return ["top level must be an object with a `skills` list"]
    seen = set()
    for i, s in enumerate(items):
        tag = f"skills[{i}] ({s.get('name') if isinstance(s, dict) else '?'})"
        if not isinstance(s, dict):
            out.append(f"{tag}: must be an object")
            continue
        for k in ("name", "title", "description"):
            if not isinstance(s.get(k), str) or not s[k].strip():
                out.append(f"{tag}: `{k}` is missing")
        name = s.get("name", "")
        if isinstance(name, str):
            if not NAME.match(name):
                out.append(f"{tag}: bad name")
            if name in seen:
                out.append(f"{tag}: duplicate name")
            seen.add(name)
        if s.get("icon") is not None and not (isinstance(s["icon"], str) and ICON.match(s["icon"])):
            out.append(f"{tag}: bad icon")
        files = s.get("files")
        if not isinstance(files, list) or "SKILL.md" not in files or len(files) > 30:
            out.append(f"{tag}: `files` must list SKILL.md (max 30 files)")
            continue
        for f in files:
            if not isinstance(f, str) or ".." in f or not FILE.match(f):
                out.append(f"{tag}: bad file path {f!r}")
            elif not (ROOT / "skills" / str(name) / f).is_file():
                out.append(f"{tag}: file skills/{name}/{f} does not exist")
        md = ROOT / "skills" / str(name) / "SKILL.md"
        if md.is_file() and not md.read_text(encoding="utf-8").lstrip().startswith("---"):
            out.append(f"{tag}: SKILL.md needs a --- frontmatter block")
    return out


if __name__ == "__main__":
    path = ROOT / "skills.json"
    try:
        found = problems(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        found = [f"cannot read {path}: {e}"]
    for p in found:
        print("ERROR", p)
    print("OK" if not found else f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
