"""Desktop layout for the painted home and continuous atlas."""

import math
import pygame
from shroud.ink import art, shade, soft_art, COLORS as C
from shroud.atlas import stage_status
from shroud.campaign import CHAPTERS, MEDALS, chapter_maps

LABELS = {
    "Lantern trail": "World atlas",
    "Play": "Free journey",
    "New journey": "Free journey",
    "My profile": "Wanderer’s journal",
    "Start journey": "Start journey  ›",
    "Continue journey": "Continue journey  ›",
    "Start chapter": "Enter chapter  ›",
}


DOCK = ("atlas", "compass", "relics", "robe", "book")
HOME_ACTIONS = {
    "Lantern trail": ("atlas", "World atlas", "nav-atlas"),
    "Play": ("compass", "Free journey", "nav-compass"),
    "New journey": ("compass", "Free journey", "nav-compass"),
    "Wardrobe": ("robe", "Wardrobe", "nav-robe"),
    "My profile": ("book", "Journal", "nav-book"),
    "Tutorial": ("tutorial", "Tutorial", "nav-scroll"),
    "Controls": ("controls", "Controls", "nav-pad"),
    "Settings": ("settings", "Settings", "nav-sliders"),
    "Last result": ("last", "Last result", ""),
    "Quit": ("quit", "Quit", ""),
    "Start journey": ("play", "Start journey", ""),
    "Continue journey": ("play", "Continue", ""),
}


def destination(menu):
    chapter = menu.saved_chapter or min(len(menu.medals) + 1, len(CHAPTERS))
    if menu.has_save and not menu.saved_chapter:
        return "Free journey", menu.save_location
    stage = menu.saved_stage if menu.has_save else 1
    return f"Chapter {chapter}    /    Shrine {stage} of 3", CHAPTERS[chapter - 1][0]


def home_action(menu, label):
    if label.startswith("Pace"):
        return "pace", "Pace   ·   " + menu.trail_pace + "   ›", ""
    if label == "Seal exchange":
        return "wallet", f"{menu.seals} seals", "crest"
    if label == "Switch profile":
        return "profile", menu.player_name, "player-reed" if menu.outfit == "Reedshade" else "player-ink"
    if label == "Relic caches":
        waiting = sum(not grant["seen"] for grant in menu.grants)
        return "relics", (f"Relics  ·  {waiting}" if waiting else "Relics"), "wanderer-cache"
    return HOME_ACTIONS[label]


def home_rects(menu, options):
    boxes = {
        "profile": (38, 24, 234, 65), "wallet": (750, 24, 145, 65),
        "controls": (905, 24, 125, 65), "settings": (1040, 24, 125, 65),
        "quit": (1175, 24, 76, 65), "tutorial": (58, 495, 160, 58),
        "last": (233, 495, 146, 58), "pace": (903, 573, 322, 56),
        "play": (894, 641, 340, 104)
    }
    for index, key in enumerate(DOCK):
        boxes[key] = (38 + index * 160, 632, 158, 124)
    return [pygame.Rect(boxes[home_action(menu, label)[0]]) for label in options]


def home_focus(menu, key):
    """Use the same positions as mouse input. Prefer the current row or column."""
    directions = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
                  pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
    if key not in directions:
        return False
    dx, dy = directions[key]
    rects = menu.rects()
    origin = rects[menu.focus]
    candidates = []
    for i, rect in enumerate(rects):
        x, y = rect.centerx - origin.centerx, rect.centery - origin.centery
        distance = dx*x + dy*y
        if distance > 0:
            drift = abs(dy*x - dx*y)
            if drift <= distance:
                candidates.append((distance + 2*drift, i))
    if candidates:
        menu.focus = min(candidates)[1]
    return True


