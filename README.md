# Shroud

Shroud is a desktop action game built with Python and pygame-ce. Fight through up to 18 handcrafted maps with a blade, shurikens and a dash. Your choices in combat help determine the next terrain and guard challenge. Local profiles save progress and show the results of completed journeys.

## Download and play

- [**Download for Mac**](https://github.com/OrbitBoom/Shroud/releases/download/v0.2.0/Shroud-Mac.zip) · Apple Silicon and Intel. Unzip and open **Shroud.app**.
- [**Download for Windows**](https://github.com/OrbitBoom/Shroud/releases/download/v0.2.0/Shroud-Windows.zip) · 64-bit. Unzip, open the **Shroud** folder, and double-click **Play Shroud**.

Both packages include the game and its runtime. Create a profile and open **Tutorial** to learn the controls. Then choose **Play**, select **2 maps** and **Balanced**, and reach the first exit to see how your play changes the next map.

The downloads above are release **v0.2.0**. The rules 14 playtest, Bell Warden, wardrobe and optional study upload are available in the updated source.

![First Lantern showing a guard objective, player actions and the minimap](docs/first-lantern.png)

## Run from source

Install Python **3.10 or newer** with pip and Git. Run these commands from a terminal.

```sh
git clone https://github.com/OrbitBoom/Shroud.git
cd Shroud
```

**macOS and Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The checkout includes the maps, fonts, sounds and sprites. No environment variables, API keys, server or external data are required. The commands below use the virtual environment's Python. On Windows, replace `python` with `.\.venv\Scripts\python.exe`.

## Demo and sample data

```sh
python main.py --level training_01 --levels 2 --seed 30 --developer
```

This starts a reproducible two-map demo. Make at least two aimed throws from a distance of 150 game pixels or more and keep throws at two thirds or more of your eligible attacks. Clear the marked guards and reach the exit. The developer screen shows the room's observations and explains the next biome and patrol.

![Developer clearance screen showing weapon counts and the next biome and guard challenge](docs/demo-clearance.png)

Launch without arguments to use named profiles. Saves live in `~/.shroud/players.sqlite3`. After a finish, **My profile → Export playtest data** writes a JSON report. For a checked-in sample map, see [First Lantern](data/levels/training_01.json).

## The new playtest

Start a three-map journey on a named profile to fight the Bell Warden at the last shrine. The first journey opens at a real patrol on the Pilgrim Fork. Later journeys can open on the rooftops, in the marsh layout or on the pass. Every map offers an upgrade and a signed fork between an alert patrol and a quieter approach. Techniques earned on earlier maps survive a retry. Clear three rooms across journeys to expand the trail chest offers. Seals buy ninja colours in **Wardrobe**. **Settings** saves separate music and effect levels.

Each journey starts all three readings at 50. One observed choice can move a reading to 58 or 42, whatever the journey length. Repeated choices from one room have limited influence. The profile distinguishes mixed evidence from a trait the game barely observed. The grade for clearing maps and surviving stays separate.

The optional playtest service receives room summaries only for players who turn on sharing. Setup, exact scoring rules, export instructions and the first dataset target are in the [playtest guide](docs/PLAYTEST.md).

## Tests

```sh
python -m pytest -q
python -m shroud.level_validation
```

The test suite covers combat, scoring, adaptive progression and save restoration. The level validator checks all 90 layout–biome combinations.

## Project structure

| Location | What it contains |
| --- | --- |
| `main.py`, `shroud/game.py` | Startup, input, simulation loop and scene transitions |
| `shroud/player.py`, `enemy.py`, `combat.py`, `rewards.py` | Movement, enemy behaviour, hit detection and upgrades |
| `shroud/journey.py`, `campaign.py`, `biomes.py`, `level.py` | Behaviour observations and scores, next-map selection, terrain and collision geometry |
| `shroud/drawing.py`, `interface.py`, `tutorial.py` | Rendering, menus and guided practice |
| `shroud/checkpoint.py`, `save_slots.py` | Local profiles, resume and finished-run export |
| `shroud/playtest.py`, `backend/playtest.sql`, `tools/prepare_playtest.py` | Opt-in delivery, private study storage and dataset preparation |
| `shroud/touch.py` | Landscape movement and drag-to-aim controls on SDL touch displays |
| `shroud/history.py`, `profiling.py`, `profile_store.py` | Optional diagnostic journal |
| `data/levels/`, `assets/`, `tests/`, `tools/` | Map data, art and audio, automated checks and build tools |

## Known limitations

- Profiles and wardrobe progress live on the current device. Study sharing is optional and requires a configured service.
- The readings describe decisions in Shroud. Repeatability, difficulty effects and whether the new encounters improve replayability need human playtests on rules 14.
- Touch controls share the desktop simulation. An iOS build, hardware tests and App Store submission are still pending.

## Credits

- pygame-ce provides the game runtime and pytest runs the tests. [pygame-ce](https://pyga.me/) · [pytest](https://pytest.org/)
- PyInstaller packages the Mac app. The Windows ZIP bundles CPython and pygame-ce. [PyInstaller](https://pyinstaller.org/) · [CPython](https://www.python.org/)
- Fonts are Spectral and Source Sans 3. [Spectral licence](assets/fonts/Spectral-LICENSE.txt) · [Source Sans 3 licence](assets/fonts/SourceSans3-LICENSE.txt)
