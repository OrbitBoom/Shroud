"""Synthetic acquisition paths using the production SQLite wallet. Run as a module."""
import random
from statistics import mean

from shroud import relics
from shroud.save_slots import PlayerSlots


def simulate(chapters, clean, seed):
    store = PlayerSlots(":memory:")
    rng = random.Random(seed)
    p = store.create("Synthetic")
    revision = 0
    snapshots = []
    try:
        for visit, chapter in enumerate(chapters):
            run = f"test-{visit}"
            result = dict(deaths=0 if clean else 1, injuries=0 if clean else 3)
            report = dict(run_id=run, rules=17, chapter=chapter, rooms=[{}]*3, result=result)
            for stage in (1, 2, 3):
                revision = store.write(p, revision, None, report=report if stage==3 else None,
                                       award=(run, stage, 3 if stage==3 else 1))
            for row in relics.shelf(store.db, p):
                if not row["item"]:
                    relics.open_grant(store.db, p, row["token"], rng=rng)
            # A collector opens before spending, then buys the cheapest missing item.
            for name in sorted(relics.ITEMS, key=lambda k: relics.ITEMS[k].price):
                if name not in relics.equipment(store,p)[0] and not store.equip(p,name):
                    break
            snapshots.append((len(relics.equipment(store,p)[0])-len(relics.DEFAULT),
                              store.wardrobe(p)[0],len(relics.shelf(store.db,p))))
        return snapshots
    finally:
        store.close()


if __name__ == "__main__":
    for label, route, clean in (("beginner", [1,2], False), ("casual", range(1,7), False),
                                ("clean", range(1,7), True), ("replay", [1]*6, True),
                                ("two passes", list(range(1,7))*2, True)):
        rows = [simulate(route, clean, seed)[-1] for seed in range(100)]
        print(label, "synthetic mean (non-default items, wallet, caches)", *(round(mean(col),2) for col in zip(*rows)))
