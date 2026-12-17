# FilmCraft: harness SOP (analysis and design notes)

Written following CLI-Anything's HARNESS.md. FilmCraft is a closed desktop video editor installed on this machine
(`/Applications/FilmCraft.app`); no source was available, so the backend analysis was done on the running app.

## Phase 1: backend analysis
- **Backend engine**: the app exposes a localhost JSON-lines control channel (`--control <port>`, default 9876,
  127.0.0.1 only) with a per-launch token. Method `engine.commands` lists every engine command with its parameter
  schema (~750: graphics 83, timeline 58, file 57, clip 57, sequence 51, project 40, edit 39, markers 33,
  captions 23, mixer 20, export 19, effects 16, ...). Method `engine.execute {command, params}` runs one.
  `ui.screenshot {path, panel}` captures a panel.
- **GUI action to command**: every menu item, button and slider is an engine command; all edits are undoable.
- **Data model**: a `.fcproj` project file, written by `file.save`/`file.saveAs`. The app owns it; the CLI never
  edits it directly.
- **Existing CLI tools**: none. ffmpeg/ffprobe are used only by the tests to verify exports.
- **Timebase**: 254,016,000,000 ticks per second; most commands also take `seconds`, `frame` or `timecode`.

## Phase 2: design
- **Model**: subcommand CLI plus REPL (default without arguments). State lives in FilmCraft (and its undo stack),
  not in a CLI session file, so there is no auto-save step and no `--dry-run`; `project save` is explicit.
- **Command groups**: `app` (start/show/status), `engine` (find/run: all ~750 commands), `project`
  (new/close/inspect/import/save), `sequence` (new/inspect), `timeline` (place/title/transition/effect/set/remove/undo),
  `export` (presets/render), `frame` (capture), `repl`.
- **Output**: `--json` on every command; errors `{"error","type"}` with exit code 1.
- **Safety rules**: never quit or kill FilmCraft; `project new`/`close` refuse over unsaved changes; `close --expect NAME`
  closes only the named project; the token never appears in output; the channel is local only.

## Rendering gap
None: FilmCraft renders with its own encoder (`export.queue.add start+wait`). Nothing is translated to ffmpeg.

## Known limits
- macOS tested. Windows launch paths are searched, not tested.
- `frame capture` needs the FilmCraft window visible (`app show`).
- Single-project behaviour: FilmCraft may replace the active project when a new one is created (hence the guard).
