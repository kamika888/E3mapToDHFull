# Patch 27: Non-Belligerent Province Flip Prevention & Stranded Land Unit Redeployment

**Status:** Implemented (Patch 27).

## Executive Summary

**Patch 27** fixes the Darkest Hour retail bug where land armies belonging to countries **not in a state of actual war** with a province's current controller cause province control to flip back and forth every hour--damaging installations, wiping resources, and permanently inflating belligerence on both sides--instead of leaving province control intact and sending stranded non-belligerent troops to their owner's Strategic Redeployment (SR) pool.

This covers all three observed situations:
1. **Not-in-war puppet/master/ally** (reproduced in `scenarios/save games/autosave.eug`, May 12, 1937 13:00, province `5627`: owned by `MEN`, controlled by `CHI`, with `JAP` `Dai 53 Gun` and `CHI` armies stationary inside).
2. **Countries at war with an active Non-Aggression Pact (ceasefire)** (`CDiplomacy::HasNAP` `+0x36` at `0x005861E0`, which causes `CCountry::IsAtWarWith` at `0x0044B280` to return `0`).
3. **Expeditionary forces** where the operational controller (e.g., `USA` with military access through Soviet-controlled East Germany holding allied/puppet expeditionary armies, or pro-Soviet `POL` troops in the Western zone) has access while the originator country does not:
   - While lent, expeditionary forces strictly obey their **operational controller's** (`[pUnit + 0x248]`) diplomatic relations and access rights without flipping province control.
   - As soon as they revert to native control without their own access rights, the next hour tick repatriates them to their owner's SR pool.
   - If a lent unit ever becomes stranded itself (e.g., the operational controller loses access), `0x005B9EC1` (`GetOriginCountry()` `0x00522770`) returns all divisions to their true originator's SR pool rather than stealing them.

---

## Verified Root Cause Analysis

### 1. Why Province Control Flips Every Hour (`0x005AFDE4` -> `0x004E8B50`)

Every hour, `CCombatManager::UpdateUnitInProvince` (`0x005AFDE4`-`0x005AFE54`) runs for every stationary, non-retreating, non-fighting land army in a province:

```cpp
CCountry* pClaimant = pProv->DetermineController(pArmy->m_pCountry); // 0x004E8B50
pProv->TryCaptureBy(pClaimant);                                      // 0x004E8F50 -> cmd 0x7C
```

Inside `CProvince::DetermineController` (`0x004E8B50`), there are **two retail bypasses** of its own `IsAtWarWith` guard:
- **Bypass A (`0x004E8BD8`-`0x004E8D41`)**: Even when `!pArmyCountry->IsAtWarWith(pProv->m_pController)`, if any adjacent province is controlled by `m_pController` and `pArmyCountry` shares an alliance (`+0x3350`) with `pProv->m_pOwner`, it returns `pProv->m_pOwner`. In `autosave.eug`, `5627` is owned by `MEN` and controlled by `CHI`; `JAP` shares an alliance with `MEN` and is at peace with `CHI`, so `DetermineController(JAP)` returns `MEN`, flipping `5627` back to `MEN`. On the next hour, `CHI` flips it back to `CHI`.
- **Bypass B (`0x004E8E01`-`0x004E8E46`)**: Whenever `pArmyCountry` shares an alliance with `pProv->m_pOwner` (which also matches `pArmyCountry == pProv->m_pOwner` under a Non-Aggression Pact, where `CCountry::IsAtWarWith` returns `0`), it jumps straight to `0x004E8E46`, skipping the `IsAtWarWith` guard at `0x004E8E27`.

Each flip calls `CProvince::SetController(pNew, bCombatCapture=1)` (`0x004E7300`), which damages installations, wipes province resources, and adds `+delta` belligerence to the new controller while subtracting only `0.75 * delta` from the old controller (`+0.25 * delta` permanent net belligerence added per cycle).

**Design choice (`0x004E8B50` left untouched)**: Legitimate peaceful-handover callers `0x004E5AE4` (`CProvince::DailyTick`) and `0x004803AA` (`CChangeControllerCommand`) rely on `DetermineController(m_pController)` returning `m_pOwner` when allied, and post-battle capture (`0x004BA712`) also uses `0x004E8B50`. Gating only at the hourly army-capture call site (`0x005AFE3E`) stops all non-belligerent flipping without risking regressions in peaceful handovers or combat resolution.

### 2. Why Stranded Land Troops Never Enter the SR Pool (`0x0051F731` -> `0x005B9E5B`)

