"""Shared offline typography and deliberately small desktop menu vocabulary."""
from functools import lru_cache
from pathlib import Path
import pygame
from shroud.assets import BIOME_NAMES, TERRAIN_HELP
from shroud.campaign import CHAPTERS, MEDALS, LEVEL_IDS, chapter_maps
from shroud.settings import RUN_LENGTH
from shroud.save_slots import OUTFITS
from shroud.ink import COLORS, art, shade
from shroud.atlas import Atlas, stage_status
from shroud import ink_menu, access
from shroud.journey import PILLARS, LABELS, TRIAL_HINTS, TRIAL_REASONS

INK = (23, 31, 30)
PAPER = (238, 229, 210)
SAGE = (171, 191, 163)
MUTED = (184, 190, 175)
RED = (181, 70, 59)

@lru_cache(maxsize=160)
def outfit_frame(frame, name):
    color = OUTFITS.get(name, OUTFITS["Ink"])[1]
    if color is None:
        return frame
    tinted = frame.copy()
    tinted.fill(tuple(c // 5 for c in color), special_flags=pygame.BLEND_RGB_ADD)
    tinted.fill(color, special_flags=pygame.BLEND_RGB_MULT)
    return tinted

@lru_cache(maxsize=32)
def font(size=22, serif=False):
    name = 'Spectral-Regular.ttf' if serif else 'SourceSans3-Regular.otf'
    return pygame.font.Font(str(Path(__file__).resolve().parents[1] / 'assets/fonts' / name), size)

@lru_cache(maxsize=512)
def rendered(message, size, color, serif=False):
    return font(size, serif).render(message, True, color)

def button(surface, label, rect, focused=False, primary=False):
    amount = float(focused)
    fill = tuple(round(a+(b-a)*amount) for a,b in zip(INK,(46,57,50)))
    pygame.draw.rect(surface, COLORS["gold"] if primary else fill, rect, border_radius=4)
    pygame.draw.rect(surface, SAGE if amount >= .5 else (87, 98, 83), rect, 2 if amount >= .5 else 1)
    size = 22
    while size > 14 and font(size).size(label)[0] > rect.width - 20:
        size -= 1
    text(surface, label, rect.center, size, INK if primary else PAPER, center=True)

DIFFICULTIES = {
    'gentle': ('Gentle', '5 health. Stationary guards and a simple dash.', 1.4, 1.25, .75),
    'balanced': ('Balanced', '4 health. Moving patrols. E handles chests and stored bursts.', 1., 1., 1.),
    'demanding': ('Demanding', '3 health. Faster enemies. Time your stored burst with Q.', .8, .85, 1.15),
}

class Menu:
    def __init__(self, page='title'):
        self.developer = False
        self.page = page
        self.focus = 0
        self.back = 'title'
        self.difficulty = 'balanced'
        self.run_length = RUN_LENGTH
        self.player_name = self.name_input = self.message = ""
        self.players = []
        self.profile_page = 0
        self.profile_reasons = {}
        self.room_changes = {}
        self.evidence = {}
        self.completed_rooms = self.seals = 0
        self.outfit, self.owned = "Ink", {"Ink"}
        self.study_available = self.sharing = False
        self.touch_used = False
        self.medals = {}
        self.trail_selection, self.saved_chapter = 1, 0
        self.trail_pace = "Guided"
        self.atlas = Atlas()
        self.saved_stage = self.stage_selection = 1
        self.stage_marks = {}
        self.study_status = (0, 0, 0)
        self.music_volume = self.effects_volume = 75
        self.has_save = False
        self.save_conflict = False
        self.save_location = ""
        self.last_result = self.result = None
        self.rolling = []
        self.traits = dict.fromkeys(PILLARS, 50)
        self.sound_enabled = False
        self.prefs = access.DEFAULTS.copy()
        self.reduced_motion = False
        self.pointer = (-1,-1)
        self.highlight = {}
        self.last_draw = pygame.time.get_ticks()

    def evidence_label(self, pillar):
        weight = self.evidence.get(pillar)
        if weight is None:
            return ""
        return "Unobserved" if weight == 0 else "Light evidence" if weight < 3 else "Observed"

    def options(self):
        if self.page == "profiles":
            start = self.profile_page * 4
            names = ["Play as " + name for _, name in self.players[start:start + 4]]
            pages = (["Previous profiles"] if start else []) + (["More profiles"] if start + 4 < len(self.players) else [])
            return names + pages + ["New profile", "Quit"]
        if self.page == "title" and self.player_name:
            start = ["Continue journey", "Lantern trail", "New journey"] if self.has_save else ["Start journey", "Lantern trail", "Play"]
            return start + ["My profile", "Tutorial", "Wardrobe", "Settings"] + (["Last result"] if self.last_result else []) + ["Controls", "Switch profile", "Quit"]
        if self.page == "trail":
            chapter = self.trail_selection
            action = "Resume chapter" if self.has_save and chapter == self.saved_chapter else (
                "Replay chapter" if chapter in self.medals else "Start chapter")
            choices = [action] if chapter == 1 or chapter - 1 in self.medals else []
            return choices + ["Stage 1", "Stage 2", "Stage 3"] + (["Practice stage"] if stage_status(self,chapter,self.stage_selection) in (*MEDALS[1:], "Cleared") else []) + ["Previous", "Next", "Pace  ·  " + self.trail_pace, "Back"]
        if self.page == "replace_trail":
            return ["Keep journey", "Start chapter"]
        if self.page == "wardrobe":
            return [name + ("  ·  equipped" if name == self.outfit else "  ·  equip" if name in self.owned
                            else f"  ·  {price} seals") for name, (price, _) in OUTFITS.items()] + ["Back"]
        if self.page in access.OPTIONS:
            return access.choices(self.page,self.prefs) + ["Back"]
        if self.page == "settings":
            return [f"Music   {self.music_volume}%", f"Effects   {self.effects_volume}%", "Sound " + ("on" if self.sound_enabled else "off"),
                    "Reduce motion: " + ("On" if self.reduced_motion else "Off")] + (
                    ["Playtest sharing"] if self.player_name and self.study_available else []) + ["Touch controls","Accessibility","Haptics  ·  "+("On" if self.prefs["haptics"] else "Off"),"Back"]
        if self.page == "sharing":
            return ["Stop sharing" if self.sharing else "Share future rooms", "Back"]
        if self.page == "study_invite":
            return ["Play locally", "Share future rooms"]
        return {
            'stage_done': ['Return to atlas'], 'name': ['Create profile', 'Back'], 'replace': ['Keep journey', 'Start new journey'],
            'replace_layout': ['Keep journey', 'Use selected layout'],
            'profile': ['Back'] + (['Export playtest data'] if self.player_name else []), 'last_result': ['Back'],
            'title': ['Play', 'Tutorial', 'Controls', 'Settings', 'Quit'], 'trained': ['Play', 'Back'],
            'difficulty': ['Gentle', 'Balanced', 'Demanding', 'Back'],
            'pause': ['Resume', 'Techniques', 'Controls', 'Settings', 'Restart level', 'New journey'] +
                     (['Discard changes and switch'] if self.save_conflict else
                      ['Save and switch profile'] if self.player_name else []) + ['Quit'],
            'controls': ['Sound '+('on' if self.sound_enabled else 'off'), 'Toggle fullscreen', 'Reduce motion: '+('On' if self.reduced_motion else 'Off'), 'Back'], 'techniques': ['Back'],
            'complete': ['Continue', 'New journey', 'Quit'],
            'finished': (['Lantern trail'] if self.result and self.result.get('chapter') else ['New journey']) + ['My profile'] + (['Switch profile'] if self.player_name else []) + ['Quit'],
            'retry': ['Retry', 'New journey', 'Quit'],
            'restart': ['Restart level', 'Cancel'], 'quit': ['Quit game', 'Cancel'],
        }[self.page]

    def rects(self):
        options = self.options()
        custom = ink_menu.rects(self, options)
        if custom is not None:
            return custom
        if self.page == "trail":
            locations = {"Previous": (256, 506, 185, 60), "Next": (839, 506, 185, 60), "Back": (640, 615, 240, 54)}
            return [pygame.Rect(locations.get(label, (385, 615, 240, 54) if label.startswith("Pace")
                                              else (460, 506, 360, 60))) for label in options]
        if self.page == "difficulty":
            return [pygame.Rect(150 + i*336, 423, 308, 93) for i in range(3)] + [pygame.Rect(515, 617, 250, 44)]
        if self.page == "profiles":
            rects = []
            for index, label in enumerate(options):
                if label.startswith("Play as "):
                    rects.append(pygame.Rect(274 + index % 2 * 374, 302 + index // 2 * 79, 358, 66))
                elif label in ("More profiles", "Previous profiles"):
                    rects.append(pygame.Rect(732 if label == "More profiles" else 378, 482, 170, 44))
                else:
                    rects.append(pygame.Rect(404 if label == "New profile" else 692, 573,
                                             268 if label == "New profile" else 184, 52))
            return rects
        if self.page == "title" and self.player_name:
            return [pygame.Rect(394, 298, 492, 63)] + [
                pygame.Rect(344 + (i % 2)*306, 397 + (i // 2)*64, 286, 50) for i in range(len(options)-1)]
        if self.page == "controls":
            return [pygame.Rect(440, 534+i*51, 400, 44) for i in range(len(options))]
        if self.page == "wardrobe":
            return [pygame.Rect(360 + i % 2 * 290, 380 + i // 2 * 62, 270, 49) for i in range(4)] + [pygame.Rect(500, 547, 280, 49)]
        if self.page in ("sharing", "study_invite"):
            return [pygame.Rect(425, 470 + i*62, 430, 50) for i in range(len(options))]
        if self.page == "finished":
            return [pygame.Rect(440, 495+i*51, 400, 44) for i in range(len(options))]
        if self.page in ("last_result", "complete", "profile"):
            return [pygame.Rect(440, 548+i*53, 400, 45) for i in range(len(options))]
        if self.page == "name":
            return [pygame.Rect(440, 398+i*64, 400, 52) for i in range(len(options))]
        if len(options) > 5:
            return [pygame.Rect(440, 278+i*53, 400, 45) for i in range(len(options))]
        y = 620 if self.page == 'techniques' else 310
        return [pygame.Rect(440, y+i*64, 400, 52) for i in range(len(options))]

    def length_buttons(self):
        return (pygame.Rect(471, 311, 58, 47), pygame.Rect(751, 311, 58, 47))

    def handle(self, events):
        for event in events:
            if self.page == "trail":
                region = self.atlas.gesture(event)
                if region:
                    return "Region " + str(region)
            if self.page == "difficulty":
                step = 0
                if event.type == pygame.KEYDOWN:
                    step = int(event.key == pygame.K_RIGHT) - int(event.key == pygame.K_LEFT)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    less, more = self.length_buttons()
                    step = int(more.collidepoint(event.pos)) - int(less.collidepoint(event.pos))
                if step:
                    self.run_length = max(1, min(len(LEVEL_IDS), self.run_length + step))
                    continue
            if self.page == "name":
                if event.type == pygame.TEXTINPUT:
                    self.name_input = (self.name_input + event.text)[:24]
                    self.message = ""
                if event.type == pygame.KEYDOWN and event.key == pygame.K_BACKSPACE:
                    self.name_input = self.name_input[:-1]
            if event.type == pygame.MOUSEMOTION: self.pointer = event.pos
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE or (event.key == pygame.K_p and self.page != "name"):
                    return 'back'
                if event.key in (pygame.K_DOWN, pygame.K_TAB): self.focus = (self.focus+1)%len(self.options())
                if event.key == pygame.K_UP: self.focus = (self.focus-1)%len(self.options())
                if event.key == pygame.K_RETURN: return self.options()[self.focus]
                if event.key == pygame.K_m and self.page == 'controls': return "Reduce motion:"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(self.rects()):
                    if rect.collidepoint(event.pos): self.focus=i; return self.options()[i]
        return None

    def draw(self, surface, world, reward_ui=None, portrait=None):
        clear_text(surface)
        surface.fill(INK)
        now = pygame.time.get_ticks()
        if ink_menu.draw(self, surface, world, min(.12,max(.001,(now-self.last_draw)/1000))):
            self.last_draw = now
            return
        if self.page in ("profiles","title","name","finished","complete","retry","stage_done","trained"):
            surface.blit(art("home",(1280,800),True),(0,0))
            surface.blit(shade((1280,800),215,185),(0,0))
        pygame.draw.line(surface, RED, (600, 112), (680, 112), 3)
        titles={'controls_setup':'Touch controls', 'accessibility':'Accessibility', 'stage_done':'Practice complete', 'title':'Shroud', 'difficulty':'Start a journey', 'pause':'Paused',
                'profiles':'Shroud', 'name':'New profile', 'replace':'Start a new journey?',
                'trail':'Lantern trail', 'replace_trail':'Replace saved journey?', 'wardrobe':'Wardrobe', 'settings':'Settings', 'sharing':'Playtest sharing', 'study_invite':'Join the playtest?',
                'replace_layout':'Start on the selected map?',
               'profile':'My profile', 'last_result':'Your last journey',
                'trained':'Training complete', 'controls':'Controls', 'techniques':'Your techniques',
                'restart':'Begin this level again?', 'quit':'Leave the shadows?',
                'complete':'Path cleared', 'finished':'Journey complete', 'retry':'Back to the shadows'}
        text(surface,titles[self.page],(640,175),48,serif=True,center=True)
        subtitle={'trained':'Choose Play when you’re ready for your first journey.', 'title':self.player_name or 'A ninja’s journey', 'difficulty':'Set the number of maps, then choose a pace to begin.',
                  'profiles':'Choose a profile on this device.' if self.players else 'Create a profile to start your journey.',
                  'name':'Enter the name you want to play under.',
                  'replace':'Starting again replaces your current saved journey.', 'replace_trail': self.save_location,
                  'replace_layout':'This replaces your current journey and starts the selected layout.',
                  'pause':DIFFICULTIES[self.difficulty][0], 'restart':'Your upgrades and progress in this level will reset.',
                  'quit':'Your active journey saves on this device.' if self.player_name else 'Quit Shroud?'}.get(self.page,'')
        if self.page == "title" and self.has_save:
            subtitle += "    ·    " + self.save_location
        text(surface,subtitle,(640,244),22,MUTED,center=True)
        if self.page == "trail":
            chapter = self.trail_selection
            points = [(365 + 110 * i, 280) for i in range(len(CHAPTERS))]
            pygame.draw.lines(surface, (95, 105, 92), False, points, 3)
            for number, (x, y) in enumerate(points, 1):
                lit = number in self.medals
                color = (235, 187, 106) if lit else SAGE if number == 1 or number - 1 in self.medals else (91, 98, 89)
                if number == chapter:
                    pygame.draw.circle(surface, PAPER, (x, y), 29, 2)
                pygame.draw.polygon(surface, color, [(x-12,y-11),(x+12,y-11),(x+15,y),(x+10,y+12),(x-10,y+12),(x-15,y)], 0 if lit else 2)
                pygame.draw.line(surface, color, (x-9,y-15), (x+9,y-15), 3)
                pygame.draw.line(surface, color, (x,y+12), (x,y+20), 2)
            text(surface, f"{chapter}. {CHAPTERS[chapter - 1][0]}", (640,352), 38, PAPER, serif=True, center=True)
            text(surface, "   ›   ".join(chapter_maps(chapter)), (640,404), 23, SAGE, center=True)
            if chapter in self.medals:
                hint = MEDALS[self.medals[chapter]] + " lantern   ·   Silver: no retries   ·   Gold: no injuries"
            elif chapter == 1 or chapter - 1 in self.medals:
                hint = "Reach all three shrines to light this lantern and earn 3 extra seals."
            else:
                hint = "Light " + CHAPTERS[chapter - 2][0] + " to open this chapter."
            text(surface, hint, (640,454), 21, MUTED, center=True)
            if self.trail_pace == "Guided":
                text(surface, "Guided adjusts the next patrol and eases retries.", (640,696), 20, MUTED, center=True)
        if self.page == "wardrobe":
            text(surface, f"{self.seals} seals   ·   {self.completed_rooms} rooms cleared", (640,238), 25, SAGE, center=True)
            if portrait is not None:
                preview = self.options()[self.focus].split("  ·")[0]
                surface.blit(outfit_frame(portrait, preview), portrait.get_rect(center=(640, 305)))
            remaining = 3 - self.completed_rooms
            hint = ("Advanced scrolls unlocked" if remaining <= 0 else
                    f"Advanced scrolls after {remaining} more {'room' if remaining == 1 else 'rooms'}")
            text(surface, hint, (640, 625), 20, SAGE, center=True)
            text(surface, "Earn 1 seal per room, plus a finish bonus on journeys of 2 or more.", (640, 657), 19, MUTED, center=True)
        if self.page == "settings":
            text(surface, "Select a volume to cycle between mute and full volume.", (640, 246), 20, MUTED, center=True)
        if self.page in ("sharing", "study_invite"):
            if self.page == "sharing":
                pending, sent, rejected = self.study_status
                text(surface, f"{pending} queued    ·    {sent} delivered    ·    {rejected} rejected", (640, 642), 20, SAGE, center=True)
            for i, line in enumerate(("Help tune difficulty by sharing future room starts, deaths and clears.",
                    "The study receives a random ID, play date, map, difficulty, combat counts and score evidence.",
                    "Your profile name stays on this device. Switching off clears unsent records.",
                    "Records already sent or in transit may remain with the study owner.")):
                text(surface, line, (640, 275 + 38*i), 20, MUTED, center=True)
        if self.page == "profile":
            text(surface, self.player_name, (640, 244), 29, SAGE, serif=True, center=True)
            source = ("Completed journey" if self.back == "finished" else self.save_location if self.has_save
                      else "Last completed journey" if self.last_result else "Starting traits")
            text(surface, source, (640, 284), 22, MUTED, center=True)
            captions = ("Cover, guarding and re-engaging under pressure can count here.",
                        "A change of range against a guard or a new trial can count here.",
                        "Taking an exposed fight, opening distance, cover and route choice count here.")
            for index, (key, label) in enumerate(zip(PILLARS, LABELS)):
                y = 309 + index * 73
                value = self.traits[key]
                text(surface, label, (402, y), 22)
                if key in self.evidence:
                    text(surface, self.evidence_label(key), (274, y), 17, SAGE)
                changes = self.room_changes.get(key, [])
                if changes:
                    trail = ("Last 5 rooms  " if len(changes) > 5 else "Rooms  ") + "  ".join(
                        f"{n:+.1f}".removesuffix(".0") for n in changes[-5:])
                    text(surface, trail, (640, y + 27), 15, MUTED, center=True)
                text(surface, self.profile_reasons.get(key, captions[index]), (640, y + 41), 18, MUTED, center=True)
                pygame.draw.rect(surface, (64, 72, 62), (575, y + 13, 177, 5))
                pygame.draw.rect(surface, SAGE, (575, y + 13, round(177 * value / 100), 5))
                text(surface, f"{value} / 100", (786, y), 22, PAPER)
                if self.rolling:
                    mean = sum(run[key] for run in self.rolling) / len(self.rolling)
                    text(surface, f"Same rules · {len(self.rolling)}-run avg  {mean:.1f}", (890, y), 18, SAGE)
        if self.page == "name":
            rect = pygame.Rect(440, 300, 400, 56)
            pygame.draw.rect(surface, SAGE, rect, 2)
            size = 20 if font(24).size(self.name_input + "│")[0] > 372 else 24
            text(surface, self.name_input + "│", (454, 312), size)
        if self.page in ("finished", "last_result"):
            result = self.last_result if self.page == "last_result" else self.result
            text(surface, f"Final score   {result['score']} / 100", (640, 244), 36, SAGE, serif=True, center=True)
            line = (f"Clearance {result['clear']}/50    ·    Defense {result['defense']}/30"
                    f"    ·    Survival {result['survival']}/20")
            text(surface, line, (640, 299), 22, PAPER, center=True)
            text(surface, f"{result['maps']} maps    ·    {result['injuries']} hits taken    ·    {result['deaths']} deaths",
                 (640, 337), 20, MUTED, center=True)
            if self.player_name and self.page == "finished" and result.get("rules", 0) >= 11 and not self.developer:
                bonus = min(2, result["maps"] - 1)
                award = f"Journey bonus  +{bonus}   ·   " if bonus else "Room cleared   ·   "
                if result.get("chapter"):
                    award = f"Best lantern  {MEDALS[self.medals.get(result['chapter'], 0)]}   ·   "
                text(surface, f"{award}Wallet  {self.seals} seals", (640, 402), 24, SAGE, center=True)
            for i, (key, label) in enumerate(zip(PILLARS, LABELS) if self.developer else ()):
                y = 380 + 46 * i
                text(surface, label, (230, y), 22)
                text(surface, f"{result['traits'][key]}/100", (405, y), 22, SAGE)
                text(surface, result["reasons"][key], (540, y), 21, MUTED)
        if self.page == "complete":
            text(surface, world.room.data["name"], (640, 239), 26, SAGE, center=True)
            for i, (key, label) in enumerate(zip(PILLARS, LABELS) if self.developer else ()):
                text(surface, f"{label}   {self.traits[key]}   ({world.journey.room_changes(key)[-1]:+.1f})",
                     (330 + 305*i, 305), 22, center=True)
            trial = world.reading.next_trial()
            text(surface, f"Next  ·  {world.next_layout}", (640, 375), 29, serif=True, center=True)
            previous = world.journey.rooms[-2].biome if len(world.journey.rooms) > 1 else ""
            biome, reason = world.reading.biome_decision(previous)
            if world.biome_pin:
                biome, reason = world.biome_pin, "manual biome selection"
            text(surface, f"Terrain  ·  {BIOME_NAMES[biome]}", (640, 405), 19, SAGE, center=True)
            if not self.developer:
                text(surface, TERRAIN_HELP[biome], (640, 436), 21, MUTED, center=True)
            if self.developer:
                reading = world.reading
                route = str(reading.branch + 1) if reading.branch is not None else "unseen"
                text(surface, f"Route {route}   ·   Melee {reading.melee}   ·   Throws {reading.throws}   ·   Dodges {reading.dodges}/{reading.aimed_bolts}",
                     (640, 335), 19, MUTED, center=True)
                text(surface, reason[:1].upper() + reason[1:], (640, 507), 20, MUTED, center=True)
                text(surface, TRIAL_REASONS[trial], (640, 434), 22, MUTED, center=True)
            if trial:
                text(surface, TRIAL_HINTS[trial], (640, 470), 22, SAGE, center=True)
        if self.page == 'title' and portrait is not None and len(self.options()) <= 4:
            surface.blit(portrait, portrait.get_rect(center=(640,635)))
        if self.page=='controls':
            lines=['WASD  Move    ·    Mouse  Aim', 'Left click  Slash    ·    Hold to charge',
                   'Right click  Throw    ·    Hold to steady your aim', 'Space  Tap to dash, hold to run',
                   'E  Open a nearby chest    ·    Q  Use your stored burst',
                   'Esc  Pause    ·    F11  Fullscreen', 'Optional: J / K quick attacks · Tab map · F2 level selection']
            if self.difficulty == 'gentle':
                lines = ['WASD  Move    ·    Mouse  Aim', 'Left click  Slash    ·    Right click  Throw',
                         'Space  Dash    ·    E  Open chest', 'Esc  Pause    ·    Tab  Map']
            elif self.difficulty == 'balanced':
                lines[4] = 'E  Open chest or activate stored burst'
            if self.touch_used:
                lines = ["Left stick  Move", "Tap Slash or Throw to attack in the direction you face.",
                         "Drag from a weapon to aim. Release to strike or throw.",
                         "Tap Dash to dodge. Hold it to sprint.", "Use  Open a chest    ·    Burst  Activate a stored power",
                         "Map  View the route    ·    Pause  Open the menu"]
            for i,line in enumerate(lines): text(surface,line,(640,285+i*36),22,center=True)
        if self.page == "profiles" and len(self.players) > 4:
            pages = (len(self.players) + 3) // 4
            text(surface, f"{self.profile_page + 1}   /   {pages}", (640, 504), 19, MUTED, center=True)
        if self.page == "difficulty":
            for label, rect in zip(("−", "+"), self.length_buttons()):
                button(surface, label, rect, rect.collidepoint(self.pointer))
            text(surface, f"{self.run_length} map" + ("s" if self.run_length > 1 else ""), (640, 334), 31,
                 PAPER, serif=True, center=True)
            length_help = "Two or more maps show terrain changes." if self.run_length == 1 else "Three or more maps end with the Bell Warden."
            text(surface, length_help, (640, 378), 19, MUTED, center=True)
            pace = next((i for i, rect in enumerate(self.rects()[:3]) if rect.collidepoint(self.pointer)), self.focus)
            if pace < 3:
                key = list(DIFFICULTIES)[pace]
                text(surface, DIFFICULTIES[key][1], (640, 557), 21, MUTED, center=True)
        if self.page=='techniques':
            from shroud.rewards import REWARDS,RANKS,TECHNIQUE_HELP
            from shroud.reward_ui import value_text, STAT_LABELS
            values=world.rewards.effective()
            for i,(key,r) in enumerate((k,v) for k,v in REWARDS.items() if v.category=='technique' and (world.difficulty != 'gentle' or k in ('reach','sharpening'))):
                x,y=170+(i//4)*520,290+(i%4)*75
                if reward_ui:
                    surface.blit(reward_ui.small_icons[key], (x-34,y+5))
                text(surface,r.name if world.difficulty == 'gentle' else r.name+' '+RANKS[world.rewards.ranks.get(key,0)],(x,y),26)
                text(surface,TECHNIQUE_HELP[key] if world.difficulty == "gentle" else STAT_LABELS[r.stat]+': '+value_text(key,getattr(values,r.stat)),(x,y+32),20,MUTED)
        now = pygame.time.get_ticks()
        blend = min(1., (now-self.last_draw)/100)
        self.last_draw = now
        for i,(label,rect) in enumerate(zip(self.options(),self.rects())):
            target = float(i==self.focus or rect.collidepoint(self.pointer))
            old = self.highlight.get((self.page,i),target)
            amount = target if self.reduced_motion else old+(target-old)*blend
            self.highlight[self.page,i] = amount
            if self.page == "profiles" and label.startswith("Play as "):
                button(surface, label[8:], rect, amount)
                pygame.draw.rect(surface, SAGE if target else (93, 107, 91), (rect.x, rect.y+9, 3, rect.h-18))
            else:
                button(surface,label,rect,amount)
        if self.message:
            text(surface, self.message, (640,714),19,(245,164,135),center=True)
        if not self.touch_used:
            text(surface,'↑ ↓  Choose     Enter  Confirm     Esc  Back',(640,750),20,MUTED,center=True)


# Text is replayed at the window's native resolution after world/art scaling.
TEXT_TARGET = None
TEXT_QUEUE = []

def text(surface, message, pos, size=22, color=PAPER, serif=False, center=False):
    if surface is TEXT_TARGET:
        TEXT_QUEUE.append((str(message),pos,size,tuple(color),serif,center))
    else:
        image = rendered(str(message), size, color, serif)
        surface.blit(image, image.get_rect(center=pos) if center else pos)

def clear_text(surface):
    if surface is TEXT_TARGET: TEXT_QUEUE.clear()
