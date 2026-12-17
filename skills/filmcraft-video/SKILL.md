---
name: filmcraft-video
description: How to build and export a video in FilmCraft through the FilmCraft connector (import clips, place them, add titles and transitions, export an MP4).
---

# Making a video in FilmCraft

Needs the **FilmCraft** connector connected in Settings → Software connections, and the FilmCraft app installed.
Use the connector's `cli_run` tool. Give it the arguments you would type after `cli-anything-filmcraft` (do not add `--json`, the connector adds it). Use `cli_help` when unsure.

## Steps

1. `app start`, then `app status`. If FilmCraft is already open without its control channel, ask the user to save and quit it. Never try to close it.
2. `project new "Name"`. It refuses when the open project has unsaved changes. Do not use `--force` on the user's own project.
3. `sequence new "Name" --width 1080 --height 1920 --fps 30` for a vertical Reel or Short. Use 1920 by 1080 for a normal video.
4. `project import /abs/a.mp4 /abs/b.mp4`. It prints item ids. Use those ids and never guess one.
5. `timeline place <item> --track V1 --at 0 --duration 2 --audio-track A1`. It prints clip ids.
6. `timeline title "Text" --seconds 2 --at 0 --size 110` adds a centred title on V2.
7. `timeline transition <clip> --effect cross_dissolve --frames 12` puts a transition on the cut after that clip.
8. `project save --as /abs/Name.fcproj`, then `export render /abs/out.mp4 --preset "Social Vertical 1080×1920" --overwrite`.
9. Check the result with `sequence inspect`. Tell the user the path of the MP4 and of the project.

## Rules

- Always use absolute file paths.
- `timeline remove` also removes the linked audio or video of a clip.
- `timeline undo` undoes the last edit. Every edit shows live in the FilmCraft window.
- Anything else FilmCraft can do: `engine find <keyword>` lists commands, `engine run <id> --params '{...}'` runs one.
