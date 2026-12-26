# Plan: Multiplayer Experience Grinding Countermeasures

> **Status: Proposed / Not Implemented.** No binary, configuration, or event changes have been made for this plan yet. A second binary pass on the original executable has located the single unit/leader XP award gateway; remaining *(verify)* items are mission/target metadata at that site and live confirmation of the REB tag. Small manual test scenarios are now provided in §9; they are not loaded in the game yet.

---

## 1. Problem Statement

Darkest Hour multiplayer (MP) allows players to farm permanent unit and leader experience (XP) without accepting real military risk. The known vectors are:

1. **Rebel farming.** A player surrounds a rebel division instead of destroying it, then repeatedly bombs or skirmishes with it. This yields commander and unit XP at almost no cost.
2. **Prolonged decided wars.** A player keeps a defeated enemy alive (Italy vs Ethiopia, Japan vs China, and similar) and rotates troops through easy, low-casualty battles to keep accumulating XP.
3. **Port strike farming.** A player runs repeated port strike air missions against ports with little or no real defensive value (for example, mostly empty Chinese ports) to farm naval/air leader XP.

The common feature of all three is the same: **XP is awarded at the same rate whether the fight was dangerous or not.** Leader skill and unit experience are permanent, competitive advantages, so an exploit that is only mildly tedious is still worth doing in MP.

Two complementary fixes are needed:

* **Binary layer (primary):** reduce XP at the source when the fight is not a real contest. Make the reduction configurable in `db/mod_settings.ini`.
* **Event layer (secondary):** make artificially prolonged, low-casualty wars expensive in other ways (dissent, IC, etc.), and remove accidental rewards for taking casualties.

---

## 2. Verified Starting Points

### 2.1 Engine data and mechanisms (already documented in this project)

| Item | Reference | Notes |
|---|---|---|
| Division experience (persisted save field) | `docs/engine/scripting_and_parser_compatibility.md` §4.5 | Savegame `all[5]` at `+0x100`, key `experience`, float, default `0`. Runtime offset confirmed `+0x100` in `CDivision::AddExperience` (`0x004FBEC0`). |
| Native XP factors | `db/misc.txt` `combat` block | Six ordered factors are copied by `0x0078A295` into globals: land `0x00DC1548` (0.4), naval `0x00DC154C` (15.0), air `0x00DC1550` (1.0), air dogfight `0x00DC1554` (6.0), division `0x00DC1558` (1.8), leader `0x00DC155C` (0.7). |
| Leader experience and skill | `save games/*.eug` leader blocks; `docs/event commands.txt` (`set_leader_skill`, `add_leader_skill`) | Leaders persist `skill = N` and `experience = float`. Verified layout in `CLeader::AddExperience` (`0x0050A080`): current skill `+0x32`, float experience `+0x36`; skill rises only when experience crosses the threshold table at `0x0084A0F0` (capped at 10). |
| Land combat structure | `docs/engine/data_structures.md` §3.6 | `CCombat +0x74` combat type (`1` = land), `+0x80` attacker side, `+0x84` defender side; sides are `CLandCombatSide` objects. `CCombat::GetAttackerWinFraction` exists at `0x004BEBE0`. |
| Air mission identifiers | `docs/engine/air_ai.md` §air-plan table | Plans `0x44..0x53`; `0x50` = `PORT_STRIKE`; `0x49` = `GROUND_ATTACK`; `0x47` = `AIR_SUPREMACY`, etc. |
| Port marker | `docs/engine/air_ai.md` | `CProvince + 0x46A != 0` is the port indicator used by `PORT_STRIKE`. |
| Province anti-air level | `docs/engine/air_ai.md` §4.1 | `FUN_004ed1a0` returns `*(float*)(*(pProv + 0x1D6) + 0x14)` = `HOIPP_AA` level (the same value used by the AI air-superiority formula). |
| Rebel country tag | `docs/engine/nuclear_ai.md`; `db/country.csv` line 120 | `REB` exists as a real country tag. The internal tag value is reported as `0x157` (343) in engine notes *(verify in live memory)*. |
| INI reader / hook pattern | `docs/plans/implemented/patch40_home_territory_combat_bonus.md`, `patch41_paratrooper_river_crossing_assist.md`, `patch51_stockpile_limit_ic_floor.md` | Floats and ints are read from `db/mod_settings.ini` by extending the `.mod` init chain with `GetPrivateProfileStringA` + float/int parsers. A new `[Experience]` section can reuse this pattern. |
| Checksum behaviour | `archive` / Patch 5 docs | `db/mod_settings.ini` is included in the checksum, so MP clients with different config values will desync. Defaults must ship in the repo's `db/mod_settings.ini`. |

### 2.2 Existing event-based measures (current state)

