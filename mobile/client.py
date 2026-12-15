"""Browser entry point. JavaScript schedules the same game frames as the desktop."""
import json
import os

import pygame
from js import window
from shroud import relic_menu, journal, mastery, ink_menu
from shroud.atlas import stage_status
from shroud.ink import REGIONS, WORLD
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
    game.haptic = lambda cue: window.shroudHaptic(cue)
    game.platform = "ios" if window.location.protocol == "shroud:" else "browser"
    game.world.reading.platform = game.platform
    names = slots.names()
    first_visit = not names
    last_id = slots.preference(0, "last_mobile_player", 0)
    if first_visit:
        game.select_profile(slots.create("Ninja"))
    elif last_id in dict(names):
        game.select_profile(last_id)
    elif len(names) == 1 and not last_id:
        game.select_profile(names[0][0])
    if first_visit:
        game.menu.page = "study_invite" if game.menu.study_available else "onboarding"
    game.touch.visible = bool(window.matchMedia("(pointer:coarse)").matches)
    frames = game.frames(fps=0)


def frame():
    if next(frames, False) is False:
        game.save_progress()
        return "closed"
    if game.menu_open:
        return game.menu.page
    return "overlay" if game.choice or game.map_open or game.selecting else "game"


def viewport(width,height,pixels,compact):
    bounds=(max(0.,(800-height/pixels)/2),min(800.,(800+height/pixels)/2),pixels) if compact and pixels>0 else None
    if bounds!=game.touch.mobile_layout:
        game.touch.mobile_layout=bounds
        game.cancel_combat_input()
        game.touch.configure(game.menu.prefs)
    game.world.mobile_layout=bounds


def touch(kind, finger, x, y):
    types = {"down": pygame.FINGERDOWN, "move": pygame.FINGERMOTION, "up": pygame.FINGERUP}
    pygame.event.post(pygame.event.Event(types[kind], finger_id=finger, x=x, y=y))


def set_name(name, submit):
    game.menu.name_input = name[:24]
    game.menu.focus = 0
    game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN if submit else pygame.K_ESCAPE)])
    slots.set_preference(0, "last_mobile_player", game.player_id or -1)
    return game.menu.message


def suspend():
    if pygame.mixer.get_init():
        pygame.mixer.pause()
    if not game.menu_open:
        game.menu.page, game.menu.focus = "pause", 0
        game.menu.visit_pause = bool(game.stage_visit)
        game.menu_open = game.paused = True
    game.cancel_combat_input()
    game.save_progress()


def wake():
    if game.audio and game.audio.enabled and pygame.mixer.get_init():
        pygame.mixer.unpause()


def changes():
    return slots.db.total_changes


def scroll_options():
    """Build the accessible card actions from the same fixed offers and stats as desktop."""
    from shroud.rewards import REWARDS, TECHNIQUE_HELP
    from shroud.reward_ui import STAT_LABELS, value_text
    choice, rewards = game.choice, game.world.rewards
    if choice.replacing:
        old = REWARDS[rewards.stored].name
        new = REWARDS[choice.cache.offers[choice.selected]].name
        return f"Replace {old} with {new}?", {"Replace burst": pygame.K_RETURN, "Back": pygame.K_ESCAPE}, []
    technique = choice.cache.category == "technique"
    detail = ("Choose a technique for the rest of this journey." if technique else
              "One use, ten seconds. " + ("Activates when a guard aims." if game.world.difficulty == "gentle"
                                          else "Tap Burst when ready."))
    cards, keys = [], {}
    for i, key in enumerate(choice.cache.offers):
        reward = REWARDS[key]
        caption = reward.description
        if technique:
            before, after = rewards.preview(key)
            caption = (f"{TECHNIQUE_HELP[key]}\n{STAT_LABELS[reward.stat]}  "
                       f"{value_text(key, before)} → {value_text(key, after)}")
        keys[reward.name] = pygame.K_1 + i
        cards.append([reward.name, caption, choice.selected == i])
    if choice.selected is not None:
        keys["Take scroll"] = pygame.K_RETURN
    keys["Back"] = pygame.K_ESCAPE
    return detail, keys, cards


