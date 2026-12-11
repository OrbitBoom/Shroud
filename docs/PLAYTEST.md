# Running a Shroud playtest

Since rules 13, the game groups consecutive player shurikens less than 0.85 seconds apart into one attempt per resisting guard or shared ward. Each projectile carries its launch volley. A pause of at least 0.85 seconds or another accepted combat action ends the burst. Switching after the first burst earns credit. Repeating the resisted burst before switching leaves the penalty intact. Earlier saves retain their original rules.


## What to ask a player

Start the Lantern Trail with Guided pace, try the tutorial if needed and play the first chapter naturally. Invite players back on another day using the same local profile. For a short boss demo, choose a three-map free journey. Ask afterwards which change they noticed and whether they wanted another run. A second session from the same profile can tell you more about consistency. Record the difficulty and control method alongside any observations. Each room pays one seal. Finishing two rooms adds one extra seal, and finishing three or more adds two. Playing one-room journeys repeatedly has no finish bonus.

## What moves the three readings

| Reading | Evidence for an increase | Evidence for a decrease |
| --- | --- | --- |
| Risk taking | Advance in an exposed lane for 0.35 seconds after a warning, or attack its unwarded guard during aim lock with either weapon. Engage an idle, armed ordinary ninja from within 150 px outside Crosswinds. Choose Alert patrol on a signed fork, or pick an offensive upgrade. | Wait for an aimed shot to pass and counter during recovery in a clear lane, hold physical cover for 0.35 seconds, move away in the open for 0.6 seconds without a recent aimed response, or choose Quiet approach, or pick a safety upgrade. Only the first exposure decision counts per guard. |
| Fortitude | Answer a visible warning with cover, an actual blade reflection, a confirmed sidestep followed by a counter at the same guard, or two aimed responses at least a second apart after that guard hurts you. After a star bounces off a deflector, start a fresh volley during its recovery and land it. | Leave a locked firing line by a clear margin for at least 0.12 seconds, then move back into it and stay exposed for at least 0.12 seconds during the same wind-up. After a deflection, start another distinct volley at that aiming guard and get deflected again. A burst already in flight, a clean clear, a hit or backing away alone gives no Fortitude evidence. Each warning settles at most once. |
| Adaptability | Use the appropriate range against a specialist after an observed switch, open a ward with its counter, or change a previously dominant range when a new challenge calls for it. | Repeat armoured hits against a tank or pursue a retreating skirmisher twice, repeat ward blocks after the hint, or keep a dominant range in a measured counter-challenge. A first exploratory mismatch is neutral. Switching after one mismatch earns credit. Once repeated mistakes have scored a penalty, the eventual counter ends that encounter with the penalty intact. The same rule applies to opening a ward after repeated blocks. A contrasting chest offer can also supply evidence in either direction. |

One regular observation has weight 5. A room-wide range choice has weight 3 and needs at least two eligible attacks. A two-thirds majority establishes a range preference. In Crosswinds following a throw-heavy room, the terrain check counts free attacks against ordinary guards during active gusts. Wards have their own evidence. Empty swings and clean clears give no automatic Risk vote. All 18 layouts mark their first fork with Alert patrol and Quiet approach. Committing to a branch while an armed guard is alive gives one signed vote for the room, even if you double back or retry. The alert route shortens subsequent patrol cooldowns by 20%, and the quiet route lengthens them by 20%.

**Confirmed chest choices.** Chests pair an engagement upgrade with a safety upgrade whenever both are eligible, and shuffle the two positions. The first confirmed selection gives Risk one signed vote. If rank caps leave only one type of option, the pick gives no Risk vote. Sharpening, Quick Charge, Parry, Lingering Echo, Frenzy and Flow count toward engagement. Reach, Rapid Throw, Long Throw, Footwork, Smoke Veil and Haste count toward distance or escape. These are design classifications of the pick. The separate combat observations record what the player does with it.

