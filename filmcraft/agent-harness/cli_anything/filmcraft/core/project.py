"""Project and media-bin operations."""
import os
from typing import Optional

from cli_anything.filmcraft.utils.filmcraft_backend import Client, FilmCraftError, to_id


def inspect(c: Client) -> dict:
    """Bins and items (ids, durations) of the open project."""
    return c.execute("project.inspect")


def import_media(c: Client, paths: list, bin_id: Optional[str] = None) -> dict:
    """Import files; returns {"items": [ids]}."""
    if not paths:
        raise ValueError("Give at least one file to import.")
    absolute = []
    for p in paths:
        ap = os.path.abspath(os.path.expanduser(p))
        if not os.path.isfile(ap):
            raise FileNotFoundError(f"File not found: {p}")
        absolute.append(ap)
    params = {"paths": absolute}
    if bin_id:
        params["bin"] = to_id(bin_id)
    return c.execute("file.import", **params)


def save(c: Client, path: Optional[str] = None) -> dict:
    """Save the project; with a path it is `save as` (parent folder must exist)."""
    if path:
        ap = os.path.abspath(os.path.expanduser(path))
        if not os.path.isdir(os.path.dirname(ap)):
            raise FileNotFoundError(f"Folder does not exist: {os.path.dirname(ap)}")
        r = c.execute("file.saveAs", path=ap)
        return {"saved": ap, "result": r}
    r = c.execute("file.save")
    return {"saved": "current project file", "result": r}


def new(c: Client, name: str, force: bool = False) -> dict:
    """Create a new, empty project and make it active.

    FilmCraft may replace the active project when a new one is made, so this refuses while the
    active project has unsaved changes (save it first, or pass `force`)."""
    if not name.strip():
        raise ValueError("A project needs a name.")
    info = c.execute("project.inspect") or {}
    if info.get("dirty") and not force:
        raise FilmCraftError(
            f"The active project `{info.get('name')}` has unsaved changes. "
            "Save it first (`project save`), or use --force to discard them."
        )
    return c.execute("file.newProject", name=name)


def close(c: Client, expect_name: Optional[str] = None, force: bool = False) -> dict:
    """Close the active project. With `expect_name` it refuses to close any other project."""
    info = c.execute("project.inspect") or {}
    if expect_name is not None and info.get("name") != expect_name:
        raise FilmCraftError(f"The active project is `{info.get('name')}`, not `{expect_name}`; nothing was closed.")
    if info.get("dirty") and not force:
        raise FilmCraftError("The project has unsaved changes. Save it first, or use --force to discard them.")
    c.execute("file.closeProject", force=force)
    return {"closed": info.get("name")}
