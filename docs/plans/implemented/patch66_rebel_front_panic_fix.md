# Patch 66: Rebel Front Panic & Exact `max_front_ratios[REB]` Calibration

**Status:** Implemented & Applied  
**Generator:** `scw_tuning/scripts/gen_patch66.py`  
**Patcher:** `tools/patch_darkest_hour.bat` (`$PATCH66_CHUNKS`)  
**INI Key:** `[AI] FixRebelFrontPanic = 1` (default `1`) in `db/mod_settings.ini`  
**Patched Binary SHA256:** `65D2B7F5ADD733472E561EA4AB271B0F9E0D9986F86583B00B07BC3BD2F72284`  

---

## Root Cause

In `autosave2.eug` (`01:00 Jan 6, 1940`), Germany sent **86 of its 101 `CFrontAI` divisions** off the French border against **3 `REB` divisions** in `468` (Hradec Kralove). Live inspection of `GER`'s `CFrontAI` objects revealed three interlocking vanilla bugs plus two calibration mismatches:

1. **`m_bFacingHuman` Bug (`0x0068353F`):** `g_CountryControllerType[0x158]` stores `0=AI`, `1=local human`, `2=MP human`, `4=REB`, `5=ALI`. Vanilla checked `test edx, edx` (`!= 0`) instead of `1 || 2`, setting `[CFrontAI + 0x124] = 1` on any front bordering `REB` or `ALI`. This:
   - Disabled `max_front_ratios[REB]` in both vanilla (`0x00696718`/`696887`/`696ACC`) and Patch 33 (`0x00DD4DB3`), replacing it with `default max_front_ratio * 1.25` (`3.5 * 1.25 = 4.375`).
   - Set country-wide `any_front_faces_human` (`0x006960F0`), multiplying `max_front_ratio` by `0.50` on every other AI-facing front (halving France from `3.5` to `1.75`).
   - Selected `distrib_vs_human` and `panic_ratio_vs_human` instead of `*_vs_ai`.
2. **`CFrontAI::UpdateEnemyCount` (`0x0068A4E0`) Scoping Bug:** `seen_enemy_provs` is reset per friendly border province, so `468` (surrounded by 7 German tiles) counted its 3 rebel divisions **7 times** (`[+0xFC] = 21`). `21 * 4.375 * 0.95 = 87.28` divisions (matching the 86 sent).
3. **Pass 1 `scale` Collapse (`0x006967C8..0x00696801`):** A newly spawned 0-division rebel front set `scale = 1.0 - 0.5 * (1.0 - 0.0) = 0.50` country-wide, compounding with `any_front_faces_human` to collapse France's release threshold from `5.20` to `2.05`.
4. **`prov_count + 2` Floor, `ScaleFrontRatioByProvincePrio`, `RequestFrontDivisions` & `MinFrontTileDivisions`:**
   - Vanilla inflated `eff_enemy = max(enemy_divs, prov_count + 2)` in `BalanceFrontsAndGarrisons` (`9` instead of `3`).
   - `CFrontAI::MoveUnitsToFront` (`0x00683A1A..0x00683A9A`) bypassed `panic_ratio` when `our_divs == 0` and requested up to `prov_count` divisions (`7`).
   - Patch 31 `MinFrontTileDivisions = 3` allowed local capture of up to `3 * 7 = 21` divisions around `468`.

---

## Changes Applied (Pure-`REB` Fronts Only)

Regular AI and human war fronts retain their exact vanilla behavior and ~2x `UpdateEnemyCount` calibration.

1. **`m_bFacingHuman` (`0x0068353F`):** Only `g_CountryControllerType[tag]` equal to `1` or `2` sets `[CFrontAI + 0x124] = 1`.
2. **Exact Deduplicated Rebel Count (`0x0068A501`):** Shared helper `fn_P66_CheckPureRebelFront` (`0x00DF8A82`, integer-only / FPU-safe) checks whether every war enemy on the front is `REB` (`0x157`) and returns the exact deduplicated rebel division count (checking both hostile armies inside friendly front provinces and adjacent non-impassable `REB`-controlled provinces via a 64-entry stack `seen[]` array).
3. **`BalanceFrontsAndGarrisons` & Patch 33:**
   - Pass 1 (`0x006966F0`): Skips pure-`REB` fronts so rebel spawns never trigger a country-wide `scale = 0.50` collapse.
   - Pass 2 (`0x006968D2`) & Pass 3 (`0x00696A51`): Uses `eff_enemy = max(1, actual_reb_divs)` (skipping `prov_count + 2` floor; empty rebel province still gets `1` at `REB = 1.0`).
   - Patch 33 (`0x00DD4E11`): Skips `ScaleFrontRatioByProvincePrio` on pure-`REB` fronts.
