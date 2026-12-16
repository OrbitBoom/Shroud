"""Aggregate voluntarily received native Story exports locally. No network or ML."""
import argparse
from collections import Counter
import json
from pathlib import Path
from uuid import UUID

FORMAT = "shroud-native-6"
SIGNALS = ("parry", "resolve", "cover", "mirror", "pursuit", "shield", "pressure")


def identifier(value):
    if not isinstance(value, str):
        raise ValueError("Missing ID")
    return str(UUID(value))


def read_report(path):
    """Accept a bounded, versioned envelope and validate every field used below."""
    if path.stat().st_size > 1_000_000:
        raise ValueError("File exceeds one MB")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Not a Story rules 6 report")
    identifier(data.get("report"))
    rows = data.get("rows")
    if not isinstance(rows, list) or len(rows) > 60:
        raise ValueError("Expected at most 60 attempts")
    for row in rows:
        if not isinstance(row, dict) or row.get("rules") != 6:
            raise ValueError("Unexpected rules")
        identifier(row.get("attemptID"))
        identifier(row.get("sessionID"))
        for key in ("assisted", "dusk", "won", "expedition"):
            if type(row.get(key)) is not bool:
                raise ValueError("Missing context")
        for key, upper in (("stage", 18), ("pace", 3)):
            if type(row.get(key)) is not int or not 0 <= row[key] < upper:
                raise ValueError("Invalid stage or pace")
        if row.get("fighter") not in ("Kite", "Ronin", "Ink"):
            raise ValueError("Unknown fighter")
        signals = row.get("opportunities")
        if not isinstance(signals, dict) or any(k not in SIGNALS or type(v) is not int or v not in (-1, 1)
                                                for k, v in signals.items()):
            raise ValueError("Invalid signals")
        if row["assisted"] and signals:
            raise ValueError("Unexpected assisted observations")
    return rows


def summarize(files):
    """Deduplicate overlapping snapshots by attempt. Sessions are app launches, never people."""
    unique = {}
    copies = 0
    for path in files:
        for row in read_report(path):
            key = identifier(row["attemptID"])
            if key in unique:
                if unique[key] != row:
                    raise ValueError("Conflicting attempt IDs")
                copies += 1
            unique[key] = row
    outcomes = {}
    observations = {name: Counter() for name in SIGNALS}
    sessions = set()
    for row in unique.values():
        sessions.add(identifier(row["sessionID"]))
        level = row["stage"] + 1 + 18 * row["dusk"]
        fighter = "Ronin" if row["fighter"] == "Kite" else row["fighter"]
        group = f"{level}/{row['pace']}/{fighter}/" + ("assisted" if row["assisted"] else "manual")
        if row["expedition"]:
            group += "/expedition"
        outcomes.setdefault(group, Counter())["clears" if row["won"] else "defeats"] += 1
        if row["assisted"]:
            continue
        for name, counts in observations.items():
            sign = row["opportunities"].get(name, 0)
            counts[{1: "positive", -1: "negative", 0: "unobserved"}[sign]] += 1
    return {"attempts": len(unique), "duplicate_rows": copies, "app_sessions": len(sessions),
            "outcomes_by_level_pace_fighter_controls": outcomes, "manual_responses": observations}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Private directory of consented JSON reports only")
    args = parser.parse_args()
    files = sorted(args.directory.glob("*.json"))
    if not files:
        parser.error("No JSON reports found")
    print(json.dumps(summarize(files), indent=2, sort_keys=True))
