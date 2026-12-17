# FilmCraft harness: test plan and results

## Part 1: Test plan (written before the tests)

### Backend facts
FilmCraft is a closed desktop app (no source on this machine). Its scripting surface is a localhost JSON-lines
control channel with about 750 engine commands (`engine.execute`), protected by a token. The harness is a thin,
stateful-in-the-app client over that channel. The real app does all editing and rendering.

### Test inventory
- `test_core.py`: about 30 unit tests, no FilmCraft needed. A fake control server (a thread speaking the same
  JSON-lines protocol and checking the token) stands in for the app.
- `test_full_e2e.py`: about 8 end-to-end tests against the **real FilmCraft app** and real ffmpeg output checks.
  They fail (never skip) if FilmCraft or ffmpeg is missing.

### Unit test plan (`test_core.py`)
| Module | What is tested |
|---|---|
| `filmcraft_backend` | token order (env, file, created with mode 600); `seconds_to_ticks`; `to_id`; `find_app` errors with install help; `Client`: sends token, maps `ok:false` to `FilmCraftError`, auth failure adds the `app start` hint, refused connection gives the `app start` hint, closed connection |
| `core.project` | import refuses missing files and sends absolute paths; `save` refuses a missing folder; `close` refuses another project name and unsaved changes without `--force` |
| `core.sequence` | parameters sent for `file.newSequence`; rejects bad sizes and empty names |
| `core.timeline` | `place` converts seconds to ticks and ids to numbers; negative start and zero duration rejected; titles are centred from the sequence size; `transition` edge validation; remove/apply need ids |
| `core.export` | refuses missing folder and existing file without `--overwrite`; sends `start` and `wait` |
| CLI (`click` runner) | `--json` output is valid JSON; errors give `{"error","type"}` and exit code 1; `engine run` rejects non-object `--params`; `--help` of every group |

