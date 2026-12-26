# Patch 55 - FrontAI Shared-Enemy Front Merge, Odds Fixes, Fort Modifiers & Shoulder Auto-Retreat Fix

**Status:** Implemented & Verified (2026-12-26). Bundled in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) and game-root `patch_darkest_hour.bat`; generator in `scw_tuning/scripts/gen_patch55.py` (`791` insns, `code=2492B @ 0x00DECC00..0x00DED5BC`, `data=88B`, `str=399B`, `12` hooks, `bad_targets=0`).
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, current baseline Patch 54).

---

## 1. Executive Summary & Motivation

Live `x32dbg` inspection and exact engine formula simulation (`FUN_005005b0` -> `FUN_006afdb0` / `FUN_006afaf0` -> `FUN_00689210`) against `scenarios/save games/autosave.eug` (`Sep 25, 1937` SCW Northern Pocket: **31 SPA vs 12 SPR**, stalled for ~8 months with zero attacks) uncovered **five distinct vanilla engine bugs / dead parameters** that combine to cripple FrontAI coordination and odds estimation:

1. **Orphaned Split Front Across Impassable Spine (`CMilitaryAI::UpdateFronts`, `FUN_00693ee0`):**
   - `332` (Oviedo, **15 SPA divs**) was isolated into its own 1-province `CFrontAI` (`0x32822DE0`, stalemate counter **`5,724` ticks** ? 8 months) because `7165` (Ponferrada) <-> `3180` (Gijón) is `Impassable` (`border_type == 4`). That left Oviedo with zero passable friendly frontline neighbors.
   - Meanwhile, `1532` (León, 3 regular INF), `7116` (Guardo), `333` (Burgos), and `331` (Bilbao) all belonged to SPA's main 20-province `CFrontAI` (`0x32820DD8`, stalemate counter **`0`** because of active attacks in Andalusia).
   - Vanilla only merges fronts across 1-hop passable friendly neighbors and never checks whether two friendly frontline provinces share the same passable enemy target (`332 -> 3180 <- 1532`). As a result, Oviedo evaluated Gijón alone (`0.674` odds), ignoring León's 3 regular INF.
2. **Flat `< 35.0` Absolute ORG Attacker Cliff (`CDivision::GetCombatStrength`, `FUN_005005b0`):**
   - Inside the AI's strength estimator (never in actual combat), `bCheckOrg = 1` (attackers only) applies a hardcoded staircase on **absolute** current ORG: `< 35.0 -> ×0.6667`, `< 30.0 -> ×0.50`, `< 25.0 -> ×0.2222`, `< 20.0 -> ×0.1429`, `< 15.0 -> ×0.08`, `< 10.0 -> ×0.04`, `< 5.0 -> ×0.02`.
   - Early-war and Militia divisions with `eff_max_org < 35.0` (e.g., 100% full-ORG SPA Militia at `32.56 / 40.0` or HQs at `26.0 / 32.0`) are falsely penalized **`-33.3%` to `-50%`** on attack while already scaled linearly by `cur_org * 0.01`, and defenders pay no such penalty.
3. **Integer-Division Multi-Direction Flanking Bug (`CFrontAI::ExecuteTactical`, `FUN_006860f0`):**
   - All 4 odds-evaluation sites in `FUN_006860f0` (`0x00686F69`, `0x00687914`, `0x00687ED6`, `0x00687FC8`) compute `DefEff = (1.0f - (float)((int)(extra_dirs / 10))) * DefStr` (`mov eax, 0x66666667; imul; sar edx, 2`).
   - Because of integer division by `10`, attacking from `2..10` directions gives **`0%` flanking credit** (and `11+` directions yields `DefEff = 0.0`, producing bogus `1e6` odds), even though `FUN_006853c0` Loop 1 (`withdraw_odds`) *already* uses floating-point `1.0 - (dirs - 1) * 0.1`.
4. **Stale `support_defense` Early-Return Bug (`CMission::Update` `case 5`, `FUN_0050c590` @ `0x0050CCB1`):**
   - Stationary units with `mission = 5` past `startdate` return early when `target != cur_prov` (`jne 0x0050ced2`), never reaching the enemy-controller check at `0x0050CD73`.
   - In `autosave.eug`, SPR's 6-div corps in Santander (`1726`) is still stuck on `support_defense(331 Bilbao)` from **Nov 1936**, and its 3-div corps in Gijón (`3180`) is stuck on `support_defense(332 Oviedo)` from **Jul 1936**.
