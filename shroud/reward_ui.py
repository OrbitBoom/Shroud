from shroud import interface as UI
"""Power-up presentation and shared hitboxes. Drawing never advances game state."""
import pygame
from shroud.assets import ROOT
from shroud.rewards import REWARDS, RANKS, TECHNIQUE_HELP, nearby_cache

INK = UI.INK
PAPER = (238, 229, 210)
MINT = UI.SAGE
MUTED = UI.MUTED
CONFIRM_RECT = pygame.Rect(672, 638, 250, 44)
CANCEL_RECT = pygame.Rect(358, 638, 250, 44)
STAT_LABELS = {"slash_damage": "Slash damage", "slash_reach": "Slash reach",
               "charge_time": "Full charge", "dash_cooldown": "Dash cooldown",
               "throw_cooldown": "Throw cooldown", "shuriken_range": "Shuriken range",
               "echo_lifetime": "Echo wait", "parry_window": "Opening parry"}


def card_rects():
    return (pygame.Rect(256, 224, 336, 352), pygame.Rect(688, 224, 336, 352))


def value_text(key, value):
    stat = REWARDS[key].stat
    if stat == "slash_damage":
        return str(round(value))  # Matches the quick slash's integer damage.
    if stat in ("slash_reach", "shuriken_range"):
        return f"{value:g} px"
    return f"{value:.4f}".rstrip("0").rstrip(".") + " s"


def bonus_text(key, rank):
    reward = REWARDS[key]
    if not rank:
        return "Base"
    bonus = reward.bonuses[rank - 1]
    return f"{bonus:+g} s" if reward.additive else f"{bonus * 100:+g}%"


