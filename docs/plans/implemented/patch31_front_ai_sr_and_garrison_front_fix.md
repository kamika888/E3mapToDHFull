# Patch 31: Front AI Strategic Redeployment, Cross-Area Front Garrison Override Fix & Domestic Front Recapture Guard

**Status:** Implemented (Patch 31).

## Executive Summary

**Patch 31** introduces three toggleable AI improvements in `db/mod_settings.ini` (`[AI]`):

1. **`FrontAILoopAStratRedeploy = 1`**: Allows `CFrontAI::MoveUnitsToFront` (Loop A interior redeployments at `0x0068416F` and Loop B pass 1 empty-frontline fills at `0x0068439D`) to use Strategic Redeployment via `CAI::ShouldStrategicRedeploy` (`0x006AC380`) when eligible, eliminating multi-month overland marches across large theaters (e.g. `JAP` units walking north-south across China despite `strat_redeploy_threshold = 7`). Evacuating STEM salient units (`EvacQuota > 0`) are strictly exempt and always march on foot.
2. **`FixCrossAreaFrontGarrisonOverride = 1`**: Fixes `CGarrisonAI::UpdateGarrisons` (`0x0068C899`) where retail compared each `CFrontAI`'s primary `GetArea()` (`0x0068A080`) against the evaluated `CArea*`. Merged multi-area fronts span multiple `CArea`s, causing `CGarrisonAI` on border areas outside the front's first province's area (e.g. `JAP` Indochina `{7027, 2949}` bordering `695` `CHI`) to count `0` friendly front defenders and falsely compute a `2 * enemy_divs` garrison deficit that sucked troops from Central China into `7027`.
3. **`GuardDomesticFrontRecapture = 1`**: Extends Patch 24's front recapture guard to domestic front capture sites in `CMilitaryAI::UpdateFronts` (`0x00694851`, `0x00694955`) and `CMilitaryAI::BalanceFrontsAndGarrisons` (`0x00695FF4`), preventing over-capped `CFrontAI`s (at or above `effective_max_front_ratio * FrontReinforceRatioMultiplier`) from reclaiming `CGarrisonAI` or newly arrived unassigned SR divisions off domestic frontline tiles (breaking the `7027 -> 2949 -> 674 -> 7027` roundabout while keeping `7027` as a staging port).

---

## Engine Findings & Architecture

### 1. Front AI Loop A / Loop B Pass 1 Strategic Redeployment (`0x00DD863C`)
- Retail `CFrontAI::MoveUnitsToFront` only called `CAI::ShouldStrategicRedeploy` (`0x006AC380`) in Loop B's final pass (`0x00684F17`), whereas Loop A (`0x0068416F`) and Loop B pass 1 (`0x0068439D`) called `CMilitaryAI::MoveUnit` (`0x006AAFF0`) directly.
- Shared helper `fn_P31_TryFrontStratRedeploy` (`0x00DD863C`) enforces:
  1. `[0x00DD8500] != 0` (`FrontAILoopAStratRedeploy`).
  2. STEM salient protection: skips SR if STEM is active (`[0x00DCBAB0] == 1`) and `byte [g_pGraphTable + loc + 0x42000] != 0`.
  3. Retail `CAI::ShouldStrategicRedeploy(pUnit, dest_prov_id)` (`0x006AC380`) checks tech/access/supply depot/speedup/`strat_redeploy_threshold`/`max_redeploying`.
  4. On approval: increments `[pFrontProv + 0x0C]` in Loop A, removes `pUnit` from local `CUnitList` `[ebp - 0xC4]` via `vtable+0x18` (`0x00457E80`) before freeing `CLandUnit*`, removes `pUnit->m_Id` from `[pFrontAI + 0xC8]` (`m_ReservedUnits`) without touching `[ebp - 0x1C]`, and invokes `CCountry::StrategicRedeploy` (`0x0045FED0`), skipping the post-move `[pFrontProv + 0x44]` append (`jmp 0x006841EF` in Loop A; `jmp 0x006843BB` in Loop B pass 1).
  5. **In-Transit SR Accounting (`0x00DD8910`, hooked at `0x00683C1D`)**: Because `CCountry::StrategicRedeploy` removes divisions from `CFrontAI->m_Units` into `CCountry::m_listStrategicRedeployment`, `Cave_P31_FrontCountInTransitSR` walks `m_listStrategicRedeployment` (`[pCountry + 0x451C]`) before Loop A / Loop B and increments `[pFrontProv + 0x0C]` for each en-route division whose destination (`[pDiv + 0x14C]`) matches a `CFrontProvince` in `CFrontAI->m_FrontProvinces`, preventing `CFrontAI` from repeatedly queuing surplus SRs to the same high-priority province.

