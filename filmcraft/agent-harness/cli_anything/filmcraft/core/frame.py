"""Frame capture: what the Program monitor shows at a given time (rendered by FilmCraft)."""
import os
import time

from cli_anything.filmcraft.utils.filmcraft_backend import Client, FilmCraftError


def capture(c: Client, seconds: float, path: str) -> dict:
    ap = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(os.path.dirname(ap)):
        raise FileNotFoundError(f"Folder does not exist: {os.path.dirname(ap)}")
    c.execute("playhead.set", seconds=seconds)
    time.sleep(0.8)
    try:
        c.call("ui.screenshot", path=ap, panel="Program")
    except FilmCraftError as e:
        raise FilmCraftError(f"{e}. The FilmCraft window must be visible (not minimised or asleep).")
    return {"output": ap, "seconds": seconds, "file_size": os.path.getsize(ap) if os.path.exists(ap) else 0}
