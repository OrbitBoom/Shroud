"""Run-local observations and scoring. Evidence survives retries and save/resume."""
from dataclasses import asdict, dataclass, field

PILLARS = ("fortitude", "adaptability", "risk_taking")
LABELS = ("Fortitude", "Adaptability", "Risk taking")
TRIAL_HINTS = {
    "close": "Break a marked guard’s ward with your own slash or dash.",
    "throw": "Break a marked guard’s ward with your own shuriken.",
    "regroup": "Watch the single aim line and move after the guard commits.",
}
TRIAL_REASONS = {
    "close": "You relied on distant shuriken. The next guard tests close combat.",
    "throw": "You relied on melee. The next guard tests your shuriken aim.",
    "regroup": "Pressure eased for the next patrol. Its archers fire single shots.",
    "": "No dominant range this time. The next patrol uses its usual defenses.",
}
JOURNEY_RULES = 10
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
    blocked_ward_actions: list = field(default_factory=list)
    ward_hint_serial: int | None = None
    ward_after_hint: int = 0
    ward_answered: bool = False
    fork_scored: bool = False
    pursued_runners: list = field(default_factory=list)
    runner_switch: bool = False
    repeated_pursuit: int | None = None
    biome: str = ""
    roster: str = "legacy"
    branch: int | None = None
    adjustments: dict = field(default_factory=dict)
    power_cache: str = ""
    power_pick: str = ""
    range_response: int = 0

    pressure_until: float = -1
    first_response: float = -1
    withdrawing: float = 0
    pressure_guard: int | None = None
    pressure_origin: list = field(default_factory=list)
    pressure_counts: dict = field(default_factory=dict)
    pressure_hurt: bool = False
    pressure_attempted: bool = False
    advancing: float = 0
    gust_attacks: int = 0
    gust_throws: int = 0
    covered: float = 0
    enemy_responses: dict = field(default_factory=dict)
    evidence_weight: dict = field(default_factory=dict)
    planned_rooms: int = 5
    rules: int = JOURNEY_RULES
    attacks_by_weapon: dict = field(default_factory=dict)
    hits_by_weapon: dict = field(default_factory=dict)
    damage_by_weapon: dict = field(default_factory=dict)

    def assess_range_switch(self, previous):
        """One voluntary majority response to a changed weapon challenge at clearance."""
        minimum = 2 if self.rules >= 9 else 3
        if self.rules >= 10 and self.biome == "wind" and previous.attacks >= 2 and previous.throws * 3 >= previous.attacks * 2:
            # Only ordinary fights during a real gust show a free response to wind.
            if self.range_response or self.gust_attacks < 2:
                return
            melee = self.gust_attacks - self.gust_throws
            if melee * 3 >= self.gust_attacks * 2:
                self.range_response = 3
            elif self.gust_throws * 3 >= self.gust_attacks * 2:
                self.range_response = -3
            if self.range_response:
                self.adjust("adaptability", self.range_response,
                            f"After a throw-heavy room, used melee on {melee}/{self.gust_attacks} free attacks in gusts.")
            return
        # If we saw how the player handled a guard, skip the guess based on weapon totals.
        if self.rules >= 9 and self.evidence_weight.get("adaptability"):
            return
        if self.range_response or self.attacks < minimum or previous.attacks < minimum:
            return
        if previous.throws * 3 >= previous.attacks * 2 and (self.biome == "wind" or self.trial == "close"):
            wanted, label = self.melee, "melee"
        elif previous.melee * 3 >= previous.attacks * 2 and self.trial == "throw":
            wanted, label = self.throws, "shuriken"
        else:
            return
        if wanted * 3 >= self.attacks * 2:
            self.range_response = 3
        elif (self.attacks - wanted) * 3 >= self.attacks * 2:
            solved = self.ward_answered or (label == "shuriken" and self.runner_switch)
            if self.rules >= 7 and solved:
                return
            self.range_response = -3
        if self.range_response:
            self.adjust("adaptability", self.range_response,
                        f"Range challenge: {wanted}/{self.attacks} voluntary attacks used {label}.")

    def adjust(self, pillar, points, reason):
        self.evidence_weight[pillar] = self.evidence_weight.get(pillar, 0) + abs(points)
        self.adjustments[pillar] = self.adjustments.get(pillar, 0) + points
        self.reasons[pillar] = reason

    def power_choice(self, event):
        # Only a genuine choice between weapon ranges reveals a preference.
        close = {"sharpening", "reach", "quick_charge"}
        ranged = {"rapid_throw", "long_throw"}
        offers = set(event["offers"])
        if self.power_cache or not (offers & close and offers & ranged) or event["reward"] not in close | ranged:
            return
        self.power_cache = event["cache"]
        self.power_pick = event["reward"]
        if self.rules >= 10:
            return
        points = 2 if self.power_pick in close else -2
        name = self.power_pick.replace("_", " ").title()
        self.adjust("risk_taking", points, f"Chose {name} in a sword versus shuriken offer.")

    def vote(self, pillar, direction, reason, *, correction=False):
        # Correcting a negative answer changes its sign, but it is still one opportunity.
        if not correction:
            self.evidence_weight[pillar] = self.evidence_weight.get(pillar, 0) + 5 * abs(direction)
        self.votes[pillar] = self.votes.get(pillar, 0) + direction
        self.reasons[pillar] = reason

    def delta(self, pillar):
        signed = self.votes.get(pillar, 0) * 5 + self.adjustments.get(pillar, 0)
        if self.rules < 9:
            return max(-10, min(10, signed))
        # A single five-point vote can only use half the room's score allowance.
        weight = max(10, self.evidence_weight.get(pillar, 0))
        return (50 / self.planned_rooms) * max(-1, min(1, signed / weight))

    def injured(self, now, fatal, action_serial):
        self.injuries += 1
        self.deaths += int(fatal)
        if fatal:
            self.pressure_until = -1
        if self.rules >= 9:
            if self.pressure_until >= now and not self.pressure_hurt:
                self.first_response = -1
                self.pressure_hurt = True
            return
        if self.rules == 8 and not fatal:
            self.open_pressure(now)
        if self.rules < 8:
            self.adjust("fortitude", -2, "Took damage (−2).")
        if self.recovery_until >= 0 or fatal:
            if self.rules < 8:
                self.vote("fortitude", -1, "Took another hit before re-engaging.")
            if self.setback_tactic and self.last_tactic == self.setback_tactic:
                self.vote("adaptability", -1, "Repeated the same attack and took a second hit.")
        self.recovery_until = -1 if fatal else now + RECOVERY_SECONDS
        self.setback_tactic = self.last_tactic if now - self.last_attack_time <= RECOVERY_SECONDS else ""
        self.setback_action = action_serial
        self.last_tactic = ""

    def approach(self, tactic, distance, now, target_id=None):
        """One accepted attack aimed toward a live, unwarded opponent in reach."""
        self.attacks_by_weapon[tactic] = self.attacks_by_weapon.get(tactic, 0) + 1
        self.attacks += 1
        self.throws += int(tactic == "shuriken")
        self.melee += int(tactic in ("slash", "dash"))
        self.distant += int(tactic == "shuriken" and distance >= CLOSE_DISTANCE)
        self.last_tactic = self.technique(tactic)
        self.last_attack_time = now
        if self.rules == 9 and target_id is not None:
            self.engage(tactic, distance, target_id)
        self.pressure_attack(now)

    def pressure_attack(self, now):
        if now <= self.pressure_until:
            if self.first_response < 0:
                self.first_response = now
            elif now - self.first_response >= 1 and (self.rules == 8 or self.pressure_hurt):
                self.answer_pressure("recovery")

    def technique(self, tactic):
        if self.rules >= 8 and tactic in ("dash", "slash"):
            return "melee"
        return tactic

    def open_pressure(self, now, guard=None, origin=()):
        if self.pressure_until >= 0 or self.rules < 8 or (self.rules >= 9 and guard is None):
            return
        self.pressure_until = now + RECOVERY_SECONDS
        self.pressure_guard = guard
        self.pressure_origin = list(origin)
        self.first_response = -1
        self.withdrawing = self.covered = self.advancing = 0
        self.pressure_hurt = False
        self.pressure_attempted = False
        self.pressure_counts["offered"] = self.pressure_counts.get("offered", 0) + 1

    def answer_pressure(self, answer):
        if self.pressure_until < 0:
            return
        reasons = {"cover": "Moved into cover and held it after a guard took aim.",
                   "guard": "Met an incoming shot with a facing slash.",
                   "recovery": "Kept engaging after a setback over at least one second.",
                   "withdrawal": "Moved away in the open and stayed disengaged through the warning."}
        if self.rules >= 10 and answer == "withdrawal":
            reasons[answer] = "Kept backing away in the open without attacking."
        self.vote("fortitude", -1 if answer == "withdrawal" else 1, reasons[answer])
        self.pressure_counts[answer] = self.pressure_counts.get(answer, 0) + 1
        self.pressure_until = -1

    def finish_pressure(self, now):
        if 0 <= self.pressure_until < now:
            minimum = 1 if self.rules >= 9 else 2
            if self.rules < 10 and self.first_response < 0 and not self.pressure_attempted and self.withdrawing >= minimum:
                self.answer_pressure("withdrawal")
            self.pressure_until = -1

    def enemy_response(self, target_id, changed, challenge):
        """One decision per guard. First try is exploratory; a correction replaces persistence."""
        key = str(target_id)
        state = self.enemy_responses.get(key)
        if state == "answered":
            return
        if changed:
            if state is None:
                return
            self.enemy_responses[key] = "answered"
            self.vote("adaptability", 2 if state == "repeated" else 1,
                      f"Changed weapon range against the {challenge}.", correction=state == "repeated")
        elif state is None:
            self.enemy_responses[key] = "tried"
        elif state == "tried":
            self.enemy_responses[key] = "repeated"
            self.vote("adaptability", -1, f"Repeated the challenged range against the {challenge}.")

    def risk_response(self, guard_id, direction, reason):
        if guard_id not in self.risk_targets:
            self.risk_targets.append(guard_id)
            self.vote("risk_taking", direction, reason)

    def engage(self, tactic, distance, target_id):
        if target_id in self.risk_targets:
            return
        self.risk_targets.append(target_id)
        close = distance < CLOSE_DISTANCE or tactic in ("slash", "dash")
        self.vote("risk_taking", 1 if close else -1,
                  "Engaged an armed guard up close." if close else "Engaged an armed guard from range.")

    def pursue_runner(self, target_id):
        if self.rules < 8 or self.runner_switch:
            return
        if target_id not in self.pursued_runners:
            self.pursued_runners.append(target_id)
        elif self.repeated_pursuit is None:
            self.repeated_pursuit = target_id
            self.vote("adaptability", -1, "Repeated melee against the same retreating guard.")

    def contact(self, tactic, distance, now, action_id, broke_ward=False, target_id=None):
        """Count a direct hit on a live shooter. Prompted ward hits carry no range vote."""
        if not broke_ward and self.rules < 9:
            self.engage(tactic, distance, target_id)
        if now <= self.recovery_until and action_id is not None and action_id > self.setback_action:
            seconds = now - (self.recovery_until - RECOVERY_SECONDS)
            if self.rules < 8:
                points = 5 if seconds <= 4 else 2
                self.adjust("fortitude", points, f"Countered after {seconds:.1f}s (+{points}).")
            if self.rules < 9 and self.setback_tactic and not broke_ward:
                changed = self.technique(tactic) != self.setback_tactic
                self.vote("adaptability", 1 if changed else -1,
                          "Switched technique after a setback." if changed else "Kept the same technique after a setback.")
            self.recovery_until = -1

    def runner_contact(self, tactic, distance, target_id):
        if self.runner_switch:
            return
        if tactic in ("slash", "dash") and target_id not in self.pursued_runners:
            self.pursued_runners.append(target_id)
        if (tactic == "shuriken" and distance >= CLOSE_DISTANCE and target_id in self.pursued_runners
                and self.repeated_pursuit in (None, target_id)):
            self.runner_switch = True
            self.vote("adaptability", 2 if self.repeated_pursuit is not None else 1,
                      "Switched from pursuit to a distant throw against the same skirmisher.")

    def ward_contact(self, answered, action_id=None):
        if self.ward_answered:
            return
        if answered:
            self.ward_answered = True
            if self.rules >= 9 and self.ward_after_hint >= 2:
                self.vote("adaptability", 1, "Opened the ward after repeated blocks before and after its hint.")
                return
            # A correction cancels the opening mistake and earns one successful response.
            if self.ward_misses and self.rules < 7:
                return
            corrected = self.ward_misses >= (2 if self.rules >= 9 else 1)
            self.vote("adaptability", 2 if corrected else 1, "Used the counter that opened the ward.",
                      correction=corrected)
        else:
            if self.rules >= 9 and action_id is not None:
                if action_id in self.blocked_ward_actions:
                    return
                self.blocked_ward_actions.append(action_id)
            self.ward_misses += 1
            if self.ward_misses == (2 if self.rules >= 9 else 1):
                self.vote("adaptability", -1, "Used a technique the ward blocked.")
            if (self.rules >= 9 and self.ward_hint_serial is not None and action_id is not None
                    and action_id > self.ward_hint_serial and self.ward_after_hint < 2):
                self.ward_after_hint += 1
                if self.ward_after_hint == 2:
                    self.vote("adaptability", -1, "Repeated the blocked weapon twice after the ward hint.")

    def expire_recovery(self, now):
        if 0 <= self.recovery_until < now:
            if self.rules < 8:
                self.vote("fortitude", -1, "No counter landed during the recovery window.")
            self.recovery_until = -1

    def biome_decision(self, previous_biome=""):
        if self.rules < 9:
            return self._legacy_biome_decision(previous_biome)
        signals = []
        guarded = self.pressure_counts.get("cover", 0) + self.pressure_counts.get("guard", 0)
        for biome, count, total, threshold, description in (
            ("wind", self.throws, self.attacks, 2/3, "attacks were throws"),
            ("bamboo", self.melee, self.attacks, 2/3, "attacks were melee"),
            ("snow", self.dodges, self.aimed_bolts, .5, "aimed bolts were dodged"),
            ("marsh", guarded, self.pressure_counts.get("offered", 0), .5, "warnings answered with cover or blade"),
        ):
            if count >= 2 and total and count / total >= threshold:
                signals.append((count / total, count, biome, f"{count}/{total} {description}"))
        route_biome = ("bamboo", "marsh")[self.branch] if self.branch is not None else ""
        signals.sort(key=lambda signal: (signal[0], signal[1], signal[2] == route_biome), reverse=True)
        if self.deaths >= 2 and self.biome != "grounds":
            return "grounds", "two or more deaths"
        for _, _, biome, reason in signals:
            if biome != self.biome:
                return biome, reason
        choices = []
        if route_biome:
            choices.append((route_biome, f"took route {self.branch + 1}"))
        fallback = ("marsh", "grounds", "bamboo") if self.attacks else ("grounds", "bamboo", "marsh")
        if signals:
            reason = f"{signals[0][3]}. That terrain was just played."
        else:
            reason = "mixed or sparse evidence"
        choices.extend((biome, reason) for biome in fallback)
        for biome, reason in choices:
            if biome not in (self.biome, previous_biome):
                return biome, reason

    def _legacy_biome_decision(self, previous_biome):
        # Strong signals win. The first route entered breaks ties in mixed play.
        choices = []
        if self.deaths >= 2:
            choices.append(("grounds", "two or more deaths"))
        if self.throws >= 3 and self.throws * 3 >= self.attacks * 2:
            choices.append(("wind", f"{self.throws}/{self.attacks} attacks were throws"))
        if self.melee >= 2 and self.melee * 2 > self.attacks:
            choices.append(("bamboo", f"{self.melee}/{self.attacks} attacks were melee"))
        if self.dodges >= 2 and self.dodges * 2 >= self.aimed_bolts:
            choices.append(("snow", f"dodged {self.dodges}/{self.aimed_bolts} aimed bolts"))
        if self.delta("fortitude") < 0:
            choices.append(("grounds", "negative room Fortitude"))
        if self.branch is not None:
            choices.append((("bamboo", "marsh")[self.branch], f"took route {self.branch + 1} on {self.layout}"))
        fallback = "first available fallback" if choices else ("mixed attacks" if self.attacks else "no eligible attacks")
        for biome in (("marsh", "grounds", "bamboo") if self.attacks else ("grounds", "bamboo", "marsh")):
            choices.append((biome, fallback))
        for biome, reason in choices:
            if biome not in (self.biome, previous_biome):
                if biome != choices[0][0]:
                    reason += f" ({choices[0][0]} played recently)"
                return biome, reason

    def next_biome(self, previous_biome=""):
        return self.biome_decision(previous_biome)[0]

    def next_trial(self):
        if self.deaths >= 2:
            return "regroup"
        if self.attacks >= (2 if self.rules >= 9 else 3):
            if self.distant * 3 >= self.attacks * 2:
                return "close"
            if self.melee * 3 >= self.attacks * 2:
                return "throw"
        return "regroup" if self.delta("fortitude") < 0 else ""

    def reset_attempt(self):
        self.blocked_ward_actions.clear()
        self.ward_hint_serial = None
        self.pressure_until = -1
        self.recovery_until = -1
        self.setback_tactic = self.last_tactic = ""


