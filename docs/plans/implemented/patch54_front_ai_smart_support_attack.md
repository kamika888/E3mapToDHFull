# Patch 54 - FrontAI Support-Attack Preservation, Spearhead Allocation & Hour-0 Instant-Join

**Status:** Implemented & Verified (2026-12-26). Bundled in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) and game-root `patch_darkest_hour.bat`; generator in `scw_tuning/scripts/gen_patch54.py` (`1113` insns, `code=3395B @ 0x00DEB400..0x00DEC143`, `data=112B`, `str=341B`, `10` hooks, `bad_targets=0`).
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, current baseline Patch 53).

---

## 1. Motivation & Verified Root Causes

Under Darkest Hour's retail Attack Planner (`FUN_006860f0`, `0x006860F0..0x00688C99`), the AI frequently marches units from still-frontline and vulnerable provinces into a target on direct `attack` (`mission = 1`) when `support_attack` (`mission = 4`) would win the battle cleanly. This creates four compounding problems:

1. **Open frontline holes** when attacking units arrive at the target, inviting counter-attacks into the vacated province.
2. **Excessive FrontAI walking/reshuffling** (`Transit%`, `Relocs/DivYr`) after the target falls.
3. **Lost organization and dug-in** on flanking armies that never needed to relocate.
4. **Wasted synergy with Patch 49:** under stationary instant-join `support_defense` (`mission = 5`) and `reserves` (`mission = 6`), the attacker no longer needs a massive stack physically inside the captured province to hold it — a sturdy spearhead occupying the target is immediately reinforced by stationary neighboring units the moment a counter-attack starts.

### 1.1 Live Savegame Evidence (Malaga `349` / Granada `350`)

Auditing `AutoSave_Andorra_1936_September_1.eug`, `AutoSave_Andorra_1936_October_1.eug`, and `autosave.eug` (`1936-10-01 15:00`) confirms the exact mechanism:

**Verified map topology around Malaga (`349`, SPR):**

| Source Province | Owner | Adjacencies | `other_enemy_neighbors` (excl. `349`) | Role |
|---|---|---|---:|---|
| `1157` (Cadiz) | SPA | `348` (ENG), `349` (SPR), `3200` (SPA) | **0** | Closing-front (safe to march into `349`) |
| `3200` (Jerez) | SPA | `346`, `347`, `3201` (SPA), `1157` (SPA), `349` (SPR) | **0** | Closing-front (safe to march into `349`) |
| `3201` | SPA | `347`, `350`, `351`, `3200` (SPA), `349` (SPR), `2618` (SPR) | **1** | Still-frontline (keep defenders, prefer `support_attack` once spearhead is met) |
| `350` (Granada) | SPA | `3201` (SPA), `349`, `7107`, `2618`, `3204` (SPR) | **3** | Exposed salient (higher keep floor; avoid vacating) |

*(In `autosave.eug`, SPR held `6` divs in `7107`, `1` in `2618`, and `3` in `3204` — `10` divisions bordering Granada `350`.)*

**Exact mission timestamp progression across saves:**
- **Sep 1 save:** `350` (`XLVI Cuerpo`, `7th Corps`) and `3201` (`X Cuerpo`) were legitimately assigned `support_attack` targeting `349` (with `path = [349]`).
- **Oct 1 / `autosave.eug`:**
  - `Sep 27 14:00`: `1157` (`1` div), `3200` (`2 + 2` divs), and `3201` (`XIX Cuerpo`, `1` div) issued `attack` (`mission = 1`) on `349`.
  - **`Sep 29 00:00` (all at the same hour):** `350` Granada (`XLVI Cuerpo`, `2` divs — the *only* unit left in Granada!), `3201` (`X Cuerpo`, `2` divs), and `3201` (`7th Corps`, `1` div) were **all converted simultaneously** into direct `attack` (`mission = 1`) on `349`.

### 1.2 Four Root Causes in Retail `FUN_006860f0`