| Situation at the chest, in priority order | Adaptability + | Adaptability − |
| --- | --- | --- |
| Regroup trial or at least two injuries in this room | Smoke Veil, Haste, Footwork, Parry | Flow, Frenzy, Sharpening |
| Throw trial | Rapid Throw, Long Throw | Sharpening, Quick Charge, Reach |
| Close trial or Crosswinds | Sharpening, Quick Charge, Reach | Rapid Throw, Long Throw |

Adaptability gets a vote only if the chest actually offered an option from each side of the applicable row. Other situations and offers are neutral. In a throw trial, choosing Rapid Throw over Sharpening therefore lowers Risk and raises Adaptability. Reopening the same chest after a retry gives no second vote.

For each reading the game totals signed evidence and its weight separately. If a room supplies more than 15 weight, both values scale down in the same proportion. The journey reading is `50 + 50 × total signed evidence / max(30, total weight)`. One positive then an equally weighted negative returns to 50. Three agreeing observations in one room give 75. Three more in another room can reach 100. Negative evidence mirrors this down to 0. Missing evidence leaves the prior reading alone. The good question for playtests is whether normal players encounter enough opportunities in each direction. There is no reason to force half the players below 50.

## Getting the data

**Manual pilot.** After the last journey, the player chooses **My profile → Export playtest data** and sends the JSON privately. One export includes all completed journeys on that profile. The Mac app writes to Downloads when available. The portable Windows launcher and source run write to their working directory. Keep one latest export per player in your ignored `playtests/` folder.

**Automatic pilot.** A downloaded game can send its own observations to a study service. GitHub can host the installer and code. A private database gives the game a narrowly scoped way to submit events without giving players a repository write credential.