@dataclass
class Journey:
    rooms: list = field(default_factory=list)

    def enter(self, layout, trial="", planned_rooms=5):
        rules = self.rooms[-1].rules if self.rooms else JOURNEY_RULES
        self.rooms.append(RoomReading(layout, trial, roster=trial or "mixed", planned_rooms=planned_rooms, rules=rules))
        return self.rooms[-1]

    def next_biome(self, completed_index):
        previous = self.rooms[completed_index - 1].biome if completed_index else ""
        return self.rooms[completed_index].next_biome(previous)

    def scores(self):
        return {key: round(max(0, min(100, 50 + sum(room.delta(key) for room in self.rooms))))
                for key in PILLARS}

    def result(self):
        """A style-neutral grade. Each completed map is weighted equally."""
        count = len(self.rooms)
        clear = round(50 * sum(r.cleared for r in self.rooms) / count)
        defense = round(sum(max(0, 30 - 5 * r.injuries) for r in self.rooms) / count)
        survival = round(sum(max(0, 20 - 10 * r.deaths) for r in self.rooms) / count)
        reasons = {key: next((r.reasons[key] for r in reversed(self.rooms) if key in r.reasons),
                             "No qualifying observation.") for key in PILLARS}
        return dict(rules=self.rooms[-1].rules, score=clear + defense + survival, clear=clear, defense=defense,
                    survival=survival, maps=count, traits=self.scores(),
                    room_changes={key: [r.delta(key) for r in self.rooms] for key in PILLARS},
                    reasons=reasons,
                    injuries=sum(r.injuries for r in self.rooms), deaths=sum(r.deaths for r in self.rooms))

    def snapshot(self):
        return [asdict(room) for room in self.rooms]

    @classmethod
    def restore(cls, rows):
        return cls([RoomReading(**({"rules": 6} | row)) for row in rows])
