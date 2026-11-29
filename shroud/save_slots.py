"""Named, password-free profiles on this device. Each write replaces one atomic checkpoint."""
import json
from pathlib import Path
import sqlite3

DEFAULT_SLOTS = Path.home() / ".shroud" / "players.sqlite3"


class SaveConflict(Exception):
    """Another game window has already advanced this player's revision."""


class PlayerSlots:
    def __init__(self, path=DEFAULT_SLOTS):
        Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=1)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS players(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
            revision INTEGER NOT NULL DEFAULT 0, checkpoint TEXT, last_result TEXT)""")

    def names(self):
        return [(row["id"], row["name"]) for row in self.db.execute(
            "SELECT id, name FROM players ORDER BY name_key")]

    def create(self, name):
        name = name.strip()
        if not name or len(name) > 24 or not name.isprintable():
            raise ValueError("Use a name with 1 to 24 visible characters.")
        try:
            with self.db:
                return self.db.execute("INSERT INTO players(name,name_key) VALUES(?,?)",
                                       (name, name.casefold())).lastrowid
        except sqlite3.IntegrityError as error:
            raise ValueError("That name already exists. Choose it from the list.") from error

    def read(self, player_id):
        row = self.db.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
        return row["revision"], json.loads(row["checkpoint"] or "null"), json.loads(row["last_result"] or "null")

    def write(self, player_id, revision, checkpoint, result=None):
        with self.db:
            update = self.db.execute("""UPDATE players SET revision=revision+1, checkpoint=?,
                last_result=coalesce(?,last_result) WHERE id=? AND revision=?""",
                (json.dumps(checkpoint) if checkpoint is not None else None,
                 json.dumps(result) if result is not None else None, player_id, revision))
            if update.rowcount != 1:
                raise SaveConflict("Another window saved this profile. Reopen it to use the newer save.")
        return revision + 1

    def close(self):
        self.db.close()
