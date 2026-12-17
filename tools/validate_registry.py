#!/usr/bin/env python3
"""Checks registry.json with the same rules GemGPT applies when it reads it."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "git+https://github.com/hackwithvishnu/gemgpt-connectors.git#subdirectory="
NAME = re.compile(r"^[a-z0-9_-]{1,40}$")
ENTRY = re.compile(r"^cli-anything-[A-Za-z0-9._-]{1,50}$")
SUBDIR = re.compile(r"^[A-Za-z0-9_./-]+$")
REQUIRED = ("name", "display_name", "description", "install_cmd", "entry_point")


def problems(data):
    out = []
    clis = data.get("clis") if isinstance(data, dict) else None
    if not isinstance(clis, list):
        return ["top level must be an object with a `clis` list"]
    seen = set()
    for i, c in enumerate(clis):
        tag = f"clis[{i}] ({c.get('name') if isinstance(c, dict) else '?'})"
        if not isinstance(c, dict):
            out.append(f"{tag}: must be an object")
            continue
        for k in REQUIRED:
            if not isinstance(c.get(k), str) or not c[k].strip():
                out.append(f"{tag}: `{k}` is missing")
        name, entry, cmd = c.get("name", ""), c.get("entry_point", ""), c.get("install_cmd", "")
        if isinstance(name, str):
            if not NAME.match(name):
                out.append(f"{tag}: name must be lowercase letters, digits, - or _ (max 40)")
            if name in seen:
                out.append(f"{tag}: duplicate name")
            seen.add(name)
        if isinstance(entry, str) and not ENTRY.match(entry):
            out.append(f"{tag}: entry_point must be cli-anything-<name>")
        parts = cmd.split() if isinstance(cmd, str) else []
        if len(parts) != 3 or parts[:2] != ["pip", "install"] or not parts[2].startswith(PREFIX):
            out.append(f"{tag}: install_cmd must be `pip install {PREFIX}<name>/agent-harness`")
        else:
            sub = parts[2][len(PREFIX):]
            if ".." in sub or not SUBDIR.match(sub):
                out.append(f"{tag}: bad subdirectory in install_cmd")
            elif not (ROOT / sub).is_dir() and "--no-dirs" not in sys.argv:
                out.append(f"{tag}: folder `{sub}` does not exist in this repository")
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = Path(args[0]) if args else ROOT / "registry.json"
    try:
        found = problems(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        found = [f"cannot read {path}: {e}"]
    for p in found:
        print("ERROR", p)
    print("OK" if not found else f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
