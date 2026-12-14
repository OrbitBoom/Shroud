"""Collection screens read one wallet. Opening and equipping are explicit actions."""

import pygame
from shroud import relics
from shroud.ink import art, style_image, COLORS as C

PAGES = {
    "wardrobe",
    "exchange",
    "purchase",
    "collection",
    "caches",
    "cache_preview",
    "receipt",
    "field_guide",
}
TITLES = {
    "wardrobe": "Wardrobe",
    "exchange": "Seal exchange",
    "purchase": "Unlock this appearance?",
    "collection": "Collection",
    "caches": "Relic caches",
    "cache_preview": "Break the seal",
    "receipt": "Cache opened",
    "field_guide": "Boss field guide",
}


def items(menu):
    return [name for name, row in relics.ITEMS.items() if row.category == menu.category]


def waiting_summary(menu):
    pending = [row for row in menu.grants if not row["seen"]]
    if "Reedshade" not in menu.collection and any(row["token"] == "chapter-1" for row in pending):
        return "Reedshade outfit ready in Relics"
    if len(pending) == 1:
        return pending[0]["kind"] + " Cache ready in Relics"
    return f"{len(pending)} caches ready in Relics" if pending else ""


def available(menu, kind):
    return next((r for r in menu.grants if r["kind"] == kind and not r["seen"]), None)


def status(menu, name):
    return (
        "Equipped"
        if name in menu.gear.values()
        else "Owned"
        if name in menu.collection
        else f"{relics.ITEMS[name].price} seals"
    )


def options(m):
    if m.page in ("wardrobe", "exchange"):
        return [name + "  ·  " + status(m, name) for name in items(m)] + [
            "Next category",
            "Relic caches",
            "Collection",
            "Back",
        ]
    if m.page == "purchase":
        return (
            ["Unlock and equip"] if relics.ITEMS[m.preview].price <= m.seals else []
        ) + ["Back"]
    if m.page == "caches":
        return [kind + " Cache" for kind in relics.KINDS] + [
            "Seal exchange",
            "Collection",
            "Back",
        ]
    if m.page == "cache_preview":
        row = available(m, m.kind)
        return (["View reward" if row["item"] else "Break seal"] if row else []) + [
            "Back"
        ]
    if m.page == "receipt":
        return ["Equip reward", "Collect"]
    if m.page == "collection":
        return ["Wardrobe", "Relic caches", "Seal exchange", "Boss field guide", "Back"]
    return ["Back"]


def describe(m):
    if m.page in ("wardrobe", "exchange"):
        return f"{m.category}   ·   {m.seals} seals\nChoose an appearance. It never changes combat stats."
    if m.page == "purchase":
        return f"{m.preview}   ·   {relics.ITEMS[m.preview].category}\nCosts {relics.ITEMS[m.preview].price} seals. Your wallet holds {m.seals}."
    if m.page == "collection":
        return (
            f"{len(m.collection)} / {len(relics.ITEMS)} appearances\n"
            + "   ·   ".join(
                f"{c} {sum(n in m.collection for n in relics.ITEMS if relics.ITEMS[n].category==c)}/{sum(s.category==c for s in relics.ITEMS.values())}"
                for c in relics.CATEGORIES
            )
        )
    if m.page == "caches":
        return f"{sum(not r['seen'] for r in m.grants)} waiting   ·   {m.seals} seals\nNew finds first. Duplicates return {relics.DUPLICATE} seals."
    if m.page == "cache_preview":
        grant = available(m, m.kind)
        if grant and grant["item"]:
            preview = "A reward is waiting for you to collect."
        elif grant and grant["token"] == "chapter-1":
            preview = "First chapter reward · Reedshade."
        else:
            preview = "Unowned first · " + ", ".join(relics.POOLS[m.kind])
            if m.kind == "Wanderer":
                preview += ". The first chapter guarantees Reedshade."
        return m.kind + " Cache\n" + relics.KINDS[m.kind] + ".\n" + preview
    if m.page == "receipt":
        r = m.receipt
        return (
            f"{r['item']}   ·   "
            + (
                f"Already collected. Returned {r['rebate']} seals."
                if r["rebate"]
                else "Added to your collection."
            )
            + f"\nWallet · {m.seals} seals"
        )
    from shroud.bosses import PATTERNS
    from shroud.guardians import HINTS
    from shroud.ink import REGIONS

    seen = {
        REGIONS[n - 1]["boss"]
        for n in m.medals
        if 1 <= n <= len(REGIONS) and (n, 3) in m.stage_marks
    }
    return "\n".join(
        p.name + " · " + (HINTS[k] if k in seen else "Undiscovered")
        for k, p in PATTERNS.items()
    )


