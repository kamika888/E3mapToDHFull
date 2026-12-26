# Patch 56 - Airbase Evacuation Fixes, Frontline Airbase Avoidance, `@NUKE_*` Priorities & Overrun Air Unit Mode

**Status:** Implemented & Verified (2026-12-26). Bundled in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) and game-root `patch_darkest_hour.bat`; generator in `scw_tuning/scripts/gen_patch56.py` (`299` insns, `code=987B @ 0x00DF0400..0x00DF07DB`, `data=28B @ 0x00DF0000`, `str=122B @ 0x00DF0100`, `10` hooks, `bad_targets=0`).
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, current baseline Patch 55).
**Active Binary SHA256 (`Darkest Hour.exe` == `Darkest Hour_modified.exe`):** `E9D71906EE3C84A4223DF9B719D75C75200B0EEB3D4298AE9226EFB10B64529A`.

---

## 1. Motivation & Verified Root Causes

### 1.1 Mid-War Airbase Captures (`iter_25_shoulder_fix` SCW Audit)
During SCW run `iter_25_shoulder_fix`, SPR captured SPA's entire 3-wing bomber force (`[4712:66994]` *2a Región Aérea*) in August 1936, SPA captured SPR's entire 3-wing fighter force (`[4712:67265]` *1a Región Aérea*) in March 1937, and SPA recaptured the bomber group in September 1938 — despite Patch 50's `FixUnsafeAirbaseEvacuation = 1`.

Tracing the monthly saves and `combat_duration.csv` identified five compounding causes:
1. **Civil-war intact capture (`FUN_004e8f50` @ `0x004E909E`):** When an airbase province falls, grounded enemy air wings are checked via `FUN_0049ed40` (shared `regular_id` at `CCountry + 0x1185a`). Normal wars destroy them (command `0x35`); civil wars like `SPA <-> SPR` capture them intact (command `0xA8`).
2. **`FUN_0066d190` retreating/moving-out garrison blind spot (`0x0066D229`):** Once land combat ends in defeat, `prov + 0x1AA` clears. `FUN_0066d190` then checks `prov + 0x1C2` for *any* `IsLandUnit()` without checking `retreat` (`+0x17B`) or empty movement path (`+0x22E->vtable[+8]()`). Retreating or leaving garrisons (e.g., `XLVI Cuerpo` sitting in Granada `350` with `retreat = yes` after SPR won a 94h battle on `1936-07-29 20:00`) reset `CAirbase + 0x45 = 0` (**SAFE**), cancelling evacuation and letting new wings rebase straight into a doomed airfield.
3. **`0.80f` combat progress threshold too late (`0x0066D1F2`):** Airbases under active ground attack at `0.00..0.79` remained marked SAFE (`+0x45 = 0`).
4. **Two Patch 50E / vanilla `FUN_0066c690` defects:**
   - Vanilla's "already evacuating to a safe base" guard (`0x0066CB2F..0x0066CB3D`) only applied when `plan_id == 0x44 (IDLE)`, allowing combat evacuation plans to be repeatedly overwritten/thrashed before landing.
   - `Cave_P50E_UnsafeEvac` (`0x00DE0C22`) jumped directly to `0x0066CBC3` without calling `current_plan->FinishPlan()` (`vtable +0xCC`), leaving the unsafe active plan alive until a later tick.
5. **Zero frontline airbase avoidance (`FUN_0066eea0`):** Air Marshal AI preferred closer bases via `10000 / (dist + 10000)` and never penalized staging at frontline airbases (`CAirMarshalAI + 0x2715A`).

*(Note: Granada `350` in `1936_08.eug` was confirmed **not** to be a Patch 54 contradiction — `XLVI Cuerpo` had `retreat = yes` with a stale pre-defeat `attack -> 3201` mission block after losing the 94-hour battle for `350`.)*

### 1.2 Nuclear Strike Priority Rules (`TestSave9.eug` Live `x32dbg` Audit)
When testing `@NUKE_PROV:1188=100.0` in `Mods\Darkest Hour Light\scenarios\save games\TestSave9.eug`, live `x32dbg` memory showed `CurTag` (`0x00DE0034`) = `0` and `Data_P50_AirPrioCount` (`0x00DE0E00..0x00DE0F7F`) = all zeros:
1. **No `NUKE_STRIKE` boolean in `CTaskForceType::Parse`:** Patch 50D's `@AIR_*` blocks could not scope specifically to `plan_id = 0x4D` (`NUKE_STRIKE`).
2. **Patch 50D missed `FUN_0066a980`:** Patch 50D only hooked `FUN_0066b150` (mid-game AI-switch reload), missing `FUN_0066a980` (the `CTaskForceManager` constructor called on scenario start and savegame load, which initializes the AI timestamp so `FUN_0066af70` never invokes `FUN_0066b150`).
3. **Random province skipping bypassed priorities:** With `CandidateRandomSkipMax = 10`, `FUN_0066da10` (`0x0066E3FB -> 0x00DCB830`) skips `1 + rand() % 10` (~82% of in-range provinces) *before* `EvaluateDesirability` (`Cave_P50D3`) runs, so prioritized provinces could still be randomly skipped.

