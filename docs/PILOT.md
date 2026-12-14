# Optional adult pilot

**Deployment status.** The ordinary beta sends no study events. There is no live database configured or hosted by this repository. The tested contract is gameplay rules **18**, event schema **2**, consent **3**. Old saves and exports retain their own rules. The current service intentionally rejects earlier submissions. Pilot access, adult self-attestation and consent are different things. A public client cannot prove any of them to a database.

Rules 18 preserve the event shape and consent notice. The submission function now accepts rules 18 only. Finish collecting any older pilot and reconcile outstanding queues before replacing it. Keep older data and analysis separate. Use a separate staging project for a new cohort.

## Operator setup

1. Before recruitment, name the responsible investigator, a monitored **private** contact, the study purpose, eligibility (invited adults 18+), the data categories below, retention and deletion arrangements. Decide who may export data and obtain applicable review. Include this information, the voluntary choice and the right to stop in the invitation. Explain that infrastructure may retain separate access logs and backups. Establish their retention with the provider. Do not use real participants for a connectivity test.
2. Create or use an **approved private Supabase project**. Use the SQL Editor as the project owner to run [backend/playtest.sql](../backend/playtest.sql) as one transaction. Keep the table, quota table and suppression table inaccessible to anon and authenticated roles. Grant only EXECUTE on submit_shroud_room(jsonb) to anon. The definer function fixes its search path. Do not add a permissive row policy. Review default privileges and other RPCs in the same project. [Supabase functions](https://supabase.com/docs/guides/database/functions), [row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security)
3. In Supabase Cron schedule the SQL command `select public.prune_shroud_playtest();` daily as the owner. Verify the last successful run and monitor failures. Events expire 90 days after server receipt at the next prune. Accepted-row quota buckets expire after two days. Erasure suppression stores a digest of the receipt for 91 days to prevent a queued row recreating a deleted observation. Confirm the handling of prior exports, backups, and provider logs separately. [Cron setup](https://supabase.com/docs/guides/cron/quickstart)
4. Copy the project HTTPS **origin** and the **publishable key** beginning with sb_publishable_ from project settings. For a separate invited web build put the two values in an ignored file, for example `build/pilot-config.json`. Supply the origin only, with no /rest/v1 suffix. Never include a service-role or secret key, database URI, password, personal access token or participant export in any build. The publishable key and the destination will be visible to every recipient. [Supabase key types](https://supabase.com/docs/guides/getting-started/api-keys)

```json
{"url":"https://YOUR_PROJECT_REF.supabase.co","publishable_key":"sb_publishable_REPLACE_ME"}
```

```sh
python3 tools/build_mobile.py --pilot-config build/pilot-config.json --output build/adult-pilot --zip build/Shroud-Adult-Pilot.zip --cache build/runtime-cache
```

The public builder rejects a configured tracked file and keeps build/mobile reserved for ordinary play. Host the pilot at its own access-controlled HTTPS origin. For a private **desktop operator test only**, set SHROUD_STUDY_URL and SHROUD_STUDY_KEY in the local process environment before launching the source. Changing the active destination retires the previous consent and pending queue. Never reuse a production invitation or send data to a second destination as a fallback.

5. On a staging project with a disposable profile, choose **Play locally** and reach a shrine. Confirm zero rows for that test run. Use a fresh profile → **Share future rooms** → read the notice → **I am 18 or older and consent**. Start a new chapter. As owner, examine the following query. Expect one enter, a numbered death if defeated and a clear. Confirm a separate fresh public build never offers a working upload path. Do not query as the public client.

```sql
select received_at, event->>'played_on' as play_day, event->>'rules' as rules,
       event->>'consent' as consent, room_no, stage, attempt
from public.shroud_playtest order by received_at desc limit 30;
```

6. Go offline before a room boundary, relaunch, reconnect and play. Compare the sharing screen’s queued, delivered and rejected counts with the owner rows. A resend of the same participant/run/room/stage/attempt must leave one row. Disable sharing before a subsequent room and confirm no new records. Copy the disposable receipt under **Settings → Privacy and saves → Research deletion IDs**. Run the operator erasure function with its actual UUID through a parameterized query, e.g. `select public.erase_shroud_participant($1::uuid)`. Check zero rows for that ID. Keep that ID out of chat, tickets, analytics and shared screenshots. Remove test exports. Record the operator, build and result of this staging drill before recruiting.
7. Keep service credentials and owner exports private. The anonymous RPC accepts only bounded fields and metric ranges, checks dates, deduplicates, and budgets 30 new rows per participant and 600 globally per minute. A rejected batch rolls back its budget and data. Retryable delivery waits after a failure. These budgets cover accepted rows. They do not cap inbound traffic, establish unique human users or prevent fabrication by a modified client. Enable appropriate provider-side request limits, monitor rejections and spend, distribute only by invitation, and investigate suspicious cohorts without fingerprinting testers. If authenticated eligibility is required, add an invitation service before recruitment.

## Data dictionary

Each event is a cumulative room snapshot. Never add the enter, death and clear snapshots of one room together. Missing fields in a legacy export mean unknown. Zero can mean that no opportunity occurred.

| Field or metric | What it measures | Interpretation |
| --- | --- | --- |
| schema, rules, consent | Event structure, game rules, accepted notice version | Restrict the primary analysis to 2 / 18 / 3. |
| participant, run_id | Random local participation and journey IDs | A person can change profile, device or consent ID. These are pseudonyms. |
| played_on, received_at | Client UTC calendar day and separate server receipt time | Use play day for returns and receipt time for operations. Device clock or delayed upload can affect dates. |
| room_no, room_count, chapter, layout, biome, trial, boss | One-based journey position, planned length, campaign chapter (0 for free), map ID, actual terrain, director counter-trial and guardian | Separate encounter difficulty from player choices. Not everyone is offered the same rooms. |
| stage, attempt | enter, death or clear. Death has its number and enter/clear use 0 | Primary key also includes participant, run and room. Missing clear does not establish abandonment. |
| platform, aim, guided, entry_pace, pace | Desktop, browser or iOS wrapper, selected aim assistance, guided journey flag, initial and current difficulty | Browser is a host and can have hardware keys. Preserve changes of pace. |
| seconds, touch, keys, mouse, assisted_taps, pace_drops | Active room seconds, observed controls (multiple flags possible), assisted aims and in-room difficulty reductions | Untouched entry flags are unobserved. Inputs are summarized, with no raw coordinates or keystroke stream. |
| attacks, throws, melee, distant | Eligible attacks, throw count and close/distant classifications used by the reading | These counters use the game’s eligibility rules. They do not count every button press. |
| used_slash, used_throw, used_dash, hits_slash, hits_shuriken, hits_dash, parries | Executed actions, successful contacts by weapon, successful personal blade deflections | A multi-target action can cause multiple hits. Use opportunity and encounter context before interpreting skill. |
| guards_ninja/tank/skirmisher/deflector/warden, bolts, dodges | Armed enemy composition, aimed shots and confirmed avoided bolts | Exposure varies with terrain, range and player actions. |
| injuries, deaths, boss_cycles, boss_hits | Damage contacts, defeats, guardian sequences started and damaging guardian contacts | Interpret with aim, input, difficulty and assistance. A death later followed by a clear is observed recovery. |
| offered, cover, guard, recovery, counter, withdrawal, overcommit, early_return, overlap, rushed_throw, timed_throw | Eligible warnings and responses to firing lanes, cover, overlap, timing and repeat volleys | Conditional tactical evidence. See [the scoring guide](PLAYTEST.md) for timing and sign. |
| route, ward_misses, ward_answered | Committed fork branch (−1 unobserved, 0/1 branch), repeated unsuccessful ward strikes and an answered ward | Branch identities depend on the map. |
| power, picked_* | First qualifying choice between weapon ranges, plus individual counts for all offered techniques and bursts selected | A choice is constrained by what was offered. picked_* counts selections, not the whole rejected offer set. |
| mastery, objective | Profile’s completed-room experience at entry and whether this stage’s optional mark was achieved on clear | Experience and goals are distinct from behavioural readings and from each other. |
| fortitude/adaptability/risk_taking paired with _net and _weight | Signed gameplay evidence and its bounded weight per room | Weight zero means no eligible evidence. Opposing observations can cancel. These names describe in-game choices. They do not measure personality or diagnose anyone. |
| cache_opens, seal_purchases, gear_changes | Cumulative observed actions since consent, sampled at room events | Use maximum per participant. Shop-only visits may be missing. |

Names, emails, text feedback, precise location, raw controls and account credentials are excluded. Tutorial, single-stage practice, developer sessions and legacy journeys do not enter the automatic cohort. Local profile deletion clears that device, including its deletion receipts. Ask the player to copy receipts first if they want owner erasure. An upload already in flight can finish after withdrawal. Deal with exported copies and backups under the communicated deletion procedure.

## Check the client and database together without a live account

For the local synthetic drill, use a second ignored config with exactly the HTTPS origin https://pilot.invalid and the key sb_publishable_FIXTURE. Build with --pilot-config pointing to that file, --output build/fixture-pilot, and the ordinary verified runtime cache. Install Playwright and @electric-sql/pglite in your development Node environment, and have Chrome available.

```sh
node tests/pilot_browser.cjs build/fixture-pilot
```

The test hosts only the fixture on a temporary loopback port, intercepts the specific test RPC and sends its event through the real database function in isolated PostgreSQL. Two fresh profiles choose local play and adult consent respectively. It asserts no submissions for the first and successful enter, disconnect, queued death, reconnect, withdrawal and owner erasure for the second. No Supabase network or production credential is involved. The standalone database contract also checks the campaign position and guardian at all 18 stages.

## Analysis and a reproducible check

As owner, export **select event from public.shroud_playtest** to a private CSV with an event column. Keep one versioned copy with a cutoff, rules and access list. Pick the last **complete UTC day** covered by the export. Run the cohort report first. For the demonstration below the dates and data are explicitly synthetic.

```sh
mkdir -p build/analysis
python3 -m tools.synthetic_pilot build/analysis/SYNTHETIC.csv
python3 -m tools.study_report build/analysis/SYNTHETIC.csv --rules 18 --through 2026-12-08
```

The demonstration refuses to overwrite an existing fixture. Expected results are four synthetic IDs and three matched clears in five observed entries. It contains one outcome without entry, one entry without outcome, and one death without clear. One failed room was later cleared. D1 is 1/3 and D7 is 1/2 eligible IDs. These are checks on denominators, not retention estimates.

For a real export substitute its private filename and cutoff. Review entries, matched clears, failed rooms, recoveries, unresolved rooms and optional marks by map, host, entry pace, assistance and observed input. Also inspect boss clears and chapter completion. Use exact-day return only for IDs whose first observed day allows the full window. Left truncation, opt-in bias, delayed uploads, stale clocks, guided difficulty and prompted mastery goals limit causal and comparative claims. Do not publish identifiable tiny cells. Manual finished-run exports omit unresolved starts and visit dates and must stay separate. The optional top-level omitted_reports count indicates damaged or unavailable archived histories skipped during local export. Do not treat an incomplete export as a full play history. No model was trained or validated for this beta.
