"""Opt-in room observations. The game thread owns SQLite; the worker only sends HTTPS."""
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from shroud.rewards import REWARDS


def service_config():
    path = Path(__file__).resolve().parents[1] / "data" / "playtest-service.json"
    try:
        config = json.loads(path.read_text(encoding="utf8"))
        url = os.environ.get("SHROUD_STUDY_URL", config["url"]).rstrip("/")
        key = os.environ.get("SHROUD_STUDY_KEY", config["publishable_key"])
        host = urlparse(url)
        if (host.scheme == "https" and host.hostname and not host.username and not host.password
                and not host.path and not host.query and not host.fragment and key.startswith("sb_publishable_")):
            return url + "/rest/v1/rpc/submit_shroud_room", key
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def room_event(world, run_id, stage):
    reading = world.reading
    metrics = dict(seconds=round(reading.seconds_played), touch=int(reading.used_touch), attacks=reading.attacks, melee=reading.melee,
                   throws=reading.throws, distant=reading.distant, bolts=reading.aimed_bolts, dodges=reading.dodges,
                   injuries=reading.injuries, deaths=reading.deaths, ward_misses=reading.ward_misses,
                   ward_answered=int(reading.ward_answered), route=reading.branch if reading.branch is not None else -1)
    for key in ("offered", "cover", "guard", "recovery", "counter", "withdrawal", "overcommit"):
        metrics[key] = reading.pressure_counts.get(key, 0)
    if reading.rules >= 14:
        metrics["unanswered_hits"] = reading.pressure_counts.get("unanswered_hits", 0)
    for weapon in ("shuriken", "slash", "dash"):
        metrics["hits_" + weapon] = reading.hits_by_weapon.get(weapon, 0)
    for action in ("slash", "throw", "dash"):
        metrics["used_" + action] = reading.actions_used.get(action, 0)
    metrics["mastery"] = world.mastery
    for key in REWARDS:
        metrics["picked_" + key] = reading.powers_taken.get(key, 0)
    for pillar in ("fortitude", "adaptability", "risk_taking"):
        signed, weight = reading.evidence(pillar)
        metrics[pillar + "_net"] = round(signed, 2)
        metrics[pillar + "_weight"] = weight
    for role in ("ninja", "tank", "skirmisher", "deflector", "warden"):
        metrics["guards_" + role] = sum(e.shooting and e.role == role for e in world.enemies)
    return dict(schema=1, run_id=run_id, played_on=datetime.now(timezone.utc).date().isoformat(),
                room_no=world.run_position, room_count=world.run_length,
                stage=stage, attempt=reading.deaths if stage == "death" else 0, rules=reading.rules,
                pace=world.difficulty, layout=reading.layout, biome=reading.biome, trial=reading.trial or "none",
                power=reading.power_pick or "none", metrics=metrics)


class Delivery:
    def __init__(self, config):
        self.endpoint, self.key = config
        self.results = SimpleQueue()
        self.busy = False
        self.next_check = 0

    def send(self, row_id, payload):
        try:
            request = Request(self.endpoint, json.dumps({"event": json.loads(payload)}).encode(),
                              {"Content-Type": "application/json", "apikey": self.key})
            with urlopen(request, timeout=5) as response:
                state = "sent" if 200 <= response.status < 300 else "retry"
        except HTTPError as error:
            state = "rejected" if error.code in (400, 413, 422) else "retry"
        except (URLError, OSError, ValueError):
            state = "retry"
        self.results.put((row_id, state))

    def pump(self, slots):
        now = monotonic()
        if self.busy:
            try:
                row_id, state = self.results.get_nowait()
            except Empty:
                return
            self.busy = False
            self.next_check = now + (60 if state == "retry" else 0)
            if state != "retry":
                try:
                    slots.acknowledge(row_id, rejected=state == "rejected")
                except sqlite3.Error:
                    self.next_check = now + 5
        if now >= self.next_check:
            self.next_check = now + 5
            try:
                row = slots.pending_event()
            except sqlite3.Error:
                return
            if row is not None:
                self.busy = True
                Thread(target=self.send, args=tuple(row), daemon=True).start()
