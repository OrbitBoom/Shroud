"""Make one supervised example per observed room transition from a Supabase CSV or local exports."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

FEATURES = ("keys", "mouse", "boss_cycles", "boss_hits", "seconds", "touch", "attacks", "melee", "throws", "distant", "bolts", "dodges", "injuries",
            "deaths", "offered", "cover", "guard", "counter", "withdrawal", "overcommit", "ward_misses",
            "fortitude_weight", "adaptability_weight", "risk_taking_weight", "used_slash", "used_throw",
            "used_dash", "mastery", "hits_shuriken", "hits_slash", "hits_dash", "recovery", "overlap",
            "early_return", "rushed_throw", "timed_throw", "assisted_taps", "pace_drops")
CONTEXT = ("participant", "run_id", "room_no", "rules", "pace", "biome", "layout", "guided", "chapter",
           "platform", "boss", "aim", "next_pace", "next_biome", "next_layout", "next_trial", "next_boss", "next_aim")


def observations(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                yield json.loads(row["event"])
        return
    raw = path.read_bytes()
    payload = json.loads(raw)
    participant = payload.get("participant") or hashlib.sha256(raw).hexdigest()[:24]
    for index, run in enumerate(payload["runs"]):
        if run.get("developer"):
            continue
        for n, room in enumerate(run["rooms"], 1):
            if not room.get("cleared"):
                continue
            metrics = {key: room.get(key) for key in FEATURES}
            metrics.update(room.get("pressure_counts", {}))
            metrics.update(keys=int(room.get("used_keys", False)) if run.get("rules",6)>=17 else None,
                           mouse=int(room.get("used_mouse", False)) if run.get("rules",6)>=17 else None,
                           seconds=room.get("seconds_played"), touch=int(room.get("used_touch", False)),
                           bolts=room.get("aimed_bolts"), mastery=room.get("mastery_at_entry"))
            for action in ("slash", "throw", "dash"):
                metrics["used_" + action] = room.get("actions_used", {}).get(action, 0)
            for weapon in ("shuriken", "slash", "dash"):
                metrics["hits_" + weapon] = room.get("hits_by_weapon", {}).get(weapon, 0)
            for key in ("offered", "cover", "guard", "counter", "withdrawal", "overcommit", "recovery",
                        "overlap", "early_return", "rushed_throw", "timed_throw"):
                metrics[key] = room.get("pressure_counts", {}).get(key, 0)
            for key in ("fortitude", "adaptability", "risk_taking"):
                metrics[key + "_weight"] = min(15, room.get("evidence_weight", {}).get(key, 0))
            yield dict(boss=room.get("boss_kind","none"),aim=room.get("aim_mode","unknown"),stage="clear", participant=participant, run_id=run.get("run_id", f"{participant}-{index}"),
                       room_no=n, rules=run.get("rules", 6), pace=room.get("pace") or run["difficulty"],
                       entry_pace=room.get("entry_pace") or run["difficulty"], guided=room.get("guided", False),
                       chapter=room.get("chapter", 0), platform=room.get("platform", "unknown"), biome=room["biome"],
                       layout=room["layout"], trial=room.get("trial") or "none", metrics=metrics)


def examples(events, rules):
    rooms = {}
    owners = {}
    for event in events:
        if event["rules"] == rules and event["stage"] in ("enter", "clear", "death"):
            if owners.setdefault(event["run_id"], event["participant"]) != event["participant"]:
                raise ValueError("A run appears under two participant IDs. Use one collection method per cohort.")
            key = event["participant"], event["run_id"], event["room_no"]
            outcomes = rooms.setdefault(key, {})
            outcomes[event["stage"]] = event
    for (person, run, number), outcomes in sorted(rooms.items()):
        if "clear" not in outcomes:
            continue
        previous = outcomes["clear"]
        following = rooms.get((person, run, number + 1), {})
        after = following.get("clear") or following.get("death")
        if after:
            row = {key: previous.get(key) for key in CONTEXT if not key.startswith("next_")}
            row.update({key: previous["metrics"].get(key) for key in FEATURES})
            entry = following.get("enter", {})
            # Aim can be changed during a fight. Only its value at entry can predict that fight.
            yield dict(row, next_boss=entry.get("boss", after.get("boss")), next_aim=entry.get("aim"),
                       next_room_death=int("death" in following or (after["metrics"].get("deaths") or 0)>0),
                       next_pace=after.get("entry_pace") or after["pace"],
                       next_biome=after["biome"], next_layout=after["layout"], next_trial=after["trial"],
                       next_room_injury=int("death" in following or after["metrics"]["injuries"] > 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rules", type=int, default=17)
    args = parser.parse_args()
    rows = examples((event for path in args.inputs for event in observations(path)), args.rules)
    with args.output.open("x", encoding="utf8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=(*CONTEXT, *FEATURES, "next_room_injury", "next_room_death"))
        writer.writeheader()
        count = 0
        for row in rows:
            writer.writerow(row)
            count += 1
    print(f"{count} observed transitions written to {args.output}")


if __name__ == "__main__":
    main()
