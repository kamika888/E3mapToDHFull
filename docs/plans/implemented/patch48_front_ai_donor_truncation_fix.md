# Patch 48 — Front AI Loop B Donor Truncation & Empty-Tile Starvation Fix

**Date:** 2026-12-19  
**Config toggle:** `[FrontAI] FixFrontAIDonorTruncation = 1` in `db/mod_settings.ini` (`0` restores retail behavior)  
**Generator:** `scw_tuning/scripts/gen_patch48.py`  
**Patcher:** `tools/patch_darkest_hour.bat`  
**Patched `Darkest Hour.exe` SHA-256:** `6FEEB981029C621452C4C52CB9EB4F0F11E8570A262AC1BA5308DD8F43856C4D`  
**Previous SHA-256 (`$PREV_V118_SHA256`, Patch 47):** `EF87E290BE468374C1B23468287A97D31A56C76239D034F5FD06B3C7DD75508C`  
**Status:** Implemented & Verified (Patch 48) — applied, binary-verified, and gameplay-verified on `autosave3.eug`.

---

## 1. Root Cause Analysis (`autosave3.eug` / `stem_debug.csv`)

In `autosave.eug` (May 18, 1938), `autosave2.eug` (May 19, 1938), and `autosave3.eug` (May 25, 1938), Nationalist Spain (`SPA`) held `3196` (Plasencia) — a critical North-South corridor bottleneck bordering `3194` (Mostoles, 11 `SPR` divisions) — with **0 divisions** despite `stem_debug.csv` reporting `NormAIPrio = 7.4`, `IsBottleneck = 1`, `AggNeckQuota = 0.349`, and `FinalAIPrio = 9.2`. No SPA division moved across any of the three saves.

Disassembly of `CFrontAI::MoveUnitsToFront` Loop B (`0x00684482`–`0x00684FEE`) and its donor-search BFS helper (`0x006851D0`–`0x006853BB`) exposed **three coupled retail integer-truncation bugs**:

### Bug 1 (Primary cause in `autosave3.eug`) — `0.8x` dampener + double `_ftol()` zeroes all `1`-division surpluses (`0x00684788`–`0x006847D2`)
1. Loop B computes `surplus_int = _ftol((avail / total - target_share) * total)` (`0x00684788`, truncating toward zero via `0x007A5EEC`).
2. Whenever `total_front_divs > 1.4 * num_front_provs + 5.0` (`[0x7F3AA8] = 1.4`, `[0x7E6830] = 5.0` — for SPA, `75 > 14 * 1.4 + 5.0 = 24.6`), retail runs:
   ```c
   surplus_int = _ftol(surplus_int * 0.8f); // [0x7E68D8] = 0.8f
   ```
3. Every province with excess in `[1.0, 2.0)` gets `_ftol()`'d to `1`, then `_ftol(1 * 0.8f) = 0`, rejecting the donor at `0x0068480C`.

In `autosave3.eug`, **all 8 over-garrisoned SPA frontline provinces** sat inside `(1.0, 2.0)` excess:

| Prov | Name | Divs | `FinalAIPrio` | Excess | Retail `surplus_int` |
|---|---|---:|---:|---:|---:|
| `3183` | Avila (adjacent to `3196`, idle `XXV` 1d) | 5 | 3.8 | +1.2 | `1 * 0.8` → **0** |
| `961` | Segovia | 7 | 5.4 | +1.6 | `1 * 0.8` → **0** |
| `340` | Soria | 7 | 5.6 | +1.4 | `1 * 0.8` → **0** |
| `2244` | Pamplona | 13 | 11.6 | +1.4 | `1 * 0.8` → **0** |
| `3185` | Tudela | 12 | 10.5 | +1.5 | `1 * 0.8` → **0** |
| `347` | Seville | 6 | 4.6 | +1.4 | `1 * 0.8` → **0** |
| `351` | Cordoba | 3 | 1.5 | +1.5 | `1 * 0.8` → **0** |
| `2243` | Logrono | 2 | 0.2 | +1.8 | `1 * 0.8` → **0** |

The remaining 3 surplus tiles (`1157` Cadiz `+0.7`, `7164` Don Benito `+0.8`, `3202` Andujar `1` idle vs `0.2` = `+0.8`) were already `< 1.0`, while `3197` Trujillo (`6` vs `6.9`) and `3200` Jerez (`6` vs `8.0`) were in deficit. Thus Loop B saw **0 eligible donors** on the entire front despite `75` Front-AI divisions (`sum(FinalAIPrio) = 75.2`).

*(Note: `3196 = -2.8` in `ai/nations/SPA_consolidate.ai` is NOT the cause — STEM Hook 8D applies `fabs(-2.8) = 2.8` for Loop B share calculation while blacklisting evacuation.)*

### Bug 2 (General empty-tile deadlock) — Sub-unit surpluses (`0 < avail - target < 1.0`) truncated to `0` (`0x0068530B`, `0x00684788`)
Even without Bug 1, if an empty frontline tile (`0` divs) faces neighbors whose surpluses are all in `(0.0, 1.0)`, `_ftol()` truncates every neighbor to `0` in both Helper BFS (`0x0068530B`) and Loop B (`0x00684788`).