Darkest Hour **already implements** hourly stranded-unit eviction inside `CUnit::Update` (`0x0051F731`-`0x0051F965`), gated by `IsHost()` (`0x0051F344`). When triggered, it synchronously dispatches **Command `0x36`** (`0x00521230` -> `0x00565BC0` -> handler `0x005B9DE6`), whose native body (`0x005B9E6D`-`0x005BA099`) loops through every division, calls `pOriginCountry->AddDivisionToForcePool(div, 0)` (`0x0045E830`, Command `0x6D`), and enqueues `CDeleteUnitCommand` (`0x41`, vtable `0x7E5370`, via `0x00565CA0`, identical to `0x0051E396` and `0x004955D0`).

However, retail Command `0x36` silently aborts **100% of the time for mobile land units**:
- At `0x005B9E5B`, it calls `pUnit->CanEnterProvince(pCurProv)` (`0x005216C0`) passing the unit's **own current province** and aborts (`jne 0x5ba09c`) if it returns `1`.
- Inside `CanEnterProvince` (`0x005218BA`-`0x005218D8`), the non-enemy fallback rule checks:
  ```cpp
  if (pUnit->GetCurrentProvince()->m_pController == pTargetProv->m_pController)
      return true; // intended to let stranded units march across a foreign country to exit
  ```
- Because `pTargetProv == pCurProv`, `pCtrl == pCtrl` is **identically true** for every non-garrison land unit, cancelling Command `0x36` every single hour (only 0-speed garrisons or invalid-move units ever fell through).

---

## Second-Pass Risk Audit & Safeguards

A second-pass audit of all callers and edge cases identified five critical safeguards required to keep Patch 27 minimal and crash-free:

1. **Air & Naval Units Strictly Untouched (Critical Catch)**:
   - `0x0051F731` also processes **air units** (`0x0051F821`), which also dispatch Command `0x36` (`0x005B9DE6`). An air wing flying over a neutral province has `[pUnit + 0x0C]` set to the overflown province rather than its home airbase (`[+0x212]`), so letting `0x005B9E6D` run for air units could yank flying bombers into the SR pool.
   - **Safeguard**: Both Hook 2 (`0x0051F731`) and Hook 3 (`0x005B9E3D`) check `IsLandUnit` (`vtable + 0x28 == 1`) first and fall back to **100% vanilla code** for all air and naval units.

2. **Remove Bogus `m_pOwner->IsAtWarWith` Blocker (`0x0051F798`-`0x0051F7BE`)**:
   - Vanilla blocks eviction if the unit is at war with `pProv->m_pOwner`, even when it is NOT at war with `pProv->m_pController` (e.g., third-party occupation or NAP ceasefire). Legal presence depends only on `pProv->m_pController`.

3. **Land-Unit Safety Guards**:
   - Never evict a land unit if any of the following hold:
     - Dead / deleted (`byte [pUnit + 0x17D] != 0`)
     - Already queued for deletion (`byte [pUnit + 0x184] != 0`)
     - Empty corps (`[pUnit + 0x26] == NULL`)
     - Embarked on a ship (`dword [pUnit + 0x176] != 0`)
     - Retreating (`byte [pUnit + 0x17B] != 0`)
     - In active combat (`CombatList.Count(&pUnit->0x11C)` via `vtable + 0x04 != 0`)

4. **Null-Deref Fix & `[+0x184]` Ordering**:
   - `0x005B9E3D` previously dereferenced `[edx + 0x0C]` without checking `pUnit != NULL`; Hook 3 checks `edx == NULL -> abort (0x005BA09C)`.
   - Set `byte [pUnit + 0x184] = 1` inside Hook 3 (right before entering `0x005B9E6D`), **not** before dispatching Command `0x36`. That ensures Hook 3's re-validation never rejects itself on `[+0x184] == 1` and `[+0x184]` is never left stuck at `1` if Command `0x36` aborts.

