"""Guardian names, poses and recovery times. Legacy fights use these projectile patterns."""

from dataclasses import dataclass
from pygame import Vector2

from shroud.combat import Projectile


@dataclass(frozen=True)
class Pattern:
    name: str
    prefix: str
    hint: str
    windup: float
    recovery: float


PATTERNS = {
    "guardian": Pattern(
        "Iron Guardian",
        "enemy_iron_",
        "Step out of the marked lane. Strike during recovery.",
        1.3,
        2.0,
    ),
    "duelist": Pattern(
        "Chain Duelist",
        "enemy_chain_duelist_",
        "Cross behind the sweep, then close the gap.",
        1.0,
        1.8,
    ),
    "keeper": Pattern(
        "Thorn Keeper",
        "enemy_thorn_",
        "Stand in the gap between the thorn lines.",
        1.35,
        2.1,
    ),
    "warden": Pattern(
        "Bell Warden",
        "enemy_bell_",
        "Move across the first pulse. Wait for the echo.",
        1.2,
        1.85,
    ),
}


def volleys(kind, phase, beat):
    """Delay and angles relative to the announced aim. Warnings use this exact list."""
    side = 1 if beat % 2 else -1
    if kind == "guardian":
        return [(0.0, (0,)), (0.30, (0,))] if phase == 2 else [(0.0, (0,))]
    if kind == "duelist":
        return [
            (i * 0.14, (side * a,))
            for i, a in enumerate((-35, 0, 35) if phase == 1 else (-48, -24, 0, 24, 48))
        ]
    if kind == "keeper":
        gap = 45 * side
        return [
            (
                0.0,
                tuple(
                    a
                    for a in range(-180, 180, 30 if phase == 2 else 45)
                    if abs(a - gap) > 24
                ),
            )
        ]
    return (
        [(0.0, (-16, 0, 16)), (0.46, (-27, -9, 9, 27))]
        if phase == 2
        else [(0.0, (0,)), (0.55, (0,))]
    )


def advance(enemy, dt, can_attack):
    if not enemy.alive or not can_attack:
        enemy.pending.clear()
        return []
    shots = []
    for delay, angles in enemy.pending[:]:
        enemy.pending.remove((delay, angles))
        if delay > dt + 1e-8:
            enemy.pending.append((delay - dt, angles))
            continue
        for angle in angles:
            axis = enemy.aim.rotate(angle)
            shots.append(
                Projectile(
                    enemy.position + axis * 30,
                    axis * enemy.bolt_speed,
                    1,
                    "enemy",
                    900,
                    "bolt",
                    7,
                    source_id=enemy.entity_id,
                )
            )
    return shots


def warning(surface, pos, enemy, color):
    import pygame
    from shroud.ink import art

    kind = enemy.boss
    angles = sorted(
        {
            angle
            for _, group in volleys(kind, enemy.phase, enemy.beat)
            for angle in group
        }
    )
    if kind == "guardian":
        sprite = pygame.transform.rotate(
            art("danger", (190, 40)), -Vector2(1, 0).angle_to(enemy.aim)
        )
        surface.blit(sprite, sprite.get_rect(center=pos + enemy.aim * 104))
    for angle in angles:
        d = enemy.aim.rotate(angle)
        if kind == "duelist":
            for length in range(36, 200, 17):
                pygame.draw.circle(surface, color, pos + d * length, 2)
        else:
            pygame.draw.line(
                surface,
                color,
                pos + d * 30,
                pos + d * (160 if kind == "keeper" else 190),
                2,
            )
    if kind == "warden":
        for radius in (35, 43):
            pygame.draw.circle(surface, color, pos, radius, 1)