5. **Dead `smallfort` / `largefort` AI Parameters (`FUN_006c0640` / `FUN_00689210`):**
   - `FUN_006c0640` parses `largefort` into `CAI + 0x934` (`[CFrontSettings + 0x38]`) and `smallfort` into `CAI + 0x938` (`[CFrontSettings + 0x3c]`), and `ai/default.ai` defines both as `1`.
   - However, `CFrontAI::CalcOdds` (`FUN_00689210`) — and the entire rest of the retail binary — **never reads either offset**.

### 1.1 Verified Before / After Impact on `autosave.eug` (`Sep 25, 1937`)

*(Reference thresholds from `ai/nations/SPA_north.ai`: `min_attack_odds = 1.350`, `base_attack_odds = 1.750`.)*

| Configuration | Gijón (`3180`, Forest, Fort 3) | Santander (`1726`, Hills, Fort 3) |
|---|---:|---:|
| **Current** (split front, flat `org < 35`, int `/ 10`) | **0.674** | **1.077** |
| Fix `org < 35` cliff only (still split front) | 0.844 | 1.176 |
| Shared-enemy merge + `org` cliff fix + float flanking (**`0.05`/dir default**) | **1.377** | **1.307** |
| Shared-enemy merge + `org` cliff fix + float flanking (`0.10`/dir) | 1.454 | 1.470 |
| *Default (`0.05`/dir) + `smallfort = 1.20` in SPA/SPR/`SCW.eug`* | ***1.652*** | ***1.568*** |

