# Patch 29: Clear Stale Attack Missions & Prevent Hourly Movement Oscillation

**Status:** Implemented (Patch 29).

## 1. Problem Overview & Root Cause

In `Darkest Hour.exe` (v1.05.2, checksum `TENE`), AI land units can become trapped in an hourly movement start/cancel loop that drains organization down to `0` while keeping movement progress stuck at `hour = 0`.

### Case Study (`autosave3.eug`, `1938-10-06 16:00`)

Nationalist Spain (`SPA`) corps **XII Cuerpo del Ejercito** (`id = { type = 4712 id = 63602 }`) in province `1532` (Leon) has all 6 divisions sitting at `org = 0`, repeatedly starting and cancelling `{ 7116 1726 }`:
1. On **December 9, 1937 (21:00)**, `63602` was in province `331` and received `mission = { type = attack, target = 1726 }` (Santander).
2. Before `63602` reached `1726`, other `SPA` troops captured `1726` and `CMilitaryAI::MoveUnit` redirected `63602` to `1532` (Leon). However, **`CMilitaryAI::MoveUnit` (`0x006AABA0` at `0x006AACBF`) explicitly skips `CMission::ResetMission` (`0x0050BCA0`) when `mission.type == 1` (`attack`)**, leaving the `attack 1726` mission intact.
3. Direct adjacency `1726 <-> 1532` is **Impassable** (`1726;1532;Impassable;0;` in `map/Map_3/adj-defs.csv`), so `1532 -> 1726` detours via `7116` (`movement = { 7116 1726 }`), and `CFrontAI` does not merge `1532` and `1726` into a single front (`63602`'s `CFrontAI` holds only `1532`).
4. Every hour `63602` is stationary, **`CMission::UpdateLandMission` (`0x0050C590`, case `type == 1` at `0x0050C603`)** fails to check whether `mission.target` (`1726`, already controlled by `SPA`) is still hostile, and calls `0x00512660(unit, 1726)` to restart `{ 7116 1726 }`.
5. Every 1-2 hours, **`CFrontAI::MoveUnitsToFront` (`0x006829B0`, Loop A at `0x00684162`)** sees `63602` heading to `1726` (neither enemy-controlled nor on its `1532` front), assigns it back to `1532`, sees `chosen_prov == unit->location`, and calls `CUnit::StopMovement()` (`0x0068416A`) **without clearing `mission.type = 1`**.

The same `MoveUnit` omission also left 7 other AI corps in `autosave3.eug` (`JAP` `635193`, `635199`, `4596`, `694788`, `464108`, `8958`, and `U02` `8926`) carrying months-old stale `attack` missions.

---

## 2. Regression Audit & Edge-Case Guards

1. **Human Scheduled Moves (`0x005E57E6`)**: Player Ctrl+Right-Click delayed **Move** orders use `mission.type = 1` targeting friendly provinces. **Hook 1** gates strictly on `CCountry::IsAI() == 1` (`[pCtrl]->vtable + 0x1C`) and `IsMilitaryControlledByLocalHuman() == 0` (`0x00444270`).
2. **Mid-March Arrival Callers (`0x0051B5A9`)**: `CUnit::ArriveAtProvince` calls `CMission::UpdateLandMission` (`0x00512590`) at intermediate hops while moving. **Hook 1** is placed at **`0x0050C649`** (after `!IsInCombat`, `IsMoveQueueEmpty == 1`, `!IsRetreating`, and `now >= startdate`, immediately before `0x00512660`), so in-progress marches are never aborted.
3. **Naval Port Evictions (`0x0048FDC5` / `0x0048FFD6`)**: Naval fleets forced out of captured ports receive `mission.type = 1` targeting their adjacent sea zone. **Hook 3** checks `CUnit::IsLandUnit() == 1` (`[ebp]->vtable + 0x28`), keeping naval and air units 100% vanilla.
4. **Partisans (`REB`) & Unowned Targets**: `CCountry::IsAtWar` (`0x0044B280`) returns `1` for `REB` (`tag == 0x157`) against all non-`REB` nations, and NULL `pTarget->controller` cleanly clears impossible targets.
5. **Register & Queue Invariants**: Hook 1 preserves `ebx == 0`, `esi`, `ebp` and loads `edi = [esi + 0x0C]` before jumping to `0x0050C663`. Hook 2 runs `StopMovement()` first (avoiding a duplicate `0x34` stop packet from `ResetMission`) and preserves `edi`/`ebx`/`ebp` for `0x00684192`. Hook 3 executes `ResetMission` synchronously (`[esi + 9] == 1` on host) before `MoveUnit` updates `mission.task = 1` and issues new `0x34` move commands.

---

## 3. Binary Implementation Details (`.mod` Cave @ `0x00DD7200`)

### INI Configuration (`db/mod_settings.ini`)

Under `[AI]`:
```ini
ClearStaleAttackMissions = 1
```
(`1` = enabled, default; `0` = vanilla behavior)

### Data Block (`0x00DD7200`-`0x00DD723F`, 64 bytes, File Offset `0x00492200`)

| VA | Size | Default | Description |
|---|---|---|---|
| `0x00DD7200` | 4 bytes | `1` (`u32`) | `g_ClearStaleAttackMissions` |
| `0x00DD7210` | 25 bytes | `"ClearStaleAttackMissions\0"` | INI key under `[AI]` |

### Code Block (`0x00DD7240`-`0x00DD732B`, 236 bytes, File Offset `0x00492240`)

| Routine | VA Range | Purpose |
|---|---|---|
| `Cave_P29_Init` | `0x00DD7240`-`0x00DD725B` | Reads `[AI] ClearStaleAttackMissions` via `0x00DD63BB`, chains to `0x00DCB0C0` |
| `Cave_P29_AttackMissionCheck` | `0x00DD725C`-`0x00DD72C8` | Checks AI/non-mil-control and `pTarget->controller->IsAtWar(unit_ctrl_tag)`; clears to `0x0050C663` if non-hostile, else calls `0x00512660` -> `0x0050C655` |
| `Cave_P29_FrontAIStopMission` | `0x00DD72C9`-`0x00DD72F2` | Runs `StopMovement()`, then `CMission::ResetMission(ebx)` if `[ebx + 0x264] != 0`; jumps to `0x00684192` |
| `Cave_P29_MoveUnitReset` | `0x00DD72F3`-`0x00DD732B` | On `mission.type == 1`, checks `CUnit::IsLandUnit() == 1`; clears via `0x006AACC8` instead of skipping to `0x006AACD4` |

### Hook Sites

| Hook | VA / File Offset | Len | Replacement |
|---|---|---|---|
| `Hook_P29_INIChain` | `0x00DD7086` / `0x00492086` | 5B | `jmp 0x00DD7240` (chains from Patch 28 INI init) |
| `Hook_P29_AttackMissionCheck` | `0x0050C649` / `0x0010C649` | 12B | `jmp 0x00DD725C; 7x nop` |
| `Hook_P29_FrontAIStopMission` | `0x00684166` / `0x00284166` | 9B | `jmp 0x00DD72C9; 4x nop` |
| `Hook_P29_MoveUnitReset` | `0x006AACB9` / `0x002AACB9` | 11B | `jmp 0x00DD72F3; 6x nop` |

---

## 4. Verification Results

- **Unified Patcher (`tools/patch_darkest_hour.bat` / `..\..\patch_darkest_hour.bat`)**: Both scripts are byte-identical (`SHA256 = 43BB2F84FFEFE4C53CF2D050B2B793599C62BFCBE91BA551A79566C57B98A783`).
- **Patched Executables (`Darkest Hour_modified.exe` & `Darkest Hour.exe`)**: Both executables updated and verified identical with `SHA256 = 03481CE47E0194A8653B3F735D3E5F447D2C9F3515B0B913C56EEA095B963E92` (`Sig1Patch` through `Sig29Patch` all pass).
- **Disassembly Verification**: All 236 bytes of cave code, the 64-byte data block, and all 4 hook sites were verified with Capstone directly against the patched executables.
