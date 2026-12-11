"""Static lighting baked into repeating floor variants, dynamic ink marks in scene space."""

import math
from functools import lru_cache
import pygame
from pygame import Vector2

from shroud.assets import ROOT as ASSETS, floor_asset
from shroud.ink import COLORS
from shroud.settings import TILE_SIZE

# Anchor chapters visually even when the director chooses the same terrain twice.
REGIONS = {
    "training": ("temple_lantern", (255, 214, 140)),
    "temple": ("temple_lantern", (250, 205, 131)),
    "rooftop": ("roof_lantern", (162, 216, 239)),
    "misty": ("marsh_lantern_stilted", (166, 222, 213)),
    "autumn": ("autumn_lantern", (251, 163, 74)),
    "snow": ("snow_lantern", (210, 232, 244)),
    "final": ("temple_lantern", (255, 187, 129)),
}


def materials(room):
    """Re-skin ground materials only. Props, tile occupancy and physics stay in Room."""
    if not room.data:
        return "training", room.tiles
    region = room.data["id"].split("_")[0]
    if region not in REGIONS:
        region = "training"
    if room.biome != "grounds" or region == "training":
        return region, room.tiles
    theme = "temple" if region == "final" else region
    return region, {(x, y): floor_asset(theme, material, x, y)
                    for material, left, top, w, h in room.data["floors"]
                    for x in range(left, left + w) for y in range(top, top + h)}


@lru_cache(maxsize=8)
def glow(tint):
    halo = pygame.Surface((224, 224), pygame.SRCALPHA)
    for r in range(112, 1, -3):
        pygame.draw.circle(halo, (*tint, round(85 * (1 - r / 112) ** 2)), (112, 112), r)
    return halo


@lru_cache(maxsize=1)
def courtyard_wash():
    return pygame.image.load(ASSETS/"materials/courtyard-wash.jpg").convert()


def floors(tiles, images, tint):
    """Use a small repeating field of oblique shadow bands. No per-frame pixel loops."""
    n = TILE_SIZE
    # One diagonal across six tiles, clipped by the tile blit.
    shades = []
    for band in range(6):
        layer = pygame.Surface((n, n), pygame.SRCALPHA)
        layer.fill((13, 35, 38, 35))
        for shift in (-6, 0, 6):
            u = (band + shift) * n
            for x, width, alpha in ((0, 94, 22), (108, 16, 19), (140, 30, 20), (195, 7, 14)):
                x -= u
                pygame.draw.polygon(layer, (*tint, alpha),
                                    [(x, 0), (x + width, 0), (x + width + n, n), (x + n, n)])
        shades.append(layer)
    # A painted material spans four tiles. Bake it only on worn earth and stone.
    # Wood, ice, water and the physical collision layers stay as authored.
    wash = courtyard_wash()
    strength = {"floor_earth_01":195,"floor_earth_02":195,"floor_stone_01":156,
                "floor_stone_02":156,"temple_floor_stone":150,"autumn_floor_earth":141,
                "marsh_floor_damp":88}
    variants, result = {}, {}
    for (x, y), name in tiles.items():
        band = (x - y) % len(shades)
        patch = (x % 4, y % 4) if name in strength else None
        key = name, band, patch
        if key not in variants:
            image = images[name, 0].copy()
            if patch:
                wash.set_alpha(strength[name])
                image.blit(wash,(0,0),(patch[0]*n,patch[1]*n,n,n))
            image.blit(shades[band], (0, 0))
            variants[key] = image
        result[x, y] = variants[key]
    return result