* **`policy_effects.txt` 3120 / 3121 (war-duration exhaustion).** `3120` arms a persistent yearly `3121` chain while at war. `3121` increments `warDurationCount` (1..10) and applies annual dissent scaled by war-character flags: `regularWar`, `foreignWar` (less than 5% VP lost), `notRadical`, mobilisation policy (`mob5`..`mob10`) and defense-lobby flags (`defL4`..`defL8`). At peace it decrements the count yearly. Japan gets a special exemption for warlord-only wars in China.
* **`policy_effects.txt` 3100-3105 (casualty exhaustion, five country tiers).** Each tier has cumulative loss thresholds (for example 50,000-equivalent steps for tiny countries, 120,000 for small, and larger steps for mid/large/huge/China tiers). Crossing a threshold triggers an event that adds a permanent `-0.1%` IC modifier, one random blueprint (`gain_tech which = -1`, commented "experience is the best teacher"), and an escalating dissent step (roughly `+0.10` per step for tier 3100 up to `+2.18` at high steps; similar tables in the other tiers).
* **`italy.txt` 2007147 / 2007148 (Italy vs Ethiopia).** Every 60 days while at war with Ethiopia (and not at war with `ENG` or `SOV`) Italy gains `0.5` dissent plus up to `+0.1` per previous cycle; the description and action plan reach about 10% dissent in roughly 20 months. Action B offers a compromise peace when Ethiopia has taken 50,000 losses, Italy 20,000, and Italy controls at least 10% of the Ethiopia region.
* **`USSR.txt` 2007138 / 2007140 (USSR vs Finland).** Every 30 days while at war with Finland (and not at war with `ENG` or `GER`) the USSR gains `0.5` dissent plus an escalating `+0.1` per cycle; about 10% in roughly 10 months. Action B offers a compromise peace when Finland has taken 50,000 losses, the USSR 100,000, and Finland has lost at least one province.

### 2.3 Binary pass findings (original executable)

A second pass over `Darkest Hour_original.exe` confirmed that all gameplay XP awards converge on one routine:

* **Single XP gateway:** `FUN_0051D770` handles unit message type `0x191` (branch at `0x005206A4`). It computes the base XP amount from the unit's combat/score data, applies the unit-type factor at `0x00520956`..`0x005209B3`, then calls the division and leader experience stores.
* **Division store:** `CDivision::AddExperience` (`0x004FBEC0`) adds the float argument to `[ecx + 0x100]` and clamps the result to `0..100` (`0x42C80000`). Its only xref is the call at `0x00520A10` inside `FUN_0051D770`. This confirms the runtime division experience offset is `+0x100`.
* **Leader store:** `CLeader::AddExperience` (`0x0050A080`) adds to `[leader + 0x36]` (float experience), increments `[leader + 0x32]` (skill) when the threshold table at `0x0084A0F0` is crossed, caps skill at 10, and calls `0x004B2DE0` on promotion. Its only xref is the call at `0x00520ADF` inside `FUN_0051D770`. Thus leader skill growth has no separate combat/mission award path; it is driven by the leader XP value.
* **Unit-type selection:** at the gateway, land units (`vtable + 0x28`) use `0x00DC1548`, naval units (`vtable + 0x2C`) use `0x00DC154C`, and air units (`vtable + 0x30`) use the dogfight factor `0x00DC1554` only when `FUN_00516310` (active combat list at `unit + 0x11C`) is true and `FUN_00516330` (`[unit + 0x176] != 0`) is false; otherwise air uses `0x00DC1550`. The division factor `0x00DC1558` is applied to every division in the unit, and the leader factor `0x00DC155C` is applied to leader XP.
* **Trigger:** in the type-`0x17` branch of the same handler, the code at `0x0051D8D7` queues a type-`0x191` message when the unit has an active combat list (`[unit + 0x11C]` non-empty) or `[unit + 0x176] != 0`; the message object is built by `FUN_00499310` at `0x0051D937` and dispatched via `0x00565C50`.
* **Coverage:** land combat, naval combat, air-to-air dogfights, air-to-ground bombing, naval strike, strategic bombing, port strike, and any other unit source all finish in the same two `AddExperience` calls. Port strike does not have a separate XP award routine.
* **Other `+0x100` writes:** the division save parser writes the persisted `experience` field directly (`0x00552EDD`, `0x005557CF`, etc.); those are load/save assignments, not gameplay XP awards. Direct `+0x100` writes in unrelated classes (for example `0x004504D8`, `0x00478B3B`, `0x004797BC`, `0x0047A1B6`) are not on the division/leader XP path.

---

## 3. Binary Changes (Primary Fix)

