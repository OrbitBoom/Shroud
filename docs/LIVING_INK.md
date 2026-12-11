# Living Ink implementation

This is the original rules-16 implementation report. The rules-17 closed beta has a [player guide](BETA_TESTERS.md), [audit and verification](BETA.md) and [build instructions](BETA_DISTRIBUTION.md). No public beta has been published.

The design reference is the entire [Living Ink page](https://www.figma.com/design/vxaj5pPOizbShBiFHf5U6j/Untitled?node-id=78-179). Screen figures are examples. The save on this device supplies names, stages, resources, medallions and evidence. All screens use the existing Python simulation.

## Play this build

Living Ink is a local feature branch. The published ZIPs on GitHub still contain v0.2.0. The desktop, browser and iOS builds here use one Python simulation. No hosted account, registration, telemetry service or external art server is required.

| To try | In the game |
| --- | --- |
| A first chapter | Create a local profile on desktop, or use the automatic local profile on mobile. Choose **Practice first** to learn the controls, or **Play locally → Start journey**. Guided is the starting campaign pace. |
| Another region | Open **World atlas**, drag the painting and select a lantern. Clear the current chapter's three stages to unlock the next. Select a cleared stage to practice without replacing the campaign. |
| A different run | **Free journey** lets you choose length and fixed difficulty. The adaptive director still selects the next terrain and patrol from what happened in the previous room. |
| Rewards | Finish Chapter I, open **Relic caches → Wanderer Cache → Break seal**, then collect or equip Reedshade. Later earned caches have the pools shown in their previews. **Seal exchange** provides direct purchases. |
| A returning player | **Continue journey** restores the local room. The journal separates survival/clearance, action counts and behavioural evidence. Any reading can have insufficient or mixed evidence. Under **Settings → Privacy and saves**, you can hide insights while retaining the full game. |

### What changed

- The home, map and collection use the project's original Figma artwork. The [asset manifest](../assets/living-ink/manifest.json) maps 45 logical assets to 83 local files and checksums, including editable SVGs and raster derivatives. The atlas paints one landscape, path, six independently selectable regions and exploration mist. Its two reference viewports are camera positions.
- To add a future chapter, extend the three-landmark chapter catalogue and its row in `assets/living-ink/world.json`, then extend the landscape and route art. Both renderers read the same map dimensions and pin coordinates.
- The campaign tracks three individual stages per chapter, alongside best chapter medals. A bronze means cleared, silver means no defeat and gold means no injury. Historical chapter medals mark earlier stages as cleared without inventing per-stage grades. Finishing a chapter still pays the first-clear three-seal bonus once. Guided changes the pressure of encounters while real play still chooses terrain and specialists.
- The four guardians use different wind-ups, attacks and recovery windows. The Iron Guardian marks a lane, the Chain Duelist sweeps, the Thorn Keeper leaves a gap, and the Bell Warden adds an echo. The second phase starts at half health. The six finales revisit patterns on different authored layouts. Chapter I introduces one marked lane before its repeated pulse.
- Three earned cache types, five cosmetic slots and a seal exchange use the same local wallet. The first chapter guarantees Reedshade. Later rewards are chosen once, a duplicate gives two seals, and an interrupted reveal can be reopened. A retry or repeated first-clear event cannot issue a second grant. Gear changes appearance and never grants combat power.
- The phone HUD uses the visible landscape safe area, two independent thumbs, aimed drags or optional assisted taps, context actions, cooldowns and a compact minimap. Reach, handedness, size and opacity persist. Reduced motion, reduced flashing, optional shake, text size, contrast, effects quality, music, effects and haptics can be adjusted.
- Five music contexts cover home, exploration, combat, boss and victory. The home melody is the project's original. Other music and all effects can be rebuilt with [the audio generator](../tools/compose_audio.py). The [audio record](../assets/audio/ORIGIN.txt) describes their origins.
- Rules 16 marks changed encounter and optional aiming conditions. The rules-15 scoring formula is unchanged. Existing checkpoints retain their original rules. Research remains optional and off in this build. [Adult pilot setup and data dictionary](PLAYTEST.md) explains consent, exports, rate limits, retention and deletion. There is no cloud save or public endpoint.

### Local builds

Start in this checkout with Python 3.10+ and the dependencies in `requirements.txt`. Older public release links in the README do not install this branch.

| Output | Reproduce it |
| --- | --- |
| Desktop source | `python -m pip install -r requirements.txt`, then `python main.py`. |
| Mac app and ZIP | On macOS, install `pyinstaller` in the same environment as pygame-ce. Run `python tools/package_macos.py --output build/living-macos`. The output includes `dist/Shroud.app` and `Shroud-Mac-local.zip`. The test bundle is Apple Silicon, ad-hoc signed and has no notarization ticket. |
| Portable Windows x64 ZIP | Run `python tools/package_windows.py <CPython-3.13-embeddable-x64.zip> <pygame-ce-2.5.8-cp313-win_amd64.whl> <pygame-ce-license.txt> build/Shroud-Windows-local.zip`. Extract and open **Play Shroud** on Windows. The builder uses the supplied public CPython and pygame runtimes. |
| Mobile web | Run `python tools/build_mobile.py --zip build/Shroud-Living-Ink-Web.zip`, then `python -m http.server 8000 --bind 127.0.0.1 --directory build/mobile`. Open localhost on port 8000. The initial build downloads checksum-pinned Pyodide files. To use an existing cache pass `--cache <directory>`. For offline browser play, finish the initial load on localhost or HTTPS. |
| iOS | Build the mobile web directory first. Open `mobile/ios/Shroud.xcodeproj`, choose **Shroud** and run it on a landscape simulator. The app bundles the same game and runtime and can launch offline. An unsigned device build can be compiled with `xcodebuild -project mobile/ios/Shroud.xcodeproj -scheme Shroud -configuration Release -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build`. Installing on hardware requires signing. |

### Verification and release boundaries

| Check | What was exercised |
| --- | --- |
| Baseline and candidate | The previous revision passed 688 Python tests. The feature branch passed 704. Run `python -m pytest -q` on this branch and `python -m shroud.level_validation` for all 90 layout/biome combinations. The campaign regression follows legal movement and combat inputs through all 18 stages on Gentle, then checks the medals and grants. Other cases cover balanced journeys, all four phase patterns, retries, save migration, revision conflicts and SQL rollback. |
| Browser | With Playwright and Chrome installed and the preview running, run `node tests/mobile_browser.cjs http://127.0.0.1:8000` and `node tests/living_ink_browser.cjs http://127.0.0.1:8000`. The suite exercises two simultaneous touches, atlas drag and selection, stage locks, rotation, role-based buttons, wardrobe, declined/hidden insights, an offline reload, reopening an interrupted cache, storage failure and conflicting tabs. Set `SHROUD_QA_DIR` to capture screenshots. The successful cache UI scenario grants a fixture to an isolated browser save. First clear issuance is exercised separately by the simulated campaign. |
| iOS | Xcode's UI test started a chapter in WKWebView on an iPhone 17e simulator, backgrounded, terminated, relaunched and restored it. The unsigned Release device build also compiled. Physical thumb reach, haptic strength, sustained frame time, temperature, VoiceOver experience and store submission remain unverified. |
| Desktop | The built Apple Silicon app opened a real profile window using a disposable home directory, rendered a room in a separate smoke test and passed local signature verification. Its signature is ad hoc. The Windows ZIP passed integrity and packaged-source checks. It has not been executed on Windows. Intel Mac and Android hardware were not tested. |
| Research | With `@electric-sql/pglite` available to Node, `node tests/study_contract.cjs <python-with-pygame>` checks current/older submissions, malformed data, database roles, duplicates, quotas, retention and owner erasure in isolated PostgreSQL. Preparation/evaluation can predict **injury** or **defeat** offline. No real study data was used to train a model and no live service was exercised. |
| Performance | A 180-frame isolated 1280×800 SDL render sample measured median 3.97 ms and p95 4.03 ms on the development Mac. Browser tests count presented frames over approximately 3.3 seconds at 667×375, 852×393 and 1194×834 in desktop Chrome touch emulation. The final run recorded 60.0, 59.2 and 60.0 FPS respectively. A previous tablet-size run recorded 56.2 FPS during concurrent builds. These short measurements are for the opening room. They do not establish 60 FPS on real phones, in late boss fights or over a long session. |
| Artwork and layout | Compared the running home, atlas, combat, cache and wardrobe against the matching mobile and desktop Figma frames. Adjustments included the visible arena and thumb positions, lantern positioning after a drag, earlier image decoding for screenshots, and a bounded wardrobe preview. The finished branch retains the actual tutorial, controls and save actions in the menus. |

See the playable [home](living-ink/home.jpg), [atlas](living-ink/atlas.jpg), [phone combat HUD](living-ink/combat-phone.jpg), [guardian encounter](living-ink/guardian.jpg), [chapter result](living-ink/chapter-clear.jpg), [cache shelf](living-ink/caches.jpg), [earned cache](living-ink/receipt.jpg) and [wardrobe](living-ink/wardrobe.jpg). These are captures of the game using an isolated local profile. None is used to implement a screen.

**Deliberately outside this build.** Cross-device accounts, storefront purchases, always-on analytics and an ML-driven director are absent. The current stage practice, mastery goals and guardians work within existing arenas. Bespoke cinematics, new arena maps and unique boss-specific mastery achievements beyond the shared no-defeat/no-injury challenges remain possible future work. Some prototype panels are represented by functional status text or existing native controls. The painted backgrounds are single image layers; effects and lanterns move independently, but no separate parallax paintings were supplied.

**External release gates.** Run a first-time human playtest on phones and Windows, check late-fight performance and usability, and review distribution rights for the supplied visual assets. A macOS download for testers needs the intended architectures, Developer ID signing and notarization. An iOS release needs team signing, device acceptance, privacy disclosures and App Store or TestFlight submission. For research, the owner must configure the private database, name a contact, arrange deletion/retention, obtain appropriate adult pilot approval and test live delivery. These steps are distinct from playing the complete local campaign.

## Screen-to-feature matrix

| Phase | Existing | Redesigned | New | Dependency or boundary |
| --- | --- | --- | --- | --- |
| A | Artist sprites, fonts and tiles | Ink palette, art loading | Local layered painting and vector catalogue | Desktop and WASM must decode the same files |
| B | Profiles, tutorial, free and guided journeys, checkpoints | Home, opening, campaign navigation | One continuous atlas, stage history and replay | Legacy chapter medals establish completion, not per-room medal quality |
| C | Shared fixed-step combat, reward scrolls, manual aim and tap assist | HUD, accessible controls, feedback, retry and victory | Presentation options and scene audio | Hardware haptics and safe areas require device testing |
| D | Seals, first clear, four outfits | Wardrobe and seal exchange | Earned caches, receipts, cosmetic categories and collection | No paid currency or combat bonuses |
| E | Six authored chapters, adaptive patrols and terrain | Chapter finales | Named boss patterns and mastery | Different encounter conditions require a new rules cohort |
| F | Opt-in private room summaries and local history | Journal, accessibility and privacy screens | Mixed evidence, hide insights, local deletion | Research endpoint, adult pilot approval and retention belong to study operator |
| G | Offline browser and iOS wrapper, desktop packages | Build inputs and regression checks | Multisize comparisons and performance measurements | Store signing, publication and hardware acceptance are separate |

## Figma screen index

| Node | Screen or reference | Phase |
| --- | --- | --- |
| `78:180` | Home · iPhone | B |
| `78:181` | Lantern Trail · western reaches | B |
| `78:182` | Lantern Trail · eastern reaches | B |
| `78:183` | Chapter I · The First Flame | B |
| `78:184` | Stage II · The Pilgrim Fork | B |
| `78:185` | Chapter III · Beyond the mist | B |
| `78:186` | Chapter II · Lantern lit | B |
| `78:187` | Opening · SHROUD | B |
| `78:188` | First journey · Play locally | B |
| `78:189` | Restore saved journey | B |
| `78:190` | Preparing the trail | B |
| `78:191` | Offline · Local play | B |
| `78:192` | Free journey | B |
| `78:193` | Chapter II · Above the City | B |
| `78:194` | Combat · iPhone | C |
| `78:195` | Combat · Manual aim | C |
| `78:196` | Combat · Aim assist | C |
| `78:197` | Combat · Parry and stagger | C |
| `78:198` | Paused · Techniques | C |
| `78:199` | Combat · Small landscape | C |
| `78:200` | Combat · Tablet | C |
| `78:201` | Choose a scroll | C |
| `78:202` | Scroll · Reach selected | C |
| `78:203` | Iron Guardian · Arrival | E |
| `78:204` | Iron Guardian · Phase II | E |
| `78:205` | Victory · Lantern kindled | C |
| `78:206` | Defeat · Retry checkpoint | C |
| `78:207` | Recoverable save error | B |
| `78:208` | Relic Caches | D |
| `78:209` | Wanderer’s Cache · Sealed | D |
| `78:210` | Wanderer’s Cache · Breaking | D |
| `78:211` | First reward · Reedshade | D |
| `78:212` | Duplicate · Seals returned | B |
| `78:213` | Seal exchange | D |
| `78:214` | Not enough seals | B |
| `78:215` | Wardrobe · Outfits | D |
| `78:216` | Wardrobe · Reedshade preview | D |
| `78:217` | Wardrobe · Reedshade equipped | D |
| `78:218` | Collection · Relics | D |
| `78:219` | Wanderer’s Journal | F |
| `78:220` | Journal · Evidence and history | F |
| `78:221` | Journal · Portrait | F |
| `78:222` | Settings · Play and sound | F |
| `78:223` | Settings · Accessibility | F |
| `78:224` | Settings · Control layout | F |
| `78:225` | Settings · Privacy and saves | F |
| `78:226` | Settings · Delete local data | F |
| `78:227` | Settings · Sharing on | F |
| `78:228` | Home · Desktop | B |
| `78:229` | Combat · Desktop | C |
| `78:230` | Lantern Trail · Desktop | B |
| `78:231` | Living Ink · Exportable artwork | A |
| `78:232` | Living Ink · Design system | A |
| `78:1204` | Chapter IV · The Last Harvest locked | B |
| `78:1205` | Chapter V · Over the Pass locked | B |
| `78:1206` | Chapter VI · Bells at Dawn locked | B |
| `78:2871` | Spirit Cache · Sealed | D |
| `78:2872` | Shrine Cache · Sealed | D |
| `78:2873` | Wardrobe · Cosmetic categories | D |
| `78:3746` | Settings · Fixed pace | F |
| `78:3747` | Controls · Mirrored layout | F |
| `78:3748` | Privacy · Export local summary | F |
| `78:3749` | Privacy · Local data cleared | F |
| `78:3750` | Collection · Boss field guide | D |
| `78:4196` | Chapter II · Above the City locked | B |
| `78:4261` | Lantern Trail · Desktop chapter details | B |
| `78:4332` | First Lantern · Training courtyard | C |
| `78:4377` | Scroll · Footwork selected | C |
| `78:4427` | Seal exchange · Unlock Ember | D |
| `78:4428` | Wardrobe · Ember unlocked | D |
| `78:4459` | Seal exchange · Unlock Jade | D |
| `78:4460` | Wardrobe · Jade unlocked | D |
| `78:4783` | Paused · Desktop | C |
| `78:4846` | SHROUD · Asset manifest and implementation handoff | A |
| `78:5069` | Journal · Insights hidden | F |
| `78:5484` | Gutter Run · Rooftop encounter | E |
| `78:5532` | Opening · Mist drifts | B |
