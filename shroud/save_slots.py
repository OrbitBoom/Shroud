"""Named, password-free profiles on this device. Each write replaces one atomic checkpoint."""
import json
import math
from pathlib import Path
import sqlite3
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

DEFAULT_SLOTS = Path.home() / ".shroud" / "players.sqlite3"
from shroud import relics
from shroud.relics import OUTFITS
EXPORT_ROOM_FIELDS = (
    "layout", "biome", "trial", "rules", "chapter", "platform", "guided", "entry_pace", "pace",
    "pace_drops", "boss_kind", "aim_mode", "cleared", "seconds_played", "used_touch", "used_keys", "used_mouse", "boss_cycles", "boss_hits", "parries", "assisted_taps", "attacks", "throws",
    "distant", "melee", "aimed_bolts", "dodges", "injuries", "deaths", "ward_misses", "ward_answered",
    "branch", "power_pick", "powers_taken", "actions_used", "hits_by_weapon", "mastery_at_entry",
    "pressure_counts", "evidence_weight", "adjustments", "votes",
)


def decode_checkpoint(raw):
    """Check the navigation envelope before indexing it or allocating a scene."""
    saved = json.loads(raw or "null")
    if saved is None:
        return None
    if not isinstance(saved, dict):
        raise ValueError("Checkpoint is not an object")
    if saved.get("version") == 1:
        from shroud.campaign import LEVEL_IDS, BIOME_IDS, PACES
        route, index, rooms = saved["layouts"], saved["index"], saved["rooms"]
        if (type(index) is not int or not 0 <= index < len(route) <= len(LEVEL_IDS)
                or not all(layout in LEVEL_IDS for layout in route)
                or saved["biome"] not in BIOME_IDS or saved["difficulty"] not in PACES
                or not isinstance(rooms, list) or len(rooms) != index + 1
                or any(r["layout"] != route[i] or r.get("chapter", 0) not in range(7)
                       for i, r in enumerate(rooms))
                or len(saved["position"]) != 2 or not all(math.isfinite(n) for n in saved["position"])):
            raise ValueError("Invalid journey checkpoint")
        # Fields consumed on every restore, including a rules-6 checkpoint.
        for name in ("health","time","elapsed","biome_elapsed","invulnerability","action_serial"):
            if type(saved[name]) not in (int,float) or not math.isfinite(saved[name]):
                raise ValueError("Invalid saved number")
        if len(saved["facing"]) != 2 or not all(math.isfinite(n) for n in saved["facing"]):
            raise ValueError("Invalid facing")
        for name in ("stats","cooldowns","cooldown_totals","rewards","caches"):
            if not isinstance(saved[name],dict):
                raise ValueError("Invalid saved inventory")
        if (not isinstance(saved["enemies"],list) or not isinstance(saved["bamboo"],list)
                or type(saved["complete"]) is not bool):
            raise ValueError("Invalid encounter snapshot")
    return saved


def readable_report(raw):
    """Keep an unreadable archived result from hiding later or earlier valid journeys."""
    try:
        report = json.loads(raw)
        if not isinstance(report,dict):
            return None
        rooms, result = report.get("rooms",[]), report.get("result",{})
        if not isinstance(rooms,list) or not isinstance(result,dict) or not isinstance(result.get("traits",{}),dict):
            return None
        def numbers(values):
            return isinstance(values,dict) and all(type(n) in (int,float) and math.isfinite(n) for n in values.values())
        if not numbers(result.get("traits",{})):
            return None
        for room in rooms:
            if (not isinstance(room,dict) or type(room.get("injuries",0)) is not int
                    or any(not numbers(room.get(k,{})) for k in ("actions_used","evidence_weight","votes","adjustments"))):
                return None
        return report
    except (TypeError,ValueError,OverflowError,RecursionError):
        return None


class SaveConflict(Exception):
    """Another game window has already advanced this player's revision."""


