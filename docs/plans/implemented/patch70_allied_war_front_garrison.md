# Patch 70: Allied War-Front Garrison Recognition & Strict-Front Overseas Sync

**Status:** Implemented (v3), bundled in `tools/patch_darkest_hour.bat` (must run after Patch 11, Patch 66, and Patch 69).
**Generator:** [`scw_tuning/scripts/gen_patch70.py`](../../../scw_tuning/scripts/gen_patch70.py)
**INI Config:** `[AI] FixAlliedWarFrontGarrison = 1`, `[AI] SyncStrictFrontOverseasLack = 1`, `[AI] DeduplicateStrictFrontEnemyCount = 1` in [`db/mod_settings.ini`](../../../db/mod_settings.ini)

## Problem Statement

When a country fought on an allied/puppet landmass (e.g., `JAP` fighting in `U87` China with `strict_front_release = 1`), three separate gaps prevented the `max_front_ratios` elastic band from working properly:

1. **Patch 11 allied war-front blindness in `CGarrisonAI::UpdateGarrisons`:**
   - Allied areas like `U87` China were never added to `local_ac` (built only from owned `CArea`s at `0x0068BB40`), so `local_21 == 0` and the entire active-front/enemy-count block was skipped.
   - Even inside that block, `0x0068C974` checked `neighbor->m_pController == our_country`, skipping every enemy division bordering `U87` China.
   - Patch 11's Cave N (`0x00DCA980`) unconditionally overwrote allied `nAreaLack` with `nAreaNeed * GarrisonWartimeMultiplier - local_48`, treating `U87` China as a peaceful 4-division rear area and exporting excess divisions above 4 to `3086` (`Okinawa`).
2. **Unbounded vanilla `2 * enemy_divs` front lack for `strict_front_release`:**
   - Once `U87` China was properly recognized as an active war front (v1), vanilla's hardcoded `2 * enemy_divs - local_48` formula demanded ~560 divisions in China and completely halted overseas withdrawals to `3086`.
   - When `strict_front_release = 1` and the front is already at or above its `eff_max_front_ratio * FrontReinforceRatioMultiplier * enemy_divs` target (`front_lack <= 0`), `U87` China also kept un-halved `nAreaNeed` (`9` instead of `4`).
3. **`BalanceFrontsAndGarrisons` ignored allied war-front garrisons (leaving 54 idle `U87` divs):**
   - `CMilitaryAI::BalanceFrontsAndGarrisons` (`0x00696124`) checked `CArea::GetOwner() == our_country` before counting `CGarrisonAI` divisions into `local_28`.
   - As a result, JAP's `54` mobile `CGarrisonAI` divisions sitting inside `U87` China were invisible to Pass 3, preventing Pass 3 from drafting them onto the China front — while Manchuria (`MAN`, peaceful allied area) must remain untouched.