### Bug 3 (Quiet empty-tile gap) — Empty frontline tiles with `0 < FinalAIPrio < 1.0` get `deficit = 0` (`0x0068458A`–`0x0068459A`)
Retail only forces `deficit = 1` for empty tiles with `target < 1.0` when `distrib_mode == 0` (`equal`), leaving them unrequested in `reactive` (`1`), `offensive` (`2`), and `defensive` (`3`) modes.

---

## 2. Why Patch 48 Cannot Cause Ping-Pong Oscillation

- **Bug 1 fix (`max(1, _ftol(surplus_int * 0.8f))` for `surplus_int >= 1`):** A move requires `avail_A - target_A >= 1.0` and `target_B - cur_B >= 1.0`. After transferring 1 division, `A` still has `>= target_A` and `B` still has `<= target_B`, strictly reducing total front error by `2.0` per move. Large surpluses (`2→1`, `3→2`, `4→3`, `5→4`) retain the `0.8f` dampener.
- **Bug 2 fix (promote `surplus_int = 1` when `receiver_divs == 0 && avail >= 2 && float_surplus > 0.0f`):** After sending 1 division from `A` to empty `R`, `A`'s new deficit is `1.0 - (avail_A - target_A) < 1.0` (which `_ftol()`s to `0`), and `R` is no longer empty (`cur_R == 1`), immediately returning to the normal `>= 1.0` threshold. `avail >= 2` ensures `A` is never emptied.
- **Bug 3 fix (`deficit = 1` for `receiver_divs == 0` regardless of `distrib_mode`):** Hook site `0x00684585` is only reached when `target_share > cur_share` (`> 0.0f` when `cur == 0`), so STEM-evacuated tiles (`FinalAIPrio == 0.0`) remain excluded.

---

## 3. Binary Layout & Hooks (`.mod` section)

| Symbol | VA | File Offset | Size | Purpose |
|---|---:|---:|---:|---|
| `Data_P48_Enable` | `0x00DDE100` | `0x00499100` | 4 B | `u32` INI toggle (`FixFrontAIDonorTruncation`, default `1`) |
| `Data_P48_ReceiverEmpty` | `0x00DDE104` | `0x00499104` | 1 B (+3B pad) | `u8` flag: `1` when current Loop B receiver has `0` divs |
| `Str_P48_Section` | `0x00DDE108` | `0x00499108` | 8 B | `"FrontAI\0"` |
| `Str_P48_Key` | `0x00DDE110` | `0x00499110` | 32 B | `"FixFrontAIDonorTruncation\0"` |
| `Loader_P48_ReadConfig` | `0x00DDE130` | `0x00499130` | 33 B | Reads `[FrontAI] FixFrontAIDonorTruncation` via `ebx` (`GetPrivateProfileIntA`), jumps to `0x00DCB6F0` |
| `Cave_P48_ReceiverDeficit` | `0x00DDE154` | `0x00499154` | 59 B | Records `Data_P48_ReceiverEmpty`, forces `deficit = 1` for empty non-evacuating tiles in all modes |
| `Cave_P48_BfsDonorSurplus` | `0x00DDE190` | `0x00499190` | 40 B | Promotes sub-unit positive surplus to `1` in BFS when `ReceiverEmpty && avail >= 2` |
| `Cave_P48_LoopBDonorSurplus` | `0x00DDE1B8` | `0x004991B8` | 68 B | Checks `float_surplus > 0.0f` before `_ftol`; promotes to `1` when `ReceiverEmpty && avail >= 2` |
| `Cave_P48_LoopBDampener` | `0x00DDE1FC` | `0x004991FC` | 30 B | Clamps dampened surplus to `max(1, _ftol(surplus_int * 0.8f))` when original `surplus_int >= 1` |

### Hook Sites (all 5-byte `rel32`)

| Hook | VA | File Offset | Original Bytes | Replacement |
|---|---:|---:|---|---|
| `Hook_P48_LoadConfig` | `0x00DDE0DC` | `0x004990DC` | `e9 0f d6 fe ff` (P47 tail jmp) | `jmp 0x00DDE130` |
| `Hook_P48_ReceiverDeficit` | `0x00684585` | `0x00284585` | `89 45 d0 75 17` | `jmp 0x00DDE154` |
| `Hook_P48_BfsDonorSurplus` | `0x0068530B` | `0x0028530B` | `e8 dc 0b 12 00` | `call 0x00DDE190` |
| `Hook_P48_LoopBDonorSurplus` | `0x00684788` | `0x00284788` | `e8 5f 17 12 00` | `call 0x00DDE1B8` |
| `Hook_P48_LoopBDampener` | `0x006847CB` | `0x002847CB` | `e8 1c 17 12 00` | `call 0x00DDE1FC` |

### Verification Status
- `scw_tuning/scripts/gen_patch48.py` assembled cleanly with `keystone` and passed `capstone` disassembly verification.
- `tools/patch_darkest_hour.bat -Apply -Auto` patched both `Darkest Hour_modified.exe` and `Darkest Hour.exe` to SHA-256 `6FEEB981029C621452C4C52CB9EB4F0F11E8570A262AC1BA5308DD8F43856C4D`.
- Post-patch `capstone` disassembly of all 5 hooks and caves in `Darkest Hour.exe` matched verbatim; `tools/patch_darkest_hour.bat -Verify` reported all patches including Patch 48 cleanly.
- `tools/patch_darkest_hour.bat` and `db/mod_settings.ini` confirmed valid `cp1252`.
- Gameplay verification on `autosave3.eug` complete.