class PlayerSlots:
    def __init__(self, path=DEFAULT_SLOTS):
        Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=1)
        self.db.row_factory = sqlite3.Row
        self.recovery_message = ""
        self.db.execute("""CREATE TABLE IF NOT EXISTS players(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
            revision INTEGER NOT NULL DEFAULT 0, checkpoint TEXT, last_result TEXT)""")

        self.db.execute("""CREATE TABLE IF NOT EXISTS finished_runs(
            id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL, report TEXT NOT NULL)""")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS seals(player INTEGER, run TEXT, room INTEGER, amount INTEGER,
                PRIMARY KEY(player,run,room));
            CREATE TABLE IF NOT EXISTS outfits(player INTEGER, name TEXT, spent INTEGER,
                PRIMARY KEY(player,name));
            CREATE TABLE IF NOT EXISTS preferences(player INTEGER, key TEXT, value TEXT,
                PRIMARY KEY(player,key));
            CREATE TABLE IF NOT EXISTS chapter_medals(player INTEGER, chapter INTEGER, best INTEGER NOT NULL,
                PRIMARY KEY(player,chapter));
            CREATE TABLE IF NOT EXISTS stage_medals(player INTEGER, chapter INTEGER, stage INTEGER, best INTEGER NOT NULL,
                PRIMARY KEY(player,chapter,stage));
            CREATE TABLE IF NOT EXISTS previous_save(player INTEGER PRIMARY KEY, checkpoint TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS completed_ids(player INTEGER, run TEXT, PRIMARY KEY(player,run));
            CREATE TABLE IF NOT EXISTS stage_mastery(player INTEGER, layout TEXT, PRIMARY KEY(player,layout));
            CREATE TABLE IF NOT EXISTS participants(player INTEGER PRIMARY KEY, token TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS study_events(id INTEGER PRIMARY KEY AUTOINCREMENT, player INTEGER,
                run TEXT, room INTEGER, stage TEXT, attempt INTEGER, payload TEXT,
                UNIQUE(player,run,room,stage,attempt));""")

        # Backfill pre-beta reports once. Other format migrations retain original rows.
        if not self.db.execute("SELECT 1 FROM preferences WHERE player=0 AND key='completed_backfill'").fetchone():
            with self.db:
                self.db.execute("""INSERT OR IGNORE INTO completed_ids
                    SELECT player_id,json_extract(report,'$.run_id') FROM finished_runs
                    WHERE CASE WHEN json_valid(report) THEN json_type(report,'$.run_id')='text' ELSE 0 END""")
                self.db.execute("INSERT INTO preferences VALUES(0,'completed_backfill','true')")
        relics.install(self.db)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS study_receipts(player INTEGER, token TEXT, PRIMARY KEY(player,token));
            CREATE TABLE IF NOT EXISTS pilot_activity(player INTEGER PRIMARY KEY, caches INTEGER DEFAULT 0,
                purchases INTEGER DEFAULT 0, equips INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS profile_sequence(singleton INTEGER PRIMARY KEY CHECK(singleton=1), highest INTEGER);
            INSERT OR IGNORE INTO profile_sequence SELECT 1,coalesce(max(id),0) FROM players;
        """)
        if "consent" not in {row[1] for row in self.db.execute("PRAGMA table_info(participants)")}:
            # A previous opt-in did not attest to the adult pilot. Never send its backlog.
            with self.db:
                self.db.execute("ALTER TABLE participants ADD COLUMN consent INTEGER NOT NULL DEFAULT 0")
                self.db.execute("INSERT OR IGNORE INTO study_receipts SELECT player,token FROM participants")
                self.db.execute("DELETE FROM study_events WHERE length(payload)>0 AND player IN (SELECT player FROM participants)")
                self.db.execute("DELETE FROM participants")


        # Consent v3 covers input modes and mastery. Retain receipts for deletion requests.
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO study_receipts SELECT player,token FROM participants WHERE consent IS NOT 3")
            for table in ("study_events", "pilot_activity"):
                self.db.execute(f"DELETE FROM {table} WHERE player NOT IN (SELECT player FROM participants WHERE consent=3)")
            self.db.execute("DELETE FROM participants WHERE consent IS NOT 3")

    def bind_study(self, endpoint):
        """Never forward a previous project's backlog to a different study."""
        if self.preference(0, "study_endpoint", None) != endpoint:
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO study_receipts SELECT player,token FROM participants")
                for table in ("study_events", "pilot_activity", "participants"):
                    self.db.execute(f"DELETE FROM {table}")
                self.db.execute("INSERT OR REPLACE INTO preferences VALUES(0,'study_endpoint',?)",
                                (json.dumps(endpoint),))

    def preference(self, player, key, default):
        row = self.db.execute("SELECT value FROM preferences WHERE player=? AND key=?", (player, key)).fetchone()
        try:
            value = json.loads(row[0]) if row else default
            if default is not None and type(value) is not type(default):
                return default
            return value
        except (ValueError, TypeError):
            return default

    def set_preference(self, player, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES(?,?,?)", (player, key, json.dumps(value)))

    def medals(self, player):
        return dict(self.db.execute("SELECT chapter,best FROM chapter_medals WHERE player=?", (player,)))

    def stage_medals(self, player):
        return {(row[0],row[1]):row[2] for row in self.db.execute(
            "SELECT chapter,stage,best FROM stage_medals WHERE player=?", (player,))}

    def marks(self, player):
        return {row[0] for row in self.db.execute("SELECT layout FROM stage_mastery WHERE player=?", (player,))}

    def practice_mark(self, player, layout):
        with self.db:
            self.db.execute("""INSERT OR IGNORE INTO stage_mastery SELECT id,? FROM players WHERE id=?""",
                            (layout, player))

    def wardrobe(self, player):
        earned, rooms = self.db.execute("SELECT coalesce(sum(amount),0),count(*) FROM seals WHERE player=?", (player,)).fetchone()
        purchases = dict(self.db.execute("SELECT name,spent FROM outfits WHERE player=?", (player,)))
        chapter_bonus = 3 * len(self.medals(player))
        refund = self.db.execute("SELECT coalesce(sum(rebate),0) FROM relic_grants WHERE player=?",(player,)).fetchone()[0]
        return earned + chapter_bonus + refund - sum(purchases.values()), rooms, {"Ink", *(k for k in purchases if k in OUTFITS)}, self.preference(player, "outfit", "Ink")

    def equip(self, player, name):
        return relics.equip(self,player,name)

    def participant(self, player):
        row = self.db.execute("SELECT token FROM participants WHERE player=?", (player,)).fetchone()
        return row[0] if row else None

    def share(self, player, enabled):
        with self.db:
            if enabled:
                self.db.execute("INSERT OR IGNORE INTO participants(player,token,consent) VALUES(?,?,3)",(player,uuid4().hex))
                self.db.execute("INSERT OR IGNORE INTO study_receipts SELECT player,token FROM participants WHERE player=?",(player,))
                self.db.execute("INSERT OR IGNORE INTO pilot_activity(player) VALUES(?)",(player,))
            else:
                self.db.execute("DELETE FROM study_events WHERE player=?", (player,))
                self.db.execute("DELETE FROM participants WHERE player=?", (player,))
                self.db.execute("DELETE FROM pilot_activity WHERE player=?",(player,))

    def pilot_counts(self,player):
        row=self.db.execute("SELECT caches,purchases,equips FROM pilot_activity WHERE player=?",(player,)).fetchone()
        return tuple(row) if row else (0,0,0)

    def deletion_ids(self,player):
        return [row[0] for row in self.db.execute("SELECT token FROM study_receipts WHERE player=?",(player,))]

    def delete_profile(self,player,revision):
        with self.db:
            removed=self.db.execute("DELETE FROM players WHERE id=? AND revision=?",(player,revision))
            if removed.rowcount!=1:
                raise SaveConflict("Reopen this profile before deleting it.")
            self.db.execute("DELETE FROM finished_runs WHERE player_id=?",(player,))
            for table in ("seals","outfits","preferences","chapter_medals","stage_medals","previous_save","completed_ids","stage_mastery","relic_grants",
                          "free_finishes","participants","study_events","pilot_activity","study_receipts"):
                self.db.execute(f"DELETE FROM {table} WHERE player=?",(player,))

    def reports(self,player,count):
        from itertools import islice
        rows = self.db.execute("SELECT report FROM finished_runs WHERE player_id=? ORDER BY id DESC",(player,))
        return list(islice((r for row in rows if (r := readable_report(row[0])) is not None),count))

    def previous_checkpoint(self, player_id, run):
        backup = self.db.execute("SELECT checkpoint FROM previous_save WHERE player=?", (player_id,)).fetchone()
        if backup and run:
            saved = decode_checkpoint(backup[0])
            if saved and saved.get("run_id")==run:
                return saved
        return None

    def pending_event(self):
        return self.db.execute("""SELECT e.id,e.payload FROM study_events e
            JOIN participants p ON p.player=e.player AND p.consent=3
            WHERE length(e.payload)>0 ORDER BY e.id LIMIT 1""").fetchone()

    def acknowledge(self, row_id, rejected=False):
        with self.db:
            self.db.execute("UPDATE study_events SET payload=? WHERE id=?", ("" if rejected else None, row_id))

    def study_status(self, player):
        return tuple(self.db.execute("""SELECT count(*) FILTER (WHERE length(payload)>0),
            count(*) FILTER (WHERE payload IS NULL),count(*) FILTER (WHERE payload='')
            FROM study_events WHERE player=?""", (player,)).fetchone())

    def recent_traits(self, player_id, rules=None):
        rows = self.db.execute("SELECT report FROM finished_runs WHERE player_id=? ORDER BY id DESC",
                               (player_id,))
        recent = []
        for row in rows:
            report = readable_report(row[0])
            if not report or not report.get("result",{}).get("traits"):
                continue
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
        runs, omitted = [], 0
        for row in rows:
            report = readable_report(row[0])
            if report is not None and "rooms" in report:
                runs.append(report)
            else:
                omitted += 1
        if omitted and not runs:
            raise ValueError("No readable room history to export. Your profile is unchanged.")
        if not runs:
            raise ValueError("Complete a journey in this version to export playtest data.")
        for run in runs:
            run["rooms"] = [{key: room[key] for key in EXPORT_ROOM_FIELDS if key in room}
                            for room in run["rooms"]]
        folder = Path.cwd()
        if getattr(sys, "frozen", False):
            downloads = Path.home() / "Downloads"
            folder = downloads if downloads.is_dir() else Path.home()
        export_id = self.preference(player_id, "export_id", None)
        if export_id is None:
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO preferences VALUES(?,?,?)",
                                (player_id, "export_id", json.dumps(uuid4().hex)))
            export_id = self.preference(player_id, "export_id", None)
        with NamedTemporaryFile("w", dir=folder, prefix="shroud-playtest-", suffix=".json",
                                encoding="utf8", delete=False) as output:
            summary = {"participant": export_id, "runs": runs}
            if omitted:
                summary["omitted_reports"] = omitted
            json.dump(summary, output, indent=2)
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
                self.db.execute("BEGIN IMMEDIATE")
                key=self.db.execute("UPDATE profile_sequence SET highest=highest+1 WHERE singleton=1 RETURNING highest").fetchone()[0]
                self.db.execute("INSERT INTO players(id,name,name_key) VALUES(?,?,?)",(key,name,name.casefold()))
                return key
        except sqlite3.IntegrityError as error:
            raise ValueError("That name already exists. Use Open profile instead.") from error

    def read(self, player_id):
        row = self.db.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
        if row is None:
            raise SaveConflict("This profile is no longer available.")
        self.recovery_message = ""
        try:
            saved = decode_checkpoint(row["checkpoint"])
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
            backup = self.db.execute("SELECT checkpoint FROM previous_save WHERE player=?", (player_id,)).fetchone()
            try:
                saved = decode_checkpoint(backup[0]) if backup else None
            except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
                saved = None
            # Keep a failed save visible. New journeys must pass the replacement confirmation.
            if saved:
                self.recovery_message = "Damaged checkpoint. Continue from the previous save."
            else:
                saved = {"version": 0}
                self.recovery_message = "Checkpoint damaged. Start a new journey to replace it."
        try:
            result = json.loads(row["last_result"] or "null")
            if not isinstance(result,dict) or not isinstance(result.get("traits",{}),dict):
                result = None
        except (ValueError, TypeError, RecursionError):
            result = None
        return row["revision"], saved, result

    def write(self, player_id, revision, checkpoint, result=None, *, report=None, award=None, study=None, stage_clear=None, mark=None):
        # Save the checkpoint and finished run together so a failed save can be retried.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT checkpoint FROM players WHERE id=? AND revision=?",
                                  (player_id, revision)).fetchone()
            if checkpoint and old and old[0]:
                try:
                    prior = decode_checkpoint(old[0])
                except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
                    prior = None
                if prior and prior.get("run_id") and prior["run_id"] == checkpoint.get("run_id"):
                    self.db.execute("INSERT OR REPLACE INTO previous_save VALUES(?,?)", (player_id, old[0]))
                else:
                    # A fallback can survive repairing this run, never replacing it.
                    backup = self.db.execute("SELECT checkpoint FROM previous_save WHERE player=?", (player_id,)).fetchone()
                    try:
                        previous = decode_checkpoint(backup[0]) if backup else None
                    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
                        previous = None
                    if prior or not previous or previous.get("run_id") != checkpoint.get("run_id"):
                        self.db.execute("DELETE FROM previous_save WHERE player=?", (player_id,))
            else:
                self.db.execute("DELETE FROM previous_save WHERE player=?", (player_id,))
            update = self.db.execute("""UPDATE players SET revision=revision+1, checkpoint=?,
                last_result=coalesce(?,last_result) WHERE id=? AND revision=?""",
                (json.dumps(checkpoint) if checkpoint is not None else None,
                 json.dumps(result) if result is not None else None, player_id, revision))
            if update.rowcount != 1:
                raise SaveConflict("Another window saved this profile. Reopen it to use the newer save.")
            if report and report.get("run_id"):
                first = self.db.execute("INSERT OR IGNORE INTO completed_ids VALUES(?,?)",
                                        (player_id, report["run_id"]))
                if not first.rowcount:
                    report = None
            if report is not None:
                self.db.execute("INSERT INTO finished_runs(player_id,report) VALUES(?,?)",
                                (player_id, json.dumps(report)))
            if report and report.get("chapter") and not report.get("developer"):
                result = report["result"]
                medal = 1 + int(result["deaths"] == 0) + int(result["injuries"] == 0)
                self.db.execute("""INSERT INTO chapter_medals VALUES(?,?,?) ON CONFLICT(player,chapter)
                    DO UPDATE SET best=max(best,excluded.best)""", (player_id, report["chapter"], medal))
                if report["rooms"][-1].get("guided"):
                    self.db.execute("INSERT OR REPLACE INTO preferences VALUES(?,?,?)",
                                    (player_id, "guided_pace", json.dumps(report["next_pace"])))
            if report and not report.get("developer"):
                relics.award(self.db,player_id,report)
            if stage_clear and mark:
                self.db.execute("INSERT OR IGNORE INTO stage_mastery VALUES(?,?)", (player_id, mark))
            if stage_clear:
                self.db.execute("""INSERT INTO stage_medals VALUES(?,?,?,?) ON CONFLICT(player,chapter,stage)
                    DO UPDATE SET best=max(best,excluded.best)""", (player_id, *stage_clear))
            if award:
                self.db.execute("INSERT OR IGNORE INTO seals VALUES(?,?,?,?)", (player_id, *award))
            if study:
                token, event = study
                if token and token == self.participant(player_id):
                    self.db.execute("INSERT OR IGNORE INTO study_events(player,run,room,stage,attempt,payload) VALUES(?,?,?,?,?,?)",
                                    (player_id, event["run_id"], event["room_no"], event["stage"], event["attempt"],
                                     json.dumps(dict(event, participant=token))))
        return revision + 1

    def close(self):
        self.db.close()