1. Create a Supabase project for the study. In its SQL Editor run the contents of [playtest.sql](../backend/playtest.sql). The game calls one insert-only function. The dashboard owner can read the table.
2. From the project's Connect/API settings, copy the **project URL** and **publishable key** (`sb_publishable_…`). Set `url` and `publishable_key` in [playtest-service.json](../data/playtest-service.json) **before packaging**. A player then only needs the download. For a local build the equivalent overrides are `SHROUD_STUDY_URL` and `SHROUD_STUDY_KEY`. The checked-in configuration is empty. Keep secret and service-role keys out of the client. [Supabase key types](https://supabase.com/docs/guides/getting-started/api-keys)
3. Launch normally. A new profile can choose **Play locally** or open the sharing explanation. Participation requires choosing **I am 18 or older and consent**. Existing profiles can opt in under **Settings → Playtest sharing**. Start a fresh journey. In Supabase's Table Editor open **shroud_playtest**. A new room produces an `enter` record, a death produces a numbered `death` record, and reaching the shrine produces a `clear` record. The app retries offline records on a later launch. Reopen the sharing screen to check the queued, delivered and rejected counts.
4. Export the table to CSV from the dashboard or run `select event from public.shroud_playtest` in the SQL Editor and export that result to CSV. Save the CSV privately. The function rejects unexpected fields and duplicate event IDs cannot overwrite existing rows. Anonymous clients cannot read the table. The database caps new rows at 30 per participant and 600 across the study per UTC minute. Schedule `select public.prune_shroud_playtest();` daily in Supabase Cron as the owner to remove receipts older than 90 days and budget rows older than two days. Configure edge request throttling and monitor provider logs before an open release. A public client can submit invented observations. [Supabase row security](https://supabase.com/docs/guides/database/postgres/row-level-security)

Consent is per local profile. A random ID links rooms across its sessions. The payload includes the UTC play date, run and room identifiers, rules, difficulty, map, terrain, trial, touch use, opportunities, combat counts, upgrades and score evidence. The game excludes profile names, raw input, coordinates, tutorials and developer sessions from automatic uploads. Rules 15 additionally records the starting and final pace, retries with assistance, assisted weapon taps, chapter, platform, simultaneous warnings and observed timing responses. The provider may keep its own request logs. Switching sharing off clears queued data and retires that ID. Records in transit or already delivered may remain. Cloud study records do not restore a save or wardrobe on another device.

## Living Ink pilot

Rules 16 records the guardian, tap-aim mode and counts of cache openings, direct purchases and equipment changes since consent. The counts are cumulative snapshots at the next recorded room event. A person who only visits the shop may leave no event. The report takes the highest observed count for each participant. It does not count individual items viewed, time looking at a menu, names, device identifiers, exact positions or raw inputs. Returns are days with observed rooms. A gap could also be offline play with no upload.

Old study consent does not transfer to this pilot. Upgrading clears unsent legacy events, keeps the deletion receipt and asks for a new choice. Stopping participation removes pending sends and stops counting future interactions. An in-flight request may finish. Before deleting a local profile, copy the IDs from **Settings → Privacy and saves → Research deletion IDs** if you intend to request server deletion. The database owner can run the parameterized function `public.erase_shroud_participant(uuid)` using those IDs. Public clients cannot call it. Deleting a profile on one device cannot erase someone else's device.

Before inviting anyone, name a study contact and publish a deletion route and retention notice. Obtain the appropriate approval for your adult pilot, apply the checked-in SQL to a private database, schedule its 90-day pruning job and test the real endpoint with a disposable participant. The SQL grants submission only, rejects extra fields, deduplicates room events and limits submissions per participant and globally. Quotas reduce abuse but cannot authenticate anonymous people or prove that a client is genuine. The local SQL contract exercises these behaviours. No production project is provisioned by the game.

## A first ML question

**Can the previous room's play predict whether the player will take damage in the next room, given its layout and challenge?** A hit is observable. The three hand-written readings are descriptions of play and cannot establish someone's personality.

Save the dashboard CSV as `playtests/rooms.csv` and run this from the source root. Use a new output filename for each analysis.

```sh
python tools/prepare_playtest.py playtests/rooms.csv --output playtests/transitions.csv
```

For manual collection, pass the individual player JSON files in place of the CSV. Use one collection method per cohort to avoid duplicates. The default uses rules 16. Pass `--rules 15` or `--rules 14` to study that cohort separately. One row pairs previous-room features with the observed next-room injury outcome. A death confirms injury even if the player leaves. An entry without a death or clear stays unknown and is omitted. Count these unmatched starts separately when studying drop-off. To measure return visits, count distinct play dates per participant on room-entry events. The server stores receipt time separately because offline uploads can arrive days later. Older manual exports contain completed journeys only.

For a hosted event CSV, choose the last complete UTC date represented by your export and replace the example date below. The report counts distinct players, rooms and chapter starts, and shows positive-only, negative-only, mixed and unobserved rooms for each reading.

```sh
python tools/study_report.py playtests/rooms.csv --through 2026-12-10
python -m pip install -r tools/requirements-ml.txt
python tools/evaluate_playtest.py playtests/transitions.csv
python tools/evaluate_playtest.py playtests/transitions.csv --target death
```

The optional second target is at least one observed defeat in the next room. A room with no clear and no confirmed defeat is unknown, including when the player closes the app. It is excluded from these predictions. Next-room aim comes from its entry event only. It stays unknown in manual finish-only exports.

The evaluator compares a smoothed outcome rate by the next room’s entry pace with logistic regression. It prints prediction error across held-out players, including touch-use groups. Every person contributes equally to the reported average. A five-player minimum is a software check. A small pilot cannot validate the model for a public player base. Reserve entire players for evaluation so the model cannot recognise the same person in training and testing. Track false alarms as well as missed difficult rooms. Compare touch and keyboard play separately. The current director deliberately gives some players certain challenges, so these observations can support prediction under the current game rules. Testing whether a different biome actually helps requires a separate comparison. [Grouped cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data)

## Mobile

On an SDL touchscreen, use the left thumbstick to move. Tap a weapon to attack facing forward or drag from it to aim and release. Tap Dash to dodge or hold it while moving to sprint. Use, Burst, Map and Pause have dedicated controls. The same combat code handles these inputs. The browser and native iOS builds run this same game. Hardware testing still needs to cover thumb reach, text entry, interruptions, battery use and save recovery. [Mobile playtest plan](MOBILE_PLAYTEST.md) For an App Store release, describe any enabled collection and the service provider's handling in App Store Connect. [Apple's app privacy details](https://developer.apple.com/app-store/app-privacy-details/)
