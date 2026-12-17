# Adding a connector

1. **Build it** in Claude Code with the CLI-Anything plugin, from the software's source or documentation:
   `/cli-anything <path-or-repo-of-the-software>` (then `/cli-anything:validate` and `/cli-anything:refine` as needed).
   Put the result in `<name>/agent-harness/`. It must install with `pip install .` and create the command
   `cli-anything-<name>`, which must accept `--json` before the sub-command.
2. **Test it for real** against the installed software, on macOS and on Windows. Tests must fail, not skip,
   when the software is missing.
3. **Register it** in `registry.json`:
   ```json
   {
     "name": "figma",
     "display_name": "Figma",
     "description": "One line: what the model can do with it.",
     "requires": "Figma desktop app installed",
     "homepage": "https://www.figma.com",
     "install_cmd": "pip install git+https://github.com/hackwithvishnu/gemgpt-connectors.git#subdirectory=figma/agent-harness",
     "entry_point": "cli-anything-figma",
     "category": "design"
   }
   ```
4. `python3 tools/validate_registry.py`, commit, push. Laptops pick it up with **Check for new connectors**.

A connector with the same `name` as one in GemGPT's built-in list replaces it.
Never put secrets, company data or customer files in a connector.

## Adding a skill

1. Make a folder `skills/<name>/` with a `SKILL.md` that starts with a `---` block holding `name:` and `description:`.
2. Add an entry to `skills.json` (`name`, `title`, `description`, `category`, optional `icon`, and `files`, which must list `SKILL.md`).
3. Run `python3 tools/validate_skills.py`, then push. Staff press "Check for new skills" in GemGPT to see it.
