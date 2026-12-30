# Patch 69: Hybrid Front AI Distribution Mode (`hybrid` Keyword + Global Override & INI Weights)

**Status:** Implemented & Binary-Verified
**Target:** Darkest Hour v1.05.2 (`TENE`), `.mod` free region `0x00DEE400..0x00DEED06` (no PE resize; `4,858 B` remain free before `0x00DF0000`)
**Patched Binary SHA256:** `FD057A6C23B6AABFBEF478C5856E848EC1207533240991DF7A07C51DDD802E56` (`Darkest Hour.exe == Darkest Hour_modified.exe`)
**Patcher Bat SHA256:** `9E236A3401F353BC4908C4FE8BE66506F77AF0881BF777160B57275DFBF47522` (synced identically in `tools/patch_darkest_hour.bat` and game root `patch_darkest_hour.bat`)
**Generator Script:** [`scw_tuning/scripts/gen_patch69.py`](../../scw_tuning/scripts/gen_patch69.py)
**Related:** [Front AI Architecture](../../engine/front_ai.md), [Patch 48](patch48_front_ai_donor_truncation_fix.md), [Patch 68](patch68_front_province_priorities_and_disconnected_donors.md)

---

## 1. Overview & Motivation

Retail Darkest Hour forces every front to pick a single distribution mode (`even`, `reactive`, `defensive`, `offensive`, or `op_defensive`), sacrificing the strengths of the others:
- Pure `reactive` causes mutual AI-vs-AI concentration feedback loops (gain `1.0` with no static anchor) and can starve quiet sectors.
- `defensive` ignores enemy threat concentrations.
- `op_defensive` only trims exposed salients.
- `even` ignores both threat and strategic value.

Patch 69 adds a new distribution mode enum **`5` (`hybrid`)** for both `distrib_vs_ai` and `distrib_vs_human` that computes a convex weighted blend of `reactive`, `defensive`, `even`, and `op_defensive` right inside `Hook 8D` (`Cave_FrontAI_NormalizeFrontShares`), feeding directly into `front.province_priorities`, `max_stack` water-fill, STEM Stage B, Patch 48's empty-tile floor, and Patch 68's Loop A/B/Pass 3/`RequestFrontDivisions`.

> **Retail compatibility note:** Unpatched retail `Darkest Hour.exe` parses unknown `distrib_vs_ai`/`distrib_vs_human` keywords as `offensive` (`3`). Gate `.ai` loads of `hybrid` behind the patched-binary check (and revert to `defensive`/`reactive` if migrating a save back to retail), or keep retail keywords and use `HybridFrontDistributionOverride`.

---

## 2. Blending Formula

