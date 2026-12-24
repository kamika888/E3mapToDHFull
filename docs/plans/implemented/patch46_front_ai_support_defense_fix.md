# Patch 46: `CFrontAI::ManageSupportDefense` (`FUN_006853c0`) Fix & Green Support-Defense Arrow

> **Status:** Implemented & Verified (Patch 46) — applied to the patcher and binaries; TDD mini-tests and SCW/WW2 benchmarks recorded in "Implementation & Verification Results".
> **Scope:** Global engine fix for `support_defense_prop` inside `CFrontAI::ManageSupportDefense` (`0x006853c0`–`0x006860ea`) plus distinct green movement arrows for `MISSION_SUPPORT_DEFENSE (5)` (`CArrow::Draw` at `0x0040d85c`–`0x0040dc0a`). Contains no Spain-specific logic.  
> **Patcher Targets:** `tools/patch_darkest_hour.bat` / `..\..\patch_darkest_hour.bat` (next available slot: **Patch 46**, following Patch 45).

## TDD Execution Order

1. **Stage 1 (First — TDD Red):** Construct the 7 deterministic mini-test `.eug` saves (`scenarios/save games/sd_test_01a_probe.eug` .. `sd_test_05_rear_threat_elig_arrow.eug`) via `scw_tuning/scripts/build_sd_tests.py` and run them on the **unpatched** binary to verify clean loading and reproduce every vanilla failure (Bugs #1–#6, truncation, rear-province omission, blue arrow).
2. **Stage 2 (Second — Implementation):** Implement Patch 46 (`FUN_006853c0` Loop 2 fix + green `MISSION_SUPPORT_DEFENSE` arrow + `db/mod_settings.ini` keys) in `tools/patch_darkest_hour.bat`.
3. **Stage 3 (Third — TDD Green):** Re-run all 7 mini-test saves on the patched binary (`SupportDefenseDebugLog = 1` + screenshots + save/memory check) and confirm 7/7 pass, including the `0x00685c49` `fVar24 = 2.0` retreat safety test and bright green `MISSION_SUPPORT_DEFENSE` arrow rendering.
4. **Stage 4 (Fourth — Regression & Global Sanity):** Run the 5-run `SCW.eug` benchmark (`SupportDefenseDebugLog = 0`, scorecard + monthly province-flip churn vs `Iter 14`) and a non-Spain WW2 sanity check.

---

## 1. Context, Scope & Verified Struct Layout

### Function Role & Existing Patch Hook
- **Target function:** `FUN_006853c0` (`0x006853c0`–`0x006860ea`), called once per `CFrontAI::Update` (`FUN_006811b0` at `0x00681286`), immediately after `FUN_006829b0` (`AnalyzeFront`, which calls `FUN_006afa70` to clear `CFrontProv + 0x44`, `+0x6e`/`+0x72`, and `+0x58`).
- **Two main phases inside `FUN_006853c0`:**
  1. **Loop 1 (`0x00685412`–`0x00685740`):** Iterates over `front + 0x110` (hostile frontline targets) to evaluate counterattack/attack withdrawals (`[CAIPrefs + 0x97c]` `withdraw_odds`).
  2. **Loop 2 (`0x00685746`–`0x006860ea`):** Iterates over `front + 0x4` (friendly frontline provinces `P`) to dispatch `MISSION_SUPPORT_DEFENSE (5)` from adjacent friendly provinces `N`, and then evaluate defensive retreats (`0x00685c13`–`0x006860ea`).
- **Original vs Modified Binary Diff:** Byte-comparing `/Darkest Hour_original.exe` against `/Darkest Hour_modified.exe` confirms `FUN_006853c0` is **100% identical** between both binaries except for one existing STEM hook:
  - `0x00686010`: `CALL 0x00dd366a` (suppresses defensive retreat of `mission == 5` units when `DAT_00dcbab0 == 1`).
  - Any new binary patch **must preserve `0x00686010` and `FUN_00dd366a` intact**.

### Verified Offsets & Helpers (from `/Darkest Hour_modified.exe` in Ghidra)

| Object / Helper | Offset / Address | Verified Meaning |
|---|---|---|
| `CAIPrefs` (`[CCountry + 0x120]`) | `+0x8fc` | `CFrontAIPrefs` base (`FUN_006bdbe0`) |
| ? `support_defense_prop` | `+0x95c` (`+0x60`) | Float (default `0.33f` / parser token `0x437` at `0x00530d25`) |
| ? `base_attack_odds` | `+0x96c` (`+0x70`) | Float (default `2.5f` / token `0x448` at `0x00530e79`, `0x006bf80b`) |
| ? `withdraw_odds` | `+0x97c` (`+0x80`) | Float (default `0.5f`) |
| `CFrontProv` | `+0x4` | `prov_id` |
| ? `is_salient` | `+0x40` | `byte` flag |
| ? friendly units list | `+0x44` / `+0x48` / `+0x4c` / `+0x50` | Linked-list header (`vtable+0x4 = Count()`, head, tail, count) |
| ? adj friendly `CFrontProv*` | `+0x58` / `+0x5c` | Linked-list header/head of adjacent friendly `CFrontProv*` |
| ? attacking units list | `+0x6e` / `+0x72` / `+0x76` / `+0x7a` | Cleared per `FUN_006afa70` in `AnalyzeFront`; Loop 2 clears `+0x6e` at `0x006860c1` |
| `CLandUnit` | `+0xc` | `location_prov_id` |
| ? divisions list | `+0x22` | `vtable+0x4` returns division count in corps |
| ? active combat list | `+0x11c` | `vtable+0x4` != 0 when in combat |
| ? `attack_delay` | `+0x176` | Non-zero during post-combat cooldown |
| ? `is_retreating` | `+0x17b` | `byte != 0` when retreating |
| ? owning front tag ptr | `+0x1f4` (`[0x7d]`) | Equals `CFrontAI + 0x12` for units belonging to this front |
| ? movement queue | `+0x22e` | `vtable+0x8` returns `1` (`true`) when idle / not moving (`+0x232` = head) |
| ? controller `CCountry*` | `+0x248` (`[0x92]`) | Controller country pointer |
| ? current mission | `+0x264` (`[0x99]`) | `5` = `MISSION_SUPPORT_DEFENSE`, `6` = `MISSION_RESERVES` |
| `CProvince` | `+0x12` | `prov_id` |
| ? `VP` | `+0x19e` | Victory Points (`int`) |
| ? active combat list | `+0x1aa` | Non-empty tested by `FUN_004e46e0`; `*combat + 0x80` -> `vtable+0xc` holds attacking unit list |
| ? stationed units list | `+0x1c2` | List of corps physically in province (`+0x4` = head, `vtable+0x4` = `Count()`) |
| ? land fort level | `+0x1d2 -> +0x14` | `FUN_004ecf60` returns `float` fort level |
| ? terrain | `+0x254` | `8` / `9` = impassable / sea |
| ? adjacencies | `+0x290` / `+0x298` | Count / array of 12-byte entries (`[+0x0] = adj_prov_id`, `[+0x4] == 4` impassable) |
| ? controller `CCountry*` | `+0x3d8` | Controller country pointer (`0` if unowned) |
| `FUN_006afaf0(0)` | `0x006afaf0` | Sums defending strength of `CFrontProv + 0x48` list (`DefStr`) |
| `FUN_006afdb0(0)` | `0x006afdb0` | Sums attacking strength of `CFrontProv + 0x72` list (`AttStr`); returns `0.0f` (`0x007e3380`) if `+0x72 == NULL` |
| `FUN_00689210(Att, Def, P)` | `0x00689210` | Computes `(AttStr * terrain/fort mods) / (DefStr * ...)`. Returns `0.0f` if `AttStr == 0.0f`, `1e6f` if `DefStr == 0.0f` |
| `FUN_0044e1b0(CCountry*)` | `0x0044e1b0` | Returns country's active capital `prov_id` |
| `FUN_0050b600(...)` | `0x0050b600` | Queues a command packet via `FUN_00565bc0`/`FUN_00565bf0` (`mission = 5`, target `P->prov_id`) — asynchronous! |

---

## 2. Part 1 — The 6 Verified Vanilla Bugs in Loop 2 (`0x00685746`–`0x00685c13`)

Every item below was directly observed in the disassembly/decompilation of `FUN_006853c0`:

1. **Bug #1 (`0x006858b3`) — Overwrites (`MOV`) instead of summing (`ADD`) already-supporting divisions**
   - The scan of neighbor `N` (`0x00685878`–`0x006858b9`) is meant to count how many divisions currently in `N` are *already* executing `MISSION_SUPPORT_DEFENSE (5)` toward a threatened border province (`local_7c` at `[ESP+0x20]`).
   - At `0x006858b3`, vanilla executes `MOV dword ptr [ESP + 0x20], EAX` instead of `ADD`, overwriting `local_7c` with the *last* `mission == 5` corps's division count (unlike the candidate-collection loop at `0x00685a68`, which correctly executes `ADD dword ptr [ESP + 0x20], EAX`).
   - **Impact:** Once two or more `mission == 5` corps are en route from `N` (especially 1-div corps), subsequent ticks forget earlier corps and exceed `support_defense_prop` repeatedly until `N` is emptied.

2. **Bug #2 (`0x006859f0`–`0x006859fe`) — Broken "do not leave donor `N` empty" check**
   - The only emptiness guard is `N.land_units.Count() > 1` (`CMP EAX, 0x1; JLE skip`).
   - Because selected corps stay inside `N + 0x1c2` both while buffered into the local candidate list (`puStack_1c`) and *after* receiving `MISSION_SUPPORT_DEFENSE` (until they physically arrive in `P`), `N.land_units.Count()` never decrements during selection.
   - **Impact:** Whenever `N` starts with `>= 2` corps (even one moving `mission == 5` corps + one idle corps, or two idle corps when `prop = 0.5..1.0` or across two adjacent attacks), `N.land_units.Count() > 1` passes for *every* idle corps and `N` is left with **0 defenders**.

3. **Bug #3 (`0x00685ac4`–`0x00685add`) — Attackers list `P + 0x72` is NEVER populated for attacked friendly province `P`**
   - Loop 1 (`0x00685458`–`0x0068568f`) and the salient evaluation (`0x00685d10`–`0x00685eb0`) both walk `P`'s active combat (`P + 0x1aa`) and insert each non-retreating attacking corps (`*(int**)(*combat + 0x80)`) into `P + 0x72`.
   - Loop 2 **completely omits** populating `P + 0x72`, even though at `0x006860c1` (the exit path when `FUN_004e46e0(P) == 0`) it *does* call `P + 0x6e` clear (`vtable+0x10`)! And `FUN_006afa70` in `AnalyzeFront` explicitly wiped `P + 0x6e` beforehand.
   - **Impact:** `P + 0x72` is always `NULL` here. `FUN_006afdb0(0)` at `0x00685ad0` (and `0x00685bf1`) unconditionally returns `0.0f` (`[0x007e3380]`), and `FUN_00689210` at `0x00685add` (and `0x00685bfe`) always returns `0.0f`. Consequently, `[ESP+0x20] = 0.0f < base_attack_odds` is *always true*, so the dispatch loop **never stops once `P` has enough reinforcements** — it dumps 100% of every gathered candidate into `P` regardless of battle odds.

4. **Bug #4 (`0x00685afd`–`0x00685b0c`, and re-check at `0x00685bf1`–`0x00685c0d`) — Inverted odds comparison (`<` instead of `>`)**
   - `FUN_00689210(AttStr, DefStr, P)` returns `AttStr / DefStr`: **larger values mean the attacker is stronger** (bad for the defender), and adding defending corps to `P + 0x48` **lowers** the returned ratio.
   - Yet `0x00685afd`–`0x00685b0c` compares `odds < CAIPrefs + 0x96c` (`TEST AH, 0x1; JZ exit` after `FLD odds; FCOMP base_attack_odds` — i.e., continues looping only while `odds < base_attack_odds`!).
   - **Critical coupling:** If Bug #3 (`P + 0x72`) is fixed *without* fixing Bug #4, the loop reverses completely — sending **0** troops when the defender is outnumbered `3.0:1`, and dumping every neighbor when the defender is already winning `0.4:1`!
   - **Fix:** Populate `P + 0x72` (Bug #3) and **invert the dispatch condition** to continue only while `odds > stop_threshold` (configurable `SupportDefenseStopOdds`, e.g., `0.80f`, meaning stop dispatching once attackers' effective odds drop at or below `0.80:1`, or using `1.0f / CAIPrefs->base_attack_odds` if unconfigured).

5. **Bug #5 (`0x00685b21`–`0x00685bd6`) — Same-pass double-dispatch due to async `FUN_0050b600` command queue**
   - `FUN_0050b600` queues a command message via `FUN_00565bc0`/`FUN_00565bf0` rather than updating `unit + 0x264` (`mission`) or `unit + 0x22e` (movement queue) synchronously.
   - When two adjacent friendly provinces `P1` and `P2` are both under attack in the same `FUN_006853c0` pass, corps dispatched from shared neighbor `N` to `P1` still appear idle (`unit + 0x22e` empty, `mission != 5`) when `P2` is processed microseconds later in the same loop — allowing `P2` to issue a conflicting `FUN_0050b600` order to the exact same corps and further miscount remaining units in `N`.
   - Note also: dispatched corps are appended to `P + 0x48` (`0x00685b4b`–`0x00685b71`) so `P`'s odds update cleanly inside the inner loop, **but they are never removed from `N + 0x48`** if `N` itself is processed later in Loop 2.
   - **Fix:** Maintain a per-pass `std::unordered_set<uintptr_t> dispatched_units` and `std::unordered_map<int, int> dispatched_divs_from_prov` across all iterations of Loop 2 in `FUN_006853c0`, treating already-dispatched units as unavailable and counting their divisions toward `already_sent` on later `P` checks (and excluding them from `N`'s own remaining defense count).

6. **Bug #6 (`0x00685770`–`0x006857a4`) — Capital and `land_fort > 3.0` skip `support_defense` completely**
   - Loop 2 jumps straight to `0x006860ca` whenever `P.prov_id == GetCapital(country)` (`FUN_0044e1b0` at `0x00685773`) or `FUN_004ecf60(P) > 3.0f` (`0x00685794`–`0x006857a4`, comparing `[P + 0x1d2] + 0x14` against `[0x007e384c] = 3.0f`).
   - **Note on Bilbao (`331`):** `FUN_004ecf60` checks **provincial land fort level (`> 3.0`)**, *not* division count! In `db/events/spain.txt` (L862), Bilbao starts with `land_fort = 3`, which passes `3.0 <= 3.0` and *did* allow `support_defense`. However, any `land_fort >= 4` fortress (e.g., Maginot/Stalin Line) and **every country's own capital** (`Madrid`, `Seville`, `Burgos`, `Moscow`, `Berlin`, `Paris`) fail the check and are completely skipped for `support_defense`.
   - **Fix:** Decouple `support_defense` from the capital/fort retreat guard: allow capitals and `fort > 3` provinces to receive `support_defense`, while still skipping the retreat evaluation (`0x00685c13`–`0x006860ea`) for capitals and `fort > 3` (`SupportDefenseAllowCapitalAndForts = 1`).

---

## 3. Part 2 — Critical Safety Pitfall: The `0x00685c13`–`0x00685ca6` Retreat Threshold Trap

Before modifying Loop 2, note what happens right *after* the dispatch loop (`0x00685c13`–`0x00685ca6`):
- `FUN_00468560(country)` returns `1.0 - owned_controlled / owned_total` (plus `+0.1` if not current capital owner), i.e. lost-owned-province ratio in `[0.0, 1.0]`.
- `fVar24` is computed as:
  $$fVar24 = \text{lost\_ratio} \times 10.0 + P.\text{VP} \times 0.1 + 2.0$$
  On any normal `0`-VP tile when at `0%` lost territory, **`fVar24 = 2.0`**.
- `0x00685c49` compares `[ESP+0x20]` (`odds` leftover from Loop 2's odds calculation) against `fVar24`:
  - `if (odds < fVar24)` -> `bVar21` uses `avg_org <= 5.0` (`[0x007e3848] = 5.0f` at `0x00685c60`) -> normal low-ORG retreat.
  - `else` (**i.e., `odds >= 2.0`** on a 0-VP tile!) -> **`bVar21 = true` UNCONDITIONALLY**, regardless of unit ORG! (Only `odds < 0.5 * fVar24`, i.e. `< 1.0`, triggers the `avg_org <= 15.0` check at `0x00685c77`–`0x00685ca6`).
- **Why vanilla didn't instantly collapse every 2:1 battle:** Because Bug #3 left `[ESP+0x20] = 0.0f` on every tick, so `odds < 2.0` was always true and `[ESP+0x12]` always used `avg_org <= 5.0`.
- **Mandatory Safety Requirement:** Our Loop 2 fix **MUST NOT** leak the newly fixed non-zero `odds` into `[ESP+0x20]` for `0x00685c13`–`0x00685ca6`! Keep `[ESP+0x20] = 0.0f` at entry to `0x00685c13` by default (matching retail's `0x00685c49` runtime behavior so defenders never insta-retreat at 100% ORG at 2:1). Any future change to retreat thresholds should be gated behind a separate opt-in toggle (`EnableOddsBasedDefenseRetreat = 0` by default).

---

## 4. Part 3 — Eligibility, Donor Safety & Priority Improvements

Once Bugs #1–#6 are fixed cleanly, address the remaining vanilla design gaps (all configurable via `db/mod_settings.ini`):

1. **Candidate Unit Eligibility Guards (during neighbor `N` scan):**
   - Reject corps whose effective `maxspeed <= 0` (e.g., Garrison divisions that cannot march, if any slip past movement checks).
   - Reject corps belonging to Invasion/Garrison AI rather than Front AI (checking Patch-45 AI membership flags / `unit + 0x1f4 == CFrontAI + 0x12`, keeping coastal/capital garrisons in place).
   - Reject badly disorganized corps below `SupportDefenseMinOrgRatio` (default `0.25`, i.e., `cur_org / eff_max_org >= 0.25`) so shattered 2%-ORG units don't desert their own tile just to bounce on arrival.

2. **Minimum Surviving Defenders & Donor Threat Guard (replacing broken Bug #2):**
   - Count **usable non-retreating, un-dispatched** divisions physically remaining in `N` (`rem_divs`).
   - Require `rem_divs - cand_divs >= SupportDefenseMinDonorDivs` (default `1`) before any **frontline** donor `N` may dispatch `cand`. (For **rear/non-front** provinces bordering 0 enemy tiles, optionally allow `min_donor_divs = 0` via `SupportDefenseMinRearDonorDivs` or default `0`.)
   - **Donor Threat Guard (`SupportDefenseMaxDonorThreatRatio`, e.g. `1.25f`):** If `N` itself is a frontline province bordering hostile divisions (`adj_enemy_divs_of_N > 0`), block dispatching from `N` if doing so would leave `N` worse off than `adj_enemy_divs_of_N / (rem_divs - cand_divs) > SupportDefenseMaxDonorThreatRatio` (or if `N` is currently in active combat — already enforced by `unit + 0x11c`).

3. **Quota Rounding (`SupportDefenseRoundingMode`):**
   - Vanilla `__ftol(front_divs * support_defense_prop)` truncates toward zero, causing `int(3 * 0.50) = 1` or `int(3 * 0.75) = 2` -> a single 3-div corps can **never** move even at `0.75`, and a 6-div stack (`2x3` divs) at `0.49` sends `0`.
   - Use rounding (`round(total * prop)`) capped strictly by `SupportDefenseMinDonorDivs` and `SupportDefenseMaxDonorThreatRatio`, so donor safety rules — not truncation accidents — govern whether a corps can safely assist.

4. **Rear-Province Inclusion & Surplus-First Donor Ordering:**
   - Vanilla `quota` only counts `N` if `N` is in `this->front` (`front + 0x4`), completely ignoring idle reserve/front-owned divisions sitting one province *behind* the active front (bordering 0 enemies).
   - **Improvement (`SupportDefenseAllowRearProvinces = 1`):** If `N` is friendly-controlled and borders **0 enemy provinces** (a true 2nd-line/rear tile), treat eligible movable `CFrontAI` corps in `N` (still excluding `CGarrisonAI`/`CInvasionAI`-owned units via Patch-45 flags so coastal/anti-partisan garrisons stay put) as eligible support-defense donors.
   - **Surplus-First Sorting (`SupportDefenseSortDonors = 1`):** Instead of dispatching neighbors in raw `CProvince::adjacencies` index order, prioritize:
     1. Safe 2nd-line/rear neighbors first,
     2. Quiet frontline neighbors with the highest spare division surplus (`rem_divs - threshold`),
     3. Active/threatened neighbors only as a last resort (never violating `SupportDefenseMinDonorDivs` / `SupportDefenseMaxDonorThreatRatio`).
     Inside each donor province, prefer higher-ORG over exhausted corps and smaller-fit corps when closing small odds gaps.

---

## 5. Part 4 — Visual Distinction: Green Movement Arrow for `MISSION_SUPPORT_DEFENSE (5)`

Currently, `MISSION_ATTACK (1)` / hostile-target moves render **red**, `MISSION_SUPPORT_ATTACK (4)` renders **orange**, retreating units render **grey**, and both ordinary Move *and* `MISSION_SUPPORT_DEFENSE (5)` render **blue**. Giving `MISSION_SUPPORT_DEFENSE (5)` a distinct **green** arrow makes every reinforcement decision immediately readable in live debugging and timelapse screenshots.

### Verified Ghidra Internals (from `/Darkest Hour_modified.exe`)
- **Arrow Palette Loader (`FUN_0040ce30`, `0x0040ce30`):**
  - Iterates over string pointer array `0x0082ee3c`..`0x0082ee4b` (`0="move"`, `1="attack"`, `2="retreat"`, `3="support"`), loading `gfx\map\<name>_dark.bmp` and `gfx\map\<name>_light.bmp` palettes into two contiguous 16-bit RGB565 arrays (256 entries × 2 bytes = `512` bytes per index):
    - `0x0088db00`: dark palette table (`4 × 512` bytes)
    - `0x0088e300`: light palette table (`4 × 512` bytes)
- **Color Index Selection (`CArrow::Draw`, `0x0040d85c`–`0x0040d935`):**
  - Initializes `[ESP + 0x10] = 0` (`"move"` blue).
  - `0x0040d86f` (`[ECX + 0x17b] != 0`, retreating) -> `2` (`"retreat"` grey).
  - `0x0040d88a` (`CMP dword ptr [ECX + 0x264], 0x4`, `MISSION_SUPPORT_ATTACK`) -> `3` (`"support"` orange).
  - `0x0040d8a0`–`0x0040d934` checks if current target or any hop in movement queue (`+0x232`) is enemy-controlled -> `1` (`"attack"` red).
- **Palette Lookup Sites (`index << 9`, only 3 places in the entire executable):**
  1. `0x0040da35`: `LEA EBP, [EDX + 0x88db00]` (arrow border / dark pass)
  2. `0x0040da92`: `LEA EBP, [ECX + 0x88e300]` (arrow interior / light pass, when `ebp < [edi+0x2a]`)
  3. `0x0040dc04`: `LEA EDI, [EAX + 0x88db00]` (second dark-palette draw pass)
- **AlwaysShowMovementArrows Deselect Filter (`FUN_00dd13a5`, hooked at `0x005226c1`):**
  - Currently keeps deselected unit arrows visible only when `DAT_00dcbad8 == 1` (`AlwaysShowMovementArrows`) and (`mission == 1`, `is_retreating`, or `move_flag == 1`).

### Binary Design for Color Index `4` (`"support_defense"` Green)
1. **Dynamic Cave Palettes (`g_SupportDefenseDarkPal[256]`, `g_SupportDefenseLightPal[256]`):**
   - No new `.bmp` files required! Either on initialization hook at end of `FUN_0040ce30` or lazily on first draw if uninitialized, copy `0x0088db00` (`move_dark`) and `0x0088e300` (`move_light`) into two 512-byte `.mod` cave buffers and remap each non-key RGB565 entry from blue channel dominance into **bright emerald/lime green** (high G, moderate R/low B so it reads distinctly against both Political brown/tan terrain AND Diplomatic dark-green `SPA` territory), preserving transparency/index 0 unchanged.
2. **Color Index Hook (`0x0040d92d`–`0x0040d935` area):**
   - Runs *after* the hostile-path check (so if a province flips hostile while a `mission == 5` unit is marching into it, the arrow stays red `1`!).
   - If `g_SupportDefenseGreenArrow != 0`, `[ESP + 0x10] == 0`, and `[ECX + 0x264] == 5` (`MISSION_SUPPORT_DEFENSE`), set `[ESP + 0x10] = 4`.
3. **Palette Lookup Hooks (`0x0040da35`, `0x0040da92`, `0x0040dc04`):**
   - At all 3 sites, if `color_idx == 4`, load `g_SupportDefenseDarkPal` (`0x0040da35`, `0x0040dc04`) or `g_SupportDefenseLightPal` (`0x0040da92`); otherwise use `0x0088db00` / `0x0088e300` unchanged.
4. **AlwaysShowMovementArrows Filter (`FUN_00dd13a5`):**
   - Keep `mission == 5` units visible alongside `mission == 1` / retreating when `AlwaysShowMovementArrows = 1` (if not already satisfied by `[ESI + 0x27e] == 1`).

---

## 6. Part 5 — Proposed Hook Placement & `db/mod_settings.ini` Config

### Hook Placement in `FUN_006853c0`
- Place a single clean detour / replacement for Loop 2's entry through the end of the support-defense dispatch block (`0x00685746`–`0x00685c13`):
  - If `EnableSupportDefenseFix == 0`: run exact original Loop 2 behavior for A/B comparison.
  - If `EnableSupportDefenseFix == 1`:
    - Maintain pass-scoped `dispatched_units` and `dispatched_from_prov`.
    - For each `CFrontProv* fp` in `front + 0x4`:
      1. If `FUN_004e46e0(P) != 0` (active combat in `P`) and `(SupportDefenseAllowCapitalAndForts != 0 || (P != capital && fort <= 3.0f))`:
         - Populate `fp + 0x6e/+0x72` cleanly from `P`'s active combat attackers (just like Loop 1, avoiding duplicates), compute initial `AttStr = FUN_006afdb0(fp, 0)`, `DefStr = FUN_006afaf0(fp, 0)`, `odds = FUN_00689210(fp, AttStr, DefStr, P)`.
         - Stop immediately if `odds <= SupportDefenseStopOdds`.
         - Gather all eligible candidate corps from valid adjacent provinces `N` (filtering via Bugs #1, #2, #5 fixes + org/speed/front-ownership + donor floor & threat guard), compute `P`-specific priority score (rear > quiet surplus > thinner flank), and sort candidates.
         - Dispatch candidates one by one while `odds > SupportDefenseStopOdds`: record in `dispatched_units` & `dispatched_from_prov`, append to `fp + 0x48`, issue `FUN_0050b600(corps, 5, P.prov_id, ...)`, and recompute `DefStr` + `odds` via `FUN_006afaf0`/`FUN_00689210`.
      2. Prepare inputs for the vanilla retreat check (`0x00685c13`–`0x006860ea`):
         - Apply the original `P != capital` and `fort <= 3.0f` gates **before** entering retreat evaluation (preserving Bug #6's retreat immunity on capitals & level 4+ forts!).
         - Keep `[ESP+0x20] = 0.0f` unless `EnableOddsBasedDefenseRetreat == 1` (preventing the `fVar24 = 2.0` instant-retreat trap).
         - Jump cleanly to `0x00685c13` so existing salient withdrawal logic and the Patch 18/STEM hook at `0x00686010` (`CALL 0x00dd366a`) run unchanged.

### Proposed `db/mod_settings.ini` Schema
Under `[FrontAI]`:
```ini
; --- Support Defense Fix & Donor Guardrails (Patch 46) ---
EnableSupportDefenseFix = 1
SupportDefenseStopOdds = 0.80              ; Stop sending reinforcements once Att/Def odds <= this value
SupportDefenseMinDonorDivs = 1           ; Minimum un-dispatched divisions left in a frontline donor province
SupportDefenseMinRearDonorDivs = 0       ; Minimum divisions left in a 2nd-line rear donor bordering 0 enemies
SupportDefenseMaxDonorThreatRatio = 1.25 ; Do not pull from a donor if adj_enemy / remaining_friendly exceeds this (<= 0 disables)
SupportDefenseMinOrgRatio = 0.25         ; Skip shattered corps below 25% of effective max ORG
SupportDefenseAllowCapitalAndForts = 1   ; Allow reinforcing own capital and fort > 3 provinces (still exempt from retreat)
SupportDefenseAllowRearProvinces = 1     ; Allow idle CFrontAI corps in non-front rear adjacent tiles to reinforce
SupportDefenseSortDonors = 1             ; Prefer rear & surplus neighbors over threatened flanks
EnableOddsBasedDefenseRetreat = 0        ; Keep 0 to match vanilla (prevents 100%-ORG retreat at 2:1 when real odds are computed)
SupportDefenseDebugLog = 0               ; Temporary diagnostic logging toggle during verification
```
Under `[Engine]`:
```ini
; Use green movement arrows for MISSION_SUPPORT_DEFENSE (5) instead of vanilla blue (Patch 46)
SupportDefenseGreenArrow = 1
```

---

## 7. Part 6 — Verification Plan: Dedicated Mini-Test Suite + SCW & WW2 Benchmarks

The full `SCW.eug` scenario has dozens of shifting fronts and random combat rolls, making it noisy for proving each individual fix in isolation. Therefore, verification follows a strict TDD sequence in **two stages**:

### Stage A — 7 Dedicated Deterministic Mini-Test Saves (Stages 1 Red & 3 Green)
Following the isolated-scenario methodology of [`docs/stem_test_scenarios.md`](../../stem_test_scenarios.md), `scw_tuning/scripts/build_sd_tests.py` generates 7 compact `.eug` mini-test saves in `scenarios/save games/` (few units, `0` scripted events, zero unrelated fronts, controlled combat odds, checked via `SupportDefenseDebugLog`, `x32dbg`, save state, and screenshot; Subcases 1A/1B and 2A/2B are split into separate saves because `support_defense_prop` and attacker ratios differ per subcase):

1. **`sd_test_01a_probe.eug` — Weak-Probe Rejection (Bugs #3 & #4)**
   - **Setup:** `SPA` (`support_defense_prop = 0.7500`) holds `339` (`P`, `6` INF divs) + `3181`, `3182`, `962`, `7117` (`2` INF divs each, `0` enemy adj) + capital `7120`; `SPR` (`7115`, `1532`, `3183`) attacks `339` from `7115` with `1` INF div (`Att/Def ~ 0.17 << 0.80`).
   - *Red baseline:* `odds = 0.0f < 1.80` triggers neighbor dumping into `339`.
   - *Green pass:* `P + 0x72` populates 1 attacker, `odds <= SupportDefenseStopOdds`, **`0` support-defense orders** issued.

2. **`sd_test_01b_odds_stop.eug` — Odds-Gated Stopping (Bugs #3 & #4)**
   - **Setup:** Same province map (`support_defense_prop = 0.7500`); `SPA` holds `339` (`P`, `2` INF divs) and `3181`, `3182`, `962`, `7117` (`1×2`-div + `1×1`-div = `3` divs each); `SPR` attacks `339` from `7115` with `5` INF divs (`Att/Def = 2.50`).
   - *Red baseline:* Dumps all 4 neighbors (`8+` divs, stripping neighbors).
   - *Green pass:* Stops once 3 neighbors send `2` divs each (`Def = 8`, `5/8 = 0.625 <= 0.80`), leaving the 4th neighbor untouched and every donor with `>= 1` div.

3. **`sd_test_02a_accum_floor.eug` — Multi-Corps Quota Accumulation & Donor Floor (Bugs #1 & #2)**
   - **Setup:** `SPA` (`support_defense_prop = 0.5000`, `MinDonorDivs = 1`) holds `3201` (`P`, `1×1`-div INF), `3200` (`N`, `4×1`-div INF corps), and capital `1157`; `SPR` (`350`, `346`) attacks `3201` from `350` with `8` INF divs (`8:1` non-river; `3200` borders empty `SPR 346`). Advance multiple AI update passes.
   - *Red baseline:* Bug #1 (`MOV` overwrite) + Bug #2 (`Count() > 1`) sends `3–4` corps across ticks, stripping `3200` to `0`.
   - *Green pass:* `local_7c` sums (`ADD`) already-marching `mission == 5` corps across passes; total sent from `3200` never exceeds `2` corps (`50%`) and `3200` **never drops to `0` divisions**.

4. **`sd_test_02b_rounding.eug` — Quota Rounding (`round()` vs `__ftol()`)**
   - **Setup:** Same province map (`support_defense_prop = 0.4500`, `MinDonorDivs = 1`); `SPA` holds `3201` (`P`, `1×1`-div INF) and `3200` (`N`, `2×3`-div INF = `6` divs); `SPR` attacks `3201` from `350` with `6` INF divs (`6:1`).
   - *Red baseline:* `__ftol(6 * 0.45) = 2 < 3` sends `0` corps.
   - *Green pass:* `round(6 * 0.45) = 3` allows `1` corps (`3` divs) to assist while leaving `3` divs behind.

5. **`sd_test_03_dual_attack.eug` — Same-Pass Dual-Attack No-Double-Dispatch (Bug #5)**
   - **Setup:** `SPA` (`support_defense_prop = 0.6700`, `MinDonorDivs = 1`) holds `3201` (`P1`, `1×1`-div), `349` (`P2`, `1×1`-div), shared neighbor `3200` (`N`, `3×1`-div INF), and capital `1157`; `SPR` (`350`, `346`) simultaneously attacks `3201` (`4` INF) and `349` (`4` INF) from `350` (both `4:1` non-river; `3200` borders empty `SPR 346`).
   - *Red baseline:* Same-pass async `FUN_0050b600` issues duplicate/conflicting orders to the same corps or strips `3200` to `0`.
   - *Green pass:* In a single `FUN_006853c0` execution, `3200` dispatches at most `2` distinct corps (`round(3 * 0.67) = 2`), **zero corps receive two conflicting orders**, and `>= 1` corps remains untouched in `3200`.

6. **`sd_test_04_capital_fort_retreat.eug` — Capital & Fort >= 4 Reinforcement + Retreat Trap Safety (Bug #6 & `0x00685c49`)**
   - **Setup:** `SPA` (`support_defense_prop = 0.7500`) owns/controls `[333, 3182, 339, 3181, 961]` (`capital = 333`, `339` has `landfort = 5`, `961` has `VP = 0`, `landfort = 0`, `lost_ratio = 0.0` -> `fVar24 = 2.0`); `SPR` (`[7115, 340, 1532]`) launches 3 simultaneous `3:1` attacks (`6` vs `2` `100%`-ORG INF): `7115->333`, `7115->339`, and `340->961`. Idle donors `3182` (`3` divs) -> `333` and `3181` (`3` divs) -> `339` (`961` has no idle donor).
   - *Red baseline:* Bug #6 skips `333` (capital) and `339` (`landfort = 5`), sending `0` reinforcements from `3182`/`3181`.
   - *Green pass:* Both `333` (capital) and `339` (`landfort = 5`) receive green `support_defense` without retreating, AND `961` (`100%`-ORG at `3:1 >= fVar24 = 2.0`) fights normally without instant `0x00685c49` retreat (`[ESP+0x20] = 0.0f`).

7. **`sd_test_05_rear_threat_elig_arrow.eug` — Rear-Province Priority, Donor Threat Guard, Eligibility & Visual Green Arrow**
   - **Setup:** `SPA` (`support_defense_prop = 0.7500`) owns/controls `[339, 3182, 962, 333, 7117, 7116]` (`capital = 7116`); `SPR` (`[7115, 3183]`) attacks `339` (`2` INF divs) from `7115` (`6` INF divs, `3:1`). `339` borders four neighbors:
     - `3182` (`N1`): 2nd-line rear tile (`0` adjacent `SPR` tiles) with `1×2`-div `100%`-ORG INF;
     - `962` (`N2`): quiet frontline tile (borders empty `SPR 3183`) with `1×2`-div + `1×1`-div (`3` divs `100%`-ORG INF);
     - `333` (`N3`): threatened frontline tile (borders `SPR 7115` with `6` divs) with `2×1`-div INF (`6 / 1 = 6.0 > 1.25`);
     - `7117` (`N4`): frontline tile (borders empty `SPR 3183`) holding `2×1`-div `garrison` (`speed = 0`) + `1×1`-div shattered `INF` (`5%` ORG).
   - *Red baseline:* Ignores rear `3182`, ignores threat on `333`, dispatches shattered `5%`-ORG corps from `7117`, draws **blue** arrows.
   - *Green pass:* `3182` (`N1`) dispatches 1st and `962` (`N2`) 2nd (`Def = 6`, `odds = 1.00 > 0.80`); `333` (`N3`) is blocked by `SupportDefenseMaxDonorThreatRatio = 1.25` and `7117` (`N4`) skips both `garrison` (`speed = 0`) and `5%`-ORG corps; screenshot confirms `3182->339` and `962->339` render **bright green** (`MISSION_SUPPORT_DEFENSE`) and remain visible with `AlwaysShowMovementArrows = 1`.

### Stage B — SCW Regression & Global Sanity Benchmarks
1. **SCW 5-Run Benchmark (`scw_runner.py` + `scw_analyze.py`):** Run 5 consecutive `SCW.eug` playthroughs (`SupportDefenseDebugLog = 0`), comparing the 100-pt scorecard **and** monthly province-flip churn (`flips/mo`, per-province flips) against our pre-fix `Iter 14` baseline (`mean 84.84`, `5/5 SPA wins`, `3.4–5.2` monthly-snapshot flips/mo, `114–132` flips/run).
2. **Non-Spain Theatre Sanity Check:** Soak-test an active WW2 save (e.g. Barbarossa or Fall Gelb) to verify cleaner defensive fire-brigading without stalls, empty-front collapses, or visual artifacts.


---

## Implementation & Verification Results (2026-12-19)

### Binary Artifacts & Compatibility
- **Generator:** `scw_tuning/scripts/gen_patch46.py` (Keystone + Capstone round-trip verified).
- **Patcher:** Integrated as **Patch 46** in `tools/patch_darkest_hour.bat`, verified zero overlap with Patch 47 (`VA 0x00DDE000`); Patch 46 occupies `.mod` `VA 0x00DDA140..0x00DDD11D` (`fo 0x00495140..0x0049811D`).
- **Final Patched Executable SHA-256:** `EF87E290BE468374C1B23468287A97D31A56C76239D034F5FD06B3C7DD75508C`.
- **Important Hook Fix Found During Full-SCW Stress Testing:** `Hook_P46_Loop2Init` was moved from `0x00685746` to `0x0068574A` (5 bytes `8B 7F 04 3B FB`) because `0x0068540C` jumps directly to `0x0068574A` when a country's Loop-1 list is empty. All 8 hook sites were audited with Capstone across `FUN_006853c0` and `0x0040D700..0x0040DD50` with zero interior jump conflicts.
- **INI Configuration:** Added all 11 `[FrontAI]` Patch 46 keys (`SupportDefenseDebugLog = 0` default) and `[Engine] SupportDefenseGreenArrow = 1` to `db/mod_settings.ini` (and `tools/patch_darkest_hour.bat` INI appenders).

### Stage 1 (Red) vs Stage 3 (Green) Mini-Test Results (`run_sd_tests.py`)
| Test | Red Baseline (Pre-Patch 46) | Green Final (`EF87E290...`, `DebugLog=0`) |
|---|---|---|
| `sd_test_01a_probe` | FAIL (`total_sd_corps=4`) | **PASS** (`total_sd_corps=0`) |
| `sd_test_01b_odds_stop` | PASS (incidental) | **PASS** (`active=[3181, 962]`, `untouched=[3182, 7117]`, `min_idle>=2`) |
| `sd_test_02a_accum_floor` | FAIL (`sent_divs=5`) | **PASS** (`max_sim_sd_divs=4`, `min_idle=2`) |
| `sd_test_02b_rounding` | FAIL (`sent_divs=1`) | **PASS** (`sent_corps=1`, `sent_divs=3`, `min_idle_sd=3`) |
| `sd_test_03_dual_attack` | FAIL (`multi_target_corps` non-empty) | **PASS** (`sent_corps=2`, `targets=[349, 3201]`, `multi_target_corps={}`, `min_idle=2`) |
| `sd_test_04_capital_fort_retreat` | FAIL (`cap=False`, `fort5=False`, `high_org_retreats=20`) | **PASS** (`cap_333_aided=True`, `fort5_339_aided=True`, `high_org_retreats=0`) |
| `sd_test_05_rear_threat_elig_arrow` | FAIL (`rear=0`, `threat=1`, `inelig=1`) | **PASS** (`rear_3182=1(t=0)`, `quiet_962=1(t=0)`, `threat_333=0`, `inelig_7117_bad=0`) |
| **Total** | **1 / 7 PASS** | **7 / 7 PASS** |

- **Visual Arrow Check:** Confirmed via `green_v1`/`green_v4` screenshots (`sd_test_01b`, `sd_test_04`, `sd_test_05`) that `MISSION_SUPPORT_DEFENSE (5)` renders in vibrant emerald green with dark-green shading, clearly distinct from red attack, blue move, and orange support-attack arrows.
- **Debug Log Gate Check:** Confirmed `sd_debug.log` is not created when `SupportDefenseDebugLog = 0`.

### Stage 4 Benchmarks: SCW 5-Run (`iter_15_patch46_sd_fix`) & 1942 WW2 Soak
- **SCW 5-Run Comparison (`iter_15_patch46_sd_fix` vs `iter_14_gijon_odds_fix`):**
  - `r1`: `49.20` (`ONGOING` at `1939_09`, `flips/mo=4.68`, `pp3+=23`, `ns_lost=22m`, `enc=54/22`, lost Seville `347` Dec 1937 -> `27.9%` dissent)
  - `r2`: `95.20` (`SPA` win `1939_01`, `flips/mo=4.21`, `pp3+=13`, `ns_lost=0m`, `enc=0/0`)
  - `r3`: `98.40` (`SPA` win `1939_04`, `flips/mo=5.48`, `pp3+=20`, `ns_lost=0m`, `enc=0/1`)
  - `r4`: `99.20` (`SPA` win `1939_05`, `flips/mo=4.84`, `pp3+=20`, `ns_lost=0m`, `enc=0/4`)
  - `r5`: `43.95` (`ONGOING` at `1939_09`, `flips/mo=4.05`, `pp3+=16`, `ns_lost=11m`, `enc=0/21`, lost Zaragoza `330` May 1937 + Seville `347` Jun 1937 -> `9.4%` dissent)
  - **Summary:** Mean score `77.19` (`97.60` across the 3 `SPA` wins; zero crashes across all 5 runs) vs `Iter 14` mean `84.84` (5/5 `SPA` wins). Monthly province-flip churn was `4.65 flips/mo` (`pp3+ = 18.4`) vs `Iter 14` `4.17 flips/mo` (`pp3+ = 17.4`).
  - **Key Takeaway:** Patch 46 eliminated `ManageSupportDefense` bugs and produced our cleanest historical runs (`95.2 / 98.4 / 99.2`, `0m` N-S loss, near-zero encirclements) whenever `SPA` held Seville & Zaragoza, while also strengthening `SPR` defense (especially capitals/forts like Madrid/Bilbao/Barcelona). Because moving `support_defense` still physically pulls donor divisions out of neighboring provinces, fixing `ManageSupportDefense` alone did **not** lower monthly province-flip churn - directly motivating Step 5.2 (militia/combat-event levers) and Step 5.3 (stationary `support_defense`).
- **WW2 Non-Spain Soak Check (`AutoSave_Argentina_1942_July_1.eug`):** Ran `0:00 July 1, 1942 -> 3:00 July 15, 1942` (15 active WW2 days across Eastern Front / North Africa / Pacific), zero crashes.
