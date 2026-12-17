"""Backend for FilmCraft: the app's own localhost control channel (JSON lines on 127.0.0.1).

FilmCraft is a desktop video editor. Every menu item, button and slider is an engine command
(~750), reached with `engine.execute`. This module never edits project files or renders by
itself: the running FilmCraft app does all the work, and exports with its own encoder.

Authentication: the app only accepts clients that send its control token. The token is taken
from, in order: $FILMCRAFT_CONTROL_TOKEN, `launchctl getenv` (macOS, where `app start` puts it),
and `~/.cli-anything-filmcraft/token` (created by `app start`).
"""
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

SEC = 254_016_000_000  # engine ticks per second
DEFAULT_PORT = 9876
TOKEN_ENV = "FILMCRAFT_CONTROL_TOKEN"
INSTALL_HELP = (
    "FilmCraft is not installed. Install the FilmCraft desktop app "
    "(macOS: /Applications/FilmCraft.app) or set FILMCRAFT_APP to its location."
)


class FilmCraftError(RuntimeError):
    """A problem an agent can act on: the message says what to do."""


def to_id(value):
    """Engine ids are numbers; the CLI receives text. Digits become int, anything else is kept
    (a track name like V1 or a bin path stays text)."""
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return value


def seconds_to_ticks(seconds: float) -> int:
    return int(round(float(seconds) * SEC))


def control_port() -> int:
    try:
        return int(os.environ.get("FILMCRAFT_CONTROL_PORT", DEFAULT_PORT))
    except ValueError:
        raise FilmCraftError("FILMCRAFT_CONTROL_PORT must be a number.")


def config_dir() -> Path:
    return Path(os.environ.get("CLI_ANYTHING_FILMCRAFT_HOME") or (Path.home() / ".cli-anything-filmcraft"))


def _launchctl_token() -> str:
    if sys.platform != "darwin":
        return ""
    try:
        out = subprocess.run(["launchctl", "getenv", TOKEN_ENV], capture_output=True, text=True, timeout=10)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def get_token(create: bool = False) -> str:
    tok = os.environ.get(TOKEN_ENV, "").strip() or _launchctl_token()
    if tok:
        return tok
    f = config_dir() / "token"
    if f.is_file():
        tok = f.read_text(encoding="utf-8").strip()
        if tok:
            return tok
    if not create:
        return ""
    tok = secrets.token_hex(32)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(tok, encoding="utf-8")
    try:
        f.chmod(0o600)
    except OSError:
        pass
    return tok


def find_app() -> str:
    """Path of the FilmCraft application, or a FilmCraftError with install instructions."""
    cands = []
    if os.environ.get("FILMCRAFT_APP"):
        cands.append(Path(os.environ["FILMCRAFT_APP"]))
    if sys.platform == "darwin":
        cands += [Path("/Applications/FilmCraft.app"), Path.home() / "Applications" / "FilmCraft.app"]
    elif sys.platform == "win32":
        for var in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(var):
                cands.append(Path(os.environ[var]) / "FilmCraft" / "FilmCraft.exe")
        if os.environ.get("LOCALAPPDATA"):
            cands.append(Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FilmCraft" / "FilmCraft.exe")
    for c in cands:
        if c.exists():
            return str(c)
    raise FilmCraftError(INSTALL_HELP)


def is_open(port: Optional[int] = None) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port or control_port()), timeout=2):
            return True
    except OSError:
        return False


def _app_running() -> bool:
    if sys.platform == "darwin":
        return subprocess.run(["pgrep", "-x", "FilmCraft"], capture_output=True).returncode == 0
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq FilmCraft.exe"], capture_output=True, text=True)
        return "FilmCraft.exe" in out.stdout
    return False


def start_app(wait: float = 40.0) -> dict:
    """Open FilmCraft with the control channel. Never quits or kills a running FilmCraft."""
    port = control_port()
    if is_open(port):
        return {"started": False, "port": port, "message": "FilmCraft already has its control channel open."}
    if _app_running():
        raise FilmCraftError(
            "FilmCraft is running without its control channel. Save your work and quit FilmCraft, "
            "then run `app start` again (it is not closed automatically so nothing is lost)."
        )
    app = find_app()
    token = get_token(create=True)
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "setenv", TOKEN_ENV, token], check=False, timeout=10)
        subprocess.run(["open", "-a", app, "--args", "--control", str(port)], check=True, timeout=30)
    else:
        env = dict(os.environ, **{TOKEN_ENV: token})
        subprocess.Popen([app, "--control", str(port)], env=env)
    deadline = time.time() + wait
    while time.time() < deadline:
        if is_open(port):
            return {"started": True, "port": port, "message": "FilmCraft is ready."}
        time.sleep(0.5)
    raise FilmCraftError(f"FilmCraft did not open its control channel within {int(wait)} seconds.")


def show_app() -> dict:
    """Bring the FilmCraft window to the front (frame capture needs a visible window)."""
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", 'tell application "FilmCraft" to activate'], check=False, timeout=15)
        time.sleep(1.0)
        return {"shown": True}
    return {"shown": False, "message": "Bring the FilmCraft window to the front yourself on this system."}


class Client:
    """One connection to the running FilmCraft app."""

    def __init__(self, port: Optional[int] = None, token: Optional[str] = None, timeout: float = 90.0):
        self.port = port or control_port()
        self.token = get_token() if token is None else token
        self.timeout = timeout
        self._file = None
        self._sock = None

    def _open(self):
        if self._file is None:
            try:
                self._sock = socket.create_connection(("127.0.0.1", self.port), timeout=self.timeout)
            except OSError:
                raise FilmCraftError(
                    "FilmCraft is not running with its control channel. Run: cli-anything-filmcraft app start"
                )
            self._file = self._sock.makefile("rw", encoding="utf-8")
        return self._file

    def close(self):
        for h in (self._file, self._sock):
            try:
                if h:
                    h.close()
            except OSError:
                pass
        self._file = self._sock = None

    def call(self, method: str, _timeout: Optional[float] = None, **params) -> dict:
        f = self._open()
        if _timeout and self._sock:
            self._sock.settimeout(_timeout)
        msg = {"id": 1, "method": method, "params": params}
        if self.token:
            msg["token"] = self.token
        try:
            f.write(json.dumps(msg) + "\n")
            f.flush()
            line = f.readline()
        except socket.timeout:
            self.close()
            raise FilmCraftError(f"FilmCraft did not answer `{method}` in time.")
        except OSError as e:
            self.close()
            raise FilmCraftError(f"Lost the connection to FilmCraft: {e}")
        finally:
            if _timeout and self._sock:
                self._sock.settimeout(self.timeout)
        if not line:
            self.close()
            raise FilmCraftError("FilmCraft closed the connection (wrong token or app quit).")
        reply = json.loads(line)
        if not reply.get("ok", False):
            err = str(reply.get("error", "unknown error"))
            if "authentication" in err.lower():
                err += ". Quit FilmCraft and run `app start` so it picks up the current token."
            raise FilmCraftError(err)
        return reply

    def execute(self, command: str, _timeout: Optional[float] = None, **params) -> Any:
        return self.call("engine.execute", _timeout=_timeout, command=command, params=params).get("result")

    def commands(self, keyword: Optional[str] = None) -> list:
        r = self.call("engine.commands").get("result")
        r = r.get("commands", r) if isinstance(r, dict) else r
        if keyword:
            k = keyword.lower()
            r = [c for c in r if k in (c["id"] + " " + c.get("label", "")).lower()]
        return r
