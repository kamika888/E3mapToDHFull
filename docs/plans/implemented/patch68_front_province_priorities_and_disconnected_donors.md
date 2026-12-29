# Patch 68 — Front AI Province Priority Enforcement & Disconnected-Front Donor Rebalancing

**Date:** 2026-12-29  
**Config toggle:** `[FrontAI] RespectFrontProvincePriorities = 1` in [mod_settings.ini](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/db/mod_settings.ini) (`0` restores pre-Patch-68 behavior)  
**Generator:** [gen_patch68.py](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scripts/gen_patch68.py)  
**Patcher:** [patch_darkest_hour.bat](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/tools/patch_darkest_hour.bat)  
**Previous SHA-256 (Patch 67):** `34CC71E45F1B6E59C20B376BFCD661F3D0EE41D1DAFD9554E821FB51391F9631`  
**Patched SHA-256 (Patch 68 v2):** `C58BC7E75B2DB90A449691F6DD7B5AB2C42F7117B397CEDF702E7619BA5391A3`  
**Status:** Implemented & Verified (v2 anti-flicker hysteresis & Loop A/B parity) — applied to `Darkest Hour.exe` and `Darkest Hour_modified.exe`; pending manual user gameplay test.

---

## 1. Root Cause Analysis (`autosave3.eug`, `GER_FRA2.ai`, `even` mode)

In `autosave3.eug` (June 4, 1940), Germany's 10-province Western Front (`CFrontAI = 0xA4489600`, `168` total divisions) had `distrib_vs_ai = even` and Maginot priorities set to `0.1` (`315, 3250, 7189, 74`) versus northern priorities `2.0` (`1018, 70, 7044, 52, 45`). Live memory confirmed `Hook 8D` (`0x00DD235A`) had **already** computed the exact intended target shares:

- Northern tiles (`43, 44, 45, 52, 70, 71, 7044`): `front_final_share = 0.142857` ? `24.0` target divs (`max_stack = 24`).
- Maginot tiles (`74, 7189, 3250, 315`): `front_final_share = 0.035714` ? `6.0` target divs (the `168 ? 6×24 = 24` overflow).

Yet `3250` held **23 stationary divs** (`+17` surplus) and `315` held **17 stationary divs** (`+11` surplus), while `43` (Dunkirk) had **1** (`?23` deficit) and `44` (Lille) had **3** (`?21` deficit). Five coupled engine issues caused this:

1. **Disconnected `m_Adjacent` After Patch 55 Front Merge (`0x0068464B ? 0x006851D0`):**
   Patch 55 (`MergeFrontsAcrossSharedEnemy`) merged `{315, 3250}` and `{43..7189}` into one `CFrontAI` because `3250` and `7189` share an enemy tile. However, [adj-defs.csv](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/map/Map_3/adj-defs.csv) marks `3250;7189;impassable`, leaving `CFrontProvince::m_Adjacent` (`+0x5C`) split into two disconnected islands (`{43..7189}` and `{315, 3250}`). Loop B's donor DFS (`0x006851D0`) only walks `+0x5C`, so `{315, 3250}` surplus divisions were permanently invisible to `43`/`44`.
   *Full `m_Adjacent` audit (`0x00682000..0x0068B000` & `.mod`):* the only other 3 readers of `+0x58/+0x5C` (`0x00683829` threat doubling, `0x00685CB6` shoulder-retreat, and Patch 49 `FrontAIChainShift` at `0x00DDF3E2`) require genuine 1-hop passable adjacency, so fake impassable edges must **not** be injected into `+0x5C`.
2. **Random Reinforcement Placement in Pass 3 (`0x00696C27`):**
   `CMilitaryAI::BalanceFrontsAndGarrisons` Pass 3 selected target provinces with `rand() % prov_count`, dumping ~20% of all German reinforcements directly into `315`/`3250`.
3. **Random Reinforcement Placement + Stale Target Pointer in `RequestFrontDivisions` (`0x00694D1A`):**
   `CMilitaryAI::RequestFrontDivisions` also called `rand() % prov_count` at `0x00694D1A`, writing only `[esp + 0x874]` (`prov_id`) without updating `[esp + 0x44]` (`CProvince*` used at `0x006950D1` and `0x006952EB`).
4. **Loop A In-Transit Lock-In (`0x00683D15 ? 0x00DD3DA5`):**
   Armies marching across Germany toward `315`/`3250` matched the front at `0x00683D07` and jumped to `0x00DD3DA5` before ever reaching `FrontAILoopAKeepValidDest`, locking in bad random destinations even when those tiles were already satisfied.
