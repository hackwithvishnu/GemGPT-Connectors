"""Unit tests: no FilmCraft needed. A fake control server speaks the same JSON-lines protocol."""
import json
import os
import socket
import threading

import pytest
from click.testing import CliRunner

from cli_anything.filmcraft import filmcraft_cli
from cli_anything.filmcraft.core import export as export_mod
from cli_anything.filmcraft.core import project as project_mod
from cli_anything.filmcraft.core import sequence as sequence_mod
from cli_anything.filmcraft.core import timeline as timeline_mod
from cli_anything.filmcraft.utils import filmcraft_backend as backend
from cli_anything.filmcraft.utils.filmcraft_backend import Client, FilmCraftError, SEC

TOKEN = "unit-test-token"


class Fail(Exception):
    pass


class FakeFilmCraft:
    """Answers engine commands from a dict of handlers; records every call."""

    def __init__(self, token=TOKEN):
        self.token = token
        self.handlers = {}
        self.calls = []
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.running = True
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while self.running:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        f = conn.makefile("rw", encoding="utf-8")
        try:
            for line in f:
                msg = json.loads(line)
                if msg.get("token") != self.token:
                    f.write(json.dumps({"ok": False, "error": "control authentication failed; closing the connection"}) + "\n")
                    f.flush()
                    return
                f.write(json.dumps(self._reply(msg)) + "\n")
                f.flush()
        except (OSError, ValueError):
            pass
        finally:
            conn.close()

    def _reply(self, msg):
        if msg["method"] == "engine.commands":
            return {"ok": True, "result": {"commands": [
                {"id": "sequence.applyVideoTransition", "label": "Apply Video Transition", "params": "{}", "enabled": True},
                {"id": "file.import", "label": "Import", "params": "{}", "enabled": True}]}}
        if msg["method"] == "engine.execute":
            cmd, params = msg["params"]["command"], msg["params"]["params"]
            self.calls.append((cmd, params))
            h = self.handlers.get(cmd)
            try:
                return {"ok": True, "result": h(params) if callable(h) else h}
            except Fail as e:
                return {"ok": False, "error": str(e)}
        self.calls.append((msg["method"], msg["params"]))
        return {"ok": True, "result": {}}

    def close(self):
        self.running = False
        self.sock.close()


@pytest.fixture
def fake(monkeypatch, tmp_path):
    srv = FakeFilmCraft()
    monkeypatch.setenv("FILMCRAFT_CONTROL_PORT", str(srv.port))
    monkeypatch.setenv("FILMCRAFT_CONTROL_TOKEN", TOKEN)
    monkeypatch.setenv("CLI_ANYTHING_FILMCRAFT_HOME", str(tmp_path / "home"))
    filmcraft_cli._session = None
    filmcraft_cli._port = None
    yield srv
    srv.close()


@pytest.fixture
def client(fake):
    c = Client()
    yield c
    c.close()


def run_cli(*args):
    filmcraft_cli._session = None
    return CliRunner().invoke(filmcraft_cli.cli, list(args))


