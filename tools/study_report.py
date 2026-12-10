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
    level_starts, level_finishes = defaultdict(set), defaultdict(set)
    activity = defaultdict(set)
    for event in events:
        if event["rules"] != rules:
            continue
        day = date.fromisoformat(event["played_on"])
        if day > through:
            continue
        person = event["participant"]
        key = (person, event["run_id"], event["room_no"])
        chapter = event.get("chapter", 0)
        activity[person].add(day)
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
        for metrics in clears.values():
            weight, net = metrics[trait + "_weight"], metrics[trait + "_net"]
            if not weight:
                counts["unobserved"] += 1
            elif abs(net) < weight - .01:
                counts["mixed"] += 1
            else:
                counts["positive" if net > 0 else "negative"] += 1
        signals[trait] = counts
    chapters = {n: (len(starts & level_finishes[n]),len(starts)) for n,starts in sorted(level_starts.items())}
    return dict(players=len(activity), rooms=(len(entries & clears.keys()),len(entries)),
                returns=returns, signals=signals, chapters=chapters)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    parser.add_argument("--rules",type=int,default=15)
    parser.add_argument("--through",type=date.fromisoformat,required=True,metavar="YYYY-MM-DD",
                        help="Last completed UTC day covered by the export.")
    args = parser.parse_args()
    if args.csv.suffix.lower() != ".csv":
        parser.error("Use a hosted event CSV. Manual finish reports omit abandoned rooms and visit dates.")
    report = summarize(observations(args.csv),args.rules,args.through)
    print(f"Observed players: {report['players']}. Rooms with a clear / observed entries: %d / %d" % report["rooms"])
    for n,counts in report["chapters"].items():
        print(f"Chapter {n or 'free journey'} finished / started: %d / %d" % counts)
    for days,counts in report["returns"].items():
        print(f"Seen again on day {days} / eligible players: %d / %d" % counts)
    for trait,counts in report["signals"].items():
        print(trait, " | ".join(f"{key}: {counts[key]}" for key in ("positive","negative","mixed","unobserved")))