4. **Per-tile `UpdateEnemyCount` ~2x double-counting broke `strict_front_release` calibration (v3):**
   - Vanilla `CFrontAI::UpdateEnemyCount` (`0x0068A4E0`) resets its visited enemy-province list per friendly front province, counting shared enemy provinces multiple times (live memory confirmed `m_nEnemyDivisions = 623` on JAP's China front vs only `317` unique adjacent `CHI + CHC` divisions).
   - For `strict_front_release = 1`, `CHI = 0.3, CHC = 0.3` (with `avg_prio = 1.096`) therefore computed a `~195..246` elastic band instead of `~99..125`, and triggered false `panic_ratio_vs_ai`.
   - Separately, `event 2401310` (`db/events/AI.txt`) had `invasionNo.ai` commented out during `warPrep`, letting `CInvasionAI` poach China front divisions regardless of `max_front_ratios` (while `event 2401311` already restores `invasionYes.ai` when `warPrep` ends).

## Architecture & Memory Map (Patch 70 v3)

Placed in free `.mod` tail after Patch 12 Ext (`0x00DEEE00..0x00DEF558`, **2,727 B** remaining before `0x00DF0000`, no PE resize):

| Block | VA Range | File Offset | Size | Purpose |
|---|---|---|---:|---|
| `Data_P70` | `0x00DEEE00..0x00DEEE0F` | `0x004A9E00` | 16 B | `FixAlliedWarFrontGarrison` (`+0x00`), `SyncStrictFrontOverseasLack` (`+0x04`), `g_CurBalIsAllied` (`+0x08`), `DeduplicateStrictFrontEnemyCount` (`+0x0C`) |
| `Str_P70` | `0x00DEEE40..0x00DEEE9A` | `0x004A9E40` | 91 B | `"AI"`, `""`, `"FixAlliedWarFrontGarrison"`, `"SyncStrictFrontOverseasLack"`, `"DeduplicateStrictFrontEnemyCount"` |
| `Code_P70` | `0x00DEEF00..0x00DEF558` | `0x004A9F00` | 1,625 B | 9-slot 5-byte jump table + INI reader + helper + 9 hook caves |

## Hook Sites (9 Hooks)

| Hook | VA | FO | Bytes | Behavior |
|---|---|---|---:|---|
| `Hook_P70_LoaderChain` | `0x00DEE930` | `0x004A9930` | 5 | Chains from Patch 69 loader tail to read `[AI]` toggles, then jumps to `0x00DCB6F0`. |
| `Hook_P70_AlliedLocalAc` | `0x0068BC52` | `0x0028BC52` | 7 | Preserves `setne [ebp-0x1d]`; if allied `CArea` is at war and touched by an active `CFrontAI`, appends it to `local_ac`, sets `local_21 = 1` and `local_49 = 0`. |
| `Hook_P70_EnemyAdjCheck` | `0x0068C968` | `0x0028C968` | 17 | For allied `CArea` (`[0x00DCA310] != 0`), accepts `neighbor->m_pArea == edi` in addition to `neighbor->m_pController == our_country`. |
| `Hook_P70_StrictFrontLack` | `0x0068C9F7` | `0x0028C9F7` | 20 | When `strict_front_release = 1`, sums `ceil(eff_max_front_ratio * 1.25_if_human * FrontReinforceRatioMultiplier * max(enemy_divs, prov_count + 2, 1))` across matching fronts. When `front_lack > 0`, raises `nAreaLack`; when `front_lack <= 0` on an allied area, applies `GarrisonWartimeMultiplier` (`0x00DCAAE4`) to `nAreaNeed` so excess mobile garrison divisions above wartime need (e.g. `4` in `U87` China) become surplus for overseas export. |
| `Hook_P70_P11Wartime` | `0x00DCA980` | `0x00485980` | 9 | Skips Patch 11's peaceful wartime overwrite when `local_15 == 1` (active war-front block ran). |
| `Hook_P70_BalanceCountAllied` | `0x00696124` | `0x00296124` | 13 | Allows `CMilitaryAI::BalanceFrontsAndGarrisons` to count `CGarrisonAI` divisions on active allied war-front `CArea`s (sets `g_CurBalIsAllied = 1`). Peaceful allied areas (`MAN`) are still skipped. |
| `Hook_P70_BalanceSkipDeploy` | `0x0069623E` | `0x0029623E` | 11 | Clears `g_CurBalIsAllied` and skips the new-unit deployment loop on allied `CArea`s. |
| `Hook_P70_ProtectPeacefulAllied` | `0x0068EA0C` | `0x0028EA0C` | 8 | Blocks `FUN_0068E930` (Pass 3 garrison drafting) from pulling divisions out of peaceful allied `CArea`s (`CArea::IsAtWar() == 0`, e.g., `MAN`). |
| `Hook_P70_StrictEnemyDedup` | `0x00DF8D60` | `0x004B3D60` | 5 | Chains from Patch 66's `Cave_P66_UpdateEnemyCount` fallback tail. When `DeduplicateStrictFrontEnemyCount = 1` and `strict_front_release = 1`, deduplicates adjacent enemy provinces front-wide (`seen[256]`) and writes exact unique adjacent enemy division count to `CFrontAI + 0xFC`. Non-`strict_front_release` fronts continue to vanilla `0x0068A507`. |

## Paired AI Configuration (`JAP_Prep.ai` / `JAP_Prep2.ai` / `JAP_USA.ai` / `event 2401310`)

- `ai/nations/JAP_Prep.ai`: `max_front_ratios = { CHI = 0.3 CHC = 0.3 ... }`, `max_garrison_prop = 0.15`, `min_garrison_prop = 0.10`.
- `ai/nations/JAP_Prep2.ai`: `max_front_ratios = { CHI = 0.25 CHC = 0.25 ... }`, `max_garrison_prop = 0.15`, `min_garrison_prop = 0.10`.
- `ai/nations/JAP_USA.ai`: restores `max_garrison_prop = 0.25`, `min_garrison_prop = 0.20` for Pacific War.
- `db/events/AI.txt` (`event 2401310`): uncommented `invasionNo.ai` so `CInvasionAI` does not poach China front divisions during `warPrep` (`event 2401311` already restores `invasionYes.ai`).

## Verification

- Rebuilt via `patch_darkest_hour.bat -Apply -Auto` and verified all 12 chunks byte-for-byte with `python scw_tuning/scripts/gen_patch70.py --verify`.
- `Darkest Hour.exe` == `Darkest Hour_modified.exe` SHA-256: `10017F0C00E6A9EF6866E56EF50663D32DD94D8EFB2BD1001AB1AB850F259498`.
- `tools/patch_darkest_hour.bat` == root `patch_darkest_hour.bat` SHA-256: `FB0243D7851A834DE17B643F171E29AF44C7225AD89FEAF71C87EF52CA36A856`.
- Live memory verification (`autosave4.eug` advanced to Feb 6, 1940, PID `46104`, checksum `DTTE`):
  - `[0x00DEEE0C]` (`DeduplicateStrictFrontEnemyCount`) = `1`.
  - `JAP` China `CFrontAI*` (`0x6A5AE090`, `32` front provs, `strict_front_release = 1`): `m_nEnemyDivisions` (`+0xFC`) dropped from **`623`** (v2, Jan 9) to **`291`** (v3, Feb 6), matching the `285` unique adjacent `CHI + CHC` divisions in `AutoSave_Argentina_1940_February_1.eug` (vs `602` raw vanilla double-counted).
  - `CHI` China `CFrontAI*` (`0x6A5B1C30`, `22` front provs, `strict_front_release = 0`): `m_nEnemyDivisions` (`+0xFC`) = `92` (non-`strict_front_release` path continues to vanilla `0x0068A507`).
  - `JAP` staging on `3086` rose cleanly from `31` (Jan 9) to `33` (Feb 1).
