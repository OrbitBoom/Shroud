"""Landscape touch input expressed as the same actions the desktop player uses."""
import pygame
from pygame import Vector2
from shroud import interface as ui
from shroud.player import Command

STICK = Vector2(120, 645)
BUTTONS = {"slash": (1150, 629, 49), "throw": (1039, 645, 44), "dash": (1110, 524, 41),
           "use": (960, 564, 44), "burst": (1210, 506, 44), "pause": (1225, 187, 44),
           "skip": (1110, 187, 44), "map": (1030, 187, 44)}
KEYS = {"use": pygame.K_e, "burst": pygame.K_q, "pause": pygame.K_ESCAPE, "skip": pygame.K_RETURN, "map": pygame.K_TAB}


class TouchControls:
    def __init__(self):
        self.visible = False
        self.reset()

    def reset(self):
        self.fingers = {}
        self.movement = Vector2()
        self.commands = []
        self.aim = None

    def events(self, events, desktop, playing, practice, map_open):
        result = []
        for event in events:
            if event.type not in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
                if not getattr(event, "touch", False):
                    result.append(event)
                continue
            self.visible = True
            width, height = desktop.window.get_size()
            pos = Vector2(desktop.point((event.x * width, event.y * height)))
            finger = event.finger_id
            if not playing:
                if event.type == pygame.FINGERDOWN:
                    if map_open:
                        result.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
                    else:
                        result.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tuple(pos)))
                continue
            if event.type == pygame.FINGERDOWN:
                if pos.distance_to(STICK) <= 104 and not any(v[0] == "move" for v in self.fingers.values()):
                    self.fingers[finger] = ("move", STICK)
                else:
                    for action, (x, y, radius) in BUTTONS.items():
                        if ((action == "skip" and not practice) or (action == "map" and practice)
                                or pos.distance_to((x, y)) > radius):
                            continue
                        if action in KEYS:
                            result.append(pygame.event.Event(pygame.KEYDOWN, key=KEYS[action]))
                        elif action == "dash":
                            self.fingers[finger] = (action, pos)
                            result.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
                        elif not any(v[0] in ("slash", "throw") for v in self.fingers.values()):
                            self.fingers[finger] = (action, pos)
                            self.commands.append(Command("hold_" + action))
                        break
            if finger not in self.fingers:
                continue
            action, origin = self.fingers[finger]
            delta = pos - origin
            released = event.type == pygame.FINGERUP
            if action == "move":
                self.movement = Vector2() if released else (delta / 58).clamp_magnitude(1)
            elif action == "dash":
                if released:
                    result.append(pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE))
            else:
                self.aim = delta.normalize() if delta.length_squared() >= 12 ** 2 else None
                if released:
                    self.commands.append(Command("release_" + action, self.aim))
                    self.aim = None
            if released:
                del self.fingers[finger]
        return result

    def apply(self, frame, player_screen, aim_assist=None):
        if self.movement:
            frame.movement = self.movement.copy()
        if aim_assist:
            for command in self.commands:
                if command.aim is None and command.action in ("release_slash", "release_throw"):
                    command.aim = aim_assist(command.action[8:])
        frame.commands.extend(self.commands)
        self.commands = []
        if self.fingers or self.visible and frame.aim_target is None:
            frame.aim_target = Vector2(player_screen) + self.aim * 160 if self.aim is not None else None

    def draw(self, surface, practice):
        for action, (x, y, radius) in BUTTONS.items():
            if (action == "skip" and not practice) or (action == "map" and practice):
                continue
            pygame.draw.circle(surface, ui.INK, (x, y), radius)
            pygame.draw.circle(surface, ui.SAGE, (x, y), radius, 2)
            ui.text(surface, action.title(), (x, y), 22, ui.PAPER, center=True)
        pygame.draw.circle(surface, ui.INK, STICK, 62)
        pygame.draw.circle(surface, ui.SAGE, STICK, 62, 2)
        pygame.draw.circle(surface, ui.SAGE, STICK + self.movement * 42, 18)
