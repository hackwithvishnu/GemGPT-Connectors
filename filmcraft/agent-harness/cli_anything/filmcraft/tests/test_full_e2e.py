"""End-to-end tests against the REAL FilmCraft app and real ffmpeg output checks.

No graceful degradation: if FilmCraft or ffmpeg is missing these tests FAIL, they do not skip.
Run through the installed command:  CLI_ANYTHING_FORCE_INSTALLED=1 python -m pytest tests/test_full_e2e.py -v -s

Safety: every test works in its own new project, closed afterwards by name. The tests refuse to
start when the active FilmCraft project has unsaved changes or is a saved file of yours.
(Set CA_FILMCRAFT_E2E_ALLOW=1 to skip the second check.)
"""
import json
import os
import shutil
import subprocess
import sys
import uuid

import pytest


def _resolve_cli(name):
    """Resolve the installed command; falls back to python -m unless CLI_ANYTHING_FORCE_INSTALLED=1."""
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: pip install -e .")
    module = "cli_anything.filmcraft.filmcraft_cli"
    print(f"[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


CLI = _resolve_cli("cli-anything-filmcraft")
PREFIX = "ca-e2e-"


def run(args, check=True):
    r = subprocess.run(CLI + args, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"command failed {args}\nstdout: {r.stdout}\nstderr: {r.stderr}")
    return r


def jrun(args):
    return json.loads(run(["--json"] + args).stdout)


def ffprobe(path):
    assert shutil.which("ffprobe"), "ffprobe is required for these tests (install ffmpeg)"
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height:format=duration",
         "-of", "json", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def raw_frame(path, t, w=270, h=480):
    """RGB bytes of the frame at t seconds, shrunk with nearest-neighbour so colours stay exact."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(t), "-i", path, "-frames:v", "1",
         "-vf", f"scale={w}:{h}:flags=neighbor", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    assert len(out) == w * h * 3, "could not read the frame"
    return out


def count_colour(rgb, target, tol):
    n = 0
    for i in range(0, len(rgb), 3):
        if (abs(rgb[i] - target[0]) <= tol and abs(rgb[i + 1] - target[1]) <= tol
                and abs(rgb[i + 2] - target[2]) <= tol):
            n += 1
    return n


def mean_luma(rgb):
    px = len(rgb) // 3
    return sum(rgb[i] * 0.299 + rgb[i + 1] * 0.587 + rgb[i + 2] * 0.114 for i in range(0, len(rgb), 3)) / px


def make_clip(path, source, freq):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{source}=size=1280x720:rate=30:duration=3",
         "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", path], check=True)


@pytest.fixture(scope="session", autouse=True)
def filmcraft_ready():
    assert shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe are required"
    run(["app", "start"])
    st = jrun(["app", "status"])
    assert st["connected"] is True, f"FilmCraft is not reachable: {st}"
    info = jrun(["project", "inspect"])
    assert not info.get("dirty"), (
        f"The active FilmCraft project `{info.get('name')}` has unsaved changes. "
        "Save or close it; the tests will not touch it.")
    if info.get("path") and os.environ.get("CA_FILMCRAFT_E2E_ALLOW") != "1":
        pytest.fail(f"The active FilmCraft project is a saved file ({info['path']}). Close it first, "
                    "or set CA_FILMCRAFT_E2E_ALLOW=1.")


def _close_mine():
    info = jrun(["project", "inspect"])
    if str(info.get("name", "")).startswith(PREFIX):
        run(["project", "close", "--expect", info["name"], "--force"])


@pytest.fixture
def project(tmp_path):
    """A new, empty project with a 1080x1920 sequence; closed afterwards."""
    name = PREFIX + uuid.uuid4().hex[:6]
    run(["project", "new", name])
    jrun(["sequence", "new", "Reel", "--width", "1080", "--height", "1920", "--fps", "30"])
    yield name
    _close_mine()


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    d = tmp_path_factory.mktemp("clips")
    a, b = str(d / "a.mp4"), str(d / "b.mp4")
    make_clip(a, "testsrc2", 440)
    make_clip(b, "smptebars", 880)
    return a, b


@pytest.fixture(scope="module")
def reel(clips, tmp_path_factory):
    """Build and export the whole vertical reel once; the tests below check different parts of it."""
    out = tmp_path_factory.mktemp("reel")
    name = PREFIX + "reel-" + uuid.uuid4().hex[:6]
    run(["project", "new", name])
    jrun(["sequence", "new", "Reel", "--width", "1080", "--height", "1920", "--fps", "30"])
    items = jrun(["project", "import", *clips])["items"]
    c1 = jrun(["timeline", "place", str(items[0]), "--track", "V1", "--at", "0", "--duration", "2", "--audio-track", "A1"])["clips"]
    c2 = jrun(["timeline", "place", str(items[1]), "--track", "V1", "--at", "2", "--duration", "2", "--audio-track", "A1"])["clips"]
    title = jrun(["timeline", "title", "Hello GemGPT", "--seconds", "2", "--at", "0", "--size", "110", "--color", "#ffcc00"])
    trans = jrun(["timeline", "transition", str(c1[0]), "--effect", "cross_dissolve", "--frames", "12"])
    project_path = str(out / f"{name}.fcproj")
    saved = jrun(["project", "save", "--as", project_path])
    video = str(out / "reel.mp4")
    rendered = jrun(["export", "render", video, "--preset", "Social Vertical 1080×1920", "--overwrite"])
    seq = jrun(["sequence", "inspect"])
    yield dict(name=name, items=items, c1=c1, c2=c2, title=title, trans=trans, project_path=project_path,
               saved=saved, video=video, rendered=rendered, seq=seq)
    # the save-as renamed the project to the file's name, which still starts with PREFIX
    _close_mine()


class TestVerticalReel:
    def test_media_imported(self, reel):
        assert len(reel["items"]) == 2

    def test_clips_placed_back_to_back(self, reel):
        v = {i["clip"]: i for t in reel["seq"]["video"] for i in t["items"]}
        a, b = v[reel["c1"][0]], v[reel["c2"][0]]
        assert a["durationFrames"] == 60 and b["durationFrames"] == 60
        assert b["start"] - a["start"] == 2 * 254_016_000_000

    def test_title_and_transition_are_on_the_timeline(self, reel):
        assert reel["title"]["clip"] in {i["clip"] for t in reel["seq"]["video"] for i in t["items"]}
        transitions = [tr for t in reel["seq"]["video"] for tr in t["transitions"]]
        assert len(transitions) == 1, f"expected one transition on the timeline, found {transitions}"

    def test_project_file_saved(self, reel):
        assert os.path.getsize(reel["project_path"]) > 1000
        print(f"\n  Project: {reel['project_path']} ({os.path.getsize(reel['project_path']):,} bytes)")

    def test_export_is_a_real_vertical_video(self, reel):
        size = os.path.getsize(reel["video"])
        assert size > 100_000 and reel["rendered"]["file_size"] == size
        info = ffprobe(reel["video"])
        v = [s for s in info["streams"] if s["codec_type"] == "video"]
        a = [s for s in info["streams"] if s["codec_type"] == "audio"]
        assert len(v) == 1 and v[0]["codec_name"] == "h264"
        assert (v[0]["width"], v[0]["height"]) == (1080, 1920)
        assert len(a) == 1
        assert abs(float(info["format"]["duration"]) - 4.0) < 0.15
        print(f"\n  Video: {reel['video']} ({size:,} bytes)")

    def test_title_pixels_are_in_the_render_only_while_it_shows(self, reel):
        yellow = (255, 204, 0)
        with_title = count_colour(raw_frame(reel["video"], 1.0), yellow, 8)
        after_title = count_colour(raw_frame(reel["video"], 3.0), yellow, 8)
        assert with_title > 100, f"title colour not found in the frame at 1 s ({with_title} px)"
        assert after_title < 20, f"title colour still present after it ended ({after_title} px)"

    def test_frames_are_not_black_and_the_two_clips_differ(self, reel):
        f1, f2 = raw_frame(reel["video"], 1.0), raw_frame(reel["video"], 3.0)
        assert mean_luma(f1) > 20 and mean_luma(f2) > 20
        assert f1 != f2

    def test_saved_project_reopens(self, reel):
        run(["engine", "run", "file.open", "--params", json.dumps({"path": reel["project_path"]})])
        info = jrun(["project", "inspect"])
        assert info["name"] == reel["name"]


class TestRealAppBehaviour:
    def test_unknown_command_is_a_clean_error(self, project):
        r = run(["--json", "engine", "run", "no.such.command"], check=False)
        assert r.returncode == 1
        assert "error" in json.loads(r.stdout)

    def test_bad_clip_id_is_a_clean_error(self, project):
        r = run(["--json", "timeline", "remove", "999999"], check=False)
        assert r.returncode == 1 and "error" in json.loads(r.stdout)

    def test_undo_removes_the_last_placed_clip(self, project, clips):
        item = jrun(["project", "import", clips[0]])["items"][0]
        jrun(["timeline", "place", str(item), "--at", "0", "--duration", "1"])
        before = sum(len(t["items"]) for t in jrun(["sequence", "inspect"])["video"])
        jrun(["timeline", "undo"])
        after = sum(len(t["items"]) for t in jrun(["sequence", "inspect"])["video"])
        assert before == 1 and after == 0

    def test_new_project_refuses_to_replace_unsaved_work(self, project, clips):
        item = jrun(["project", "import", clips[0]])["items"][0]
        jrun(["timeline", "place", str(item), "--at", "0", "--duration", "1"])
        r = run(["--json", "project", "new", PREFIX + "should-not-exist"], check=False)
        assert r.returncode == 1 and "unsaved" in json.loads(r.stdout)["error"]

    def test_export_refuses_to_overwrite(self, project, tmp_path):
        existing = tmp_path / "o.mp4"
        existing.write_bytes(b"x")
        r = run(["--json", "export", "render", str(existing), "--preset", "x"], check=False)
        assert r.returncode == 1 and json.loads(r.stdout)["type"] == "FileExistsError"

    def test_frame_capture_makes_a_png(self, project, clips, tmp_path):
        item = jrun(["project", "import", clips[0]])["items"][0]
        jrun(["timeline", "place", str(item), "--at", "0", "--duration", "2"])
        jrun(["app", "show"])
        png = str(tmp_path / "frame.png")
        r = jrun(["frame", "capture", "0.5", png])
        with open(png, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert r["file_size"] > 1000
        print(f"\n  Frame: {png} ({r['file_size']:,} bytes)")


class TestCLISubprocess:
    def test_help(self):
        r = run(["--help"])
        assert "FilmCraft" in r.stdout

    def test_status_json(self):
        st = jrun(["app", "status"])
        assert st["connected"] is True and st["port"] == 9876

    def test_engine_find_lists_real_commands(self):
        rows = jrun(["engine", "find", "export.queue"])
        ids = {r["id"] for r in rows}
        assert "export.queue.add" in ids and len(ids) >= 3

    def test_export_presets_include_the_vertical_social_preset(self):
        presets = jrun(["export", "presets", "--query", "vertical"])["presets"]
        assert any("Social Vertical" in p["name"] for p in presets)