1. **Root Cause 1 (Vanilla Bug — Ongoing `support_attack` Silently Overwritten to `attack`):**
   - **Existing-attacker scan (`0x00686E0C..0x00686E9F`):** When `0x006860F0` re-evaluates an ongoing target `P`, it collects every land army with `!IsIdle()` (`+0x22e->vtable[+8]() == 0`) and `[unit + 0x268] == target_id` into `target + 0x6E` (`target->attackers`).
     - Active `support_attack` units retain `path = [P]` while fighting (so `IsIdle()` is `0`).
     - This scan **never checks `[unit + 0x264]` (`mission`)**, so it collects `mission = 4` (and even any stray non-attack mission targeting `P`).
     - It **never inserts** those existing `support_attack` units into the local support list `[ebp - 0x120]` (which is not even initialized until `0x00687040..0x00687055`).
   - **Mission ordering (`0x006881C8..0x006882C7`):** Whenever the ongoing battle drops below `max_attack_odds` (for instance, when SPR's 3-div `IV Cuerpo` instant-joins from `7107` under Patch 49) and reaches Mission Ordering, every unit in `target + 0x6E` is mapped:
     - Present in `[ebp - 0x120]` ? `edi = 4` (`MISSION_SUPPORT_ATTACK`).
     - Absent from `[ebp - 0x120]` ? **`edi = 1` (`MISSION_ATTACK`)**.
     - Existing `attack` units (`1 == 1`) skip `OrderMission` and keep their original timestamp (`Sep 27 14:00`).
     - Existing `support_attack` units (`4 != 1`) trigger `CMission::OrderMission(unit, 1, P, ...)` — **forcibly overwriting every previously-assigned `support_attack` army (including those from retail's Second Support-Attack Pass at `0x006886C8`) into a full `MISSION_ATTACK` march.**

2. **Root Cause 2 (No Target-Side Cap on Direct-Attack Divisions):**
   - Retail `0x006876C4..0x00687860` only checks source-side `desired = clamp(round(otherThreat * 0.5), 1, 5)`. It has **no target-side tracking** of how many direct-attack divisions are already marching into `P`.
   - **Positive retail property to leverage:** At `0x00686CD4..0x00686DC1`, retail *already* sorts the source-province list (`[ebp - 0x134]`) in **ascending order of adjacent enemy-province count**. Thus closing-front provinces (`1157`, `3200`) are already processed *before* still-frontline (`3201`) and exposed salient (`350`) provinces.

3. **Root Cause 3 (Reserve-Guard Bypasses & Filtered `otherThreat`):**
   - `otherThreat` (`0x0068733A..0x00687467`) only sums across `local_9c` (targets that passed `FUN_006894a0`).
   - At `0x00687478..0x00687565`, `bl = 1` completely bypasses the reserve guard (`jmp 0x006877F0` ? direct `attack`) when `otherThreat == 0` (`0x00687515`), `front_divs <= front_provs + 1` (`0x006874EA`), or the connected area has `<= 3` provinces (`0x00687493`) — even when the source province still borders enemy-controlled provinces.

4. **Root Cause 4 (Unnecessary & Failed-Split Direct Commits):**
   - When `vtable[+0x24]()` fails to split (`edi == 0` at `0x00687711`), retail falls through to `0x006877F3` and sends the entire stack on `MISSION_ATTACK (1)`, potentially vacating `S`.
   - Meanwhile, on normal fronts where **no** source has `other_enemy_nbs == 0`, controlled corps splitting *is* useful so a province with e.g. 5 divisions can send 3 as a sturdy spearhead while leaving 2 behind!

### 1.3 Verified Timing Audit: `support_attack` 1-Hour Join Delay & Loop 1 `withdraw_odds` Race

Decompilation of `CMission::OrderMission` (`0x0050B600`), `CMission::Update` (`0x0050C590`), and `FUN_006853c0` Loop 1 reveals three critical timing realities that the first draft under-weighted:

1. **Verified 1-hour join delay (`0x0050B600` & `0x0050C590` `case 4`):**
   - `OrderMission(unit, 1, P, ...)` (`mission = 1`) enters `switchD_0050b75a_caseD_2` and immediately queues a Move command to `P`, starting combat on Hour 0 as soon as it engages.
   - `OrderMission(unit, 4, P, ...)` (`mission = 4`) does **not** issue a Move command — it waits for `CMission::Update` `case 4` (`0x0050C590`) to tick, scan `[P + 0x1aa]` for an active land combat, and call `FUN_00512660(unit, P)`.
   - Therefore, whenever a battle starts (or restarts), `support_attack` units typically lag **1 hour behind** the marching spearhead.

2. **Post-victory reinforcement clash risk (`case 4` `else` branch):**
   - When the defending army retreats while the attacking spearhead is still marching toward `P`, `CMission::Update` `case 4`'s `else` branch sees `[P + 0x1aa] == 0` and calls `FUN_005127f0` — dropping the `support_attack` unit out of combat while keeping `mission = 4` watching `P` until `P` is no longer hostile.
   - If fresh enemy reinforcements materialize in `P` before the spearhead arrives, the tired/low-org spearhead fights **Hour 0 alone** until `support_attack` rejoins 1 hour later. A fragile 1–2 division spearhead can shatter or bounce instantly before help arrives!

3. **Hour-0 `withdraw_odds` race (`FUN_006853c0` Loop 1):**
   - `FUN_006853c0` Loop 1 (`0x00685481..0x006856D6`) populates `target + 0x72` (`attackers`) **strictly from `combat->att_side` (`[combat + 0x80]`)**.
   - If `CFrontAI::Execute` ticks during the 1-hour window before `support_attack` joins `combat->att_side`, Loop 1 evaluates `AttStr(spearhead only) / DefStr(full Patch 53)` against `withdraw_odds` (`1.10`) and can **prematurely cancel the entire attack** before the `support_attack` armies even fire a shot!

*(Combined lesson: we MUST preserve a sturdy battle-aware spearhead — never starving normal fronts down to 1 lone division — AND give Loop 1 visibility of pending `mission = 4` armies waiting to join `P`.)*

---

## 2. Verified Binary Surfaces & Pristine Hook Bytes

Diffing `Darkest Hour_original.exe` against Patch 53 `Darkest Hour_modified.exe` confirms **`0` existing patch bytes** in `0x006860F0..0x00688CA0` and **`0` patch bytes** at `0x006856BB`.

### 2.1 Hook Sites (Verified Against Live Patch 53 `Darkest Hour_modified.exe`)

| Hook Name | Address | Size | Pristine Bytes | Disassembly / Role |
|---|---|---:|---|---|
| `Hook_P54_LoaderChain` | `0x00DE95BE` | 5 B | `e9 2d 21 fe ff` | `Loader_P53` tail `jmp 0x00DCB6F0`; chains to `Loader_P54_ReadConfig` |
| `Hook_P54_ScanFilter` | `0x00686E42` | 9 B | `8b 8f 68 02 00 00 3b 48 04` | Layer A1: only collect `mission == 1 \|\| mission == 4` into `target + 0x6E` |
| `Hook_P54_DirectCheck` | `0x00687F68` | 7 B | `8b c7 8b 7f 08 8b 18` | Layer A2: treat existing `mission == 4 && target == P` as in support list |
| `Hook_P54_OrderPreserve` | `0x006881C8` | 6 B | `8b bd e0 fe ff ff` | Layer A3: force `edi = 4` (`jmp 0x00688259`) for existing `mission == 4 && target == P` |
| `Hook_P54_Loop1SupportAtt` | `0x006856BB` | 5 B | `e8 f0 a6 02 00` | Layer A4: wrap `call 0x006AFDB0` (`AttStr`) in Loop 1 to include pending adjacent `mission == 4` armies |
| `Hook_P54_SpearheadPolicy` | `0x00687553` | 10 B | `8b 45 bc 83 b8 84 00 00 00 03` | Layer B: battle-aware spearhead cap + exposure-scaled keep floor |
| `Hook_P54_FailedSplit` | `0x00687711` | 6 B | `0f 84 dc 00 00 00` | Layer B: when `vtable[+0x24]()` fails to split (`edi == 0`), route to `support_attack` (`0x0068782A`) instead of vacating `S` |
| `Hook_P54_SAInstantOnCombat` | `0x005AF698` | 5 B | `e8 a3 0e 00 00` | Layer C1: wraps `call 0x005B0540` (`CreateCombat`) to instant-join waiting adjacent `mission = 4` armies for both player & AI |
| `Hook_P54_OrderCapture` | `0x0050B64B` | 9 B | `a1 18 17 dc 00 8b 7c 24 30` | Layer C2a: saves pristine `unit*` (`param_2`) into re-entrant 8-deep stack before `CMission::OrderMission` clobbers `[esp+0x30..0x38]` and `edi` |
| `Hook_P54_SAInstantOnOrder` | `0x0050BB3E` | 7 B | `8b 4c 24 20 5f 5e 5d` | Layer C2b: `CMission::OrderMission` single epilogue pops saved `unit*`, reads `[unit+0x264/0x268]` directly, and instant-joins `mission = 4` onto active land combat (player & AI) |

### 2.2 Verified `FUN_006860f0` Stack Frame Offsets

| Stack Slot | Contents |
|---|---|
| `[ebp - 0x18]` | `CFrontAI* front` (`[front + 0x1C]` = `CCountry*`) |
| `[ebp - 0x1C]` | `CFrontProv* source_fp` (`[source_fp + 0x04]` = `source_id`, `[source_fp + 0x48]` = friendly unit list head) |
| `[ebp - 0x24]` | `int desired` (source-side divisions to keep back) |
| `[ebp - 0x2C]` | `CFrontProv* target_fp` (`[target_fp + 0x04]` = `target_id`, `[target_fp + 0x48]`/`+0x50` = def list, `[target_fp + 0x6E]`/`+0x72` = att list) |
| `[ebp - 0x3C]` | `CProvince* source_prov` |
| `[ebp - 0x44]` | `CFrontAIPrefs* prefs` (`[prefs + 0x84]` = `recklessness`) |
| `[ebp - 0x54]` | `CProvince* target_prov` |
| `[ebp - 0x60]` | `CLandArmy* selected_army` |
| `[ebp - 0x120]` | Support-attack list head (`[ebp - 0x11C]` tail, `[ebp - 0x118]` count) |
| `[ebp + 0x08]` | `int otherThreat` (at `0x00687553`); later reused for `available` count (at `0x006876C4`) |
| `bl` | Reserve-guard bypass flag at `0x00687553` |

*(At `0x006856BB` inside Loop 1: `ecx = target_fp` (`ebp`), `[esp]` = `DefStr` scaled, `[esp + 0x1C]` = `withdraw_odds`, `[esp + 0x20]` = `front`, `[ebp + 0x04]` = `target_id`, `[ebp + 0x72]` = current `combat->att_side` list head. Verify exact `ebp` / `ebx` / `edi` preservation during generator assembly.)*

---

## 3. Redesigned Architecture (Layer A + Layer B)

Both layers are independently toggleable in `db/mod_settings.ini`.

### 3.1 Layer A — Fix Overwrite Bug & Hour-0 `withdraw_odds` Race

1. **`Hook_P54_ScanFilter` (`0x00686E42`, `SupportAttackPreventOverwrite`):**
   - Before comparing `[edi + 0x268] == [eax + 4]`, require `[edi + 0x264] == 1` (`MISSION_ATTACK`) OR `[edi + 0x264] == 4` (`MISSION_SUPPORT_ATTACK`). Skip all other missions to `0x00686F28`.
2. **`Hook_P54_DirectCheck` (`0x00687F68`, `SupportAttackPreventOverwrite`):**
   - After loading `ebx = [eax]`, if `[ebx + 0x264] == 4 && [ebx + 0x268] == target_id`, jump to `0x00687F97` (treat as support unit — cannot falsely satisfy "target has at least one direct attacker").
3. **`Hook_P54_OrderPreserve` (`0x006881C8`, `SupportAttackPreventOverwrite`):**
   - Before scanning `[ebp - 0x120]`, if `[esi + 0x264] == 4 && [esi + 0x268] == target_id`, jump to `0x00688259` (`edi = 4`, `[ebp - 0x50] = 1`). `0x00688200` skips `OrderMission` and synchronized arrival, preserving `mission = 4` and its original timestamp across hourly ticks.
4. **`Hook_P54_Loop1SupportAtt` (`0x006856BB`, `SupportAttackLoop1Visibility`):**
   - Calls original `0x006AFDB0(1)` (`ST(0) = AttStr_in_combat`).
   - Scans passable land neighbors of `target_prov` (`P`) whose controller cooperates with `front->country` (`FUN_0044a690`).
   - For each land army `U` in neighbor `[N + 0x1c2]` that:
     - has `[U + 0x264] == 4` AND `[U + 0x268] == target_id`,
     - is not retreating (`[U + 0x17b] == 0`), not already in active combat (`[U + 0x11c]` count `== 0`), and not already in `[ebp + 0x72]` (pointer dedupe),
     - has `avg_org_ratio >= 0.20` (matching planner's `0x00688F0A` active-target org threshold),
   - Adds `FUN_0051c3a0(U, 1, 0, target_id, bRiver)` (same `param_2 = 1` as `0x006AFDB0(1)`) to `ST(0)`!
   - **Impact:** Eliminates premature Hour-0 `withdraw_odds` cancellations during the 1-hour window before `support_attack` units join `combat->att_side`.

*(Deferred optional Layer C: if SCW/live tests still reveal post-victory reinforcement-clash bounces caused by the 1-hour `case 4` rejoin delay, add an Hour-0 instant-join hook for `mission = 4` symmetric with Patch 49's `SupportDefenseInstantJoin`.)*

### 3.2A Layer C — Symmetric Player + AI Hour-0 Instant-Join (`SupportAttackInstantJoin`)

Implemented in `[Engine]` (matching Patch 49's `SupportDefenseInstantJoin` / `ReservesInstantJoin`):

1. **`Hook_P54_SAInstantOnCombat` (`0x005AF698`, wraps `call 0x005B0540`):**
   - Forwards all 5 `__stdcall` arguments to `CreateCombat` first.
   - If `SupportAttackInstantJoin != 0 && combat_type == 1 && !g_P54_InInstantJoin`, calls `fn_P54_JoinWaitingSupportAttackers(battle_prov, attacker)` to scan passable adjacent land provinces and immediately join waiting allied/friendly `mission = 4 && target == battle_prov_id` armies (land, idle, non-retreating, not in combat, `divs > 0`, start date reached, cooperating with `attacker->owner`, at war with `battle_prov->ctrl`) via `FUN_00512660` (with `CombatServer::TryJoinCombat` fallback).
2. **`Hook_P54_OrderCapture` (`0x0050B64B`) + `Hook_P54_SAInstantOnOrder` (`0x0050BB3E`, `CMission::OrderMission` single epilogue):**
   - `CMission::OrderMission` reuses `[esp+0x30/0x34/0x38]` as scratch variables (`0x0050B694`, `0x0050B851`, `0x0050B8B8`, `0x0050BA3D`) and shifts `edi` by `+0x18` on move paths (`0x0050B7FC`, `0x0050B962`, `0x0050BAE2`). `OrderCapture` saves pristine `unit*` (`param_2`) into a static 8-deep stack (`g_P54_OrderDepth` / `g_P54_OrderStack`); `SAInstantOnOrder` unconditionally pops it before any early exit and reads `mission` (`+0x264`) and `target_id` (`+0x268`) directly from `unit*`.
   - If `SupportAttackInstantJoin != 0 && !g_P54_InInstantJoin && mission == 4`, verifies the newly ordered land army is idle, non-retreating, not in combat, `divs > 0`, start date reached, passably adjacent to `target_id`, at war with `target_prov->ctrl`, and `target_prov` has an active land combat with a cooperating attacker on `combat->att_side` (`+0x80`). If so, joins immediately via `FUN_00512660` (+ `TryJoinCombat` fallback).
- Both hooks run identically for human players and AI (zero `CAI*` or `IsHuman` checks). Uses a re-entrancy guard `g_P54_InInstantJoin`.

### 3.2 Layer B — Exposure-Scaled Keep Floor & Battle-Aware Spearhead Cap

Active when `EnableSmartSupportAttack != 0`. Notice the key design improvement from the first draft: **we drop the brittle `ExposedNeighbors` hard cap at `direct_divs >= 1`** (which would starve attacks on typical curved/dense fronts where every source borders 1–2+ other enemy provinces down to a single fragile direct division).

Instead, Layer B uses **three balanced principles**:

1. **Never empty a still-frontline province when `available >= 2` (exposure-scaled keep floor).**
2. **Build a sturdy, battle-aware spearhead (sized to target defenders & exposure, not stuck at 1 division).**
3. **Once the spearhead is met, send every remaining unit from still-frontline sources intact as `support_attack`.**

#### Helpers
- **`fn_P54_CountDirectDivs(target_fp, support_head)`:** Sums `unit->GetDivCount()` across `[target_fp + 0x72]`, skipping armies in `support_head` or (when Layer A is on) with `[unit + 0x264] == 4 && [unit + 0x268] == target_id`.
- **`fn_P54_CountEnemyNeighbors(prov, country, exclude_prov_id)`:** Direct scan of `[prov + 0x290]` / `[prov + 0x298]` (skipping border type `4`, sea/ocean `[N + 0x254] >= 8`, null controller, and `exclude_prov_id`), counting controllers at war with `country` (`FUN_0044b280`). Immune to `FUN_006894a0` filtering.
- **`fn_P54_CountTargetDefDivs(target_fp)`:** Sums `unit->GetDivCount()` across `[target_fp + 0x48]` (non-retreating defenders).
- **`fn_P54_CountSourceAvail(source_fp, target_id)`:** Same eligible-division count as `0x006875FE..0x006876C2` (needed inside `0x00687553` before retail computes `available` at `0x006875FB`).

#### Formulae
```text
target_enemy_nbs = fn_P54_CountEnemyNeighbors(target_prov, country, -1)
target_def_divs  = fn_P54_CountTargetDefDivs(target_fp)

cap_by_front = BaseSpearhead + PerTargetEnemy * target_enemy_nbs
cap_by_defs  = ceil(target_def_divs * DefDivRatio)
spearhead_cap = clamp(max(cap_by_front, cap_by_defs), MinSpearhead, MaxSpearhead)
```
*(Final tuned defaults in `db/mod_settings.ini`: `Base=4, PerTargetEnemy=1, DefDivRatio=0.75, Min=4, Max=10`, tuned up from initial `Base=3, DefDivRatio=0.50, Min=3, Max=8` to reduce spearhead bounces.)*

```text
if other_enemy_nbs == 0:
    keep_floor = 0                         # Closing-front: safe to march forward
elif other_enemy_nbs == 1:
    keep_floor = MinKeepFrontDivs          # Default: 1 div
else:  # other_enemy_nbs >= 2 (exposed salient, e.g., Granada 350)
    keep_floor = MinKeepExposedDivs        # Default: 2 divs
```

#### Policy Logic at `Hook_P54_SpearheadPolicy` (`0x00687553`)

1. **Closing-front sources (`other_enemy_nbs == 0`, e.g., `1157` Cadiz, `3200` Jerez):**
   - Run pristine retail logic unchanged — collapses pockets cleanly and supplies the spearhead first (thanks to retail's ascending enemy-neighbor sort at `0x00686CD4`).
2. **Still-frontline sources (`other_enemy_nbs > 0`):**
   - If `prefs.recklessness == 3`: keep retail bypass behavior.
   - **Rule B1 — Spearhead cap reached (`direct_divs >= spearhead_cap`):**
     - Route `selected_army` directly to `MISSION_SUPPORT_ATTACK (4)` (`ebx = [ebp - 0x60]; jmp 0x0068782A`) — **no split**, full corps stays dug-in and ready for Patch 49 `support_defense`.
   - **Rule B2 — Sturdy spearhead still needed (`direct_divs < spearhead_cap`):**
     - Compute retail `vanilla_desired` (exact formula from `0x0068756B..0x006875F1`).
     - `effective_keep = max(vanilla_desired, keep_floor)`.
     - **First-attacker deadlock protection (`direct_divs == 0`):**
       - If `available >= 2`: clamp `effective_keep = min(effective_keep, available - 1)` and clear `bl = 0`, so the safest source sends direct attackers **without ever emptying itself**!
       - If `available == 1` (sparse 1-div-per-tile front): leave retail `bl` untouched for this first source only so sparse fronts do not freeze with `0` direct attackers.
     - **Subsequent attackers (`direct_divs >= 1`):**
       - Clear `bl = 0` unconditionally (disables `otherThreat == 0`, thin-front, and small-area bypasses from vacating any additional still-frontline province).
       - Set `[ebp - 0x24] = effective_keep` and jump straight to `0x006875F8`. Retail's split logic then cleanly keeps `effective_keep` divisions in `S` while contributing surplus divisions to reach `spearhead_cap` (or routing to `support_attack` if no surplus exists!).
3. **Failed-split guard at `Hook_P54_FailedSplit` (`0x00687711`):**
   - Retail jumps to `0x006877F3` (`MISSION_ATTACK`) if `vtable[+0x24]()` fails to split (`edi == 0`).
   - Patch 54: if `EnableSmartSupportAttack != 0 && other_enemy_nbs > 0 && direct_divs >= 1`, redirect to `0x0068782A` (`MISSION_SUPPORT_ATTACK`) instead of sending the whole corps out and emptying `S`.

### 3.3 Worked Traces

1. **Malaga (`349`, `target_enemy_nbs = 1`, `target_def_divs = 4` ? `spearhead_cap = max(3+1, 2) = 4`):**
   - `1157` Cadiz (`other_enemy_nbs = 0`): `1` div ? **`attack`** (`direct_divs = 1`).
   - `3200` Jerez (`other_enemy_nbs = 0`): `2 + 2` divs ? **`attack`** (`direct_divs = 5`).
   - `3201` (`other_enemy_nbs = 1`): `5 >= 4` ? **all armies `support_attack`** (stay dug-in, ready to instant-defend `349` or `3201`).
   - `350` Granada (`other_enemy_nbs = 3`): `5 >= 4` ? **all armies `support_attack`** (Granada stays fully defended against Motril `7107` / `2618` / `3204`).
   - Subsequent ticks: Layer A1–A3 prevent overwrite to `attack`; Layer A4 prevents Hour-0 `withdraw_odds` cancellation.

2. **Dense normal front (no closing-front source; 3 neighbors with `other_enemy_nbs = 1..2`, `5` divs each; target has `6` defenders, `2` enemy nbs ? `spearhead_cap = 5`):**
   - Neighbor A (`other_enemy_nbs = 1`, `5` divs, `keep_floor = 1`): sends `4` divs on **`attack`**, keeps `1` (`direct_divs = 4`).
   - Neighbor B (`other_enemy_nbs = 2`, `5` divs, `keep_floor = 2`): still needs `1` div (`4 < 5`), splits `1` div to **`attack`** or keeps `2` and contributes `3` (`direct_divs >= 5`). *(Wait — verify in testing: if a neighbor splits down to `effective_keep = 2`, all `3` surplus march in giving `direct_divs = 7`, which is safe and sturdy, leaving `2` dug-in in B!)*
   - Neighbor C (`other_enemy_nbs = 2`, `5` divs): `direct_divs >= 5` ? **all `5` divs `support_attack`** (full stack intact, dug-in preserved).

3. **Tight medium front (2 neighbors with `other_enemy_nbs = 2`, `3` divs each; target has `3` defenders, `2` enemy nbs ? `spearhead_cap = 5`):**
   - Neighbor A (`3` divs, `keep_floor = 2`): keeps `2` dug-in, sends `1` on **`attack`** (`direct_divs = 1`).
   - Neighbor B (`3` divs, `keep_floor = 2`): keeps `2` dug-in, sends `1` on **`attack`** (`direct_divs = 2`), OR stays `support_attack` if `otherThreat` demands keeping all `3`.
   - Neither province is ever emptied; total attacking power is full `6` divs via `support_attack`.

4. **Sparse 1-div-per-tile front (3 neighbors, `1` div each, `other_enemy_nbs = 1`):**
   - First source (`direct_divs == 0`, `available == 1`): retail bypass lets it launch **`attack`** (`direct_divs = 1`), preventing deadlock.
   - Neighbors B & C (`direct_divs >= 1`): `bl = 0`, `effective_keep >= 1` ? both **stay stationary on `support_attack`**, never leaving holes behind!

---

## 4. Proposed `[FrontAI]` INI Keys (`db/mod_settings.ini`)

Add under `[FrontAI]`, parsed via Patch 53's INI loader helpers (`GetPrivateProfileStringA` / int parsing, invalid values keep defaults):

| Key | Type | Default | Range | Purpose |
|---|---|---:|---|---|
| `SupportAttackInstantJoin` (`[Engine]`) | int `0/1` | `1` | `0/1` | Layer C: symmetric player + AI Hour-0 instant-join for `support_attack` (`mission = 4`) |
| `EnableSmartSupportAttack` | int `0/1` | `1` | `0/1` | Master switch for Patch 54 Layer B spearhead & keep-floor policy |
| `SupportAttackPreventOverwrite` | int `0/1` | `1` | `0/1` | Layer A1–A3: fix vanilla `support_attack -> attack` overwrite bug |
| `SupportAttackLoop1Visibility` | int `0/1` | `1` | `0/1` | Layer A4: count pending adjacent `mission = 4` armies in Loop 1 `withdraw_odds` |
| `SupportAttackBaseSpearhead` | int | `4` *(tuned from 3)* | `[1, 20]` | Base direct-attack divisions to occupy target `P` |
| `SupportAttackPerTargetEnemy` | int | `1` | `[0, 5]` | Extra spearhead divs per enemy-controlled neighbor of `P` |
| `SupportAttackDefDivRatio` | float | `0.75` *(tuned from 0.50)* | `[0.0, 2.0]` | Minimum spearhead as fraction of `target_def_divs` (`ceil(defs * ratio)`) |
| `SupportAttackMinSpearhead` | int | `4` *(tuned from 3)* | `[1, 20]` | Lower clamp on `spearhead_cap` |
| `SupportAttackMaxSpearhead` | int | `10` *(tuned from 8)* | `[1, 30]` | Upper clamp on `spearhead_cap` |
| `SupportAttackMinKeepFrontDivs` | int | `1` | `[0, 5]` | Minimum divisions kept in still-frontline `S` (`other_enemy_nbs == 1`) |
| `SupportAttackMinKeepExposedDivs` | int | `1` *(tuned from 2)* | `[0, 6]` | Minimum divisions kept in exposed salient `S` (`other_enemy_nbs >= 2`) |
| `SupportAttackDebugLog` | int `0/1` | `0` | `0/1` | Optional diagnostic CSV log (`support_attack_debug.log`) |

---

## 5. `.mod` Memory Allocation (No PE Resize Needed)

Patch 53's Option B PE expansion already extended `.mod` to `0x00DC9000..0x00DF9000` (192 KB), leaving **56 KB contiguous free space** after `0x00DEAEFF`:

| Region | Address Range | Size | Contents |
|---|---|---:|---|
| `DATA_P54` | `0x00DEB000..0x00DEB0FF` | `256` B | 11 INI config values + debug header flag |
| `STR_P54` | `0x00DEB100..0x00DEB2FF` | `512` B | `[FrontAI]` section/key names + optional debug format string |
| `CODE_P54` | `0x00DEB400..0x00DECFFF` | `~7` KB reserved (~`1.0–1.4` KB expected) | Jump table, `Loader_P54_ReadConfig`, Layer A1–A4 & Layer B caves/helpers |

- **Loader chain:** Patch `Loader_P53` tail jump at `0x00DE95BE` (`e9 2d 21 fe ff` ? `jmp 0x00DCB6F0`) to jump to `Loader_P54_ReadConfig`, which then jumps to `0x00DCB6F0`.

---

## 6. Edge Cases, Interactions & Risks

1. **Zero-direct-attacker abort (`0x00687F52`):** If every attacker were `support_attack`, the planner cancels the entire attack. Rule B2 (`direct_divs == 0`) guarantees at least `1` direct `MISSION_ATTACK` army whenever an eligible source exists (and keeps `effective_keep <= available - 1` when `available >= 2`).
2. **Hour-0 `withdraw_odds` race (`0x006856BB`):** Handled directly by Layer A4 (`Hook_P54_Loop1SupportAtt`), preventing Loop 1 from cancelling a winning attack before `support_attack` units join 1 hour later.
3. **Post-victory reinforcement clash (`case 4` `else` branch):** Mitigated by the battle-aware spearhead cap (`Base=3, PerTargetEnemy=1, DefDivRatio=0.50, Min=3, Max=8`), ensuring a sturdy spearhead rather than a fragile 1-div unit arrives at `P`. If bounces are still observed during SCW testing, **Layer C (instant-join `support_attack`, symmetric with Patch 49)** is the clean follow-up.
4. **Synchronized arrival (`0x0068834D`):** Only loops over newly-ordered `mission = 1` armies (`[ebp - 0x188]`). Layer A3 ensures preserved `mission = 4` units stay out of that list.
5. **Second Support-Attack Pass (`0x006886C8`):** Now actually sticks across hourly ticks instead of being silently converted to `MISSION_ATTACK`.
6. **Patch 49 (`SupportDefenseInstantJoin` / `StayInPlace`):** Strong positive synergy — the spearhead occupies `P`, while flanking `support_attack` units keep dug-in/org and immediately instant-defend `P` or their own province `S`.
7. **Patch 53 (`DefStr` / `MoveStayA/B`):** Completely orthogonal. Patch 53 hooks `FUN_006afaf0` (`0x006AFD33`) and `MoveUnitsToFront` (`0x00682DEF`, `0x00683051`); Patch 54 hooks `FUN_006853c0` (`0x006856BB`) and `FUN_006860f0`. Note that `MoveUnitsToFront` already counts `mission = 4` as stationary in its origin province.
8. **Pocket liquidation:** Closing-front sources (`other_enemy_nbs == 0`) keep unchanged retail direct-attack logic, collapsing pockets promptly.
9. **STEM (`Patch 18`):** Unaffected.

---

## 7. Implementation & Verification Summary (2026-12-26)

### 7.1 Static & Binary Verification
- **Generator:** `scw_tuning/scripts/gen_patch54.py --check` -> `1113 insns, code=3395B @ 0x00DEB400..0x00DEC143, data=112B, str=341B, hooks=10, bad_targets=0`.
- **Bug fixed during verification:** Restored missing `mov edi, dword ptr [ebp - 0x1c]` (`source_fp`) inside `Cave_P54_SpearheadPolicy` (`sp_store_keep`) before `jmp 0x006875f8`, which had caused `0x006875FE: mov ebx, [edi + 0x48]` to read `CProvince + 0x48 == 0` and force every `other_enemy_nbs >= 1` unit to `support_attack`.
- **Patchers & binary:** Bundled in both `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat`; `-Verify` exit `0` (`Darkest Hour.exe` == `Darkest Hour_modified.exe`, `SHA256 = E9D71906EE3C84A4223DF9B719D75C75200B0EEB3D4298AE9226EFB10B64529A`).

### 7.2 Live SCW Confirmation Runs (Combined Patch 54 + Patch 55)
- `iter_24_p54_p55_fix` (pre-P55 Fix 6): **SPA win `1939_02`**, score **`94.00`**, `0–1h` aborts **`20.6%`** (`222/1080`, med `17h`, mean `32.1h`), `346` fort combats / `89` wins.
- `iter_25_shoulder_fix` (with P55 Fix 6): **SPA win `1939_04`**, score **`94.40`**, `0` NAT cores lost (`20.0/20`), `0–1h` aborts **`23.2%`** (`298/1283`, med `12h`, mean `27.7h`), `449` fort combats / `76` wins.
- **Note:** Extended 5-run SCW benchmark batch is queued separately as a post-verification soak check (not required for implementation verification).

---

## 8. Modified Files

- `scw_tuning/scripts/gen_patch54.py` (generator)
- `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat`
- `db/mod_settings.ini` (`[FrontAI]` and `[Engine]` Patch 54 keys)
- `docs/plans/README.md` (moved from `pending/` to `implemented/`)
