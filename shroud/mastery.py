"""Optional stage marks. These are player goals and never votes in a reading."""

from shroud.campaign import CHAPTERS

# A move count means successful contacts, including the final blow. Misses never count.
GOALS = {
    "training_01": ("Learn a scroll", {"scroll": 1}),
    "temple_01": ("Land a slash and a throw", {"slash": 1, "shuriken": 1}),
    "temple_02": ("Slash during the Guardian’s recovery", {"counter": 1}),
    "rooftop_01": ("Dash through two guards", {"dash_targets": 2}),
    "rooftop_02": ("Deflect a bolt", {"parry": 1}),
    "rooftop_03": ("Interrupt the rush with a slash", {"interrupt": 1}),
    "misty_01": ("Hit twice from 3 tiles away", {"far": 2}),
    "misty_02": ("Land all three attacks", {"slash": 1, "dash": 1, "shuriken": 1}),
    "misty_03": ("Prune the centre bud with a throw", {"prune": 1}),
    "autumn_02": ("Finish two guards with the blade", {"finish_slash": 2}),
    "autumn_03": ("Deflect twice and reach a refuge", {"parry": 2, "refuge": 1}),
    "autumn_04": ("Counter the Guardian and deflect a bolt", {"counter": 1, "parry": 1}),
    "snow_01": ("Finish two guards with throws", {"finish_shuriken": 2}),
    "snow_02": ("Deflect and land a dash", {"parry": 1, "dash": 1}),
    "snow_04": ("Interrupt the rush and reach a refuge", {"interrupt": 1, "refuge": 1}),
    "temple_04": ("Finish a guard with a dash", {"finish_dash": 1}),
    "final_01": ("Deflect three bolts", {"parry": 3}),
    "final_02": ("Evade a whole bell sequence", {"chimes": 1}),
}


def contact(world, target, kind, distance):
    reading = world.reading
    if not reading.chapter or reading.rules < 17 or not target.shooting:
        return
    counts = reading.feats
    counts[kind] = counts.get(kind, 0) + 1
    if not target.alive:
        key = "finish_" + kind
        counts[key] = counts.get(key, 0) + 1
    if kind == "shuriken" and distance >= 288:
        counts["far"] = counts.get("far", 0) + 1
    if kind == "dash":
        counts[f"dash_{target.entity_id}"] = 1
        counts["dash_targets"] = sum(k.startswith("dash_") and k != "dash_targets" for k in counts)


def achieved(reading):
    if reading.rules < 17 or not reading.chapter or reading.layout not in GOALS:
        return False
    return all(reading.feats.get(key, 0) >= n for key, n in GOALS[reading.layout][1].items())


def label(menu):
    layout = CHAPTERS[menu.trail_selection - 1][1][menu.stage_selection - 1]
    status = "Mastered" if layout in menu.marks else "Optional"
    return f"{status} · {GOALS[layout][0]}"


def progress(reading):
    if not reading.chapter or reading.rules < 17 or reading.layout not in GOALS:
        return ""
    title, requirements = GOALS[reading.layout]
    done = sum(min(n, reading.feats.get(key, 0)) for key, n in requirements.items())
    total = sum(requirements.values())
    return ("Mastered" if done == total else f"Optional {done}/{total}") + "   ·   " + title
