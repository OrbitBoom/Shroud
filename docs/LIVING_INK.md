# Living Ink implementation

The design reference is the entire [Living Ink page](https://www.figma.com/design/vxaj5pPOizbShBiFHf5U6j/Untitled?node-id=78-179). Screen figures are examples. The save on this device supplies names, stages, resources, medallions and evidence. All screens use the existing Python simulation.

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
