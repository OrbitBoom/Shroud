"""Run-local observations and scoring. Evidence survives retries and save/resume."""
from dataclasses import asdict, dataclass, field
from uuid import uuid4
from shroud.rewards import COMMIT_POWERS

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
JOURNEY_RULES = 18
MELEE_POWERS = {"sharpening", "quick_charge", "reach"}
RANGE_POWERS = {"rapid_throw", "long_throw"}
VOLLEY_GAP = 0.85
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
    previous_range: str = ""
    dodged_guard: bool = False
    engaged_at: float = -1
    exposed_hits: list = field(default_factory=list)
    warned_attack: bool = False
    last_exposure: dict = field(default_factory=dict)
    seconds_played: float = 0
    used_touch: bool = False
    used_keys: bool = False
    used_mouse: bool = False
    boss_cycles: int = 0
    boss_hits: int = 0
    parries: int = 0
    feats: dict = field(default_factory=dict)
    boss_kind: str = "none"
    aim_mode: str = "guided"
    actions_used: dict = field(default_factory=dict)
    powers_taken: dict = field(default_factory=dict)
    mastery_at_entry: int = 0

    platform: str = "desktop"
    chapter: int = 0
    guided: bool = False
    entry_pace: str = ""
    pace: str = ""
    pace_drops: int = 0
    assisted_taps: int = 0
    lane_clear_time: float = 0
    left_aim: bool = False
    reentered_aim: bool = False
    lane_return_time: float = 0
    overlapping: bool = False
    scored_caches: list = field(default_factory=list)
    last_unanswered_hit: float = -1
    volley: int = 0
    last_throw_at: float = -1
    resisted_volleys: dict = field(default_factory=dict)

    def weapon_volley(self, action, now):
        if action != "throw":
            self.last_throw_at = -1
            return None
        if self.last_throw_at < 0 or now - self.last_throw_at >= VOLLEY_GAP:
            self.volley += 1
        self.last_throw_at = now
        return self.volley

    def fresh_resistance(self, challenge, volley):
        if self.rules < 13 or volley is None:
            return True
        key = str(challenge)
        if volley <= self.resisted_volleys.get(key, 0):
            return False
        self.resisted_volleys[key] = volley
        return True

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
        key = event["reward"]
        self.powers_taken[key] = self.powers_taken.get(key, 0) + 1
        offers = set(event["offers"])
        if self.rules >= 14 and event["cache"] not in self.scored_caches and key in offers and len(offers) >= 2:
            self.scored_caches.append(event["cache"])
            if offers & COMMIT_POWERS and offers - COMMIT_POWERS:
                direction = 1 if key in COMMIT_POWERS else -1
                self.vote("risk_taking", direction, f"Picked {key.replace('_', ' ')} from the chest.")
            wanted, opposed = set(), set()
            situation = self.trial or self.biome
            if self.trial == "regroup" or self.injuries >= 2:
                situation = "regrouping after pressure"
                wanted = {"smoke_veil", "haste", "footwork", "parry"}
                opposed = {"flow", "frenzy", "sharpening"}
            elif self.trial == "throw":
                wanted, opposed = RANGE_POWERS, MELEE_POWERS
            elif self.trial == "close" or self.biome == "wind":
                wanted, opposed = MELEE_POWERS, RANGE_POWERS
            if wanted & offers and opposed & offers and key in wanted | opposed:
                self.vote("adaptability", 1 if key in wanted else -1,
                          f"Picked {key.replace('_', ' ')} with {situation} as the challenge.")
        # Only a genuine choice between weapon ranges reveals a preference.
        close, ranged = MELEE_POWERS, RANGE_POWERS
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
        """Historical room-budget scale, used to reproduce reports through rules 10."""
        signed = self.votes.get(pillar, 0) * 5 + self.adjustments.get(pillar, 0)
        if self.rules < 9:
            return max(-10, min(10, signed))
        # A single five-point vote can only use half the room's score allowance.
        weight = max(10, self.evidence_weight.get(pillar, 0))
        return (50 / self.planned_rooms) * max(-1, min(1, signed / weight))

    def evidence(self, pillar):
        weight = self.evidence_weight.get(pillar, 0)
        signed = self.votes.get(pillar, 0) * 5 + self.adjustments.get(pillar, 0)
        # Three full observations per room keep one farmable patrol from defining the run.
        cap = min(15, weight)
        return (max(-1, min(1, signed / weight)) * cap if weight else 0), cap

    def injured(self, now, fatal, action_serial, guard=None):
        self.injuries += 1
        self.deaths += int(fatal)
        if self.rules == 14 and guard is not None:
            if 0 <= self.last_unanswered_hit <= now and now - self.last_unanswered_hit <= 6:
                self.vote("fortitude", -1, "Took two guard hits within six seconds without a defensive recovery.")
                self.pressure_counts["unanswered_hits"] = self.pressure_counts.get("unanswered_hits", 0) + 1
                self.last_unanswered_hit = self.pressure_until = -1
                return
            self.last_unanswered_hit = -1 if fatal else now
        if self.rules >= 11 and self.pressure_until >= now:
            if guard != self.pressure_guard:
                if fatal:
                    self.pressure_until = -1
                return
            # One decision per isolated lock. Require a repeated, observable
            # choice against this guard, never infer resolve from damage alone.
            if (self.rules >= 18 and guard is not None and not self.overlapping
                    and not self.pressure_hurt and not self.dodged_guard):
                answer = ("overcommit" if self.warned_attack else
                          "withdrawal" if self.withdrawing >= .4 and not self.pressure_attempted else None)
                if answer:
                    key = str(guard)
                    if self.last_exposure.get(key) == answer:
                        self.answer_pressure(answer)
                    else:
                        self.last_exposure[key] = answer
            if self.rules < 15 and self.engaged_at >= 0 and now - self.engaged_at <= 1.2:
                if guard in self.exposed_hits:
                    self.answer_pressure("overcommit")
                else:
                    self.exposed_hits.append(guard)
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
        self.pressure_attack(now, target_id)

    def pressure_attack(self, now, target_id=None):
        if now <= self.pressure_until:
            if self.rules >= 11:
                if target_id != self.pressure_guard:
                    return
                self.engaged_at = now
                if self.dodged_guard:
                    self.answer_pressure("counter")
                    return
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
        self.left_aim = self.reentered_aim = self.overlapping = False
        self.lane_clear_time = self.lane_return_time = 0
        self.pressure_guard = guard
        self.pressure_origin = list(origin)
        self.first_response = -1
        self.withdrawing = self.covered = self.advancing = 0
        self.pressure_hurt = False
        self.pressure_attempted = self.warned_attack = False
        self.dodged_guard = False
        self.engaged_at = -1
        self.pressure_counts["offered"] = self.pressure_counts.get("offered", 0) + 1

    def aim_lane(self, offset, previous, radius, dt, returning, defending):
        """Track a deliberate return to the same locked shot, with a margin at either edge."""
        if offset > radius + 8:
            self.lane_clear_time += dt
            self.left_aim |= self.lane_clear_time >= .12
            self.reentered_aim = False
            self.lane_return_time = 0
        elif self.left_aim and offset <= radius:
            if returning and previous > radius:
                self.reentered_aim = True
            if self.reentered_aim and not defending:
                self.lane_return_time += dt
                if self.lane_return_time >= .12:
                    self.answer_pressure("early_return")
            else:
                self.lane_return_time = 0
        else:
            self.lane_clear_time = self.lane_return_time = 0

    def answer_pressure(self, answer):
        if self.pressure_until < 0:
            return
        reasons = {"cover": "Moved into cover and held it after a guard took aim.",
                   "guard": "Met an incoming shot with a facing slash.",
                   "recovery": "Kept engaging after a setback over at least one second.",
                   "withdrawal": "Moved away in the open and stayed disengaged through the warning."}
        if self.rules >= 10 and answer == "withdrawal":
            reasons[answer] = "Kept backing away in the open without attacking."
        reasons["counter"] = "Evaded an aimed bolt and re-engaged the guard who fired it."
        reasons["early_return"] = "Cleared a locked firing line, then moved back into it before the shot passed."
        reasons["overcommit"] = "Attacked through warnings and took a hit twice from the same guard."
        if self.rules >= 18:
            self.last_exposure.pop(str(self.pressure_guard), None)
            reasons["withdrawal"] = "Twice backed straight down the same open firing lane until hit."
        if answer in ("guard", "cover", "recovery", "counter", "overcommit"):
            self.last_unanswered_hit = -1
        self.vote("fortitude", -1 if answer in ("withdrawal", "overcommit", "early_return") else 1, reasons[answer])
        self.pressure_counts[answer] = self.pressure_counts.get(answer, 0) + 1
        self.pressure_until = -1

    def finish_pressure(self, now):
        if 0 <= self.pressure_until < now:
            minimum = 1 if self.rules >= 9 else 2
            if self.rules < 10 and self.first_response < 0 and not self.pressure_attempted and self.withdrawing >= minimum:
                self.answer_pressure("withdrawal")
            self.pressure_until = -1

    def deflector_timing(self, target, volley, at_launch, *, blocked):
        key = str(target)
        if volley is None or self.enemy_responses.get(key) == "answered":
            return
        if volley <= self.resisted_volleys.get(key, 0):
            return
        if blocked:
            self.resisted_volleys[key] = volley
            if key not in self.enemy_responses:
                self.enemy_responses[key] = "tried"
                return
        expected = (target, "ATTACK" if blocked else "COOLDOWN")
        if self.enemy_responses.get(key) != "tried" or at_launch != expected:
            return
        answer = "rushed_throw" if blocked else "timed_throw"
        reason = ("Started another volley into the same guard's raised defense after a deflection."
                  if blocked else "Waited for the guard to fire, then landed a new volley.")
        self.vote("fortitude", -1 if blocked else 1, reason)
        self.pressure_counts[answer] = self.pressure_counts.get(answer, 0) + 1
        self.last_exposure.pop(key, None)
        self.enemy_responses[key] = "answered"
        if self.pressure_guard == target:
            self.pressure_until = -1

    def enemy_response(self, target_id, changed, challenge):
        """One decision per guard. The first mismatch is exploratory. A late counter ends the encounter."""
        key = str(target_id)
        state = self.enemy_responses.get(key)
        if state == "answered":
            return
        if changed:
            if state is None:
                wanted = "shuriken" if challenge == "retreating guard" else "melee"
                prior = self.last_tactic or self.previous_range
                if self.rules < 11 or not prior or prior == wanted:
                    return
            self.enemy_responses[key] = "answered"
            if self.rules >= 12 and state == "repeated":
                return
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
            if self.rules >= 12 and self.ward_misses >= 2:
                return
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
        signed = self.evidence("fortitude")[0] if self.rules >= 11 else self.delta("fortitude")
        return "regroup" if signed < 0 else ""

    def reset_attempt(self):
        self.feats.clear()
        self.last_exposure.clear()
        self.last_unanswered_hit = -1
        self.last_throw_at = -1
        self.blocked_ward_actions.clear()
        self.ward_hint_serial = None
        self.pressure_until = -1
        self.recovery_until = -1
        self.setback_tactic = self.last_tactic = ""


