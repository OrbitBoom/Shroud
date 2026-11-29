"""Run-local observations and scoring. Evidence survives retries and save/resume."""
from dataclasses import asdict, dataclass, field

PILLARS = ("fortitude", "adaptability", "risk_taking")
LABELS = ("Fortitude", "Adaptability", "Risk taking")
TRIAL_HINTS = {
    "close": "Break the marked guard’s ward with your own slash or dash.",
    "throw": "Break the marked guard’s ward with your own shuriken.",
    "regroup": "Watch the single aim line and move after the guard commits.",
}
TRIAL_REASONS = {
    "close": "You relied on distant shuriken. The next guard tests close combat.",
    "throw": "You relied on melee. The next guard tests your shuriken aim.",
    "regroup": "You took repeated setbacks. The next patrol fires single shots.",
    "": "No dominant range this time. The next patrol uses its usual defenses.",
}
CLOSE_DISTANCE = 150
RECOVERY_SECONDS = 8


@dataclass
class RoomReading:
    layout: str
    trial: str = ""
    melee: int = 0
    distant: int = 0
    attacks: int = 0
    throws: int = 0
    dodges: int = 0
    aimed_bolts: int = 0
    risk_targets: list = field(default_factory=list)
    injuries: int = 0
    deaths: int = 0
    cleared: bool = False
    votes: dict = field(default_factory=dict)
    reasons: dict = field(default_factory=dict)
    last_tactic: str = ""
    last_attack_time: float = -1
    setback_tactic: str = ""
    recovery_until: float = -1
    setback_action: int = 0
    ward_misses: int = 0
    ward_answered: bool = False
    pursued_runners: list = field(default_factory=list)
    runner_switch: bool = False
    biome: str = ""
    roster: str = "legacy"

    def vote(self, pillar, direction, reason):
        self.votes[pillar] = self.votes.get(pillar, 0) + direction
        self.reasons[pillar] = reason

    def delta(self, pillar):
        return max(-10, min(10, self.votes.get(pillar, 0) * 5))

    def injured(self, now, fatal, action_serial):
        self.injuries += 1
        if self.recovery_until >= 0 or fatal:
            self.vote("fortitude", -1, "Lost the recovery opportunity under pressure.")
            if self.setback_tactic and self.last_tactic == self.setback_tactic:
                self.vote("adaptability", -1, "Repeated the same attack and took a second hit.")
        self.recovery_until = -1 if fatal else now + RECOVERY_SECONDS
        self.setback_tactic = self.last_tactic if now - self.last_attack_time <= RECOVERY_SECONDS else ""
        self.setback_action = action_serial
        self.last_tactic = ""
        self.deaths += int(fatal)

    def approach(self, tactic, distance, now):
        """One accepted attack aimed toward a live, unwarded opponent in reach."""
        self.attacks += 1
        self.throws += int(tactic == "shuriken")
        self.melee += int(tactic in ("slash", "dash"))
        self.distant += int(tactic == "shuriken" and distance >= CLOSE_DISTANCE)
        self.last_tactic = tactic
        self.last_attack_time = now

    def contact(self, tactic, distance, now, action_id, broke_ward=False, target_id=None):
        """Count a direct hit on a live shooter. Prompted ward hits carry no range vote."""
        melee = tactic in ("slash", "dash")
        if not broke_ward and target_id not in self.risk_targets:
            self.risk_targets.append(target_id)
            if distance < CLOSE_DISTANCE or melee:
                self.vote("risk_taking", 1, "Engaged an armed guard at close range.")
            else:
                self.vote("risk_taking", -1, "Hit an armed guard with a distant shuriken.")
        if now <= self.recovery_until and action_id is not None and action_id > self.setback_action:
            self.vote("fortitude", 1, "Landed a counterattack after taking damage.")
            if self.setback_tactic and not broke_ward:
                changed = tactic != self.setback_tactic
                self.vote("adaptability", 1 if changed else -1,
                          "Switched technique after a setback." if changed else "Kept the same technique after a setback.")
            self.recovery_until = -1

    def runner_contact(self, tactic, distance, target_id):
        if self.runner_switch:
            return
        if tactic in ("slash", "dash") and target_id not in self.pursued_runners:
            self.pursued_runners.append(target_id)
        if tactic == "shuriken" and distance >= CLOSE_DISTANCE and target_id in self.pursued_runners:
            self.runner_switch = True
            self.vote("adaptability", 1, "Switched from melee to a distant throw against the same skirmisher.")

    def ward_contact(self, answered):
        if self.ward_answered:
            return
        if answered:
            self.ward_answered = True
            if self.ward_misses == 0:
                self.vote("adaptability", 1, "Adjusted promptly to the ward.")
        else:
            self.ward_misses += 1
            if self.ward_misses == 1:
                self.vote("adaptability", -1, "Opened with a technique the ward blocked.")

    def expire_recovery(self, now):
        if 0 <= self.recovery_until < now:
            self.vote("fortitude", -1, "No counter landed during the recovery window.")
            self.recovery_until = -1

    def next_biome(self):
        choices = []
        if self.deaths >= 2 or self.delta("fortitude") < 0:
            choices.append("grounds")
        if self.dodges >= 2 and self.dodges * 2 >= self.aimed_bolts:
            choices.append("snow")
        if self.throws >= 3 and self.throws * 3 >= self.attacks * 2:
            choices.extend(("wind", "marsh"))
        if self.melee >= 2 and self.melee * 2 > self.attacks:
            choices.extend(("bamboo", "marsh"))
        choices.extend(("marsh", "grounds") if self.attacks else ("grounds", "bamboo"))
        return next(biome for biome in choices if biome != self.biome)

    def next_trial(self):
        if self.deaths >= 2:
            return "regroup"
        if self.attacks >= 3:
            if self.distant * 3 >= self.attacks * 2:
                return "close"
            if self.melee * 3 >= self.attacks * 2:
                return "throw"
        return "regroup" if self.delta("fortitude") < 0 else ""

    def reset_attempt(self):
        self.recovery_until = -1
        self.setback_tactic = self.last_tactic = ""


@dataclass
class Journey:
    rooms: list = field(default_factory=list)

    def enter(self, layout, trial=""):
        self.rooms.append(RoomReading(layout, trial, roster=trial or "mixed"))
        return self.rooms[-1]

    def scores(self):
        return {key: max(0, min(100, 50 + sum(room.delta(key) for room in self.rooms)))
                for key in PILLARS}

    def result(self):
        """A style-neutral grade. Each completed map is weighted equally."""
        count = len(self.rooms)
        clear = round(50 * sum(r.cleared for r in self.rooms) / count)
        defense = round(sum(max(0, 30 - 5 * r.injuries) for r in self.rooms) / count)
        survival = round(sum(max(0, 20 - 10 * r.deaths) for r in self.rooms) / count)
        reasons = {key: next((r.reasons[key] for r in reversed(self.rooms) if key in r.reasons),
                             "No qualifying observation.") for key in PILLARS}
        return dict(score=clear + defense + survival, clear=clear, defense=defense,
                    survival=survival, maps=count, traits=self.scores(),
                    reasons=reasons,
                    injuries=sum(r.injuries for r in self.rooms), deaths=sum(r.deaths for r in self.rooms))

    def snapshot(self):
        return [asdict(room) for room in self.rooms]

    @classmethod
    def restore(cls, rows):
        return cls([RoomReading(**row) for row in rows])
