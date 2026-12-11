"""Cosmetic inventory. Each earning milestone has one permanent receipt per player."""

import json
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    category: str
    price: int
    color: tuple | None


ITEMS = {
    "Ink": Style("Outfit", 0, None),
    "Ember": Style("Outfit", 2, (225, 105, 69)),
    "Jade": Style("Outfit", 5, (102, 215, 169)),
    "Moon": Style("Outfit", 9, (152, 182, 250)),
    "Reedshade": Style("Outfit", 6, (139, 194, 118)),
    "Cloth": Style("Mask", 0, None),
    "Goldleaf": Style("Mask", 4, (235, 192, 109)),
    "Plum silk": Style("Mask", 4, (188, 125, 164)),
    "Iron": Style("Blade", 0, None),
    "Dawnsteel": Style("Blade", 6, (255, 207, 118)),
    "Riverglass": Style("Blade", 5, (138, 220, 206)),
    "Steel": Style("Shuriken", 0, None),
    "Moonstone": Style("Shuriken", 5, (173, 198, 255)),
    "Cinder": Style("Shuriken", 4, (255, 153, 88)),
    "Smoke": Style("Trail", 0, None),
    "Fireflies": Style("Trail", 6, (247, 209, 110)),
    "Reed mist": Style("Trail", 4, (140, 222, 180)),
    "Plum rain": Style("Trail", 10, (244, 157, 179)),
    "Frost": Style("Blade", 10, (180, 206, 255)),
    "Sunwheel": Style("Shuriken", 10, (255, 200, 85)),
}
CATEGORIES = tuple(dict.fromkeys(s.category for s in ITEMS.values()))
DEFAULT = {v.category: k for k, v in ITEMS.items() if v.price == 0}
KINDS = {
    "Wanderer": "First clear of each chapter",
    "Spirit": "Every three finished free journeys of at least two stages",
    "Shrine": "Finish a boss chapter without a defeat, once per chapter",
}
POOLS = {
    "Wanderer": ("Reedshade", "Goldleaf", "Reed mist", "Cinder"),
    "Spirit": ("Riverglass", "Plum silk", "Cinder", "Moonstone", "Jade"),
    "Shrine": ("Dawnsteel", "Fireflies", "Moon", "Goldleaf", "Moonstone"),
}
DUPLICATE = 2
OUTFITS = {k: (v.price, v.color) for k, v in ITEMS.items() if v.category == "Outfit"}


def install(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS relic_grants(player INTEGER NOT NULL, token TEXT NOT NULL,
            kind TEXT NOT NULL, item TEXT, rebate INTEGER NOT NULL DEFAULT 0, seen INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(player,token));
        CREATE TABLE IF NOT EXISTS free_finishes(player INTEGER NOT NULL, run TEXT NOT NULL, PRIMARY KEY(player,run));
        INSERT OR IGNORE INTO relic_grants(player,token,kind)
            SELECT player,'chapter-' || chapter,'Wanderer' FROM chapter_medals;
    """)


def award(db, player, report):
    chapter = report.get("chapter", 0)
    if chapter:
        grant(db, player, f"chapter-{chapter}", "Wanderer")
        if report.get("rules", 0) >= 16 and report["result"]["deaths"] == 0:
            grant(db, player, f"mastery-{chapter}", "Shrine")
    elif report.get("run_id") and len(report.get("rooms", ())) >= 2:
        db.execute(
            "INSERT OR IGNORE INTO free_finishes VALUES(?,?)",
            (player, report["run_id"]),
        )
        count = db.execute(
            "SELECT count(*) FROM free_finishes WHERE player=?", (player,)
        ).fetchone()[0]
        if count and count % 3 == 0:
            grant(db, player, f"free-{count}", "Spirit")


def grant(db, player, token, kind):
    db.execute(
        "INSERT OR IGNORE INTO relic_grants(player,token,kind) VALUES(?,?,?)",
        (player, token, kind),
    )


def shelf(db, player):
    return [
        dict(row)
        for row in db.execute(
            "SELECT token,kind,item,rebate,seen FROM relic_grants WHERE player=? ORDER BY rowid",
            (player,),
        )
    ]


def open_grant(db, player, token, *, rng=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM relic_grants WHERE player=? AND token=?", (player, token)
        ).fetchone()
        if row is None:
            raise ValueError("Earn this cache before opening it.")
        if row["item"] is None:
            owned = {r[0] for r in db.execute("SELECT name FROM outfits WHERE player=?", (player,))}
            pool = POOLS[row["kind"]]
            unseen = [item for item in pool if item not in owned]
            name = (
                "Reedshade"
                if token == "chapter-1"
                else (rng or random.SystemRandom()).choice(unseen or pool)
            )
            db.execute(
                "UPDATE pilot_activity SET caches=min(1000000,caches+1) WHERE player=?",
                (player,),
            )
            added = db.execute(
                "INSERT OR IGNORE INTO outfits VALUES(?,?,0)", (player, name)
            ).rowcount
            db.execute(
                "UPDATE relic_grants SET item=?,rebate=? WHERE player=? AND token=?",
                (name, 0 if added else DUPLICATE, player, token),
            )
        return dict(
            db.execute(
                "SELECT token,kind,item,rebate,seen FROM relic_grants WHERE player=? AND token=?",
                (player, token),
            ).fetchone()
        )


def equipment(store, player):
    unlocked = set(DEFAULT.values()) | {
        r[0]
        for r in store.db.execute("SELECT name FROM outfits WHERE player=?", (player,))
    }
    equipped = {
        c: store.preference(player, "outfit" if c == "Outfit" else "style_" + c, base)
        for c, base in DEFAULT.items()
    }
    return unlocked, {
        c: name
        if name in unlocked and name in ITEMS and ITEMS[name].category == c
        else DEFAULT[c]
        for c, name in equipped.items()
    }


def equip(store, player, name):
    style = ITEMS[name]
    db = store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        balance = store.wardrobe(player)[0]
        owned, worn = equipment(store, player)
        if name not in owned:
            if style.price > balance:
                return False
            db.execute("INSERT INTO outfits VALUES(?,?,?)", (player, name, style.price))
            db.execute(
                "UPDATE pilot_activity SET purchases=min(1000000,purchases+1) WHERE player=?",
                (player,),
            )
        if worn[style.category] != name:
            db.execute(
                "UPDATE pilot_activity SET equips=min(1000000,equips+1) WHERE player=?",
                (player,),
            )
        key = "outfit" if style.category == "Outfit" else "style_" + style.category
        db.execute(
            "INSERT OR REPLACE INTO preferences VALUES(?,?,?)",
            (player, key, json.dumps(name)),
        )
    return True


def collect(store, player, token, wear):
    db = store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT item FROM relic_grants WHERE player=? AND token=? AND item IS NOT NULL",
            (player, token),
        ).fetchone()
        if row is None:
            raise ValueError("Open this cache first.")
        if wear:
            item = row[0]
            category = ITEMS[item].category
            key = "outfit" if category == "Outfit" else "style_" + category
            if store.preference(player, key, DEFAULT[category]) != item:
                db.execute(
                    "INSERT OR REPLACE INTO preferences VALUES(?,?,?)",
                    (player, key, json.dumps(item)),
                )
                db.execute(
                    "UPDATE pilot_activity SET equips=min(1000000,equips+1) WHERE player=?",
                    (player,),
                )
        db.execute(
            "UPDATE relic_grants SET seen=1 WHERE player=? AND token=?", (player, token)
        )