@dataclass
class Journey:
    rooms: list = field(default_factory=list)
    run_id: str = field(default_factory=lambda: uuid4().hex)

    def enter(self, layout, trial="", planned_rooms=5):
        rules = self.rooms[-1].rules if self.rooms else JOURNEY_RULES
        prior = ""
        if self.rooms:
            previous = self.rooms[-1]
            if previous.attacks >= 2:
                if previous.throws * 3 >= previous.attacks * 2:
                    prior = "shuriken"
                elif previous.melee * 3 >= previous.attacks * 2:
                    prior = "melee"
        self.rooms.append(RoomReading(layout, trial, roster=trial or "mixed", planned_rooms=planned_rooms,
                                      rules=rules, previous_range=prior))
        return self.rooms[-1]

    def next_biome(self, completed_index):
        previous = self.rooms[completed_index - 1].biome if completed_index else ""
        return self.rooms[completed_index].next_biome(previous)

    def score_trail(self, key):
        values = [50]
        signed = weight = 0
        for room in self.rooms:
            if room.rules >= 11:
                points, strength = room.evidence(key)
                signed += points
                weight += strength
                value = 50 + 50 * signed / max(30, weight)
            else:
                value = values[-1] + room.delta(key)
            values.append(value)
        return values

    def scores(self):
        if self.rooms and self.rooms[0].rules < 11:
            return {key: round(max(0, min(100, 50 + sum(r.delta(key) for r in self.rooms)))) for key in PILLARS}
        return {key: round(max(0, min(100, self.score_trail(key)[-1]))) for key in PILLARS}

    def room_changes(self, key):
        if self.rooms and self.rooms[0].rules < 11:
            return [room.delta(key) for room in self.rooms]
        trail = self.score_trail(key)
        return [after - before for before, after in zip(trail, trail[1:])]

    def result(self):
        """A style-neutral grade. Each completed map is weighted equally."""
        count = len(self.rooms)
        clear = round(50 * sum(r.cleared for r in self.rooms) / count)
        defense = round(sum(max(0, 30 - 5 * r.injuries) for r in self.rooms) / count)
        survival = round(sum(max(0, 20 - 10 * r.deaths) for r in self.rooms) / count)
        reasons = {key: next((r.reasons[key] for r in reversed(self.rooms) if key in r.reasons),
                             "No qualifying observation.") for key in PILLARS}
        return dict(chapter=self.rooms[0].chapter, rules=self.rooms[-1].rules, score=clear + defense + survival, clear=clear, defense=defense,
                    survival=survival, maps=count, traits=self.scores(),
                    room_changes={key: self.room_changes(key) for key in PILLARS},
                    evidence=({key: sum(r.evidence_weight.get(key, 0) for r in self.rooms) / 5 for key in PILLARS}
                              if self.rooms[-1].rules >= 11 else {}),
                    reasons=reasons,
                    injuries=sum(r.injuries for r in self.rooms), deaths=sum(r.deaths for r in self.rooms))

    def snapshot(self):
        return [asdict(room) for room in self.rooms]

    @classmethod
    def restore(cls, rows):
        return cls([RoomReading(**({"rules": 6} | row)) for row in rows])