5. **Complete Access Legality Rules (Operational Controller Scope)**:
   - Using operational controller `pCountry = [pUnit + 0x248]`, a land unit is legally allowed on land province `pProv` if ANY of the following hold:
     1. `pCtrl == NULL` or `pCtrl == pCountry`
     2. `pCtrl->IsAtWarWith(pCountry->tag)` (`0x0044B280`, which returns `1` for partisans `REB = 0x157` and `0` for active NAPs)
     3. `pCountry->HasFriendlyAccess(pProv, 0)` (`0x004A3020`: own land, military access from `pCtrl`, `pCtrl` is puppet of `pCountry`, or shared alliance)
     4. `pCountry->m_pDiplomacy->m_MasterTag == pCtrl->tag` (puppet standing on its own master's territory--missed by `0x004A3020`)
     5. `pUnit->GetOriginCountry() == pCtrl` (`0x00522770`: expeditionary force standing on its own originator's territory, matching `0x00522AE7`)

6. **Same-Tick Capture Ordering**:
   - Inside `CUnit::Update` (`0x0051D770`), `UpdateUnitInProvince` (`0x005AFD90`, Hook 1) runs before `0x0051F731` (Hook 2), and `TryCaptureBy` (`0x004E8F50`) executes Command `0x7C` synchronously (`0x00565BC0`). Legitimate wartime captures therefore update `m_pController` before Hook 2 runs, preventing false eviction on the tick a province is captured.

---

## Architecture & Memory Map (Patch 27)

Placed in `.mod` section after Patch 26 (`0x00DD6C9A`; `9,061` bytes free through `0x00DD8FFF`), starting at **`0x00DD6D00`** (file offset **`0x00491D00`**).

### Data Block (`0x00DD6D00`-`0x00DD6D3F`, 64 bytes, File Offset `0x00491D00`)

| VA | Type | Default | Purpose / INI Key |
|---|---|---|---|
| `0x00DD6D00` | `u32` | `1` | `[Engine] FixStrandedNonBelligerentUnits` (`1` = enabled, `0` = vanilla) |
| `0x00DD6D08` | `ascii` | `"Engine"` | INI section name |
| `0x00DD6D10` | `ascii` | `"FixStrandedNonBelligerentUnits"` | INI key name (31 bytes incl. NUL) |

### Code Block (`0x00DD6D40`-`0x00DD6F30`, 496 bytes, File Offset `0x00491D40`)

- **`0x00DD6D40` (`Cave_P27_Init`)**:
  - Chained from Patch 26's INI init tail (`0x00DD6C57`, replacing `jmp 0x00DCB0C0`).
  - Reads `[Engine] FixStrandedNonBelligerentUnits` via `GetPrivateProfileStringA` (`[0x00DCAAEC]`), parses `'0'`/`'1'` into `[0x00DD6D00]`, and chains to `0x00DCB0C0`.
- **`0x00DD6D82` (`Cave_P27_BlockNonBelligerentCap`)**:
  - Hooked at `0x005AFE3E` (file offset `0x001AFE3E`, 6 bytes: `jmp 0x00DD6D82; nop`, replacing `8B 86 48 02 00 00`).
  - If `[0x00DD6D00] == 0`: executes `mov eax, [esi + 0x248]; jmp 0x005AFE44`.
  - Loads `eax = [esi + 0x248]` (`pArmyCountry`) and `ecx = [edi + 0x3D8]` (`pProv->m_pController`).
  - If `ecx == 0` or `ecx == eax`: `jmp 0x005AFE44` (proceed normally).
  - Calls `pArmyCountry->IsAtWarWith(pCtrl->tag)` (`0x0044B280`).
  - If `al == 0`: `jmp 0x005AFE54` (skip `DetermineController` and `TryCaptureBy`).
  - Otherwise restores `eax = [esi + 0x248]` and resumes at `0x005AFE44`.
- **`0x00DD6DC2` (`fn_P27_IsLandUnitStranded`, shared helper, `ecx = CUnit*`, returns `al = 1` if stranded else `0`, preserves `ebx/esi/edi`)**:
  - Verifies: `pUnit != NULL`, `[pUnit + 0x17D] == 0`, `[pUnit + 0x26] != NULL`, `[pUnit + 0x176] == 0`, `[pUnit + 0x17B] == 0`, `CombatList.Count == 0`, `pProv->IsLand() == 1` (`0x004E8F30`), `pCtrl != NULL`, `pCountry != NULL`, `pCountry != pCtrl`, `!pCtrl->IsAtWarWith(pCountry->tag)` (`0x0044B280`), `!pCountry->HasFriendlyAccess(pProv, 0)` (`0x004A3020`), `pCountry->m_pDiplomacy->m_MasterTag != pCtrl->tag`, and `pUnit->GetOriginCountry() != pCtrl` (`0x00522770`).
- **`0x00DD6EAC` (`Cave_P27_DetectStrandedLand`)**:
  - Hooked at `0x0051F731` (file offset `0x0011F731`, 7 bytes: `jmp 0x00DD6EAC; nop; nop`, replacing `8B CE E8 F8 BA FF FF`).
  - If `[0x00DD6D00] == 0` or `IsLandUnit(esi) == 0` (`vtable + 0x28`): executes `mov ecx, esi; call 0x0051B230; jmp 0x0051F738` (100% vanilla air/naval/disabled path).
  - If `byte [esi + 0x184] != 0`: `jmp 0x0051F968`.
  - Calls `fn_P27_IsLandUnitStranded(esi)` (`0x00DD6DC2`). If `al == 1`, jumps to `0x0051F7EF` (dispatches Command `0x36` synchronously via `0x00565BC0`); otherwise jumps to `0x0051F968`.
- **`0x00DD6EEA` (`Cave_P27_Cmd36Validate`)**:
  - Hooked at `0x005B9E3D` (file offset `0x001B9E3D`, 6 bytes: `jmp 0x00DD6EEA; nop`, replacing `8B 55 F0 8B 42 0C`).
  - Loads `edx = [ebp - 0x10]`. If `edx == NULL`: `jmp 0x005BA09C`.
  - If `[0x00DD6D00] == 0` or `IsLandUnit(edx) == 0` (`vtable + 0x28`): executes `mov eax, [edx + 0x0C]; jmp 0x005B9E43` (100% vanilla).
  - Calls `fn_P27_IsLandUnitStranded(edx)` (`0x00DD6DC2`). If `al == 0`: `jmp 0x005BA09C`.
  - Sets `byte [edx + 0x184] = 1` and jumps to `0x005B9E6D` (executes vanilla's native division-to-SR-pool loop `0x0045E830` + queued `CDeleteUnitCommand` `0x41`).

### Hook Sites Summary

| Hook | Address (VA / File Offset) | Size | Description |
|---|---|---|---|
| **INI Chain Hook** | `0x00DD6C57` / `0x00491C57` | 5B | `jmp 0x00DD6D40` (`Cave_P27_Init`, chains to `0x00DCB0C0`) |
| **No-Flip Hook** | `0x005AFE3E` / `0x001AFE3E` | 6B | `jmp 0x00DD6D82; nop` (`Cave_P27_BlockNonBelligerentCap`) |
| **Stranded Detect Hook** | `0x0051F731` / `0x0011F731` | 7B | `jmp 0x00DD6EAC; nop; nop` (`Cave_P27_DetectStrandedLand`) |
| **Cmd 0x36 Validate Hook** | `0x005B9E3D` / `0x001B9E3D` | 6B | `jmp 0x00DD6EEA; nop` (`Cave_P27_Cmd36Validate`) |

---

## Modified Files & Deployed Binary

1. `tools/patch_darkest_hour.bat` (and byte-identical mirror `..\..\patch_darkest_hour.bat`):
   - Added Patch 27 data block (`0x00DD6D00`), code block (`0x00DD6D40`-`0x00DD6F30`, 496 bytes), 4 hook sites, and `Sig27Patch` verification.
   - Previous SHA256 (`$PREV_V96_SHA256`): `4DB8290307F0D01996A4AF4BC3857E0F5430E77930108CBC33E0BE59D29A4321`
   - Deployed SHA256 (`$PATCH_SHA256`): `4073DB50449D602BCFB46BD9B7B9FC14283513F21F5C58C051635CF565070377`
2. `db/mod_settings.ini`:
   - Added under `[Engine]`:
     ```ini
     ; Prevent non-belligerent hourly province flipping and repatriate stranded land armies (Patch 27):
     ; 0 = Vanilla behavior
     ; 1 = Enabled (non-belligerents cannot flip control; stranded land units move to SR pool, default)
     FixStrandedNonBelligerentUnits = 1
     ```

---

## Verification Plan

### Automated Binary Verification
1. Assemble all Patch 27 caves and verify relative branch offsets (`jmp`/`call`), stack balance, and register preservation with Capstone disassembly against `..\..\Darkest Hour_modified.exe`.
2. Run `tools\patch_darkest_hour.bat -Apply` and confirm all 27 patch signatures pass, `Darkest Hour_modified.exe` matches the new SHA256, and `tools\patch_darkest_hour.bat` is byte-identical to `..\..\patch_darkest_hour.bat`.

### Manual In-Game Verification
1. **Primary Repro (`scenarios/save games/autosave.eug`, May 12, 1937 13:00, province `5627`)**:
   - Load `autosave.eug` and advance to `14:00`-`15:00`.
   - Confirm province `5627` remains steadily under `CHI` control with zero flipping to `MEN` and zero belligerence climb on `CHI`, `MEN`, or `JAP`.
   - Confirm Japan's `Dai 53 Gun` leaves `5627` and its division(s) appear in Japan's Strategic Redeployment pool with leader and brigades intact.
2. **Regression Spot-Checks**:
   - Confirm normal wartime captures, partisan (`REB`) recaptures, and allied liberations still function normally.
   - Confirm air wings flying over neutral territory are unaffected.
   - Confirm expeditionary forces lent to a country with military access (e.g., `USA` transiting Soviet-controlled East Germany) do not flip province control while lent, and repatriate to their originator's SR pool once returned to native control without access.
