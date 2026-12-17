# GemGPT connectors

Connectors that let GemGPT (our local, offline desktop assistant) drive desktop software.
Each connector is a small Python command-line program, `cli-anything-<name>`, built with the
[CLI-Anything](https://github.com/HKUDS/CLI-Anything) method (Apache-2.0). GemGPT installs it into its own
private environment and gives the chat model two tools: `cli_help` and `cli_run`.

This repository holds **connector code and a list only**. No company files, keys or settings belong here.

## How it reaches the laptops
1. Staff press **Request a connector** in GemGPT and send the note it copies.
2. A connector is built (see `ADDING.md`) and added here, with an entry in `registry.json`.
3. On each laptop, **Settings > Software connections > Check for new connectors** downloads `registry.json`.
4. **Install & connect** installs the connector from this repository (needs internet and `git` once).

## Layout
```
registry.json              the list GemGPT downloads
<name>/agent-harness/      one connector (setup.py, cli_anything/<name>/..., tests)
tools/validate_registry.py checks registry.json with the same rules GemGPT applies
```

## Rules GemGPT enforces (an entry that breaks them is ignored)
- `name`: lowercase letters, digits, `-` and `_`, up to 40 characters.
- `entry_point`: `cli-anything-<name>`.
- `install_cmd`: exactly `pip install git+https://github.com/hackwithvishnu/gemgpt-connectors.git#subdirectory=<name>/agent-harness`.

Run `python3 tools/validate_registry.py` before every push. CI runs it too.

## Licence
Apache-2.0, as CLI-Anything. See `LICENSE`.
