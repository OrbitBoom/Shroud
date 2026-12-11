"""Scene crossfades and brief game cues. Audio failure leaves the game playable."""
from pathlib import Path
import pygame

ROOT = Path(__file__).resolve().parents[1] / "assets" / "audio"
MUSIC = {"home":"lantern","explore":"explore","combat":"combat","boss":"boss","victory":"victory"}
EFFECTS = {"player_slash":"slash","player_throw_shuriken":"throw","player_dash":"dash",
           "enemy_hit":"hit","player_hit":"hurt","reward_confirmed":"scroll","player_parry":"parry",
           "boss_warning":"warning","level_completed":"kindle","boss_impact":"impact",
           "shrine_lit":"shrine","boss_counter":"parry","reward_offered":"break_seal"}


class Audio:
    def __init__(self):
        self.enabled=False
        self.sounds={}
        self.scene="home"
        self.channel=0
        self.last_cue={}
        self.volume=(75,75)
        try:
            pygame.mixer.init()
            pygame.mixer.set_reserved(2)
            self.channels=[pygame.mixer.Channel(n) for n in (0,1)]
            for name in set(EFFECTS.values()):
                self.sound(name)
            self.enabled=True
            self.music_scene("home",force=True)
        except (pygame.error,OSError):
            self.enabled=False

    @property
    def music(self):
        return self.channels[self.channel]

    def sound(self,name):
        if name not in self.sounds:
            path=ROOT/(name+".wav")
            try:
                cue=pygame.mixer.Sound(path)
                music=name in MUSIC.values()
                cue.set_volume((.28 if music else .52)*self.volume[0 if music else 1]/100)
            except (pygame.error,OSError):
                cue=None
            self.sounds[name]=cue
        return self.sounds[name]

    def music_scene(self,scene,force=False):
        if scene==self.scene and not force:
            return
        self.scene=scene
        if self.enabled and (cue:=self.sound(MUSIC[scene])):
            if scene == "boss" and not force:
                self.play("arrival")
            self.channels[self.channel].fadeout(650)
            self.channel=1-self.channel
            self.channels[self.channel].play(cue,loops=0 if scene == "victory" else -1,fade_ms=620)

    def toggle(self):
        if pygame.mixer.get_init() and hasattr(self,"channels"):
            self.enabled=not self.enabled
            if self.enabled:
                self.music_scene(self.scene,force=True)
            else:
                pygame.mixer.stop()

    def levels(self,music,effects):
        self.volume=music,effects
        for name,cue in self.sounds.items():
            if cue:
                cue.set_volume(.28*music/100 if name in MUSIC.values() else .52*effects/100)

    def attach(self,events):
        for event,name in EFFECTS.items():
            events.subscribe(event,lambda payload,cue=name:self.play(cue))

    def play(self,name):
        if self.enabled and (cue:=self.sound(name)):
            now = pygame.time.get_ticks()
            # Simultaneous contacts should not stack the same transient at full volume.
            if now - self.last_cue.get(name, -1000) >= 65:
                self.last_cue[name] = now
                cue.play()
