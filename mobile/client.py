"""Browser entry point. JavaScript schedules the same game frames as the desktop."""
import json
import os

import pygame
from js import window
from shroud import relic_menu
from shroud.atlas import stage_status
from shroud.ink import REGIONS
from shroud.campaign import CHAPTERS, MEDALS, chapter_maps
from shroud.assets import BIOME_NAMES, TERRAIN_HELP
from shroud.journey import LABELS, PILLARS, TRIAL_HINTS
from shroud.game import Game
from shroud.save_slots import PlayerSlots


class MobileSlots(PlayerSlots):
    def export_runs(self, player_id):
        path = super().export_runs(player_id)
        try:
            if window.location.protocol == "shroud:" and path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("This report exceeds the iPhone sharing limit of 16 MB.")
            window.shroudExport(path.name, path.read_text())
        finally:
            path.unlink()
        return path


def start():
    global game, slots, frames
    os.chdir("/game")
    pygame.display.init()
    pygame.font.init()
    slots = MobileSlots("/save/players.sqlite3")
    game = Game(title=True, desktop=True, slots=slots)
    game.platform = "ios" if window.location.protocol == "shroud:" else "browser"
    game.world.reading.platform = game.platform
    names = slots.names()
    first_visit = not names
    last_id = slots.preference(0, "last_mobile_player", 0)
    player = last_id if last_id in dict(names) else names[0][0] if names else slots.create("Ninja")
    game.select_profile(player)
    if first_visit and game.menu.study_available:
        game.menu.page = "study_invite"
    game.touch.visible = bool(window.matchMedia("(pointer:coarse)").matches)
    frames = game.frames(fps=0)


def frame():
    if next(frames, False) is False:
        game.save_progress()
        return "closed"
    return game.menu.page if game.menu_open else "game"


def touch(kind, finger, x, y):
    types = {"down": pygame.FINGERDOWN, "move": pygame.FINGERMOTION, "up": pygame.FINGERUP}
    pygame.event.post(pygame.event.Event(types[kind], finger_id=finger, x=x, y=y))


def set_name(name, submit):
    game.menu.name_input = name[:24]
    game.menu.focus = 0
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN if submit else pygame.K_ESCAPE))


def suspend():
    if game.slot_active and not game.menu_open:
        game.menu.page, game.menu.focus = "pause", 0
        game.menu_open = game.paused = True
    game.cancel_combat_input()
    game.save_progress()


def changes():
    return slots.db.total_changes