*(Scope clarification: Fixes 2, 3, and 5 affect **AI planning/odds estimation only** — actual combat resolution in `CLandCombat` is unchanged, including `misc.txt`'s `-0.05` Envelopment Mod per extra direction and `-0.12 * fort` Land Fort Multiplier.)*

---

## 2. Memory Layout & Hook Inventory

Patch 54 ends at `0x00DEC140` inside the `.mod` section (which extends to `0x00DF0000`), leaving **~16 KB of free executable space**. **No PE resize is required.**

### 2.1 Allocated `.mod` Ranges
- `DATA_VA = 0x00DEC800` (INI flags & floats)
- `STR_VA  = 0x00DEC900` (INI section/key strings)
- `CODE_VA = 0x00DECC00` (Loader + 5 hooks + helpers)
- **Loader chain:** Patch `Loader_P54_ReadConfig` tail `jmp 0x00dcb6f0` at `0x00DEB6A8` (5 B: `e9 43 00 fe ff`) -> `Loader_P55_ReadConfig` -> `jmp 0x00dcb6f0`.

### 2.2 Verified Hook Sites & Pristine Bytes

| Hook Name | Address | Size | Pristine Bytes (`Darkest Hour_original.exe`) | Disassembly / Role |
|---|---|---:|---|---|
| `Hook_P55_LoaderChain` | `0x00DEB6A8` | 5 B | `e9 43 00 fe ff` *(Patch 54 tail)* | Chains `Loader_P54_ReadConfig` -> `Loader_P55_ReadConfig` -> `0x00DCB6F0` |
| `Hook_P55_MergeSharedEnemyFronts` | `0x00694BC8` | 8 B | `8b 4c 24 54 5f 5e 5d 5b` | `mov ecx, [esp+0x54]; pop edi; pop esi; pop ebp; pop ebx` — Fix 1 |
| `Hook_P55_LowMaxOrgCliff` | `0x005005DE` | 6 B | `d8 15 48 38 7e 00` | `fcom dword ptr [0x7e3848]` (`5.0f`) — Fix 2 |
| `Hook_P55_FlankSite1` | `0x00686F69` | 10 B | `8d 4f ff b8 67 66 66 66 f7 e9` | `lea ecx, [edi-1]; mov eax, 0x66666667; imul ecx` — Fix 3 |
| `Hook_P55_FlankSite2` | `0x00687914` | 6 B | `b8 67 66 66 66 51` | `mov eax, 0x66666667; push ecx` — Fix 3 |
| `Hook_P55_FlankSite3` | `0x00687ED6` | 6 B | `b8 67 66 66 66 51` | `mov eax, 0x66666667; push ecx` — Fix 3 |
| `Hook_P55_FlankSite4` | `0x00687FC8` | 6 B | `b8 67 66 66 66 51` | `mov eax, 0x66666667; push ecx` — Fix 3 |
| `Hook_P55_ClearStaleSD` | `0x0050CCB1` | 6 B | `0f 85 1b 02 00 00` | `jne 0x50ced2` — Fix 4 |
| `Hook_P55_FortOddsModifiers` | `0x006892ED` | 6 B | `8b bf ac 03 00 00` | `mov edi, dword ptr [edi + 0x3ac]` — Fix 5 |
| `Hook_P55_CombatDurationLog` | `0x004BD4A0` | 5 B | `55 8b ec 6a ff` | `push ebp; mov ebp, esp; push -1` (`FUN_004bd4a0` `CLandCombatSide::ClearAllUnitsOnEnd`) — Debug Log |
| `Hook_P55_ShoulderEntry` | `0x00685CAB` | 11 B | `8a 43 40 84 c0 0f 84 b9 02 00 00` | Loop 3 entry guard, preserves Loop 2 low-ORG retreat flag `[esp+0x12]`, detects safe non-fighting exit — Fix 6 |
| `Hook_P55_ShoulderEval` | `0x00685F0F` | 6 B | `dc 1d 20 84 7e 00` | Blocks dead-end/2-province pocket retreats, checks `ForceOdds` / `NeckOrgRatio`, fixes multi-neighbor overwrite — Fix 6 |

*(Zero conflicts with Patches 1–54. All sites in `Darkest Hour_original.exe` verified via Capstone disassembly.)*

---

## 3. Technical Design — All Five Fixes

### 3.1 Fix 1 — Shared-Enemy Front Merge (`MergeFrontsAcrossSharedEnemy = 1`)

**Hook:** `CMilitaryAI::UpdateFronts` (`FUN_00693ee0`) epilogue at **`0x00694BC8`** (8 B) -> `Cave_P55_MergeSharedEnemyFronts`.
**Entry state:** `ebp = CMilitaryAI*`, `my_country = [ebp + 0x0a]`, front list head `[ebp + 0x278]`, front count `[ebp + 0x280]`, list object `ebp + 0x274` (remove via `vtable[+0x18]`).

**Algorithm (fixpoint loop, capped at 64 merges for safety):**
```text
if MergeFrontsAcrossSharedEnemy == 0 or my_country == 0 or front_count < 2:
    goto epilogue

for iter in 0..63:
    merged = false
    for F1 in [ebp + 0x278]:
        if F1 == 0 or byte [F1 + 0x20] == 0 or byte [F1 + 0x9e] != 0:
            continue
        for fp in [F1 + 0x04]:
            P = GetProvince([fp + 0x04])          // 0x004e9370
            if P == 0: continue
            grp1 = [P + 0x482]                    // friendly landmass group
            for each adj rec in P[+0x298] (0..P[+0x290]-1):
                if rec.border_type == 4: continue // skip impassable
                E = GetProvince(rec.id)
                if E == 0 or E[+0x254] >= 8: continue // skip sea/ocean
                if E[+0x3d8] == 0: continue
                if !IsAtWar(my_country, E[+0x3d8][+0x06]): continue // 0x0044b280
                for each adj rec2 in E[+0x298] (0..E[+0x290]-1):
                    if rec2.border_type == 4: continue // skip impassable
                    Q = GetProvince(rec2.id)
                    if Q == 0 or Q[+0x254] >= 8: continue
                    if Q[+0x482] != grp1: continue // same friendly landmass only!
                    F2 = Q[+0x4a8]
                    if F2 == 0 or F2 == F1: continue
                    if byte [F2 + 0x20] == 0 or byte [F2 + 0x9e] != 0: continue
                    if F2->GetMilitaryAI() != ebp: continue // lea ecx,[F2+0x12]; call [vtable+0xe0]
                    // Merge smaller front into larger front using vanilla helpers
                    n1 = FUN_00527b40(([F1+0x12])->vtable[+0x1a4]())
                    n2 = FUN_00527b40(([F2+0x12])->vtable[+0x1a4]())
                    larger, smaller = (n1 >= n2) ? (F1, F2) : (F2, F1)
                    (ebp + 0x274)->vtable[+0x18](smaller)
                    FUN_0068a2b0(larger, smaller) // ecx = larger, push smaller
                    merged = true
                    break all inner loops -> restart fixpoint
    if !merged:
        break

epilogue:
    mov ecx, dword ptr [esp + 0x54]
    pop edi
    pop esi
    pop ebp
    pop ebx
    jmp 0x00694BD0
```

**Safety invariants:**
- Rear provinces behind impassable borders (e.g. Ponferrada `7165`) remain rear provinces (`[+0x4a8] == 0`) — never promoted to frontline.
- Never merges across oceans or disconnected pockets (`Q[+0x482] == grp1`).
- Never merges allied/foreign fronts (`F2->GetMilitaryAI() == ebp`).
- Heals both newly created splits and already-split fronts on savegame reload.
- Avoids touching front splitting or rewriting `FUN_00693ee0`'s core loop.
- Strictly reduces front count by 1 per merge (guaranteed termination, plus 64-merge guard).

---

### 3.2 Fix 2 — Proportional Low-Max-ORG Attack Penalty (`FixLowMaxOrgAttackPenalty = 1`)

**Hook:** `CDivision::GetCombatStrength` (`FUN_005005b0`) at **`0x005005DE`** (6 B) -> `Cave_P55_LowMaxOrgCliff`.
**Entry state:** `esi = CDivision*`, `ST(0) = cur_org` (already passed `min_org_floor` check at `0x005005C5` with `bCheckOrg != 0`).

**Verified vanilla float constants (`Darkest Hour_original.exe`):**

| Threshold VA | Value | Multiplier VA | Value |
|---|---:|---|---:|
| `0x007E3848` | `5.0f` | `0x007E67DC` | `0.02f` |
| `0x007E4090` | `10.0f` | `0x007E8558` | `0.04f` |
| `0x007E3834` | `15.0f` | `0x007E8554` | `0.08f` |
| `0x007E682C` | `20.0f` | `0x007E8550` | `0.14285715f` |
| `0x007E6858` | `25.0f` | `0x007E854C` | `0.22222222f` |
| `0x007E685C` | `30.0f` | `0x007E34C0` | `0.50f` |
| `0x007E8548` | `35.0f` | `0x007E40B4` | `0.6666667f` |

**Behavior:**
- If `FixLowMaxOrgAttackPenalty == 0`: execute `fcom dword ptr [0x7e3848]; jmp 0x005005E4` (exact vanilla).
- Otherwise:
  1. Spill `cur_org` to stack (`fstp [esp]`), preserve `eax`/`ecx`/`edx`.
  2. Call `FUN_004fd510` (`ecx = esi`, returns effective max ORG in `ST(0)`).
  3. Clamp `eff_max = max(eff_max_org, 1.0f)`.
  4. Compute `scale = max(1.0f, 50.0f / eff_max)` and `cmp_org = cur_org * scale`.
  5. Evaluate the exact 7-tier vanilla staircase against **`cmp_org`** (`< 5.0` -> `0.02`, ..., `< 35.0` -> `0.6666667`, else `1.0`).
  6. Multiply the **original `cur_org`** (NOT `cmp_org`) by the selected multiplier, leave result in `ST(0)`, restore regs/stack, and `jmp 0x0050066F`.

**Invariants:**
- Any division with `eff_max_org >= 50.0` gets `scale = 1.0` -> **100% identical to vanilla**.
- Low-max-ORG units (Militia, HQ, early-war INF) still scale linearly by their true `cur_org` inside `str * org * 0.01`, and only trigger the exhaustion penalty below `70% / 60% / 50% / ...` of their own effective max ORG.

---

### 3.3 Fix 3 — Float Multi-Direction Flanking Odds (`FixMultiDirFlankOdds = 1`)

**Hooks:** All 4 integer-division sites in `FUN_006860f0`:

| Site | Hook VA | Size | `extra_dirs` | `target_fp` reg | Stack slot alloc | Resume VA |
|---|---|---:|---|---|---|---|
| 1 | `0x00686F69` | 10 B | `edi - 1` | `esi` | `sub esp, 4` | `0x00686F91` |
| 2 | `0x00687914` | 6 B | `[ebp - 0x38]` | `esi` | `sub esp, 4` | `0x0068793A` |
| 3 | `0x00687ED6` | 6 B | `[ebp - 0x38]` | `edi` | `sub esp, 4` | `0x00687EFC` |
| 4 | `0x00687FC8` | 6 B | `[ebp - 0x38]` | `edi` | `sub esp, 4` | `0x00687FEE` |

**Shared helper `fn_P55_ApplyFlankDiscount` (`eax = extra_dirs`, `ST(0) = DefStr`):**
- If `FixMultiDirFlankOdds == 0`: exact vanilla `(1.0f - (float)((int)(extra_dirs / 10))) * DefStr`.
- If enabled:
  - If `extra_dirs <= 0`: `mult = 1.0f`.
  - Else: `mult = max(FlankOddsMinDefMult, 1.0f - (float)extra_dirs * FlankOddsBonusPerDir)`.
  - Return `ST(0) = DefStr * mult`.
- Each stub stores `DefEff` into `[esp]` (matching vanilla's pushed arg for `call 0x00689210`), restores `ecx = target_fp`, and jumps to its Resume VA (`push 1; call 0x006afdb0`).

**Defaults & scope:**
- `FlankOddsBonusPerDir = 0.05` (matches `db/misc.txt` line 303's `-0.05` combat Envelopment Mod per extra direction, and is strictly more conservative than `FUN_006853c0` Loop 1 `withdraw_odds`'s `0.10`, avoiding instant-cancels from flanking mismatch between initiation and withdrawal).
- `FlankOddsMinDefMult = 0.50` (prevents `DefEff` from ever collapsing to `0.0` / bogus `1e6` odds on surrounded pockets).
- Affects **AI attack planning/initiation/reinforcement only**; actual combat resolution continues to use `misc.txt`'s `-0.05` Envelopment Mod per extra direction.

---

### 3.4 Fix 4 — Clear Stale `support_defense` Missions (`ClearStaleSupportDefense = 1`)

**Hook:** `CMission::Update` `case 5` at **`0x0050CCB1`** (6 B: `jne 0x50ced2`) -> `Cave_P55_ClearStaleSD`.
**Entry state:** `esi = CLandArmy*`, `edi = CMission*`, `edx = [esi + 0x0c]` (`cur_prov`), `ZF = ([edi + 0x08] == edx)`.

**Behavior:**
- If `ZF == 1`: `jmp 0x0050CCB7` (vanilla arrival clear to mission `0`).
- If `ClearStaleSupportDefense == 0`: `jmp 0x0050CED2`.
- Save volatile registers (`eax`, `ecx`, `edx`), resolve `owner = [esi + 0x248]` and `tgt = GetProvince([edi + 0x08])` (`0x004e9370`).
- If `owner != 0 && tgt != 0 && [tgt + 0x3d8] != 0`, call `IsAtWar([tgt + 0x3d8], [owner + 0x06])` (`0x0044b280`, `__thiscall`, `ret 4`).
- If `al != 0` (target province is controlled by a war enemy): restore `eax`/`ecx`/`edx` (so `edx = [esi + 0x0c]`), and `jmp 0x0050CCB7` (vanilla `FUN_0050b600` clear to mission `0`).
- Otherwise: restore regs and `jmp 0x0050CED2`.

**Safety invariants:**
- Zero interference with Patch 49 stationary `support_defense` on friendly/allied provinces or STEM evacuation (`IsAtWar` is strictly false for friendly/allied/neutral targets).

---

### 3.5 Fix 5 — Wire `smallfort` & `largefort` into `CalcOdds` (`EnableFortOddsModifiers = 1`)

**Hook:** `CFrontAI::CalcOdds` (`FUN_00689210`) at **`0x006892ED`** (6 B: `mov edi, dword ptr [edi + 0x3ac]`) -> `Cave_P55_FortOddsModifiers`.
**Entry state:** `ST(0) = AttStr * terrain_attack`, `ST(1) = DefStr * pocket_mod`, `esi = CAI + 0x8FC` (`[esi + 0x38] = largefort`, `[esi + 0x3c] = smallfort`), `edi = target_prov*`.

**Behavior:**
- If `EnableFortOddsModifiers != 0` and `[edi + 0x1d2] != 0` (province has installation/fort object):
  1. Preserve `eax`/`ecx`/`edx`, call `FUN_004ecf60` (`ecx = edi`, returns current land fort level `float10` in `ST(0)`).
  2. Pop `fort` into stack float slot (note x87 stack depth: `fort` is `ST(0)`, `AttStr` is `ST(1)`, `DefStr` is `ST(2)` — leave `AttStr`/`DefStr` untouched after popping `fort`).
  3. If `fort > 6.0f`: if `dword [esi + 0x38]` (`largefort`) `> 0.0f`, multiply `ST(0)` (`AttStr`) by `[esi + 0x38]`.
  4. Else if `fort > 0.0f`: if `dword [esi + 0x3c]` (`smallfort`) `> 0.0f`, multiply `ST(0)` (`AttStr`) by `[esi + 0x3c]`.
  5. Restore `eax`/`ecx`/`edx`.
- Execute original `mov edi, dword ptr [edi + 0x3ac]` and `jmp 0x006892F3`.

**Safety invariants:**
- Since `ai/default.ai` already defines `smallfort = 1` and `largefort = 1` (and no other `.ai` file overrides them), behavior is **100% neutral (`1.0x`)** until a user raises them in `ai/default.ai` or country AI files (e.g., `smallfort = 1.20` makes AI treat forts more aggressively without changing actual combat fort defense).
- Guarding `modifier > 0.0f` prevents accidentally zeroing out `AttStr` if an uninitialized/zero value is ever encountered.
- **Implementation note (`fnstsw ax` fix):** During testing (`iter_23_p54_p55`), both `Cave_P55_FortOddsModifiers` and `fn_P55_ReadFloat` were found to clobber `eax` via `fnstsw ax` before dereferencing the pointer stored in `eax`. Fixed by keeping the `smallfort`/`largefort` pointer in `edx` (`0x00DED23C: fmul dword ptr [edx]`) and `lo_ptr`/`hi_ptr` in `ecx`.

---

### 3.7 Fix 6 — Fixed Retail Shoulder Auto-Retreat (`FixRetailShoulderAutoRetreat = 1`)

**Hooks:** `Hook_P55_ShoulderEntry` @ `0x00685CAB` (11 B) and `Hook_P55_ShoulderEval` @ `0x00685F0F` (6 B).
**Problem:** Retail `CFrontAI::ExecuteTactical` Loop 3 (`0x00685CAB..0x00685F6D`) orders units to abandon a province if its sole controlled neighbor `N` is under attack. In 2-province pockets (e.g., Gijón `3180` <-> Santander `1726`), attacking both provinces near-simultaneously triggers mutual panic withdrawals where retreating divisions can neither defend nor `support_defense`, letting the attacker collapse the pocket virtually unopposed. Retail also suffered a multi-neighbor overwrite bug at `0x00685F15`.

**Behavior:**
- **Blocks dead-end / 2-province pocket retreats:** skips auto-retreat when neighbor `N` has `[N + 0x14] < 2` friendly exits.
- **Safe-exit check:** skips shoulder auto-retreat if any friendly neighbor `N` is not in active land combat (`!FUN_004e46e0(N)`).
- **Threshold gate:** triggers only if `odds_N >= ShoulderRetreatForceOdds (3.00)` **OR** (`odds_N > 1.5` AND `N`'s defending divisions' average `cur_org / eff_max_org < ShoulderRetreatNeckOrgRatio (0.50)`).
- **Bug fixes:** fixes the vanilla `0x00685F15` multi-neighbor overwrite bug and preserves Loop 2's `[esp + 0x12]` low-ORG retreat flag across Loop 3.

---

### 3.6 Diagnostic Instrument — `[Debug] CombatDurationLog` (Hook 6, Default Off)

**Hook:** `CLandCombatSide::ClearAllUnitsOnEnd` (`FUN_004bd4a0`) entry at **`0x004BD4A0`** (5 B: `55 8b ec 6a ff`) -> `Cave_P55_CombatDurationLog`.
**Purpose:** Measure exact 1-hour-precision duration and outcome of every finished land combat during benchmarks, specifically to detect and minimize battles that are instantly or near-instantly cancelled within the first few hours.

**Behavior:**
- Off by default (`[Debug] CombatDurationLog = 0`, matching `[Debug] MovementChurnLog = 0`). Enabled (`= 1`) during benchmark runs.
- Filters strictly to the **attacker side** (`byte [ecx + 0x4e] == 1`) of **land combats** (`combat = [ecx + 0x40]`, `dword [combat + 0x74] == 1`), so each finished land combat is logged **exactly once**.
- Reads:
  - `prov_id = [[combat + 0x78] + 0x12]`
  - `start_date` from `[combat + 0x94..+0x99]`
  - `now_date` from `[*(0x00893530) + 0x14..+0x19]`
  - `duration_hours = to_hours(now_date) - to_hours(start_date)` where `to_hours = hour + (day + (month + year * 12) * 30) * 24`
  - Lead `att_tag` and `def_tag`
  - `outcome`: `1` = attacker won (`[att + 0x3f] == 0 && [def + 0x3f] != 0`), `0` = defender won (`[att + 0x3f] != 0`), `-1` = cancelled/draw (both `0`)
- Appends one semicolon-delimited CSV row to `combat_duration.csv` in the game root:
  `year;month;day;hour;prov_id;att_tag;def_tag;duration_hours;outcome`
- Executes original `push ebp; mov ebp, esp; push -1` and jumps back to `0x004BD4A5`.

---

## 4. INI Configuration (`db/mod_settings.ini`, `Latin-1` / `cp1252`)

Add under `[FrontAI]`:
```ini
; --- Front Merge, Odds Bug Fixes & Fort Modifiers (Patch 55) ---
MergeFrontsAcrossSharedEnemy = 1
FixLowMaxOrgAttackPenalty = 1
FixMultiDirFlankOdds = 1
FlankOddsBonusPerDir = 0.05
FlankOddsMinDefMult = 0.50
ClearStaleSupportDefense = 1
EnableFortOddsModifiers = 1
FixRetailShoulderAutoRetreat = 1
ShoulderRetreatNeckOrgRatio = 0.50
ShoulderRetreatForceOdds = 3.00
```

Add under `[Debug]`:
```ini
; Log exact duration (hours) and outcome of every finished land combat to combat_duration.csv (0 = off, 1 = on)
CombatDurationLog = 0
```

---

## 5. Modified Files

- `scw_tuning/scripts/gen_patch55.py` — Keystone/Capstone assembler & patch chunk emitter.
- `tools/patch_darkest_hour.bat` and `..\..\patch_darkest_hour.bat` — kept **byte-identical**.
- `db/mod_settings.ini` — `[FrontAI]` Patch 55 keys (incl. Fix 6) and `[Debug] CombatDurationLog = 0` (`Latin-1`).
- `ai/nations/SPA.ai` (`Latin-1`) — `smallfort = 1.2` under `front = { ... }`.
- `ai/nations/SPR.ai` (`Latin-1`) — `smallfort = 1.2` under `front = { ... }`.
- `scenarios/SCW.eug` (`Latin-1`) — SPA and SPR `smallfort = 1.2`.
- `docs/plans/README.md` — moved from `pending/` to `implemented/`.

---

## 6. Verification Summary (2026-12-26)

1. **Static & Binary Verification**
   - `python scw_tuning/scripts/gen_patch55.py --check` -> `791 insns, code=2492B @ 0x00DECC00..0x00DED5BC, data=88B, str=399B, hooks=12, bad_targets=0`.
   - `fnstsw ax` audit across Patches 53–55 confirmed zero remaining pointer clobbers.
   - `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat` byte-identical, `PS_SYNTAX_ERRORS = 0`, `-Verify` exit `0` (`Darkest Hour.exe` == `Darkest Hour_modified.exe`, `SHA256 = E9D71906EE3C84A4223DF9B719D75C75200B0EEB3D4298AE9226EFB10B64529A`).
2. **Live SCW Confirmation Runs (`CombatDurationLog = 1` during runs, restored to `0` afterward)**
   - `iter_24_p54_p55_fix` (pre-Fix 6): **SPA win `1939_02`**, score **`94.00`**, `0–1h` aborts **`20.6%`** (`222/1080`, med `17h`, mean `32.1h`), `346` fort combats / `89` wins, `3180/1726`: `22` combats (`5` at `0–1h`, `12` att wins).
   - `iter_25_shoulder_fix` (with Fix 6): **SPA win `1939_04`**, score **`94.40`**, `0` NAT cores lost (`20.0/20`), `0–1h` aborts **`23.2%`** (`298/1283`, med `12h`, mean `27.7h`), `449` fort combats / `76` wins, `3180/1726`: `26` combats (**`1` at `0–1h`**, `3` att wins, med `48h`). Northern Pocket held `4/5` until `SPA_north.ai` loaded, then fell East?West (`SS 37_03 ? Bilbao 37_03 ? Santander 37_04 ? Gijón 37_06`).
3. **Note:** Extended 5-run SCW benchmark batch is queued separately as a post-verification soak check (not required for implementation verification).
