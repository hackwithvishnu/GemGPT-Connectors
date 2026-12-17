#!/usr/bin/env python3
"""FilmCraft CLI: edit video in the running FilmCraft app from the command line.

Run without a subcommand to enter the interactive REPL.
"""
import json
import shlex
import sys
from typing import Optional

import click

from cli_anything.filmcraft.core import export as export_mod
from cli_anything.filmcraft.core import frame as frame_mod
from cli_anything.filmcraft.core import project as project_mod
from cli_anything.filmcraft.core import sequence as sequence_mod
from cli_anything.filmcraft.core import timeline as timeline_mod
from cli_anything.filmcraft.core.session import Session
from cli_anything.filmcraft.utils import filmcraft_backend as backend
from cli_anything.filmcraft.utils.filmcraft_backend import FilmCraftError

_session: Optional[Session] = None
_json_output = False
_repl_mode = False
_port: Optional[int] = None


def get_session() -> Session:
    global _session
    if _session is None or (_port and _session.client.port != _port):
        _session = Session(port=_port)
    return _session


def output(data, message: str = ""):
    if _json_output:
        click.echo(json.dumps(data, indent=2, default=str, ensure_ascii=False))
        return
    if message:
        click.echo(message)
    if isinstance(data, (dict, list)):
        click.echo(json.dumps(data, indent=2, default=str, ensure_ascii=False))
    elif data is not None:
        click.echo(str(data))