All new binary code belongs in the existing `.mod` cave with a new `[Experience]` section in `db/mod_settings.ini`, loaded once at startup through the existing init chain (same pattern as Patches 40/41/51). The next free patch id is **Patch 52**. Because every runtime XP award converges on one routine (see §2.3), the hooks can be limited to that routine instead of duplicating logic across land, naval, and air mission code.

### 3.1 Proposed configuration surface (`db/mod_settings.ini`)

```ini
[Experience]
; Multiplier applied to all unit and leader XP gained from fighting or bombing
; rebel (REB) forces. 0.0 = no XP (recommended default); 1.0 = vanilla.
RebelXPMultiplier = 0.0

; Multiplier applied to XP gained from port strike missions
; (air unit / naval unit / leader XP, whichever the mission awards).
; 0.0 = no XP (recommended default); 1.0 = vanilla.
PortStrikeXPMultiplier = 0.0

; --- Land battle balance scaling ---
; 0 = vanilla (all battles award full XP)
; 1 = scale XP by how even the battle is (default)
EnableCombatBalanceXP = 1
; Curve exponent: factor = balance^Exponent. 1.0 = linear, >1 = harsher.
CombatBalanceExponent = 1.0
; Minimum factor for a completely one-sided battle (0.0 = zero XP at extreme imbalance)
CombatBalanceMinFactor = 0.0

; --- Air bombing defence scaling ---
; 0 = vanilla (all bombing awards full XP)
; 1 = scale bombing XP by target anti-air capability (default)
EnableAirDefenseXP = 1
; Curve exponent: factor = min(1, defence / attack)^Exponent
AirDefenseXPExponent = 1.0
; Minimum factor when the target has no ability to fight back (0.0 = zero XP)
AirDefenseXPMinFactor = 0.0
; Equalising constant: factor uses (target_defence * AirDefenseXPRatio / attacker_air_attack)
AirDefenseXPRatio = 1.0
; Weights for the two components of target defence (set one to 0 to ignore it)
AirDefenseFlakWeight = 1.0
AirDefenseUnitWeight = 1.0

; Optional diagnostics (0 = off by default)
LogExperienceModifiers = 0
```

Notes:
* `RebelXPMultiplier` and `PortStrikeXPMultiplier` are direct linear multipliers applied at the final step, on top of the contextual factors.
* All keys are floats (the loader parses them like `[Combat]` in Patch 40), so values such as `0.25` are possible without rebuilding the binary.
* Defaults are stored in `db/mod_settings.ini`, so MP players share them through the checksum.

### 3.2 Rebel XP multiplier (default `0`)

**Rule:** If the opposing force in the XP event is the `REB` country, multiply the XP delta by `RebelXPMultiplier`.

**Where it applies:**
* Land combat: opponent side's country tag is `REB`.
* Air ground-attack/bombing: target province is controlled by `REB`, or the bombed units belong to `REB`.
* Any other XP path detected in Phase 1 that uses a target/opponent country tag.

**Implementation sketch:**
1. In the shared XP routine (`FUN_0051D770`), pass the opponent `CCountry*` or its tag into the shared helper (unit owner is `[unit + 0x248]`; land-combat sides are reachable from the unit/combat record).
2. Compare the tag with the REB tag (verify the internal value in Phase 1; do not hard-code `0x157` until it is confirmed in a live save/process).
3. Multiply by the configured float. At `0.0`, the delta is zero; the engine can skip the store.
4. If no opponent pointer is available at a particular call site, use the province controller or the target unit's owner tag as the fallback.

**Result:** Surrounding and bombing a rebel stack gives zero unit and leader XP by default. Legitimate anti-partisan operations also stop training leaders, which is the intended trade-off.

### 3.3 Port strike XP multiplier (default `0`)

**Rule:** If the XP event originates from an air mission whose type is `PORT_STRIKE` (`0x50`), multiply the XP delta by `PortStrikeXPMultiplier`.

**Implementation sketch:**
1. Port strike has no separate XP routine; it reaches the same `FUN_0051D770` gateway as all other air XP. At that gateway, identify the mission id and target province for the air unit. The exact mission-record field must still be confirmed in Phase 1.
2. If the mission type is not directly available at the XP point, read the target province through the air unit's mission target and test the port marker (`CProvince + 0x46A != 0`) plus the mission id from the AI/order record. Prefer the explicit mission id once its location is confirmed.
3. Multiply the XP delta by the INI value. At `0.0`, no port-strike XP is awarded even against a real fleet; users may later raise the value if they want port strikes to train commanders again.

This is deliberately separate from the air-defence factor: a port with some flak still awards no XP while the multiplier is `0.0`.

### 3.4 Land battle balance scaling

**Goal:** Award full XP only when both sides are actually contesting the battle. A 20:1 curbstomp should award near-zero XP; a 1:1 fight should award full XP.

