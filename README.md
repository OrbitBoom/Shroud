# SHROUD

[Get Shroud for Windows or Mac](https://github.com/OrbitBoom/Shroud/releases/latest). Download your platform’s ZIP and extract it. Double-click **Play Shroud** on Windows or **Shroud.app** on Mac. Both downloads include Python.


SHROUD is a top-down action game built with Python and pygame-ce. Fight through
handcrafted maps using slashes, shuriken, dashes and a Shadow Echo that repeats
your next attack from the spot you left behind.

The default journey runs from **First Lantern** to **The Joined Roads** in five different maps. How you fight helps select the intervening maps and the guards you face. Each layout supports grounds, snow, marsh, crosswind and bamboo conditions. Clear the gold-marked guards to open the seals, then follow the map to the exit.

## Run from source

Requires **Python 3.10 or newer**.

```sh
git clone https://github.com/TheUnknownBSYT/Shroud.git
cd Shroud
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On Windows, create and activate the environment with:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Run the game from the cloned source tree so the map data and artwork are available.

Choose **New profile**, type a name and press **Create profile**. On your next visit, choose **Play as** with that name. Profiles are free and stored on this computer under `~/.shroud/players.sqlite3`. Anyone using the same operating-system account can select a name.

Open **My profile** on the home screen to see Fortitude, Adaptability and Risk taking for your saved journey. After finishing a journey this screen shows its final traits. A new player starts at 50 in each.

Start with **Tutorial** for a short practice session. Walk, slash, throw, then open one chest. Each step appears when you finish the previous one. Esc leaves practice. Training uses silent sentries and contributes no profile observations.

The desktop soundtrack is an original, looping plucked melody. Slashes, throws, dashes, hits, and scroll choices have short sound cues. Controls → Sound toggles music and effects for the session.

Choose **Play**, then **Gentle**, **Balanced**
or **Demanding**. New journeys begin in First Lantern, where chests introduce
upgrades. Balanced preserves the original combat pace. Gentle gives 40% longer
enemy warnings, 25% longer firing cooldowns and 25% slower shots. Demanding uses
20% shorter warnings, 15% shorter cooldowns and 15% faster shots. You start with five health on Gentle, four on Balanced and three on Demanding. Retries remain available on every pace. Gentle uses an ordinary dash and offers one sword upgrade. Balanced uses E for nearby chests and otherwise for a stored burst. Demanding uses E for chests and Q for bursts. The chosen pace lasts
through the run and retries. After First Lantern, some Balanced ninjas and all Demanding ninjas telegraph a three-bolt spread. The three aim lines show the gaps before the bolts leave. Gentle keeps single shots. The clearance screen explains changes to the next patrol.

The resizable desktop window letterboxes the original play area. F11 or Controls → Toggle fullscreen switches display mode, and pointer coordinates follow the viewport. Interface text is rendered
at window resolution. The supported resize minimum is 960×600; 1280×800 is
recommended for reading. Native Retina/fullscreen behaviour can vary with SDL
and the operating system.

Escape opens a mouse/keyboard pause menu with Controls, Techniques, Restart and
Quit. Menu restarts and quitting require confirmation. Advanced shortcuts below
remain available; R still restarts immediately. Controls includes **M: Reduce
motion**, which removes impact shake/trails and makes menu highlights immediate.
Preferences are session-only. Explicit `--level` and headless launches bypass the
title screen for development.

Typography is bundled offline: Spectral Regular and Source Sans 3 Regular, under
the SIL Open Font License. Their licence notices are in `assets/fonts/`.


## Controls

| Input | Action |
| --- | --- |
| WASD / arrow keys | Move |
| Mouse | Aim independently while moving |
| Tap Space | Dash on release and leave a Shadow Echo |
| Hold Space | Sprint; release to stop |
| Hold / release left mouse | Charge and release a slash |
| Hold / release right mouse | Focus and throw a shuriken |
| J / K | Immediate slash / shuriken |
| E | Open a nearby available scroll cache |
| Q | Consume the stored burst (when no burst is active) |
| 1 / 2 or click (scroll screen) | Select a scroll; Enter or Confirm applies it |
| Left / Right / Tab (scroll screen) | Focus a card; Enter selects it, then confirms |
| Enter | Continue after completion or retry after death |
| R | Restart the current level under its biome selection rule |
| F2 | Choose the first layout and biome for a new run |
| B (in F2 menu) | Cycle Random / Grounds / Snow / Marsh / Wind / Bamboo |
| Tab | Pause and show the full map |
| P | Pause / resume |
| F1 | Toggle collision and combat debugging |
| Esc | Back from an overlay, or open the pause menu |
| F11 | Toggle fullscreen; restore the previous window size |
| Arrows / Tab / Enter (menus) | Move focus and confirm |

Space held for 0.18 seconds starts sprinting; a shorter press dashes on release.
Sprinting blocks attacks. Slashing toward an incoming bolt during the opening
attack window can reflect it. Dashes deal damage but do not grant invulnerability.

## Recognizing the patrol

- **Ninja** has 90 health. It strafes and locks its aim during the warning. Watch the aim lines before crossing its lane.
- **Tank** has 120 health and approaches slowly. Its close swing takes two health. Shuriken and reflected bolts deal 30% damage, rounded to the nearest point. A slash or dash deals full damage.
- **Chain skirmisher** has 60 health. It retreats when you approach within 235 pixels, and fires during its retreat. Lead it with a shuriken before it reaches cover.

Gentle keeps enemies stationary. On the other paces guards stay near their posts and respect walls and bamboo. First Lantern introduces a single armed sentry beside practice targets. Later maps draw from four roles. Sword deflectors parry stars during their attack warning. Skirmishers retreat while winding up and shoot toward the position they marked. Shuriken deal 26 base damage. Melee-heavy maps lead to more skirmishers, distant throws to more deflectors, and regrouping trials to more normal guards. Hitting the same skirmisher first with melee and then with a throw from at least 150 pixels earns one positive Adaptability vote per map.

## Finding your way

The camera magnifies the play area by 18%. A shuttered gate marks a sealed exit. The shutter clears and its lanterns glow when it opens. A shrine marks a refuge, with a second light when activated. The upper-right minimap shows the whole layout with north at the top. The cream diamond follows the ninja. Hooded faces mark live enemies, and chest icons show unclaimed rewards. A muted chest is still locked. A green outline marks the exit. In marsh mist, enemies appear inside the clear radius. Press Tab for a larger view with gold rings around guards who count toward the exit.

At The Pilgrim Fork, Lantern Causeway, and Chimney Switchbacks, two wooden boards with compass bearings on a
single post describe the routes before they split. Try
`python main.py --level temple_01 --biome grounds` to see the guarded shortcut
and the longer gallery from the start.

## Shadow Echo and progression

On Balanced and Demanding, a dash leaves one stationary Echo. Your next accepted slash or throw queues its
repeat after **0.35 seconds**, preserving the attack direction and slash charge.
An unused Echo expires after **3 seconds**; another dash replaces it.

The top banner counts down the remaining guards. Each gold diamond fills when you earn a mark. On The Mountain Pass, three defeats anywhere on either approach open the summit. Maps labeled **Either route counts** use a shared tally. On other maps, look for the gold mark above each seal guard. After opening all seals, reach the exit and press Enter to
continue. The run ends after its configured number of levels.

Refuges restore health once and unlock a checkpoint retry. Enter after death
retries that checkpoint with the same biome. R restarts the entire current level
and preserves its biome. F2 lets you choose a layout. Starting a replacement journey on a named profile asks for confirmation.

Named profiles autosave during play about every five seconds, when opening the pause menu, at map boundaries and on clean shutdown. **Pause → Save and switch profile** hands the device to another player. **Continue journey** restores position, health, enemies, open seals, chest contents, upgrades, biome, route and scoring evidence. On resume, guards give a fresh warning and transient attacks, flying bolts and the Echo clear. A death resumes at the Retry screen. A cleared map resumes at Continue. A completed journey leaves a **Last result** on the profile.

## Scroll caches and power-ups

First Lantern offers one chest on Gentle, two on Balanced, and five on Demanding.

```sh
python main.py --level training_01 --biome grounds --seed 7
```

On Demanding, three technique caches and two burst caches reward the starting area, garden
detour and cleared courtyard. Encounter caches unlock when the lesson seal opens.
Caches are authored in First Lantern. Techniques carry to the next map.

Press **E** nearby to pause and reveal two distinct scrolls from one category.
Click or press **1/2** to select, then **Enter** or Confirm to take it. Hovering
does not select. **Esc** closes unclaimed; reopening preserves the same offers.
If fewer than two techniques remain eligible, the cache stays unclaimed.

| Run technique | Rank I / II / III total bonus |
| --- | --- |
| Sharpening | Slash damage +15% / +25% / +30% |
| Reach | Slash reach +10% / +20% / +25%; parry reach stays unchanged |
| Quick Charge | Full slash charge time -15% / -25% / -30% |
| Footwork | Dash cooldown -15% / -25% / -30% |
| Rapid Throw | Shuriken cooldown -15% / -25% / -30%, subject to action completion |
| Long Throw | Shuriken range +20% / +35% / +50%; speed unchanged |
| Lingering Echo | Waiting lifetime +1 / +1.5 / +2 seconds; delay/fade unchanged |
| Parry | Opening window +0.05 / +0.08 / +0.10 seconds; geometry unchanged |

Repeat picks increase rank; capped techniques leave future offer pools. Bonuses
are relative to base values. Slash damage rounds to whole points. Gentle and Balanced cards describe the effect in one sentence. Demanding cards also show the rank and the values before and after the upgrade. Charged
slashes and Echo use the upgraded damage/reach. Gentle keeps your chosen sword effect on screen. On the other paces, hover over an owned icon to recall its effect or open Techniques from the pause menu for the numbers.
Techniques survive level transitions and clear on death, restart or run end.

A burst occupies one stored slot. On Balanced, press **E** away from an available chest to use it. On Demanding, press **Q**. Each lasts **10 simulation seconds**.
**Smoke Veil** cancels enemy windups and blocks new targeting/shots; existing
projectiles still hurt. **Haste** multiplies normal walking speed by 1.5, including
walking while aiming/attacking; sprint and dash retain their original speeds.
**Frenzy** multiplies slash/throw cooldowns by 0.65 and halves only recovery after
the hit/release phase. **Flow** gives +40% damage to an accepted slash following a
throw or a throw following a slash. Its first attack establishes the sequence;
repeats get no bonus, and dashes leave the sequence alone. The HUD hints at the
next boosted attack. Echo copies damage and timing without advancing Flow.
Only one burst can be active. A stored replacement can wait during it, but Q
cannot consume that replacement until the active burst ends. Replacing an occupied
stored slot requires a second confirmation; cancel keeps the old charge.

All menus and focus loss freeze burst time. P resumes after focus loss. UI clicks
never attack, and leaving a menu requires a fresh attack/Space press. Bursts clear
on death, restart and final completion. The HUD shows acquired ranks, stored/active
bursts, paused countdowns and expiry. Named saves include the remaining duration of an active burst.

Cooldowns cannot finish before their action: normal Rapid Throw I/II/III gives
0.238/0.22/0.22 seconds. During Frenzy those become 0.1547/0.14/0.14 seconds.
Frenzy keeps the slash's 0.06–0.22s hit window and the throw's initial 0.06s
release pose, shortening total durations to 0.26s and 0.14s. Throws still emit
immediately. Extended parry windows are protected before recovery is shortened.
Accepted actions and queued Echo copies retain their timing/damage/range even
after a burst expires.

Each run retains up to 4,096 detached in-memory event records: available choices,
confirmed picks, actual attacks/burst use, hits, parries and damage, with context.
Records span level transitions and remain after completion/death until a new
run or retry. Older records are discarded when full; `history.dropped` counts
them. Named profiles keep a compact checkpoint and the last completed result. The optional research journal below retains the full event sequence.

## How the world responds

After each exit, the clearance screen shows the next map and any ward objective. The three traits are recorded in the background. Launch with `python main.py --developer` to inspect them during combat and on the results screens. The game counts accepted attacks aimed toward a visible, armed opponent in reach. Firing into empty space or practising on straw targets supplies no range preference.

| What happened on the map | What you encounter next |
| --- | --- |
| At least three eligible attacks, with two thirds or more using shuriken from at least 150 pixels | A map with broken sight lines when available. A required guard carries a mint ward. On maps with a shared defeat tally, the patrol shares one ward that you can break on either path. Close in and slash or dash into it to break the ward. |
| At least three eligible attacks, with two thirds or more using slash or dash | A map with firing lanes when available. Open the marked guard’s ward with your own shuriken, then finish it with any attack. |
| Two deaths on this map, or a negative Fortitude change with no dominant attack range | A regrouping patrol. Its guards fire single shots at the chosen pace. Two deaths take priority over weapon preference. |
| Too little evidence or an otherwise mixed approach | The planned map and its regular patrol. |

After the opening roll, skip the two most recent terrains and take the first eligible preference in this order: two deaths favor grounds; at least three throws comprising two thirds of attacks favor wind; a melee majority with at least two melee attacks favors bamboo; at least two movement dodges covering half the aimed bolts favor snow; negative room Fortitude favors grounds. The first branch entered on the current layout then favors bamboo (first authored branch) or marsh (second). Other fallbacks are marsh, grounds, bamboo with combat evidence or grounds, bamboo, marsh without it. A manual biome pin takes precedence. Branch numbers identify map geometry and carry no automatic risk points.

The final layout stays in place and can host any of these patrols. The full map marks a warded guard with a mint ring. Its first successful counter opens the ward permanently for that fight. Echo and reflected bolts cannot open it.

## Reading your scores

At clearance, compare voluntary attacks across two consecutive rooms with at least three eligible attacks each. After a two-thirds throwing majority, Wind or a close-combat trial tests melee. After a two-thirds melee majority, a throwing trial tests shuriken. Using the requested range for at least two thirds earns +3 Adaptability. Keeping the old range for at least two thirds earns −3. A mixed or undersampled response earns zero. Breaking a ward is a separate one-contact observation.

The game starts **Fortitude, Adaptability and Risk taking at 50/100** for each new journey. Combat and signed fork observations normally count five points. Injury, recovery speed and power choices have the weights below. Each map contributes at most ten points in either direction per trait, including its retries. Totals stay between 0 and 100. Unobserved traits stay at 50.

| Trait | Raises it | Lowers it |
| --- | --- | --- |
| Fortitude | Land a new counter within 4 seconds (+5) or by 8 seconds (+2). | Each injury costs 2. Another injury during recovery, a fatal hit or a timeout costs an additional 5. |
| Adaptability | Change attack type and land the recovery hit, or open a ward with the first direct contact. | Repeat the previous technique in the recovery response, or open with an attack the ward blocks. Breaking it later retains the original reading. |
| Risk taking | Land a close hit on an armed guard, or choose the exposed path at the guarded Pilgrim Fork. | Land a shuriken from distance, or choose the sheltered path with both fork guards present. |

The first confirmed choice per room between a sword upgrade (Sharpening, Reach or Quick Charge) and a shuriken upgrade (Rapid Throw or Long Throw) adds +2 Risk taking for sword or −2 for shuriken. Utility, burst and same-range offers carry zero. The Balanced opening chest offers Sharpening and Rapid Throw when both are eligible. The preference and its points survive retries. The final performance grade uses clearance, injuries and deaths.

Each armed guard supplies at most one voluntary range vote per map. The signed fork also counts once per map, even across retries. The prompted ward-breaking hit is excluded from the range vote. Practice, Echo hits and rejected inputs cannot earn playstyle points. These rules describe observable choices inside Shroud.

The last exit gives a separate **final performance score out of 100**. Each cleared map earns 50 clearance points. Defense starts at 30 per map and loses five for each hit taken. Survival starts at 20 per map and loses ten for each death. Each component bottoms out at zero on that map. The result adds the three rounded component averages across the journey. A skilled ranged player and a skilled melee player can both earn 100.

## Optional research journal

Launch with `python main.py --profile` to record a separate, single-player event journal in `~/.shroud/profile.sqlite3`. This diagnostic launch bypasses named saves. Add `--profile-db PATH` to choose a different journal. Existing journals remain readable. The inspection command shows the latest completed journey result and the historical cross-run evidence model. Older journals only contain historical evidence until you finish a journey with this version.

With the game closed, use:

```sh
python -m shroud.profile_store show
python -m shroud.profile_store export ~/shroud-profile.json
python -m shroud.profile_store rooms ~/shroud-rooms.jsonl
python -m shroud.profile_store delete
```

Export requires a new filename. Delete clears all sessions, journeys, events, and scores
in the selected database. Existing exports remain separate files.

### Data for model training and device transfers

The raw JSON export contains events, attempts and runs. The `rooms` export gives one JSON object per completed map, with run ID, map number, biome, pace, profile visibility, trial, armed enemy roles, eligible attack counts, aimed shots, movement dodges, injuries, deaths and signed trait votes. The rules version distinguishes older observations. Missing counters from old journals export as null. Unfinished maps appear in the raw journal only. Named profiles also retain completed room readings for the playtest export. Enable the optional journal for event-by-event research.

For a first experiment, join consecutive map numbers within each run and predict injuries on the next map from the previous map’s behavior and the upcoming conditions. Hold out entire runs, or entire players when you collect several sessions from each. Trait votes are labels assigned by the game rules. Measuring whether players actually enjoyed the adaptation requires separate playtest feedback.

All storage is local SQLite. Shroud has no cloud service or cross-device sign-in. To move the complete named-profile collection to a fresh installation, close both games and copy `~/.shroud/players.sqlite3` to the same location on the destination. Use an empty destination or back up its existing database first. The copies progress independently afterward.

### Three-run playtest

Give each participant the same player ZIP and a fresh named profile. Have them launch with `python main.py --seed 30`, choose Balanced, and play naturally for five maps. Ask them to quit and relaunch with the same seed for journeys two and three, using the same profile. This controls the opening while allowing later maps to respond to behavior. Keep developer mode off and wait until the third finish to inspect the profile.

After the third finish choose **My profile → Export playtest data**. Send the generated `shroud-playtest-*.json` from Downloads on Mac or from the game folder on Windows and source launches to the organizer if participating. Each file contains that profile’s completed journeys recorded by this version, in order, including grade, traits, difficulty, developer visibility and one reading per map. The export omits the profile name. Collection takes place on the player’s device.

For each player compare the lowest and highest value of each trait across the three runs. Inspect injuries, weapon counts, actual trials and ward encounters when scores differ. A player who took no damage had no Fortitude recovery opportunity. Check whether everyone improves on later attempts and whether within-player scores are closer than between-player scores. Three journeys per player give a pilot measure of repeatability. Human feedback and a larger sample are needed to interpret the labels beyond these game actions.

## Run options

```sh
python main.py --levels 3                   # Choose a run length from 1 to 18
python main.py --level rooftop_03           # Choose the first layout
python main.py --levels 5 --seed 42         # Reproduce layout and biome draws
python main.py --list-levels                # List all available layouts
python main.py --level temple_01 --biome bamboo --levels 1  # Try breakable cover
```

Layouts do not repeat within a run; biome draws can repeat. A seed reproduces
layout and biome choices for the same sequence of combat decisions and level loads. Combat spread and
visual effects have their own randomness. Map names and IDs such as `snow_01`
identify geometry and do not restrict the selected biome. `--biome` pins a biome
for the run and restarts. Omit it to enable adaptive terrain. In F2, press B to choose
any biome or return to Random, then Enter to start. The first unpinned map rolls among five biomes. Later maps use the preceding combat observations and recent terrain. The selector
shows layout dimensions separately from the biome choice.

## Biomes

Every layout supports all five gameplay conditions:

| Biome | What changes |
| --- | --- |
| Training grounds | Immediate movement and full visibility |
| Snow | Accelerate into movement and slide when braking; sprint needs more stopping room |
| Marsh | Distant scenery and enemies fade into mist; enemies attack only inside the clear radius. Incoming shots remain visible, and Tab keeps landmarks but hides distant enemies |
| Crosswind | Three seconds calm, one-second directional warning, then an eight-second gust. Wind bends all shots, including Echo and reflected shots |
| Bamboo | Authored solid walls on every map; cut a shortcut or take a clear route around them |

Bamboo clusters absorb three friendly or hostile shots, including the breaking
shot. One player/Echo slash cuts a cluster immediately. Pale notches show damage.
Walking and dashing stop at intact walls. Cutting opens movement and firing lanes
for both sides. Restart/checkpoint retry restores all bamboo.

Snow, mist and wind strength/direction are tuned per layout. Retry starts with
zero movement momentum and a calm wind cycle. Wind affects projectiles in the
shown world direction; it never pushes the player.

## Current development status

- All 18 layouts support five playable biomes, including authored bamboo walls.
- Mixed ninja, heavy tank and chain-skirmisher encounters are playable alongside training targets.
- Biome rules, planned enemy counterplay and 180 future encounter drafts are described in
  [design/biomes.json](design/biomes.json), [design/enemies.json](design/enemies.json)
  and [design/encounters.json](design/encounters.json).
- Named player profiles resume active journeys on this device and retain the latest final score. The optional research journal stores detailed events separately.
- All eight techniques and four bursts are implemented, with contextual event
  history. Authored caches remain in First Lantern; other maps await placement.

## Development

Tune gameplay in [shroud/settings.py](shroud/settings.py). Edit layouts in
`data/levels/`; positions use tile units, with 96 world pixels per tile. Floor
materials are `earth`, `stone`, `platform` and `mat`. Runtime biome selection
changes their appearance and gameplay rules. Static geometry stays fixed; bamboo
adds destructible walls with validated bypasses. Each JSON has `biome_settings`
for snow acceleration/braking, marsh radii and wind direction/strength, plus
`bamboo_walls` start/end segments. Shared defaults live in `BIOME_SETTINGS` in
settings.py; `shroud/biomes.py` merges and validates per-room values.
Reload with R or F2 after editing a layout.

```sh
python -m pytest -q
python -m shroud.level_validation
python main.py --headless --levels 5 --seed 42 --frames 120 --screenshot /tmp/shroud.png
python -m tools.export_map_gallery
python -m tools.powerup_lab --all-ranks 3 --burst frenzy
python -m tools.powerup_lab --rank parry=1 --offers parry lingering_echo
python -m tools.powerup_lab --burst haste --offers flow frenzy
```

The opt-in power-up lab opens First Lantern with deterministic ranks, a stored
burst and/or a real two-card cache. Press Q to activate the stored burst. Use
`--rank KEY=0..3` repeatedly to override individual ranks; offers must be distinct,
eligible and in one category. It also accepts `--headless --frames N --screenshot
PATH`. Developer setup records are marked; normal `main.py` never imports the lab.

The tests cover combat, Echo timing, input, run progression and route clearance
across all 90 layout–biome combinations. The gallery exporter writes map and
biome previews to the ignored `local/map_gallery/` directory.

Each journey begins at 50. My profile also shows the mean of the latest three archived finishes (or all available when fewer). Five injury-free clears earn 100 Fortitude.