def presentation(m):
    if m.page == "caches":
        return {
            "cards": [
                [
                    kind + " Cache",
                    relics.KINDS[kind],
                    "Ready to open" if available(m, kind) else "View requirement",
                ]
                for kind in relics.KINDS
            ]
        }
    if m.page in ("wardrobe", "exchange", "purchase", "collection"):
        category = m.category
        selected = (
            m.preview
            if m.page == "purchase"
            else m.gear.get(category, relics.DEFAULT[category])
        )
        category = relics.ITEMS[selected].category
        return {
            "art": "wardrobe",
            "outfit": selected if category == "Outfit" else m.outfit,
            "sample": {
                "Blade": "control-slash",
                "Shuriken": "control-throw",
                "Trail": "dash-smoke",
            }.get(category),
            "tint": relics.ITEMS[selected].color,
            "category": category,
            "selection": selected,
        }
    if m.page in ("cache_preview", "receipt"):
        return {"art": "cache-open" if m.page == "receipt" else "cache-closed"}
    return {}


def transition(game, label):
    m = game.menu
    if not label:
        return False
    prev = m.page
    gates = {
        "Wardrobe": "wardrobe",
        "Relic caches": "caches",
        "Collection": "collection",
        "Seal exchange": "exchange",
        "Boss field guide": "field_guide",
    }
    if label in gates and game.player_id is not None:
        if prev not in PAGES:
            m.relic_origin = prev
        m.page = gates[label]
    elif prev not in PAGES:
        return False
    elif label in ("Back", "back"):
        m.page = {
            "cache_preview": "caches",
            "receipt": "caches",
            "purchase": m.purchase_origin,
            "field_guide": "collection",
        }.get(prev, m.relic_origin)
    elif label == "Next category":
        m.category = relics.CATEGORIES[
            (relics.CATEGORIES.index(m.category) + 1) % len(relics.CATEGORIES)
        ]
    elif prev in ("wardrobe", "exchange"):
        name = label.split("  ·  ")[0]
        if name not in items(m):
            return False
        m.preview = name
        if name in m.collection:
            game.slots.equip(game.player_id, name)
            m.message = name + " equipped."
        else:
            m.purchase_origin, m.page = prev, "purchase"
    elif prev == "purchase" and label == "Unlock and equip":
        if game.slots.equip(game.player_id, m.preview):
            m.message = m.preview + " equipped."
            m.page = m.purchase_origin
        else:
            m.message = "Your balance has changed. Check the new price and wallet."
    elif prev == "caches" and label.endswith(" Cache"):
        m.kind = label.split()[0]
        m.page = "cache_preview"
    elif prev == "cache_preview" and label in ("Break seal", "View reward"):
        row = available(m, m.kind)
        if not row:
            return True
        m.receipt = relics.open_grant(game.slots.db, game.player_id, row["token"])
        m.opened_at = pygame.time.get_ticks()
        m.page = "receipt"
        game.feedback("relic")
        if game.audio and label=="Break seal":
            game.audio.play("relic")
    elif prev == "receipt" and label in ("Collect", "Equip reward"):
        relics.collect(
            game.slots, game.player_id, m.receipt["token"], label == "Equip reward"
        )
        m.page = "wardrobe" if label == "Equip reward" else "caches"
        m.category = relics.ITEMS[m.receipt["item"]].category
    if prev != m.page:
        m.focus = 0
        if prev != "purchase":
            m.message = ""
    game.refresh_wardrobe()
    game.world.outfit = m.outfit
    game.world.gear = dict(m.gear)
    return True