**Metric:** Per `CCombat`, compute the current effective combat power of the attacker side and the defender side (from the two `CLandCombatSide` objects at `CCombat +0x80` and `+0x84`), then:

```
r = min(power_attacker, power_defender) / max(power_attacker, power_defender)   // 0..1
balance = clamp(r, 0, 1)
factor = CombatBalanceMinFactor + (1 - CombatBalanceMinFactor) * balance ^ CombatBalanceExponent
```

* `balance = 1` at parity (factor `1.0`).
* `balance = 0.1` at 10:1 (factor `0.1` with default exponent).
* `balance = 0.01` at 100:1 (factor `0.01`).
* `balance = 0` if one side has no effective strength (factor `CombatBalanceMinFactor`, default `0`).

**Side power:** Use the engine's existing combat-value calculation for the divisions on each side, or a documented approximation from current strength, organisation and the division's combat stats if the full combat-value helper is too costly at the XP site. The exact composition must be fixed in Phase 1 and written down; it should at least multiply current strength by a quality/attack component so that a full-strength elite division is not treated the same as a weak militia. `CDivision::GetCombatValue` (`0x005005B0`, already documented in Patch 40) is the natural reusable helper if iteration over the side's unit list is practical.

**Why not use `GetAttackerWinFraction`?** The combat progress fraction starts near the middle at the beginning of every battle, so it would award high XP to every freshly started battle regardless of odds. A strength/power ratio is based on the actual matchup and cannot be reset by restarting the battle. (This is a design decision; the progress fraction can still be recorded in debug logs for diagnostics.)

**Where to hook:** the shared XP gateway `FUN_0051D770`, before the `CDivision::AddExperience` (`0x00520A10`) and `CLeader::AddExperience` (`0x00520ADF`) calls. The unit's combat list (`unit + 0x11C`/`+0x120`) reaches the `CCombat` object and both `CLandCombatSide` objects (`+0x80` attacker, `+0x84` defender). Apply the factor once per XP evaluation, for both sides. The same factor applies to the defender and the attacker so the weaker side does not get extra XP merely for being hopelessly outmatched.

**Interaction with events:** A player who deliberately manufactures even battles will take real casualties. That is acceptable: the casualty events (3100-3105) then apply their dissent and IC penalties, which is the intended trade-off.

### 3.5 Air bombing defence scaling

**Goal:** Bombing units that cannot shoot back should give near-zero XP. Bombing a defended target (AA brigades, flak, fighter cover, ships with AA) should still train the air wing and its leader.

**Target defence:** Compute from the bombed target:

```
defence = AirDefenseFlakWeight * flak_level(target_province)
        + AirDefenseUnitWeight * sum(anti_air_capability(unit_i) * strength_factor_i)
```

