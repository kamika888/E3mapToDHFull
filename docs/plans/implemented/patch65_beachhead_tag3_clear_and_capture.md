# Patch 65: Beachhead Unload Tag-3 Clearing & Beachhead Capture Bypass

**Status:** Implemented & Patched (static Capstone verification complete; live verification deferred to user).

## 1. Problem Overview & Root Cause

In `AutoSave_Argentina_1937_November_1.eug` → `autosave2.eug` (`Nov 7, 1937`), Japan landed 9 divisions on `1314` (`Baoan`) without transferring control to `U87`, yet 8 of 9 divisions were immediately evacuated (to `1394` Andong in North China and to the `1317` Jiangmen invasion), leaving only 1 division on `1314`.

Two interacting defects caused Patch 61's `BeachheadMinDivisions = 15` guards to see `0` front divisions on `1314`:

1. **Stale Patch 45 `tag = 3` (`INVASION`) after `CInvasionAI::RemoveUnit` (`0x006A1069`):**
   - When an invasion force unloads onto a beach, `CInvasionAI::RemoveUnit` clears `staging_port`, `target`, and `bIsAttack` and sets `m_pAIController = NULL`.
   - Patch 45 `H4` (`0x00DD9FC0`) intentionally ignores `NULL` controllers so SR/reload does not wipe tags — leaving every unloaded invasion division permanently stamped `tag = 3` (`INVASION`).
   - On the next AI tick, `UpdateFronts` (`C1`, Patch 60 @ `0x00DF4E46`) and `BalanceFrontsAndGarrisons` (`C3`, Patch 45 @ `0x00DDA0D0`) both rejected all 9 divisions from `1314`'s `CFrontAI` and dumped them straight into `CGarrisonAI`.
2. **Patch 31 `FrontOverCap` blocking beachhead reinforcement capture at `C3` (`0x00DD88EB`):**
   - Even with `tag = 3` cleared to `0`, once a beachhead holds `>= MinFrontTileDivisions` (`3`) divisions facing only 1–2 enemy divisions, `FrontOverCap` redirects further landing waves and Patch 61 sea reinforcements (targeting `BeachheadMinReinforceDivisions = 15`) into `CGarrisonAI` instead of `CFrontAI`.

---

## 2. Solution (Pure Bugfix, No New INI Keys)

Obeys existing `[AI] PersistUnitAIMembership` (`0x00DD9E80`) and `[AI] BeachheadMinDivisions` (`0x00DF6008`). No `Data_P65`, `Str_P65`, loader chain changes, or PE resize.

1. Clear Patch 45 tag to `0` (`fn_P45_SetArmyTag` @ `0x00DD9F20`) inside `CInvasionAI::RemoveUnit` (`0x006A1069`). Active staging/voyage invasions keep `tag = 3` across save/reload because `RemoveUnit` is not called on reload.
2. Self-heal stale `tag == 3` via `fn_P65_IsActiveInvasion` at `C1` (`0x00DF4E46`), `C4` (`0x00DF4E84`), and `C3` (`0x00DDA0D0`): only protect `tag == 3` when `m_pAIController != 0 || staging_port > 0 || target > 0 || bIsAttack != 0`; otherwise clear to `0`.
3. At `C3` (`0x00DDA0D0`), unassigned (`tag == 0`) arrivals on a small overseas beachhead (`fn_P61_IsFrontSmallOverseasBeachhead != 0 && front_divs < BeachheadMinDivisions`) capture directly into `CFrontAI` (`0x00695FFB`).

---

## 3. Binary Implementation Details (`.mod` tail after Patch 64)

Generator script: [`scw_tuning/scripts/gen_patch65.py`](../../scw_tuning/scripts/gen_patch65.py)

| Block | VA Range | File Offset | Size |
|---|---|---|---|
| `Code_P65` | `0x00DF8900..0x00DF8A18` | `0x004B3900` | 281 bytes (81 insns, 1,511 B free remaining before `0x00DF9000`) |

### Hook Sites

| Hook | VA / File Offset | Len | Behavior |
|---|---|---|---|
| `Hook_P65_InvasionRemoveClearTag` | `0x006A1069` / `0x002A1069` | 6B | Calls `fn_P45_SetArmyTag(esi, 0)` when `PersistUnitAIMembership != 0` and restores `eax = 0` before continuing to `0x006A106F`. |
| `Hook_P65_C1StaleTag3` | `0x00DF4E46` / `0x004AFE46` | 8B | For `tag == 3`, calls `fn_P65_IsActiveInvasion(esi)`; skips capture (`0x00694893`) only if active, else falls into Patch 33/31 capture path (`0x00DD8C50`). |
| `Hook_P65_C4StaleTag3` | `0x00DF4E84` / `0x004AFE84` | 8B | Same self-heal check for allied frontline capture (`edi`); skips (`0x00693CBD`) only if active, else `0x00DD8C80`. |
| `Hook_P65_C3BeachheadAndStaleTag3` | `0x00DDA0D0` / `0x004950D0` | 6B | Self-heals stale `tag == 3`, and for unassigned (`tag == 0`) units on a small overseas beachhead with `front_divs < BeachheadMinDivisions`, captures directly into `CFrontAI` (`0x00695FFB`). |

---

## 4. Verification

- `python scw_tuning/scripts/gen_patch65.py --emit-bat`: 4/4 pristine hook bytes verified, 81 Capstone instructions decoded, 0 bad targets, `1,511` B free remaining.
- `patch_darkest_hour.bat` (both copies): `SHA256 = A9FAEAF4D15A9E994F9970E8336D46BF4F00056CA72555FC0F439C8774274C85`.
- Patched executables (`Darkest Hour.exe` and `Darkest Hour_modified.exe`): `SHA256 = A6A119F3572E75F4E458BA85D786FC042E331443A2B21C57E74634278D01A332`.
- Capstone-verified all 4 hook sites, the 4-slot jump table (`0x00DF8900..0x00DF8913`), `fn_P65_IsActiveInvasion` (`0x00DF8914`), and all 4 caves directly in `Darkest Hour.exe`.
- Live playthrough verification deferred to user (recommended test: reload `AutoSave_Argentina_1937_November_1.eug` and verify the 9 landed divisions on `1314` stay assigned to `1314`'s `CFrontAI` rather than evacuating).
