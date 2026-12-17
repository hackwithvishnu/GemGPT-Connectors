"""Session: FilmCraft itself holds the project state (undoable in the app), so a session is only
the connection settings plus a small history of what this CLI ran."""
from typing import Optional

from cli_anything.filmcraft.utils.filmcraft_backend import Client


class Session:
    def __init__(self, port: Optional[int] = None):
        self.client = Client(port=port)
        self.history: list = []

    def record(self, command: str):
        self.history.append(command)
        del self.history[:-200]

    def close(self):
        self.client.close()
