"""Export through FilmCraft's own encoder (the real app renders the file)."""
import os
from typing import Optional

from cli_anything.filmcraft.utils.filmcraft_backend import Client, to_id

EXPORT_TIMEOUT = 3600.0


def presets(c: Client, query: Optional[str] = None) -> object:
    return c.execute("export.presets.list", **({"query": query} if query else {}))


def render(c: Client, path: str, preset: str, sequence: Optional[str] = None, overwrite: bool = False) -> dict:
    """Render a sequence to `path` with a preset and wait until it is done."""
    ap = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(os.path.dirname(ap)):
        raise FileNotFoundError(f"Folder does not exist: {os.path.dirname(ap)}")
    if os.path.exists(ap) and not overwrite:
        raise FileExistsError(f"{ap} already exists. Use --overwrite.")
    params = {"preset": preset, "path": ap, "start": True, "wait": True}
    if sequence:
        params["sequences"] = [to_id(sequence)]
    result = c.execute("export.queue.add", _timeout=EXPORT_TIMEOUT, **params)
    size = os.path.getsize(ap) if os.path.exists(ap) else 0
    return {"output": ap, "file_size": size, "preset": preset, "result": result}
