---
name: "cli-anything-filmcraft"
description: "Edit video in the running FilmCraft app: new project and sequence, import clips, place them on the timeline, add titles and transitions, and export an MP4 with FilmCraft's own encoder."
---

# cli-anything-filmcraft

Controls the **FilmCraft** desktop video editor through its localhost control channel. FilmCraft keeps the project,
so every change shows live in the app and can be undone with Cmd+Z. Videos are rendered by FilmCraft itself.

## Installation

```bash
pip install git+https://github.com/hackwithvishnu/gemgpt-connectors.git#subdirectory=filmcraft/agent-harness
```

**Prerequisites:** Python 3.10+, the FilmCraft desktop app (macOS: `/Applications/FilmCraft.app`; set `FILMCRAFT_APP`
if it is elsewhere). Windows paths are searched but untested.

## Start here

```bash
cli-anything-filmcraft --json app start      # opens FilmCraft with its control channel (never closes a running one)
cli-anything-filmcraft --json app status     # {"connected": true, "project": ..., "unsaved_changes": ..., "active_sequence": ...}
```
`--json` goes BEFORE the sub-command. If FilmCraft is already open without the channel, `app start` says so;
ask the user to save and quit FilmCraft first. Do not try to close it.

## Command Groups

### App

Start FilmCraft and check the connection.

| Command | Description |
|---------|-------------|
| `start` | Open FilmCraft with its control channel (never closes a running FilmCraft). |
| `show` | Bring the FilmCraft window to the front (needed before `frame capture`). |
| `status` | Is FilmCraft reachable, and which sequence is active. |

### Engine

Reach any of FilmCraft's ~750 engine commands.

| Command | Description |
|---------|-------------|
| `find` | List engine commands (id, label, parameters) matching a keyword. |
| `run` | Run one engine command, e.g. `engine run playhead.set --params '{"seconds":2}'`. |

### Project

Project: bins, media import, save.

| Command | Description |
|---------|-------------|
| `inspect` | Bins and items with their ids. |
| `new` | Create a new empty project and make it active (refuses if the active one is unsaved). |
| `close` | Close the active project (asks for --force if it has unsaved changes). |
| `import` | Import media files; prints the new item ids. |
| `save` | Save the project. |

### Sequence

Sequences (timelines).

| Command | Description |
|---------|-------------|
| `new` | Create a sequence and make it active (vertical Shorts: --width 1080 --height 1920). |
| `inspect` | Tracks, clips (ids, start, duration, effects) and transitions. |

### Timeline

Place clips, titles, transitions and effects.

| Command | Description |
|---------|-------------|
| `place` | Place a project item on the timeline; prints the clip ids. |
| `title` | Add a text title (centred unless --x and --y are given); prints the clip id. |
| `transition` | Put a transition on the cut after (out) or before (in) a clip. |
| `effect` | Apply an effect to clips. |
| `set` | Set an effect parameter, e.g. --effect lumetri --param saturation --value 110. |
| `remove` | Delete clips (their linked audio/video partners go too). |
| `undo` | Undo the last edit in FilmCraft. |

### Export

Render videos with FilmCraft's encoder.

| Command | Description |
|---------|-------------|
| `presets` | List export presets. |
| `render` | Render the sequence to PATH and wait until it is finished. |

### Frame

Look at the result.

| Command | Description |
|---------|-------------|
| `capture` | Save a PNG of the Program monitor at SECONDS (window must be visible). |

## A complete workflow (vertical Reel, 4 seconds)

```bash
cli-anything-filmcraft --json project new "Reel"                         # refuses if the active project is unsaved
cli-anything-filmcraft --json sequence new "Reel" --width 1080 --height 1920 --fps 30
cli-anything-filmcraft --json project import /abs/a.mp4 /abs/b.mp4       # -> {"items": [1, 2]}
cli-anything-filmcraft --json timeline place 1 --track V1 --at 0 --duration 2 --audio-track A1   # -> {"clips": [14, 15]}
cli-anything-filmcraft --json timeline place 2 --track V1 --at 2 --duration 2 --audio-track A1
cli-anything-filmcraft --json timeline title "Hello" --seconds 2 --at 0 --size 110 --color "#ffcc00"   # centred, on V2
cli-anything-filmcraft --json timeline transition 14 --effect cross_dissolve --frames 12   # clip id from `place`
cli-anything-filmcraft --json project save --as /abs/Reel.fcproj
cli-anything-filmcraft --json export render /abs/reel.mp4 --preset "Social Vertical 1080×1920" --overwrite
cli-anything-filmcraft --json frame capture 1.0 /abs/look.png            # needs `app show` first
```

Look up other presets with `export presets --query youtube`. Any of FilmCraft's ~750 commands:
`engine find <keyword>` shows ids and parameters, `engine run <id> --params '{"seconds": 2}'` runs one.

## For AI Agents

1. Always use `--json`, before the sub-command. Exit code 0 = success; on failure stdout is `{"error": ..., "type": ...}` and the exit code is 1.
2. Ids (items, clips) are numbers printed by `project import`, `timeline place`, `timeline title`, `sequence inspect`. Use those, never guess.
3. Use absolute paths for every file. `export render` waits until the file is finished.
4. Check the result: `sequence inspect` shows tracks, clips and transitions; `frame capture` shows a frame.
5. Never discard work: `project new` and `project close` refuse when there are unsaved changes unless `--force` is given. Only use `--force` on a project you created.
6. `timeline remove` also removes a clip's linked audio or video partner.

## Version

1.0.0