### 1B. STEM Allied-Territory Telemetry (`0x00DD8AA0` & `0x00DD8B20`)
- Relaxed STEM's telemetry writer (`0x00DCFE37`) and telemetry update guard (`0x00DCF14F`) from `pProv->m_pController == pCountry` to also allow allied front leaders (e.g. `JAP` operating on `U87`/`MEN` soil) to record telemetry into `+0x80000` / `+0x4C000` for `stem_debug.csv`, while preserving any row already claimed by the domestic controller.

### 2. Cross-Area Front Garrison Override Fix (`0x00DD8744`)
- At `0x0068C899`, `CGarrisonAI::UpdateGarrisons` sums front divisions covering `pArea` (`ebx`, `[ebp - 0x3C]`) before evaluating the border-defense floor `2 * enemy_divs - friendly_divs` (`0x0068CA00`).
- `Cave_P31_GarrisonFrontAreaMatch` (`0x00DD8744`) runs `CFrontAI::GetArea(edi)` (`0x0068A080`); if that does not equal `ebx`, it walks `pArea->m_Provinces` (`[ebx + 0x2C]`) and matches if any `CProvince` has `m_pFrontAI` (`[pProv + 0x4A8]`) equal to `edi`.

### 3. Domestic Front Recapture Guard (`0x00DD8780`–`0x00DD890B`)
- Helper `fn_P31_ShouldBlockFrontCapture(eax = CCountry*, ecx = CFrontAI*) -> al` (`0x00DD8780`):
  - Enforces a safety floor allowing capture whenever `present_divs < front_prov_count`.
  - Computes `effective_max_front_ratio` identically to Patch 24 (`[CAI + 0xE0]` * `1.25` when facing human, else `CAI::GetMaxFrontRatio` via primary enemy tag) and blocks capture (`al = 1`) when `current_ratio >= effective_max_front_ratio * FrontReinforceRatioMultiplier` (`0x00DD6210`).
- Hooked at:
  - `0x00694851` (`Cave_P31_UpdateFrontsGuard1_Floor` -> `Cave_P31_UpdateFrontsGuard1`): guards domestic province unit capture for `CGarrisonAI`-owned units.
  - `0x00694955` (`Cave_P31_UpdateFrontsGuard2`): guards adjacent domestic frontline capture for `CGarrisonAI`-owned units.
  - `0x00695FF4` (`Cave_P31_BalanceUnassignedGuard2`): guards `BalanceFrontsAndGarrisons` assignment of unassigned/newly arrived SR units onto domestic front provinces.
  - **`MinFrontTileDivisions` Per-Tile Floor (`0x00DD8B98`)**: Shared helper `fn_P31_TileNeedsFrontDivs` counts non-retreating `CFrontAI` divisions physically standing on the tile (`pProv->m_Units` @ `0x1C2`); if `< MinFrontTileDivisions` (INI `[AI]`, default `1`, `0` = disabled), capture is unconditionally allowed at `0x00695FF4`, `0x00694851`, and Patch 24's allied recapture guard (`0x00DD6530`).

---

## Memory Map & Hook Sites (`.mod` `0x00DD8500`–`0x00DD890B`, 1,036 bytes)