For each eligible front province $i$ (matching `Hook 8D`'s exact eligibility filter: `prov_id` in `1..0x1F54`, `[fp + 0x8D] == 0`, STEM non-injected/non-basin when enabled, valid `CProvince*`, `!FUN_004E9500`, `!FUN_004E9440`):

$$S_{\text{hybrid}}(i) = w_r \frac{w_{30}(i)}{\sum w_{30}} + w_d \frac{w_{34}(i)}{\sum w_{34}} + w_e \frac{1}{N_{\text{elig}}} + w_o \frac{\text{friendly\_nbs}(i)}{\sum \text{friendly\_nbs}}$$

- Negative and NaN component values are clamped to `0`.
- Weights are clamped to `[0.0, 10.0]` on load and auto-normalized to sum to `1.0` at runtime.
- If the configured weight sum is `<= 0.0001`, the blend falls back to pure `even` (`w_e = 1.0`).
- If any dynamic denominator (`SumW30`, `SumW34`, `SumFnbs`) is `<= 0.0001`, that component's normalized weight is folded into `even`.
- Weight set selection uses `[CFrontAI + 0x124]` (`0` = AI weights, non-zero = Human weights).
- `offensive` is intentionally omitted from the linear blend (mixing $+S_{\text{react}}$ and $-S_{\text{off}}$ cancels toward `even`); targeted breakthroughs are handled via `front.province_priorities` (Patch 68).

---

## 3. `db/mod_settings.ini` Keys (`[FrontAI]`)

```ini
HybridFrontDistributionOverride = 0
HybridWeightReactiveAI = 0.40
HybridWeightDefensiveAI = 0.25
HybridWeightEvenAI = 0.20
HybridWeightOpDefensiveAI = 0.15
HybridWeightReactiveHuman = 0.55
HybridWeightDefensiveHuman = 0.20
HybridWeightEvenHuman = 0.15
HybridWeightOpDefensiveHuman = 0.10
```

- `HybridFrontDistributionOverride` (clamped `0..2`):
  - `0` = Only fronts explicitly set to `hybrid` (default)
  - `1` = Also upgrade `defensive` (`2`) and `op_defensive` (`4`) to `hybrid`
  - `2` = Upgrade all distribution modes (`0..4`) to `hybrid`

---

## 4. Layout & Hooks

| Blob | VA Range | File Offset | Size |
| :--- | :--- | :--- | ---: |
| `Data_P69` | `0x00DEE400..0x00DEE457` | `0x004A9400` | `88 B` |
| `Str_P69` | `0x00DEE500..0x00DEE5F3` | `0x004A9500` | `244 B` |
| `Code_P69` | `0x00DEE700..0x00DEED05` | `0x004A9700` | `1,542 B` (`442` insns, `0` bad targets, `14` unique ext targets verified) |

| Hook | Hook VA | FO | Size | Jump Slot | Purpose |
| :--- | :--- | :--- | ---: | :--- | :--- |
| `Hook_P69_LoaderChain` | `0x00DEDDBD` | `0x004A8DBD` | 5 B | `0x00DEE700` | Chains from Patch 68 loader tail, reads `[FrontAI]` keys, continues to `0x00DCB6F0` |
| `Hook_P69_ParseDistribAI` | `0x006C0AC2` | `0x002C0AC2` | 10 B | `0x00DEE705` | Case-insensitive `"hybrid"` match at `[ebp + 0x410]` -> `[ebx + 0x88] = 5` (else `3`) |
| `Hook_P69_ParseDistribHuman` | `0x006C0B2F` | `0x002C0B2F` | 10 B | `0x00DEE70A` | Case-insensitive `"hybrid"` match at `[ebp + 0x410]` -> `[ebx + 0x8C] = 5` (else `3`) |
| `Hook_P69_SaveDistribAI` | `0x006BFEB7` | `0x002BFEB7` | 12 B | `0x00DEE70F` | Serializes enum `5` via `0x0053E770("hybrid")` (else `0x0053E740(0x25D)`) |
| `Hook_P69_SaveDistribHuman` | `0x006C01D4` | `0x002C01D4` | 12 B | `0x00DEE714` | Serializes enum `5` via `0x0053E770("hybrid")` (else `0x0053E740(0x25D)`) |
| `Hook_P69_Hook8DPreScan` | `0x00DD23DA` | `0x0048D3DA` | 8 B | `0x00DEE719` | Checks mode/`HybridFrontDistributionOverride`, pre-scans denominators, normalizes & caches weights |
| `Hook_P69_Hook8DWeight` | `0x00DD24EA` | `0x0048D4EA` | 5 B | `0x00DEE71E` | Outputs blended `ST(0)` share into `Hook 8D` when `g_CurIsHybrid == 1` |

---

## 5. Verification

- `python scw_tuning/scripts/gen_patch69.py --check`: `Data_P69` (`88 B`), `Str_P69` (`244 B`), `Code_P69` (`1,542 B`, `442` insns, `0` bad targets), all 7 hook sites verified.
- `tools/patch_darkest_hour.bat -Apply -Auto` & `-Verify -Auto`: both `Darkest Hour.exe` and `Darkest Hour_modified.exe` report `Patched (all fixes)` with identical SHA-256 `FD057A6C23B6AABFBEF478C5856E848EC1207533240991DF7A07C51DDD802E56`.
- Live Capstone audit of `Darkest Hour.exe`: all 7 hook sites jump cleanly to `0x00DEE700..0x00DEE71E` with proper NOP padding, `Code_P69` matches generator output byte-for-byte with all 14 unique external targets verified, zero gaps preserved (`144 B` after P68, `4,858 B` before `0x00DF0000`).
- During implementation, the Capstone audit caught a 30-byte truncation in the initial bat paste of `Code_P69` (`1,512 B` vs `1,542 B`); chunks were rewritten directly from `gen_patch69.py`, rebuilt, and re-verified byte-for-byte.
