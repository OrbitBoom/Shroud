# Shroud · iPhone playtest

## Organizer checklist

Use this with native Story build 11, rules 6. Classic runs separately. Neither the installer nor the app signs anyone up for research. The shipping build uses no live research service. Keep collected reports in a private folder outside the project, outside public links and outside source control.

1. Verify the distribution team, registered identifier, version, app record and signing in App Store Connect. Double-click the local Xcode archive, open Organizer and choose Validate App. An installed development app is tied to its provisioning profile. It cannot serve as a download for other testers.
2. Confirm commercial rights to the existing character, environmental, audio and design inputs. Check the privacy report, support contact, public privacy policy URL, age rating, device screenshots and export compliance answers before submission. The bundled privacy manifest records use of app-local UserDefaults. The operator must review disclosures for any data actually received, including gameplay and interaction data. Use [Apple’s app privacy guidance](https://developer.apple.com/app-store/app-privacy-details/) and [required API reasons](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype).
3. For a two-week beta, use Distribute App in Xcode Organizer and select the App Store Connect upload workflow after approval. In TestFlight, add the build to an external group, supply beta information, feedback email and review notes, and submit for Beta App Review. Wait for approval before inviting external users. TestFlight and public App Store review are separate. See [Apple’s TestFlight guide](https://developer.apple.com/testflight/). Never promise a review time.
4. Send testers only the invitation and the player guide. Ask first-time testers to finish the first chapter without coaching. Ask returning testers to try both fighters and one Nightfall chapter. Collect the level where they stopped, minutes played, whether they returned voluntarily, and the first confusing or unfair moment. Avoid asking people to optimize scores. Training, assistance and pace can change opportunities.
5. For the second build, compare completion, quit reports, device heat, interaction difficulty, confusion around training and interest in another session. Test normal controls separately from automation. A report is a self-selected sample and cannot establish population retention or validate a trait model.

## Optional adult data pilot

Before requesting reports, provide an actual organizer name, private contact, deletion request channel, precise end date, retention deadline and access policy. Use only an approved private destination. Offer ordinary feedback and play without any export. Do not invite minors to share data. Keep an invitation and consent record separately. The app’s adult confirmation is self-declaration. The JSON is editable, so neither the consent string nor the scores authenticate the sender.

Suggested pilot policy to adopt explicitly before inviting anyone: use reports only to evaluate game balance and explore a future gameplay model. Limit access to the named organizer. Delete raw reports within 30 days of receipt or earlier on request. Keep no training copies or derived individual records after withdrawal. Confirm deletion to the participant, including overlapping snapshots and exports in backups where feasible. Do not transfer data to third parties or train a model until governance, permissions, data quality and sample size have been reviewed. Publish your contact and policy before inviting reports. Follow [Apple’s privacy and consent requirements](https://developer.apple.com/app-store/review/guidelines/).

Players can inspect the report under Profile → Play style → History and privacy → Review and share play data. The share button needs both confirmations. The system share sheet lets the player save a file or choose a recipient. Canceling sends nothing. The game creates no network connection for this workflow. A player should retain the report ID and share only through the agreed channel. A sender’s email or account and unusual play patterns may still identify them. Erasing local history does not recall an external copy.

### Data dictionary

| Field | Meaning and limitations |
| --- | --- |
| format, report, consent | Native rules 6 envelope, per-preview random ID, and statement of purpose. Verify consent outside the file. |
| rows | Latest 60 recorded outcomes, filtered to rules 6. No raw touch coordinates, name, hardware ID, advertising ID or wall clock. |
| attemptID, sessionID | Random identifiers for deduplicating overlapping reports and grouping attempts in one app launch. Reopening creates a new session. A session is not a person or a visit date. |
| stage, dusk, expedition, plan | Zero-based map, Nightfall flag, expedition flag and actual patrol plan. Add 19 to stage for Nightfall or 1 otherwise. |
| fighter, skills, boost, burstUsed | Selected combatant and active perks. Burst activation is optional. |
| pace, assisted, magnet, focused | Gentle 0, Balanced 1, Demanding 2. Guide or auto-slash, optional aim assistance and actual focus activation. |
| won, seconds, damage, endedBy, resumed | Outcome, simulated seconds, health lost, final opponent if defeated and refuge restart. |
| slashes, contacts, aimed, aimedHits, taps, tapHits | Accepted cuts and contacts, dragged throws and hits, tap throws and hits. |
| terrain, dangerDashes | Build 11 adds actual terrain index and dashes started in a warning or near an incoming shot. Missing values can mean zero dashes or an older build. Low-health close hits now count as pressure. Analyze build 11 separately from earlier scores. |
| combatThrows, combatCuts, countered, deflections | Attacks toward a live opponent, mirror interceptions and successful manual returns. |
| opportunities, evidence | Latest signed response per observed context and readable reasons. Missing means unobserved. Parry, resolve and cover inform Fortitude. Mirror, pursuit and shield inform Adaptability. Pressure and alertRoute inform Risk taking. |
| history, decisions, training | Last 60 score changes, confirmed destination picks and recorded training choices. History can include earlier rules. Never use derived scores as independent ground truth. |

Analyze received files locally with `python3 -m tools.story_report /path/to/private-reports`. The importer checks the version and field ranges, rejects conflicting attempt IDs, and counts overlapping snapshots once. It groups outcome counts by level, pace, fighter and control context. It reports directional counts and missing observations separately for each signal. Count how often both signs were possible before drawing conclusions. An empty count is not a negative response. Never interpret this output as a personality or mental health assessment.
