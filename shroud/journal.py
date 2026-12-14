"""Describe observed play without turning performance or missing evidence into traits."""

from shroud.campaign import CHAPTERS
from shroud.journey import LABELS, PILLARS


def describe(store, player, current=None):
    reports = store.reports(player, 3)
    rows = current or (reports[0].get("rooms", []) if reports else [])
    rules = rows[-1].get("rules", 6) if rows else None
    scope = "Current journey" if current else "Latest finished journey"
    eligible = [r for r in reports if r.get("rules", 6) == rules]
    actions = {
        k: sum(row.get("actions_used", {}).get(k, 0) for row in rows)
        for k in ("slash", "throw", "dash")
    }
    marks = sum(bool(row.get("cleared")) for row in rows)
    hits = sum(row.get("injuries", 0) for row in rows)
    pace = rows[-1].get("pace", "") if rows else ""
    history = [r.get("result", {}).get("score") for r in reversed(eligible)]
    evidence = {}
    for key, label in zip(PILLARS, LABELS):
        observed = [r for r in rows if r.get("evidence_weight", {}).get(key, 0) > 0]
        net = [
            r.get("votes", {}).get(key, 0) * 5 + r.get("adjustments", {}).get(key, 0)
            for r in observed
        ]
        mixed_room = any(
            abs(total) < r["evidence_weight"][key] for total, r in zip(net, observed)
        )
        if not observed:
            status = "No evidence yet"
        elif min(net) < 0 < max(net):
            status = "Mixed across rooms"
        elif mixed_room:
            status = "Mixed within a room"
        elif len(observed) == 1:
            status = "Limited evidence"
        else:
            status = "Observed"
        trend = [
            r["result"]["traits"][key]
            for r in reversed(eligible)
            if key in r.get("result", {}).get("traits", {})
            and any(
                item.get("evidence_weight", {}).get(key, 0) > 0
                for item in r.get("rooms", [])
            )
        ]
        weight = sum(room["evidence_weight"][key] for room in observed)
        evidence[key] = {
            "positive": (weight + sum(net)) // 2,
            "negative": (weight - sum(net)) // 2,
            "label": label,
            "status": status,
            "rooms": len(observed),
            "trend": trend,
        }
    return dict(
        scope=scope,
        actions=actions,
        clears=marks,
        injuries=hits,
        pace=pace,
        rooms=len(rows),
        history=[n for n in history if n is not None],
        evidence=evidence,
    )


def lines(m, evidence=False):
    j = m.journal
    if not j:
        return ["No recorded journey yet."]
    if evidence:
        if not m.insights:
            return ["Behavioural insights are hidden."]
        rows = []
        for key, info in j["evidence"].items():
            sample = info["rooms"]
            val = f"   {m.traits.get(key,50)} / 100" if sample else ""
            rows.append(
                f"{info['label']}{val}   ·   {info['status']}"
                + (f"   ·   +{info['positive']} / −{info['negative']} evidence" if sample else "")
            )
            if len(info["trend"]) > 1:
                rows[-1] += "    ·    Recent " + " › ".join(map(str, info["trend"]))
        return rows + ["These readings describe choices within Shroud."]
    a = j["actions"]
    return [
        f"{len(m.medals)} / {len(CHAPTERS)} chapter lanterns   ·   {m.completed_rooms} rooms cleared",
        f"{j['scope']}   ·   {j['clears']} cleared   ·   {j['injuries']} injuries"
        if j["rooms"]
        else "Play a room to start your journal.",
        f"Blade {a['slash']}    Shuriken {a['throw']}    Dash {a['dash']}",
        "Recent performance scores   "
        + ("  ›  ".join(str(v) for v in j["history"]) or "No finished journey"),
        "Behavioural insights are " + ("available." if m.insights else "hidden."),
    ]