### E2E test plan (`test_full_e2e.py`), real FilmCraft
Workflows, each in a **new** FilmCraft project that is closed afterwards (the user's other projects are never touched):
1. **Vertical Reel**: new project, new 1080x1920 sequence, import two generated clips (testsrc2 and smptebars with
   audio), place them back to back, centred title over the first, cross-dissolve at the cut, save the project,
   export with `Social Vertical 1080x1920`. Verified with ffprobe: H.264 video 1080x1920, audio stream present,
   duration 4 s within 0.15 s, size > 100 kB; the frame with the title differs from the same frame of a render
   without it (title pixels present); frames are not black.
2. **Error paths on the real app**: unknown engine command and a bad clip id come back as clean errors.
3. **Frame capture**: `app show` then `frame capture` gives a real PNG (magic bytes) of the Program monitor.
4. **Project round trip**: saved `.fcproj` exists and re-opens (`file.open`) with the same sequence name.
5. **Subprocess tests**: all of the above run through the installed `cli-anything-filmcraft` command (no `cwd`,
   `_resolve_cli`), plus `--help`, `--json app status`.
6. **Undo**: `timeline undo` removes the last placed clip.

## Part 2: Results

### Run: 2026-12-17, macOS, real FilmCraft app (control channel on 9876), ffmpeg 8, Python 3.14
Command: `CLI_ANYTHING_FORCE_INSTALLED=1 python -m pytest cli_anything/filmcraft/tests/ -v --tb=no -s`
(the `[_resolve_cli]` line shows the installed `cli-anything-filmcraft` command was used)

```
collecting ... [_resolve_cli] Using installed command: /private/tmp/claude-501/s/012240974329/scratchpad/fcvenv/bin/cli-anything-filmcraft
test_core.py::TestHelpers::test_seconds_to_ticks PASSED
test_core.py::TestHelpers::test_to_id PASSED
test_core.py::TestHelpers::test_token_from_env_wins PASSED
test_core.py::TestHelpers::test_token_created_with_private_mode PASSED
test_core.py::TestHelpers::test_find_app_error_has_install_help PASSED
test_core.py::TestHelpers::test_find_app_uses_override PASSED
test_core.py::TestHelpers::test_bad_port_env PASSED
test_core.py::TestHelpers::test_start_refuses_to_touch_a_running_app PASSED
test_core.py::TestHelpers::test_start_when_already_open PASSED
test_core.py::TestClient::test_execute_returns_result_and_sends_token PASSED
test_core.py::TestClient::test_engine_error_becomes_filmcraft_error PASSED
test_core.py::TestClient::test_wrong_token_gives_actionable_message PASSED
test_core.py::TestClient::test_refused_connection_points_to_app_start PASSED
test_core.py::TestClient::test_commands_filter PASSED
test_core.py::TestClient::test_token_is_never_in_error_text PASSED
test_core.py::TestProject::test_import_sends_absolute_paths PASSED
test_core.py::TestProject::test_import_missing_file PASSED
test_core.py::TestProject::test_import_needs_a_file PASSED
test_core.py::TestProject::test_bin_id_is_numeric PASSED
test_core.py::TestProject::test_save_as_needs_existing_folder PASSED
test_core.py::TestProject::test_save_as_calls_saveas PASSED
test_core.py::TestProject::test_save_in_place PASSED
test_core.py::TestProject::test_new_refuses_unsaved_project PASSED
test_core.py::TestProject::test_new_force PASSED
test_core.py::TestProject::test_new_clean_project_ok PASSED
test_core.py::TestProject::test_close_refuses_other_project PASSED
test_core.py::TestProject::test_close_refuses_unsaved_without_force PASSED
test_core.py::TestProject::test_close_with_force PASSED
test_core.py::TestSequence::test_new_params PASSED
test_core.py::TestSequence::test_new_rejects_bad_input[kw0] PASSED
test_core.py::TestSequence::test_new_rejects_bad_input[kw1] PASSED
test_core.py::TestSequence::test_new_rejects_bad_input[kw2] PASSED
test_core.py::TestSequence::test_inspect_item_is_numeric PASSED
test_core.py::TestTimeline::test_place_converts_units PASSED
test_core.py::TestTimeline::test_place_validates PASSED
test_core.py::TestTimeline::test_title_is_centred_from_sequence_size PASSED
test_core.py::TestTimeline::test_title_explicit_position PASSED
test_core.py::TestTimeline::test_title_needs_text PASSED
test_core.py::TestTimeline::test_transition PASSED
test_core.py::TestTimeline::test_effect_and_remove_need_ids PASSED
test_core.py::TestTimeline::test_effect_ids_numeric PASSED
test_core.py::TestTimeline::test_set_param PASSED
test_core.py::TestExport::test_refuses_missing_folder PASSED
test_core.py::TestExport::test_refuses_existing_file PASSED
test_core.py::TestExport::test_sends_start_and_wait PASSED
test_core.py::TestCLI::test_help_for_every_group PASSED
test_core.py::TestCLI::test_json_status PASSED
test_core.py::TestCLI::test_status_with_no_sequence_is_not_an_error PASSED
test_core.py::TestCLI::test_status_when_closed PASSED
test_core.py::TestCLI::test_error_json_and_exit_code PASSED
test_core.py::TestCLI::test_engine_run_params PASSED
test_core.py::TestCLI::test_engine_run_rejects_bad_params PASSED
test_core.py::TestCLI::test_engine_find PASSED
test_core.py::TestCLI::test_title_needs_both_coordinates PASSED
test_core.py::TestCLI::test_set_param_parses_json_values PASSED
test_core.py::TestCLI::test_place_through_cli PASSED
test_core.py::TestCLI::test_port_option PASSED
test_full_e2e.py::TestVerticalReel::test_media_imported PASSED
test_full_e2e.py::TestVerticalReel::test_clips_placed_back_to_back PASSED
test_full_e2e.py::TestVerticalReel::test_title_and_transition_are_on_the_timeline PASSED
PASSED
PASSED
test_full_e2e.py::TestVerticalReel::test_title_pixels_are_in_the_render_only_while_it_shows PASSED
test_full_e2e.py::TestVerticalReel::test_frames_are_not_black_and_the_two_clips_differ PASSED
test_full_e2e.py::TestVerticalReel::test_saved_project_reopens PASSED
test_full_e2e.py::TestRealAppBehaviour::test_unknown_command_is_a_clean_error PASSED
test_full_e2e.py::TestRealAppBehaviour::test_bad_clip_id_is_a_clean_error PASSED
test_full_e2e.py::TestRealAppBehaviour::test_undo_removes_the_last_placed_clip PASSED
test_full_e2e.py::TestRealAppBehaviour::test_new_project_refuses_to_replace_unsaved_work PASSED
test_full_e2e.py::TestRealAppBehaviour::test_export_refuses_to_overwrite PASSED
PASSED
test_full_e2e.py::TestCLISubprocess::test_help PASSED
test_full_e2e.py::TestCLISubprocess::test_status_json PASSED
test_full_e2e.py::TestCLISubprocess::test_engine_find_lists_real_commands PASSED
test_full_e2e.py::TestCLISubprocess::test_export_presets_include_the_vertical_social_preset PASSED
============================== 75 passed in 6.62s ==============================
```

### Summary
- 75 tests, 75 passed (57 unit, 18 end-to-end against the real app), about 7 s.
- The plan said about 30 unit and about 8 E2E tests; more were added after bugs found on the real app (see below).

### Bugs the real app exposed (all fixed and now covered by tests)
1. Item and clip ids were sent as text; the engine needs numbers (`to_id`).
2. `app status` failed when the project had no sequence.
3. New titles landed on V1 and were overwritten by clips; the default is now V2 and titles are centred.
4. `project new` replaced an open project without asking; it now refuses over unsaved changes.
5. `save --as` renames the project to the file name; closing is therefore by `--expect <current name>`.

### Coverage notes and gaps
- Not covered: Windows, multicam, captions, audio mixer and the other ~700 engine commands (reachable through
  `engine run`, but not individually tested).
- `frame capture` needs the FilmCraft window visible; the E2E test calls `app show` first.
- Export was verified with the `Social Vertical 1080x1920` preset only.