# ---------------------------------------------------------------- backend helpers
class TestHelpers:
    def test_seconds_to_ticks(self):
        assert backend.seconds_to_ticks(1) == SEC
        assert backend.seconds_to_ticks(0.5) == SEC // 2

    def test_to_id(self):
        assert backend.to_id("12") == 12
        assert backend.to_id(" 7 ") == 7
        assert backend.to_id("V1") == "V1"
        assert backend.to_id(5) == 5

    def test_token_from_env_wins(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CLI_ANYTHING_FILMCRAFT_HOME", str(tmp_path))
        monkeypatch.setenv("FILMCRAFT_CONTROL_TOKEN", "from-env")
        assert backend.get_token() == "from-env"

    def test_token_created_with_private_mode(self, monkeypatch, tmp_path):
        monkeypatch.delenv("FILMCRAFT_CONTROL_TOKEN", raising=False)
        monkeypatch.setattr(backend, "_launchctl_token", lambda: "")
        monkeypatch.setenv("CLI_ANYTHING_FILMCRAFT_HOME", str(tmp_path))
        assert backend.get_token() == ""
        tok = backend.get_token(create=True)
        assert len(tok) == 64
        assert backend.get_token() == tok  # read back from the file
        if os.name == "posix":
            assert (os.stat(tmp_path / "token").st_mode & 0o777) == 0o600

    def test_find_app_error_has_install_help(self, monkeypatch):
        monkeypatch.setenv("FILMCRAFT_APP", "/nonexistent/FilmCraft.app")
        monkeypatch.setattr(backend.sys, "platform", "linux")
        with pytest.raises(FilmCraftError, match="not installed"):
            backend.find_app()

    def test_find_app_uses_override(self, monkeypatch, tmp_path):
        app = tmp_path / "FilmCraft.app"
        app.mkdir()
        monkeypatch.setenv("FILMCRAFT_APP", str(app))
        assert backend.find_app() == str(app)

    def test_bad_port_env(self, monkeypatch):
        monkeypatch.setenv("FILMCRAFT_CONTROL_PORT", "abc")
        with pytest.raises(FilmCraftError):
            backend.control_port()

    def test_start_refuses_to_touch_a_running_app(self, monkeypatch):
        monkeypatch.setattr(backend, "is_open", lambda port=None: False)
        monkeypatch.setattr(backend, "_app_running", lambda: True)
        with pytest.raises(FilmCraftError, match="Save your work"):
            backend.start_app()

    def test_start_when_already_open(self, monkeypatch):
        monkeypatch.setattr(backend, "is_open", lambda port=None: True)
        assert backend.start_app()["started"] is False


# ---------------------------------------------------------------- client
class TestClient:
    def test_execute_returns_result_and_sends_token(self, fake, client):
        fake.handlers["sequence.inspect"] = {"name": "Main"}
        assert client.execute("sequence.inspect") == {"name": "Main"}

    def test_engine_error_becomes_filmcraft_error(self, fake, client):
        def boom(_):
            raise Fail("no sequence is open")
        fake.handlers["graphics.newText"] = boom
        with pytest.raises(FilmCraftError, match="no sequence is open"):
            client.execute("graphics.newText", text="x")

    def test_wrong_token_gives_actionable_message(self, fake):
        c = Client(token="wrong")
        with pytest.raises(FilmCraftError, match="app start"):
            c.execute("sequence.inspect")
        c.close()

    def test_refused_connection_points_to_app_start(self, monkeypatch):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        with pytest.raises(FilmCraftError, match="app start"):
            Client(port=port).execute("sequence.inspect")

    def test_commands_filter(self, fake, client):
        found = client.commands("transition")
        assert [c["id"] for c in found] == ["sequence.applyVideoTransition"]
        assert len(client.commands()) == 2

    def test_token_is_never_in_error_text(self, fake):
        c = Client(token="wrong-secret-value")
        with pytest.raises(FilmCraftError) as e:
            c.execute("x")
        assert "wrong-secret-value" not in str(e.value)
        c.close()


# ---------------------------------------------------------------- core: project
class TestProject:
    def test_import_sends_absolute_paths(self, fake, client, tmp_path):
        f = tmp_path / "a.mp4"
        f.write_bytes(b"x")
        fake.handlers["file.import"] = {"items": [3]}
        assert project_mod.import_media(client, [str(f)]) == {"items": [3]}
        assert fake.calls[-1][1]["paths"] == [str(f)]

    def test_import_missing_file(self, client):
        with pytest.raises(FileNotFoundError):
            project_mod.import_media(client, ["/no/such/file.mp4"])

    def test_import_needs_a_file(self, client):
        with pytest.raises(ValueError):
            project_mod.import_media(client, [])

    def test_bin_id_is_numeric(self, fake, client, tmp_path):
        f = tmp_path / "a.mp4"
        f.write_bytes(b"x")
        fake.handlers["file.import"] = {"items": []}
        project_mod.import_media(client, [str(f)], bin_id="4")
        assert fake.calls[-1][1]["bin"] == 4

    def test_save_as_needs_existing_folder(self, client, tmp_path):
        with pytest.raises(FileNotFoundError):
            project_mod.save(client, str(tmp_path / "nope" / "p.fcproj"))

    def test_save_as_calls_saveas(self, fake, client, tmp_path):
        fake.handlers["file.saveAs"] = {"bytes": 1}
        out = project_mod.save(client, str(tmp_path / "p.fcproj"))
        assert out["saved"] == str(tmp_path / "p.fcproj")
        assert fake.calls[-1][0] == "file.saveAs"

    def test_save_in_place(self, fake, client):
        fake.handlers["file.save"] = {"bytes": 1}
        project_mod.save(client)
        assert fake.calls[-1][0] == "file.save"

    def test_new_refuses_unsaved_project(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "Work", "dirty": True}
        with pytest.raises(FilmCraftError, match="unsaved"):
            project_mod.new(client, "Other")
        assert not any(c[0] == "file.newProject" for c in fake.calls)

    def test_new_force(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "Work", "dirty": True}
        fake.handlers["file.newProject"] = {"name": "Other"}
        assert project_mod.new(client, "Other", force=True) == {"name": "Other"}

    def test_new_clean_project_ok(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "Demo", "dirty": False}
        fake.handlers["file.newProject"] = {"name": "T"}
        project_mod.new(client, "T")
        assert fake.calls[-1] == ("file.newProject", {"name": "T"})

    def test_close_refuses_other_project(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "Customer Film", "dirty": False}
        with pytest.raises(FilmCraftError, match="nothing was closed"):
            project_mod.close(client, expect_name="mine")
        assert not any(c[0] == "file.closeProject" for c in fake.calls)

    def test_close_refuses_unsaved_without_force(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "mine", "dirty": True}
        with pytest.raises(FilmCraftError, match="unsaved"):
            project_mod.close(client, expect_name="mine")

    def test_close_with_force(self, fake, client):
        fake.handlers["project.inspect"] = {"name": "mine", "dirty": True}
        fake.handlers["file.closeProject"] = {}
        assert project_mod.close(client, expect_name="mine", force=True) == {"closed": "mine"}
        assert fake.calls[-1] == ("file.closeProject", {"force": True})


# ---------------------------------------------------------------- core: sequence
class TestSequence:
    def test_new_params(self, fake, client):
        fake.handlers["file.newSequence"] = {"sequence": 9}
        sequence_mod.new(client, "Reel", 1080, 1920, 30)
        cmd, p = fake.calls[-1]
        assert cmd == "file.newSequence"
        assert (p["width"], p["height"], p["fps"], p["video"], p["audio"]) == (1080, 1920, 30, 3, 3)

    @pytest.mark.parametrize("kw", [dict(name=" "), dict(name="a", width=0), dict(name="a", fps=0)])
    def test_new_rejects_bad_input(self, client, kw):
        with pytest.raises(ValueError):
            sequence_mod.new(client, **kw)

    def test_inspect_item_is_numeric(self, fake, client):
        fake.handlers["sequence.inspect"] = {}
        sequence_mod.inspect(client, "21")
        assert fake.calls[-1][1] == {"item": 21}


# ---------------------------------------------------------------- core: timeline
class TestTimeline:
    def test_place_converts_units(self, fake, client):
        fake.handlers["timeline.place"] = {"clips": [1, 2]}
        timeline_mod.place(client, "5", "V1", "A2", seconds=2, source_in=1.5, duration=3)
        p = fake.calls[-1][1]
        assert p["item"] == 5 and p["track"] == "V1" and p["audioTrack"] == "A2"
        assert p["seconds"] == 2 and p["insert"] is False
        assert p["sourceIn"] == int(1.5 * SEC) and p["duration"] == 3 * SEC

    def test_place_validates(self, client):
        with pytest.raises(ValueError):
            timeline_mod.place(client, "1", seconds=-1)
        with pytest.raises(ValueError):
            timeline_mod.place(client, "1", duration=0)

    def test_title_is_centred_from_sequence_size(self, fake, client):
        fake.handlers["graphics.newText"] = {"clip": 7, "layer": 0}
        fake.handlers["sequence.inspect"] = {"settings": {"width": 1080, "height": 1920}}
        fake.handlers["graphics.set"] = {}
        assert timeline_mod.add_title(client, "Hi", color="#ffcc00") == {"clip": 7, "layer": 0}
        cmd, p = fake.calls[-1]
        assert cmd == "graphics.set" and p["clip"] == 7
        assert p["props"] == {"align": "center", "position": [540.0, 960.0], "fill_color": "#ffcc00"}

    def test_title_explicit_position(self, fake, client):
        fake.handlers["graphics.newText"] = {"clip": 7, "layer": 0}
        fake.handlers["graphics.set"] = {}
        timeline_mod.add_title(client, "Hi", position=[10, 20])
        assert fake.calls[-1][1]["props"]["position"] == [10, 20]
        assert not any(c[0] == "sequence.inspect" for c in fake.calls)

    def test_title_needs_text(self, client):
        with pytest.raises(ValueError):
            timeline_mod.add_title(client, "  ")

    def test_transition(self, fake, client):
        fake.handlers["sequence.applyVideoTransition"] = {"transition": 3}
        timeline_mod.transition(client, "14", "flash", 6, "in")
        assert fake.calls[-1][1] == {"clip": 14, "effect": "flash", "frames": 6, "edge": "in"}
        with pytest.raises(ValueError):
            timeline_mod.transition(client, "14", edge="middle")

    def test_effect_and_remove_need_ids(self, client):
        with pytest.raises(ValueError):
            timeline_mod.apply_effect(client, [], "lumetri")
        with pytest.raises(ValueError):
            timeline_mod.remove_clips(client, [])

    def test_effect_ids_numeric(self, fake, client):
        fake.handlers["effects.apply"] = {}
        timeline_mod.apply_effect(client, ["3", "4"], "lumetri")
        assert fake.calls[-1][1] == {"clips": [3, 4], "effect": "lumetri"}

    def test_set_param(self, fake, client):
        fake.handlers["effects.setParam"] = {}
        timeline_mod.set_effect_param(client, "3", "lumetri", "saturation", 110)
        assert fake.calls[-1][1] == {"clip": 3, "effect": "lumetri", "param": "saturation", "value": 110}


# ---------------------------------------------------------------- core: export
class TestExport:
    def test_refuses_missing_folder(self, client, tmp_path):
        with pytest.raises(FileNotFoundError):
            export_mod.render(client, str(tmp_path / "x" / "o.mp4"), "p")

    def test_refuses_existing_file(self, client, tmp_path):
        f = tmp_path / "o.mp4"
        f.write_bytes(b"x")
        with pytest.raises(FileExistsError):
            export_mod.render(client, str(f), "p")

    def test_sends_start_and_wait(self, fake, client, tmp_path):
        out = tmp_path / "o.mp4"
        fake.handlers["export.queue.add"] = lambda p: (out.write_bytes(b"video") or {"items": []})
        r = export_mod.render(client, str(out), "Social Vertical 1080×1920", sequence="9")
        p = fake.calls[-1][1]
        assert p["start"] is True and p["wait"] is True and p["sequences"] == [9]
        assert r["file_size"] == 5


# ---------------------------------------------------------------- CLI
class TestCLI:
    def test_help_for_every_group(self):
        for grp in ("app", "engine", "project", "sequence", "timeline", "export", "frame"):
            r = CliRunner().invoke(filmcraft_cli.cli, [grp, "--help"])
            assert r.exit_code == 0 and "Usage" in r.output

    def test_json_status(self, fake):
        fake.handlers["project.inspect"] = {"name": "Film", "dirty": True, "activeSequence": 4}
        fake.handlers["sequence.inspect"] = {"name": "Main Edit"}
        r = run_cli("--json", "app", "status")
        assert r.exit_code == 0
        assert json.loads(r.output) == {"connected": True, "port": fake.port, "project": "Film",
                                        "unsaved_changes": True, "active_sequence": "Main Edit"}

    def test_status_with_no_sequence_is_not_an_error(self, fake):
        fake.handlers["project.inspect"] = {"name": "Untitled", "dirty": False, "activeSequence": None}
        r = run_cli("--json", "app", "status")
        assert r.exit_code == 0 and json.loads(r.output)["active_sequence"] is None

    def test_status_when_closed(self, monkeypatch):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        monkeypatch.setenv("FILMCRAFT_CONTROL_PORT", str(port))
        r = run_cli("--json", "app", "status")
        assert r.exit_code == 0 and json.loads(r.output)["connected"] is False

    def test_error_json_and_exit_code(self, fake):
        r = run_cli("--json", "project", "import", "/no/such.mp4")
        assert r.exit_code == 1
        assert json.loads(r.output)["type"] == "FileNotFoundError"

    def test_engine_run_params(self, fake):
        fake.handlers["playhead.set"] = {"ok": 1}
        r = run_cli("--json", "engine", "run", "playhead.set", "--params", '{"seconds": 2}')
        assert r.exit_code == 0 and json.loads(r.output) == {"ok": 1}
        assert fake.calls[-1] == ("playhead.set", {"seconds": 2})

    def test_engine_run_rejects_bad_params(self, fake):
        assert run_cli("--json", "engine", "run", "x", "--params", "[1]").exit_code == 1
        assert run_cli("--json", "engine", "run", "x", "--params", "{bad").exit_code == 1

    def test_engine_find(self, fake):
        r = run_cli("--json", "engine", "find", "import")
        assert [c["id"] for c in json.loads(r.output)] == ["file.import"]

    def test_title_needs_both_coordinates(self, fake):
        assert run_cli("--json", "timeline", "title", "x", "--x", "5").exit_code == 1

    def test_set_param_parses_json_values(self, fake):
        fake.handlers["effects.setParam"] = {}
        run_cli("--json", "timeline", "set", "3", "--effect", "motion", "--param", "position", "--value", "[1, 2]")
        assert fake.calls[-1][1]["value"] == [1, 2]
        run_cli("--json", "timeline", "set", "3", "--effect", "lumetri", "--param", "tint", "--value", "warm")
        assert fake.calls[-1][1]["value"] == "warm"

    def test_place_through_cli(self, fake):
        fake.handlers["timeline.place"] = {"clips": [8, 9]}
        r = run_cli("--json", "timeline", "place", "1", "--at", "2", "--duration", "3")
        assert r.exit_code == 0 and json.loads(r.output) == {"clips": [8, 9]}

    def test_port_option(self, fake):
        fake.handlers["sequence.inspect"] = {"name": "S"}
        r = run_cli("--json", "--port", str(fake.port), "app", "status")
        assert json.loads(r.output)["port"] == fake.port
