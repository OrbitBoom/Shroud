"""Named, password-free profiles on this device. Each write replaces one atomic checkpoint."""
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import NamedTemporaryFile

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

        self.db.execute("""CREATE TABLE IF NOT EXISTS finished_runs(
            id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL, report TEXT NOT NULL)""")

    def recent_traits(self, player_id, rules=None):
        rows = self.db.execute("SELECT report FROM finished_runs WHERE player_id=? ORDER BY id DESC",
                               (player_id,))
        recent = []
        for row in rows:
            report = json.loads(row[0])
            version = report.get("rules", 6)
            if rules is None:
                rules = version
            if version == rules:
                recent.append(report["result"]["traits"])
                if len(recent) == 3:
                    break
        return recent

    def export_runs(self, player_id):
        rows = self.db.execute("SELECT report FROM finished_runs WHERE player_id=? ORDER BY id", (player_id,))
        runs = [json.loads(row[0]) for row in rows]
        if not runs:
            raise ValueError("Complete a journey in this version to export playtest data.")
        folder = Path.cwd()
        if getattr(sys, "frozen", False):
            downloads = Path.home() / "Downloads"
            folder = downloads if downloads.is_dir() else Path.home()
        with NamedTemporaryFile("w", dir=folder, prefix="shroud-playtest-", suffix=".json",
                                encoding="utf8", delete=False) as output:
            json.dump({"runs": runs}, output, indent=2)
        return Path(output.name)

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

    def write(self, player_id, revision, checkpoint, result=None, *, report=None):
        # Save the checkpoint and finished run together so a failed save can be retried.
        with self.db:
            update = self.db.execute("""UPDATE players SET revision=revision+1, checkpoint=?,
                last_result=coalesce(?,last_result) WHERE id=? AND revision=?""",
                (json.dumps(checkpoint) if checkpoint is not None else None,
                 json.dumps(result) if result is not None else None, player_id, revision))
            if update.rowcount != 1:
                raise SaveConflict("Another window saved this profile. Reopen it to use the newer save.")
            if report is not None:
                self.db.execute("INSERT INTO finished_runs(player_id,report) VALUES(?,?)",
                                (player_id, json.dumps(report)))
        return revision + 1

    def close(self):
        self.db.close()