5. **Loop A Adjacent-Only Magnet & Non-Deficit Scoring (`0x00683FD1`, `0x00DD2150`):**
   Interior armies next to `315`/`3250` only evaluated adjacent front tiles (`[ebp - 0x58]`) and scored candidates by `prio * en_str ? fr_str`, ignoring `target_divs ? cur_divs`. Furthermore, `g_pGraphTable + 0x108000` uses a single global generation counter (`[0x00DCC022]`), so shares are stale or zero during Pass 3, `RequestFrontDivisions`, and Loop A unless refreshed per front.

---

## 2. Solution Overview

All hooks share `fn_P68_RefreshFrontShares` (invoking `Hook 8D` at `0x00DD235A` with a clean `0x84`-byte stack frame so `distrib_mode`, `|province_priorities|`, STEM, and `max_stack` stay 100% consistent across Pass 3, `RequestFrontDivisions`, Loop A, and Loop B).

1. **Loop B Disconnected-Component Donor Fallback (`0x00684685`):**
   After retail's `m_Adjacent` DFS finishes, iterates `CFrontAI::m_Provinces` (`+0x04`) for unvisited components. Tests friendly overland connectivity **once per component** via `CStratRedeployPathFinder` (`vtable 0x007E8C28`, `0x00431220`, Patch 60 pattern). Reachable disconnected components are passed to retail `0x006851D0` at `depth = 100` (so connected donors at `depth 1..50` are always preferred first); unreachable components (e.g. Himalayas) are marked visited and skipped cleanly.
2. **Deficit-Weighted Placement in Pass 3 (`0x00696C20`) & `RequestFrontDivisions` (`0x00694D15`, `0x006952A6`):**
   Both `rand() % prov_count` sites now call `fn_P68_PickBestDeficitFP`, preferring the eligible non-evacuating province with the largest `target_divs ? cur_divs` (falling back to highest `target_divs` if all tiles are already satisfied). Each dispatched corps increments `fp->m_nTotalDivs` (`+0x0C`) so batches spread proportionally. `Cave_P68_RequestFrontTarget` also refreshes `[esp + 0x44]` (`CProvince*`).
3. **Loop A Share Refresh (`0x00683C1D`) & Safe In-Transit Release (`0x00683D15`):**
   Refreshes `Hook 8D` for the active `CFrontAI` before Loop A begins. Releases plain `mission == 0` interior marches heading into `dest_fp` only when `dest_fp` is not a STEM bottleneck, `dest_fp->m_nTotalDivs >= 1 && >= target_divs(dest_fp)` **without** the arriving corps, and another eligible tile on the same front has deficit `>= 1.0` (or is empty with `target > 0.0001`).
4. **Loop A Whole-Front Fallback (`0x00683FD1`) & Deficit Scoring (`0x00684088`):**
   When all adjacent front tiles in `[ebp - 0x58]` are already satisfied (`deficit < 0.5`), falls through to evaluate all `m_Provinces` (`0x00684069`). Scores candidates by `target_divs ? cur_divs` (`+2.0` tie-break for empty tiles with `target > 0.0001`) while keeping all `|prio| > 0.0001`, STEM reentry-cooldown, full-evacuation, and partial-evacuation vetoes intact.

---

## 3. Binary Layout (`.mod` section, no PE resize)

Uses unused zero-filled space after Patch 55 (`0x00DED800..0x00DEFFFF`, `10,240` B total; `7,625` B remain free before `0x00DF0000`).

| Region | VA Range | File Offset | Size | Contents |
|---|---|---|---:|---|
| `Data_P68` | `0x00DED800..0x00DED82C` | `0x004A8800` | 44 B | `Enable`, `CurFront`, `CurTotalDivs`, `LastReqFP`, float constants |
| `Str_P68` | `0x00DED900..0x00DED927` | `0x004A8900` | 39 B | `"FrontAI\0"`, `"RespectFrontProvincePriorities\0"` |
| `Code_P68` | `0x00DEDA00..0x00DEE36F` | `0x004A8A00` | 2,415 B | 9-slot jump table + helpers + caves (836 insns, 0 bad targets; 7,313 B free before `0x00DF0000`) |

### Hook Sites