def menu_view():
    menu = game.menu
    game.html_menu = False
    if not game.menu_open:
        return ""
    page, title, detail = menu.page, "", ""
    if page in relic_menu.PAGES:
        title,detail=relic_menu.TITLES[page],relic_menu.describe(menu)
    elif page == "title":
        title = "Shroud"
        detail = menu.save_location if menu.has_save else f"{len(menu.medals)} of 6 lanterns lit"
    elif page == "trail":
        chapter = menu.trail_selection
        title = CHAPTERS[chapter - 1][0]
        maps = "   ›   ".join(chapter_maps(chapter))
        reward = ("First clear earns 3 extra seals." if chapter == 1 or chapter - 1 in menu.medals
                  else "Light the previous lantern to unlock.")
        if chapter in menu.medals:
            reward = MEDALS[menu.medals[chapter]] + " lantern. Silver for no retries, gold for no injuries."
        detail = f"Chapter {chapter} of 6  ·  {maps}\n{reward}"
        stage = menu.stage_selection
        detail = (f"Stage {stage} · {chapter_maps(chapter)[stage-1]} · {stage_status(menu,chapter,stage)}\n" + reward)
        if menu.trail_pace == "Guided":
            detail += "\nGuided eases retries and helps aim weapon taps. Drag to aim yourself."
    elif page == "difficulty":
        title = "Free journey"
        detail = f"{menu.run_length} maps. Gentle gives you more health and stationary guards."
    elif page in ("complete", "finished"):
        title = "Shrine reached" if page == "complete" else "Journey complete"
        if page == "complete":
            biome = game.biome_override or game.journey.next_biome(game.run_state.index)
            detail = f"Next · {game.world.next_layout} · {BIOME_NAMES[biome]}\n{TERRAIN_HELP[biome]}"
            trial = game.world.reading.next_trial()
            if trial:
                detail += "\n" + TRIAL_HINTS[trial]
        else:
            detail = f"Score {menu.result['score']} / 100    ·    {menu.seals} seals"
        if page == "finished" and menu.result.get("chapter"):
            detail += "\nBest chapter lantern · " + MEDALS[menu.medals.get(menu.result["chapter"], 0)]
    elif page == "stage_done":
        title, detail = "Practice complete", "Your saved journey is unchanged."
    elif page == "pause":
        title, detail = "Paused", game.world.room.data["name"]
    elif page == "retry":
        title, detail = "Try the shrine again", "Your earlier rooms and earned seals are safe."
    elif page in ("sharing", "study_invite"):
        title = "Playtest sharing"
        detail = ("Share future room summaries under a random ID: play date, controls, difficulty, chapter, "
                  "combat counts and score evidence. Your name stays here. Switching off deletes unsent rows. "
                  "A request already in flight may finish.")
        if page == "sharing":
            detail += "\n%d queued   ·   %d delivered   ·   %d rejected" % menu.study_status
    elif page == "profile" and not menu.developer:
        title = "My profile"
        readings = []
        for key, label in zip(PILLARS, LABELS):
            evidence = menu.evidence_label(key)
            line = f"{label}   {menu.traits[key]} / 100" + (f" · {evidence}" if evidence else "")
            if len(menu.rolling) >= 2:
                average = round(sum(run[key] for run in menu.rolling) / len(menu.rolling))
                line += f" · {len(menu.rolling)}-run average {average}"
            readings.append(line)
        detail = "\n".join(readings)
        detail += "\nReadings describe choices in Shroud. A new journey starts at 50."
    elif page == "wardrobe":
        title, detail = "Wardrobe", f"{menu.seals} seals   ·   {menu.completed_rooms} rooms cleared"
    elif page in ("replace_trail", "replace"):
        title, detail = "Replace saved journey?", menu.save_location
    elif page in ("controls_setup","accessibility"):
        title,detail = ("Touch controls","Tap a setting to cycle through its values.") if page=="controls_setup" else ("Accessibility","These preferences stay on this device.")
    elif page == "settings":
        title, detail = "Settings", "Tap a volume to change it."
    elif page == "profiles":
        title, detail = "Local profiles", "Choose who is playing on this device."
    elif page == "controls" and game.touch.visible:
        title = "Controls"
        detail = ("Left stick to move. Tap Slash or Throw to attack, or drag from the button to aim. "
                  "Tap Dash to dodge. Hold it while moving to sprint. Use opens a chest. Burst activates a stored scroll.")
    elif page == "trained":
        title, detail = "Training complete", "The Lantern Trail saves at each shrine."
    elif page == "quit":
        title, detail = "Leave Shroud?", "Your checkpoint stays on this device."
    else:
        return ""
    if menu.developer and page in ("complete", "finished"):
        return ""
    actions = menu.options()
    trail = []
    if page == "trail":
        actions = [action for action in actions if action not in ("Next", "Previous")]
        for n, (name, _) in enumerate(CHAPTERS, 1):
            status = MEDALS[menu.medals.get(n, 0)] if n == 1 or n - 1 in menu.medals else "Locked"
            trail.append([name, status, n == menu.trail_selection, *REGIONS[n-1]["at"]])
    if page == "difficulty":
        actions = ["Fewer maps", "More maps"] + actions
    game.html_menu = True
    return json.dumps([page,title,detail,actions,menu.message,trail,{"motion":menu.reduced_motion,"large":menu.prefs["large"]=="Large","contrast":menu.prefs["contrast"]}])


def preview_chapter(number):
    if game.menu_open and game.menu.page == "trail" and 1 <= number <= len(CHAPTERS):
        game.menu.trail_selection = number
        game.menu.stage_selection = game.menu.saved_stage if number == game.menu.saved_chapter else 1
        game.menu.atlas.locate(number)


def choose(page, label):
    menu = game.menu
    if not game.menu_open or menu.page != page:
        return
    if page == "difficulty" and label in ("Fewer maps", "More maps"):
        menu.run_length = max(1, min(18, menu.run_length + (1 if label == "More maps" else -1)))
    elif label in menu.options():
        menu.focus = menu.options().index(label)
        game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
        if game.player_id is not None and slots.preference(0, "last_mobile_player", 0) != game.player_id:
            slots.set_preference(0, "last_mobile_player", game.player_id)
