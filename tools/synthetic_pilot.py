"""Generate an explicitly synthetic local owner export for report testing. Never uploads."""
import argparse
import csv
import json
from pathlib import Path
from uuid import UUID

from shroud.campaign import load_level
from shroud.game import Sandbox
from shroud.journey import RoomReading
from shroud.level import Room
from shroud.playtest import room_event


def samples():
    """Fixed synthetic calendar, four people, one missing start and one missing outcome."""
    serial = 100
    for person, day, platform, control, pace, stages in (
        (1, 1, "ios", "touch", "gentle", ("enter", "death", "clear")),
        (1, 2, "ios", "touch", "gentle", ("enter", "clear")),
        (2, 1, "desktop", "keys", "demanding", ("enter", "clear")),
        (2, 8, "desktop", "keys", "demanding", ("enter",)),
        (3, 7, "browser", "mouse", "balanced", ("clear",)),
        (4, 8, "browser", "touch", "balanced", ("enter", "death")),
    ):
        serial += 1
        layout = "temple_02" if day == 2 else "training_01"
        num = 3 if day == 2 else 1
        reading = RoomReading(layout, chapter=1, platform=platform, biome="grounds",
                              aim_mode="assisted" if control=="touch" else "manual")
        world = Sandbox(room=Room(load_level(layout)),progress=(num,3),reading=reading,difficulty=pace)
        reading.boss_kind = world.warden.boss if world.warden else "none"
        for stage in stages:
            if stage != "enter":
                setattr(reading, "used_"+control, True)
                reading.seconds_played += 24
                reading.attacks += 3
                reading.actions_used["slash"] = reading.attacks
                reading.melee = reading.attacks
                reading.deaths += stage == "death"
                reading.injuries += stage == "death"
                reading.vote("risk_taking", 1, "synthetic fixture")
            yield dict(room_event(world,str(UUID(int=serial)),stage),participant=str(UUID(int=person)),
                       played_on=f"2026-12-{day:02d}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    path=parser.parse_args().output
    with path.open("x",newline="",encoding="utf8") as out:
        writer=csv.DictWriter(out,fieldnames=["source","event"])
        writer.writeheader()
        for event in samples():
            writer.writerow(dict(source="SYNTHETIC",event=json.dumps(event)))
    print("Synthetic demonstration only. Keep this file outside any real pilot export.")
