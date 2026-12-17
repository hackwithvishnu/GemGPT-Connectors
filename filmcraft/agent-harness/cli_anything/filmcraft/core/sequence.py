"""Sequences (timelines)."""
from typing import Optional

from cli_anything.filmcraft.utils.filmcraft_backend import Client, to_id


def new(c: Client, name: str, width: int = 1920, height: int = 1080, fps: float = 30.0,
        video_tracks: int = 3, audio_tracks: int = 3) -> dict:
    """Create a sequence; it becomes the active one."""
    if not name.strip():
        raise ValueError("A sequence needs a name.")
    if width < 16 or height < 16 or fps <= 0:
        raise ValueError("Width, height and fps must be positive.")
    return c.execute("file.newSequence", name=name, width=width, height=height, fps=fps,
                     video=video_tracks, audio=audio_tracks)


def inspect(c: Client, item: Optional[str] = None) -> dict:
    """Tracks, clips (ids, start, duration, effects) and transitions of a sequence."""
    return c.execute("sequence.inspect", **({"item": to_id(item)} if item else {}))