def handle_error(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except (FilmCraftError, FileNotFoundError, FileExistsError, ValueError, json.JSONDecodeError) as e:
            kind = type(e).__name__
            if _json_output:
                click.echo(json.dumps({"error": str(e), "type": kind}, ensure_ascii=False))
            else:
                click.echo(f"Error: {e}", err=True)
            if not _repl_mode:
                sys.exit(1)

    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


def _client():
    return get_session().client


def _json_arg(text: str, what: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"{what} must be valid JSON: {e}")


@click.group(invoke_without_command=True)
@click.option("--json", "use_json", is_flag=True, help="Output as JSON")
@click.option("--port", type=int, default=None, help="FilmCraft control port (default 9876)")
@click.pass_context
def cli(ctx, use_json, port):
    """FilmCraft CLI: control the FilmCraft video editor (cuts, titles, transitions, export).

    FilmCraft keeps the project; every change is undoable in the app. Run `app start` first.
    Run without a subcommand to enter interactive REPL mode.
    """
    global _json_output, _port
    _json_output = use_json
    _port = port
    if ctx.invoked_subcommand is None:
        ctx.invoke(repl)


# -- app ---------------------------------------------------------------------
@cli.group()
def app():
    """Start FilmCraft and check the connection."""


@app.command("start")
@handle_error
def app_start():
    """Open FilmCraft with its control channel (never closes a running FilmCraft)."""
    output(backend.start_app())


@app.command("show")
@handle_error
def app_show():
    """Bring the FilmCraft window to the front (needed before `frame capture`)."""
    output(backend.show_app())


@app.command("status")
@handle_error
def app_status():
    """Is FilmCraft reachable, and which sequence is active."""
    port = _port or backend.control_port()
    if not backend.is_open(port):
        output({"connected": False, "port": port, "hint": "Run: cli-anything-filmcraft app start"})
        return
    info = project_mod.inspect(_client()) or {}
    seq_name = None
    if info.get("activeSequence") is not None:
        try:
            seq_name = (sequence_mod.inspect(_client()) or {}).get("name")
        except FilmCraftError:
            seq_name = None
    output({"connected": True, "port": port, "project": info.get("name"),
            "unsaved_changes": bool(info.get("dirty")), "active_sequence": seq_name})


# -- engine (every FilmCraft command) -----------------------------------------
@cli.group()
def engine():
    """Reach any of FilmCraft's ~750 engine commands."""


@engine.command("find")
@click.argument("keyword", required=False)
@handle_error
def engine_find(keyword):
    """List engine commands (id, label, parameters) matching a keyword."""
    rows = _client().commands(keyword)
    output([{"id": r["id"], "label": r.get("label"), "params": r.get("params"), "enabled": r.get("enabled")} for r in rows])


@engine.command("run")
@click.argument("command")
@click.option("--params", "params_json", default="{}", help='Parameters as JSON, e.g. \'{"seconds": 2}\'')
@handle_error
def engine_run(command, params_json):
    """Run one engine command, e.g. `engine run playhead.set --params '{"seconds":2}'`."""
    params = _json_arg(params_json, "--params")
    if not isinstance(params, dict):
        raise ValueError("--params must be a JSON object.")
    output(_client().execute(command, **params))


# -- project -----------------------------------------------------------------
@cli.group()
def project():
    """Project: bins, media import, save."""


@project.command("inspect")
@handle_error
def project_inspect():
    """Bins and items with their ids."""
    output(project_mod.inspect(_client()))


@project.command("new")
@click.argument("name")
@click.option("--force", is_flag=True, help="Even if the active project has unsaved changes")
@handle_error
def project_new(name, force):
    """Create a new empty project and make it active (refuses if the active one is unsaved)."""
    output(project_mod.new(_client(), name, force))


@project.command("close")
@click.option("--expect", "expect_name", default=None, help="Only close if the active project has this name")
@click.option("--force", is_flag=True, help="Discard unsaved changes")
@handle_error
def project_close(expect_name, force):
    """Close the active project (asks for --force if it has unsaved changes)."""
    output(project_mod.close(_client(), expect_name, force))


@project.command("import")
@click.argument("paths", nargs=-1, required=True)
@click.option("--bin", "bin_id", default=None, help="Bin id to import into")
@handle_error
def project_import(paths, bin_id):
    """Import media files; prints the new item ids."""
    output(project_mod.import_media(_client(), list(paths), bin_id))


@project.command("save")
@click.option("--as", "path", default=None, help="Save as this .fcproj path")
@handle_error
def project_save(path):
    """Save the project."""
    output(project_mod.save(_client(), path))


# -- sequence ----------------------------------------------------------------
@cli.group()
def sequence():
    """Sequences (timelines)."""


@sequence.command("new")
@click.argument("name")
@click.option("--width", type=int, default=1920, show_default=True)
@click.option("--height", type=int, default=1080, show_default=True)
@click.option("--fps", type=float, default=30.0, show_default=True)
@click.option("--video-tracks", type=int, default=3, show_default=True)
@click.option("--audio-tracks", type=int, default=3, show_default=True)
@handle_error
def sequence_new(name, width, height, fps, video_tracks, audio_tracks):
    """Create a sequence and make it active (vertical Shorts: --width 1080 --height 1920)."""
    output(sequence_mod.new(_client(), name, width, height, fps, video_tracks, audio_tracks))


@sequence.command("inspect")
@click.option("--item", default=None, help="Sequence item id (default: active)")
@handle_error
def sequence_inspect(item):
    """Tracks, clips (ids, start, duration, effects) and transitions."""
    output(sequence_mod.inspect(_client(), item))


# -- timeline ----------------------------------------------------------------
@cli.group()
def timeline():
    """Place clips, titles, transitions and effects."""


@timeline.command("place")
@click.argument("item")
@click.option("--track", default="V1", show_default=True, help='Video track, e.g. V1; "A1" places sound only')
@click.option("--audio-track", default=None, help="Audio track for the clip's sound, e.g. A2")
@click.option("--at", "seconds", type=float, default=0.0, show_default=True, help="Start time in seconds")
@click.option("--source-in", type=float, default=None, help="Start inside the source (seconds)")
@click.option("--duration", type=float, default=None, help="Length in seconds")
@click.option("--insert", is_flag=True, help="Insert (ripple) instead of overwrite")
@handle_error
def timeline_place(item, track, audio_track, seconds, source_in, duration, insert):
    """Place a project item on the timeline; prints the clip ids."""
    output(timeline_mod.place(_client(), item, track, audio_track, seconds, insert, source_in, duration))


@timeline.command("title")
@click.argument("text")
@click.option("--seconds", type=float, default=5.0, show_default=True, help="How long it shows")
@click.option("--at", "start", type=float, default=None, help="Start time in seconds (default: playhead)")
@click.option("--size", type=int, default=100, show_default=True)
@click.option("--font", default=None, help="Font name, e.g. 'Malayalam Sangam MN'")
@click.option("--track", type=int, default=1, show_default=True,
              help="Video track index (0-based; 1 = V2, above the footage on V1)")
@click.option("--x", type=float, default=None, help="Pixel X of the text anchor (default: centred)")
@click.option("--y", type=float, default=None, help="Pixel Y of the text anchor (default: centred)")
@click.option("--color", default=None, help="Text colour, e.g. #ffcc00")
@handle_error
def timeline_title(text, seconds, start, size, font, track, x, y, color):
    """Add a text title (centred unless --x and --y are given); prints the clip id."""
    if (x is None) != (y is None):
        raise ValueError("Give both --x and --y, or neither.")
    output(timeline_mod.add_title(_client(), text, seconds, size, font, start, track,
                                  [x, y] if x is not None else None, color))


@timeline.command("transition")
@click.argument("clip")
@click.option("--effect", default="cross_dissolve", show_default=True,
              help="cross_dissolve, flash, whip, zoom_blur, dip_to_black, push, slide, ...")
@click.option("--frames", type=int, default=12, show_default=True)
@click.option("--edge", type=click.Choice(["in", "out"]), default="out", show_default=True)
@handle_error
def timeline_transition(clip, effect, frames, edge):
    """Put a transition on the cut after (out) or before (in) a clip."""
    output(timeline_mod.transition(_client(), clip, effect, frames, edge))


@timeline.command("effect")
@click.argument("clips", nargs=-1, required=True)
@click.option("--name", "effect", required=True, help="Effect, e.g. lumetri, motion, crop, gaussian_blur")
@handle_error
def timeline_effect(clips, effect):
    """Apply an effect to clips."""
    output(timeline_mod.apply_effect(_client(), list(clips), effect))


@timeline.command("set")
@click.argument("clip")
@click.option("--effect", required=True)
@click.option("--param", required=True)
@click.option("--value", required=True, help="Number, JSON ([x,y], true) or text")
@handle_error
def timeline_set(clip, effect, param, value):
    """Set an effect parameter, e.g. --effect lumetri --param saturation --value 110."""
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = value
    output(timeline_mod.set_effect_param(_client(), clip, effect, param, parsed))


@timeline.command("remove")
@click.argument("clips", nargs=-1, required=True)
@handle_error
def timeline_remove(clips):
    """Delete clips (their linked audio/video partners go too)."""
    output(timeline_mod.remove_clips(_client(), list(clips)))


@timeline.command("undo")
@handle_error
def timeline_undo():
    """Undo the last edit in FilmCraft."""
    output(timeline_mod.undo(_client()))


# -- export ------------------------------------------------------------------
@cli.group("export")
def export_group():
    """Render videos with FilmCraft's encoder."""


@export_group.command("presets")
@click.option("--query", default=None, help="Filter, e.g. youtube or vertical")
@handle_error
def export_presets(query):
    """List export presets."""
    output(export_mod.presets(_client(), query))


@export_group.command("render")
@click.argument("path")
@click.option("--preset", required=True, help='e.g. "Social Vertical 1080×1920"')
@click.option("--sequence", default=None, help="Sequence item id (default: active)")
@click.option("--overwrite", is_flag=True)
@handle_error
def export_render(path, preset, sequence, overwrite):
    """Render the sequence to PATH and wait until it is finished."""
    output(export_mod.render(_client(), path, preset, sequence, overwrite))


# -- frame -------------------------------------------------------------------
@cli.group()
def frame():
    """Look at the result."""


@frame.command("capture")
@click.argument("seconds", type=float)
@click.argument("path")
@handle_error
def frame_capture(seconds, path):
    """Save a PNG of the Program monitor at SECONDS (window must be visible)."""
    output(frame_mod.capture(_client(), seconds, path))


# -- REPL --------------------------------------------------------------------
@cli.command()
@handle_error
def repl():
    """Start the interactive REPL."""
    from cli_anything.filmcraft.utils.repl_skin import ReplSkin

    global _repl_mode
    _repl_mode = True
    skin = ReplSkin("filmcraft", version="1.0.0")
    skin.print_banner()
    pt_session = skin.create_prompt_session()
    while True:
        try:
            line = skin.get_input(pt_session, project_name="", modified=False).strip()
            if not line:
                continue
            if line.lower() in ("quit", "exit", "q"):
                skin.print_goodbye()
                break
            if line.lower() == "help":
                skin.help({
                    "app start|show|status": "Open FilmCraft, show it, check the connection",
                    "project new|close|inspect|import|save": "Media and project",
                    "sequence new|inspect": "Sequences",
                    "timeline place|title|transition|effect|set|remove|undo": "Editing",
                    "export presets|render": "Render a video",
                    "frame capture": "Look at a frame",
                    "engine find|run": "Any FilmCraft command",
                    "quit": "Exit",
                })
                continue
            try:
                args = shlex.split(line)
            except ValueError:
                args = line.split()
            try:
                cli.main(args, standalone_mode=False)
            except SystemExit:
                pass
            except click.exceptions.UsageError as e:
                skin.error(f"Usage error: {e}")
            except Exception as e:  # keep the REPL alive
                skin.error(str(e))
        except (EOFError, KeyboardInterrupt):
            skin.print_goodbye()
            break
    _repl_mode = False


def main():
    cli()


if __name__ == "__main__":
    main()