| Component | VA / File Offset | Size | Description |
|---|---|---|---|
| **Data Block** | `0x00DD8500` / `0x00493500` | 12 B | 3 `u32` INI toggles (`FrontAILoopAStratRedeploy`, `FixCrossAreaFrontGarrisonOverride`, `GuardDomesticFrontRecapture`) |
| **INI Key Strings** | `0x00DD8520`–`0x00DD858B` | 108 B | Null-terminated `[AI]` key names |
| **`Cave_P31_Init`** | `0x00DD8600` / `0x00493600` | 58 B | Parses `[AI]` toggles via `fn_P24_ReadIntINI` (`0x00DD63BB`), chains to `0x00DCB0C0` |
| **`fn_P31_TryFrontStratRedeploy`** | `0x00DD863C` / `0x0049363C` | 196 B | Shared Loop A / Loop B pass 1 SR helper |
| **`Cave_P31_LoopAStratRedeploy`** | `0x00DD8700` / `0x00493700` | 32 B | Loop A SR wrapper |
| **`Cave_P31_LoopB1StratRedeploy`** | `0x00DD8720` / `0x00493720` | 35 B | Loop B pass 1 SR wrapper |
| **`Cave_P31_GarrisonFrontAreaMatch`** | `0x00DD8744` / `0x00493744` | 59 B | Multi-area `CFrontAI` matcher for `CGarrisonAI` |
| **`fn_P31_ShouldBlockFrontCapture`** | `0x00DD8780` / `0x00493780` | 226 B | `FrontReinforceRatioMultiplier` ratio check helper |
| **`Cave_P31_UpdateFrontsGuard1`** | `0x00DD8864` / `0x00493864` | 62 B | Domestic on-front capture guard |
| **`Cave_P31_UpdateFrontsGuard2`** | `0x00DD88A4` / `0x004938A4` | 62 B | Domestic front-adjacent capture guard |
| **`Cave_P31_BalanceUnassignedGuard`** | `0x00DD88E4` / `0x004938E4` | 40 B | Unassigned arrival front capture guard |
| **Hook: INI Chain** | `0x00DD789E` / `0x0049289E` | 5 B | `jmp Cave_P31_Init` (replaces `jmp 0x00DCB0C0`) |
| **Hook 1A** | `0x0068416F` / `0x0028416F` | 5 B | `jmp Cave_P31_LoopAStratRedeploy` |
| **Hook 1B** | `0x0068439D` / `0x0028439D` | 5 B | `jmp Cave_P31_LoopB1StratRedeploy` |
| **Hook 2A (SIG31)** | `0x0068C899` / `0x0028C899` | 11 B | `jmp Cave_P31_GarrisonFrontAreaMatch` + 6 NOPs |
| **Hook 2B-1** | `0x00694851` / `0x00294851` | 7 B | `jmp Cave_P31_UpdateFrontsGuard1_Floor` + 2 NOPs |
| **Hook 2B-2** | `0x00694955` / `0x00294955` | 7 B | `jmp Cave_P31_UpdateFrontsGuard2` + 2 NOPs |
| **Hook 2B-3** | `0x00695FF4` / `0x00295FF4` | 5 B | `jmp Cave_P31_BalanceUnassignedGuard2` |
| **`Cave_P31_FrontCountInTransitSR`** | `0x00DD8910` / `0x00493910` | 91 B | Counts `CCountry::m_listStrategicRedeployment` divisions into `[pFrontProv + 0x0C]` |
| **Hook 1C (SR-in-Transit)** | `0x00683C1D` / `0x00283C1D` | 6 B | `jmp Cave_P31_FrontCountInTransitSR` + 1 NOP |
| **`Cave_P31_StemTelemetryAllowAllied`** | `0x00DD8AA0` / `0x00493AA0` | 113 B | Allows allied front leaders to write STEM telemetry rows (skips if domestic controller already claimed) |
| **Hook 2C (STEM Telemetry)** | `0x00DCFE37` / `0x0048AE37` | 15 B | `jmp Cave_P31_StemTelemetryAllowAllied` + 10 NOPs |
| **`Cave_P31_StemGuardAllowAllied`** | `0x00DD8B20` / `0x00493B20` | 69 B | Allows allied front leaders owning the `+0x4C000` telemetry slot to update STEM telemetry |
| **Hook 2D (STEM Guard)** | `0x00DCF14F` / `0x0048A14F` | 12 B | `jmp Cave_P31_StemGuardAllowAllied` + 7 NOPs |
| **`MinFrontTileDivisions` Data & Key** | `0x00DD850C`, `0x00DD8590` | 4 B + 22 B | `[AI] MinFrontTileDivisions` (`u32`, default `1`) and INI key string |
| **`Cave_P31_Init2` & Hook** | `0x00DD8B70`, `0x00DD8635` | 28 B + 5 B | Reads `MinFrontTileDivisions` from `db/mod_settings.ini`, chains to `0x00DCB0C0` |
| **`fn_P31_TileNeedsFrontDivs`** | `0x00DD8B98` / `0x00493B98` | 129 B | Returns `al=1` when tile has `< MinFrontTileDivisions` non-retreating `CFrontAI` divisions |
| **`Cave_P31_BalanceUnassignedGuard2`** | `0x00DD8C20` / `0x00493C20` | 36 B | Exempts under-floor front tiles from unassigned capture block |
| **`Cave_P31_UpdateFrontsGuard1_Floor`** | `0x00DD8C50` / `0x00493C50` | 33 B | Exempts under-floor front tiles from domestic garrison capture block |
| **`Cave_P31_AlliedGuardFloor` & Hook** | `0x00DD8C80`, `0x00DD6530` | 38 B + 7 B | Exempts under-floor allied front tiles from Patch 24 allied recapture block |

---

## Verification

- `Darkest Hour_modified.exe` patched cleanly and verified with `patch_darkest_hour.bat -Verify` (all 32 signatures passing, `SHA256 = 1CD5D96A24DB992BE87F13EC8BF27A56243D1CAEB56056DF09F72225D614C0FB`).
- Active `Darkest Hour.exe` was locked by the running game process during update; closing the game and re-running `patch_darkest_hour.bat` applies the update to `Darkest Hour.exe`.
