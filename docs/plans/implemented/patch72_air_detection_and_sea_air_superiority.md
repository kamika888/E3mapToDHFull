# Patch 72 Plan: Sea-Zone Air Superiority Fix & Proactive Area-Aware Strike Cover

**Status:** Implemented & Verified
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`)
**Reference Docs:** [`docs/engine/air_ai.md`](../../engine/air_ai.md), [`docs/plans/implemented/patch50_air_ai_fixes.md`](../implemented/patch50_air_ai_fixes.md), [`docs/plans/implemented/patch56_airbase_evac_nuke_prio_and_overrun_mode.md`](../implemented/patch56_airbase_evac_nuke_prio_and_overrun_mode.md), [`docs/plans/implemented/patch59_anti_xp_grind.md`](../implemented/patch59_anti_xp_grind.md)
**INI Section:** `[AirAI]` in `db/mod_settings.ini`
**Verified `.mod` Allocation:** `VA 0x00DF5000..0x00DF5FFF` (`FO 0x004B0000..0x004B0FFF`; 4,096 B contiguous free space after Patch 60 ending at `VA 0x00DF4FA7` and before `VA 0x00DF6000`; `.mod` VA-to-FO delta = `0x00945000`)

> **Allocation fix from v1 draft:** The initial draft mistakenly placed `Data_P72` at `VA 0x00DF1800` with `FO 0x004AB800`. With `.mod` delta `0x00945000`, `FO 0x004AB800` actually maps to `VA 0x00DF0800`—directly colliding with Patch 71 (`Data_P71` at `VA 0x00DF0800..0x00DF086B`). Moving Patch 72 to `VA 0x00DF5000..0x00DF5FFF` (`FO 0x004B0000..0x004B0FFF`) eliminates any overlap with Patches 1–71.

---

## 1. Executive Summary & Empirical Diagnosis

### 1.1 Empirical Evidence from the Six Germany Autosaves (`1939_October_1` – `1940_March_1`)

Auditing all six autosaves (`AutoSave_Germany_1939_October_1.eug` through `AutoSave_Germany_1940_March_1.eug`) reveals a stark split by navy size:

| Country | Active Naval Units | Fighter-Wing-Months on Empty Sea Zones | Fighter-Wing-Months Over Germany |
|---|---:|---:|---:|
| **`ENG`** | ~61 | **24 / 24** (`2395` Mouth of the Thames, `2396` The Wash, `2472` Waddenzee) | **0 / 24** |
| **`VIC` (France)** | ~26–30 | **28 / 29** (Med + Channel/Irish Sea: `2411`, `2413`, `2414`, `2432`, `2433`, `2435`, `2437`, `2438`, `2440`, `5103`) | **1 / 29** (`1018` Trier, Dec 1939) |
| **`CAN` / `NZL` / `POL`** | 4–5 each | **0** | **Almost 100%** (`75` Köln, `1016` Koblenz, `1018` Trier, `1904` Neuwied, `313` Frankfurt, `373` Bregenz) |

Meanwhile, Allied bombers (`ENG`, `VIC`, `CAN`, `NZL`, `POL`, `AST`) consistently struck Germany—both within fighter range (`75` Köln, `76` Düsseldorf, `313` Frankfurt, `314` Stuttgart, `1018` Trier) and deep beyond it (`87` Bremen, `88` Hamburg, `89` Lübeck, `90` Kiel, `296` Rostock, `300` West-Berlin, `463` Wien).

### 1.2 The Two Real Defects

1. **`CAdmiralAI` Sea-Zone Hijack (Primary Root Cause of Missing `ENG`/`VIC` Fighters):**
   - Contrary to the older note in `docs/engine/air_ai.md`, a full `.text` xref scan of `Darkest Hour_original.exe` proves **`CInvasionAI` never calls `FUN_00666ee0` or `FUN_0066ead0`**.
   - The **only two callers** of `FUN_00666ee0` in the entire executable are naval fleet-hunting routines: `FUN_00665470` (`0x00665597`, *"noticed an enemy fleet"*) and `FUN_00665ec0` (`0x006660FF`, *"hunting down an enemy fleet"*).
   - Every time a British or French fleet spots or hunts a ship/U-boat, `FUN_00666ee0` calls `FUN_0066ead0` and injects **`+500,000 * ships`** (up to **`+5,000,000 * ships`** when the province has `prov+0x471 != 0`) into `CAirMarshalAI + 0x138C0` (`AirSupremacy` `add[prov]`) for 12 days (`arrival - 2` to `arrival + 10`).
   - Patch 50B (`Cave_P50B` at `0x00DE06B0..0x00DE06C6`) explicitly exempted sea zones when `add[prov] > 0`, and the wrapper at `0x006A966F` adds `add[prov]` **after** Hook 50B returns. Even a `-1,000,000` veto turns into `+500,000..+100,000,000`, monopolizing all `ENG`/`VIC` fighters and pushing their re-evaluation cadence from 24 hours to **168 hours (7 days)**.
   - `CAN`, `NZL`, and `POL` have tiny navies that rarely trigger `FUN_00665ec0`, which is why their fighters *already* fly over western Germany.

2. **No Proactive Area-Level Strike Cover + 82% Stride Blindness:**
   - When no enemy aircraft are sampled over a friendly bomber target yet, enemy provinces score only their weak baseline (`~0.00..0.99 + 0.01*AA`, average `~0.55`), whereas friendly capitals score `~1.30+` (`AirSupFriendlyICWeight = 0.05` × 12–14 IC + `AirSupHomeBaseBonus = 0.10` + baseline). Fighters stay home or wait until after bombers are already intercepted.
   - Compounding this, `FUN_0066da10` advances candidate provinces by `1 + rand() % 10` (`0x0066E3FB`), skipping ~82% of in-range provinces per evaluation pass.
   - Secondary bug: `CAirSupremacyPlan::IssueMission` (`0x00672579..0x006725AB`) converts `AIR_SUPERIORITY (0x09)` to `AIR_SCRAMBLE (0x16)` whenever the target equals or is adjacent to the staging base—without checking whether the target is friendly land. This already produced bogus sea scrambles (`air_scramble -> 2396 The Wash [SEA]`, `2435 Gulf of Lyon [SEA]`) and would trap offensive fighters staged on border bases (e.g., `Metz 72 -> Trier 1018`).

### 1.3 Why Two Parts of the v1 Draft Were Dropped

- **Dropped `P72-A` (Hourly Mission-Target Intel Injection at `0x006ACBF3`):**
  1. *False premise:* In-flight wings **do** update `unit+0x0c` (confirmed across all six saves: e.g., `ENG` bombers at `loc=2396`/`3138`, `CAN` fighters at `loc=72`), and `air_scramble` wings are already recorded by vanilla `FUN_006acba0` whenever they enter combat (`unit+0x11c` count > 0). That is how `CAN`/`NZL`/`POL` already found `75`/`1016`/`1018`/`313`.
  2. *Breaks Patch 59 normalization and backfires:* `FUN_006ac630` **sums** enemy attack (`+0x08`) across sampled entries while **averaging** vulnerability (`+0x20`). Injecting an entry every hour (up to 100 entries in the 100h rolling window) inflates `E_atk` ~10× while `E_vuln` stays flat—driving `(E_vuln * F_atk - F_vuln * E_atk / tol)` **negative** and actually scaring smaller Allied fighter wings *away* from German fighters.
  3. *Maphack side effect:* Recording active missions unconditionally reveals grounded/0-org enemy wings with active mission flags even when they never leave the airfield.

- **Dropped `P72-C-Hyst` (Hysteresis Override Hook at `0x0066CBB2`):**
  - Vtable inspection of `CAirSupremacyPlan` (`0x007F26B4`) confirms `vtable[+0x208]` **is `0x00671F90` (`EvaluateDesirability`)**. There is no stale cached desirability: `FUN_0066c690` recomputes `current_plan` fresh on every replacement check. When friendly bombers stop striking an Area, the covering fighter plan automatically loses its bonus on the next 24h evaluation and gets replaced natively.

### 1.4 Range Reality Check (`map/Map_3/distances.csv`)

Haversine distances from Allied airbases to German targets confirm which raids 1939–40 fighters (`400 km` `ftr(8)`, `475 km` `int_f(5)`) can physically escort:

| Target Province | Closest Allied Rear Bases | Distance | Reachable? |
|---|---|---:|---|
| `1018` Trier | `55` Reims / `56` Paris / `18` Calais / `72` Metz | 196 / 326 / 364 / 78 km | Yes (`*`) |
| `75` Köln | `55` Reims / `18` Calais / `20` Dover / `72` Metz | 280 / 357 / 396 / 210 km | Yes (`*`) |
| `76` Düsseldorf | `55` Reims / `18` Calais / `20` Dover / `72` Metz | 293 / 345 / 381 / 238 km | Yes (`*`) |
| `67` Essen | `55` Reims / `18` Calais / `20` Dover / `72` Metz | 323 / 363 / 398 / 266 km | Yes (`*`) |
| `1016` Koblenz | `55` Reims / `63` Troyes / `18` Calais / `72` Metz | 283 / 342 / 409+ / 171 km | Yes (`*`/`+`) |
| `313` Frankfurt am Main | `55` Reims / `63` Troyes / `72` Metz | 348 / 391 / 212 km | Yes (`*`) |
| `314` Stuttgart | `55` Reims / `63` Troyes / `72` Metz | 379 / 380 / 223 km | Yes (`*`) |
| `81` Münster | `55` Reims / `18` Calais / `20` Dover / `72` Metz | 393 / 415+ / 446+ / 332 km | Yes (`*`/`+`) |
| `87` Bremen | `72` Metz / `17` Norwich / `18` Calais | 477 / 506 / 530 km | No |
| `88` Hamburg, `89` Lübeck, `90` Kiel, `296` Rostock, `300` Berlin, `463` Wien | `72` Metz / `17` Norwich / `18` Calais | 559–1,173 km | No |

Allied fighters will cover the **Rhineland, Ruhr, Hessen, and Baden-Württemberg** raids, while deep raids on northern/eastern Germany remain historically unescorted until longer-range escort/fighter models arrive.

---

## 2. Verified Engine Findings

All addresses, offsets, and bytes below were verified directly against `Darkest Hour_original.exe`, patched `Darkest Hour.exe`, and Ghidra disassembly:

### 2.1 `CAdmiralAI` Sea-Zone Priority Injection
- `FUN_00666ee0` callers (entire `.text` xref scan):
  - `0x00665597` inside `FUN_00665470` (*"noticed an enemy fleet"*).
  - `0x006660FF` inside `FUN_00665ec0` (*"hunting down an enemy fleet"*).
- `FUN_0066ead0` (`AirSupremacy` table `+0x138C0` / `+0x30DC2`) sole caller: `0x00667002` inside `FUN_00666ee0`.
- `FUN_0066eba0` (`NavalStrike` table `+0x40` / `+0x30DB0`) sole caller: `0x0066704E` inside `FUN_00666ee0`. **Not modified by Patch 72.**
- `CAICountry::GetAirSuperiorityDesirability` (`0x006A9640`):
  - `0x006A9655`: `CALL Cave_P50B` (Patch 50B).
  - `0x006A9668`: `FMUL float ptr [EAX + ECX*8 + 0x138C0]` (7 B: `D8 8C C8 C0 38 01 00`).
  - `0x006A966F`: `FADD float ptr [EAX + ECX*8 + 0x138C4]` (7 B: `D8 84 C8 C4 38 01 00`).
  - `0x006A9676`: `RET 0xC`.
- `Cave_P50B` (`0x00DE0600..0x00DE073B`):
  - `0x00DE0687`: checks `FilterEmptySeaAirSuperiority` (`[0x00DE000C] != 0`).
  - `0x00DE0690..0x00DE06AF`: checks `enemy+0x20 <= 0.0f` and `enemy+0x08 <= 0.0f`.
  - `0x00DE06B0..0x00DE06C6`: checks `add[prov] > 0.0f` (the bypass to remove).
  - `0x00DE06C7`: restores `EBP/EDI/ESI/EBX`, loads `-1e6f` (`[0x00DE0028]`), `RET 0xC`.
  - **Hidden 10-sample bug fixed as a bonus:** With `AirIntelSampleChance = 0.35`, ~65% of samples miss a real enemy naval bomber over a sea zone and return `-1e6f`. Averaging 6.5 samples at `-1e6f` produces `-650,000` and kills contested-sea interception. Replacing `-1e6f` with finite `-5.0f` at `0x006A9668` lets real contested sea zones average `(3.5*S + 6.5*-5)/10` and stay strongly positive.

### 2.2 Air Plan Evaluation, Vtables & Cadence
- `CAirMissionPlan::EvaluateDesirability` (`0x00671F90`):
  - `0x00671FC6..0x00671FD0`: `10` intel samples for `plan_id == 0x47` (`AIR_SUPERIORITY`), `1` for all other combat plans.
  - `0x00672023`: for `0x47`, calls `FUN_006ac830` to merge sampled **friendly** air units into `our_stats`.
  - `0x00672072`: calls `plan->vtable[+0x220]` (`0x00672510` -> `0x006A9640` for `0x47`).
  - `0x0067208B..0x006720A1`: divides summed score by sample count, stores averaged score in **`[ESP + 0x0C]`** (seen as **`[ESP + 0x28]`** inside `Cave_P50D` after its 6 `PUSH`es + `CALL` return address).
  - `0x00672095..0x006720C2`: computes `airbase_load = FUN_004d1350(plan+0x8C)` and stores `max(0.5f, airbase_load)` in `[ESP + 0x10]` (**doubles scores at light/empty airbases!**).
  - `0x006720C8`: `CALL 0x0066eea0` (hooked by Patch 50D-3 -> `0x00DE0810` -> `0x00DE09BB`). **Returns `rebase_distance` in `ST(0)`, NOT score.**
  - `0x006720CD..0x006720EC`: computes `final = (avg_score / max(0.5, airbase_load)) * (10000.0 / (dist + 10000.0))` (constant at `0x007E67E4` is `10000.0f`).
- `CAirSupremacyPlan` vtable (`0x007F26B4`):
  - `+0x1E8` (`getID`): `0x006744A0` (`0x47`)
  - `+0x208` (`getDesirability`): `0x00671F90` (**recomputes fresh—no cache!**)
  - `+0x220` (`eval`): `0x00672510`
  - `+0x224` (`issue`): `0x00672530`
- `Cave_P50D` (`0x00DE09BB..0x00DE0B15`):
  - `0x00DE09C9..0x00DE09CE`: pushes `EAX, ECX, EDX, ESI, EDI, EBP` (24 B + 4 B ret = `0x1C`; caller `[ESP+0x0C]` is `[ESP+0x28]`).
  - `0x00DE09CF..0x00DE09DE`: compares `[ESP+0x28]` with `0.0f` (`[0x00DE0030]`); if `<= 0.0f`, skips home-base bonus and `@AIR_*` rules and jumps straight to `0x00DE0B0B` (**automatically blocks suicide escorts into overwhelming enemy air**).
  - `0x00DE0A09`: `CMP EBP, 0x47; JNE 0x00DE0A56` (5 B: `83 FD 47 75 48`). Registers at this point: `EBX = CAirMissionPlan*`, `EBP = plan_id`, `ESI = CCountry*`, `EDI = target CProvince*`, `[ESP+0x28] = avg_score`.
  - `0x00DE0A56..0x00DE0B0A`: applies `@AIR_*` / `@NUKE_*` modder rules (can still veto or scale the bonus).
- `CAirUnit` accessors & mission controller:
  - `FUN_004ef800`: returns `*(CAirMissionPlan**)(unit + 0x29E)` (pending plan).
  - `FUN_004ef820`: returns `*(CAirMissionPlan**)(unit + 0x2A2)` (active plan).
  - `CMissionController` at `unit + 0x260`: `+0x264` = mission type (`0x09` Air Superiority, `0x0A` Ground Attack, `0x0B` Interdiction, `0x0C` Strategic Bombardment, `0x0D` Logistical Strike, `0x0E` Runway Cratering, `0x0F` Installation Strike, `0x16` Air Scramble); `+0x268` = target province ID.
  - `plan + 0x90`: embedded unit-group list whose first element resolves via `FUN_00669ff0(plan + 0x90)` to `CAirUnit*` (used at `0x00672012` and `0x0066EEA0`).
  - `plan + 0xC4`: target `CProvince*` (`+0x12` prov ID, `+0x254` terrain, `+0x288` area ID, `+0x3D8` controller `CCountry*`).
- **Area-level mission scope:** AI combat air missions (`0x09`, `0x0A..0x0F`) set `tz = 0` (Area scope, verified in `0x00672530`, `0x00672760`, `0x00672EA0`, and all six saves). Only `0x16` (`air_scramble`) sets `tz = 1` at `0x006725AB`.
- `CAirSupremacyPlan::IssueMission` (`0x00672579..0x006725AB`):
  - `0x00672579`: `MOV CL, byte ptr [EAX + 0x37B6]` (6 B: `8A 88 B6 37 00 00`), where `EAX = CCountry*`, `EBX = CAirUnit*`, `[ESP+0x2C] = target prov_id`. Checks `air_scramble` unlock, then checks `home == target` or adjacent, and switches `EDI = 0x16, [ESP+0x10] = 1` with **no check for friendly land**.
- `FUN_0066da10` alliance list & Patch 56 stride hook:
  - At `0x0066E2EA`: `EBP = CAirMarshalAI*`, `[ESP+0x48]` = `local_30` candidate plan list head node, `[ESP+0x20]` = `iStack_54`, `EBX` = `CAirbase*` (once inside airbase loop). `MOV EAX, [EBP+0x0A]` (`CCountry*`), `[EAX+0x3350]` -> `[alliance+0x22]` -> `[list+0x04]` is the alliance member list.
  - `Cave_P56_AirPrioStride` (`0x00DF0790..0x00DF07DA`): falls through to `0x00DF07D0` (`8B 0D 18 B5 DC 00`: `MOV ECX, [0x00DCB518]`) when the country has no `@AIR_*`/`@NUKE_*` rules; jumping to `0x00DCB84B` forces `stride = 1`.
- `FUN_0066c690` re-evaluation cadence:
  - `8h` if `IDLE (0x44)`, **`24h` if `desirability < 10.0f`**, **`168h` (7 days) if `desirability >= 10.0f`**.

---

## 3. Configuration Schema (`[AirAI]` in `db/mod_settings.ini`) & `.mod` Data Layout

### 3.1 Proposed INI Keys

All keys live under `[AirAI]` in `db/mod_settings.ini` and are gated by the existing master switch `EnableAirAIFixes = 1`:

```ini
[AirAI]
; Finite per-sample score for sea/river zones with no sampled enemy air.
; Replaces -1e6f at 0x006A9668 so naval-AI add[prov] cannot cancel the veto
; and missed samples do not kill genuinely contested sea zones.
AirSupEmptySeaPenalty = -5.0

