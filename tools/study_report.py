"""Summarize opt-in room entries, follow-up and score evidence from an owner-exported CSV."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

if __package__:
    from .prepare_playtest import observations
else:
    from prepare_playtest import observations


def summarize(events, rules, through):
    entries, clears = set(), {}
    outcomes, room_context, failed = {}, {}, set()
    level_starts, level_finishes = defaultdict(set), defaultdict(set)
    activity = defaultdict(set)
    engagement=defaultdict(Counter)
    boss_entries,boss_clears=defaultdict(set),defaultdict(set)
    for event in events:
        if event["rules"] != rules:
            continue
        day = date.fromisoformat(event["played_on"])
        if day > through:
            continue
        person = event["participant"]
        key = (person, event["run_id"], event["room_no"])
        chapter = event.get("chapter", 0)
        if event["stage"] == "enter" or key not in room_context:
            room_context[key] = (event.get("layout","unknown"), event.get("platform","unknown"),
                                 event.get("entry_pace",event.get("pace","unknown")), event.get("aim","unknown"))
        if event["stage"] != "enter":
            score = (event["stage"] == "clear", event.get("attempt",0))
            if key not in outcomes or outcomes[key][0] < score:
                outcomes[key] = score,event["metrics"]
            if event["stage"]=="death" or event["metrics"].get("deaths",0):
                failed.add(key)
        activity[person].add(day)
        if rules>=16:
            # These are cumulative counters since consent. Never sum repeated room snapshots.
            for field in ("cache_opens","seal_purchases","gear_changes"):
                engagement[event["participant"]][field]=max(engagement[event["participant"]][field],event["metrics"].get(field,0))
            boss=event.get("boss","none")
            if boss!="none" and event["stage"] in ("enter","clear"):
                (boss_entries if event["stage"]=="enter" else boss_clears)[boss].add(key)
        if event["stage"] == "enter":
            entries.add(key)
            if event["room_no"] == 1:
                level_starts[chapter].add(key[:2])
        elif event["stage"] == "clear":
            clears[key] = event["metrics"]
            if event["room_no"] == event["room_count"]:
                level_finishes[chapter].add(key[:2])
    returns = {}
    for days in (1,7):
        eligible = [dates for dates in activity.values() if min(dates) + timedelta(days=days) <= through]
        returns[days] = (sum(min(dates) + timedelta(days=days) in dates for dates in eligible), len(eligible))
    signals = {}
    for trait in ("risk_taking","adaptability","fortitude"):
        counts = Counter()
        for key in entries & clears.keys():
            metrics = clears[key]
            weight, net = metrics[trait + "_weight"], metrics[trait + "_net"]
            if not weight:
                counts["unobserved"] += 1
            elif abs(net) < weight - .01:
                counts["mixed"] += 1
            else:
                counts["positive" if net > 0 else "negative"] += 1
        signals[trait] = counts
    chapters = {n: (len(starts & level_finishes[n]),len(starts)) for n,starts in sorted(level_starts.items())}
    cohorts = defaultdict(Counter)
    for key in entries:
        metrics = outcomes.get(key,(None,{}))[1]
        modes = "+".join(k for k in ("touch","keys","mouse") if metrics.get(k)) or "unobserved"
        bucket = cohorts[(*room_context[key],modes)]
        bucket["entered"] += 1
        bucket["cleared"] += key in clears
        bucket["failed"] += key in failed
        bucket["recovered"] += key in failed and key in clears
        bucket["unresolved"] += key not in clears
        bucket["injured"] += metrics.get("injuries",0)>0
        bucket["objective"] += metrics.get("objective",0)
    return dict(cohorts=dict(cohorts),missing=dict(no_entry=len(outcomes.keys()-entries),
                no_outcome=len(entries-outcomes.keys()),death_without_clear=len((failed&entries)-clears.keys())),
                players=len(activity), rooms=(len(entries & clears.keys()),len(entries)),
                returns=returns, signals=signals, chapters=chapters,engagement=dict(sum(engagement.values(),Counter())),
                bosses={b:(len(keys & boss_clears[b]),len(keys)) for b,keys in boss_entries.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    parser.add_argument("--rules",type=int,default=18)
    parser.add_argument("--through",type=date.fromisoformat,required=True,metavar="YYYY-MM-DD",
                        help="Last completed UTC day covered by the export.")
    args = parser.parse_args()
    if args.csv.suffix.lower() != ".csv":
        parser.error("Use a hosted event CSV. Manual finish reports omit abandoned rooms and visit dates.")
    report = summarize(observations(args.csv),args.rules,args.through)
    print(f"Observed players: {report['players']}. Rooms with a clear / observed entries: %d / %d" % report["rooms"])
    print("Missing observations",report["missing"])
    if args.rules >= 17:
        print("Layout / platform / starting pace / aim / observed controls | entries, clears, deaths, recoveries, unresolved, injured, mastery")
        for cohort, tally in sorted(report["cohorts"].items()):
            print(" / ".join(cohort), "|", *(tally[k] for k in
                  ("entered","cleared","failed","recovered","unresolved","injured","objective")))
    for n,counts in report["chapters"].items():
        print(f"Chapter {n or 'free journey'} finished / started: %d / %d" % counts)
    for days,counts in report["returns"].items():
        print(f"Seen again on day {days} / eligible players: %d / %d" % counts)
    for trait,counts in report["signals"].items():
        print(trait, " | ".join(f"{key}: {counts[key]}" for key in ("positive","negative","mixed","unobserved")))

    if args.rules>=16:
        print("Reward actions since consent (observed before a submitted room):",report["engagement"])
        print("Boss-stage clears / observed entries:",report["bosses"])
