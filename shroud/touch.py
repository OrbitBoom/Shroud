"""Landscape touch input expressed as the same actions the desktop player uses."""
from functools import lru_cache
import pygame
from pygame import Vector2
from shroud import interface as ui
from shroud.player import Command

STICK = Vector2(120, 645)
BUTTONS = {"slash": (1150, 629, 49), "throw": (1039, 645, 44), "dash": (1110, 524, 41),
           "use": (960, 564, 44), "burst": (1210, 506, 44), "pause": (1225, 187, 44),
           "skip": (1110, 187, 44), "map": (1030, 187, 44)}
KEYS = {"use": pygame.K_e, "burst": pygame.K_q, "pause": pygame.K_ESCAPE, "skip": pygame.K_RETURN, "map": pygame.K_TAB}


@lru_cache(maxsize=64)
def button_face(action, radius, opacity):
    from shroud.ink import art, COLORS
    gauge = pygame.Surface((radius*2+4, radius*2+4), pygame.SRCALPHA)
    center = (radius+2, radius+2)
    pygame.draw.circle(gauge, (*COLORS["ink"],230),center,radius)
    pygame.draw.circle(gauge,COLORS["gold"] if action=="slash" else COLORS["muted"],center,radius,2)
    icon = (art("control-"+action,(radius,radius)) if action in ("slash","throw","dash","burst","use","pause")
            else ui.rendered(action.title(),20,ui.PAPER))
    gauge.blit(icon,icon.get_rect(center=center))
    gauge.set_alpha(round(255*opacity/100))
    return gauge


class TouchControls:
    def __init__(self):
        self.visible = False
        self.stick = STICK.copy()
        self.buttons = BUTTONS.copy()
        self.mobile_layout = None
        self.scale = 1.
        self.opacity = 80
        self.reset()

    def configure(self,prefs):
        self.scale = prefs["size"]/100
        self.opacity = prefs["opacity"]
        inset = {"Inset":38,"Outer":-16,"Standard":0}[prefs["reach"]]
        def point(x, y):
            x += inset if x<640 else -inset
            return (1280-x if prefs["mirror"] else x,y)
        if self.mobile_layout:
            top, bottom, pixels = self.mobile_layout
            height=bottom-top
            def place(u,v):
                return point(round(u*1280),round(top+v*height))
            self.stick=Vector2(place(.112,.817))
            relative={"slash":(.91,.805,49),"throw":(.813,.835,44),"dash":(.711,.851,40),
                      "use":(.72,.671,39),"burst":(.917,.607,39),"pause":(.943,.095,38),
                      "skip":(.81,.095,38),"map":(.857,.095,38)}
            self.buttons={k:(*( (round(u*1280),round(top+v*height)) if k in KEYS and k not in ("use","burst") else place(u,v)),max(round(22/pixels),round(r*self.scale))) for k,(u,v,r) in relative.items()}
        else:
            self.stick = Vector2(point(*STICK))
            self.buttons = {k:(*point(x,y),round(r*self.scale)) for k,(x,y,r) in BUTTONS.items()}
        self.reset()

    def reset(self):
        self.fingers = {}
        self.movement = Vector2()
        self.commands = []
        self.aim = None

    def events(self, events, desktop, playing, practice, map_open, *, usable=True, stored=True):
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
                        result.append(pygame.event.Event(pygame.KEYDOWN, from_touch=True, key=pygame.K_ESCAPE))
                    else:
                        result.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tuple(pos)))
                elif not map_open:
                    typ = pygame.MOUSEBUTTONUP if event.type==pygame.FINGERUP else pygame.MOUSEMOTION
                    result.append(pygame.event.Event(typ,button=1,pos=tuple(pos)))
                continue
            if event.type == pygame.FINGERDOWN:
                if pos.distance_to(self.stick) <= 104*self.scale and not any(v[0] == "move" for v in self.fingers.values()):
                    self.fingers[finger] = ("move", self.stick)
                else:
                    for action, (x, y, radius) in self.buttons.items():
                        if ((action == "use" and not usable) or (action == "burst" and not stored)
                                or (action == "skip" and not practice) or (action == "map" and practice)
                                or pos.distance_to((x, y)) > radius):
                            continue
                        if action in KEYS:
                            result.append(pygame.event.Event(pygame.KEYDOWN, from_touch=True, key=KEYS[action]))
                        elif action == "dash":
                            self.fingers[finger] = (action, pos)
                            result.append(pygame.event.Event(pygame.KEYDOWN, from_touch=True, key=pygame.K_SPACE))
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
                self.movement = Vector2() if released else (delta / (58*self.scale)).clamp_magnitude(1)
            elif action == "dash":
                if released:
                    result.append(pygame.event.Event(pygame.KEYUP, from_touch=True, key=pygame.K_SPACE))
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

    def draw(self, surface, practice, world=None):
        import math
        from shroud.ink import art, COLORS
        for action,(x,y,radius) in self.buttons.items():
            if action=="skip" and not practice or action=="map" and practice:
                continue
            if world and action == "use":
                from shroud.rewards import nearby_cache
                if nearby_cache(world) is None:
                    continue
            if world and action=="burst" and not world.rewards.stored:
                continue
            gauge = button_face(action, radius, self.opacity)
            if world and action in world.player.cooldowns and world.player.cooldowns[action]>0:
                gauge = gauge.copy()
                ready=1-world.player.cooldowns[action]/world.player.cooldown_totals[action]
                pygame.draw.arc(gauge,COLORS["gold"],gauge.get_rect().inflate(-8,-8),0,max(.04,ready*math.tau),4)
            surface.blit(gauge,gauge.get_rect(center=(x,y)))
        r=round(61*self.scale)
        stick=pygame.Surface((r*2+4,r*2+4),pygame.SRCALPHA)
        pygame.draw.circle(stick,(*COLORS["ink"],220),(r+2,r+2),r)
        pygame.draw.circle(stick,COLORS["muted"],(r+2,r+2),r,2)
        pygame.draw.circle(stick,COLORS["paper"],Vector2(r+2,r+2)+self.movement*r*.62,round(r*.24))
        stick.set_alpha(round(255*self.opacity/100))
        surface.blit(stick,stick.get_rect(center=self.stick))
