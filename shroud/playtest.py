"""Opt-in room observations. The game thread owns SQLite; the worker only sends HTTPS."""
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from shroud.rewards import REWARDS


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(_NoRedirect()).open


def service_config():
    path = Path(__file__).resolve().parents[1] / "data" / "playtest-service.json"
    try:
        config = json.loads(path.read_text(encoding="utf8"))
        url = os.environ.get("SHROUD_STUDY_URL", config["url"]).rstrip("/")
        key = os.environ.get("SHROUD_STUDY_KEY", config["publishable_key"])
        host = urlparse(url)
        if (host.scheme == "https" and host.hostname and not host.username and not host.password
                and not host.path and not host.query and not host.fragment and re.fullmatch(r"sb_publishable_[A-Za-z0-9_.-]+", key)
                and re.fullmatch(r"https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?", url) and host.port != 0):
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
    if reading.rules == 14:
        metrics["unanswered_hits"] = reading.pressure_counts.get("unanswered_hits", 0)
    if reading.rules >= 15:
        for key in ("early_return", "overlap", "rushed_throw", "timed_throw"):
            metrics[key] = reading.pressure_counts.get(key, 0)
        metrics.update(pace_drops=reading.pace_drops, assisted_taps=reading.assisted_taps)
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
    event = dict(schema=1, run_id=run_id, played_on=datetime.now(timezone.utc).date().isoformat(),
                room_no=world.run_position, room_count=world.run_length,
                stage=stage, attempt=reading.deaths if stage == "death" else 0, rules=reading.rules,
                pace=world.difficulty, layout=reading.layout, biome=reading.biome, trial=reading.trial or "none",
                power=reading.power_pick or "none", metrics=metrics)
    if reading.rules >= 15:
        event.update(chapter=reading.chapter, guided=reading.guided, entry_pace=reading.entry_pace or world.difficulty,
                     platform=reading.platform)
    if reading.rules>=16:
        event.update(boss=reading.boss_kind,aim=reading.aim_mode,consent=2)
        metrics.update(cache_opens=0,seal_purchases=0,gear_changes=0)
    if reading.rules >= 17:
        from shroud.mastery import achieved
        event.update(schema=2, consent=3)
        metrics.update(keys=int(reading.used_keys), mouse=int(reading.used_mouse),
                       boss_cycles=reading.boss_cycles, boss_hits=reading.boss_hits,
                       objective=int(stage == "clear" and achieved(reading)),
                       parries=reading.parries)
    return event


class Delivery:
    def __init__(self, config):
        self.endpoint, self.key = config
        self.results = SimpleQueue()
        self.busy = False
        self.next_check = 0

    def send(self, row_id, payload):
        state = "retry"
        try:
            request = Request(self.endpoint, json.dumps({"event": json.loads(payload)}).encode(),
                              {"Content-Type": "application/json", "apikey": self.key})
            with urlopen(request, timeout=5) as response:
                state = "sent" if 200 <= response.status < 300 else "retry"
        except HTTPError as error:
            state = "rejected" if error.code in (400, 413, 422) else "retry"
        except (TypeError, ValueError, RecursionError):
            state = "rejected"
        except (URLError, OSError):
            state = "retry"
        self.results.put((row_id, state))

    async def send_mobile(self, row_id, payload):
        import asyncio
        from pyodide.http import pyfetch
        state = "retry"
        try:
            response = await asyncio.wait_for(pyfetch(
                self.endpoint, method="POST", body=json.dumps({"event": json.loads(payload)}),
                headers={"Content-Type": "application/json", "apikey": self.key},
                credentials="omit", redirect="error", referrerPolicy="no-referrer"), timeout=5)
            state = ("sent" if response.ok else "rejected" if response.status in (400, 413, 422) else "retry")
        except (TypeError, ValueError, RecursionError):
            state = "rejected"
        except (OSError, TimeoutError):
            state = "retry"
        finally:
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
                if sys.platform == "emscripten":
                    import asyncio
                    asyncio.create_task(self.send_mobile(*row))
                else:
                    Thread(target=self.send, args=tuple(row), daemon=True).start()
