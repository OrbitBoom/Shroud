# Shroud

**Story build 16 · iPhone and Mac.** Play the same offline campaign with touch or keyboard. Train in the dojo, defeat the marked enemies and reach the gold lantern. Complete 18 levels to open Nightfall, 18 reverse crossings. Your next terrain and patrol respond to how you play. [Build Story for Mac](docs/BETA_DISTRIBUTION.md#story-on-mac) or [install on iPhone](docs/BETA_DISTRIBUTION.md#your-physical-iphone). See the [player guide](docs/BETA_TESTERS.md) and [beta checklist](docs/STORY_PILOT.md).

- **Profile → Switch player → New profile** starts from practice and keeps the previous player. Saves stay on the device.
- **How to play → Training dojo** teaches the controls. Finish a match, then tap the chest to reveal your reward. Pick power-ups after new daytime clears and spend coins in **Upgrades**. Each chest has a 10% chance to unlock Ronin. Tap your fighter to equip him. Swipe through looks in **Customize** and tap **Turn** to inspect each side. Look for his straw hat and silk lash. New enemies appear on a first-encounter card. Tap Throw at close range or drag to aim farther. Choose Extreme in Settings for the toughest fights.
- **Profile → Play style** shows three gauges. Open **History and privacy** to manage local tracking or review results.

## Classic on desktop and web

**Play without a terminal.** For Classic use the Python package or choose **Settings → Classic game and original saves** inside Story. For Mac-powered phone play, open **Shroud Play.app** and scan its private QR code on the same trusted Wi-Fi. Keep the Mac awake for gameplay and audio. This uses a separate save. For the standalone browser preview, open **Shroud Link.app** on the Mac, scan its QR code with the phone camera and keep the window open. Tap **Play Shroud**, then **Play locally**. Turn sideways and choose **Start journey**. Downloaded source and the hosting ZIP require a build or web server. Ask the coordinator for a beta app or a private HTTPS link.

The rules-18 closed beta has a [player guide](docs/BETA_TESTERS.md), [audit and verification](docs/BETA.md) and [build instructions](docs/BETA_DISTRIBUTION.md). No public beta has been published.

Shroud is a ninja action game for laptop and landscape touchscreens, built with Python and pygame-ce. Fight with a blade, shurikens and a dash. Follow a painted atlas across six chapters and 18 stages, learn four guardians, and spend earned seals on appearances. Your fighting style helps choose the next terrain and patrol.

## Download and play

- [**Download for Mac**](https://github.com/OrbitBoom/Shroud/releases/download/v0.2.0/Shroud-Mac.zip) · Apple Silicon and Intel. Unzip and open **Shroud.app**.
- [**Download for Windows**](https://github.com/OrbitBoom/Shroud/releases/download/v0.2.0/Shroud-Windows.zip) · 64-bit. Unzip, open the **Shroud** folder, and double-click **Play Shroud**.

Those downloads install the previously published **v0.2.0**. Build the current source to play the newer beta. Create a profile, take the short practice course if you want, then choose **Start journey**. **World atlas** opens the chapter map.

![The playable Living Ink home with its local journey and painted landscape](docs/living-ink/home.jpg)
![The chapter atlas with available and locked lanterns](docs/living-ink/atlas.jpg)

## Run Classic from source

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

## Build Classic for the browser and bundle it in Story

From this project, build the browser game and start a local preview.

```sh
python tools/build_mobile.py
python -m http.server 8000 --bind 127.0.0.1 --directory build/mobile
```

Open **http://127.0.0.1:8000** on this computer. To share with phones, publish the contents of `build/mobile/` together on an HTTPS static host. The first visit caches the game for offline use. For iPhone or iPad, build the same files first, then open `mobile/ios/Shroud.xcodeproj` in Xcode and run the **Shroud** scheme. [Phone playtest and distribution guide](docs/MOBILE_PLAYTEST.md)

## Classic demo and sample data

```sh
python main.py --level training_01 --levels 2 --seed 30 --developer
```

This starts a reproducible two-map demo. Make at least two aimed throws from a distance of 150 game pixels or more and keep throws at two thirds or more of your eligible attacks. Clear the marked guards and reach the exit. The developer screen shows the room's observations and explains the next biome and patrol.

![Developer clearance screen showing weapon counts and the next biome and guard challenge](docs/demo-clearance.png)

Launch without arguments to use named profiles. Saves live in `~/.shroud/players.sqlite3`. After a finish, **My profile → Export playtest data** writes a JSON report. For a checked-in sample map, see [First Lantern](data/levels/training_01.json).

## Playing Classic

Choose **World atlas → Enter chapter** (the accessible action names are **Lantern trail → Start chapter**). Each chapter has three maps. Reaching the last shrine lights a lantern, awards three extra seals on the first clear, and unlocks the next chapter. Replay for silver by finishing without a death or gold by finishing without injury. Guided pace eases a failed retry and can increase after two clean fights. Tap a weapon for aim assistance in Guided, or drag to aim yourself. Gentle, Balanced and Demanding keep a fixed pace.

Choose **Free journey** for a variable-length route. Start a three-map free journey on a named profile to fight the Bell Warden at the last shrine. The first journey opens at a real patrol on the Pilgrim Fork. Later journeys can open on the rooftops, in the marsh layout or on the pass. Every map offers an upgrade and a signed fork between an alert patrol and a quieter approach. Techniques earned on earlier maps survive a retry. Clear three rooms across journeys to expand the trail chest offers. Seals buy outfits, masks, blade and shuriken styles, and dash trails. **Relic caches** shows exactly how each cache is earned. A duplicate gives two seals, and every appearance can be purchased directly. **Settings** saves separate music and effect levels.

Each journey starts all three readings at 50. One observed choice can move a reading to 58 or 42, whatever the journey length. Repeated choices from one room have limited influence. The profile distinguishes mixed evidence from a trait the game barely observed. The grade for clearing maps and surviving stays separate.

All progression works offline. The study connection is empty in this build. In a configured adult pilot the service receives room summaries only after explicit consent. Setup, exact scoring rules, export instructions and the first dataset target are in the [playtest guide](docs/PLAYTEST.md).

## Tests

```sh
python -m pytest -q
python -m shroud.level_validation
```

For browser and iOS checks, packaging commands, screenshots, measured performance and remaining release work, see [Living Ink verification](docs/LIVING_INK.md). The test suite covers combat, scoring, adaptive progression and save restoration. The level validator checks all 90 layout–biome combinations.

## Project structure

| Location | What it contains |
| --- | --- |
| `mobile/ios/` | Native Story campaign, saves, rendering, keyboard and touch controls for iPhone and Mac |
| `main.py`, `shroud/game.py` | Startup, input, simulation loop and scene transitions |
| `shroud/player.py`, `enemy.py`, `combat.py`, `rewards.py` | Movement, enemy behaviour, hit detection and upgrades |
| `shroud/journey.py`, `campaign.py`, `biomes.py`, `level.py` | Behaviour observations and scores, next-map selection, terrain and collision geometry |
| `shroud/atlas.py`, `ink.py`, `ink_menu.py`, `assets/living-ink/` | Atlas coordinates, local Figma artwork, shared palette and navigation |
| `shroud/bosses.py`, `relics.py`, `relic_menu.py`, `journal.py`, `access.py` | Boss patterns, reward transactions, collection, evidence and accessibility settings |
| `shroud/drawing.py`, `interface.py`, `tutorial.py` | Rendering, menus and guided practice |
| `shroud/checkpoint.py`, `save_slots.py` | Local profiles, resume and finished-run export |
| `shroud/playtest.py`, `backend/playtest.sql`, `tools/prepare_playtest.py` | Opt-in delivery, private study storage and dataset preparation |
| `shroud/touch.py`, `mobile/`, `tools/build_mobile.py` | Touch controls, browser runtime, iOS app and offline build |
| `tools/study_report.py`, `tools/evaluate_playtest.py` | Return visits, score evidence and held-out player evaluation |
| `shroud/history.py`, `profiling.py`, `profile_store.py` | Optional diagnostic journal |
| `data/levels/`, `assets/`, `tests/`, `tools/` | Map data, art and audio, automated checks and build tools |

## Known limitations

- Profiles and wardrobe progress live on the current device. Study sharing is optional and requires a configured service.
- The readings describe decisions in Shroud. Repeatability, difficulty effects and whether the new encounters improve replayability need human playtests on rules 16.
- Classic and the browser share the Python simulation. Story uses Swift and SpriteKit. Physical-device performance, Android hardware, store distribution and live study delivery still need a pilot.

## Credits

- [Living Ink art manifest](assets/living-ink/manifest.json) records the Figma node and checksum for each source or derivative. [Audio origins](assets/audio/ORIGIN.txt) records the sound sources.
- Pyodide supplies WebAssembly builds of Python, pygame-ce and SQLite for the mobile game. Runtime licence notices ship with the web and iOS bundles. [Pyodide SDL support](https://pyodide.org/en/0.29.3/usage/sdl.html)

- pygame-ce provides the game runtime and pytest runs the tests. [pygame-ce](https://pyga.me/) · [pytest](https://pytest.org/)
- PyInstaller packages the Mac app. The Windows ZIP bundles CPython and pygame-ce. [PyInstaller](https://pyinstaller.org/) · [CPython](https://www.python.org/)
- Fonts are Spectral and Source Sans 3. [Spectral licence](assets/fonts/Spectral-LICENSE.txt) · [Source Sans 3 licence](assets/fonts/SourceSans3-LICENSE.txt)
