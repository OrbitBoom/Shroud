"""Authored layouts and finite random runs, independent of biome and enemy plans."""
import json
import random
from functools import lru_cache
from pathlib import Path
from shroud import settings as S
from shroud.assets import BIOME_THEMES

LEVEL_ROOT = Path(__file__).resolve().parent.parent / "data" / "levels"
LEVEL_IDS = (
    "training_01",
    "temple_01", "temple_02", "temple_04",
    "rooftop_01", "rooftop_02", "rooftop_03",
    "misty_01", "misty_02", "misty_03",
    "autumn_02", "autumn_03", "autumn_04",
    "snow_01", "snow_02", "snow_04",
    "final_01", "final_02",
)
BIOME_IDS = tuple(BIOME_THEMES)
SELECTOR_ROWS = (len(LEVEL_IDS) + 1) // 2
# Paper Walls and the switchbacks break sight lines. The causeways offer firing lanes.
TRIAL_LAYOUTS = {
    "close": ("temple_02", "rooftop_02", "misty_03", "temple_04", "autumn_02"),
    "throw": ("misty_01", "rooftop_01", "snow_01", "rooftop_03", "autumn_03"),
    "regroup": ("misty_01", "snow_01", "temple_01", "rooftop_01"),
}


def load_level(level_id, biome="grounds"):
    """Read fresh neutral layout data; explicitly choose a biome for tools/tests."""
    if level_id not in LEVEL_IDS:
        raise ValueError(f"Unknown level {level_id!r}. Use --list-levels.")
    if biome not in BIOME_IDS:
        raise ValueError(f"Unknown biome {biome!r}. Choose from {BIOME_IDS}.")
    data = json.loads((LEVEL_ROOT / f"{level_id}.json").read_text())
    if data["id"] != level_id:
        raise ValueError(f"Level ID does not match its filename: {level_id}")
    data["biome"] = biome
    return data


class Run:
    """A fixed-length sample without repeated layouts; biome is rolled on scene load."""

    def __init__(self, length=S.RUN_LENGTH, first=None, rng=None, biome=None):
        if not 1 <= length <= len(LEVEL_IDS):
            raise ValueError(f"Run length must be between 1 and {len(LEVEL_IDS)}.")
        if first is not None and first not in LEVEL_IDS:
            raise ValueError(f"Unknown starting level {first!r}.")
        if biome is not None and biome not in BIOME_IDS:
            raise ValueError(f"Unknown biome {biome!r}.")
        self.biome_override = biome
        self.rng = rng if rng is not None else random.Random()
        pool = [level_id for level_id in LEVEL_IDS if level_id != first]
        self.level_ids = tuple(([first] if first else []) + self.rng.sample(pool, length - (1 if first is not None else 0)))
        self.index = 0

    @property
    def current(self):
        return self.level_ids[self.index]

    @property
    def following(self):
        return self.level_ids[self.index + 1] if self.index + 1 < len(self.level_ids) else None

    def plan_next(self, trial):
        """Swap an unused layout into the next slot without changing the run length."""
        if not trial or self.following is None:
            return
        slot = self.index + 1
        if slot == len(self.level_ids) - 1 and self.following.startswith("final_"):
            return  # The finale can host either ward.
        choices = [key for key in TRIAL_LAYOUTS[trial] if key not in self.level_ids[:slot]]
        if choices:
            choice = self.rng.choice(choices)
            route = list(self.level_ids)
            if choice in route:
                route[route.index(choice)] = route[slot]
            route[slot] = choice
            self.level_ids = tuple(route)

    def reserve_finale(self):
        if len(self.level_ids) < 3 or self.current.startswith("final_"):
            return
        route = list(self.level_ids)
        finale = "final_01"
        if finale in route:
            route[route.index(finale)] = route[-1]
        route[-1] = finale
        self.level_ids = tuple(route)

    def load_current(self, biome=None):
        """Roll with Python's random library; independent draws may repeat a biome."""
        return load_level(self.current, biome or self.biome_override or self.rng.choice(BIOME_IDS))


# Fixed landmarks make progress learnable; the patrol and biome can still vary.
CHAPTERS = (
    ("The First Flame", ("training_01", "temple_01", "temple_02")),
    ("Above the City", ("rooftop_01", "rooftop_02", "rooftop_03")),
    ("Across the Reeds", ("misty_01", "misty_02", "misty_03")),
    ("The Last Harvest", ("autumn_02", "autumn_03", "autumn_04")),
    ("Over the Pass", ("snow_01", "snow_02", "snow_04")),
    ("Bells at Dawn", ("temple_04", "final_01", "final_02")),
)
PACES = ("gentle", "balanced", "demanding")
MEDALS = ("Unlit", "Bronze", "Silver", "Gold")


@lru_cache(maxsize=len(CHAPTERS))
def chapter_maps(chapter):
    return tuple(load_level(key)["name"] for key in CHAPTERS[chapter - 1][1])


def guided_pace(rooms):
    """Choose the next starting pace only from fights already completed."""
    last = rooms[-1]
    current = PACES.index(last.pace)
    if last.deaths or last.injuries >= 3:
        return last.pace if last.pace_drops else PACES[max(0, current - 1)]
    recent = rooms[-2:]
    if len(recent) == 2 and all(r.pace == last.pace and r.cleared and r.injuries == 0
                                and r.attacks >= 2 and r.pressure_counts.get("offered", 0) for r in recent):
        return PACES[min(2, current + 1)]
    return last.pace