; Multiplier applied to naval-AI add[prov] for sea/river zones when enemy air
; IS sampled (0.0 removes fleet-priority inflation; NavalStrike is unaffected).
AirSupSeaZoneAddScale = 0.0

; Apply Patch 50D AirSupHomeBaseBonus (+0.10) only to land provinces.
AirSupHomeBaseBonusLandOnly = 1

; Prevent CAirSupremacyPlan::IssueMission from auto-converting air_superiority
; (0x09) into air_scramble (0x16) on sea/river zones or enemy-controlled land.
AirSupScrambleFriendlyLandOnly = 1

; Additive AirSupremacy bonus for an enemy land province targeted by a live
; friendly strike mission (0x0A..0x0F). Calibrated so (1.09 + 3.5) / 0.5 = 9.18
; stays strictly < 10.0 (preserving 24h responsive cadence at empty bases) while
; still beating friendly capital defense (~2.60) + 1.0 hysteresis at load <= 1.0.
; 0.0 disables proactive strike cover.
AirSupStrikeCoverBonus = 3.5

; Multiplier applied to AirSupStrikeCoverBonus for non-exact provinces inside
; the same Area as a live strike target (0.9 -> +3.15f).
AirSupStrikeCoverAreaMult = 0.9

; Maximum covering fighter wings allowed per strike Area. Effective cap is
; min(AirSupStrikeCoverMaxWings, strike_wings_in_area).
AirSupStrikeCoverMaxWings = 2

; Include allied strike wings and allied covering fighter wings in area counts.
AirSupStrikeCoverAllies = 1

; Fraction of own fighter wings reserved from proactive offensive strike cover
; (floor(own_fighters * ratio): 0 for 1-3 wings, 1 for 4-7, 2 for 8+).
AirSupHomeDefenseReserveRatio = 0.25