def light(renderer, world):
    room = world.room
    halo = glow(renderer.tint)
    for cache in world.caches:
        if not cache.claimed and renderer.camera.visible_rect.inflate(224, 224).collidepoint(cache.position):
            pos = renderer.point(cache.position)
            renderer.scene.blit(halo, halo.get_rect(center=pos))
    if not room.data:
        return
    # A seal rings the shrine, with a break at each cardinal point.
    centre = renderer.point(room.exit_rect.center)
    tint = COLORS["gold"] if world.exit_open else renderer.tint
    if renderer.camera.viewport.inflate(320, 320).collidepoint(centre):
        for i in range(4):
            for radius in (86, 91):
                box = pygame.Rect(0, 0, radius * 2, radius * 2)
                box.center = centre
                pygame.draw.arc(renderer.scene, tint, box, i * math.pi/2 + .09, (i+1)*math.pi/2 - .09, 1)
            d = Vector2(1, 0).rotate(i*90)
            side = d.rotate(90)
            pygame.draw.polygon(renderer.scene, tint, [centre+d*80, centre+d*89+side*5,
                                                        centre+d*99, centre+d*89-side*5], 2)
    if getattr(world, "quiet_fx", False):
        return
    # Drifting leaves move across the floor, never on top of actors or warnings.
    time = world.biome_elapsed
    if room.biome in ("grounds", "bamboo"):
        for i in range(14):
            u = i * 3.7 + time
            p = Vector2((i*257 + time*19 + 12*math.sin(u)) % 1280,
                        (i*131 + time*11 + 6*math.cos(u)) % 800)
            axis = Vector2(math.cos(u)*5, math.sin(u)*4)
            pygame.draw.polygon(renderer.scene, renderer.tint, [p-axis, p+axis.rotate(68)*.52, p+axis, p-axis.rotate(75)*.33])


def warnings(renderer, enemy):
    """Opaque double contours remain visible with colour loss or reduced effects."""
    layer = renderer.mark_layer
    layer.fill((0, 0, 0, 0))
    now = enemy.clock
    for mark in reversed(enemy.marks):
        if now >= mark.at + mark.duration or mark.spent:
            continue
        pos = renderer.point(mark.start) - renderer.camera.viewport.topleft
        hot = now >= mark.at
        next_up = mark.at == min(m.at for m in enemy.marks if now < m.at + m.duration)
        fill = (182, 58, 42, 214 if hot else 159 if next_up else 74)
        border = (255, 246, 210) if next_up else (251, 194, 115)
        ink = (65, 33, 28)
        outer = round(mark.outer)
        if mark.end is not None:
            axis = mark.end - mark.start
            tip = pos + axis
            for radius, colour in ((outer+2, ink), (outer, border), (outer-2, fill)):
                pygame.draw.circle(layer, colour, pos, radius)
                pygame.draw.circle(layer, colour, tip, radius)
                if axis:
                    n = axis.normalize().rotate(90)*radius
                    pygame.draw.polygon(layer, colour, [pos+n, tip+n, tip-n, pos-n])
            if axis:
                d = axis.normalize()
                cross = d.rotate(90) * (outer-5)
                for i in range(18, int(axis.length())-9, 24):
                    mid = pos + d*i
                    pygame.draw.line(layer, border, mid-cross-d*7, mid+cross+d*7, 1)
        else:
            inner = round(mark.inner)
            pygame.draw.circle(layer, fill, pos, outer, outer-inner if inner else 0)
            for r in (inner, outer):
                if r:
                    pygame.draw.circle(layer, ink, pos, r+2, 5)
                    pygame.draw.circle(layer, border, pos, r+1, 2)
            if enemy.boss == "keeper":
                for i in range(8):
                    d = Vector2(1, 0).rotate(i*45)
                    side = d.rotate(90)*6
                    pygame.draw.polygon(layer, border, [pos+d*20-side, pos+d*(outer-6), pos+d*20+side], 2)
            else:
                for i in range(0, 360, 15):
                    d = Vector2(1, 0).rotate(i)
                    pygame.draw.line(layer, border, pos+d*(outer-12), pos+d*(outer-3), 2)
    renderer.scene.blit(layer, renderer.camera.viewport.topleft)