| Hook | VA | File Offset | Original Bytes | Purpose |
|---|---:|---:|---|---|
| `Hook_P68_ConfigChain` | `0x00DEC4C4` | `0x004A74C4` | `e9 27 f2 fd ff` | Chain from Patch 67 loader to read INI toggle |
| `Hook_P68_LoopBDisconnected` | `0x00684685` | `0x00284685` | `8b b5 d8 fe ff ff` | Scan reachable disconnected front components (`depth = 100`) |
| `Hook_P68_Pass3Target` | `0x00696C20` | `0x00296C20` | `8b cf ff 52 04` | Deficit-weighted Pass 3 placement |
| `Hook_P68_RequestFrontTarget` | `0x00694D15` | `0x00294D15` | `ff 52 04 8b f0` | Deficit-weighted `RequestFrontDivisions` + fix `[esp+0x44]` |
| `Hook_P68_RequestFrontCommit` | `0x006952A6` | `0x002952A6` | `8b cf ff 52 04` | Increment `fp->m_nTotalDivs` on committed urgent corps |
| `Hook_P68_LoopAStart` | `0x00683C1D` | `0x00283C1D` | `e9 ee 4c 75 00` | Refresh `Hook 8D` shares for active front before Loop A |
| `Hook_P68_LoopAInTransit` | `0x00683D15` | `0x00283D15` | `e9 8b 00 75 00` | Release excess `mission=0` marches into satisfied tiles |
| `Hook_P68_LoopAAdjFallback` | `0x00683FD1` | `0x00283FD1` | `8b 45 b0 85 c0` | Scan full front when all adjacent front tiles are satisfied |
| `Hook_P68_LoopAScore` | `0x00684088` | `0x00284088` | `e8 c3 e0 74 00` | Score candidates by `target_divs ? cur_divs` (+2.0 empty bonus) |

---

## 4. Verification Status & v2 Anti-Flicker Refinement

### v2 Changes (fixing north/south flickering in `autosave3.eug` -> `autosave4.eug`)
In `autosave3.eug` (May 19, 15:00) -> `autosave4.eug` (May 19, 19:00), `4712:25831` (`5d` in `49`) and `4712:346538` (`3d` in `1016`) oscillated between `68` (`prio = 1.0`) and `3250`/`7189` (`prio = 0.3`) with `progress = 0.0` due to zero hysteresis margin and missing direction/stack/passability guards in `Cave_P68_LoopAInTransit`, plus minor Loop A <-> Loop B `total_divs` / defensive `sum_en_str` drift.

- **Exact Loop A <-> Loop B parity (`fn_P68_InvokeHook8D`, `0x00683C1D`):** `Cave_P68_LoopAStart` now passes `MoveUnitsToFront`'s exact `[ebp - 0x24]` (`total_divs` incl. SR pool) and `[ebp - 0x34]` (capital-doubled defensive `sum_en_str`) directly into `Hook 8D`.
- **Hysteresis & safety guards (`Cave_P68_LoopAInTransit`, `0x00683D15`):**
  - Requires `dest_fp->m_nTotalDivs >= 2` and `cur_without_me >= target + margin`, where `margin = 1.0` for penalized destinations (`|prio| < 0.999`) and `2.0` for normal/boosted destinations (`|prio| >= 0.999`).
  - Receiver checks enforce `cur + army_divs <= max_stack` (unless receiver is empty), passability (`0x004E9500`), priority direction (never cancel a `>= 0.999` march to reinforce a non-empty `< 0.999` tile), and substantial deficit (`target >= 1.0` for empty tiles, `target - cur >= 2.0` for non-empty tiles).
- **Adjacent-tile fallback threshold (`Cave_P68_LoopAAdjFallback`, `0x00683FD1`):** Raised non-empty keep threshold from `0.5` to `1.0`.

### Verification
- `python scw_tuning/scripts/gen_patch68.py --check --emit-bat` passed (`Data_P68`: 44 B, `Str_P68`: 39 B, `Code_P68`: 2,415 B, 836 instructions, 0 bad branch targets, 7,313 B free before `0x00DF0000`).
- `tools/patch_darkest_hour.bat -Apply -Auto` patched both `Darkest Hour.exe` and `Darkest Hour_modified.exe` to SHA-256 `C58BC7E75B2DB90A449691F6DD7B5AB2C42F7117B397CEDF702E7619BA5391A3`.
- `tools/patch_darkest_hour.bat -Verify` reported `Patched (all fixes)` on both executables.
- Post-patch Capstone verification confirmed all 9 hooks and the 9-slot jump table target their intended caves verbatim.
- `db/mod_settings.ini` and `tools/patch_darkest_hour.bat` verified valid `Latin-1` (`cp1252`).
- Manual gameplay re-test left for user verification.
