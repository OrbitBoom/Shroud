"""Restore a journey at rest using JSON data and freshly constructed scene objects."""
from pygame import Vector2
from shroud.enemy import EnemyState
from shroud.player import PlayerState
from shroud.settings import BAMBOO_SHOT_HITS


def rng_state(raw):
    version, numbers, gaussian = raw
    return version, tuple(numbers), gaussian


def capture(game):
    world, run, rewards = game.world, game.run_state, game.rewards
    player = world.player
    return dict(version=1, run_id=game.journey.run_id, layouts=run.level_ids, index=run.index, biome=world.room.biome,
                biome_override=run.biome_override, difficulty=world.difficulty,
                route_rng=run.rng.getstate(), reward_rng=rewards.rng.getstate(),
                rooms=game.journey.snapshot(), mastery=world.mastery, study_id=world.study_id, entry_ranks=world.entry_ranks,
                position=tuple(player.position),
                facing=tuple(player.facing), health=player.health, cooldowns=player.cooldowns,
                cooldown_totals=player.cooldown_totals, invulnerability=player.invulnerability,
                time=world.time, elapsed=world.elapsed, biome_elapsed=world.biome_elapsed,
                boss_beat=world.warden.beat if world.warden else 0,
                action_serial=world.history.action_serial,
                route_state=world.route_state, stats=world.stats, complete=world.complete,
                checkpoint=world.checkpoint, refuge_defeats=world.refuge_defeats, enemies=[(e.health, e.ward, tuple(e.position)) for e in world.enemies],
                bamboo=[b.shots_taken for b in world.room.bamboo],
                caches={c.key: [c.claimed, c.offers, c.offer_id, c.offer_details] for c in world.caches},
                rewards={key: getattr(rewards, key) for key in
                         ("ranks", "stored", "active", "remaining", "flow_previous", "offer_serial")})


def restore_scene(game, saved):
    world, rewards = game.world, game.rewards
    world.entry_ranks = saved.get("entry_ranks", {})
    player = world.player
    world.history.action_serial = saved["action_serial"]
    player.position = Vector2(saved["position"])
    player.facing = Vector2(saved["facing"])
    player.aim_direction = player.facing.copy()
    for key in ("health", "cooldowns", "cooldown_totals", "invulnerability"):
        setattr(player, key, saved[key])
    player.health = min(player.health, player.max_health)
    if not player.alive:
        player.state = PlayerState.DEAD
        world.history.status = "death"
    for key in ("time", "elapsed", "biome_elapsed", "route_state", "stats", "complete", "checkpoint"):
        setattr(world, key, saved[key])
    if world.reading.rules >= 9 and not world.complete:
        # Bolts and guard warnings restart on load. Only a fresh warning can be answered.
        world.reading.last_throw_at = -1
        world.reading.pressure_until = -1
        if not world.reading.ward_answered:
            world.reading.ward_hint_serial = None
    if world.warden:
        world.warden.beat = saved.get("boss_beat",0)
    world.refuge_defeats = saved.get("refuge_defeats")
    for enemy, saved_enemy in zip(world.enemies, saved["enemies"], strict=True):
        enemy.health, enemy.ward = saved_enemy[:2]
        enemy.health = min(enemy.health, enemy.max_health)
        if len(saved_enemy) > 2:
            enemy.position = Vector2(saved_enemy[2])
        if not enemy.alive:
            enemy.state = EnemyState.DEAD
    # Older quota saves may have placed the ward on a single route.
    if world.room.route_quotas and not world.complete:
        ward = next((e.ward for e in world.enemies if e.alive and e.ward), "")
        if ward:
            for enemy in world.enemies:
                if enemy.alive and enemy.shooting and enemy is not world.warden:
                    enemy.ward = ward
    world.room.refresh_gates(world.enemies)
    for screen, hits in zip(world.room.bamboo, saved["bamboo"], strict=True):
        screen.shots_taken = hits
        screen.broken = hits >= BAMBOO_SHOT_HITS
    for cache in world.caches:
        cache.claimed, offers, cache.offer_id, cache.offer_details = saved["caches"][cache.key]
        cache.offers = tuple(offers) if offers else None
    for key, value in saved["rewards"].items():
        setattr(rewards, key, value)
    game.run_rng.setstate(rng_state(saved["route_rng"]))
    rewards.rng.setstate(rng_state(saved["reward_rng"]))
    game.camera.follow(player.position, 0, snap=True)