---

## 2. Memory Layout & Hook Inventory

Allocated in free `.mod` space after Patch 55 (`0x00DED5BC..0x00DF9000`, no PE resize):
- `DATA_VA = 0x00DF0000` (`28` B used, `0x00DF0000..0x00DF00FF` reserved)
- `STR_VA  = 0x00DF0100` (`122` B used, `0x00DF0100..0x00DF03FF` reserved)
- `CODE_VA = 0x00DF0400` (`987` B used @ `0x00DF0400..0x00DF07DB`, `0x00DF0400..0x00DF1FFF` reserved)
- **Loader chain:** Retargets Patch 55's loader tail `jmp 0x00dcb6f0` at `0x00DECE36` -> `Loader_P56_ReadConfig` (`0x00DF04D0`) -> `0x00DCB6F0`.

| Hook Name | Hook VA | Size | Expected Pre-Patch Bytes | Target Cave | Role |
|---|---|---:|---|---|---|
| `Hook_P56_LoaderChain` | `0x00DECE36` | 5 B | `e9 b5 e8 fd ff` *(P55 tail)* | `0x00DF04D0` | Loads Patch 56 INI keys |
| `Hook_P56_OverrunAirMode` | `0x004E909E` | 6 B | `8b 45 06 8b cf 50` | `0x00DF0534` | `[Engine] OverrunAirUnitMode` (0/1/2) |
| `Hook_P56_AirbaseCombat` | `0x0066D1F2` | 6 B | `d8 1d f8 0e 7f 00` | `0x00DF056F` | `[AirAI] AirbaseUnsafeCombatProgress` |
| `Hook_P56_AirbaseGarrison` | `0x0066D229` | 9 B | `8b 08 8b 11 ff 52 28 84 c0` | `0x00DF0597` | Ignore retreating/moving-out garrisons in `FUN_0066d190` |
| `Hook_P56_EvacGuardAny` | `0x0066CB2F` | 15 B | `8b 07 8b cf ff 90 e8 01 00 00 83 f8 44 75 23` | `0x00DF05E0` | Protect any non-`IDLE` safe-base evacuation plan |
| `Hook_P56_EvacFinishPlan` | `0x00DE0C22` | 8 B | `84 db 0f 85 99 bf 88 ff` *(P50E)* | `0x00DF061D` | Call `current_plan->FinishPlan()` on unsafe airbase |
| `Hook_P56_FrontlineBase` | `0x0066EEA0` | 6 B | `51 a1 6c 19 dc 00` | `0x00DF0638` | `[AirAI] FrontlineAirbaseScoreMult` |
| `Hook_P56_NukeAirPrio` | `0x00DE08A3` | 6 B | `61 68 ba 00 00 00` *(P50D2)* | `0x00DF06D8` | Parse `@NUKE_AREA:` / `@NUKE_PROV:` / `@NUKE_REG:` |
| `Hook_P56_InitTaskForces` | `0x0066AA16` | 6 B | `8b ba cc 02 00 00` | `0x00DF0755` | Delegate `FUN_0066a980` -> `FUN_0066b150` on load |
| `Hook_P56_AirPrioStride` | `0x00DCB830` | 6 B | `8b 0d 18 b5 dc 00` *(P17)* | `0x00DF0790` | Force `stride = 1` when country has `@AIR_*`/`@NUKE_*` rules |

---

## 3. Feature Specifications

### 3.1 `[Engine] OverrunAirUnitMode` (`0x004E909E`)
- `0` *(default)*: Vanilla retail behavior (capture intact only for civil wars / matching `regular_id` via `FUN_0049ed40`; destroy otherwise).
- `1`: Always destroy overrun enemy air units (allied air units spared via `FUN_0044a690`).
- `2`: Always capture overrun enemy air units intact via command `0xA8` (allied air units spared via `FUN_0044a690`).
- Out-of-range values are clamped to `0`.

### 3.2 Airbase Evacuation Hardening (Gated by `EnableAirAIFixes` & `FixUnsafeAirbaseEvacuation`)
1. **`AirbaseUnsafeCombatProgress` (`0x0066D1F2`, default `0.25f`, clamped `[0.00, 1.00]`):** Replaces hardcoded `0.80f` (`0x007F0EF8`); `0.00` flags any active land combat as unsafe.
2. **Stationary Garrison Filter (`0x0066D229`):** Inside `FUN_0066d190`'s land-unit loop, skips retreating divisions (`[unit + 0x17b] != 0`) and moving-out divisions (`CPath::IsEmpty() == 0`). Stationary units (including `support_defense`/`support_attack`) still count as defending.
3. **Non-`IDLE` Evacuation Guard (`0x0066CB2F`):** Removes vanilla's `plan_id == 0x44` restriction so any active plan whose staging airbase is safe (`[edi + 0x8c] -> +0x45 == 0`) is protected from thrashing while rebasing out.
4. **Immediate `FinishPlan()` (`0x00DE0C22`):** Calls `current_plan->FinishPlan()` (`vtable +0xCC`) inside Patch 50 `Cave_P50E_UnsafeEvac` whenever `bl != 0` and `edi != NULL` before queuing the replacement plan.