def rects(m):
    opts = m.options()
    if m.page == "caches":
        return [pygame.Rect(66 + i * 390, 253, 366, 280) for i in range(3)] + [
            pygame.Rect(66 + i * 270, 639, 248, 56) for i in range(len(opts) - 3)
        ]
    return [
        pygame.Rect(588 + i % 2 * 305, 309 + i // 2 * 64, 288, 50)
        for i in range(len(opts))
    ]


def draw(m, surface):
    from shroud.interface import text, button, outfit_frame

    surface.fill(C["ink"])
    text(
        surface,
        "EARNED IN PLAY"
        if m.page in ("caches", "cache_preview", "receipt")
        else "COSMETICS ONLY",
        (66, 50),
        18,
        C["gold"],
    )
    text(surface, TITLES[m.page], (62, 78), 52, C["paper"], True)
    pygame.draw.line(surface, C["jade"], (66, 160), (1214, 160))
    for i, line in enumerate(describe(m).splitlines()):
        text(surface, line, (68, 175 + i * 31), 21, C["muted"])
    if m.page == "caches":
        for i, (kind, rect) in enumerate(zip(relics.KINDS, rects(m))):
            button(surface, "", rect, i == m.focus or rect.collidepoint(m.pointer))
            tier = kind.lower()
            area = pygame.Rect(rect.centerx - 64, rect.y + 10, 128, 128)
            surface.blit(art(tier + "-sigil", area.size), area)
            surface.blit(art("cache-closed", area.size), area)
            if tier != "wanderer":
                trace = art(tier + "-seal", (22, 22))
                surface.blit(
                    trace, trace.get_rect(center=(area.centerx, area.centery + 8))
                )
            text(
                surface,
                kind + " Cache",
                (rect.centerx, rect.y + 147),
                30,
                C["paper"],
                True,
                True,
            )
            text(
                surface,
                "Ready to open" if available(m, kind) else "View requirement",
                (rect.centerx, rect.y + 201),
                22,
                C["gold"],
                center=True,
            )
    elif m.page in ("cache_preview", "receipt"):
        elapsed = pygame.time.get_ticks() - m.opened_at
        key = (
            "cache-closed"
            if m.page == "cache_preview"
            else "cache-breaking"
            if elapsed < 320 and not m.reduced_motion
            else "cache-open"
        )
        surface.blit(art(key, (225, 225)), (160, 344))
    elif m.page in ("wardrobe", "exchange", "purchase", "collection"):
        surface.blit(art("wardrobe", (460, 337), True), (66, 295))
        view = presentation(m)
        preview = view["outfit"]
        sprite = art(
            "player-reed" if preview == "Reedshade" else "player-ink", (204, 204)
        )
        sprite = outfit_frame(sprite, preview)
        if view["category"] == "Mask":
            sprite = style_image(sprite, view["selection"], band=True)
        surface.blit(sprite, (192, 371))
        if view["sample"]:
            icon = style_image(art(view["sample"], (73, 73)), view["selection"])
            surface.blit(icon, (390, 478))
        text(
            surface,
            view["selection"],
            (296, 600),
            25,
            C["paper"],
            True,
            True,
        )
    for i, (label, rect) in enumerate(zip(m.options(), rects(m))):
        if m.page != "caches" or i >= 3:
            button(
                surface,
                label,
                rect,
                i == m.focus or rect.collidepoint(m.pointer),
                primary=m.page in ("purchase", "receipt", "cache_preview")
                and i == 0
                and label != "Back",
            )
    if m.message:
        text(surface, m.message, (640, 737), 21, C["gold"], center=True)
