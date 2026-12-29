# Patch 67: Fast-Capture Spearhead, Source Distance Tie-Break & AI Sync-Arrival Control

**Status:** Implemented & Applied  
**Generator:** `scw_tuning/scripts/gen_patch67.py`  
**Patcher:** `tools/patch_darkest_hour.bat` (`$PATCH67_CHUNKS`)  
**Patched Binary SHA256:** `34CC71E45F1B6E59C20B376BFCD661F3D0EE41D1DAFD9554E821FB51391F9631`  

---

## Problem

Under Patch 54's `EnableSmartSupportAttack`:
1. `FUN_006860f0` sorted adjacent source provinces strictly by ascending `other_enemy_nbs` with arbitrary tie-breaking, so distant "safe" provinces could fill `spearhead_cap` ahead of faster frontline neighbors.
2. Once `direct_divs >= spearhead_cap`, Patch 54 forced all later frontline neighbors onto `support_attack`, even if they would arrive significantly sooner.
3. Vanilla `CSynchronizeArrivalCommand (0x2F)` at `0x0068834D` forced all newly-ordered `mission = 1` attackers to crawl at the slowest attacker's arrival date plus `misc.txt`'s sync-arrival penalty, neutralizing any fast spearhead.

---

## Changes Applied

1. **Source Distance Tie-Break (`0x00686D47`):** Keeps `other_enemy_nbs` as the primary sort key; on ties, sorts by ascending `GetProvinceDistance(src, target)` (`0x0044A9C0`).
2. **Fast-Capture Spearhead Override (`0x00DEBDA7` inside `Cave_P54_SpearheadPolicy`):** After `direct_divs >= spearhead_cap`, computes `cand_eta = dist / speed` and `best_direct_eta` (minimum ETA across non-support attackers in `[target_fp + 0x72]`). If `cand_eta <= best_direct_eta * SupportAttackFastSpearheadEtaRatio`, allows up to `SupportAttackFastSpearheadDivs` direct-attack divisions while strictly respecting the source's `effective_keep` floor.
3. **AI Synchronized Arrival Control (`0x0068834D`):**
   - `0` = vanilla (always sync all `mission = 1` attackers)
   - `1` = disabled (default; every attacker marches at full speed)
   - `2` = skip sync when arrival spread (`max_h - min_h`) exceeds `SupportAttackSyncMaxSpreadHours` (default `24`)

---

## INI Keys (`[FrontAI]` in `db/mod_settings.ini`)

| Key | Default | Range | Purpose |
|---|---:|---|---|
| `SupportAttackDistTieBreak` | `1` | `0/1` | Tie-break equal-exposure sources by distance to target |
| `SupportAttackFastSpearheadDivs` | `2` | `0..6` | Max direct-attack divisions a faster source may send after `spearhead_cap` |
| `SupportAttackFastSpearheadEtaRatio` | `0.75` | `0.05..1.00` | Required ETA ratio vs `best_direct_eta` |
| `SupportAttackSyncArrivalMode` | `1` | `0/1/2` | `0`=vanilla, `1`=off, `2`=spread cutoff |
| `SupportAttackSyncMaxSpreadHours` | `24` | `>= 0` | Max ETA spread (hours) when mode = `2` |

---

## Memory Map (Unused Patch 54 Tail — No PE Resize)

| Region | VA Range | Size | Notes |
|---|---|---|---|
| `Data_P67` | `0x00DEC180..0x00DEC1A4` | 36 B | 5 INI params + 4 float constants |
| `Str_P67` | `0x00DEC1B0..0x00DEC252` | 162 B | `[FrontAI]` and key names |
| `Code_P67` | `0x00DEC280..0x00DEC6D8` | 1,112 B | 4-slot 5B jump table, 4 helpers, 4 caves |
| Free Tail | `0x00DEC6D8..0x00DEC800` | 296 B | Zero-filled before Patch 55 (`0x00DEC800`) |

---

## Hook Table

| Hook | VA | Orig Bytes | Purpose |
|---|---|---|---|
| `Hook_P67_LoaderChain` | `0x00DF8D02` | 5 B | Chains from Patch 66 loader tail, jumps to `0x00DCB6F0` |
| `Hook_P67_SourceDistTieBreak` | `0x00686D47` | 5 B | Distance tie-break in source-province insertion sort |
| `Hook_P67_FastSpearheadOverride` | `0x00DEBDA7` | 8 B | Fast-ETA direct-attack override inside `Cave_P54_SpearheadPolicy` |
| `Hook_P67_SyncArrivalMode` | `0x0068834D` | 10 B | AI `CSynchronizeArrivalCommand` mode gate |

---

## Verification

- `gen_patch67.py --check`: `385` instructions decoded, `0` bad targets, all `4` hook sites matched, `0` collisions in `0x00DEC180..0x00DEC7FF`.
- `tools/patch_darkest_hour.bat -Apply` & `-Verify` passed cleanly (`SHA256 = 34CC71E45F1B6E59C20B376BFCD661F3D0EE41D1DAFD9554E821FB51391F9631`).
- Post-patch Capstone check verified all `4` hook jumps, `4` jump-table slots, `Data_P67`, and `296` B zero margin before Patch 55.
