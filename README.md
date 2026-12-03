# Shroud

Shroud is a desktop ninja game built with Python and pygame-ce. Choose 1–18 handcrafted maps and fight with a blade, shurikens and a dash. Five maps is the default. How you handle one room helps choose the next layout, terrain and patrol. A local profile lets you resume a journey and inspect the decisions behind its final scores.

![First Lantern in bamboo terrain, with the guard objective, minimap and available actions](docs/first-lantern.png)

## Play

For the submission version with scoring rules 10, follow **Run from source** below. The earlier v0.1.1 playtest uses scoring rules 6 and is available for [Mac](https://github.com/OrbitBoom/Shroud/releases/download/playtest-v0.1.1/Shroud-Mac.zip) and [Windows](https://github.com/OrbitBoom/Shroud/releases/download/playtest-v0.1.1/Shroud-Windows.zip).

Choose **New profile**, enter a name, and try **Tutorial**. Its safe drills teach blade, stars, sprint, dash, Shadow Echo, deflection, cover, wards and scrolls. Enter skips the current drill. In **Play**, choose the number of maps and a pace. Two or more maps show the world reacting to your play. A single-map journey uses The Pilgrim Fork, which has a guarded route choice and several enemy roles. Balanced includes moving enemies. Move with WASD, aim with the mouse, left-click to slash, right-click to throw, tap Space to dash or hold it to sprint. E opens chests. Tab opens the map. Defeat gold-marked guards to open the exit. On a map marked “Either route counts”, either path contributes to the required total. Enter advances at clearance or retries after death.

## Run from source

Use Python **3.10 or newer** with pip. Clone the repository, then run the commands for your system in its root folder.

```sh
git clone https://github.com/OrbitBoom/Shroud.git
cd Shroud
```

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

On Windows (PowerShell):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

In the examples below, use the Python executable from that same environment. No environment variables, API keys, external datasets or running server are required. Layouts, sounds, fonts and sprites load from the checkout.

## Try the adaptive demo

```sh
python main.py --level training_01 --levels 2 --seed 30 --developer
```

This starts a short demonstration directly on First Lantern. From a clear lane, make at least two aimed throws from 150 pixels or more at the armed sentry. Keep most of your attacks at that range. Clear the gold marks and reach the shrine. The clearance screen explains which terrain and patrol come next. Continue and try the counter against the mint-ringed guard. The seed makes the starting setup reproducible. Adding a manual biome pin overrides adaptive terrain. For a quick view of one specific condition, try `python main.py --level temple_01 --biome snow`.

![Developer clearance screen after a ranged opening, showing the evidence for the next encounter](docs/demo-clearance.png)

In the pictured two-map run, all five eligible attacks were throws. Risk taking still rose by 12.5 because the player advanced after a guard aimed. The throws selected Crosswind and a close-combat challenge.

For a saved run, launch with **no arguments**, create or select a named profile and choose Play. **My profile → Export playtest data** exports completed runs from that profile as JSON. One finish is enough for a score and an export. Source launches write in the current working directory. The frozen Mac app uses Downloads when available. Local names are selectable by anyone who shares the same operating-system account. Saves live in `~/.shroud/players.sqlite3`. Profiles are device-local.

## How the scores work

Every fresh journey starts Fortitude, Adaptability and Risk taking at 50. Resuming restores that journey. Each room can add or subtract up to **50 ÷ chosen number of maps** per trait. For five maps the limit is ±10. A normal observation has weight 5. One observation moves the trait by half the room limit, two agreeing observations can earn the full limit, and opposite observations offset each other. A room with no evidence contributes zero. My profile shows each room’s change, the latest reason and an average of up to three completed runs scored under the same rules.

| Measure | Evidence that raises it | Evidence that lowers it |
| --- | --- | --- |
| Fortitude | During an exposed guard warning, hold physical cover for 0.35 seconds, slash toward an incoming bolt that is about to reach you, or make two aimed engagements at least a second apart after an injury. One answer per warning window. A defensive attempt can count even if the bolt hits. | Back directly away in the open for one continuous second during the warning window, before attempting an attack. The observation settles as soon as the second elapses. Idle time, death, ordinary damage and a flawless clear are neutral by themselves. |
| Adaptability | Answer a ward with its requested weapon, or change range after testing a retreating guard, an aiming deflector or a tank’s armour. A prompt correction turns the encounter positive. If no specific response scored, switching the room’s weapon majority toward the requested range can also count. | Repeat the ineffective approach against the same guard or a ward. The first unsuccessful try is exploratory. On a compulsory ward, two more wrong actions launched after its hint form a second negative observation. Eventually opening it earns one positive, so repeated persistence stays visible in the final score. If a room-wide challenge is the only evidence, keeping the old two-thirds majority can lower the trait. A slash and an offensive dash are both melee. |
| Risk taking | Advance toward the warning origin in the open for 0.35 consecutive seconds, or choose the exposed fork while both shortcut archers guard it. | Hold physical cover for 0.35 seconds during the warning window, or take the sheltered fork under the same conditions. Each guard supplies at most one risk observation per room. Weapon, attack distance and scroll choice are neutral. |
| Final performance grade | Average the per-room clearance (50), defense (up to 30) and survival (up to 20) components, round each, then add. The three style scores are separate. | An injury reduces that room’s defense by 5, and a death reduces its survival by 10. Each component bottoms out at zero. |

Internally, add the signed evidence for a trait and divide by the larger of 10 and the sum of its evidence weights. Multiply by the room limit. A concrete ward or guard response weighs 5 and a room-wide range response weighs 3. After a room with at least two attacks and a two-thirds throwing majority, Crosswind checks attacks against ordinary unwarded ninjas during actual gusts. With at least two such attacks, a two-thirds melee majority gives +3 raw adaptability evidence and a two-thirds throwing majority gives −3. This can coexist with a separate ward response. Mixed choices, calm periods and specialist counters supply no gust evidence. Sum the room changes before rounding the displayed trait. Echo hits and practice drills supply no voluntary weapon evidence. Earlier completed reports retain their original scores.

**Why that terrain came next.** The director compares shares from the room just cleared. Throws and melee qualify at two thirds, movement dodges and guard/cover responses at one half. Each needs at least two matching observations. They favour Crosswind, Bamboo grove, Snow and Marsh respectively. Higher share wins, then more supporting observations, then the first route on ties. After two deaths, Training grounds takes priority when available. Adaptive terrain always changes from the current room. A strong tactic can bring an earlier terrain back. Route and variety fill gaps. A manual biome pin overrides the choice. Patrols are selected separately, so distant throws can prompt a close ward and repeated melee can prompt a throwing ward.

## Source map

| Location | Responsibility |
| --- | --- |
| `main.py`, `shroud/game.py` | Launch options, input, simulation steps, scene transitions and save coordination |
| `player.py`, `enemy.py`, `combat.py` in `shroud/` | Action states, enemy roles, hits, wards, projectiles and Echo |
| `shroud/journey.py`, `campaign.py`, `biomes.py`, `level.py` | Evidence and scores, layout selection, terrain rules and room geometry |
| `shroud/tutorial.py` | Practice stages, training archer, cover and scroll drills |
| `shroud/rewards.py`, `reward_ui.py` | Upgrade choices, effects and selection screen |
| `shroud/drawing.py`, `interface.py`, `desktop.py`, `navigation.py`, `audio.py`, `assets.py` | World rendering, menus, window scaling, minimap, sound and art lookup |
| `shroud/checkpoint.py`, `save_slots.py` | Restore scene state; store named profiles and finished-run reports |
| `shroud/history.py`, `profiling.py`, `profile_store.py` | Event history and separate opt-in diagnostic journal (`python main.py --profile`) |
| `shroud/settings.py`, `data/levels/`, `assets/` | Tuning, 18 playable layouts and bundled audiovisual content |
| `tests/`, `shroud/level_validation.py`, `tools/` | Automated checks, geometry validation, map previews, power-up lab and Windows packaging |
| `design/` | Planning references, including encounter drafts |

## Verify

```sh
python -m pytest -q
python -m shroud.level_validation
python main.py --headless --level training_01 --frames 3
```

For the same starting seed played two ways, run `python -m pytest -q tests/test_journeys.py -k same_seed_opposite`. This test drives movement and combat, enters the following map, and checks that the appropriate guard counter works.

## Evaluation and limits

Two testers each completed one five-room journey on the previous playtest, at different difficulties. The reports exposed repeated blocked attacks and a scoring rule that could penalize someone who solved the required counter. The revised source gives counter hints in the playfield, recognizes a corrected response, records weapons separately and checks defensive attempts under pressure. The original playtest files remain private. These reports predate the new rules. Repeatability, human understanding of the new hints, and the frequency of positive and negative scores still need human testing. The traits describe behaviour inside Shroud. They have no established validity as measures of real-world personality. Chest placement is concentrated in the opening map. Cloud accounts and mobile controls are outside this desktop release.

The project grew from an October combat sandbox into connected maps and terrain effects, then gained power-ups, a guided tutorial and local saves in November. The playtest builds made it possible to collect feedback on actual journeys. The submission changes address the scoring and combat issues that surfaced there.

## Credits

[pygame-ce](https://pyga.me/) provides input, rendering, sound and collision primitives. [pytest](https://pytest.org/) runs the tests. Python’s standard library provides SQLite, JSON and seeded randomness. The project uses bundled game art and audio, with Spectral and Source Sans 3 fonts. The font authors and distribution terms are in the [Spectral licence](assets/fonts/Spectral-LICENSE.txt) and [Source Sans 3 licence](assets/fonts/SourceSans3-LICENSE.txt).
