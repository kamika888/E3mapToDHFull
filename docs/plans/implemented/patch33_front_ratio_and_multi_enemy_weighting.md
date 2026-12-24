# Patch 33: Front-Level `province_priorities` Scaling & Multi-Enemy Weighted `max_front_ratios` (Implemented & Verified)

> [!NOTE]
> **Status: Implemented & Verified (`SHA256 = 596A309A88F5DDB888D2CEE6295600FA6A1F867A091014787B33F9C30330AE3A`).** Deployed to `Darkest Hour_modified.exe` and `Darkest Hour.exe` via `patch_darkest_hour.bat`, with `Option C` proportional release cushion, `stem_debug.csv` `NormAIPrio` owner-tag tracking, and `.ai` files untouched.

---

## Executive Summary & Goals

Darkest Hour's retail Front AI suffers from two structural seams that prevent script authors from directing troops cleanly across theaters:

1. **Micro-Front Isolation (`province_priorities` Ignored Globally)**:
   - `CFrontAI` balances `front.province_priorities` strictly *within* a single contiguous `CFrontAI` front object, while `CMilitaryAI::BalanceFrontsAndGarrisons` ignores `province_priorities` completely.
   - Whenever a lake, impassable border, or allied country boundary splits a sector into its own micro-front (such as `CHI`'s 4-province `CHC`-soil Shanxi front `{5563, 1226, 2520, 5564}`), lowering all four tiles to `0.2` cancels out completely (`0.2 / 0.8 = 25%` each) and `BalanceFrontsAndGarrisons` still feeds that micro-front up to its full `max_front_ratio = 5.5`.
   - **Proposed Fix (`ScaleFrontRatioByProvincePrio`)**: Multiply each `CFrontAI` front's effective `max_front_ratio` by the clamped average `|front.province_priorities|` (`avg_prio`) across its frontline provinces.

2. **Single-Enemy Blindness (`max_front_ratios` Uses Largest Enemy Only)**:
   - `CFrontAI::GetPrimaryEnemy()` (`0x00689E70`) returns only the single enemy controlling the most provinces adjacent to the front.
   - When `JAP` is at war with both `CHI` and `ENG`/`U02` on a contiguous Asian mainland front, `GetPrimaryEnemy()` picks `CHI` and applies `CHI`'s ratio (`0.10`-`0.90`) to the entire continent, ignoring `ENG = 4.0` / `U02 = 3.0` in Burma/India both at the front-budget level (`BalanceFrontsAndGarrisons`) and inside tile distribution (`CFrontAI::MoveUnitsToFront`).
   - **Proposed Fix (`EnableMultiEnemyFrontRatios`)**: Compute a multi-enemy weighted `max_front_ratio` across all war enemies bordering the front, paired with mode-aware per-enemy sector weighting inside STEM's `CFrontAI` normalization hook (`0x00DD254E`).

---

## Does This Require `strict_front_release = 1`?

**No -- it works cleanly without `strict_front_release = 1`.**

In retail `CMilitaryAI::BalanceFrontsAndGarrisons` (`0x006967C5`-`0x00696983`, hooked via Patch 24 at `0x00DD648D`):
- **Pass 1** computes a country-wide scarcity scalar `scale` (`[ebp - 0x34] = 1.0 - 0.5 * (1.0 - fill_frac) = 0.5 + 0.5 * fill_frac`, clamped `[0.5, 1.0]`).
- **Pass 2** releases excess corps from front $f$ whenever:

$$\text{ratio}(f) > \text{eff\_max\_front\_ratio}(f) \times \text{scale} \times \text{FrontReleaseRatioMultiplier} + \text{FrontReleaseRatioAdditive}$$

With default `mod_settings.ini` values (`FrontReleaseRatioMultiplier = 1.2`, `FrontReleaseRatioAdditive = 1.0`, `FrontReleaseUseScale = 1`):

### Concrete Example: `CHI` Shanxi Pull-Back (`autosave4.eug`, `strict_front_release = 0`)
- `CHI`'s Inner Mongolia front (`1208 = 2.0`, `3751 = 2.0` -> `avg_prio = 2.0`) has raw ratio `~2.18` against `5.5 * 2.0 = 11.0` (`fill_frac ~ 0.20`), yielding **`scale ~ 0.60`**.
- `CHI`'s Shanxi micro-front (`5563 = 0.6`, `1226/2520/5564 = 0.2` -> `avg_prio = 0.30`):
  - `eff_max_front_ratio = 5.5 * 0.30 = 1.65`
  - **Vanilla release threshold (`strict_front_release = 0`)**: `1.65 * 0.60 * 1.2 + 1.0 =` **`2.19:1`** (~44 divisions vs ~20 raw `JAP` divs).
  - Current Shanxi strength in `autosave4.eug` is **`61` divisions (`3.05:1`)** -> **immediately releases ~17 `CHI` divisions** from Shanxi to Central/Southern China & Inner Mongolia without needing `strict_front_release = 1` (or **~25 divisions** if `5563` is also lowered to `0.2`, dropping `eff_max_front_ratio` to `1.10` and the release threshold to `1.79:1`).

---

## Answering Your Question: Under Option A, Would `JAP` Still Focus Burma Even While Severely Outnumbered in China?

This splits into **two completely different situations** depending on whether China and Burma are **merged into one continental front** or **separated into two fronts**:

### Case 1: China and Burma Are Merged Into ONE Continental `CFrontAI` Front (Common in Late 1941-1942 Once Thailand Joins or Indochina/Yunnan Touches)
**YES -- regardless of Option A, B, or C.**

When China and Burma belong to the same `CFrontAI`, `BalanceFrontsAndGarrisons` does not move divisions between China and Burma at all -- **within-front normalization (`0x00DD254E`)** does! It distributes all `D_front` divisions on the shared front strictly in proportion to each enemy sector's `Budget(e) = max(EnemyDivs(e), BorderProvs(e)) * max_front_ratio(e)`:

- Example: Suppose `JAP` has **80 total mainland divisions** facing **300 `CHI` divs** (`CHI = 0.20` -> `Budget(CHI) = 60`) and **15 `ENG` divs** (`ENG = 4.0` -> `Budget(ENG) = 60`).
  - Even though `JAP` is outnumbered nearly **4:1** in China, `Budget(CHI) == Budget(ENG) == 60`, so within-front normalization allocates **40 divisions to Burma** and **40 divisions to China** automatically.
- Option A/B/C affects *only* releasing excess troops from one `CFrontAI` front to a *different* `CFrontAI` front in Pass 2.

### Case 2: China and Burma Are TWO SEPARATE `CFrontAI` Fronts (e.g., via Thailand Before Borders Connect Across Yunnan)
**Here Option A vs. Option B vs. Option C matters directly:**

Suppose `JAP` has `CHI = 0.15` (severely outnumbered in China, say `~80` `JAP` vs `300` `CHI` = **`0.27:1`**) and enters war with `ENG = 4.0` on a **separate** Burma front (`ENG` = 15 divs -> target 60 divs, currently 5 divs -> **`scale ~ 0.583`**):

| Variant | Additive Cushion Formula | `JAP` China (`CHI = 0.15`, `avg_prio = 1.0`, at `0.27:1`) | `CHI` Shanxi (`5.5 * 0.30 = 1.65`, at `3.05:1`) | Result for Separate China -> Burma Pull (`strict_front_release = 0`) |
|---|---|---|---|---|
| **Option A (Conservative)** | `+ 1.0` (unscaled) | Threshold: `0.15 * 0.583 * 1.2 + 1.0 =` **`1.105:1`** | Threshold: **`2.19:1`** (~44 divs kept) | **Does NOT pull from China.** At `0.27:1 < 1.105:1`, China releases 0 divisions; Burma only gets `CGarrisonAI` reserves & newly built troops (unless `strict_front_release = 1`). |
| **Option B** | `+ 1.0 * min(1.0, avg_prio)` | Threshold: `1.0` stays unscaled if China `avg_prio = 1.0` -> **`1.105:1`** | Threshold: `1.19 + 0.30 =` **`1.49:1`** (~30 divs kept) | Still needs `avg_prio < 1.0` in China (or `strict_front_release = 1`) to release existing China divisions to Burma; pulls `CHI` harder off Shanxi. |
| **Option C (Proportional Cushion for `< 1.0` Ratios)** | `+ 1.0 * min(1.0, eff_ratio)` | Threshold: `0.15 * 0.583 * 1.2 + 0.15 =` **`0.255:1`** | Threshold: `1.19 + 1.00 =` **`2.19:1`** (or `+ min(1.0, avg_prio)` -> `1.49:1`) | **DOES pull excess China troops to Burma** even at `0.27:1` without needing `strict_front_release = 1`, while keeping normal `eff_ratio >= 1.0` fronts protected by the full `+ 1.0` cushion! |

> [!TIP]
> **Key Takeaway on Option C vs Option A**:
> - For any normal front where `eff_max_front_ratio >= 1.0` (like `CHI`, `GER`, `SOV`), **`min(1.0, eff_ratio) == 1.0`**, so Option C behaves identically to Option A on standard fronts.
> - Only on explicitly **economy-of-force** fronts capped below `1.0:1` (like `JAP`'s `CHI = 0.15` or `REB = 0.10`, which intentionally hold outnumbered or secondary sectors) does the additive cushion shrink proportionally (`+ 0.15` instead of `+ 1.0`), so Pass 2 isn't permanently paralyzed below `1:1` and can shift divisions off China toward high-ratio Burma (`ENG = 4.0`).

---

## Deep Edge-Case & Regression Analysis

Tracing every interaction with retail `CFrontAI` / `CMilitaryAI`, `JAP.ai`, and Patches 18, 24, and 31 identified **6 potential pitfalls**, each with an explicit guardrail:

1. **STEM Evacuation Blacklists (`10.0` / `-1.0`) Inflating `avg_prio`**:
   - Scenario AI files use `province_priorities = { 187 = 10.0 }` or `187 = -1.0` as STEM evacuation blacklists. Naive averaging on a 2-province pocket `{187 = 10.0, 188 = 1.0}` would produce `avg_prio = 5.5` (or negative).
   - **Guardrail**: Always take `fabs(prio)` (matching STEM `0x00DD2FCA`), clamp each individual province's contribution to `[0.0, FrontPrioScaleMax]` **before** averaging across front provinces, and clamp the final `avg_prio` to `[FrontPrioScaleMin, FrontPrioScaleMax]` (defaults **`0.10`..`2.00`**).

2. **`distrib_vs_ai = defensive` Starving China When `ENG = 4.0` vs `CHI = 0.15`**:
   - `JAP.ai` uses **`distrib_vs_ai = defensive`**, where base tile weights are nearly flat (~`120` per tile, ignoring enemy strength). Naively multiplying Burma tiles by `4.0` and China tiles by `0.15` (`26.7x`) when Burma only has 2 `ENG` divisions would redirect ~70% of Japan's entire China army into an empty jungle and punch holes across China.
   - **Guardrail (Mode-Aware Budget Conservation)**:
     - In **`reactive` (1)** and **`offensive` (4)** modes (where enemy division count is already baked into raw tile weight), multiply tile weight by `GetMaxFrontRatio(e)`.
     - In **`defensive` (2)**, **`even` (0)**, and **`op_defensive` (3)** modes, multiply tile weight by each enemy sector's per-tile target density:
       $$\text{sector\_density}(e) = \frac{\max(\text{EnemyDivs}(e),\; \text{BorderProvs}(e))}{\text{BorderProvs}(e)} \times \text{GetMaxFrontRatio}(e)$$
   - **Numeric Proof** (`JAP` `defensive` merged front: 25 `CHI` border tiles / 300 `CHI` divs / `CHI = 0.15` -> `Budget = 45`; 5 `ENG` border tiles / 10 `ENG` divs / `ENG = 4.0` -> `Budget = 40`):
     - Front-level budget: `(300 * 0.15 + 10 * 4.0) / 310 * 310 =` **`85` divisions** (`45` China + `40` Burma).
     - China tile multiplier = `(300 / 25) * 0.15 = 1.8` -> 25 tiles total weight = `5400`.
     - Burma tile multiplier = `(10 / 5) * 4.0 = 8.0` -> 5 tiles total weight = `4800`.
     - Allocation: China receives `85 * (5400 / 10200) =` **`45.0` divs**; Burma receives **`40.0` divs**.
     - If Burma only has **2 `ENG` divs** (5 tiles): `w_ENG = max(2, 5) = 5` -> `Budget(ENG) = 20` (`4.0`/tile), total `65` divs -> China still receives **`45.0` divs** (zero starvation!) and Burma receives **`20.0` divs**.
     - On a **single-enemy** front, every tile receives the identical factor, which cancels out 100% identically to vanilla.

3. **Quiet or Thinly-Held Secondary Borders (e.g., 0-2 `ENG` Divs Across 5 Tiles)**:
   - Pure enemy-division weighting would compute `0 * 4.0 = 0` or `2 * 4.0 = 8` divs for a 5-tile jungle border.
   - **Guardrail**: Weight each enemy $e$ by $w_e = \max(\text{EnemyDivs}(e),\; \text{BorderProvs}(e))$ -- guaranteeing at least 1 unit of weight per border province facing $e$ and avoiding `0/0`.

4. **Release / Recapture Ping-Pong with Patch 24 & Patch 31 Guards**:
   - If Pass 2 (`0x00696871`) releases a unit using the new scaled ratio while Patch 24 (`0x00DD65A5`) or Patch 31 (`0x00DD8780`) checks the old unscaled ratio, the recapture guard would immediately pull the unit back into the released front next tick.
   - **Guardrail**: Route **all 5 front-ratio check sites** through one single shared helper (`fn_P33_ComputeEffectiveFrontRatio`):
     1. `BalanceFrontsAndGarrisons` Pass 1 (`0x00696702`)
     2. `BalanceFrontsAndGarrisons` Pass 2 (`0x00696871`)
     3. `BalanceFrontsAndGarrisons` Pass 3 (`0x00696AB6`)
     4. Patch 24 `GuardAlliedFrontRecapture` (`0x00DD65A5`)
     5. Patch 31 `fn_P31_ShouldBlockFrontCapture` (`0x00DD8780`)

5. **AI-vs-Human Handicaps (`byte [pFrontAI + 0x124] != 0`)**:
   - Retail intentionally skips `max_front_ratios[enemy]` when a front faces a human player (`byte [pFrontAI + 0x124] != 0`), using `max_front_ratio * 1.25` so the AI does not apply AI-vs-AI handicaps against a human player.
   - **Guardrail**: Preserve `[pFrontAI + 0x124] != 0` strictly -- multi-enemy `max_front_ratios` runs only on AI-vs-AI fronts (`[pFrontAI + 0x124] == 0`), while `avg_prio` still scales normally for theater geography.

6. **Junction Tiles Bordering Two Enemies (e.g., Yunnan Touching Both `CHI` and `ENG`)**:
   - **Guardrail**: For within-front tile weighting at `0x00DD254E`, take the **maximum** adjacent war-enemy weight (`type != 4`) so Burma border tiles are never diluted by a single neighboring `CHI` province.

---

## Technical Architecture & Proposed Changes

```mermaid
flowchart TD
    A["BalanceFrontsAndGarrisons\nPass 1 (0x696702) / Pass 2 (0x696871) / Pass 3 (0x696AB6)"] --> H["fn_P33_ComputeEffectiveFrontRatio"]
    B["Patch 24 Allied Guard (0xDD65A5)\nPatch 31 Domestic Guard (0xDD8780)"] --> H
    H --> C["1. Multi-Enemy Weighted Ratio\nsum(w_e * GetMaxFrontRatio(e)) / sum(w_e)\n(AI-vs-AI only; human uses default)"]
    C --> D["2. Clamp & Average front.province_priorities\neff_ratio *= clamp(avg(clamp(|prio|, 0, Max)), Min, Max)"]
    E["CFrontAI Normalization\n(Hook 8D @ 0xDD254E)"] --> F["fn_P33_GetTilePrioAndEnemyWeight"]
    F --> G["reactive/offensive: * max_ratio(adj_enemies)\ndefensive/even/op_def: * max_sector_density(adj_enemies)"]
```

### 1. Configuration (`db/mod_settings.ini`)
Proposed new `[AI]` settings (no changes required to `.ai` scripts):
```ini
; --- Front Ratio Priority Scaling & Multi-Enemy Weighting (Patch 33) ---
ScaleFrontRatioByProvincePrio = 1
FrontPrioScaleMin = 0.10
FrontPrioScaleMax = 2.00
EnableMultiEnemyFrontRatios = 1
```
*(Plus optional toggle for Option B/C additive scaling if selected.)*

### 2. Binary Hooks & Caves (Implemented)
- **Data & 21-Enemy Runtime Cache (`.mod` `0x00DD8CB0`-`0x00DD8E8F`, file offset `0x00493CB0`)**:
  - `0x00DD8CB0`-`0x00DD8D29` (122 bytes): `ScaleFrontRatioByProvincePrio` (`1`), `EnableMultiEnemyFrontRatios` (`1`), `FrontPrioScaleMin` (`0.10`), `FrontPrioScaleMax` (`2.00`), constants (`1.0`, `0.0`, `1.25`), and INI key strings.
  - `0x00DD8D30`-`0x00DD8E8F` (352 bytes zeroed): runtime cache header (`frontPtr`, `normGen`, `enemyCount`, `weightedRatio`) plus 21 war-enemy entries (`tagId`, `borderProvs`, `enemyDivs`, `maxRatio`).
- **`stemBuf` `NormAIPrio` Owner-Tag Expansion (`0x140000` -> `0x144000`)**:
  - Expands all 5 `VirtualAlloc` calls in STEM (`0x00DD13FC`, `0x00DD18F7`, `0x00DD1ACE`, `0x00DD2389`, `0x00DD36B4`) by 16 KB so `stemBuf + provId*2 + 0x140000` stores `(ownerTagId + 1)` without disturbing STEM BFS `+0x4C000`.
- **Block A Code (`.mod` `0x00DD8E90`-`0x00DD8FFD`, file offset `0x00493E90`, 365/368 bytes)**:
  - `Cave_P33_Init` (`0x00DD8E90`, hooked from `Cave_P31_Init2` exit `0x00DD8B87` / file `0x00493B87`): loads the 4 Patch 33 `[AI]` INI keys via `fn_P24_ReadIntINI` (`0x00DD63BB`) and `fn_P24_ReadFloatINI` (`0x00DD6380`), chaining to `0x00DCB0C0`.
  - `fn_P33_ComputeAvgPrio` (`0x00DD8ED7`): averages clamped `[0.0, FrontPrioScaleMax]` `|front.province_priorities[P]|` (`0x00DD2F97`) across front provinces and clamps to `[FrontPrioScaleMin, FrontPrioScaleMax]`.
  - `Cave_P33_OptionCAdditive` (`0x00DD8F6D`, hooked at `0x00DD64B2` / file `0x004914B2`): scales Patch 24's `+ 1.0` additive release cushion in Pass 2 by `clamp(eff_ratio, 0.0, 1.0)` when Patch 33 is enabled (`+ 1.0` unchanged if both Patch 33 toggles are `0` or `eff_ratio >= 1.0`).
  - `fn_P33_StampNormOwner` (`0x00DD8FAD`): stamps `pFrontAI->m_pCountry->m_Id + 1` into `stemBuf + provId*2 + 0x140000` whenever Hook 8D updates a tile.
  - `Cave_P33_CsvOwnerTag` (`0x00DD8FDE`, hooked at `0x00DD3968` / file `0x0048E968`): reads `stemBuf + provId*2 + 0x140000` for `stem_debug.csv` Column 1 (`CountryTag`), falling back to `+0x4C000` when zero.
- **Block B Code (`.mod` `0x00DD4B80`-`0x00DD4FFD`, file offset `0x0048FB80`, 1149/1152 bytes)**:
  - `fn_P33_BuildFrontEnemyCache` (`0x00DD4B80`): walks `pFrontAI->m_FrontProvinces` and non-impassable (`type != 4`) neighbors using an 8192-bit stack bitset to deduplicate border tiles, tallying `borderProvs[e]` and war-enemy land divisions (`IsLandUnit` + `GetOwner` `IsAtWarWith`) to compute `w_e = max(enemyDivs, borderProvs)` weighted average `maxRatio`.
  - `fn_P33_ComputeEffectiveFrontRatio` (`0x00DD4DA2`): computes multi-enemy weighted base ratio (AI-vs-AI fronts only; human `[pFrontAI+0x124] != 0` keeps default ratio before `1.25` scale) * `avg_prio`.
  - `fn_P33_GetTilePrioAndEnemyWeight` (`0x00DD4E27`, hooked at STEM Hook 8D `0x00DD254E` / file `0x0048D54E`): stamps the active front owner via `fn_P33_StampNormOwner` and multiplies `|prio|` by `max` adjacent war-enemy sector weight (`maxRatio` in `reactive`/`offensive` modes, `max(enemyDivs, borderProvs) / borderProvs * maxRatio` in `defensive`/`even`/`op_defensive` modes; `1.0` fast-path on single-enemy or human fronts).
  - **5 Front-Ratio Check Hook Stubs**: `Cave_P33_Pass1Ratio` (`0x00DD4F72` from `0x00696702` / file `0x00296702`), `Cave_P33_Pass2Ratio` (`0x00DD4F87` from `0x00696871` / file `0x00296871`), `Cave_P33_Pass3Ratio` (`0x00DD4F9C` from `0x00696AB6` / file `0x00296AB6`), `Cave_P33_P24GuardRatio` (`0x00DD4FAF` from `0x00DD6580` / file `0x00491580`), and `Cave_P33_P31GuardRatio` (`0x00DD4FD9` from `0x00DD87D7` / file `0x004937D7`).

---

## Verification Plan

### Automated Verification
1. Assemble all Patch 33 caves and hooks with `keystone`, disassemble with `capstone`, and confirm zero byte overlap with Patches 1-32 (`0x00DD8500..0x00DD8CA5` and Patch 32 `0x00DD8A00..0x00DD8A85`).
2. Mirror `tools/patch_darkest_hour.bat` 1:1 to `..\..\patch_darkest_hour.bat` (identical SHA256, `cp1252`, CRLF).
3. Run `..\..\patch_darkest_hour.bat -Verify` confirming all signatures pass on `Darkest Hour_modified.exe` and active `Darkest Hour.exe`.

### Manual In-Game Verification
1. **Test 1 (`CHI` Shanxi Pull-Back, `strict_front_release = 0`)**: Load `autosave4.eug` with `ScaleFrontRatioByProvincePrio = 1`, run 2-3 days, and verify via `stem_debug.csv` + save inspection that `CHI` releases surplus divisions off `{5563, 1226, 2520, 5564}` toward Central/Southern China & Inner Mongolia without ping-ponging.
2. **Test 2 (`JAP` Multi-Enemy Burma vs. China)**: On a `JAP` save at war with both `CHI` and `ENG`/`U02`, verify `JAP` prioritizes Burma tiles proportionally to `ENG`/`U02`'s `max_front_ratios` while maintaining proper China ratios under `distrib_vs_ai = defensive`.
3. **Test 3 (Toggle-Off Parity)**: Set `ScaleFrontRatioByProvincePrio = 0` and `EnableMultiEnemyFrontRatios = 0` and verify exact parity with Patch 31/32 behavior.

---

## Implemented Design Decisions

1. **Release Additive Cushion (`+ 1.0`, `FrontReleaseRatioAdditive`)**: Implemented **Option C** (`+ 1.0 * clamp(eff_ratio, 0.0, 1.0)`), keeping full `+ 1.0` on normal fronts (`eff_ratio >= 1.0`) while scaling down the cushion proportionally on sub-`1.0` economy-of-force fronts (`CHI = 0.05..0.15`), and falling back to `+ 1.0` when both Patch 33 INI toggles are disabled.
2. **Default clamp bounds (`FrontPrioScaleMin = 0.10`, `FrontPrioScaleMax = 2.00`)**: Confirmed and written to `db/mod_settings.ini`.
3. **Leave `.ai` files untouched**: `CHI_defense.ai` and `JAP.ai` kept unchanged for clean in-game verification.
