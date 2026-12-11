"""One map in Figma world coordinates. Dragging moves the camera, never the pins."""

import math
import pygame

from shroud.campaign import CHAPTERS, MEDALS, chapter_maps
from shroud.ink import WORLD, COLORS as C, REGIONS, art, shade

VIEW = pygame.Rect(0, 0, 1280, 552)
SCALE = 1.68
ROMAN = ("I", "II", "III", "IV", "V", "VI")


def stage_status(menu, number, stage):
    best = menu.stage_marks.get((number, stage))
    if best is not None:
        return MEDALS[best]
    if number in menu.medals:
        return "Cleared"
    if number > 1 and number - 1 not in menu.medals:
        return "Locked"
    if number == menu.saved_chapter and stage <= menu.saved_stage:
        return "Checkpoint" if stage == menu.saved_stage else "Cleared"
    return "Ready" if stage == 1 else "Locked"


class Atlas:
    def __init__(self):
        self.offset = self.target = self.speed = 0.0
        self.drag = None
        self.dragged = False
        self.last = 0
        self.glow = 0.0
        self.limit = max(0.0, WORLD["size"][0] * SCALE - VIEW.width)

    def locate(self, chapter, instant=False):
        x = REGIONS[chapter - 1]["at"][0] * SCALE
        self.target = max(0.0, min(self.limit, x - VIEW.width * 0.46))
        self.speed = 0.0
        self.drag = None
        if instant:
            self.offset = self.target

    def pos(self, region):
        x, y = region["at"]
        return (round(x * SCALE - self.offset), round(y * SCALE - 84))

    def gesture(self, event):
        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and VIEW.collidepoint(event.pos)
        ):
            self.drag = (event.pos[0], self.offset)
            self.dragged = False
            self.speed = 0.0
            self.last = pygame.time.get_ticks()
        elif event.type == pygame.MOUSEMOTION and self.drag:
            x, origin = self.drag
            now = pygame.time.get_ticks()
            self.dragged |= abs(event.pos[0] - x) > 7
            dest = max(0.0, min(self.limit, origin + x - event.pos[0]))
            self.speed = max(
                -1500.0,
                min(1500.0, (dest - self.offset) * 1000 / max(12, now - self.last)),
            )
            self.offset = self.target = dest
            self.last = now
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.drag:
            self.drag = None
            if self.dragged:
                self.target = min(self.limit, max(0.0, self.offset + self.speed * 0.14))
            else:
                for r in REGIONS:
                    x, y = self.pos(r)
                    if pygame.Rect(x - 88, y - 28, 176, 80).collidepoint(event.pos):
                        return r["chapter"]
        return None

    def draw(self, surface, menu, dt):
        from shroud.interface import text

        if not self.drag:
            self.offset += (self.target - self.offset) * (
                1 if menu.reduced_motion else 1 - math.exp(-12 * dt)
            )
        self.glow = max(0.0, self.glow - dt)
        surface.set_clip(VIEW)
        size = tuple(round(x * SCALE) for x in WORLD["size"])
        xy = (-round(self.offset), -84)
        surface.blit(art("atlas", size, True), xy)
        surface.blit(art("path", size), xy)
        for r in REGIONS:
            n = r["chapter"]
            x, y = self.pos(r)
            locked = n > 1 and n - 1 not in menu.medals and n not in menu.medals
            if locked:
                surface.blit(art("fog", (264, 146)), (x - 132, y - 66))
        for i, r in enumerate(REGIONS):
            n = r["chapter"]
            x, y = self.pos(r)
            if not -90 < x < VIEW.right + 90:
                continue
            status = (
                "Lit"
                if n in menu.medals
                else "Ready"
                if n == 1 or n - 1 in menu.medals
                else "Locked"
            )
            color = (
                C["muted"]
                if status == "Locked"
                else C["gold"]
                if status == "Lit"
                else C["paper"]
            )
            pygame.draw.circle(surface, C["ink"], (x, y), 23)
            pygame.draw.circle(surface, color, (x, y), 24, 2)
            if n == menu.trail_selection:
                pygame.draw.circle(surface, C["gold"], (x, y), 29, 2)
                if self.glow and not menu.reduced_motion:
                    pygame.draw.circle(
                        surface, C["paper"], (x, y), round(30 + (1 - self.glow) * 12), 1
                    )
            surface.blit(
                art(
                    "lantern-locked" if status == "Locked" else "lantern-ready",
                    (23, 27),
                ),
                (x - 11, y - 14),
            )
            label = f"{ROMAN[i] if i<len(ROMAN) else n}   {CHAPTERS[i][0]}"
            box = pygame.Rect(x - 98, y + 31, 196, 31)
            pygame.draw.rect(surface, C["ink"], box, border_radius=3)
            text(surface, label, box.center, 19, color, center=True)
        surface.set_clip(None)
        pygame.draw.rect(surface, C["ink"], (26, 22, 275, 82), border_radius=4)
        text(surface, "WORLD ATLAS", (44, 31), 16, C["gold"])
        text(surface, "Lantern Trail", (43, 50), 34, C["paper"], True)
        text(
            surface,
            "Drag the landscape  ·  select a lantern",
            (640, 526),
            19,
            C["paper"],
            center=True,
        )