class RewardUI:
    def __init__(self):
        self.font = UI.font(22)
        self.small = UI.font(20)
        self.title = UI.font(38, True)
        self.images = {}
        sizes = {"ui_scroll_card_background": (336, 352), "ui_selection_border": (352, 368),
                 "interaction_indicator": (24, 24), "scroll_technique_sealed": (18, 18),
                 "scroll_burst_sealed": (18, 18)}
        sizes.update({f"icon_{key}": (72, 72) for key in REWARDS})
        sizes.update({name: (64, 64) for name in (
            "cache_closed", "cache_available", "cache_empty", "cache_shadow",
            *(f"cache_opening_{i:02}" for i in range(1, 5)))})
        for name, size in sizes.items():
            source = pygame.image.load(ROOT / "powerups" / f"{name}.png").convert_alpha()
            self.images[name] = pygame.transform.smoothscale(source, size)
        from shroud.ink import art
        for key in ("reach","rapid_throw","footwork","parry","haste"):
            self.images["icon_"+key]=art(key.replace("_","-"),(72,72))
        self.small_icons = {key: pygame.transform.smoothscale(self.images[f"icon_{key}"], (24, 24)) for key in REWARDS}

    def text(self, screen, text, position, color=PAPER, font=None, center=False):
        chosen = font or self.font
        size = 38 if chosen is self.title else 20 if chosen is self.small else 22
        UI.text(screen, text, position, size, color, chosen is self.title, center)

    def wrapped(self, screen, text, rect, color=INK):
        line, y = "", rect.y
        for word in text.split():
            candidate = f"{line} {word}".strip()
            if self.font.size(candidate)[0] > rect.width and line:
                self.text(screen, line, (rect.x, y), color)
                y += 23
                line = word
            else:
                line = candidate
        self.text(screen, line, (rect.x, y), color)

    def cache(self, screen, cache, world, camera):
        point = camera.world_to_scene(cache.position)
        # All 256-square exports keep their full canvas and exactly this anchor.
        rect = self.images["cache_closed"].get_rect(center=(point.x, point.y - 15))
        available = cache.available(world)
        accent = UI.COLORS["gold"] if cache.category == "technique" else MINT
        if available:
            ring = pygame.Rect(0, 0, 70, 27)
            ring.center = point
            pygame.draw.ellipse(screen, INK, ring, 5)
            pygame.draw.ellipse(screen, accent, ring, 2)
        screen.blit(self.images["cache_shadow"], rect)
        if cache.claimed:
            name = "cache_empty"
        elif cache.opening > 0:
            frame = min(4, 1 + int((.4 - cache.opening) / .1))
            name = f"cache_opening_{frame:02}"
        elif cache.offers:
            name = "cache_opening_04"
        else:
            name = "cache_available" if cache.available(world) else "cache_closed"
        screen.blit(self.images[name], rect)
        if not cache.claimed:
            seal = self.images[f"scroll_{cache.category}_sealed"]
            screen.blit(seal, seal.get_rect(center=(point.x, point.y + 12)))
        if available:
            near = cache is nearby_cache(world)
            action = "Tap" if getattr(world, "touch_mode", False) else "E"
            label = cache.category.title() + " scroll"
            if near:
                label = f"{action}  ·  {label}"
            panel = pygame.Rect((0, 0), self.small.size(label))
            panel.inflate_ip(20, 9)
            # Keep the lesson prompt clear of the player on the spawn side.
            panel.center = (point.x, point.y + 37 if world.player.position.y <= cache.position.y else point.y - 63)
            pygame.draw.rect(screen, INK, panel, border_radius=7)
            if near:
                pygame.draw.rect(screen, accent, panel, 2, border_radius=7)
            self.text(screen, label, panel.center, accent, self.small, True)

    def status(self, screen, world, paused=False):
        rewards = world.rewards
        if not rewards.ranks and not (rewards.active or rewards.stored or rewards.expired_time):
            return
        pygame.draw.rect(screen, INK, (0, 688, 1280, 65))
        pygame.draw.line(screen, (82, 96, 81), (32, 690), (1248, 690))
        for i, (key, rank) in enumerate(rewards.ranks.items()):
            x, y = 32 + (i % 4) * 190, 696 + (i // 4) * 27
            screen.blit(self.small_icons[key], (x, y))
            UI.text(screen, f"{REWARDS[key].name} {RANKS[rank]}", (x+30, y), 18, PAPER)
        x = 804
        key = rewards.active or rewards.stored
        if key:
            screen.blit(self.small_icons[key], (x, 699))
            activation = {"gentle": "Auto", "balanced": "E", "demanding": "Q"}[world.difficulty]
            if getattr(world, "touch_mode", False) and world.difficulty != "gentle":
                activation = "Burst"
            if rewards.active:
                label = f"{REWARDS[key].name}   ·   {rewards.remaining:.1f}s"
                if paused:
                    label += "   ·   Paused"
                pygame.draw.rect(screen, (67, 78, 69), (x+32, 730, 170, 3))
                pygame.draw.rect(screen, MINT, (x+32, 730, round(170*rewards.remaining/10), 3))
                if rewards.stored:
                    UI.text(screen, f"Stored: {REWARDS[rewards.stored].name}", (x+215, 724), 17, PAPER)
                if key == "flow":
                    next_move = {"slash": "Throw next", "throw": "Slash next"}.get(rewards.flow_previous, "Alternate attacks")
                    UI.text(screen, next_move, (x+215, 697), 18, MINT)
            else:
                label = f"{REWARDS[key].name}   ·   {activation} to use" if activation != "Auto" else f"{REWARDS[key].name}   ·   Automatic"
            UI.text(screen, label, (x+32, 696), 22, MINT)
        elif rewards.expired_time > 0:
            UI.text(screen, f"{REWARDS[rewards.expired].name} expired", (x, 698), 20, MUTED)

    def button(self, screen, rect, text, enabled=True):
        pygame.draw.rect(screen, MINT if enabled else (76, 91, 83), rect, border_radius=4)
        self.text(screen, text, rect.center, INK if enabled else PAPER, center=True)

    def overlay(self, screen, world, choice):
        UI.clear_text(screen)
        shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        shade.fill((12, 22, 23, 225))
        screen.blit(shade, (0, 0))
        rewards = world.rewards
        self.text(screen, "Choose a scroll", (640, 142), font=self.title, center=True)
        category = choice.cache.category
        instruction = "Equip one technique. It carries to the next map." if category == "technique" else "Store one burst for a ten-second effect."
        self.text(screen, instruction, (640, 184), MUTED, center=True)
        for index, (key, rect) in enumerate(zip(choice.cache.offers, card_rects())):
            definition = REWARDS[key]
            screen.blit(self.images["ui_scroll_card_background"], rect)
            if rect.collidepoint(getattr(self, "pointer", pygame.mouse.get_pos())):
                pygame.draw.rect(screen, MINT, rect.inflate(6,6), 1)
            if choice.focused == index:
                pygame.draw.rect(screen, PAPER, rect.inflate(12,12), 2)
            if choice.selected == index:
                screen.blit(self.images["ui_selection_border"], rect.inflate(16, 16))
            icon = self.images[f"icon_{key}"]
            screen.blit(icon, icon.get_rect(center=(rect.centerx, rect.y + 84)))
            paper = pygame.Rect(rect.x+17, rect.y+125, rect.w-34, 210)
            pygame.draw.rect(screen, (230, 220, 190), paper, border_radius=3)
            self.text(screen, f"{index + 1}  {definition.name}", (rect.centerx, rect.y + 150), INK, center=True)
            if definition.category == "technique":
                rank = rewards.ranks.get(key, 0)
                current, upgraded = rewards.preview(key)
                self.wrapped(screen, TECHNIQUE_HELP[key], pygame.Rect(rect.x+37, rect.y+176, 262, 65))
                self.text(screen, STAT_LABELS[definition.stat], (rect.centerx, rect.y+249), INK, self.small, True)
                self.text(screen, f"{value_text(key, current)}  →  {value_text(key, upgraded)}",
                          (rect.centerx, rect.y+277), INK, center=True)
            else:
                self.text(screen, "One charge  /  10 seconds", (rect.centerx, rect.y + 185), INK, self.small, True)
                self.wrapped(screen, definition.description, pygame.Rect(rect.x + 34, rect.y + 212, 268, 90))
                trigger = {"gentle":"Activates when an enemy aims", "balanced":"Store now · E to activate", "demanding":"Store now · Q to activate"}[world.difficulty]
                if getattr(world, "touch_mode", False) and world.difficulty != "gentle":
                    trigger = "Tap Burst to activate"
                self.text(screen, trigger, (rect.centerx, rect.y + 309), INK, self.small, True)
            if definition.category == "technique":
                label = f"Rank {RANKS[rank+1]}" + ("   ·   Selected" if choice.selected == index else "")
                self.text(screen, label, (rect.centerx, rect.y + 309), INK, self.small, True)
        message = choice.message or ("Click a scroll or press 1 or 2." if choice.selected is None else "Press Enter or click Take scroll.")
        touch = getattr(world, "touch_mode", False)
        if touch and not choice.message:
            message = "Tap a scroll to inspect it." if choice.selected is None else "Tap Take scroll to equip it."
        if choice.replacing:
            UI.clear_text(screen)
            selected = REWARDS[choice.cache.offers[choice.selected]].name
            pygame.draw.rect(screen, INK, (300, 330, 680, 240), border_radius=6)
            pygame.draw.rect(screen, PAPER, (300, 330, 680, 240), width=2, border_radius=6)
            self.text(screen, "Replace your burst?", (640, 375), font=self.title, center=True)
            self.text(screen, f"Discard {REWARDS[rewards.stored].name} and store {selected}?", (640, 435), center=True)
            self.text(screen, "Your current effect will continue.", (640, 480), MUTED, center=True)
            self.text(screen, "", (640, 520), MUTED, self.small, True)
            message = "Confirm replacement, or cancel to keep your stored burst."
        self.text(screen, message, (640, 608), MINT, self.small, True)
        back = "Cancel replacement" if choice.replacing else ("Back" if touch else "Esc  Back")
        confirm = "Replace stored" if choice.replacing else "Take scroll"
        self.button(screen, CANCEL_RECT, back)
        self.button(screen, CONFIRM_RECT, confirm if touch else "Enter  " + confirm, choice.selected is not None)
        self.text(screen, "Burst timer frozen" if rewards.active else "", (640, 712), MUTED, self.small, True)

    def details(self, screen, world):
        rewards = world.rewards
        values = rewards.effective()
        if world.difficulty == "gentle":
            line = next((TECHNIQUE_HELP[key] for key in rewards.ranks), "Open a chest to choose a sword upgrade.")
            self.text(screen, line, (640, 475), PAPER, center=True)
            return
        self.text(screen, "Techniques", (640, 435), MINT, center=True)
        for index, (key, definition) in enumerate((item for item in REWARDS.items() if item[1].category == "technique")):
            rank = rewards.ranks.get(key, 0)
            value = value_text(key, getattr(values, definition.stat))
            x, y = 130 + (index // 4) * 600, 475 + (index % 4) * 46
            pygame.draw.rect(screen, PAPER, (x - 35, y, 24, 24))
            screen.blit(self.small_icons[key], (x - 35, y))
            self.text(screen, f"{definition.name} {RANKS[rank]} / {bonus_text(key, rank)}", (x, y))
            self.text(screen, f"{STAT_LABELS[definition.stat]}: {value}", (x, y + 22), MUTED, self.small)
        self.text(screen, "Values include your active burst.", (640, 667), MUTED, self.small, True)
