# Patch 53 - Neighbor-Province Defense Odds & Stationary Stay Accounting

**Status:** Implemented & Verified (2026-12-25). Bundled in `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat` (`SHA256: A21BD2D26850372E366191972F0BDFF729403CA2B853348F24AF46FD25479D1A`).
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, current baseline Patch 52).

---

## 1. Audit of Prior Draft & Verified Binary Findings

This revision completely replaces the earlier Patch 51 draft after verifying every claim against the live `Darkest Hour.exe`, Ghidra decompilation of `Darkest Hour_original.exe` / `Darkest Hour_modified.exe`, the Patch 46/49/50/51/52 generators, and `CMission::Update` (`0x0050C590`).

### 1.1 Findings Verified TRUE in the Prior Draft

1. **`reinforce_odds` (`CFrontAIPrefs + 0x7C` / `CAI + 0x978`) is confirmed dead in retail v1.05.2.**
   - Parser token `0x44b` (`1099`) is registered at `0x00530EBA` and parsed into `CFrontAIPrefs + 0x7C` at `0x006C0FE4` inside `FUN_006c0640` (registered in `FUN_006bfaa0..0x006bfabe`).
   - Constructor `FUN_006bdbe0` (`0x006BDC9F`) initializes `CFrontAIPrefs + 0x7C` to `1.0f` (`0x3f800000`).
   - Serializer `FUN_006bf600` (`0x006BFA7B`) writes `[eax + 0x7c]` back to save files.
   - Exhaustive disassembly of `.text` and `.mod` confirms **zero** runtime reads:
     - Raw byte scan for `78 09 00 00` (`+0x978`) across `.text` and `.mod`: **0 matches**.
     - All four runtime functions that form `CAI + 0x8FC` (`0x006829B0`, `0x006860F0`, `0x00689210`, `0x006894F0`) plus `0x006853C0` and `0x00688CA0..0x0068AE00` have **0 non-stack reads of `+0x7C`**.
     - (The only two float instructions touching `+0x7c` in `0x00680000..0x006C5000` are `fsub dword ptr [ecx + 0x7c]` at `0x006A306D` and `0x006A318B`, which are unrelated Naval/Invasion AI code.)
   - Ongoing attack reinforcement is handled inside `0x006860F0` by `max_attack_odds` (Sites #5/#6), the dynamic `base_attack_odds`/`min_attack_odds` threshold (Site #8), and the second support-attack pass (`0x006886C8`).
   - **Decision:** Leave `reinforce_odds` untouched; do not add a weight key for it.

2. **`enemy_reinf_days` (`CFrontAIPrefs + 0x04` / `CAI + 0x900`) is live.**
   - Read in the Attack Planner `0x006860F0` (`0x0068671D..0x00686843`).
   - Scans enemy country armies (`[enemy + 0x4508]`) whose movement queue includes the target province and whose travel time (`FUN_005bc744`) satisfies `travel_hours < [prefs + 0x04] * 24` (`ai/default.ai` sets `enemy_reinf_days = 1`, i.e., 24 hours).
   - Qualifying moving enemy armies are appended to `target_fp + 0x48` and summed into `[target_fp + 0x18]`.
   - **Decision:** Keep `enemy_reinf_days` unchanged and dedupe against `fp + 0x48` by `CLandArmy*` pointer.

3. **All 13 direct `call 0x006AFAF0` (`DefStr`) sites exist.**
   - 11 in `.text` (4 in `0x006853C0`, 6 in `0x006860F0`, 1 in `0x00688E30`).
   - 2 in the Patch 46 `.mod` cave (`0x00DDCB3F`, `0x00DDD5D2`).

4. **Root cause of the live `3187` bug is real.**
   - Vanilla Loop 1 (`0x006853C0`), the narrow-salient shoulder check (`0x00685D6D`), and Patch 46 Loop 2 all populate `fp + 0x72` (attackers) live from `combat->att_side (+0x80)` (seeing off-province `support_attack`), but **none** populate `fp + 0x48` (defenders) from `combat->def_side (+0x84)`.
   - Under Patch 49 (`SupportDefenseInstantJoin` / `ReservesInstantJoin` + `StayInPlace`), off-province `mission = 5/6` defenders fight inside `combat->def_side` while remaining physically in adjacent provinces, creating an asymmetric defender blind spot.

### 1.2 Critical Flaws Found in the Prior Draft (Why a Full Rewrite Was Required)

| # | Flaw in Prior Draft | Verified Reality | Impact if Implemented as Drafted |
|---|---|---|---|
| **1** | **Ignored `mission = 0` (idle) pre-combat support-defense donors** | The AI almost never pre-assigns `mission = 5` before combat starts. On Hour 1 of battle, Patch 46 `ManageSupportDefense` dispatches `mission = 0` idle units from adjacent provinces, and Patch 49 instant-joins them. | Filtering potential neighbors strictly to `mission == 5 || mission == 6` leaves Attack Planning blind to the vast majority of frontline instant-join defense. |
| **2** | **Wrong `mission = 5` target rule** | In `CMission::Update` (`0x0050C590`), `case 5` (`support_defense`) **only** checks and joins its own mission target `[u + 0x268]`. Only `case 6` (`reserves`) uses `[u + 0x268]` as its home station and reacts to *any* adjacent land combat whose friendly battle bar (`FUN_004bebe0`) drops below `0.4`. | Dropping the `target == P` check for `mission = 5` wrongly counts support-defense units already committed to defending some other province `Q != P`. |
| **3** | **Broken Loop 2 (`ManageSupportDefense`) feedback loop** | Prior draft applied `NeighborOddsWeightBaseAttack = 0.50` to Loop 2 (both vanilla Sites #2/#3 and Patch 46 cave calls). | Counting uncommitted adjacent donors as if they were already defending `P` artificially lowers `init_odds` below `SupportDefenseStopOdds (0.50)`, tricking Patch 46 into **refusing to dispatch** the very units that were counted. |
| **4** | **Broken empty-province handling (`NeighborOddsPresence = 1` + unconditional potential)** | Under Patch 49 (Hook P49-1 and Hook P49-4B `Cave_P49_DefSideOrgCheck`), off-province `mission = 5/6` units **cannot** initiate combat in or hold an empty province (`0` local defenders). | Adding potential neighbor strength when `DefStr_base == 0` turns free empty tiles (`Odds = 1e6`) into "defended" tiles, paralyzing AI advances into undefended provinces and enabling spurious `MISSION_SUPPORT_ATTACK` passes. |
| **5** | **Over-filtered committed defenders & wrong active-combat potential defaults** | Units already inside `combat->def_side` are physically fighting right now regardless of mission/lock/garrison type. Also, Site #4 (`0x00685EF0`) is NOT generic "ManageCombat auto-retreat" — it is the narrow-salient (`[fp + 0x40] != 0`) adjacent-shoulder collapse check (`0x00685CA6..0x00685F76`). | Applying eligibility gates to committed units risks omitting real defenders; giving uncommitted neighbors `0.50` weight during Loop 1 (`withdraw_odds`) and Site #4 causes phantom confidence from neighbors that never joined. |
| **6** | **Fragile 13-site hooking, bypassed `local_30`, and incomplete cache key** | Hooking 13 call sites (including hardcoded Patch 46 `.mod` addresses `0x00DDCB3F` / `0x00DDD5D2`) breaks whenever Patch 46 is rebuilt. Adding neighbor strength *after* `FUN_006afaf0` returns bypasses its `local_30` flanking/encirclement multiplier (`[esp + 0x14]`). Worse, the prior cache key omitted `param_2` (`bApplyLowOrgCurve`, `[esp + 0x48]`) and `combat->def_side` count. | `FUN_005005b0` scales low-org units by up to **50x** depending on `param_2` (`0` vs `1`), so omitting `param_2` from the cache key corrupts strength values across call sites in the same hour. |
| **7** | **Stale patch slot & `.mod` memory collision** | Patch 51 (Stockpile Limit IC Floor) and Patch 52 (Persist AI Missions) are already implemented. Actual `.mod` occupancy is: Patch 50 `0x00DE0000..0x00DE8900` (`Data_P50_AirPrioCache`), Patch 11 Cave V `0x00DE8A00..0x00DE8B70`, Patch 51 `0x00DE8C00..0x00DE8DBA`, Patch 52 `0x00DE8DC0..0x00DE8F04`. | Treating `0x00DE0F16..0x00DE9000` as free would overwrite Patch 50's air priority cache, Patch 11, Patch 51, and Patch 52, crashing the executable. Only `252` bytes remain free at the tail (`0x00DE8F04..0x00DE9000`). |

---

## 2. Verified Engine Mechanics & `FUN_006afaf0` Internals

### 2.1 `FUN_006afaf0` (`DefStr`) Stack Layout & Hook Point

`FUN_006afaf0` (`__thiscall`, `ecx = CFrontProv* fp`, `ret 4`) takes one stack argument `param_2` (`bApplyLowOrgCurve`, passed at `[esp + 0x48]` inside the body):

- Computes `local_30` (`[esp + 0x14]`), the flanking/multi-direction/single-area multiplier derived from `fp + 0x72` (attackers) and `prov + 0x482`.
- Iterates `fp + 0x48` (defenders) at `0x006AFCCA..0x006AFD2D`:
  - Skips retreating units (`[unit + 0x17b] != 0`).
  - Checks HQ presence via `FUN_0051cb20(unit)` to set `hq_mult` (`[esp + 0x1c]`, either `1` or `[0x00DC15FC]`).
  - Accumulates `ebp` = `total_divs` (`unit->GetDivCount()` via `[unit + 0x22]->vtable[+4]`).
  - Accumulates `ebx` = `total_cap` (`FUN_0050a580(FUN_0051c480(unit))`).
  - Accumulates `local_34` (`[esp + 0x10]`) += `FUN_0051c3a0(unit, param_2, 1, fp->prov_id, 0)`.
- Note: `0x006AFCC8: je 0x6afd33` jumps directly to **`0x006AFD33`** when `fp + 0x48` is empty. Therefore, the hook **must** be placed at **`0x006AFD33`**, NOT `0x006AFD2F`, so that empty `+0x48` cases are still handled cleanly (e.g., for Layer 1 committed defenders in an empty-local combat, or returning `0.0` cleanly).
- Pristine 7 bytes at **`0x006AFD33`**:
  ```asm
  0x006AFD33: D9 44 24 10   fld dword ptr [esp + 0x10]   ; local_34
  0x006AFD37: 0F AF C3      imul eax, ebx                ; eax = hq_mult * total_cap
  ; Next instruction:
  0x006AFD3A: D8 4C 24 14   fmul dword ptr [esp + 0x14]  ; local_34 * local_30
  ```
- Stack layout at `0x006AFD33`:
  - `[esp + 0x10]` = `local_34` (`float` raw defender strength sum)
  - `[esp + 0x14]` = `local_30` (`float` flanking/area multiplier)
  - `[esp + 0x18]` = `CFrontProv* fp` (`[fp + 0x04]` = province ID, `[fp + 0x48]` = defender list head, `[fp + 0x50]` = defender list count)
  - `[esp + 0x1C]` = `hq_mult` (`int`, `1` or `[0x00DC15FC]`)
  - `[esp + 0x44]` = return address of caller inside `0x006853C0` / `0x006860F0` / `0x00688E30` / Patch 46 `.mod`
  - `[esp + 0x48]` = `param_2` (`int`, `0` or `1`, `bApplyLowOrgCurve`)
  - `ebp` = `total_divs` (`int`), `ebx` = `total_cap` (`int`), `eax` = `hq_mult` (`int`)
- Note: Retail overstacking at `0x006AFD4D` uses integer `idiv ebp` (`(total_divs - hq_mult * total_cap) / total_divs`), which evaluates to `0` unless `total_divs >= 2 * hq_mult * total_cap`. Keeping `ebp`, `ebx`, and `[esp + 0x1C]` updated for Layer 1 committed defenders stays faithful to retail behavior without altering that formula.

### 2.2 `FUN_0051c3a0` and `param_2` (`bApplyLowOrgCurve`)

`FUN_0051c3a0(unit, param_2, bDefense=1, prov_id, bRiver=0)` iterates the army's division list (`[unit + 0x26]`) calling `CDivision::vtable[+0x2c]` (`FUN_005005b0(bIsAttack=0, param_2, prov_id, 0)`), then applies leader skill and country modifier (`FUN_0076bbb0(owner, 5)`).

When `param_2 != 0`, `FUN_005005b0` multiplies low-organization divisions by a steep step curve (`0.02` at `<5`, `0.04` at `<10`, `0.08` at `<15`, `0.1429` at `<20`, `0.2222` at `<25`, `0.50` at `<30`, `0.6667` at `<35`, `0.0` at `<= misc`). Because `param_2 = 0` vs `1` can differ by up to **50x**, any helper cache **must** key on `param_2`.

### 2.3 `CMission::Update` (`0x0050C590`): Mission 5 vs Mission 6

- **Case 5 (`support_defense`):** Only evaluates and joins active land combat at its own mission target `[unit + 0x268]`. (Note: under Patch 49, live `combat->def_side` units can still show up from any province, e.g., when redirected; Layer 1 sees them unconditionally.)
- **Case 6 (`reserves`):** Treats `[unit + 0x268]` as its station/home province and scans **all** passable adjacent land provinces for any active land combat involving itself/allies whose side progress bar (`FUN_004bebe0`) is `< 0.4`. This explains why live unit `0x4297a8b0` (mission 6, target `7114`) joined combat in adjacent province `3187`.

### 2.4 `MoveUnitsToFront` (`0x006829B0`) Friendly `mission = 5` Accounting Quirk

In `0x006829B0` lines 287–322, when tallying friendly armies for province `B`:
- If a friendly army in `B` is **not idle** (`vtable[+0x08]() == 0`) and has `mission == 0` or `mission == 5`, retail credits that army to its movement destination `A`'s `fp + 0x48` / `fp + 0x0c` and omits it from `B`'s `fp + 0x48` / `fp + 0x0c`.
- Under Patch 49, a stationary `mission = 5` unit physically stays in `B` while retaining a movement queue toward `A`. If `B` itself is attacked, `DefStr(B)` misses that unit unless Layer 1 (`combat->def_side`) is active — which heals `DefStr(B)` automatically during combat. The separate Loop B `+0x0c` distribution count quirk is noted as out of scope in Section 6.

### 2.5 Complete Table of All 13 `FUN_006afaf0` Call Sites

| # | Call Site | `ret_addr` (`[esp+0x44]`) | `param_2` | Purpose | Caller Category |
|---|---|---|---|---|---|
| 1 | `0x00685697` | `0x0068569C` | `0` (`ebx`) | Loop 1 withdraw check (`withdraw_odds`) | Active-Combat |
| 2 | `0x00685AC4` | `0x00685AC9` | `0` (`ebx`) | Vanilla Loop 2 SD initial (`base_attack_odds`) | Loop 2 (Committed only) |
| 3 | `0x00685BE4` | `0x00685BE9` | `0` | Vanilla Loop 2 SD recheck (`base_attack_odds`) | Loop 2 (Committed only) |
| 4 | `0x00685EF0` | `0x00685EF5` | `1` | Narrow-salient (`fp+0x40`) adjacent shoulder collapse check (`1.5`) | Active-Combat |
| 5 | `0x00686F64` | `0x00686F69` | `0` | Attack Planner force sizing (`max_attack_odds`) | Attack Planner |
| 6 | `0x0068790F` | `0x00687914` | `0` | Attack Planner target check (`max_attack_odds`) | Attack Planner |
| 7 | `0x00687ED1` | `0x00687ED6` | `0` | Attack Planner overwhelming flag (`3.0` -> `fp+0x82`) | Attack Planner |
| 8 | `0x00687FC3` | `0x00687FC8` | `0` (`ebx`) | Attack Planner go/no-go (dynamic threshold `[ebp-0x64]`) | Attack Planner |
| 9 | `0x006874C9` | `0x006874CE` | `1` | Reserve-guard bypass zero check (`fp+0x8C` / `[ebp-0x3D]`) | Presence (Committed only) |
| 10 | `0x006886EA` | `0x006886EF` | `0` (`edi`) | Second `support_attack` pass zero check (`> 0.0`) | Presence (Committed only) |
| 11 | `0x00688F20` | `0x00688F25` | `0` | `0x00688E30` org threshold (`0.66` vs `0.20`) | Presence (Committed only) |
| 12 | `0x00DDCB3F` | `0x00DDCB44` | `0` | Patch 46 Loop 2 SD initial (`SupportDefenseStopOdds`) | Loop 2 (`.mod`, Committed only) |
| 13 | `0x00DDD5D2` | `0x00DDD5D7` | `0` | Patch 46 Loop 2 SD recheck (`SupportDefenseStopOdds`) | Loop 2 (`.mod`, Committed only) |

Note: At site #1 (`0x00685697`), verify `ebx == 0` at runtime; at site #8 (`0x00687FC3`), `0x00687FB7` explicitly executes `xor ebx, ebx`. Regardless, the hook reads live `[esp + 0x48]` dynamically.

---

## 3. Redesigned Architecture (Single-Hook Two-Layer Model)

### 3.1 Single Hook Inside `FUN_006afaf0` at `0x006AFD33`

Replace the 7 pristine bytes at **`0x006AFD33`** (`D9 44 24 10 0F AF C3`) with:
```asm
jmp Cave_P53_DefStr
nop
nop
```
The cave preserves all required callee-saved registers, x87 FPU state, and returns to **`0x006AFD3A`** (`fmul dword ptr [esp + 0x14]`) with:
- `ST(0)` = `local_34_eff` (`DefStr_base + committed_weighted + potential_weighted`)
- `eax` = `hq_mult * total_cap` (including Layer 1 committed defenders)
- `ebp` = `total_divs` (including Layer 1 committed defenders)

Why this is strictly superior to 13 call-site hooks:
1. **Zero coupling to Patch 46 layout:** Automatically covers `0x00DDCB3F` and `0x00DDD5D2` (and any future Patch 46 rebuild) without hardcoding `.mod` call addresses.
2. **Applies `local_30` consistently:** Neighbor defenders properly receive the same flanking/encirclement/area modifier (`[esp + 0x14]`) as local defenders.
3. **One hook, one audit surface:** Eliminates 13 separate FPU/stack-balance stubs and reduces binary footprint dramatically.

Caller classification inside `Cave_P53_DefStr` checks `[esp + 0x44]` (`ret_addr`):

| Category | Matching `ret_addr` values | Committed Layer 1 | Potential Layer 2 (`site_potential_scale`) |
|---|---|---|---|
| **Attack Planner (Sizing)** | `0x00686F69`, `0x00687914` | Yes (`NeighborOddsCommittedWeight`) | **`1.0`** (only if `local_34 > 0`) |
| **Attack Planner (Go/No-Go)** | `0x00687ED6`, `0x00687FC8` | Yes (`NeighborOddsCommittedWeight`) | **`NeighborOddsGoNoGoScale`** (only if `local_34 > 0`) |
| **Loop 1 Withdraw (#1)** | `0x0068569C` | Yes (`NeighborOddsWithdrawCommittedWeight`) | **`NeighborOddsActiveCombatPotentialScale`** (default `0.00`) |
| **Shoulder Auto-Retreat (#4)** | `0x00685EF5` | Yes (`NeighborOddsCommittedWeight`) | **`NeighborOddsActiveCombatPotentialScale`** (default `0.00`) |
| **Loop 2 (`ManageSupportDefense`)** | `0x00685AC9`, `0x00685BE9`, or any `.mod` caller (`ret_addr >= 0x00DC9000`) | Yes (`NeighborOddsCommittedWeight`) | **`0.0`** (unconditional — prevents self-suppression) |
| **Presence & Unknown** | `0x006874CE`, `0x006886EF`, `0x00688F25`, anything else | Yes (`NeighborOddsCommittedWeight`) | **`0.0`** (respects empty-province invariant) |

### 3.2 Layer 1 — Committed Off-Province Defenders (`combat->def_side`)

Active when `EnableNeighborDefenseOdds != 0` and any of the four Patch 49 switches (`SupportDefenseInstantJoin`, `ReservesInstantJoin`, `SupportDefenseStayInPlace`, `ReservesStayInPlace`) is non-zero.

1. Look up target province `P = FUN_004e9370([fp + 0x04])`. If null, skip.
2. Iterate active combats in `[P + 0x1aa]` (list head at `+0x04`):
   - Require land combat (`[combat + 0x74] == 1`) and battle province ID equal to `[fp + 0x04]` (`[[combat + 0x78] + 0x12] == [fp + 0x04]`).
3. Enumerate defender side `[combat + 0x84]` (`vtable[+0x0C]()` -> list head at `+0x04`):
   - **Minimal reality-based filters ONLY** (unit is already fighting):
     - Land unit (`vtable[+0x28]() != 0`).
     - Not retreating (`[unit + 0x17b] == 0`).
     - Not already present in `fp + 0x48` (dedupe by `CLandArmy*` pointer).
     - Dedupe across multiple combats in `P` (e.g., small stack-local visited array).
   - **Do NOT** filter by mission, lock flag, or Garrison type — if a unit is physically on `combat->def_side`, it is defending right now.
4. For each unique committed unit:
   - Score with `FUN_0051c3a0(unit, param_2, 1, [fp + 0x04], 0)` (exact same `param_2`!).
   - Accumulate `committed_raw`.
   - Update `committed_divs` (`GetDivCount()`), `committed_cap` (`FUN_0050a580(FUN_0051c480(unit))`), and `committed_hq` (`FUN_0051cb20(unit)`).
5. Multiply `committed_raw` by `NeighborOddsCommittedWeight` (default `1.00`), add to `local_34`, and add `committed_divs` / `committed_cap` / `committed_hq` to `ebp` / `ebx` / `[esp + 0x1c]`.

### 3.3 Layer 2 — Pre-Combat Potential Instant-Join Forecast (3 Pools)

Skipped completely if `site_potential_scale == 0.0` or if both `SupportDefenseInstantJoin == 0` and `ReservesInstantJoin == 0`.

**Empty-Province Invariant:**
- If `local_34_after_layer1 <= 0.0f` (no local defender in `+0x48` and no committed defender in `combat->def_side`), **return `potential = 0.0f` immediately**.
- Empty provinces keep `Odds = 1e6`, presence checks stay consistent, and AI continues walking into undefended tiles unopposed.

**Neighbor & Side Rules:**
1. Determine defender side from `P->controller` (`[P + 0x3d8]`). If null, skip Layer 2.
   - **Safety:** Do **not** dereference `[P->controller + 0x120]` (`CAI*`), keeping the helper crash-safe for human defenders and `REB` (`0x157`).
2. Iterate `P`'s adjacent records (`[P + 0x290]` count, `[P + 0x298]` 12-byte records):
   - Skip border type `4` (impassable).
   - Skip sea/ocean (`[N + 0x254] >= 8`).
   - Skip null controller or controller not cooperative with `P->controller` (`FUN_0044a690(P->ctrl, N->ctrl->tag)`).
3. Classify neighbor province `N` as **frontline** or **rear**:
   - `is_front_N = 1` if any passable adjacent land province of `N` has a non-null controller at war with `P->controller` (`FUN_0044b280`).
   - Otherwise `is_front_N = 0`.
4. Scan each unit `U` in `[N + 0x1c2]` (province unit list):
   - **Common gates:**
     - Land unit (`vtable[+0x28]() != 0`), alive/valid, non-retreating (`[U + 0x17b] == 0`).
     - Owner cooperates with `P->controller` (`FUN_0044a690`).
     - Not already in `fp + 0x48` (dedupes `enemy_reinf_days` moving units and Patch 46 dispatched units).
     - Not already counted in Layer 1 (`combat->def_side`).
     - If `NeighborOddsIncludeBusy == 0` (default): skip if `U` is in any active combat (`[U + 0x11c]` count > 0).
   - **Lock, Garrison & Mobility gates:**
     - Reject if any division in `U` (`[U + 0x26]`) has `CDivision + 0x157 != 0` (locked) or `CDivision + 0x134 == 9` (Garrison). Militia (`11`) and `CGarrisonAI`-tagged mobile divisions remain eligible.
     - For Pools 2 and 3 (and recommended for Pool 1): reject if `FUN_0051a2f0(U) <= 0.1f` (immobile, matching Patch 46).
   - **Mutually exclusive 3-pool classification:**
     - **Pool 1 — Active `support_defense` targeting `P`:**
       - Requires `SupportDefenseInstantJoin != 0`, `[U + 0x264] == 5`, AND `[U + 0x268] == P->prov_id`.
       - Add `FUN_0051c3a0(U, param_2, 1, P->prov_id, 0)` to `pot_m5_raw`.
     - **Pool 2 — Standing `reserves` (`mission = 6`):**
       - Requires `ReservesInstantJoin != 0` and `[U + 0x264] == 6` (any `[U + 0x268]` home target, matching `CMission::Update` case 6).
       - Add `FUN_0051c3a0(U, param_2, 1, P->prov_id, 0)` to `pot_m6_raw`.
     - **Pool 3 — Idle mobile donor (`mission = 0`):**
       - Requires `SupportDefenseInstantJoin != 0`, `[U + 0x264] == 0`, idle (`[U + 0x22e]->vtable[+0x08]() != 0`), `attack_delay ([U + 0x176]) == 0`, and unit average org ratio >= Patch 46's `SupportDefenseMinOrgRatio` (`0x00DDA154`).
       - Accumulate per-province `idle_divs_N += U->GetDivCount()` and `idle_str_N += FUN_0051c3a0(U, param_2, 1, P->prov_id, 0)`.
5. **Donor Retention Guardrail for Pool 3 (per province `N`):**
   - Read Patch 46's live retention floors directly:
     - `min_keep = is_front_N ? [SupportDefenseMinDonorDivs @ 0x00DDA148] : [SupportDefenseMinRearDonorDivs @ 0x00DDA14C]`
   - If `idle_divs_N <= min_keep`: Pool 3 contribution from `N` is **`0.0`** (so a lone 1-div frontline neighbor cannot leave its tile empty).
   - Else: `avail_frac = (float)(idle_divs_N - min_keep) / (float)idle_divs_N`.
     - If `is_front_N`: `pot_idle_front_raw += idle_str_N * avail_frac`.
     - Else: `pot_idle_rear_raw += idle_str_N * avail_frac`.

### 3.4 Combined Formula

```text
potential_weighted = NeighborOddsWeightSupportDef * pot_m5_raw
                   + NeighborOddsWeightReserves   * pot_m6_raw
                   + NeighborOddsWeightIdleFront  * pot_idle_front_raw
                   + NeighborOddsWeightIdleRear   * pot_idle_rear_raw

local_34_eff = local_34_base
             + NeighborOddsCommittedWeight * committed_raw
             + site_potential_scale        * potential_weighted
```

Then execution resumes at `0x006AFD3A`, multiplying `local_34_eff` by `local_30` (native flanking/area modifier) and running the native overstacking block.

Note: `DefStr_eff` applies equally to attacker-perspective planning (enemy neighbor defense) and defender-perspective checks (friendly neighbor defense), because `FUN_006afaf0` is shared by both.

---

## 4. Configuration Keys (`[FrontAI]` in `db/mod_settings.ini`)

Add all 11 keys under `[FrontAI]`. Existing Patch 49 switches remain in `[Engine]`.

| Key | Type | Default | Clamp / Range | Purpose |
|---|---|---|---|---|
| `EnableNeighborDefenseOdds` | int `0/1` | `1` | `0/1` | Master switch for Patch 53 |
| `NeighborOddsCommittedWeight` | float | `1.00` | `[0.0, 5.0]` | Weight for Layer 1 off-province units already fighting on `combat->def_side` (Loop 2, Attack Planner, Site #4) |
| `NeighborOddsWithdrawCommittedWeight` | float | `0.75` | `[0.0, 5.0]` | Weight for Layer 1 committed defenders at Loop 1 `withdraw_odds` (Site #1 — keeps close attritional fights going while still aborting lopsided traps like `3187`) |
| `NeighborOddsWeightSupportDef` | float | `0.50` | `[0.0, 5.0]` | Pool 1: adjacent `mission = 5` units specifically targeting `P` |
| `NeighborOddsWeightReserves` | float | `0.25` | `[0.0, 5.0]` | Pool 2: adjacent `mission = 6` reserves (any home target) |
| `NeighborOddsWeightIdleFront` | float | `0.15` | `[0.0, 5.0]` | Pool 3 (frontline `N`): surplus idle `mission = 0` mobile divs above `SupportDefenseMinDonorDivs` |
| `NeighborOddsWeightIdleRear` | float | `0.25` | `[0.0, 5.0]` | Pool 3 (rear `N`): surplus idle `mission = 0` mobile divs above `SupportDefenseMinRearDonorDivs` |
| `NeighborOddsGoNoGoScale` | float | `0.50` | `[0.0, 5.0]` | Multiplier on `potential_weighted` at Attack Planner go/no-go Sites #7/#8 (force-sizing Sites #5/#6 always use `1.00`) |
| `NeighborOddsActiveCombatPotentialScale` | float | `0.00` | `[0.0, 5.0]` | Multiplier on `potential_weighted` for active-combat sites #1 (`withdraw_odds`) and #4 (shoulder collapse `1.5`) |
| `NeighborOddsIncludeBusy` | int `0/1` | `0` | `0/1` | `0` = exclude potential neighbors currently in another active combat; `1` = include them |
| `NeighborOddsDebugLog` | int `0/1` | `0` | `0/1` | Optional per-call diagnostic CSV log (`neighbor_odds_debug.log`) |

**Loader rules:**
- Parse floats using the Patch 46 pattern (`GetPrivateProfileStringA` via `[0x00DCAAEC]` + `0x00DCAF49`), not integer INI parsing.
- Invalid or `NaN` values fall back to the defaults above; clamp floats to `[0.0, 5.0]`.
- Parse `0/1` flags as nonzero = `1`, `0` = `0`.
- Do not read or modify `enemy_reinf_days` or `reinforce_odds`.

**Default rationale (preserving pre-Patch-49 aggressiveness & attritional combat):**
- Committed units (`1.00`) are already dealing real combat damage; Loop 1 withdraw uses `0.75` so close/attritional fights (fort grinding, pinning neighbor `B` to drop its dug-in/org, favorable combat events/weather shifts, asymmetric reorg) are not aborted prematurely while lopsided traps like `3187` (1 vs 19) still withdraw.
- Lighter Layer 2 defaults (`SupportDef=0.50`, `Reserves=0.25`, `IdleFront=0.15`, `IdleRear=0.25`) plus `GoNoGoScale=0.50` keep initial attack tempo near existing `.ai` calibration while letting force-sizing Sites #5/#6 commit more troops against instant-join support.
- Active-combat potential scale (`0.00`) avoids phantom confidence in ongoing fights — once battle begins, Patch 46 dispatches reinforcements on Hour 1 and Layer 1 counts them immediately.

---

## 5. Memory Layout, Loader Chain & Caching

### 5.1 Patch Number & Loader Chain

- **Patch Number:** **Patch 53** (Patch 51 = Stockpile Limit IC Floor, Patch 52 = Persist AI Missions on Reload).
- Chain `Loader_P53` from `Loader_P52` tail jump at **`0x00DE8E14`** (verified pristine bytes: `e9 d7 28 fe ff` -> `jmp 0x00DCB6F0`).

### 5.2 Audited `.mod` Section Occupancy (`0x00DC9000..0x00DE9000`)

| Range | Owner / Status | Size |
|---|---|---|
| `0x00DD3ECF..0x00DD4640` | Unused zero gap | `1,905` B (`0x771`) |
| `0x00DDD6AE..0x00DDE000` | Unused zero gap (after Patch 46 code end `0x00DDD6AF`) | `2,386` B (`0x952`) |
| `0x00DDE690..0x00DDEC00` | Unused zero gap (Patch 49 strings end -> Patch 49 code) | `1,392` B (`0x570`) |
| `0x00DE0000..0x00DE8900` | **OCCUPIED — Patch 50** (code, config, `Data_P50_AirPrioCache`) | `35,072` B |
| `0x00DE8A00..0x00DE8B70` | **OCCUPIED — Patch 11 Cave V** | `368` B |
| `0x00DE8C00..0x00DE8DBA` | **OCCUPIED — Patch 51** (Stockpile Limit IC Floor) | `442` B |
| `0x00DE8DC0..0x00DE8F04` | **OCCUPIED — Patch 52** (Persist AI Missions on Reload) | `324` B |
| `0x00DE8F04..0x00DE9000` | Unused tail | `252` B |

*(Note: Patch 49 scratch at `0x00DE4000` already overlaps Patch 50's `Data_P50_AirPrioCache` — pre-existing issue documented in Patch 46ext; do not touch `0x00DE0000..0x00DE8900`.)*

### 5.3 Approved Allocation — Option B (Extend `.mod` 128 KB -> 192 KB)

- Extend `.mod` (last PE section) by +64 KB:
  - `SizeOfImage` @ fo `0x00000150`: `0x009E9000` -> `0x009F9000`
  - `.mod VirtualSize` @ fo `0x000002A0`: `0x00020000` -> `0x00030000`
  - `.mod SizeOfRawData` @ fo `0x000002A8`: `0x00020000` -> `0x00030000`
  - File length padded to `0x004B4000` (`0x00484000 + 0x30000`)
- Patch 53 layout inside new space (`0x00DE9000..0x00DEBFFF`):
  - `DATA_VA` = `0x00DE9000` (config DWORDs/floats + constants + debug header flag)
  - `STR_VA` = `0x00DE9100` (INI section/keys + debug log strings)
  - `CODE_VA` = `0x00DE9400` (fixed 5-byte jump table: `Loader_P53_ReadConfig`, `Cave_P53_DefStr`, `Cave_P53_MoveStayA`, `Cave_P53_MoveStayB` + worker helpers)
  - `CACHE_VA` = `0x00DEA800` (static 16 entries x 64 bytes = `1,024` B)
  - `DEDUP_VA` = `0x00DEAC00` (static 256 x 4 bytes = `1,024` B committed pointer dedup buffer)

### 5.4 Static 16-Entry Direct-Mapped Cache (`0x00DEA800`)

- Index: `prov_id & 15` (16 entries x 64 bytes = `1,024` bytes, zero heap allocation).
- **Entry layout:**
  - `+0x00` `date_dw` (`dword [0x00893530 + 0x14]`), `+0x04` `date_yr` (`word [0x00893530 + 0x18]`)
  - `+0x08` `CFrontProv* fp`, `+0x0C` `prov_id`, `+0x10` `fp_def_count ([fp+0x50])`, `+0x14` `param_2`, `+0x18` `combat_def_count`, `+0x1C` `valid`
  - `+0x20` `committed_raw`, `+0x24` `committed_divs`, `+0x28` `committed_cap`, `+0x2C` `committed_hq`
  - `+0x30` `pot_m5_raw`, `+0x34` `pot_m6_raw`, `+0x38` `pot_idle_front_raw`, `+0x3C` `pot_idle_rear_raw`
- Read-only helper: no movement orders, no mission changes, no recursion into `FUN_006afaf0`.

---

## 6. Included `MoveUnitsToFront` Fix & Out-of-Scope Items

1. **Included in Patch 53 — `MoveUnitsToFront` (`0x006829B0`) stationary `mission = 5` accounting fix:**
   - `Hook_P53_MoveStayA` @ `0x00682DEF` (9B `83 f8 05 0f 85 b6 00 00 00`): when `SupportDefenseStayInPlace != 0`, do NOT move non-idle `mission = 5` units from origin `B`'s `+0x48`/`+0x0c` into destination `A`.
   - `Hook_P53_MoveStayB` @ `0x00683051` (9B `83 bf 64 02 00 00 04 75 0e`): when `SupportDefenseStayInPlace != 0` / `ReservesStayInPlace != 0`, include `mission = 5` / `mission = 6` in origin `B`'s `stationary_divs` (`+0x10`), matching `mission = 4` (`support_attack`).
2. **STEM (`Patch 18`):** `NeckCollapsingOrgThreshold` already checks `combat->def_side`; STEM static `FrStr` calculation is unaffected and out of scope unless false evacuations are observed after Patch 53.
3. **`CInvasionAI` (`Patch 30`):** Already counts beach-adjacent enemy divisions at full `1.0` weight; unaffected.
4. **Patch 49 / Patch 50 `.mod` overlap:** Pre-existing conflict (`0x00DE4000` vs `Data_P50_AirPrioCache`); Option B enables relocating Patch 49 scratch cleanly in a separate follow-up.

---

## 7. Staged Implementation & TDD Verification Plan

### Stage 0 — Pre-Assembly Runtime Verification (Read-Only)
1. Confirm `CProvince + 0x1aa` combat list layout and `CLandCombatSide` (`+0x84`) list enumeration on live `3187` combat.
2. Confirm `CLandArmy + 0x11c` combat count (`vtable[+4]`) and `CDivision` org/speed helpers (`FUN_004fd510`, `FUN_0051a2f0`) are safe to call inside `FUN_006afaf0` with no side effects.
3. Confirm `ebx` at Site #1 (`0x00685697`) and verify chosen `.mod` allocation (Option A vs Option B).

### Stage 1 — Generator, Patcher & Config
1. Create `scw_tuning/scripts/gen_patch53.py` using Keystone + Capstone:
   - Single hook at `0x006AFD33` (7B signature check: `d9 44 24 10 0f af c3`).
   - Chain `Loader_P53` from `0x00DE8E14` (5B signature check: `e9 d7 28 fe ff`).
   - Verify no misaligned targets or overlaps with Patch 46 / 49 / 50 / 51 / 52.
2. Programmatically update both `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat`.
3. Add `[FrontAI]` keys from Section 4 to `db/mod_settings.ini`.
4. Close any running `Darkest Hour.exe`, apply, and verify identical SHA256.

### Stage 2 — Verification Matrix
1. **Live `3187` repro (Layer 1 committed-only):** With all potential weights at `0.0`, confirm the 5 off-province SPA units (18 divisions) are counted once each, total matches the 19 divisions on `combat->def_side`, and SPR withdraws under `withdraw_odds = 1.1`.
2. **Empty-province invariant:** Target `P` with `0` local/committed defenders and `10` adjacent enemy divisions must still yield `DefStr = 0`, `Odds = 1e6`, and normal unopposed advance.
3. **Thin 1-div frontline test:** Adjacent frontline `N` with `1` idle division (`<= SupportDefenseMinDonorDivs`) must contribute `0.0` to Pool 3 (no AI paralysis on thin fronts).
4. **Stacked neighbor & rear reserve test:** Adjacent `N1` with `6` idle divisions + `N2` with `4` `mission = 6` reserves must raise `DefStr_eff` in Attack Planner (`CFrontAI + 0x11E == 0`), sizing up or cancelling suicidal attacks. Pinning `N1` in combat drops `N1` out of Pool 3 when `NeighborOddsIncludeBusy = 0` and restores it when `= 1`.
5. **Wrong-target `mission = 5` test:** Neighbor unit with `mission = 5, target = Q != P` must contribute `0.0` to Pool 1 for `P`; `mission = 5, target = P` must contribute at `NeighborOddsWeightSupportDef`.
6. **Loop 2 non-suppression test:** Verify both vanilla Loop 2 (`0x00685AC9`, `0x00685BE9`) and Patch 46 Loop 2 (`ret_addr >= 0x00DC9000`) count committed defenders at `1.0` and uncommitted potential at `0.0`, so Patch 46 dispatches reinforcements normally.
7. **`param_2` (`0` vs `1`) cache isolation test:** Low-org defenders evaluated at both `param_2 = 0` and `param_2 = 1` sites in the same hour must produce distinct, accurate strengths without cache aliasing.
8. **Switch & regression matrix:**
   - `EnableNeighborDefenseOdds = 0` -> exact Patch 52 behavior.
   - Both Patch 49 instant-join switches `0` -> zero potential contribution.
   - `enemy_reinf_days` dedupe (moving adjacent enemy already in `fp + 0x48` counted once).
   - Allied neighbors counted; neutral neighbors ignored; Garrison (`+0x134 == 9`) and locked (`+0x157`) excluded from Layer 2; Militia (`11`) and `CGarrisonAI`-tagged mobile divisions remain eligible.
   - `reinforce_odds` untouched; save/reload intact; Barbarossa/China soak performance acceptable.

9. **SCW benchmark calibration:** Run a 3-run full-war SCW batch (`scw_runner.py`, `Jul 1936 -> Sep 1939`) and compare directly against `iter_19_p49_scw_tweaks_r1..r5` (`5/5` SPA wins `Dec 1938 - Aug 1939`, mean score `95.20/100`, flips `34.11/yr`, ping-pong `9.42/yr`). Verify SPA finishes on time, check attack tempo and attritional progress, and tune weights if aggressiveness dropped significantly.

---

## 8. Approved Decisions

1. **`.mod` allocation — Approved: Option B** (extend `.mod` from 128 KB to 192 KB, `0x00DC9000..0x00DF9000`).
2. **Default pool weights — Approved starting values:** `Committed = 1.00`, `WithdrawCommitted = 0.75`, `SupportDef = 0.50`, `Reserves = 0.25`, `IdleFront = 0.15`, `IdleRear = 0.25`, `GoNoGoScale = 0.50`, `ActiveCombatPotentialScale = 0.00`, `IncludeBusy = 0`, `DebugLog = 0` — subject to SCW benchmark calibration.
3. **`MoveUnitsToFront` friendly `mission = 5` accounting fix — Approved & included** in Patch 53 (`Hook_P53_MoveStayA` + `Hook_P53_MoveStayB`).
4. **`reinforce_odds` — Approved:** leave untouched (verified dead in retail v1.05.2).

---

## 9. Files Expected to Change Later (Not Changed in This Plan)

- `scw_tuning/scripts/gen_patch53.py` (new generator)
- `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat` (Patch 53 chunks, updated hashes)
- `db/mod_settings.ini` (`[FrontAI]` Patch 53 keys)
- `docs/plans/README.md` (catalog entry once implemented)

---

## 10. Implementation & Verification Summary (2026-12-25)

### 10.1 Deployed Artifacts & Binary Hashes
- **Generator:** `scw_tuning/scripts/gen_patch53.py` (`910` insns, `2,881` bytes @ `0x00DE9400..0x00DE9F41`, `bad_targets = 0`).
- **PE Expansion (Option B):** `.mod` extended `128 KB -> 192 KB` (`0x00020000 -> 0x00030000`, `SizeOfImage 0x009F9000`, file length `0x004B4000`).
- **Hooks:** `Hook_P53_LoaderChain` @ `0x00DE8E14`, `Hook_P53_DefStr` @ `0x006AFD33`, `Hook_P53_MoveStayA` @ `0x00682DEF`, `Hook_P53_MoveStayB` @ `0x00683051`.
- **Live binaries (`Darkest Hour.exe` == `Darkest Hour_modified.exe`):** size `0x4B4000`, `SHA256 = 33A63E706A5AED79D1CABEC64731D9228B5B1CA07C16C5323CB7EFBE07707322`.
- **Patchers (`tools/patch_darkest_hour.bat` == root `patch_darkest_hour.bat`):** `SHA256 = A21BD2D26850372E366191972F0BDFF729403CA2B853348F24AF46FD25479D1A`, `-Verify` exit `0`.

### 10.2 Functional & Patch 49 Regression Verification
- Diagnostic `neighbor_odds_debug.log` (36,481 rows, `69.0%` cache hit rate; log disabled and deleted after verification): verified all 6 caller categories including Patch 46 `.mod` calls (`0x00DDCB44`/`0x00DDD5D7`, `pot_s = 0.00`), live committed tracking on prov `3201`, `+0x48` dedupe, and `0` empty-province violations.
- Patch 49 regression suite (0 crashes): `test_p49_sd_instant_stay`, `test_p49_defeat_no_retreat`, `test_p49_multicombat_b_defeated`, `test_p49_frontai_deadband` all **PASSED**; in `test_p49_res_instant_stay`, unit `cc00` instant-joined, stayed in `347`, and kept `mission = 6` for 7.5 days until `3201` fell.

### 10.3 SCW Benchmark Calibration (`Jul 1936 -> Sep 1939`, 0 crashes / 0 `savedebug.txt` errors)

| Group | Runs | SPA Wins | End Dates | Score (all / non-May-Days) | SCW Combats/mo | SPA / SPR `att+sa`/mo | ProvFlips/yr | PingPong/yr | Transit% | EmptyFront% | DigIn | Relocs/DivYr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `iter_19_p49_scw_tweaks` (pre-P53) | 5 | 5/5 | `1938_12`–`1939_08` | `95.20` / `95.20` | `1.54` | `7.67` / `4.91` (`12.58`) | `34.11` | `9.42` | `12.51%` | `4.17%` | `13.85` | `4.03` |
| **`iter_20_p53_default + confirm` (FINAL)** | **5** | **5/5** | **`1939_01`–`1939_08`** (`1938_01*`) | `88.95` / **`95.19`** | **`1.19`** | `6.41` / `2.22` (`8.63`) | **`26.12`** | **`2.92`** (`-69%`) | **`9.97%`** (`-20%`) | **`2.48%`** (`-41%`) | **`16.74`** (`+21%`) | **`3.14`** (`-22%`) |
| `iter_21_p53_tuned` (rejected) | 3 | 2/3 | `1939_04`, `1939_07`, `ONGOING` | `86.98` / `86.98` | `1.06` | `6.55` / `2.32` (`8.87`) | `23.10` | `4.20` | `9.85%` | `3.08%` | `15.00` | `3.41` |

`*` `iter_20_p53_default_r2` annexed SPR on `1937-12-24` (`1938_01`, `1.47` combats/mo) after the rare `1937-04-26` May Days AI choice detached Catalonia with white peace (leaving neutral Catalonia's provinces untouched through `1939_09`).

**Final calibrated defaults retained (`iter_20`):**
`EnableNeighborDefenseOdds=1`, `NeighborOddsCommittedWeight=1.00`, `NeighborOddsWithdrawCommittedWeight=0.75`, `NeighborOddsWeightSupportDef=0.50`, `NeighborOddsWeightReserves=0.25`, `NeighborOddsWeightIdleFront=0.15`, `NeighborOddsWeightIdleRear=0.25`, `NeighborOddsGoNoGoScale=0.50`, `NeighborOddsActiveCombatPotentialScale=0.00`, `NeighborOddsIncludeBusy=0`, `NeighborOddsDebugLog=0`.

*(Post-Patch-54/55 calibration note in `db/mod_settings.ini`: raised `NeighborOddsWeightSupportDef = 1.00` and `NeighborOddsGoNoGoScale = 0.65` to reduce `0–1h` instant-cancel aborts from `48–52%` in `iter_23` down to `20.6–23.2%` in `iter_24`/`iter_25`.)*

Why `iter_20` beat `iter_21` (`WithdrawComm=0.55, GoNoGo=0.20, IdleF=0.10, IdleR=0.20`):
- Higher SPA win rate (`5/5` vs `2/3`), higher non-May-Days score (`95.19` vs `86.98`, matching pre-P53 `95.20`), and higher active-war combat rate (`1.19` vs `1.06`/mo).
- Substantially better frontline stability vs `iter_21` (`PingPong/yr 2.92` vs `4.20`, `EmptyFront% 2.48%` vs `3.08%`, `DigIn 16.74` vs `15.00`, `Relocs 3.14` vs `3.41`) and massive improvement over pre-P53 `iter_19`.
- Avoided `iter_21`'s higher Nationalist manpower attrition (`1938_12` SPA MP mean `316` in non-May-Days `iter_20` vs `197` in `iter_21`).