4. **Urgent Requests & Local Capture (Preserves Cross-Front Borrowing):**
   - `0x00683A1A`: Computes `reb_target = floor(max_front_ratios[REB] * max(1, actual_reb_divs) + 0.001)` via `fn_P66_CalcRebelTarget` (`0x00DF8C8E`). If `our_divs >= reb_target`, clears panic cooldown and returns; otherwise requests exactly `reb_target - our_divs` via vanilla `RequestFrontDivisions` (so nations like Japan without rear garrisons can still borrow from China).
   - Patch 31 `fn_TileNeedsMinDivs` (`0x00DD8B98`): Disables `MinFrontTileDivisions` per-tile bypass on pure-`REB` fronts.
   - Patch 31 `fn_FrontOverCap` (`0x00DD87C2`): Caps local capture on pure-`REB` fronts at `reb_target`.

---

## Memory Map (`.mod` Free Tail — No PE Resize)

| Region | VA Range | Size | Notes |
|---|---|---|---|
| `Data_P66` | `0x00DF8A20..0x00DF8A28` | 8 B | `FixRebelFrontPanic` (`uint32 = 1`), `g_fP66Eps` (`float32 = 0.001f`) |
| `Str_P66` | `0x00DF8A30..0x00DF8A43` | 19 B | `"FixRebelFrontPanic\0"` (reuses `"AI\0"` @ `0x00DF8620`) |
| `Code_P66` | `0x00DF8A50..0x00DF8EE0` | 1,168 B | 10-slot 5B jump table (`0x00DF8A50..0x00DF8A81`), 2 helpers, 10 caves |
| Free Tail | `0x00DF8EE0..0x00DF9000` | 288 B | Zero-filled |

---

## Hook Table

| Hook | VA | Orig Bytes | Purpose |
|---|---|---|---|
| `Hook_P66_LoaderChain` | `0x00DF872B` | 5 B | Reads `[AI] FixRebelFrontPanic` (default `1`), chains to `0x00DCB6F0` |
| `Hook_P66_FixFacingHuman` | `0x0068353F` | 8 B | Limits `m_bFacingHuman` to controller types `1` / `2` |
| `Hook_P66_UpdateEnemyCount` | `0x0068A501` | 6 B | Stores exact dedup rebel div count on pure-`REB` fronts |
| `Hook_P66_Pass1SkipRebel` | `0x006966F0` | 7 B | Skips pure-`REB` fronts in Pass 1 `scale` loop |
| `Hook_P66_Pass2RebelEffEnemy` | `0x006968D2` | 6 B | Uses `max(1, actual_reb_divs)` in Pass 2 |
| `Hook_P66_Pass3RebelEffEnemy` | `0x00696A51` | 6 B | Uses `max(1, actual_reb_divs)` in Pass 3 |
| `Hook_P66_SkipPrioScaleForRebel` | `0x00DD4E11` | 7 B | Skips `ScaleFrontRatioByProvincePrio` on pure-`REB` fronts |
| `Hook_P66_UrgentRequestRebelCap` | `0x00683A1A` | 6 B | Caps `RequestFrontDivisions` demand to `reb_target - our_divs` |
| `Hook_P66_TileNeedsMinDivsRebel` | `0x00DD8B98` | 7 B | Disables `MinFrontTileDivisions` on pure-`REB` fronts |
| `Hook_P66_FrontOverCapRebel` | `0x00DD87C2` | 7 B | Caps `fn_FrontOverCap` at `reb_target` on pure-`REB` fronts |

---

## Verification

- `gen_patch66.py --check` passed: 351 instructions decoded, 0 bad targets, all 10 hook sites matched, 0 collisions.
- `tools/patch_darkest_hour.bat -Apply` applied Patches 1–66 cleanly from `Darkest Hour_original.exe` (`SHA256 = 65D2B7F5ADD733472E561EA4AB271B0F9E0D9986F86583B00B07BC3BD2F72284`).
- `tools/patch_darkest_hour.bat -Verify` confirmed all signatures including `Patch 66 (Rebel Front Panic Fix)`.
- Post-patch Capstone check verified all 10 hook jumps, 10 jump-table slots, `Data_P66`, `Str_P66`, and 288 B remaining zero tail.
- Pending user manual test on Jan 1, 1940 save (`max_front_ratios = { REB = 1 }`, `panic_ratio_vs_ai = 3.5`).
