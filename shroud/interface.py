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
from shroud import ink_menu, access, relic_menu, relics, journal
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
    'demanding': ('Demanding', '3 health. Fast patrols, shorter rests and opening volleys.', .8, .58, 1.15),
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
        self.category,self.preview,self.kind = "Outfit","Ink","Wanderer"
        self.relic_origin = self.purchase_origin = "title"
        self.collection,self.gear = set(relics.DEFAULT.values()),dict(relics.DEFAULT)
        self.grants,self.receipt,self.opened_at = [],None,0
        self.study_available = self.sharing = False
        self.touch_used = False
        self.medals = {}
        self.trail_selection, self.saved_chapter = 1, 0
        self.trail_pace = "Guided"
        self.atlas = Atlas()
        self.insights = True
        self.journal = {}
        self.privacy_origin = "settings"
        self.consent_origin = "sharing"
        self.research_ids = []
        self.visit_pause = False
        self.saved_stage = self.stage_selection = 1
        self.stage_marks = {}
        self.marks = set()
        self.study_status = (0, 0, 0)
        self.music_volume = self.effects_volume = 75
        self.has_save = False
        self.save_conflict = self.save_failed = False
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

    def sound_action(self):
        if self.music_volume == self.effects_volume == 0:
            return "Restore sound"
        return "Sound on" if self.sound_enabled else "Sound off"

    def options(self):
        if self.save_failed and self.page in ("pause","finished","complete","retry"):
            return ["Retry save", "Discard changes and switch"] if not self.save_conflict else ["Discard changes and switch"]
        if self.page=="onboarding":
            return ["Play locally","Practice first","Controls"]
        if self.page=="profile":
            return (["Evidence and history"] if self.insights else []) + ["Back"] + (["Export playtest data"] if self.player_name else [])
        if self.page=="evidence":
            return ["Back"]
        if self.page=="privacy":
            return (["Playtest sharing"] if self.study_available else [])+["Hide insights" if self.insights else "Show insights","Export playtest data","Research deletion IDs","Delete this profile","Back"]
        if self.page=="erase":
            return ["Keep profile","Permanently delete this profile"]
        if self.page=="consent":
            return ["Play locally","I am 18 or older and consent"]
        if self.page=="research_ids":
            return ["Back"]
        if self.page=="pause" and self.visit_pause:
            return ["Resume","Controls","Return to atlas"]
        if self.page in relic_menu.PAGES:
            return relic_menu.options(self)
        if self.page == "profiles":
            start = self.profile_page * 4
            names = ["Play as " + name for _, name in self.players[start:start + 4]]
            pages = (["Previous profiles"] if start else []) + (["More profiles"] if start + 4 < len(self.players) else [])
            return names + pages + ["New profile", "Quit"]
        if self.page == "title" and self.player_name:
            start = ["Continue journey", "Lantern trail", "New journey"] if self.has_save else ["Start journey", "Lantern trail", "Play"]
            return start + ([] if self.has_save else ["Pace  ·  " + self.trail_pace]) + ["My profile", "Tutorial", "Wardrobe", "Relic caches", "Settings"] + (["Last result"] if self.last_result else []) + ["Controls", "Switch profile", "Quit","Seal exchange"]
        if self.page == "trail":
            chapter = self.trail_selection
            action = "Resume chapter" if self.has_save and chapter == self.saved_chapter else (
                "Replay chapter" if chapter in self.medals else "Start chapter")
            choices = [action] if stage_status(self,chapter,self.stage_selection)!="Locked" else []
            return choices + ["Stage 1", "Stage 2", "Stage 3"] + (["Practice stage"] if stage_status(self,chapter,self.stage_selection) in (*MEDALS[1:], "Cleared") else []) + ["Previous", "Next", "Pace  ·  " + self.trail_pace, "Back"]
        if self.page == "replace_trail":
            return ["Keep journey", "Start chapter"]
        if self.page in access.OPTIONS:
            return access.choices(self.page,self.prefs) + ["Back"]
        if self.page == "settings":
            return [f"Music   {self.music_volume}%", f"Effects   {self.effects_volume}%", self.sound_action(),
                    "Reduce motion: " + ("On" if self.reduced_motion else "Off")] + (
                    ["Playtest sharing"] if self.player_name and self.study_available else []) + ["Touch controls","Accessibility",*(["Privacy and saves"] if self.player_name else []),"Haptics  ·  "+("On" if self.prefs["haptics"] else "Off"),"Back"]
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
            'pause': ['Resume'] + (['Save and return home'] if self.player_name else []) + ['Techniques', 'Controls', 'Settings', 'Restart level', 'New journey'] +
                     (['Discard changes and switch'] if self.save_conflict else
                      ['Save and switch profile'] if self.player_name else []) + ['Quit'],
            'controls': [self.sound_action(), 'Toggle fullscreen', 'Reduce motion: '+('On' if self.reduced_motion else 'Off'), 'Back'], 'techniques': ['Back'],
            'complete': ['Continue', 'New journey', 'Quit'],
            'finished': (['Lantern trail'] if self.result and self.result.get('chapter') else ['New journey']) + ['My profile'] + (['Relic caches','Home','Switch profile'] if self.player_name else []) + ['Quit'],
            'retry': ['Retry', 'New journey', 'Quit'],
            'restart': ['Restart level', 'Cancel'], 'quit': ['Quit game', 'Cancel'],
        }[self.page]

    def rects(self):
        options = self.options()
        if self.page in relic_menu.PAGES:
            return relic_menu.rects(self)
        custom = ink_menu.rects(self, options)
        if custom is not None:
            return custom
        if self.page in ("privacy","erase","consent","research_ids","settings","controls_setup","accessibility"):
            return [pygame.Rect(160+(i%2)*492,390+(i//2)*61,460,52) for i in range(len(options))]
        if self.page == "difficulty":
            return [pygame.Rect(150 + i*336, 423, 308, 93) for i in range(3)] + [pygame.Rect(515, 617, 250, 44)]
        if self.page=="onboarding":
            return [pygame.Rect(72+i*251,550,234,58) for i in range(len(options))]
        if self.page=="profiles":
            boxes=[]
            for i,label in enumerate(options):
                if label.startswith("Play as "):
                    boxes.append(pygame.Rect(72+i%2*265,373+i//2*67,249,54))
                elif label in ("Previous profiles","More profiles"):
                    boxes.append(pygame.Rect(72+(155 if label=="More profiles" else 0),511,145,46))
                else:
                    boxes.append(pygame.Rect(72 if label=="New profile" else 343,594 if self.players else 393,250,55))
            return boxes
        if self.page == "controls":
            return [pygame.Rect(440, 534+i*51, 400, 44) for i in range(len(options))]
        if self.page in ("sharing", "study_invite"):
            return [pygame.Rect(425, 470 + i*62, 430, 50) for i in range(len(options))]
        if self.page == "finished":
            return [pygame.Rect(230+i%2*420, 508+i//2*59, 400, 48) for i in range(len(options))]
        if self.page in ("pause", "stage_done"):
            return [pygame.Rect(228+i%2*424, 365+i//2*60, 400, 48) for i in range(len(options))]
        if self.page in ("last_result", "complete", "profile"):
            start = 572 if self.page == "profile" else 548
            return [pygame.Rect(440, start+i*53, 400, 45) for i in range(len(options))]
        if self.page == "name":
            return [pygame.Rect(440, 398+i*64, 400, 52) for i in range(len(options))]
        if len(options) > 5:
            return [pygame.Rect(440, 278+i*53, 400, 45) for i in range(len(options))]
        y = 620 if self.page == 'techniques' else 310
        return [pygame.Rect(440, y+i*64, 400, 52) for i in range(len(options))]

    def draw_opening(self,surface):
        import math
        from shroud.ink import soft_art
        surface.blit(art("home",(1280,800),True),(0,0))
        surface.blit(shade((1280,800),205,30),(0,0))
        if not self.reduced_motion:
            surface.blit(soft_art("fog",(400,105),70),(812+int(35*math.sin(pygame.time.get_ticks()/5800)),582))
        surface.blit(art("crest",(44,44)),(64,60))
        text(surface,"PLAY LOCALLY",(120,73),19,COLORS["gold"])
        surface.blit(art("wordmark",(530,133)),(65,119))
        text(surface,"Welcome to the trail." if self.page=="onboarding" else "Choose your wanderer." if self.players else "Your first journey starts here.",(71,260),34,PAPER,True)
        text(surface,"Progress stays on this device. No account required.",(72,310),23,PAPER)
        if self.page=="onboarding":
            text(surface,"Each chapter has three shrines. Clear a patrol, choose a scroll and find the exit.",(72,387),24,PAPER)
            text(surface,"Practice teaches movement, both weapons, the dash and deflection.",(72,429),23,PAPER)
        for i,(label,rect) in enumerate(zip(self.options(),self.rects())):
            caption=label[8:] if label.startswith("Play as ") else label
            button(surface,caption,rect,i==self.focus or rect.collidepoint(self.pointer),primary=label=="New profile" and not self.players)
        if self.message:
            text(surface,self.message,(70,730),20,COLORS["gold"])
    def privacy_lines(self):
        if self.page=="consent":
            return ["Only invited adults may join the pilot. Sharing is optional.","Random ID, play day, controls, combat, choices, goals, rewards and score evidence. Erased on the daily prune after 90 days.",
                    "No name or raw inputs. Withdrawal removes queued records. Delivered records may remain.","For deletion, send your IDs from Privacy and saves to the contact on your invitation."]
        if self.page=="erase":
            return [f"Remove {self.player_name} from this device?", "Journeys, cosmetics, local research receipts and the upload queue will be erased.",
                    "External exports and records already delivered are separate. This cannot be undone."]
        if self.page=="research_ids":
            return ["Give these private IDs only to the study owner for a deletion request.", *self.research_ids] if self.research_ids else ["No research participation ID on this profile."]
        return ["Journeys and appearances stay on this device.","Participation is optional. Every game feature works without sharing."]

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
                if self.page == "title" and self.player_name and ink_menu.home_focus(self, event.key):
                    continue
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
        if self.page in relic_menu.PAGES:
            relic_menu.draw(self,surface)
            return
        now = pygame.time.get_ticks()
        if ink_menu.draw(self, surface, world, min(.12,max(.001,(now-self.last_draw)/1000))):
            self.last_draw = now
            return
        if self.page in ("profiles","onboarding"):
            self.draw_opening(surface)
            return
        if self.page in ("title","name","finished","complete","retry","stage_done","trained"):
            surface.blit(art("home",(1280,800),True),(0,0))
            surface.blit(shade((1280,800),215,185),(0,0))
        pygame.draw.line(surface, RED, (600, 112), (680, 112), 3)
        titles={'profile':'Wanderer’s Journal','evidence':'Evidence and history','privacy':'Privacy and saves','erase':'Delete this local profile?', 'research_ids':'Research deletion IDs','consent':'Adult playtest pilot','controls_setup':'Touch controls', 'accessibility':'Accessibility', 'stage_done':'Practice complete', 'title':'Shroud', 'difficulty':'Start a journey', 'pause':'Paused',
                'profiles':'Shroud', 'name':'New profile', 'replace':'Start a new journey?',
                'trail':'Lantern trail', 'replace_trail':'Replace saved journey?', 'wardrobe':'Wardrobe', 'settings':'Settings', 'sharing':'Playtest sharing', 'study_invite':'Join the playtest?',
                'replace_layout':'Start on the selected map?',
               'last_result':'Your last journey',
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
        if self.page in ("profile","evidence"):
            for i,line in enumerate(journal.lines(self,self.page=="evidence")):
                text(surface,line,(640,286+49*i),23,PAPER,center=True)
        if self.page in ("privacy","erase","consent","research_ids"):
            for i,line in enumerate(self.privacy_lines()):
                text(surface,line,(640,241+i*32),20,MUTED,center=True)
        if self.page == "name":
            rect = pygame.Rect(440, 300, 400, 56)
            pygame.draw.rect(surface, SAGE, rect, 2)
            size = 20 if font(24).size(self.name_input + "│")[0] > 372 else 24
            text(surface, self.name_input + "│", (454, 312), size)
        if self.page in ("finished", "complete", "stage_done", "pause") and not self.developer:
            from shroud.mastery import progress
            goal = progress(world.reading)
            if goal:
                y = {"finished": 452, "complete": 302, "pause": 288, "stage_done": 320}[self.page]
                text(surface, goal, (640, y), 21, COLORS["gold"], center=True)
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
                waiting = relic_menu.waiting_summary(self)
                text(surface, f"{award}Wallet  {self.seals} seals", (640, 379 if waiting else 402), 24, SAGE, center=True)
                if waiting:
                    text(surface, waiting, (640, 413), 22, COLORS["gold"], center=True)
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
                lines = ["Stick  Move", "Tap Slash or Throw to attack in the direction you face.",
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
TEXT_SCALE = 1.0
HIGH_CONTRAST = False

def text(surface, message, pos, size=22, color=PAPER, serif=False, center=False):
    if size<=32:
        size=round(size*TEXT_SCALE)
    if HIGH_CONTRAST and color in (PAPER,MUTED,SAGE):
        color=(255,255,248)
    if surface is TEXT_TARGET:
        TEXT_QUEUE.append((str(message),pos,size,tuple(color),serif,center))
    else:
        image = rendered(str(message), size, color, serif)
        surface.blit(image, image.get_rect(center=pos) if center else pos)

def clear_text(surface):
    if surface is TEXT_TARGET: TEXT_QUEUE.clear()
