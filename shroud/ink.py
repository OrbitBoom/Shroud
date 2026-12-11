"""The Living Ink palette and local art are shared by all game scenes."""
from functools import lru_cache
import json
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parents[1] / "assets/living-ink"
WORLD = json.loads((ROOT / "world.json").read_text())
COLORS = {name: tuple(pygame.Color(value))[:3] for name, value in WORLD["colors"].items()}
REGIONS = WORLD["regions"]


@lru_cache(maxsize=48)
def original(name):
    suffix = "jpg" if name in ("home", "atlas", "wardrobe") else "png"
    return pygame.image.load(str(ROOT / f"{name}.{suffix}"))


@lru_cache(maxsize=96)
def art(name, size, cover=False):
    source = original(name)
    if cover:
        w, h = source.get_size()
        scale = max(size[0] / w, size[1] / h)
        crop = pygame.Rect(0, 0, min(w, round(size[0]/scale)), min(h, round(size[1]/scale)))
        crop.center = (w//2, h//2)
        source = source.subsurface(crop)
    return pygame.transform.smoothscale(source, size)


@lru_cache(maxsize=12)
def shade(size, left, right):
    strip = pygame.Surface((size[0], 1), pygame.SRCALPHA)
    for x in range(size[0]):
        alpha = round(left + (right-left)*x/max(1, size[0]-1))
        strip.set_at((x, 0), (*COLORS["ink"], alpha))
    return pygame.transform.scale(strip, size)
