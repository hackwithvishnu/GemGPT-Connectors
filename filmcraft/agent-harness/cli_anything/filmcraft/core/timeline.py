"""Placing clips, titles, transitions and effects on the active sequence."""
from typing import Optional

from cli_anything.filmcraft.utils.filmcraft_backend import Client, seconds_to_ticks, to_id


def place(c: Client, item: str, track: str = "V1", audio_track: Optional[str] = None,
          seconds: float = 0.0, insert: bool = False, source_in: Optional[float] = None,
          duration: Optional[float] = None) -> dict:
    """Put a project item on the timeline at `seconds`. Returns {"clips": [video id, audio id]}."""
    if seconds < 0:
        raise ValueError("Start time cannot be negative.")
    params = {"item": to_id(item), "track": to_id(track), "seconds": seconds, "insert": insert}
    if audio_track:
        params["audioTrack"] = to_id(audio_track)
    if source_in is not None:
        params["sourceIn"] = seconds_to_ticks(source_in)
    if duration is not None:
        if duration <= 0:
            raise ValueError("Duration must be positive.")
        params["duration"] = seconds_to_ticks(duration)
    return c.execute("timeline.place", **params)


def add_title(c: Client, text: str, seconds: float = 5.0, size: int = 100, font: Optional[str] = None,
              start: Optional[float] = None, track: Optional[int] = None, position: Optional[list] = None,
              color: Optional[str] = None) -> dict:
    """Add a text title, centred in the frame unless `position` [x, y] (pixels) is given.
    Returns {"clip": id, "layer": 0}."""
    if not text.strip():
        raise ValueError("The title needs some text.")
    params = {"text": text, "seconds": seconds, "size": size}
    if font:
        params["font"] = font
    if start is not None:
        params["time"] = seconds_to_ticks(start)
    if track is not None:
        params["track"] = track
    made = c.execute("graphics.newText", **params)
    props = {"align": "center"}
    if position is not None:
        props["position"] = position
    else:
        settings = (c.execute("sequence.inspect") or {}).get("settings", {})
        if settings.get("width") and settings.get("height"):
            props["position"] = [settings["width"] / 2, settings["height"] / 2]
    if color:
        props["fill_color"] = color
    c.execute("graphics.set", clip=made["clip"], layer=made.get("layer", 0), props=props)
    return made


def transition(c: Client, clip: str, effect: str = "cross_dissolve", frames: int = 12, edge: str = "out") -> dict:
    """Put a video transition on the cut after (`out`) or before (`in`) a clip."""
    if edge not in ("in", "out"):
        raise ValueError("edge must be `in` or `out`.")
    return c.execute("sequence.applyVideoTransition", clip=to_id(clip), effect=effect, frames=frames, edge=edge)


def apply_effect(c: Client, clips: list, effect: str) -> dict:
    if not clips:
        raise ValueError("Give at least one clip id.")
    return c.execute("effects.apply", clips=[to_id(x) for x in clips], effect=effect)


def set_effect_param(c: Client, clip: str, effect: str, param: str, value) -> dict:
    return c.execute("effects.setParam", clip=to_id(clip), effect=effect, param=param, value=value)


def remove_clips(c: Client, clips: list) -> dict:
    """Delete clips. Linked audio/video partners go too unless linked selection is off."""
    if not clips:
        raise ValueError("Give at least one clip id.")
    return c.execute("edit.clear", clips=[to_id(x) for x in clips])


def undo(c: Client) -> dict:
    return c.execute("edit.undo")