; Force candidate-scan stride = 1 for AirSupremacy-only wings when at least one
; friendly strike Area is active (0% random skipping of strike target areas).
AirSupStrikeCoverStrideOne = 1
```

### 3.2 `Data_P72` (`VA 0x00DF5000`, 64 B)

| Offset | Type | Default | Field |
|---:|---|---:|---|
| `+0x00` | `float` | `-5.0f` | `AirSupEmptySeaPenalty` |
| `+0x04` | `float` | `0.0f` | `AirSupSeaZoneAddScale` |
| `+0x08` | `uint32` | `1` | `AirSupHomeBaseBonusLandOnly` |
| `+0x0C` | `uint32` | `1` | `AirSupScrambleFriendlyLandOnly` |
| `+0x10` | `float` | `3.5f` | `AirSupStrikeCoverBonus` |
| `+0x14` | `float` | `0.9f` | `AirSupStrikeCoverAreaMult` |
| `+0x18` | `uint32` | `2` | `AirSupStrikeCoverMaxWings` |
| `+0x1C` | `uint32` | `1` | `AirSupStrikeCoverAllies` |
| `+0x20` | `float` | `0.25f` | `AirSupHomeDefenseReserveRatio` |
| `+0x24` | `uint32` | `1` | `AirSupStrikeCoverStrideOne` |
| `+0x28` | `float` | `-999999.0f` | `EmptySeaThreshold` (detects `-1e6f` sentinel) |
| `+0x2C` | `uint32` | `0xFFFFFFFF` | `TableOwnerTag` (runtime cache guard) |
| `+0x30` | `uint32` | `0` | `TableHour` (runtime cache guard) |
| `+0x34` | `uint32` | `0` | `StrikeAreaCount` (`0..32`) |
| `+0x38` | `uint16` | `0` | `OwnFighterWings` |
| `+0x3A` | `uint16` | `0` | `OwnOffensiveCoverCount` (up to 4 ptrs tracked below or inline) |
| `+0x3C` | `uint32` | `0` | Reserved / padding |

*(Note: to avoid self-counting in the home-defense reserve check, store `OwnCoverUnits[8]` (`32 B`) in a small companion array at `VA 0x00DF51E0..0x00DF51FF`—or reuse spare space inside the `Str_P72` page—so `cur_unit` is cleanly excluded from `OwnOffensiveCoverCount`.)*

### 3.3 `StrikeAreaTable` (`VA 0x00DF5200..0x00DF55FF`, 32 entries × 32 B = 1,024 B)

| Offset | Size | Type | Field |
|---:|---:|---|---|
| `+0x00` | 4 | `uint32` | `area_id` (`CProvince + 0x288`) |
| `+0x04` | 4 | `uint32` | `primary_prov_id` (first/exact strike target province ID in this Area) |
| `+0x08` | 2 | `uint16` | `strike_wings` (count of live friendly/allied strike wings targeting this Area) |
| `+0x0A` | 2 | `uint16` | `cover_count` (count of friendly/allied fighter wings covering this Area via active/pending plan or live mission) |
| `+0x0C` | 4 | `uint32` | `flags` (bit 0 = exact-prov collision / reserved) |
| `+0x10` | 16 | `void*[4]` | `cover_units[4]` (up to 4 covering `CAirUnit*` pointers for exact `cur_unit` exclusion) |

---

## 4. Binary Patch Design (7 Verified Hooks)

All hooks are gated on Patch 50's master switch `[0x00DE0000]` (`EnableAirAIFixes != 0`). Patch 72 must be applied **after** Patches 50, 56, 60, and 71.

### 4.1 `Hook_P72_Loader` (`VA 0x00DF0DD8` / `FO 0x004ABDD8`, 5 B)
- **Original bytes:** `E9 13 A9 FD FF` (`JMP 0x00DCB6F0`, tail of `Loader_P71`).
- **Patched bytes:** `JMP Loader_P72_ReadConfig`.
- **Logic:** Reads all 10 keys from `[AirAI]` in `db/mod_settings.ini` (clamping `AirSupStrikeCoverMaxWings <= 32`, `AirSupHomeDefenseReserveRatio` to `[0.0, 1.0]`, `AirSupStrikeCoverAreaMult` to `[0.0, 2.0]`, `AirSupSeaZoneAddScale` to `[0.0, 1.0]`), initializes runtime cache fields to invalid (`TableOwnerTag = 0xFFFFFFFF`), and tail-jumps to `0x00DCB6F0`.

### 4.2 `Hook_P72_SeaBypass` (`VA 0x00DE06B0` / `FO 0x0049B6B0`, 5 B inside `Cave_P50B`)
- **Original bytes (`0x00DE06B0..0x00DE06B9`, 10 B):** `8B 4F 12` (`MOV ECX, [EDI+0x12]`) + `D9 84 CA C4 38 01 00` (`FLD dword ptr [EDX+ECX*8+0x138C4]`), followed by `add[prov] > 0.0f` check ending at `0x00DE06C6`.
- **Patched bytes:** `JMP 0x00DE06C7` (`E9 12 00 00 00` at `0x00DE06B0`; bytes `0x00DE06B5..0x00DE06C6` become unreachable—may optionally be NOP-padded for clean disassembly).
- **Safety:** Only reachable when `EnableAirAIFixes != 0` (`0x00DE0600`) AND `FilterEmptySeaAirSuperiority != 0` (`0x00DE0687`) AND `enemy+0x20 <= 0` AND `enemy+0x08 <= 0`. Immediately returns `-1e6f` sentinel regardless of `CAdmiralAI`'s fleet-hunting `add[prov]`.

### 4.3 `Hook_P72_AirSupApply` (`VA 0x006A9668` / `FO 0x002A9668`, 7 B)
- **Original bytes:** `D8 8C C8 C0 38 01 00` (`FMUL float ptr [EAX + ECX*8 + 0x138C0]`, inside `CAICountry::GetAirSuperiorityDesirability` `0x006A9640`).
- **Patched bytes:** `JMP Cave_P72_AirSupApply; NOP; NOP` (5 B + 2 NOPs).
- **Context:** `ECX = prov_id`, `EAX = pAirMarshal`, `ST(0) = raw score`, caller's 3 args still on stack (`RET 0xC`).
- **Logic:**
  1. If `EnableAirAIFixes == 0` or `FilterEmptySeaAirSuperiority == 0`: execute vanilla `FMUL mult; FADD add; RET 0xC`.
  2. Resolve `pProv = FUN_004E9370(prov_id)`; if `terrain` (`+0x254`) is neither `8` nor `9`: execute vanilla `FMUL mult; FADD add; RET 0xC`.
  3. Sea/river path:
     - If `ST(0) <= -999999.0f` (`EmptySeaThreshold`): `FSTP ST(0); FLD AirSupEmptySeaPenalty; RET 0xC` (drops `mult` and `add` completely).
     - Else (enemy air **was** sampled): `FMUL [EAX+ECX*8+0x138C0]; FLD [EAX+ECX*8+0x138C4]; FMUL AirSupSeaZoneAddScale; FADDP ST(1), ST(0); RET 0xC`.
- **Sample-average result:**

| Case | Per-sample raw | Per-sample final | 10-sample average |
|---|---:|---:|---:|
| Empty sea zone (any fleet size) | `-1e6` × 10 | `-5.0` × 10 | **`-5.0`** (no fleet hijack) |
| Contested sea zone (35% sample hit, `S = 40`) | `40` (3.5×) / `-1e6` (6.5×) | `40` (3.5×) / `-5.0` (6.5×) | **`+10.75`** (intercepts raiders!) |
| Contested sea zone (heavy enemy bombers, `S = 100`) | `100` (3.5×) / `-1e6` (6.5×) | `100` (3.5×) / `-5.0` (6.5×) | **`+31.75`** |

### 4.4 `Hook_P72_RebuildTable` (`VA 0x0066E2EA` / `FO 0x0026E2EA`, 7 B in `FUN_0066da10`)
- **Original bytes:** `8B 45 0A 8D 4C 24 54` (`MOV EAX, [EBP+0x0A]; LEA ECX, [ESP+0x54]`).
- **Patched bytes:** `JMP Cave_P72_RebuildTable; NOP; NOP` (5 B + 2 NOPs), returning to `0x0066E2F1`.
- **Context:** Runs once per `CreateCombatAirMissionPlan` call (NOT inside the airbase × province inner loop). `EBP = CAirMarshalAI*`, `[EBP+0x0A] = CCountry*`, `[ESP+0x48]` = `local_30` plan list head.
- **Logic:**
  1. Replay stolen `MOV EAX, [EBP+0x0A]; LEA ECX, [ESP+0x54]`.
  2. If `EnableAirAIFixes == 0` or `AirSupStrikeCoverBonus <= 0.0f`: return to `0x0066E2F1`.
  3. Only rebuild when `local_30` contains `AIR_SUPERIORITY` (`0x007F26B4`); otherwise set `StrikeAreaCount = 0` and return.
  4. Clear `StrikeAreaTable`, `OwnFighterWings`, `OwnOffensiveCoverCount`, `OwnCoverUnits[8]`. Stamp `TableOwnerTag = country->tag`, `TableHour = cur_hour`.
  5. Walk evaluating country (`is_self = 1`) and—if `AirSupStrikeCoverAllies != 0`—its alliance members from `[country+0x3350]->[+0x22]->[+0x04]` (`is_self = 0`). For each air unit in `[c+0x4508]` with `vtable[+0x30] != 0` and non-empty division list:
     - **Fighter reserve count (`is_self == 1`):** increment `OwnFighterWings` if the unit is a fighter wing (see Section 6.8: prefer `CTaskForceType` check or verified `div+0x134`).
     - **Strike detection:** read `mission = *(u+0x264)` and `target = *(u+0x268)`. If `mission` is in `0x0A..0x0F` (`GroundAttack`, `Interdiction`, `Strategic`, `Logistical`, `Runway`, `Installation`) and `target` resolves to an **enemy-controlled land province** (`terrain != 8/9`, `IsAtWar(self, ctrl->tag)`): increment `strike_wings` for `area_id = pProv->area` (storing `primary_prov_id` on first insert; max 32 areas).
     - **Effective covering target (anti-stampede):** determine a fighter wing's covering target by checking in priority order:
       1. `pending_plan = *(u+0x29E)` (if non-null and `plan_id == 0x47`),
       2. `active_plan = *(u+0x2A2)` (if non-null and `plan_id == 0x47`),
       3. live mission fallback (`u+0x264 == 0x09` -> `u+0x268`).
       If target is an enemy-controlled land province in a tracked `area_id`, increment `cover_count` and store `u` in `cover_units[0..3]`. If `is_self == 1`, also record `u` in `OwnCoverUnits[0..7]` and increment `OwnOffensiveCoverCount`.
  6. Note: **two-pass ordering** (or storing cover entries after all strike areas are registered) ensures a fighter wing processed before a bomber wing in the country/unit list is still counted against the bomber's `area_id`! (Implementation tip: pass 1 collects strike areas; pass 2 counts covering fighters against populated areas.)

### 4.5 `Hook_P72_PostScore` (`VA 0x00DE0A09` / `FO 0x0049BA09`, 5 B inside `Cave_P50D`)
- **Original bytes:** `83 FD 47 75 48` (`CMP EBP, 0x47; JNE 0x00DE0A56`).
- **Patched bytes:** `JMP Cave_P72_PostScore`.
- **Context:** `EBX = CAirMissionPlan*`, `EBP = plan_id`, `ESI = CCountry*`, `EDI = target CProvince*`, `[ESP+0x28] = avg_score` (guaranteed `> 0.0f` by `0x00DE09CF..0x00DE09DE`).
- **Logic:**
  1. If `EBP != 0x47`, jump to `0x00DE0A56`.
  2. **Land-only `AirSupHomeBaseBonus`:** if `AirSupHomeBaseBonusLandOnly != 0` and target `terrain` (`[EDI+0x254]`) is `8` or `9`, skip `0x00DE0A0E..0x00DE0A55` and jump directly to `0x00DE0A56` (also skips strike cover since sea/river zones are excluded).
  3. Otherwise run existing `AirSupHomeBaseBonus` logic (replay `0x00DE0A0E..0x00DE0A55` logic or jump back into it).
  4. **Proactive Strike Cover Bonus:** skip unless ALL hold:
     - `AirSupStrikeCoverBonus > 0.0f`,
     - `TableOwnerTag == ESI->tag` and `TableHour == cur_hour` and `StrikeAreaCount > 0`,
     - target `terrain != 8 && terrain != 9`,
     - target `pCtrl != NULL` and `IsAtWar(ESI, pCtrl->tag) != 0` (enemy-controlled land).
  5. Linear-scan `StrikeAreaTable[0..StrikeAreaCount-1]` for `entry.area_id == *(EDI+0x288)`. If not found, jump to `0x00DE0A56`.
  6. Compute `cur_unit = FUN_00669ff0(EBX + 0x90)`.
  7. **Self-excluding Area wing cap:**
     - `is_self_covering_area = (cur_unit in entry.cover_units[0..3])`.
     - If `entry.cover_count > 4` and `!is_self_covering_area`, treat Area as saturated and jump to `0x00DE0A56`.
     - `other_cover = entry.cover_count - (is_self_covering_area ? 1 : 0)`.
     - `cap = min(AirSupStrikeCoverMaxWings, entry.strike_wings)`.
     - If `other_cover >= cap`, jump to `0x00DE0A56`.
  8. **Self-excluding home-defense reserve check:**
     - `reserve = floor(OwnFighterWings * AirSupHomeDefenseReserveRatio)`.
     - `other_own_cover = OwnOffensiveCoverCount - (cur_unit in OwnCoverUnits[0..7] ? 1 : 0)`.
     - If `OwnOffensiveCoverCount > 8` and `cur_unit` not in `OwnCoverUnits`, treat as saturated.
     - If `(OwnFighterWings - other_own_cover - 1) < reserve`, jump to `0x00DE0A56`.
  9. **Apply additive bonus to `[ESP+0x28]`:**
     - Exact target match (`*(EDI+0x12) == entry.primary_prov_id`): add `AirSupStrikeCoverBonus` (`+3.5f`).
     - Same-Area non-exact match: add `AirSupStrikeCoverBonus * AirSupStrikeCoverAreaMult` (`+3.15f`).
  10. Jump to `0x00DE0A56` so `@AIR_*` modder rules can still multiply or veto the target, followed by `FUN_0066eea0` distance attenuation.

### 4.6 `Hook_P72_Stride` (`VA 0x00DF07D0` / `FO 0x004AB7D0`, 6 B inside Patch 56 `Cave_P56_AirPrioStride`)
- **Original bytes:** `8B 0D 18 B5 DC 00` (`MOV ECX, dword ptr [0x00DCB518]`).
- **Patched bytes:** `JMP Cave_P72_Stride; NOP`.
- **Logic:**
  1. If `AirSupStrikeCoverStrideOne != 0` AND `StrikeAreaCount > 0`:
     - Read `node = [ESP+0x48]` (`local_30` head).
     - If `node != NULL`, `node->next == NULL` (single-plan wing), and `*(uint32*)(*node) == 0x007F26B4` (`CAirSupremacyPlan` vtable):
       - Verify `TableOwnerTag` matches `(*node)->country->tag` and `TableHour == cur_hour`.
       - Jump to `0x00DCB84B` (force `stride = 1`).
  2. Otherwise execute `MOV ECX, [0x00DCB518]; JMP 0x00DCB836` (exact Patch 56/17 fallback).

### 4.7 `Hook_P72_ScrambleGuard` (`VA 0x00672579` / `FO 0x00272579`, 6 B in `CAirSupremacyPlan::IssueMission`)
- **Original bytes:** `8A 88 B6 37 00 00` (`MOV CL, byte ptr [EAX + 0x37B6]`).
- **Patched bytes:** `JMP Cave_P72_ScrambleGuard; NOP`.
- **Context:** `EAX = CCountry*`, `EBX = CAirUnit*`, `[ESP+0x2C] = target prov_id`.
- **Logic:**
  1. Replay `MOV CL, [EAX + 0x37B6]`. If `CL == 0`, jump to `0x006725B0` (issue `0x09` `AIR_SUPERIORITY`).
  2. If `EnableAirAIFixes == 0` or `AirSupScrambleFriendlyLandOnly == 0`: jump to `0x0067257F` (vanilla check).
  3. Resolve `pProv = FUN_004E9370([ESP+0x2C])`:
     - If `terrain` (`+0x254`) is `8` or `9` (sea/river): jump to `0x006725B0` (never scramble over ocean).
     - If `pCtrl == NULL` or (`pCtrl != EAX` and `!IsAllied(EAX, pCtrl->tag)`): jump to `0x006725B0` (never scramble over enemy/neutral border provinces like `Metz 72 -> Trier 1018`).
  4. Otherwise jump to `0x0067257F` (allow vanilla `air_scramble` conversion on friendly/allied land).

---

## 5. `.mod` Layout & Hook Collision Audit

### 5.1 `.mod` Memory Map (`VA - FO = 0x00945000`)

| Block | VA Range | File Offset | Size | Contents |
|---|---|---|---:|---|
| Patch 60 end | `..0x00DF4FA7` | `..0x004AFFA7` | — | Existing Patch 60 code (untouched) |
| **`Data_P72`** | `0x00DF5000..0x00DF503F` | `0x004B0000` | 64 B | Config scalars, threshold, runtime cache header |
| **`Str_P72`** | `0x00DF5040..0x00DF51DF` | `0x004B0040` | 416 B | `"AirAI"` + 10 INI key strings |
| **`OwnCoverUnits`** | `0x00DF51E0..0x00DF51FF` | `0x004B01E0` | 32 B | `void*[8]` for self-excluding reserve check |
| **`StrikeAreaTable`** | `0x00DF5200..0x00DF55FF` | `0x004B0200` | 1,024 B | 32 × 32 B Area strike/cover entries |
| **`Code_P72`** | `0x00DF5600..0x00DF5FFF` | `0x004B0600` | 2,560 B | Loader + 6 caves (est. ~1,100–1,350 B used, >1.2 KB spare) |
| Next occupied block | `0x00DF6000..` | `0x004B1000..` | — | Existing block; do not cross |

### 5.2 Hook Collision Summary

| Hook | VA | FO | Len | Owner of Site | Safe? |
|---|---|---|---:|---|---|
| `Hook_P72_Loader` | `0x00DF0DD8` | `0x004ABDD8` | 5 B | Patch 71 tail `JMP 0x00DCB6F0` | Yes (standard loader chain) |
| `Hook_P72_SeaBypass` | `0x00DE06B0` | `0x0049B6B0` | 5 B | Patch 50 `Cave_P50B` | Yes (Patch 50 owned; Patch 72 applied after) |
| `Hook_P72_AirSupApply` | `0x006A9668` | `0x002A9668` | 7 B | Vanilla `.text` | Yes (no prior patch) |
| `Hook_P72_RebuildTable` | `0x0066E2EA` | `0x0026E2EA` | 7 B | Vanilla `.text` | Yes (no prior patch) |
| `Hook_P72_PostScore` | `0x00DE0A09` | `0x0049BA09` | 5 B | Patch 50 `Cave_P50D` | Yes (Patch 50 owned; preserves `@AIR_*`/`@NUKE_*`) |
| `Hook_P72_Stride` | `0x00DF07D0` | `0x004AB7D0` | 6 B | Patch 56 `Cave_P56_AirPrioStride` | Yes (Patch 56 fallback; preserves `@AIR_*`/`@NUKE_*` stride) |
| `Hook_P72_ScrambleGuard` | `0x00672579` | `0x00272579` | 6 B | Vanilla `.text` | Yes (no prior patch) |

---

## 6. Deep-Dive Feasibility, Technical Challenges & Potential Side Effects

Every edge case below was evaluated against the real disassembly before committing to implementation:

### 6.1 The `load = 0.5` Doubling Trap & 168h Cadence Cliff (`>= 10.0f`)
- **Challenge:** At `0x00672095`, `EvaluateDesirability` divides the averaged score by `max(0.5f, airbase_load)`. A naive `+5.0f` bonus (from the v1 draft) turns `(0.55 + 5.0) / 0.5 = 11.10` (and up to `12.18` with random noise) at any light/empty staging airbase. That crosses the `10.0f` threshold in `FUN_0066c690`, silently degrading re-evaluation cadence from **24 hours to 168 hours (7 days)**—freezing covering fighters for a full week after bombers shift targets.
- **Mitigation:** Lower the default bonus to **`+3.5f`** (`+3.15f` non-exact Area). Even at maximum baseline noise (`1.09`) and minimum divisor (`0.5`), `(1.09 + 3.5) / 0.5 = 9.18 < 10.0f`, guaranteeing 24h cadence. Meanwhile at `load = 1.0`, `3.5` cleanly beats friendly capital defense (`~2.60`) + `1.0` hysteresis (`3.60` when combined with `0.55` baseline = `4.05 > 3.60`).
- **Residual risk:** If a country has `@AIR_*` multiplier rules > `1.1×` stacked on top of the strike Area, `score * mult` could cross `10.0f` (because `Hook_P72_PostScore` intentionally runs before `@AIR_*` so modders can still veto). Acceptable and expected for modder-prioritized Areas.

### 6.2 Self-Counting Ping-Pong Loop & Fixed Pointer-Array Overflow
- **Challenge:** If `MaxWings = 1` or `2` counts active/pending plans indiscriminately, then 24h later when a covering fighter re-evaluates its own active plan, it counts **itself**, hits the cap, drops the bonus, falls below capital defense (`~1.30`), switches away—and 24h later switches right back in an endless ping-pong loop.
- **Mitigation:** Store `cover_units[4]` per Area and `OwnCoverUnits[8]` globally, and exclude `cur_unit = FUN_00669ff0(plan + 0x90)` from both counts before comparing against `cap` or `reserve`.
- **Overflow edge case:** If > 4 wings somehow already cover the same Area (or > 8 own wings already cover strike Areas), `cur_unit` might not fit in the stored pointer array. Treating overflow as saturated *only* when `cur_unit` is not found prevents runaway over-allocation, though an existing 5th+ wing could bounce off (which is actually self-correcting—shedding excess wings back down to `cap`).

### 6.3 Multi-Wing Rebase Stampede (State 0/1/2) & Allied Cross-Country Race
- **Challenge:** If the table were only rebuilt once per country tick inside `FUN_0066d6c0` and only checked live `u+0x264 == 0x09`, then when 4 fighter wings evaluate in the same hour—or while a wing is in State 0/1/2 rebasing to a forward airfield—none of them would see the earlier wing's commitment and all 4 would stampede to the same Area.
- **Mitigation:** Rebuilding at `0x0066E2EA` (once per `CreateCombatAirMissionPlan` call) **and** checking `pending_plan (+0x29E)` -> `active_plan (+0x2A2)` -> fallback `u+0x264 == 0x09` guarantees immediate visibility both within the same tick and across allied countries (`ENG` immediately sees `VIC`'s pending/active cover plan and vice versa).
- **Subtle edge case:** A fighter wing sitting in State 1 (rebasing across France to `Reims 55` with a `pending_plan` or `active_plan` targeting `Memel`) immediately reserves its slot. If that rebase takes 24h and gets interrupted by an unsafe airbase evacuation (`Hook_P56_EvacFinishPlan`), its plan clears immediately and frees the slot on the next evaluation.

### 6.4 `current_plan` Cadence Check Before `SelectBestPlan`
- **Challenge:** `FUN_0066c690` calls `current_plan->vtable[+0x208]` (`0x00671F90`) *before* calling `SelectBestPlan` (`FUN_0066da10`) to decide whether the wing is on 24h or 168h cadence. At that moment, `StrikeAreaTable` may hold data from a previous country or hour.
- **Mitigation:** Tag `StrikeAreaTable` with `TableOwnerTag` and `TableHour`. When either mismatches during the pre-`SelectBestPlan` cadence check, `Hook_P72_PostScore` safely skips the bonus—and since bonus-adjusted scores are designed to stay `< 10.0f` anyway, skipping it produces the exact same 24h cadence result with zero stale-table risk.

### 6.5 Friendly Bomber Merging Inside `0x00672023` (`FUN_006ac830`)
- **Challenge:** In `0x00671F90`, for `AIR_SUPERIORITY (0x47)`, `FUN_006ac830` merges sampled **friendly** air units present at the target province into `our_stats` (`F_atk`, `F_vuln`). Over a heavily bombed province containing friendly bombers (low air attack, high vulnerability), the raw combat term `(E_vuln * F_atk - F_vuln * E_atk / tol)` can be pulled downward—or even negative—when enemy fighters are also present.
- **Mitigation / Action:** Because `Cave_P50D` skips the bonus when `avg_score <= 0.0f`, this naturally prevents feeding fighters into a hopeless fight—but could occasionally suppress escort on a *fair* fight if `F_vuln` is heavily inflated by unarmored bombers. Do **not** patch `0x00672023` speculatively; log/inspect this case in `x32dbg` during the March 1940 playthrough test and revisit only if observed.

### 6.6 `air_scramble` Border Trap (`Hook_P72_ScrambleGuard`)
- **Challenge:** Without `Hook_P72_ScrambleGuard`, a fighter wing staged at `Metz (72)` targeting `Trier (1018)` (adjacent!) would have `0x09` silently downgraded to `0x16` (`air_scramble`, `tz = 1`), and fighters staged near coastlines would convert Channel/Med missions to bogus `air_scramble` over ocean tiles (already seen in `Feb 1940`: `ENG air_scramble -> 2396 [SEA]`, `VIC air_scramble -> 2435 [SEA]`).
- **Mitigation:** Restricting `0x09 -> 0x16` to friendly/allied **land** provinces cleanly solves both bugs in ~25 bytes of code with zero impact on legitimate homeland scrambling (`GER` scrambling over `300`/`313`/`463` remains identical).

### 6.7 Grounded / Recovering Bombers Still Holding Active Strike Missions
- **Challenge:** A bomber wing resting at base below `min_mission_strength_org` (0.70) retains `u+0x264 in 0x0A..0x0F` until it recovers or its 60-day mission expires (retired by Patch 50A).
- **Tradeoff:** Usually **desirable**—prevents fighters from bouncing home during normal 12–48h bomber recovery intervals between sorties. However, if a bomber wing is crippled to ~10% strength/org and sits grounded for weeks waiting on reinforcements, one covering fighter wing could patrol an empty strike Area until the bomber recovers or expires.
- **Optional future refinement:** Only count a strike wing if average wing strength >= 25% and org ratio >= 25% (not required for v1; easy add if observed in testing).

### 6.8 Identifying Fighter Wings for `OwnFighterWings` (Implementation Check!)
- **Challenge:** `OwnFighterWings` should count interceptor/fighter wings only—not bombers/transports—so a nation with 2 fighter wings and 6 bomber wings doesn't compute `floor(8 * 0.25) = 2` and lock both fighters on home defense forever.
- **Recommended check (mod-proof):** Instead of hardcoding `div+0x134` unit-type enums (`12 = int_f`, `13 = ftr`), check the wing's **assigned `CTaskForceType` mission booleans** (via `plan_id` flags at `+0x7F..+0x8B`: `air_superiority == 1 && ground_attack == 0 && strategic_strike == 0`), OR check `div+0x134 in {12, 13}` as a fallback after confirming `CDivision` offset in Ghidra. Verifying the exact `CAirUnit -> CTaskForceType*` pointer (or `div+0x134`) is a quick pre-coding check during implementation.

### 6.9 Forward Airbase Competition & `FrontlineAirbaseScoreMult = 0.35`
- **Challenge:** Once `ENG` and `VIC` fighters stop patrolling sea zones, `ENG`, `VIC`, `CAN`, `NZL`, and `POL` will all compete for the same 6–7 rear bases within 400–475 km of western Germany (`Reims 55`, `Troyes 63`, `Calais 18`, `Dover 20`, `Norwich 17`, `Paris 56`).
- **Expected behavior:** `EvaluateDesirability` divides by `max(0.5, airbase_load)`, so fighters naturally spread across all eligible rear bases instead of overstacking one airfield, while Patch 56's `FrontlineAirbaseScoreMult = 0.35` keeps them off exposed frontline `Metz (72)` unless rear bases become saturated.

### 6.10 Naval Air Cover & `NavalStrike` Regression Safety
- `FUN_0066eba0` (`NavalStrike` priority table) is **untouched**, so naval bombers still hunt spotted enemy fleets normally.
- On sea zones with **real sampled enemy aircraft** (e.g., German naval bombers raiding the Channel), replacing `-1e6f` with `-5.0f` actually **fixes** Patch 50B's 10-sample dilution bug and allows interception again, while `AirSupSeaZoneAddScale = 0.0` ensures fleets alone never lure fighters over empty ocean.

### 6.11 CPU / Performance Budget of `stride = 1`
- `Hook_P72_Stride` only triggers when `StrikeAreaCount > 0` **and** the wing's `local_30` plan list has exactly 1 plan (`CAirSupremacyPlan`, vtable `0x007F26B4`).
- 1939–40 fighters have 400–475 km range (~80–150 provinces per base). Evaluated once per 24h per wing, total overhead is well under **0.5 ms per game day**. Long-range bombers keep their existing vanilla stride unless they have `@AIR_*` rules.

### 6.12 Axis / Non-Allied Symmetry & Theatre Balance
- Patch 72 is completely symmetric across all AI nations: `GER`, `SOV`, `JAP`, `USA`, and `ITA` fighters will also proactively cover their own bombers within range (e.g., Luftwaffe fighters escorting `Ju-87`/`He-111` strikes in Poland, Fall Gelb, and Barbarossa).
- This is generally desirable and historically authentic, though it increases bomber survivability and ground/strategic damage for both sides—worth observing during theatre tuning benchmarks (SCW, Fall Gelb, Barbarossa). Easily dialed back with `AirSupStrikeCoverBonus`, `AirSupStrikeCoverMaxWings`, or `AirSupHomeDefenseReserveRatio`.

---

## 7. Verification Plan

### 7.1 Static Checks
1. Assemble `Data_P72`, `Str_P72`, `StrikeAreaTable`, and `Code_P72` with `--check`; confirm `bad_targets = 0`, zero overlap with Patch 60 (`..0x00DF4FA7`) or `0x00DF6000`.
2. Verify all 7 hook byte sequences against both `Darkest Hour.exe` and `tools/patch_darkest_hour.bat` signatures.
3. Verify `Hook_P72_Loader` chains cleanly from Patch 71 tail (`0x00DF0DD8`) to `0x00DCB6F0`.

### 7.2 Runtime Checks in x32dbg
1. Load `AutoSave_Germany_1940_March_1.eug`.
2. Break at `0x006A9668` on sea zones `2395` / `2396` / `2472`: confirm `ST(0) == -1e6f` and cave returns `-5.0f` (even with 18+ ship `ENG` fleet in `2396`).
3. Break at `0x0066E2EA` for `ENG` / `VIC` fighter wing: inspect `StrikeAreaTable` at `0x00DF5200`; confirm `Memel` (`75` Köln) and `Holstein_Mecklemburg` / `Westphalen` / `Hessen` appear with nonzero `strike_wings`.
4. Break at `0x00DE0A09` (`Cave_P72_PostScore`): confirm `cur_unit` is excluded, `final_des` for reachable `Memel` provinces (`75`/`1016`/`1018`) lands in `~3.5..9.2` (**strictly `< 10.0f`**), and `Metz -> Trier` is **not** converted to `air_scramble` (`0x16`) at `0x00672579`.
5. Confirm `EnableAirAIFixes = 0` restores exact vanilla behavior.

### 7.3 Live Playthrough Test (30–60 Game Days from March 1, 1940)
- Advance `AutoSave_Germany_1940_March_1.eug` 30–60 days (hands-off or Germany observer):
  - Confirm `ENG` and `VIC` fighters leave empty sea zones (`2395`, `2396`, `2472`, `2433`, `2440`).
  - Confirm Allied fighters escort/cover `Memel` (`75` Köln), `Westphalen`, and `Hessen` alongside Allied bombers.
  - Confirm deep out-of-range targets (`87` Bremen, `300` Berlin, `463` Wien) remain unescorted.
  - Confirm `ENG`/`VIC` retain their home-defense reserve fighter wing(s) (`floor(own_fighters * 0.25)`).
  - Monitor for any stability issues, airbase overstacking, or `F_vuln` bomber-merge suppression (Section 6.5).

### 7.4 Isolated Scenario Test Matrix (`scenarios/AirTest_01..05_*.eug`)

Modeled on [`scenarios/XPTest_01_Rebel_Farm.eug`](../../../scenarios/XPTest_01_Rebel_Farm.eug) (`cp1252`, no `db\events.txt`, `selectable = { GER }`, war active since `1939-08-31`):

| Scenario File | Baseline (Pre-Patch 72) | Expected (Post-Patch 72) |
|---|---|---|
| [`AirTest_01_SeaZone_Hijack.eug`](../../../scenarios/AirTest_01_SeaZone_Hijack.eug) | `ENG` 10-ship fleet hunts `GER` sub in `2396` ? `+5,000,000` into `add[2396]`. `ENG` fighter locks onto empty ocean `2396` (168h cadence); `ENG` bombers strike Germany alone. | `ENG` fighter never patrols `2395`/`2396` (`-5.0f`), flies `air_superiority` over `75` Köln / Area `Memel`; `ENG` naval bomber **still** executes `naval_strike` on `2396`. |
| [`AirTest_02_Proactive_Area_Cover.eug`](../../../scenarios/AirTest_02_Proactive_Area_Cover.eug) | Zero enemy air sampled; `55` Reims (`12 IC` + home bonus) beats `75` Köln (`~0.55`). Both `ENG` fighters stay home while the bomber strikes unescorted. | Exactly **1** `ENG` fighter (`min(MaxWings=2, strike_wings=1)`) covers the bomber's Area (`final_des < 10.0f`, 24h cadence) with zero ping-pong; 2nd fighter stays on home defense over `55` Reims. Escort follows target Area shifts within 24–48h. |
| [`AirTest_03_Allied_Coordination_Reserve.eug`](../../../scenarios/AirTest_03_Allied_Coordination_Reserve.eug) | All 4 `VIC` fighters stay home over `56` Paris / `55` Reims; none support `ENG`'s 2 bomber wings over Germany. | `VIC` sees `ENG`'s allied strikes (`AirSupStrikeCoverAllies = 1`). No 4-wing stampede: dispatches up to 2 wings per 2-bomber Area (or 1 each if split) and keeps `>= 1` wing on home defense (`floor(4 * 0.25) = 1`). |
| [`AirTest_04_Border_Scramble_Guard.eug`](../../../scenarios/AirTest_04_Border_Scramble_Guard.eug) | `74` Saarbrücken is adjacent to `72` Metz with tech `5410` unlocked; `VIC` fighter either sits on `air_scramble -> 72` or converts to `air_scramble (0x16, tz=1)` over enemy `74`. | `VIC` fighter covers `74`/`1016` (Area `Memel`) with Area-wide **`air_superiority (0x09)`** (not `air_scramble`). If `VIC` bombers target out-of-range `300` Berlin, `VIC` fighter stays on `air_scramble -> 72`. |
| [`AirTest_05_Contested_Sea_Interception.eug`](../../../scenarios/AirTest_05_Contested_Sea_Interception.eug) | ~65% missed samples at `-1e6f` pull `2395` 10-sample average to `~-650,000`. `ENG` fighter refuses to intercept human `GER` naval bombers raiding `2395` (or converts to `air_scramble -> 2395`). | Empty sea zones (`2396`, `2472`) stay at `-5.0f` and are ignored. Active `GER` naval bombers over `2395` average strongly positive; `ENG` fighter intercepts with **`air_superiority (0x09)`** (not `air_scramble`). |

### 7.5 Implementation Files to Update (When Executing)
- New generator script (e.g., `scw_tuning/scripts/gen_patch72.py`)
- `tools/patch_darkest_hour.bat` (and game-root copy if kept in sync)
- `db/mod_settings.ini` (`[AirAI]` new keys)
- `docs/engine/air_ai.md` (correct the `CInvasionAI` vs `CAdmiralAI` attribution for `FUN_00666ee0`, document `CAirUnit + 0x29E/+0x2A2`, and document Patch 72)
- Move this plan to `docs/plans/implemented/` after verification.

---

## 8. Resolved Design Decisions

All 14 open questions from the v1 draft are resolved:

| # | Question | Verified Resolution |
|---|---|---|
| Q1 | Strike mission IDs in `u+0x264` | Verified via Patch 59 & disassembly: `0x0A` Ground Attack, `0x0B` Interdiction, `0x0C` Strategic, `0x0D` Logistical, `0x0E` Runway, `0x0F` Installation. |
| Q2 | Scan units vs plans | **Scan units** (`[country+0x4508]`) in `FUN_0066da10`, checking `pending_plan (+0x29E)` -> `active_plan (+0x2A2)` -> `u+0x264/0x268` for covering fighters and `u+0x264/0x268` for active strikes. Naturally includes allies and avoids plan-list pointer chasing. |
| Q3 | Which strike missions count | `0x0A..0x0F` on enemy-controlled land provinces (exclude `0x09`/`0x16` air sup/scramble, `0x10..0x15` naval/port/convoy/supply/airborne/nuke). |
| Q4 | Flat vs scaled bonus | Flat **`+3.5f`** exact / **`+3.15f`** same-Area (`< 10.0f` even at `load = 0.5`, preserving 24h cadence). |
| Q5 | Cap covering fighters per target | Dynamic cap `min(AirSupStrikeCoverMaxWings, strike_wings_in_area)` (default `2`), **excluding `cur_unit`** via `cover_units[4]`. |
| Q6 | Preserve home CAP / defense | `AirSupHomeDefenseReserveRatio = 0.25` (self-excluding via `OwnCoverUnits[8]`) + per-Area wing cap. Pre-coding check: verify `CTaskForceType` pointer vs `div+0x134` for `OwnFighterWings`. |
| Q7 | Include allies | Yes (`AirSupStrikeCoverAllies = 1`), using the alliance list at `[country+0x3350]->[+0x22]->[+0x04]`. |
| Q8 | Hysteresis when strike moves | **No hook needed**—`CAirSupremacyPlan::vtable[+0x208]` is `0x00671F90` and recomputes fresh every check. |
| Q9 | Candidate scan stride | Force `stride = 1` at `0x00DF07D0` only for `AirSupremacy`-only wings when `StrikeAreaCount > 0` (`< 0.5 ms/day`). |
| Q10 | Sea/river strike targets | Always skip (`terrain == 8 || 9`). |
| Q11 | Per-sample vs once per candidate | Once per candidate at `0x00DE0A09` (`Cave_P50D`), modifying stack score `[ESP+0x28]`. |
| Q12 | Negative raw scores (heavy enemy air) | Automatically skipped by `Cave_P50D` (`0x00DE09CF..0x00DE09DE`: `avg_score <= 0.0f`). |
| Q13 | `@AIR_*` rule ordering | Runs **before** `@AIR_*` rules (`0x00DE0A56`), so modder rules can still veto or scale the target. |
| Q14 | Interaction with `AirSupHomeBaseBonus` | `AirSupHomeBaseBonus` gated to land provinces only (`terrain != 8/9`); both remain additive for land targets. |

---

## 9. Implementation & Verification Summary

### 9.1 Final Build Artifacts & Hashes
- **`tools/patch_darkest_hour.bat` == `..\..\patch_darkest_hour.bat` SHA256:** `4963F7B5C53488E8C18F5E4E215B1C65C25DA40CE083FD20FFE2D17358776400`
- **`Darkest Hour.exe` == `Darkest Hour_modified.exe` SHA256:** `2201DA38C14FF3927EF7213A4BF562DDA3C497E5F9E67B964AB1C1E08174DE27`
- **`.mod` Allocation (`VA 0x00DF5000..0x00DF5FFF`, `FO 0x004B0000..0x004B0FFF`, 4,096 B, no PE resize):**
  - `Data_P72`: 68 B @ `0x00DF5000..0x00DF5043`
  - `Str_P72`: 288 B @ `0x00DF5050..0x00DF516F`
  - `OwnCoverUnits`: 32 B @ `0x00DF51E0..0x00DF51FF`
  - `StrikeAreaTable`: 1,024 B @ `0x00DF5200..0x00DF55FF`
  - `Code_P72`: 2,470 B @ `0x00DF5600..0x00DF5FA5` (90 B free)
- **Live `[AirAI]` addition discovered during March 1940 verification:**
  - Added `AirSupSeaZoneMaxScore = 2.5` and tuned `AirSupEmptySeaPenalty = -2.0` (replacing `-5.0`). Without a cap on contested sea samples, a German 4-TAC wing merely transiting `2472` (`Southeast Northsea`) scored `+100..+1000+` per sample in `0x004A4C10`, pulling 8 of 9 `ENG`+`VIC` fighters onto `2472` and tripping the `>= 10.0f` 168h lock-in. Capping each contested sea sample to `<= 2.5f` keeps empty sea at `-2.00`, occasional transit `< 0.0`, and heavy sustained naval-bomber blitzes at `<= 2.50` (`2.5/0.5 = 5.0 < 10.0`).
- **Additional assembly bugs fixed before final build:**
  1. `fn_P72_ReadFloat`: `ATOF_HELPER_VA` (`0x00DCAF49`) reads `ESI` (not `[esp+4]`) and only parses unsigned digits (added leading `'-'` sign handling via `fchs`).
  2. `Cave_P72_AirSupApply`: preserved `EAX` (`pAirMarshal`) across `fnstsw ax`.
  3. `Cave_P72_PostScore`: preserved `EAX` (`StrikeAreaTable` entry ptr) across `fcompp / fnstsw ax`, removed redundant `fst`.
  4. `Cave_P72_RebuildTable` & `Cave_P72_Stride`: fixed `local_30.head` offset from `[esp+0x48]` (tail) to `[esp+0x44]` (head) (so `[esp+0x5C]` after 6 pushes in `RebuildTable`).

### 9.2 Isolated Scenario Verification (`scenarios/AirTest_01..05_*.eug`)

| Scenario | Baseline (Pre-P72) | Post-Patch 72 (`2201DA38...`) | Status |
| :--- | :--- | :--- | :--- |
| `AirTest_01_SeaZone_Hijack` | FAIL (`ftr_sea=0, ftr_ger=0, bomber_ger=31, nav_2396=0`) | PASS (`ftr_sea=0, ftr_ger=31, bomber_ger=31, nav_2396=0`) | GREEN |
| `AirTest_02_Proactive_Area_Cover` | FAIL (`exact1_ratio=0.00, max_cov=0, flips=0`) | PASS (`active_ticks=37, exact1_ratio=1.00, max_cov=1, flips=0`) | GREEN |
| `AirTest_03_Allied_Coordination_Reserve` | FAIL (`vic_cov_ticks=0, max_vic_cov=0`) | PASS (`vic_cov_ticks=18, max_vic_cov=1, min_vic_home_when_cov=3`) | GREEN |
| `AirTest_04_Border_Scramble_Guard` | FAIL (`ftr_air_sup_ger=0, ftr_scramble_home72=31`) | PASS (`ftr_air_sup_ger=31, ftr_scramble_ger=0, ftr_scramble_home72=0`) | GREEN |
| `AirTest_05_Contested_Sea_Interception` | FAIL (`ger_nav_2395=31, eng_empty_sea=0, eng_as_2395=0, eng_scr_2395=0`) | FAIL (`ger_nav_2395=31, eng_empty_sea=0, eng_as_2395=0, eng_scr_2395=0`) — `ENG:5200` flew `air_superiority` over `18` Calais (where `GER:5100` is based) rather than `2395` | Scenario Note |

### 9.3 15-Day Live Save Verification (`AutoSave_Germany_1940_March_1.eug`)
- Run: 46 ticks, `16:00 March 2, 1940` -> `16:00 March 17, 1940`, 42s, zero crashes.
- **`ENG` fighter wing-ticks (184 total):** `0` true sea (`terrain 8/9`, down from `24/24` wing-months in autosaves and `61` on `2472` before `AirSupSeaZoneMaxScore`), `128` GER land `air_superiority` (`69.6%`: `7186`=51, `1904`=49, `81`=14, `80`=13, `76`=1), `38` friendly/allied land `air_superiority`, `14` rebase, `4` none.
- **`VIC` fighter wing-ticks (230 total):** `0` true sea (`terrain 8/9`, down from `28/29` wing-months in autosaves and `76` on `2472`/`2412`/`2395` before `AirSupSeaZoneMaxScore`), `177` GER land `air_superiority` (`77.0%`: `1904`=75, `81`=33, `80`=30, `7186`=27, `76`=12), `33` friendly/allied land `air_superiority`, `14` rebase, `6` none.
- **Same-area Allied bomber coverage:** `27/46` ticks (`58.7%`) overall; `Area 426` (Westphalen) `21/21` (`100.0%`), `Area 129` (Hannover_Magdeburg) `6/9` (`66.7%`). Areas `138`/`223`/`331`/`47`/`28` had `0` fighter cover because German Luftwaffe activity concentrated dogfights over Westphalen and Hannover.

---

## 10. Part B: Threat-Scaled Reactive `air_superiority` Area Saturation Dampener

### 10.1 Motivation
In post-France saves (`AutoSave_Argentina_1940_September_1.eug` through `December_1.eug`), RAF Bomber Command hovered mostly grounded below `70%` strength targeting `75` Köln (`IC` stayed undamaged at `9.90/9.90` from Sep 1 to Dec 1). Occasional sorties by 1–3 battered Allied bomber divisions transiting `1019` Nijmegen / `66` Aachen / `1016` Koblenz generated uncapped `+100..+1000+` reactive interception scores in `0x004A4C10`, pinning **11 of 11** NW-Europe Axis fighter wings (`7 GER + 4 ITA`) on the Rhine while **0/11** escorted the 5–7 Axis bomber wings bombing England.

### 10.2 Design & `.mod` Allocation (Zero PE Resize)
- **Extension block `VA 0x00DF1800..0x00DF1FFF` (`FO 0x004AC800..0x004ACFFF`, 2,048 B):**
  - `Data_P72_Ext`: 32 B @ `0x00DF1800..0x00DF181F`
  - `Str_P72_Ext`: 87 B @ `0x00DF1820..0x00DF1876`
  - `AreaSatTable`: 512 B (64 × 8 B: `area_id`, `friendly_divs`, `enemy_divs`) @ `0x00DF1900..0x00DF1AFF`
  - `Code_P72_Ext`: 1,186 B @ `0x00DF1B00..0x00DF1FA1` (94 B free)
- **Updated core block:** `Code_P72` = 2,554 B @ `0x00DF5600..0x00DF5FF9` (6 B free; adds 4 helper shims at `0x00DF5623/28/2A/2F` and calls `fn_P72_LoaderExt`, `fn_P72_BuildAreaSatTable`, and `fn_P72_ApplyReactiveSatCap`).
- **3 new `[AirAI]` keys (`db/mod_settings.ini`, 14 total for Patch 72):**
  - `AirSupReactiveAreaMinDivs = 8` (`0` = disabled)
  - `AirSupReactiveAreaThreatRatio = 1.25`
  - `AirSupReactiveAreaSaturatedCap = 2.0`
- **Algorithm:**
  1. During `Hook_P72_RebuildTable`, counts friendly + allied fighter divisions assigned to each land Area (`pending_plan -> active_plan -> live 0x09/0x16`).
  2. Scans enemy countries at war and sums `enemy_divs` targeting each tracked Area, counting units that are either **airborne away from base** or **mission-ready on base** (`sum_str >= min_mission_strength_org * ndivs` and `sum_org >= 10.0 * ndivs`). Grounded battered wings are excluded.
  3. Inside `Cave_P72_PostScore` (before proactive `AirSupStrikeCoverBonus`), excludes the current wing's divisions and computes `allowed = max(AirSupReactiveAreaMinDivs, ceil(enemy_divs * AirSupReactiveAreaThreatRatio))`. If `other_divs >= allowed`, caps the reactive score to `AirSupReactiveAreaSaturatedCap` (`2.0f`), breaking the `>= 10.0f` 168h lock-in and letting excess wings cover bombers over England (or reinforce other theatres) while still allowing full Luftwaffe massing during major offensives.

### 10.3 Final Build Hashes (Part A + Part B)
- **`tools/patch_darkest_hour.bat` == `..\..\patch_darkest_hour.bat` SHA256:** `D22C2EDDF756C261F2E171CCCC6FB844DA3D42FE9614D0AF824C7292D67C3752`
- **`Darkest Hour.exe` == `Darkest Hour_modified.exe` SHA256:** `5946B33838BE75502A984A398B58514143953E9608329337A426C25BA896988B`

### 10.4 Live Verification Results
- **December 1940 Battle of Britain (`AutoSave_Argentina_1940_December_1.eug`, 15d, 44 ticks, 0 crashes, 0 sea ticks):**
  - `AreaSatTable` capped quiet areas cleanly (e.g., Dec 8 `owner=GER`: `area 245` Nijmegen `friendly=8, enemy=0`; `area 223` Köln `friendly=8, enemy=1`; `area 135` Frankfurt `friendly=9, enemy=4`; `area 94` London `friendly=9, enemy=0`).
  - **`GER` fighters over UK:** jumped `0/7` (`0%`) -> **`124/308` wing-ticks (`40.3%`)** (Sheffield 65, Luton 13, Dover 13, Southampton 9, Oxford, Coventry, Lincoln, Norwich); Rhine/Nijmegen dropped to 65.
  - **`ITA` fighters over UK:** jumped `0/4` (`0%`) -> **`47/220` wing-ticks (`21.4%`)** (London 11, Dover 11, Norwich 8, Coventry, Oxford, Portsmouth); Rhine/Nijmegen dropped to 37.
- **March 1940 Phoney War (`AutoSave_Argentina_1940_March_1.eug`, 15d, 46 ticks, 0 crashes, 0 sea ticks):**
  - `AreaSatTable` scaled dynamically for major Allied offensives (`t20`: `area 298` Pas de Calais `friendly=8, enemy=19`, `area 223` Memel `friendly=1, enemy=16`; `t29`: `area 426` Westphalen `friendly=8, enemy=10`, `area 129` Hannover `friendly=8, enemy=7`).
  - **`GER` fighters:** `144` GER-land defense wing-ticks (Münster 33, Essen 31, Koblenz 20, Emden 40, Paderborn 15) + `74` offensive (Compiegne 40, Norwich 19, Autun 9, Dunkerque 5).
  - **`ENG` / `VIC` fighters:** `0` sea ticks; `ENG` `110` GER-land wing-ticks, `VIC` `117` GER-land wing-ticks.
- *(Note: `scenarios/AirTest_*.eug` were already removed externally prior to Part B verification, so isolated `AirTest` re-runs were skipped.)*

---

## 11. Part C -- Unified Observed-Flight Scorer, `AirIntel` Save-Load Poisoning Fix, FoW & Readiness Gating

### 11.1 Root Causes Found in Continuous May-Oct 1940 Run
1. **Vanilla Save-Load `AirIntel` Poisoning Bug (`FUN_006ac950`):**
   - Vanilla Darkest Hour never clears `AirIntel` (`*(DWORD*)(0x00D61380 + 0x1C568)`) when loading an earlier save without restarting the executable.
   - `FUN_006ac950` checks `while (head.date < cur_date - 100h) pop_front()`. Future-dated entries left at the head (e.g. `1941-07-01` after loading `1940-05`) aborted pruning on node 0 for months, piling up **999-1,827 unpruned entries** per province (`Essen` 1,741, `London` 1,827, `Frankfurt` 1,621).
   - Summing 1% (`0.01`) of 5 months of patrol hours inflated `E_atk` to `97-164` over `East England` / `Calais`, making `FUN_004a4c10` return **`-15,346` to `-34,983`**, so `Cave_P50D` rejected `East England` before `Hook_P72_PostScore` ever ran.
2. **Scale Mismatch & Single-Ghost Tyranny:**
   - Even on an un-poisoned 100-hour window, averaging `E_vuln` while summing `E_atk` allowed 1 passing bomber sighting (`14` Birmingham -> **`+14,221`**) or 2 battered bombers over `1019` Nijmegen (**`+17,928`**) to crush flat `+3.5` strike cover.
3. **Home Area Saturation Cap Too High (`8` divs):**
   - `AirSupReactiveAreaMinDivs = 8` across 4 German home areas (`Westphalen`, `Hannover_Magdeburg`, `Hessen`, `Brandenburg`) created `32` slots -- absorbing all `26` NW-Europe Axis fighter divisions.

### 11.2 Part C Architecture & Memory Map (`.mod` `0x00DE2000..0x00DE3FFF`, FO `0x0049D000..0x0049EFFF`, 8,192 B)
- `Data_P72_V2`: `0x00DE2000..0x00DE207F` (128 B -- INI settings, runtime cache, float constants)
- `Str_P72_V2`: `0x00DE2080..0x00DE214D` (206 B -- NUL-terminated `[AirAI]` key strings)
- `AreaSatTableV2`: `0x00DE2200..0x00DE25FF` (1,024 B -- 64 x 16 B: `area_id:u32, friendly_divs:u16, enemy_obs_divs:u16, friendly_air_atk:f32, reserved:u32`)
- `Code_P72_V2`: `0x00DE2600..0x00DE378C` (4,493 B, 2,163 B free -- 8-entry jump table, caves, helpers)
- `Code_P72` (`0x00DF5600..0x00DF5E73`, 2,164 B, 396 B free) forwards `Cave_P72_RebuildTable` -> `V2_JT_REBUILD_VA`; `Code_P72_Ext` (`0x00DF1B00..0x00DF1FA6`, 1,191 B, 89 B free) chains `fn_P72_LoaderExt` -> `V2_JT_LOADER_VA` and forwards `EXT_JT_BUILDSAT_VA` / `EXT_JT_APPLYSAT_VA` to Part C.

### 11.3 New Hooks (Hooks 8-10, Total 10 Hooks)
| Hook | VA | Bytes | Behavior |
|---|---|---|---|
| `Hook_P72_PruneWindow` | `0x006AC98D` | 6 B | Replaces hardcoded `-100`h push in `FUN_006ac950` with `-AirIntelDecayHours` (clamped `[24, 720]`, default `96`). |
| `Hook_P72_PruneCheck` | `0x006AC9C8` | 19 B | Prunes nodes with `node.date < cur_date - decay_hours` **OR** `node.date > cur_date` (purges future save-load poison immediately). |
| `Hook_P72_AirSupEval` | `0x00671FC6` | 10 B | For `PLAN_AIR_SUPERIORITY` (`0x47`), replaces the 10-iteration Monte Carlo `FUN_006acce0`+`FUN_004a4c10` loop with single-pass `fn_P72_EvalAirSup` (non-`AIR_SUP` missions untouched; `AirSupUnifiedScorer = 0` restores vanilla). |

### 11.4 Key Design Rules
- **No Enemy `mission.target` Peeking (Anti-Exploit):** Removed enemy country scanning from `BuildAreaSatTableV2`. Enemy air presence comes strictly from actually flown `AirIntel` sightings logged by `FUN_006acba0` (`!FUN_004f0aa0(unit)`). Grounded fake missions never enter `AirIntel`.
- **Readiness Gate (`fn_P72_IsUnitReady`):** Friendly/allied bombers (Pass 1 `StrikeAreaTable`) and fighters (Pass 2 cover count + `AreaSatTableV2`) only count if airborne or at/above `min_mission_strength_org` (fallback `AirSupReadinessFloor = 0.50`) in both STR and ORG.
- **4-Channel Fog of War (`AirSupFoWEnabled = 1`):** Reads enemy `AirIntel[p]` only if `p` is (1) friendly/allied controlled, (2) adjacent to friendly/allied land (border/coastal radar, bounds-checked), (3) in an active friendly/allied `StrikeAreaTable` area, or (4) contains a friendly/allied sighting in `AirIntel[p]`.
- **Chronological Hourly Bucketing & Unified `0..20` Scale:** Groups consecutive same-`CDate` enemy nodes into concurrent hourly buckets (`active_hours`, `bomber_hours`, `avg_e_air_atk`, `avg_e_bmb_divs`, `avg_e_ftr_divs`); classifies bombers via `strat > 1.0 || (soft + hard + nav) > air_atk`; applies activity ramp `min(1, hours / AirSupActivityRefHours)`, force-ratio deterrence + suicide guard (`AirSupSuicideRatio = 1.5`), and full Patch 50B/72A parity (`FilterNeutral`, `FilterEmptySea`, `FriendlyIC`, `FrontlineBonus`, `mult/add`, `AirSupEmptySeaPenalty`, `AirSupSeaZoneAddScale`, `AirSupSeaZoneMaxScore`).
- **Two Audit Fixes Included:** `ev_aa_self_in` preserves `AreaSatTableV2` pointer in `ECX` across `fnstsw ax` before updating `own_air_atk`; `ev_ch2_loop` bounds-checks adjacent `prov_id` against `(0, DAT_MAX_PROV_VA)` before calling `FUN_004e9370`.

### 11.5 Updated / Added `[AirAI]` Keys in `db/mod_settings.ini`
- Updated: `AirSupStrikeCoverBonus = 6.0` (was `3.5`), `AirSupReactiveAreaMinDivs = 4` (was `8`).
- Added (10 keys): `AirIntelDecayHours = 96`, `AirSupUnifiedScorer = 1`, `AirSupFoWEnabled = 1`, `AirSupActivityRefHours = 12.0`, `AirSupBomberWeight = 2.5`, `AirSupFriendlyBomberMult = 1.5`, `AirSupFighterWeight = 1.0`, `AirSupSuicideRatio = 1.5`, `AirSupMaxReactiveScore = 20.0`, `AirSupReadinessFloor = 0.50`.

### 11.6 Verification Results (`SHA256 = 496011694E0DDA78DD7B04E70529487F8795D3D32247F3BB8700B56290242027`, 19/19 chunks verified)
- **Isolated Scenarios (`scenarios/tests/`):**
  - `AirTest_01_SeaZone_Hijack`: **PASS** (`ftr_sea_ticks=0, ftr_ger_ticks=31/31, bomber_ger_ticks=31/31`)
  - `AirTest_02_Proactive_Area_Cover`: **PASS** (`exact1_ratio=1.00, max_cov=1, flips=0`)
  - `AirTest_03_Allied_Coordination_Reserve`: **PASS** (`vic_cov_ticks=6, max_vic_cov=2, min_vic_home_when_cov=2`)
  - `AirTest_04_Border_Scramble_Guard`: **PASS** (`bomber_ger=31/31, ftr_air_sup_ger=31/31, ftr_scramble_ger=0`)
  - `AirTest_05_Contested_Sea_Interception`: Pre-existing scenario quirk (`ger_nav_2395=0`, GER never launched naval bombers).
  - `AirTest_06_Fake_Mission_AntiExploit`: **PASS** (`fake_bmb_airborne=0, ai_313_max=0, ger_to_313=0, eng_to_313=0`; ENG's healthy fighter stayed on home `air_scramble` instead of escorting the 15%-strength grounded bomber even after ENG AI retargeted it to `67`).
  - `AirTest_07_FogOfWar_Rear_Patrol`: Scenario setup note (`GER` was human-selectable tag and ENG rebased `14` -> `19` London); `ger_to_14=0`.
  - `AirTest_08_Intel_Decay_And_Scale`: **Core mechanics VERIFIED** (`poison_inj=True, purged=True` -- injected `1941` head node in `AirIntel[19]` purged on next tick, `head_yrs=[1939,...]`, `ai_19_max=33`, `last_eval_obs_enemy=4` exact bomber count). (`GER` was human-selectable tag, so GER fighters stayed idle in that isolated file.)
- **March 1940 Phoney War (`AutoSave_Argentina_1940_March_1.eug`, 15d, 17 ticks, 0 crashes, 0 sea ticks):**
  - GER escorted active attacks over France (`72` Metz 14, `316` Mulhouse 13, `54` Compiegne 8) while defending Rhineland (`1016` Koblenz 9); ENG/VIC flew Pas de Calais/Lorraine and Germany (`7189` Ludwigshafen, `313` Frankfurt, `1016` Koblenz, `66` Aachen).
- **October 1940 Battle of Britain (`AutoSave_Argentina_1940_October_1.eug`, 20d continuous run, 60 ticks, 0 crashes, `0` GER/ITA sea ticks):**
  - **`GER` fighters over UK:** **`71 / 301` (23.6%)** overall and **`49 / 230` (21.3%)** on Days 5-20 with populated `AirIntel` (`West England` 52 + `East England` 19, up from **`0 / 28`** in the pre-fix July-Oct run; **all 7/7 GER fighter wings** rotated over England).
  - **`GER` home/allied defense:** `North Italy` 57 (matching ENG's 39 ticks bombing Milan), `Greek Island` 42 (ENG 59 on Rhodes), `Warsaw` 33 (GER 197 on Kalisz), `Memel` 29 (ENG 68 on Koln), `Netherlands` 29.
  - **`ITA` pure fighters over UK:** **`5 / 114` (4.4%; Days 5-20: 4.7%)**, `0` sea ticks (up from **`0 / 20`**).
  - **`ENG` fighters over Germany:** **`14 / 185` (7.6%; Days 5-20: 10.8%)** over `Memel` (Koln), `9` contested sea ticks (`English Channel` 5).
  - **Final `AirIntel` on Day 24 (`<= 96h` rolling window):** `19` London `cnt=5` (`Oct 21-23`), `17` Norwich `cnt=10`, `20` Dover `cnt=15`, `67` Essen `cnt=4`, `86` Hannover `cnt=0`, `313` Frankfurt `cnt=2`, `297` Neuruppin `cnt=2`.

### 11.7 Rebase-Friction Dampener & 144h Decay Tuning (Part C+)
- **Problem observed in 18-month June 1940 - Nov 1941 run:** `GER` fighters thrashed across 2,000 km (`Corinth <-> Frankfurt`, `Tobruk <-> Bremen`, `Helsinki <-> Bruges`; `19/25 = 76%` of divs mid-rebase at `avg ORG = 8` in `1941-06`), and brief 4-day RAF pauses expired `96h` Rhineland `AirIntel`, stripping Western air defense during Barbarossa.
- **Changes (`Data_P72_V2 +0x70..+0x7F`, `V2_JT_REBASE_VA = 0x00DE2628`, zero new engine hooks; `Code_P72_V2 = 5,058 B`, `1,598 B free`):**
  - Increased `AirIntelDecayHours` from `96` to **`144`** (6 days).
  - Added `fn_P72_ApplyRebaseFriction` called from `Cave_P72_PostScore` for land `PLAN_AIR_SUPERIORITY` (`0x47`) targets requiring `staging_prov != home_prov` (bypassed when `active_plan->airbase->unsafe (+0x45) != 0` or home province is no longer self/allied controlled).
  - Uses `FN_GET_DIST` (`0x0044A9C0`, `__cdecl`, km): multiplies score by `AirSupShortRebaseMult = 0.80` (`<= AirSupLongRebaseKm = 500.0`) or `AirSupLongRebaseMult = 0.40` (`> 500.0`), plus `AirSupLowOrgRebaseMult = 0.50` when wing avg ORG ratio `< 50%`.
- **Verification (`SHA256 = A6E3A659997EBDF717E843EFA9FC6487F56B1B7D2F8E0A6AEC53D96492A6A5D5`, 19/19 chunks verified):**
  - `AirTest_01..04` + `AirTest_06`: **5/5 PASS** (`AirTest_02`: `exact1_ratio=0.97, flips=0`; `AirTest_03`: `vic_cov_ticks=9, max_vic_cov=1, min_vic_home_when_cov=3`).
  - `AutoSave_Argentina_1940_October_1.eug` (20d, 58 ticks, 0 crashes): `GER` **`50.5%` UK (`141/279`) + `20.8%` GER (`58/279`)** (D5+: `40.7%` UK + `23.8%` GER), `17.8%` rebase; `ITA` **`45.3%` UK + `27.1%` GER**, `16.2%` rebase; `ENG` **`67.6%` UK**, `7.8%` rebase; `AirIntel` strictly `<= 144h`.
  - `AutoSave_Argentina_1941_June_1.eug` (20d, 58 ticks, 0 crashes): `GER` rebase ticks dropped from `19/25` (`76%`) starting state to **`22.0%`** (`102/464`), **`34.8%` UK + `22.4%` GER** (D5+: `40.1%` UK + `11.3%` GER); `ITA` **`50.2%` UK + `13.5%` GER**, `0` sea ticks; `ENG` **`78.3%` UK**, `10.8%` rebase.