* `flak_level` comes from the province AA value already used by `FUN_004ed1a0` (`*(float*)(*(pProv + 0x1D6) + 0x14)`).
* `anti_air_capability` for a bombed unit should use the stat(s) the engine already uses for anti-air fire against aircraft (likely the unit's `airdefence` and/or `airattack`; confirm the exact stat and whether AA brigades are already folded into it in Phase 1). Do not invent a new stat; log the values during testing and pick the one that matches engine AA behaviour.
* `strength_factor_i` can be `current_strength / 100` so destroyed or depleted units do not count as full defence.

**Attacker attack:**

```
attack = max(epsilon, sum(air_attack of attacking air divisions))
```

Use the same strength weighting as the engine uses for mission strength if available.

**Factor:**

```
raw = (defence * AirDefenseXPRatio) / attack
factor = clamp(raw, 0, 1)
factor = AirDefenseXPMinFactor + (1 - AirDefenseXPMinFactor) * factor ^ AirDefenseXPExponent
```

Examples with defaults (`Ratio = 1.0`, `Exponent = 1.0`, `MinFactor = 0.0`):
* Target with 0 AA and no flak: `factor = 0`.
* Target defence half the attacker's air attack: `factor = 0.5`.
* Target defence at least equal to attacker air attack: `factor = 1.0` (capped).

**Scope:** Apply to air-to-ground bombing missions (ground attack, interdiction, logistical/runway/strategic/installation strikes, naval strike, port strike, and any other mission that damages a province or unit). Air-to-air combat already has an opposing force and uses the same `FUN_0051D770` gateway through the dogfight-factor branch (`0x00DC1554`); leave it unchanged unless it shows an exploit. For port strikes, the dedicated `PortStrikeXPMultiplier = 0` applies first, so the result is zero regardless of flak.

**Rebel interaction:** If the bombed units belong to `REB`, `RebelXPMultiplier = 0` already zeroes the XP; the attack-defence calculation is not required for the zero result but is harmless to evaluate.

### 3.6 Shared implementation design

* Add one small helper in `.mod`, for example `Experience_GetMultiplier`, which takes a small context block (event kind, opponent tag, combat/mission pointers, target province) and returns a float multiplier.
* Hook the single XP gateway `FUN_0051D770` (message type `0x191` branch). Both stores are called from this routine: `CDivision::AddExperience` at `0x00520A10` and `CLeader::AddExperience` at `0x00520ADF`. Apply the helper multiplier to the XP amount before each call. This covers land, naval, air, air-to-air, strategic bombing, port strike, and any other current or future source that reaches the gateway.
* The native `db/misc.txt` factors (land `0x00DC1548`, naval `0x00DC154C`, air `0x00DC1550`, air dogfight `0x00DC1554`, division `0x00DC1558`, leader `0x00DC155C`) are already applied inside the gateway; the new helper multiplier is additional and must not overwrite the misc globals.
* Use the existing `.mod` config chain to load the `[Experience]` keys once at startup. The float parsing helpers from Patch 40 (`GetPrivateProfileStringA` via IAT, `0x00DCAF49` string-to-float parser) are the reference implementation.
* Keep all disabled paths behaviour-identical to retail (multiplier `1.0` or toggle `0`).
* Optional: when `LogExperienceModifiers = 1`, append one line per XP award to a debug file with event kind, country tags, mission id, balance/defence values, raw delta and final delta. Keep this off by default because of I/O cost.

---

## 4. Event Review and Recommendations (Secondary Fix)

### 4.1 Verdict on the existing events

The existing event system is well designed as a **cost** for prolonged war, but it does not stop XP grinding directly:

1. **Casualty events 3100-3105** are deliberately avoided by a grinder who takes few losses. They bite only when a player accepts real casualties (which is exactly why the binary balance scaling above needs casualty events to stay strong). They also include `gain_tech which = -1` at every threshold, which is an actual **reward** for taking casualties and can be farmed in small increments. That line deserves reconsideration.
2. **War duration 3120/3121** ticks only once per year (360 days), so a 6-18 month grind window suffers little. The annual escalation is meaningful over several years, and its decay on peace is sensible. The per-country policy flags may stack: the `policy` trigger is documented as "equal or greater than", so `mob5`..`mob10` could all be set at high mobilisation and `defL4`..`defL8` could all be set at low defense lobby. That may double-count dissent; confirm intent.
3. **Italy/Ethiopia 2007148 and USSR/Finland 2007140** are effective for those two wars: escalating 60/30-day dissent plus a compromise-peace offer. They are narrow by nature and do not generalise to other asymmetric wars (notably Japan vs China) without more script work.

### 4.2 Suggested event changes (do after, or alongside, the binary fix)

**High priority:**
* **Remove or limit the casualty `gain_tech` reward.** In 3100-3105, delete `command = { type = gain_tech which = -1 }` from the casualty events, or grant it only once per war/tier (for example at the first threshold only). Otherwise players can deliberately take small losses to farm blueprints, which works against the anti-grind goal.
* **Front-load war-duration exhaustion.** Schedule the first `3121` firing at 180 days instead of 360, then continue at 360-day intervals. This keeps long wars expensive without adding another event chain. Verify that `when` is in days and that this does not double-fire on existing saves (persistent event, `date` already set in 3120).
* **Confirm policy flag stacking.** If `policy = { type = professional_army value = X }` means "X or greater", convert the `mob5`..`mob10` / `defL4`..`defL8` blocks to mutually exclusive ranges (one value per country), or explicitly document the intended stacking.

**Medium priority:**
* **Add a Japan-China analogue to the Italy/USSR events.** A small persistent event for Japan at war with `CHI` (and not at war with `USA`, `ENG`, `SOV`, `VIC`) adding ticking dissent every 60 days would cover the other named exploit. The existing China-tier casualty events remain as the casualty-side deterrent.
* **Generalise "decided war" detection where the script allows it.** DHFScript has `lost_VP = { country = <tag> value = X }` (percentage of owned VPs in enemy hands) and `control` / `region` triggers. A generic event cannot iterate unknown enemies, but a template can be copied per common asymmetric pair. For known pairs, add a condition on enemy `lost_VP` (for example 50%) and keep the existing Italy/USSR events as the concrete implementation.
* **Do not try to replace the binary caps with events.** Dissent is recoverable and does not reduce XP income; the permanent asset being farmed is leader skill and unit experience. Events should only raise the cost of the war.

**Low priority / optional:**
* Check whether `losses` in the 3100-3105 triggers is war-scoped or lifetime; if it is lifetime, note that pre-war losses could consume thresholds before a real war. If that is unintended, use the existing `mpLossesCount` mechanism (already present) to scope it.
* Keep `NOT = { local_flag = partisan_mode }` exclusions for partisans as they are.

---

## 5. Expected Behaviour After Implementation

| Scenario | Expected result |
|---|---|
| Surround a rebel division and bomb it for hours | 0 XP (rebel multiplier 0). |
| Land battle with 1:1 effective strength | Full XP (balance factor 1.0); casualties trigger 3100-3105 if losses are high. |
| Land battle with 10:1 effective strength | About 10% XP with default linear exponent; less with higher `CombatBalanceExponent`. |
| Bomb unarmed militia/garrison with no flak | 0 XP (air-defence factor 0). |
| Bomb a stack with AA brigades or province flak | Partial to full XP depending on defence vs attacker air attack. |
| Port strike on an empty or lightly held enemy port | 0 XP (port-strike multiplier 0). |
| Normal front-line air-to-ground and land combat in 1939-1945 | Essentially unchanged; both sides still gain XP from contested battles. |
| Prolonged Italy-Ethiopia or USSR-Finland war | Faster ticking dissent (if 180-day first tick is adopted) plus existing escalation; compromise-peace path unchanged. |

Residual risks that these measures do not fully close:
* A player can still manufacture even battles by feeding units in small packets; this costs real casualties and manpower, and is partially punished by the casualty events. This is the accepted trade-off.
* Air superiority or patrol missions with no enemy air opposition: the binary pass found no separate XP routine; any such XP would still pass through `FUN_0051D770`. Confirm in a gameplay test whether a no-contact mission creates a combat record and therefore message type `0x191`; if it does, apply the same "opponent can fight back" logic or a dedicated multiplier.
* AI countries will also earn less XP from lopsided fights and bombing. Defaults should be tested in AI-vs-AI runs; if AI leader growth becomes too slow in normal scenarios, raise `CombatBalanceMinFactor` or `AirDefenseXPMinFactor` slightly rather than disabling the rules.

---

## 6. Implementation Phases

### Phase 1 - Reverse engineering and verification (deliverable: `docs/engine/experience_award_paths.md`)
1. **Done in binary pass:** every gameplay XP award converges on `FUN_0051D770` (message type `0x191`). It calls `CDivision::AddExperience` (`0x004FBEC0`, runtime field `CDivision + 0x100`) and `CLeader::AddExperience` (`0x0050A080`, leader `+0x36` experience / `+0x32` skill). No other xrefs to either AddExperience routine exist. Event commands `add_leader_skill`/`set_leader_skill` modify skill directly and are not part of this XP path.
2. **Done in binary pass:** native XP factors from `db/misc.txt` are mapped to globals `0x00DC1548`..`0x00DC155C`; division and leader multipliers are applied inside the same routine. Leader skill increases only through leader experience thresholds at `0x0084A0F0`.
3. **Remaining:** confirm at the gateway how a port strike (`0x50`) or bombing mission is identified (mission id field on the air unit/order record, or target province port marker `CProvince + 0x46A`), and how target province/units are reached from `param_1`/`param_2`. Use `XPTest_03_Port_Strike.eug` and `XPTest_04_Air_Defence.eug` in §9.
4. **Remaining:** confirm the internal `REB` tag value and how to read an opponent/target country tag at the gateway (unit country is `[unit + 0x248]`; CCombat sides at `+0x80`/`+0x84`). Use `XPTest_01_Rebel_Farm.eug` in §9.
5. **Remaining:** confirm which unit stat(s) the engine uses for anti-air fire (land/naval `airdefence`, air `airattack`, province flak) and write x32dbg verification steps: hardware write breakpoint on `CDivision + 0x100` / leader `+0x36`, scripted combat and bombing to capture values. Use the scenarios in §9 and the breakpoint list there.

### Phase 2 - Configuration infrastructure and the two direct multipliers
* Add `[Experience]` to `db/mod_settings.ini` with the defaults from §3.1.
* Extend the `.mod` init chain to load all keys (floats + the integer toggles).
* Implement the shared multiplier helper.
* Implement `RebelXPMultiplier` and `PortStrikeXPMultiplier` at the verified XP sites.
* Acceptance: surrounded rebels and port strikes yield exactly zero XP with defaults; setting multipliers to `1.0` restores retail values.

### Phase 3 - Land battle balance scaling
* Implement the per-combat attacker/defender power calculation and the balance factor.
* Apply it to both sides at the land XP award site(s).
* Add optional debug logging.
* Acceptance: a test battle at ~1:1 gives full XP; a scripted 10:1+ gives proportionally reduced XP; no crashes on multi-corps battles, amphibious combats, or combat end.

### Phase 4 - Air bombing defence scaling
* Compute target defence (flak + units) and attacker air attack at the air XP sites.
* Apply the factor to the bombing missions; verify it does not unintentionally affect unrelated air missions or air-to-air XP.
* Confirm the port strike multiplier still takes priority (`0` result).
* Acceptance: bombing unarmed units gives 0 XP; bombing AA-equipped units gives scaled XP; bombing rebels gives 0 XP.

### Phase 5 - Event adjustments (optional, if approved)
* Remove or restrict `gain_tech` in 3100-3105.
* Consider 180-day first tick for 3120/3121 and confirm/repair policy flag stacking.
* Optionally add a Japan-China ticking event analogous to 2007148/2007140.
* All event file edits in `Latin-1 (cp1252)` with CRLF, preserving existing formatting.

### Phase 6 - Verification and documentation
* Run a small set of scripted checks from Phase 1 in x32dbg, plus normal save/load and AI-vs-AI smoke runs (SCW and a 1939 start are good quick cases).
* Verify MP checksum changes when `db/mod_settings.ini` changes and is identical across clients with the same file.
* Write an implemented patch document (`patch52_anti_xp_grind.md` or similar), update `docs/plans/README.md`, and note the new keys in `db/mod_settings.ini`.

---

## 7. Open Questions

1. **Leader skill thresholds (answered).** Confirmed in `CLeader::AddExperience` (`0x0050A080`): leader skill `+0x32` rises only when `+0x36` experience crosses the threshold table at `0x0084A0F0` (capped at 10). Event commands `add_leader_skill`/`set_leader_skill` modify skill directly, but there is no separate combat/mission skill-gain path.
2. **Air XP timing.** In the original binary, message type `0x191` is queued when the unit has an active combat record or `[unit + 0x176] != 0`; the handler computes the XP delta from the combat score at that time. Confirm in a live run whether this is hourly or daily, and apply the multiplier to the actual computed delta.
3. **`losses` scope** in 3100-3105 (war-scoped vs lifetime), and whether `gain_tech` removal changes AI behaviour in unintended ways.
4. **Anti-air stat selection** for the air-defence formula: use the exact stat the engine uses for AA fire rather than assuming `airdefence` or `airattack` from the division file.
5. **Port strike leader type.** All unit/leader XP uses the same gateway; confirm in gameplay which unit (air wing, naval unit, or both) receives message type `0x191` for a port strike and what mission/target metadata is available there.
6. **Performance.** Iterating divisions in a target province and iterating combat sides at every XP award is expected to be negligible, but measure during Phase 3/4 if XP is awarded very frequently (for example each hourly combat tick).

---

## 8. References

* `db/events/policy_effects.txt`: events 3100-3105 (casualty tiers), 3110-3115 (VP-loss dissent), 3120-3121 (war duration), 3130 (major-war reset).
* `db/events/italy.txt`: events 2007147-2007149 (Ethiopia war, ticking dissent, peace offer).
* `db/events/USSR.txt`: events 2007138, 2007140-2007141 (Winter War, ticking dissent, peace offer).
* `docs/event commands.txt`: triggers (`lost_VP`, `control`, `region`, `losses`, `policy`, `atwar`, `war`) and effects (`dissent`, `industrial_modifier`, `gain_tech`, `add_leader_skill`).
* `docs/engine/data_structures.md`: `CCombat`, `CLandCombatSide`, `CDivision` field notes.
* `docs/engine/scripting_and_parser_compatibility.md` §4.5: persisted division fields, including `experience`.
* `docs/engine/air_ai.md`: air plan ids (`PORT_STRIKE = 0x50`), port flag, province AA helper `FUN_004ed1a0`.
* `docs/engine/nuclear_ai.md`: `REB` tag notes.
* `docs/plans/implemented/patch40_home_territory_combat_bonus.md`, `patch41_paratrooper_river_crossing_assist.md`, `patch51_stockpile_limit_ic_floor.md`: INI loading, `.mod` hook, and config conventions.
* `Darkest Hour_original.exe` (image base `0x00400000`): `FUN_0051D770` (unit message handler, type `0x191` branch), `CDivision::AddExperience` `0x004FBEC0`, `CLeader::AddExperience` `0x0050A080`, misc-factor copy `0x0078A295`, XP factor globals `0x00DC1548`..`0x00DC155C`.
* `db/misc.txt`: `combat` block (lines ~262-275), native XP gain factors.
* `docs/plans/README.md`: patch catalog and patch id assignment.

---

## 9. Test fixtures and verification steps

Five standalone scenarios are added under `scenarios/` (saved as `cp1252` with CRLF; no events or INI changes are included, so normal event chains do not interfere). All are single-player scenarios selectable as `GER`; pause immediately, issue one order at a time, and use `showid` or the province IDs in each name to locate the provinces. These files have not been loaded in the game yet; check that each appears in the scenario list first.

| File | Setup | What to verify |
|---|---|---|
| `scenarios/XPTest_01_Rebel_Farm.eug` | GER: 1 infantry + leader `608` and 1 tactical bomber at `49`; REB: 1 infantry at `50`; at war. `49` has an air base, `50` has a port. | Attack `49 -> 50` and bomb `50`. With `RebelXPMultiplier = 0`, division experience (`+0x100`) and leader experience (`+0x36`) stay at `0`. With `1.0`, normal XP is awarded. Confirm the REB internal tag at the gateway. |
| `scenarios/XPTest_02_Land_Balance.eug` | GER: 1 infantry + leader `608` at `51`, 10 infantry + leader `22` at `49`; HOL: 1 locked infantry at `50`, 1 locked infantry at `69`; at war. Pairs `51 <-> 50` and `49 <-> 69` are adjacent. | Attack `51 -> 50` (1:1) for full XP, then `49 -> 69` (10:1) for about 10% XP with the default linear curve. Use at least one hex-defined leader and one division to compare deltas. |
| `scenarios/XPTest_03_Port_Strike.eug` | GER: 1 tactical bomber at `49` (air base); HOL: port `50` with a destroyer and a locked infantry division; at war. | Order a port strike `49 -> 50`. With `PortStrikeXPMultiplier = 0`, XP is zero. Dump the air unit/order record at the gateway to confirm the mission id and target province, and see which unit (air wing, fleet, or both) receives type `0x191`. |
| `scenarios/XPTest_04_Air_Defence.eug` | GER: 1 tactical bomber at `49`; HOL: locked unarmed infantry at `50`, locked infantry with an `anti_air` brigade at `69`; province `69` has `anti_air = 5`; at war. | Bomb `49 -> 50` (unarmed) for zero XP, then bomb `49 -> 69` (flak + AA brigade) for partial/full XP. Log the target defence values and check which unit stat the engine uses for AA fire. |
| `scenarios/XPTest_05_Air_To_Air.eug` | GER: 1 interceptor at `49` (air base); HOL: 1 interceptor at `50` (air base); at war. | Order an air mission over `50` (air superiority or interception). Confirm air-to-air XP is unchanged and record the game clock time between awards to answer the timing question. |

### 9.1 x32dbg capture checklist

Use `Darkest Hour_original.exe` (image base `0x00400000`) and load the matching scenario before resuming.

1. **Breakpoints:** entry of the gateway `0x0051D770`, the type-`0x191` branch `0x005206A4`, and the two store calls `0x00520A10` (division) and `0x00520ADF` (leader). At each hit record the game date/hour, the unit pointer, `[unit + 0x248]` (owning country), unit type/vtable slot, and the combat target pointer.
2. **Values written:** at `0x00520A10` read the `CDivision` pointer (`ecx`) and record `[ecx + 0x100]` before and after; at `0x00520ADF` read the leader pointer and record `[leader + 0x32]` (skill) and `[leader + 0x36]` (experience). A hardware write breakpoint on these fields can also confirm the delta.
3. **REB tag:** with `XPTest_01_Rebel_Farm.eug`, read the country pointer at `[unit + 0x248]` and then `[country + 0x06]`. Confirm the value equals `0x157` (or record the actual value) and find the opposing side's country/tag in the combat object (`CCombat + 0x80` / `+0x84`).
4. **Mission/target metadata:** with `XPTest_03_Port_Strike.eug` and `XPTest_04_Air_Defence.eug`, dump the air unit mission controller (`unit + 0x260`, mission type `+0x264`), mission target and any order/AI record. Record the exact field and value for `PORT_STRIKE` versus ground attack, and confirm the target province pointer and port marker (`CProvince + 0x46A`).
5. **AA stat:** in `XPTest_04_Air_Defence.eug`, record the bombed unit and province pointers and the AA routine arguments while bombs fall. Compare the read fields with the unit CSV stat columns to identify the exact anti-air stat.
6. **Timing and frequency:** leave the gateway breakpoint active for several in-game hours in `XPTest_02_Land_Balance.eug` and `XPTest_05_Air_To_Air.eug`; count hits per game hour/day and record the clock time at each award. Use the same count later to estimate the hook cost.
7. **Performance (Phase 6):** after the hook exists, compare the hit count and CPU time with `LogExperienceModifiers = 0` and `1` on the same scenario save.

### 9.2 What is still needed to close open questions

* **Live execution:** a running game under x32dbg with the five scenarios above, or the equivalent memory dumps/logs from those runs. Static analysis alone cannot confirm runtime mission fields, the `REB` country table value, the AA stat actually read during bombing, or award timing.
* **Event scope (Q3):** a decision on whether Phase 5 event edits stay in scope, plus a short event/AI test save with pre-war losses and `gain_tech` if that question is pursued. The binary plan does not depend on it.
* **Implementation measurement (Q6):** the hook must exist first; then the hit count and CPU timing from §9.1 step 7.
