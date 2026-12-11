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


def rects(menu, options):
    if menu.page == "title" and menu.player_name:
        grid = [pygame.Rect(70, 394, 285, 62), pygame.Rect(367, 394, 216, 62)] + [
            pygame.Rect(70 + i % 5 * 202, 561 + i // 5 * 65, 190, 52)
            for i in range(len(options) - 2)
        ]
        return [
            pygame.Rect(1055, 48, 148, 50) if label == "Seal exchange" else rect
            for label, rect in zip(options, grid)
        ]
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
        surface.blit(art("home", (1280, 800), True), (0, 0))
        surface.blit(shade((970, 800), 220, 0), (0, 0))
        if not menu.reduced_motion:
            fog = soft_art("fog", (330, 100), 55)
            surface.blit(
                fog, (860 + int(42 * math.sin(pygame.time.get_ticks() / 6500)), 578)
            )
        surface.blit(art("crest", (47, 47)), (65, 64))
        text(surface, "THE LANTERN TRAIL", (122, 78), 18, C["gold"])
        surface.blit(art("wordmark", (580, 146)), (64, 117))
        text(
            surface,
            "Follow the light through the mist.",
            (72, 263),
            29,
            C["paper"],
            True,
        )
        n = menu.saved_chapter or min(len(menu.medals) + 1, len(CHAPTERS))
        text(
            surface,
            menu.save_location
            if menu.has_save
            else f"CHAPTER {n}    /    {menu.player_name}",
            (73, 324),
            20,
            C["gold"],
        )
        text(
            surface,
            CHAPTERS[n - 1][0]
            if not menu.has_save or menu.saved_chapter
            else "Free journey",
            (70, 344),
            32,
            C["paper"],
            True,
        )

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