def menu_view():
    menu = game.menu
    game.html_menu = False
    access = {"motion": menu.reduced_motion, "large": menu.prefs["large"] == "Large", "contrast": menu.prefs["contrast"]}
    if not game.menu_open:
        if game.choice:
            detail, keys, cards = scroll_options()
            return json.dumps(["scroll", "Choose a scroll" if cards else "Replace burst", detail, list(keys),
                               game.choice.message, [], access, {"scrolls": cards}])
        return ""
    page, title, detail = menu.page, "", ""
    if page in relic_menu.PAGES:
        title,detail=relic_menu.TITLES[page],relic_menu.describe(menu)
    elif page == "title":
        title = "Shroud"
        detail = ink_menu.destination(menu)[0]
    elif page == "trail":
        chapter = menu.trail_selection
        title = CHAPTERS[chapter - 1][0]
        reward = ("First clear earns 3 extra seals." if chapter == 1 or chapter - 1 in menu.medals
                  else "Light the previous lantern to unlock.")
        if chapter in menu.medals:
            reward = MEDALS[menu.medals[chapter]] + " lantern. Silver for no retries, gold for no injuries."
        stage = menu.stage_selection
        detail = (f"Stage {stage} · {chapter_maps(chapter)[stage-1]} · {stage_status(menu,chapter,stage)}\n" + reward)
        if menu.trail_pace == "Guided":
            detail += " Guided pace."
        if stage_status(menu,chapter,stage) != "Locked":
            detail += "\n" + mastery.label(menu)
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
        if page == "finished" and (waiting := relic_menu.waiting_summary(menu)):
            detail += "\n" + waiting
    elif page == "onboarding":
        title, detail = "Your first journey", "Move with the left stick. Tap the blade up close or throw a star from a distance. Clear the patrol to light the shrine."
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
    elif page in ("profile","evidence"):
        title="Wanderer’s Journal" if page=="profile" else "Evidence and history"
        detail="\n".join(journal.lines(menu,page=="evidence"))
    elif page in ("privacy","erase","consent","research_ids"):
        title={"privacy":"Privacy and saves","erase":"Delete this profile?","consent":"Adult playtest pilot","research_ids":"Research deletion IDs"}[page]
        detail="\n".join(menu.privacy_lines())
    elif page == "wardrobe":
        title, detail = "Wardrobe", f"{menu.seals} seals   ·   {menu.completed_rooms} rooms cleared"
    elif page in ("replace_trail", "replace"):
        title, detail = "Replace saved journey?", menu.save_location
    elif page in ("controls_setup","accessibility"):
        title,detail = ("Touch controls","Tap a setting to cycle through its values.") if page=="controls_setup" else ("Accessibility","These preferences stay on this device.")
    elif page == "settings":
        title, detail = "Settings", "Sound, touch, accessibility and local privacy."
    elif page == "profiles":
        title, detail = "Local play", "Use your saved name or create a profile on this device."
    elif page == "controls":
        title = "Controls"
        detail = ("Move with the round stick. Tap Slash or Throw to attack, or drag from the button to aim. "
                  "Tap Dash to dodge. Hold it while moving to sprint. Use opens a chest. Burst activates a stored scroll.")
        if not game.touch.visible:
            detail = "WASD or arrows to move. J to slash, K to throw, Space to dash, E to take a scroll. Escape pauses."
    elif page == "last_result":
        result = menu.last_result or {}
        title = "Last journey"
        detail = f"Score {result.get('score', 0)} / 100   ·   {result.get('maps', 0)} maps"
    elif page == "restart":
        title, detail = "Restart stage?", "This resets your progress in the current room."
    elif page == "trained":
        title, detail = "Training complete", "The Lantern Trail saves at each shrine."
    elif page == "quit":
        title, detail = "Leave Shroud?", "Your checkpoint stays on this device."
    else:
        return ""
    if menu.developer and page in ("complete", "finished"):
        return ""
    actions = menu.options()
    if page in ("complete", "finished", "stage_done", "pause"):
        goal = mastery.progress(game.world.reading)
        if goal:
            detail += "\n" + goal
    trail = []
    if page == "profiles":
        actions = [a for a in actions if a != "Quit"]
    if page == "trail":
        actions = [action for action in actions if action not in ("Next", "Previous")]
        for n, (name, _) in enumerate(CHAPTERS, 1):
            status = MEDALS[menu.medals.get(n, 0)] if n == 1 or n - 1 in menu.medals else "Locked"
            trail.append([name, status, n == menu.trail_selection, *REGIONS[n-1]["at"]])
    if page == "difficulty":
        actions = ["Fewer maps", "More maps"] + actions
    game.html_menu = True
    presentation={}
    if page in relic_menu.PAGES:
        presentation=relic_menu.presentation(menu)
    elif page=="trail":
        presentation={"atlasSize":WORLD["size"]}
    elif page=="title":
        actions = [action for action in actions if action != "Quit"]
        presentation = {"landmark": ink_menu.destination(menu)[1],
                        "home": [ink_menu.home_action(menu, action) for action in actions]}
    return json.dumps([page,title,detail,actions,menu.message,trail,access,presentation])


def preview_chapter(number):
    if game.menu_open and game.menu.page == "trail" and 1 <= number <= len(CHAPTERS):
        game.menu.trail_selection = number
        game.menu.stage_selection = game.menu.saved_stage if number == game.menu.saved_chapter else 1
        game.menu.atlas.locate(number)


def choose(page, label):
    menu = game.menu
    if page == "scroll" and game.choice and not game.menu_open:
        _, keys, _ = scroll_options()
        if label in keys:
            game.reward_input([pygame.event.Event(pygame.KEYDOWN, key=keys[label], from_touch=True)])
        return
    if not game.menu_open or menu.page != page:
        return
    if page == "difficulty" and label in ("Fewer maps", "More maps"):
        menu.run_length = max(1, min(18, menu.run_length + (1 if label == "More maps" else -1)))
    elif label in menu.options():
        menu.focus = menu.options().index(label)
        game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
        if menu.page == "profiles":
            slots.set_preference(0, "last_mobile_player", -1)
        if game.player_id is not None and slots.preference(0, "last_mobile_player", 0) != game.player_id:
            slots.set_preference(0, "last_mobile_player", game.player_id)