### 3.3 `[AirAI] FrontlineAirbaseScoreMult` (`0x0066EEA0`, default `0.35f`, clamped `[0.00, 1.00]`)
Wraps `FUN_0066eea0` (shared across all 15 air plans). When `EnableAirAIFixes != 0`, `M < 1.0f`, and the staging airbase is flagged frontline in `CAirMarshalAI + 0x2715A + prov_id * 4`:
- Normal (`M > 0.0001f`): returns `(dist + 10000.0) / M - 10000.0`, multiplying the final plan score by exactly `M`.
- Hard avoid (`M <= 0.0001f`): returns `1.0e9f` (~`1e-5x` score, last-resort only if no rear airbase exists).

### 3.4 Retail-Safe `@NUKE_*` Priorities, Load Fix & Exhaustive Stride
- **`@NUKE_PROV:` / `@NUKE_AREA:` / `@NUKE_REG:` (`0x00DE08A3`):** Hooks Patch 50D2's fallback to recognize the three prefixes (lengths `11`, `11`, `10`), always setting bit 6 (`0x0040`, `NUKE_STRIKE` `0x4D - 0x47 = 6`) plus any extra mission booleans, then reuses Patch 50D2's `id=mult` parser (`0x00DE08C7`), shared 10-rule-per-country cache (`0x00DE1100`), and `Cave_P50D3` evaluator (negative multiplier = `-1e6f` veto).
- **Scenario/Save Load Fix (`0x0066AA16`):** Delegates `FUN_0066a980` (`CTaskForceManager` constructor) directly to `FUN_0066b150` when `EnableAirAIFixes` and `EnableTaskForceAirPriorities` are enabled, ensuring both `@AIR_*` and `@NUKE_*` rules are parsed at scenario start and savegame load.
- **Auto-Exhaustive Stride (`0x00DCB830`):** Hooks Patch 17's stride cave inside `FUN_0066da10` to force `stride = 1` (0% random province skipping) whenever the active country has `Data_P50_AirPrioCount[tag] > 0`.

```text
# Place AFTER real taskforcetype blocks inside air_marshal = { ... }
taskforcetype = {
    name         = "@NUKE_PROV:1188=100.0,1358=-1.0"
    desiredratio = 0
}
taskforcetype = {
    name         = "@NUKE_AREA:1185=2.5"
    desiredratio = 0
}
taskforcetype = {
    name         = "@NUKE_REG:1185=1.5"
    desiredratio = 0
}
```
*(Same retail-safety invariants as `@AIR_*`: `desiredratio = 0`, all `*weight` fields omitted, placed after real `taskforcetype` blocks.)*

---

## 4. INI Configuration (`db/mod_settings.ini`, `Latin-1`)

| Section | Key | Default | Range | Description |
|---|---|---:|---|---|
| `[Engine]` | `OverrunAirUnitMode` | `0` | `0/1/2` | `0`=retail civil-war capture, `1`=always destroy enemies, `2`=always capture enemies |
| `[AirAI]` | `AirbaseUnsafeCombatProgress` | `0.25` | `[0.00, 1.00]` | Land combat progress above which an airbase is marked unsafe (vanilla `0.80`) |
| `[AirAI]` | `FrontlineAirbaseScoreMult` | `0.35` | `[0.00, 1.00]` | Score multiplier for staging at a frontline airbase (`1.00`=vanilla, `0.00`=avoid) |

---

## 5. Verification Summary (2026-12-26)
- **Static check:** `python scw_tuning/scripts/gen_patch56.py --check` -> `299 insns, code=987B @ 0x00DF0400..0x00DF07DB, data=28B, str=122B, hooks=10, bad_targets=0`.
- **Capstone audit:** Verified all 10 hook sites and cave instructions (`Cave_P56_OverrunAirMode`, `Cave_P56_AirbaseCombat`, `Cave_P56_AirbaseGarrison`, `Cave_P56_EvacGuardAny`, `Cave_P56_EvacFinishPlan`, `Cave_P56_FrontlineBase`, `Cave_P56_NukeAirPrio`, `Cave_P56_InitTaskForces`, `Cave_P56_AirPrioStride`).
- **Patcher & binary verification:** `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat` byte-identical, `PS_SYNTAX_ERRORS = 0`, `-Verify` exit `0`, `Darkest Hour.exe` == `Darkest Hour_modified.exe` (`SHA256 = E9D71906EE3C84A4223DF9B719D75C75200B0EEB3D4298AE9226EFB10B64529A`).
- **Live functional verification:** User confirmed Patch 56 behavior in `Darkest Hour Light` (`TestSave9.eug`) matches expectations.
- **Note:** Extended 5-run SCW benchmark batch is queued separately as a post-verification soak check (not required for implementation verification).
