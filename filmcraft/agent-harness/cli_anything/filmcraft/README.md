# cli-anything-filmcraft

A command-line interface for **FilmCraft**, the desktop video editor. It controls the *running* FilmCraft app
through the app's own localhost control channel, so every edit shows live in FilmCraft, can be undone with
Cmd+Z, and videos are rendered by FilmCraft's own encoder. It is built with the
[CLI-Anything](https://github.com/HKUDS/CLI-Anything) method and works with GemGPT.

## Requirements
- The FilmCraft desktop app (macOS: `/Applications/FilmCraft.app`). Set `FILMCRAFT_APP` if it lives elsewhere.
  Windows paths (`%ProgramFiles%\FilmCraft\FilmCraft.exe`) are searched but not tested.
- Python 3.10+.

## Install
```bash
pip install git+https://github.com/hackwithvishnu/gemgpt-connectors.git#subdirectory=filmcraft/agent-harness
# or, from a checkout: cd filmcraft/agent-harness && pip install -e .
```

## Use
```bash
cli-anything-filmcraft app start                 # opens FilmCraft with its control channel
cli-anything-filmcraft --json app status
cli-anything-filmcraft --json sequence new "Reel" --width 1080 --height 1920 --fps 30
cli-anything-filmcraft --json project import ~/clips/a.mp4 ~/clips/b.mp4     # -> item ids
cli-anything-filmcraft --json timeline place <item-id> --track V1 --at 0 --duration 3
cli-anything-filmcraft --json timeline title "Hello" --seconds 2 --at 0
cli-anything-filmcraft --json timeline transition <clip-id> --effect cross_dissolve --frames 12
cli-anything-filmcraft --json export render ~/out/reel.mp4 --preset "Social Vertical 1080×1920"
cli-anything-filmcraft --json engine find transition      # any of FilmCraft's ~750 commands
cli-anything-filmcraft                                     # interactive REPL
```
`--json` goes before the sub-command. Errors are returned as `{"error": ..., "type": ...}` with exit code 1.

## Notes
- `app start` never closes a running FilmCraft. If FilmCraft is open without its control channel, save and
  quit it first. The control token is kept in `$FILMCRAFT_CONTROL_TOKEN`, macOS `launchctl`, or
  `~/.cli-anything-filmcraft/token` (mode 600). Nothing is sent over the network; the channel is 127.0.0.1 only.
- State lives in FilmCraft, not in a CLI session file, so there is no auto-save step; use `project save`.

## Tests
```bash
pip install -e ".[test]"
python -m pytest cli_anything/filmcraft/tests/test_core.py -v        # no FilmCraft needed
CLI_ANYTHING_FORCE_INSTALLED=1 python -m pytest cli_anything/filmcraft/tests/test_full_e2e.py -v -s   # needs FilmCraft + ffmpeg
```
The end-to-end tests drive the real FilmCraft app and fail (do not skip) if it is missing.