def draw_home(menu, surface):
    from shroud.interface import text, font, TEXT_SCALE

    surface.blit(art("home", (1280, 800), True), (0, 0))
    surface.blit(shade((850, 800), 215, 0), (0, 0))
    if not menu.reduced_motion:
        fog = soft_art("fog", (330, 100), 52)
        surface.blit(fog, (805 + round(45 * math.sin(pygame.time.get_ticks() / 6500)), 488))
    for y, height, alpha in ((0, 108, 172), (612, 188, 225)):
        surface.blit(shade((1280, height), alpha, alpha), (0, y))
    pygame.draw.line(surface, (139, 122, 85), (36, 612), (843, 612))
    surface.blit(art("wordmark", (505, 127)), (60, 199))
    route, landmark = destination(menu)
    text(surface, route.upper(), (65, 352), 19, C["gold"])
    size = 43
    while size > 21 and font(round(size * TEXT_SCALE), True).size(landmark)[0] > 610:
        size -= 1
    text(surface, landmark, (62, 385), size, C["paper"], True)
    for index, (action, rect) in enumerate(zip(menu.options(), menu.rects())):
        key, caption, icon = home_action(menu, action)
        focused = index == menu.focus or rect.collidepoint(menu.pointer)
        color, size = C["paper"], 21
        x, y = rect.center
        if key == "play":
            pygame.draw.polygon(surface, C["gold"], [(rect.x+12,rect.top), rect.topright,
                                (rect.right-12,rect.bottom), rect.bottomleft])
            if focused:
                pygame.draw.rect(surface, C["paper"], rect.inflate(8, 8), 2, border_radius=4)
            text(surface, caption + "   ›", rect.center, 32, C["ink"], True, True)
            continue
        if focused:
            pygame.draw.rect(surface, C["jade"], rect, border_radius=7)
            pygame.draw.line(surface, C["gold"], rect.bottomleft, rect.bottomright, 3)
        if key in DOCK:
            dim = 69 if key == "relics" else 43
            image = art(icon, (dim, dim))
            surface.blit(image, image.get_rect(center=(x, y-20)))
            y += 28
        else:
            if key in ("tutorial", "last", "pace"):
                surface.blit(shade(rect.size, 200, 205), rect)
                pygame.draw.rect(surface, C["gold"] if focused else C["jade"], rect, 1, border_radius=4)
            if icon:
                dim = 76 if key == "profile" else 28
                image = art(icon, (dim, dim))
                surface.blit(image, image.get_rect(center=(rect.left+(36 if key=="profile" else 22), y)))
                x += 31 if key == "profile" else 18
            if key in ("pace", "wallet"):
                color = C["gold"]
        width = rect.w - 2 * (x - rect.centerx) - 10
        while size > 16 and font(round(size * TEXT_SCALE)).size(caption)[0] > width:
            size -= 1
        if font(round(size * TEXT_SCALE)).size(caption)[0] > width:
            while caption and font(round(size * TEXT_SCALE)).size(caption+"…")[0] > width:
                caption = caption[:-1]
            caption += "…"
        text(surface, caption, (x, y), size, color, center=True)
    if menu.message:
        text(surface, menu.message, (640, 777), 17, C["gold"], center=True)


def rects(menu, options):
    if menu.page == "title" and menu.player_name:
        return home_rects(menu, options)
    if menu.page == "trail":
        boxes = {
            "Previous": (52, 655, 94, 43),
            "Next": (156, 655, 94, 43),
            "Back": (1080, 704, 148, 50),
            "Practice stage": (755, 704, 190, 50),
        }
        for i in range(3):
            boxes[f"Stage {i+1}"] = (410 + i * 267, 593, 252, 48)
        return [
            pygame.Rect(
                boxes.get(
                    label,
                    (52, 704, 242, 50)
                    if label.startswith("Pace")
                    else (824, 652, 404, 48),
                )
            )
            for label in options
        ]


def draw(menu, surface, world, dt):
    from shroud.interface import text, button

    if (
        menu.page not in ("title", "trail")
        or menu.page == "title"
        and not menu.player_name
    ):
        return False
    if menu.page == "title":
        draw_home(menu, surface)
        return True
    else:
        menu.atlas.draw(surface, menu, dt)
        pygame.draw.rect(surface, C["ink"], (0, 552, 1280, 248))
        chapter = menu.trail_selection
        text(
            surface, f"REGION {chapter}   /   {len(CHAPTERS)}", (52, 567), 17, C["gold"]
        )
        text(surface, CHAPTERS[chapter - 1][0], (50, 596), 33, C["paper"], True)
        for i, name in enumerate(chapter_maps(chapter)):
            text(surface, name, (413 + 267 * i, 561), 21, C["paper"], True)
        status = stage_status(menu, chapter, menu.stage_selection)
        detail = (
            "Light the previous lantern first."
            if status == "Locked" and chapter > 1 and chapter - 1 not in menu.medals
            else "Clear the previous stage in this chapter."
            if status == "Locked"
            else "Practice never replaces your journey."
            if status in (*MEDALS[1:], "Cleared")
            else "Reach three shrines to light the lantern. First clear earns 3 seals."
        )
        from shroud.mastery import label as goal_label
        text(surface, detail, (278, 649), 17, C["muted"])
        if status != "Locked":
            text(surface, goal_label(menu), (278, 676), 18, C["gold"])
        text(surface, f"{len(menu.marks)} / 18 mastery marks", (322, 718), 19, C["paper"])
    for i, (label, rect) in enumerate(zip(menu.options(), menu.rects())):
        caption = (
            f"{menu.seals} seals"
            if label == "Seal exchange"
            else LABELS.get(label, label)
        )
        if label.startswith("Stage "):
            n = int(label[-1])
            caption = f"{n}   {stage_status(menu,menu.trail_selection,n)}"
        button(
            surface,
            caption,
            rect,
            i == menu.focus or rect.collidepoint(menu.pointer),
            primary=(i == 0 and (menu.page == "title" or "chapter" in label)),
        )
    if menu.message:
        text(surface, menu.message, (640, 772), 18, C["gold"], center=True)
    return True
