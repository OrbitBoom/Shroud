# Shroud mobile playtest plan

The current closed-beta candidate uses rules 17. See [verification and remaining gates](BETA.md) and [the playable distributions](BETA_DISTRIBUTION.md). The original retention hypotheses and pilot plan follow.

## What the player comes back for

The Lantern Trail has six chapters of three maps. Light the next lantern, keep the seals you earn and replay a cleared chapter for a better medal. A checkpoint lets a player put the game down after one room. Free journeys keep their reactive layout selection. The trail fixes its landmarks so players can learn them. Enemy challenges and terrain still react to play.

| Design reference | What the developer describes | Decision for Shroud |
| --- | --- | --- |
| Brawl Stars | Supercell describes deterministic rewards as clear goals and says an older mastery system mostly attracted dedicated farmers. | Show the next chapter and its first-clear reward before play. Pay it once, give a visible chapter medal, and keep the existing two-scroll chest choice. [Supercell’s progression retrospective](https://supercell.com/brawlstars/en/blog/game-updates/about-the-update-records-changes/) |
| Candy Crush Saga | King describes thousands of individually designed levels, including special milestone levels. | Give all 18 layouts a permanent place in a short, named campaign. A finish unlocks a particular next chapter. [King’s milestone release](https://www.king.com/corporate-and-media/posts/press-releases/celebrating-20-years-of-gaming-excellence-kings-milestone-journey/) |
| Mario Kart 8 Deluxe | Nintendo offers Smart Steering and Auto-Accelerate to help beginners get into the same races. | Offer an adjustable patrol pace alongside fixed difficulties. Share the levels, controls and chapter rewards across paces. [Nintendo’s beginner guide](https://www.nintendo.com/jp/ichikara/aabpa/index_en.html) |

These are design hypotheses. The sources document the mechanics. Shroud needs its own evidence about who returns and why.

## Build and evaluation order

1. Make one complete loop work on phone and laptop: start a chapter, learn a guard, reach the shrine, earn the reward, save, and return to the next challenge.
2. Keep motor skill, playstyle and personal feelings separate. Use observed setbacks and clean clears to adjust patrol pace. Use the three readings for in-game decisions. Ask “Which room felt most pressured?” after a pilot session to compare players’ accounts with the warnings they actually faced.
3. Pilot the controls and saves on a small and a large phone. Check two simultaneous touches, release outside the stick, rotation, background interruption, offline relaunch, profile creation, recovery after closing and the final boss. Record first-room completion, room-entry-to-clear rate and which prompts people misunderstand. Run both new and experienced players.
4. Enable study sharing only for a pilot with a configured private endpoint. Verify opt-in, opt-out, offline delivery, duplicate retries and retention before distributing that build. Keep GitHub for game code and release files. Keep observations in the private database.
5. Review continued play by distinct participants, chapter and difficulty. Compare first-session completion, next-chapter starts and return on another day. For a seven-day return rate use only players with seven days of follow-up. People who decline sharing are outside these estimates. Track the percentage of ordinary rooms with positive, negative, mixed and missing evidence on each reading.
6. Begin with a measurable prediction: “Given the room just cleared and the next room’s starting conditions, will this player take damage in the next room?” Use only information available before that next fight. Train on one group of players and evaluate on different people. Compare with a simple difficulty baseline. Keep a model offline until it beats that baseline on fresh players and outcomes are reasonably calibrated on both touch and keyboard. Predicting injury under the current policy does not establish that changing the policy helps. A later opt-in comparison can test that separately.
7. Release gate: complete offline and online runs on real phones, measure frame time and thermal behaviour, exercise migration from an older save, test server quotas and deletion, and collect accessibility and return-play feedback. Distribution signing, store privacy disclosures, asset rights and the study owner’s retention plan need review before a public store launch.

## Play the current build

**Laptop.** Run `.venv/bin/python main.py` after installing the requirements. Select a local profile → **Lantern trail → Start chapter**. The chapter picker shows each landmark and the next unlock. **Continue journey** restores the room. **Play** starts a free journey with a variable route.

**Phone browser.** Run `python3 tools/build_mobile.py` from the project root. The first build fetches a pinned Python runtime and verifies its checksums. Add `--zip build/Shroud-Mobile-Web.zip` for a single hosting archive. Upload the contents of `build/mobile/` to an HTTPS static host that serves WebAssembly and service workers, then send players the website URL. No installation or developer account is needed to use that URL. Open it online once, tap **Play Shroud** and let the game load before taking the device offline. Play in landscape. Saves belong to this browser, origin and device. Clearing site data removes them. Two open tabs cannot silently replace the same local save.

**iPhone app.** Build the web files first. Open `mobile/ios/Shroud.xcodeproj`, choose the **Shroud** scheme and an iPhone simulator, then Run. For a physical device, choose your Apple development team under **Signing & Capabilities** and select that device. The app includes the runtime and game. It can launch offline on first use. A TestFlight build requires a signed archive and an upload through your developer account. The build in this project has not been submitted. [Apple’s TestFlight guide](https://developer.apple.com/testflight/)

**Desktop preview of the phone build.** Run `python3 -m http.server 8000 --bind 127.0.0.1 --directory build/mobile` and open `http://127.0.0.1:8000` on that computer. The simulated iOS build and the browser keep separate local profiles. HTTPS or localhost is required for the browser’s offline cache.

![Landscape touch controls in a playable chapter](living-ink/combat-phone.jpg)

**A link for friends.** GitHub Pages can serve the public game files. Put the extracted site at the root of a dedicated publishing branch, then choose **Settings → Pages → Deploy from a branch**, that branch, and **/(root)**. Use the website URL shown by Pages once deployment completes. Publish the static bundle only. Your study table and private CSV exports stay in Supabase and your private analysis folder. [GitHub Pages publishing instructions](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## The first cohort

Invite a small mix of new and experienced action-game players to choose Guided or a fixed pace. Ask them to play one chapter, stop when they want, and return if they want to. Avoid asking everyone to finish three runs when the question is whether they actually come back. After a session, ask which moment felt pressured, which control they missed, and what they would play next. Compare those answers to the observed level, control method and warnings. A neutral score can mean either mixed choices or no qualifying opportunity. The evidence weight distinguishes those cases.

Start with a manual export while testing your own devices. For automatic collection, configure the private Supabase project and its public submission key before rebuilding. Test with a disposable profile that opts in. Confirm an entry, an offline clear delivered once after reconnect, then opt out and check that a fresh room produces no record. Run the retention job daily. Keep the SQL export in private storage. The checked-in build sends no study data until you configure the service and a player opts in. [Setup, data fields and analysis commands](PLAYTEST.md)

The seven-day return report counts people seen on exactly day seven after their first observed event among people with seven days of follow-up. Room summaries can arrive late after offline play. A local profile or a new browser does not identify a unique person across devices. Retention estimates cover consenting profiles on the same installation. Compare repeat sessions under the same scoring version and inspect how often each trait had an observable opportunity before adjusting its weights.

## If the model should predict felt pressure

Taking damage provides an automatic label for difficulty. A warning, parry or return to a firing line provides a gameplay observation. For a pilot that asks how pressure actually felt, invite a willing tester to rate one room immediately after the chapter, before opening their profile. Ask “How much pressure did you feel in that room?” on a 1–5 scale with a Skip option. Pick the room before looking at its stats so calm rooms are represented too.

For supervised manual sessions, use one private export per local profile. With permission, keep a separate private sheet containing the export’s random participant ID, run ID, room number and the rating. Leave skipped ratings blank. The automatic uploader does not collect a subjective rating. Link those labels only to the same manual cohort. Evaluate on other participants and report uncertainty. Training against Shroud’s own Fortitude points would teach a model to reproduce that formula. Drawing conclusions outside Shroud needs separately validated measurements.

## Verification before distribution

- Local tests exercise real movement and attacks, campaign completion, save/reopen, medal replay, reach-limited aim assistance, pressure responses and stale save rejection. `python -m pytest -q` and `python -m shroud.level_validation` run from the project root.
- With a local preview running, `node tests/mobile_browser.cjs http://127.0.0.1:8000` uses Playwright and Chrome to preview a locked chapter, play with two fingers, resume offline and exercise stale-tab protection. Install Playwright in a temporary npm folder and set `NODE_PATH` to its `node_modules` if needed.
- The iOS UI test starts a chapter, backgrounds the app, relaunches it and resumes. Run **Product → Test** with the Shroud scheme on an iPhone simulator.
- The optional SQL test runs the migration, anonymous permissions, idempotent writes, quotas and pruning in an isolated PostgreSQL engine. Install `@electric-sql/pglite@0.3` in a temporary npm folder. Run `NODE_PATH=/path/to/that/folder/node_modules node tests/study_contract.cjs .venv/bin/python` from the project root. It generates synthetic events and never connects to your hosted database.
- Before inviting the public, test on a physical iPhone and Android phone, with the configured pilot endpoint. Check heat and frame timing over a full chapter, touch readability, startup on a slow connection, export and return on another day. The same simulation lets a desktop and phone player fight the same guards. Differences in aiming assistance and controls are recorded for analysis.
