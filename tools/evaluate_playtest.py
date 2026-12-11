"""Evaluate next-room injury prediction on players held out of training."""
import argparse
import csv
from collections import Counter
from pathlib import Path


def evaluate(rows, target="injury"):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    people = [row["participant"] for row in rows]
    if len(set(people)) < 5:
        raise ValueError("Collect observed transitions from at least five different players for a pilot comparison.")
    if len({row["rules"] for row in rows}) != 1:
        raise ValueError("Evaluate one scoring version at a time.")
    identifiers = [(row["run_id"], row["room_no"]) for row in rows]
    if len(set(identifiers)) != len(rows):
        raise ValueError("Duplicate transitions. Prepare one dataset from one collection method.")
    if target not in ("injury", "death") or any(row.get("next_room_"+target) in (None,"") for row in rows):
        raise ValueError("Prepare the transitions again with the requested outcome.")
    outcomes = [int(row["next_room_"+target]) for row in rows]
    if set(outcomes) != {0, 1}:
        raise ValueError("The dataset needs next rooms both with and without the selected outcome.")
    categorical = ("next_pace", "next_trial", "next_layout", "next_biome", "pace", "platform", "guided", "boss", "aim", "next_boss", "next_aim")
    counts = ("injuries", "deaths", "attacks", "throws", "bolts", "dodges", "offered", "cover", "touch",
              "seconds", "assisted_taps", "pace_drops")
    features = []
    for row in rows:
        values = {key: row.get(key) or "unknown" for key in categorical}
        values.update({key: float(row[key]) for key in counts if row.get(key) not in (None, "")})
        features.append(values)
    folds = GroupKFold(n_splits=min(5, len(set(people))))
    errors = {}
    for train, test in folds.split(features, outcomes, people):
        if len({outcomes[i] for i in train}) < 2:
            raise ValueError("A training fold has only one outcome. Collect more independent players.")
        model = make_pipeline(DictVectorizer(), StandardScaler(with_mean=False),
                              LogisticRegression(max_iter=500, random_state=0))
        model.fit([features[i] for i in train], [outcomes[i] for i in train])
        counts_by_pace = Counter(rows[i]["next_pace"] for i in train)
        hits = Counter(rows[i]["next_pace"] for i in train if outcomes[i])
        overall = (sum(outcomes[i] for i in train) + 1) / (len(train) + 2)
        predictions = model.predict_proba([features[i] for i in test])[:, 1]
        for i, predicted in zip(test, predictions):
            pace = rows[i]["next_pace"]
            baseline = (hits[pace] + 2 * overall) / (counts_by_pace[pace] + 2)
            control = "Touch used" if rows[i].get("touch") in (1, "1") else "No touch recorded"
            for group in ("All", control):
                for name, prob in (("Pace baseline", baseline), ("Logistic regression", predicted)):
                    per_person = errors.setdefault((group, name), {})
                    per_person.setdefault(people[i], []).append((prob - outcomes[i]) ** 2)
    return {key: (len(group), sum(sum(values) / len(values) for values in group.values()) / len(group))
            for key, group in errors.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transitions", type=Path)
    parser.add_argument("--target",choices=("injury","death"),default="injury")
    args = parser.parse_args()
    with args.transitions.open(newline="", encoding="utf8") as data:
        rows = list(csv.DictReader(data))
    try:
        results = evaluate(rows, args.target)
    except ValueError as error:
        parser.exit(2, str(error) + "\n")
    print(f"{len(rows)} transitions from {len({r['participant'] for r in rows})} players. "
          "Player-averaged held-out Brier error (lower is better).")
    for (group, name), (people, error) in sorted(results.items()):
        print(f"{group} · {people} players · {name}: {error:.4f}")
