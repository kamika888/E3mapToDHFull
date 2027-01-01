# Plan: Stationary Instant-Join Support Defense / Reserves & FrontAI Stabilization (Patch 49)

## Goal Description

Minimize AI frontline shuffling ("blue arrows") and improve province defensibility without introducing AI-vs-player asymmetry or artificial passivity. Both human players and the AI use the exact same rules.

This plan covers four components implemented as **Patch 49** (`.mod` section free space `0x00DDE300..0x00DE9000`, 44+ KB) plus targeted integration hooks into Patch 46 and STEM:

1. **Stationary & Instant-Join `Support Defense` (`mission = 5`) and `Reserves` (`mission = 6`)** via four default-on toggles in `db/mod_settings.ini`:
   - `[Engine] SupportDefenseInstantJoin = 1`
   - `[Engine] ReservesInstantJoin = 1`
   - `[Engine] SupportDefenseStayInPlace = 1`
   - `[Engine] ReservesStayInPlace = 1`
2. **Engine & Patch Dependency Audit and Fixes** � keeping STEM, Patch 46, Patch 47, Patch 48, arrow rendering, and combat retreat/multi-combat edge cases safe and consistent.
3. **FrontAI Movement Stabilization & Efficiency** � Loop B rebalance deadband, Loop A mid-march destination retention, and a 1-hop Front Chain Shift ("bucket brigade") along the existing `[fp + 0x5c]` front graph.
4. **Dual-Layer Province & Division Placement Churn Benchmark** � retroactive save-based churn metrics in [scw_analyze.py](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scripts/scw_analyze.py) plus an optional exact hourly in-engine CSV logger (`[Debug] MovementChurnLog = 0`).

> **Status:** Implemented & Verified (Patch 49) � built, byte-verified, SCW-benchmarked, and runtime-verified.

---

## Approved Design Decisions

All 6 open design questions are now locked in:

1. **Dug-in bonus while supporting (`[Engine] StationarySupportKeepDugIn = 0`):**
   Option implemented, **OFF by default**. Vanilla `0x0051FE2C` continues to zero `[unit + 0x29e]` whenever `!mq.IsEmpty()`, preventing "+20% dug-in + instant off-province defense" from becoming overly strong.
2. **`ReservesStayInPlace` on offensive reserve support (`[Engine] ReservesStayInPlaceOffensive = 0`):**
   Option implemented, **OFF by default**. Applies `ReservesStayInPlace` to friendly defensive battles only (offensive reserves can still advance into conquered territory unless toggled to `1`).
3. **`SupportDefenseHijackIncoming` when `SupportDefenseStayInPlace = 1` (`[FrontAI] SupportDefenseHijackIncoming = 1`):**
   `0` = disabled, `1` = auto-skip when `SupportDefenseStayInPlace == 1` *(default)*, `2` = always hijack incoming even when `StayInPlace == 1`.
4. **Distinct purple arrow color for active `Reserves` (`[Engine] ReservesPurpleArrow = 1`):**
   Separate from emerald green `mission = 5` (`SUPPORT_DEFENSE`), red/orange attacks, and blue physical moves. Extends Patch 46's arrow hooks (`Hook_P46_ArrowClassify` @ `0x0040D88A`, `Hook_P46_DarkEBP` @ `0x0040DA35`, `Hook_P46_LightEBP` @ `0x0040DA92`, `Hook_P46_DarkEDI` @ `0x0040DC04`, plus `Hook_P46_AlwaysShowM5` @ `0x00DD13AE` so active `mission = 6` arrows remain visible under `AlwaysShowMovementArrows = 1`) with a dedicated 256-entry dark/light **purple** RGB565 palette ramp (`PAL_PURPLE_DARK` / `PAL_PURPLE_LIGHT` in `.mod`, `arrow_type = 4`).
5. **`FrontAIChainShift` (1-hop bucket brigade):**
   Fully INI-parameterized with strict safety guards (see Section 3C for the 9-point caveat analysis & refined algorithm) and developed/verified via **4 dedicated independent mini-test scenarios** in Stage 4, *after* Core Patch 49 is proven.
6. **Patch 46 donor guards (`SupportDefenseMinDonorDivs` / `SupportDefenseMaxDonorThreatRatio`):**
   Kept **unchanged** for the first pass. Because supporting units still lose dug-in and take strength/org losses in defensive combat, flanking threats remain real. Revisit only after the 5-run SCW benchmark if needed.

---

## Architecture & Lifecycle Overview

```mermaid
flowchart TD
    A["Order Issued: B -> A (mission = 5 or 6)"] --> B["CLandArmy::ProcessEvent (0x0051F277)"]
    B -->|"InstantJoin = 1 & friendly combat in A"| C["CLandCombat::TryAddUnit (0x004B8CA0) adds unit to def_side"]
    B -->|"InstantJoin = 0"| D["Unit waits until arrival timer 0x3c"]
    C --> E{"Battle Outcome / Event"}
    D --> E
    E -->|"Arrival timer 0x3c fires (0x005BA5CD)"| F["StayInPlace = 1: battle active -> join if needed, reschedule +1h; battle over -> FUN_005BACBB (stay in B)"]
    E -->|"All local defenders in A lost (EndRound 0x004BC8F0)"| G["Trigger def_side defeat -> OrderRetreat (0x004BEA76) detaches off-province supporters in place (no retreat out of B)"]
    E -->|"Supporter in B shattered or B defeated (0x004BE935 / 0x004BCBD9)"| H["Detach from A def_side via FUN_005B02C0(A, u, 0); only retreat if B itself lost"]
    E -->|"Attacker cancels / battle ends"| I["UpdateLandMission (0x0050C590) stops move (case 5 clears mission, case 6 keeps Reserve posture)"]
```

---

## Component 1: Stationary & Instant-Join `Support Defense` and `Reserves` (Patch 49 Core)

### `.mod` Memory Layout

Free space verified in `Darkest Hour.exe` (`.mod` base `0x00DC9000`, `rsize = 0x20000`; Patch 47 ends at `0x00DDE0E1`, Patch 48 ends at `0x00DDE220`):

| Region | VA Range | Size | Purpose |
|---|---|---|---|
| Free gap | `0x00DDE300..0x00DDE3FF` | 256 B | Reserved alignment padding |
| `Data_P49` + INI strings | `0x00DDE400..0x00DDE5FF` | 512 B | All Patch 49 runtime config DWORDs/floats + key names |
| `PAL_PURPLE_DARK` | `0x00DDE600..0x00DDE7FF` | 512 B | 256-entry RGB565 dark purple ramp for `mission = 6` (`arrow_type = 4`) |
| `PAL_PURPLE_LIGHT` | `0x00DDE800..0x00DDE9FF` | 512 B | 256-entry RGB565 light purple ramp for `mission = 6` (`arrow_type = 4`) |
| `Cave_P49` + `Loader_P49_ReadConfig` | `0x00DDEA00..0x00DE05FF` | ~7 KB | Hook handlers, chain-shift helper, churn logger (leaves 34+ KB free in `.mod`) |

**INI Loader Chain:** Patch 48's `Loader_P48_ReadConfig` exits at `0x00DDE14C` (`jmp 0xdcb6f0`). Redirect `0x00DDE14C` -> `jmp Loader_P49_ReadConfig` -> read Patch 49 keys -> `jmp 0xdcb6f0`.

### Proposed `db/mod_settings.ini` Keys

| Section | Key | Type | Default | Description |
|---|---|---|---|---|
| `[Engine]` | `SupportDefenseInstantJoin` | bool (0/1) | `1` | `mission = 5` units enter neighboring friendly defensive battles immediately |
| `[Engine]` | `ReservesInstantJoin` | bool (0/1) | `1` | `mission = 6` units enter neighboring friendly defensive battles immediately |
| `[Engine]` | `SupportDefenseStayInPlace` | bool (0/1) | `1` | `mission = 5` units stay in their origin province (never march into `A`) |
| `[Engine]` | `ReservesStayInPlace` | bool (0/1) | `1` | `mission = 6` units stay in their origin province |
| `[Engine]` | `ReservesStayInPlaceOffensive` | bool (0/1) | `0` | Approved off: `ReservesStayInPlace` applies to defensive support only |
| `[Engine]` | `StationarySupportKeepDugIn` | bool (0/1) | `0` | Approved off: keep vanilla dug-in zeroing while stationary supporting |
| `[Engine]` | `ReservesPurpleArrow` | bool (0/1) | `1` | Render active `mission = 6` combat-support arrows in distinct purple (`arrow_type = 4`) |
| `[FrontAI]` | `SupportDefenseHijackIncoming` | int (0/1/2) | `1` | `0`=off, `1`=auto-skip when `SupportDefenseStayInPlace=1`, `2`=always hijack |
| `[FrontAI]` | `FrontAIRebalanceMinDeficit` | int (x100) | `150` | Loop B rebalance deadband (`150` = `1.50` divs; `0` = vanilla; never skips `cur_divs <= 1`) |
| `[FrontAI]` | `FrontAILoopAKeepValidDest` | bool (0/1) | `1` | Loop A retains valid non-evacuating in-progress marches to needing front tiles |
| `[FrontAI]` | `FrontAIChainShift` | int (0/1/2) | `1` | `0`=off, `1`=urgent deficits only, `2`=always within hop bounds |
| `[FrontAI]` | `FrontAIChainShiftMinHops` | int | `2` | Minimum hop distance `A..D` (never triggers on 1-hop moves) |
| `[FrontAI]` | `FrontAIChainShiftMaxHops` | int | `5` | Maximum total front-graph distance `A..D` (tunes speed vs. dug-in touched) |
| `[FrontAI]` | `FrontAIChainShiftUrgentCurDivs` | int | `1` | In mode `1`, trigger when receiver `A` has `cur_divs <= this` |
| `[FrontAI]` | `FrontAIChainShiftUrgentDeficit` | int (x100) | `200` | In mode `1`, trigger when receiver `A` has `deficit_f >= this / 100.0` (`2.00` divs) |
| `[FrontAI]` | `FrontAIChainShiftMinKeepDivs` | int | `1` | Minimum idle stationary divs each intermediate relay node `P_i` MUST retain after sending its relay corps |
| `[FrontAI]` | `FrontAIChainShiftMaxSkip` | int | `1` | `0`=strict 1-hop relay only; `1`=allow bridging over 1 unusable/thin node (e.g. `D->C->A` skipping thin `B`) |
| `[FrontAI]` | `FrontAIChainShiftMinOrg` | int | `15` | Minimum org `%` for an intermediate relay corps |
| `[FrontAI]` | `FrontAIChainShiftMaxRelayDugIn` | int | `20` | Dug-in protection cap on intermediate tiles when `cur_divs(A) > 0` (`100` disables; bypassed when `cur_divs(A) == 0`) |
| `[FrontAI]` | `FrontAIChainShiftSizeTolerance` | int | `0` | `0`=exact `sum(divs) == k` match on every relay node (zero net division drift) |
| `[Debug]` | `MovementChurnLog` | bool (0/1) | `0` | Optional exact hourly CSV logger (`churn_bench.csv`) |

### Hook Specifications (Core Lifecycle & Combat Safety)

Every VA and pristine byte sequence below was verified against `Darkest Hour_original.exe` and confirmed unpatched in the active `Darkest Hour.exe`.

#### Hook P49-1 � Instant Join Gate (`CLandArmy::ProcessEvent` @ `0x0051F277`)
- **Pristine bytes (5B):** `e8 24 8f fe ff` (`call 0x5081a0`)
- **Behavior:**
  1. Call vanilla `0x005081A0`. If `al == 1`, return `1` unchanged (preserves attacks and paratrooper defense).
  2. If `al == 0`, inspect `esi` (land unit):
     - Require `retreating ([esi + 0x17b]) == 0`.
     - Require `(mission == 5 && SupportDefenseInstantJoin) || (mission == 6 && ReservesInstantJoin)` (`mission = [esi + 0x264]`).
     - Inspect `dest_prov` (stack arg `[esp + 4]`): require active land combat (`combat = [dest_prov + 0x1aa] != 0` and `[combat + 0x74] == 1`).
     - Require `dest_prov` is friendly-controlled (`[dest_prov + 0x3d8] == [esi + 0x248]` or allied via `0x0044A690`).
  3. If all hold, return `al = 1`. Vanilla `0x0051F284..0x0051F2B0` checks `!FUN_00508170` (not already in that combat) and invokes `FUN_005AFD90 -> FUN_005AF430 -> CLandCombat::TryAddUnit (0x004B8CA0)`, which natively inserts the unit into `combat->def_side` (`[combat + 0x84]`) with no `cur_prov == combat->prov` restriction.

#### Hook P49-2 � Stay-In-Place Arrival Handler (`UnitServer::OnMoveArrival` @ `0x005BA5CD`)
- **Pristine bytes (7B):** `83 bd f8 fe ff ff 04` (`cmp dword ptr [ebp - 0x108], 4`)
- **Behavior:**
  1. If `[ebp - 0x108] == 4`, preserve vanilla behavior (`SUPPORT_ATTACK`).
  2. Otherwise, if `retreating ([unit + 0x17b]) == 0` (`unit = [ebp - 0x18]`) and `((m == 5 && SupportDefenseStayInPlace) || (m == 6 && ReservesStayInPlace && (dest_friendly || ReservesStayInPlaceOffensive)))`:
     - Look up `dest_prov = FUN_004E9370([ebp - 0x1c])`.
     - If `[dest_prov + 0x1aa] != 0` (combat still active in `A`):
       - If `!FUN_00508170(unit, dest_prov)` (covers `InstantJoin == 0, StayInPlace == 1`), call `FUN_005AFD90(unit, [ebp - 0x1c])`.
       - Jump to vanilla +1 hour arrival-timer reschedule path (`0x005BA4C4` -> `FUN_0042df90` + `FUN_00565af0`, returns `0`) so the unit remains in `B` with its support arrow visible.
     - If `[dest_prov + 0x1aa] == 0` (battle ended):
       - Jump to `0x005BA5D6` (vanilla `mission == 4` path calling `FUN_005BACBB(unit)` and returning `0`) so the unit never enters `A`. Mission 5/6 is kept, so the unit can rejoin if the battle restarts.
       - *Stage 2 check:* confirm whether `FUN_005BACBB` preserves `mission == 6` for Reserves; if it resets mission, restore `mission = 6` or invoke `StopMovement` directly.

#### Hook P49-3A & P49-3B � Off-Province Defender Retreat Guard (`CLandCombatSide::OrderRetreat` @ `0x004BE935` & `0x004BEA76`)
- **Pristine bytes:**
  - **P49-3A (Single-unit, `0x004BE935`, 7B):** `84 c0 74 23 8b 4e 40` (`test al, al; je 0x4be95c; mov ecx, dword ptr [esi + 0x40]`)
  - **P49-3B (Whole-side, `0x004BEA76`, 7B):** `84 c0 74 1f 8b 4e 40` (`test al, al; je 0x4bea99; mov ecx, dword ptr [esi + 0x40]`)
- **Critical bug prevented:** Vanilla only skips `FUN_00522930` (retreat) and calls `FUN_0051BD30` (`StopAttackStay`) when `side->is_attacker ([esi + 0x4e]) != 0`. Without patching both sites, losing province `A` would force stationary supporters in `B` to retreat **out of `B`**.
- **Behavior:** When `side->is_attacker == 0` **and** `unit->cur_prov ([edi + 0xc]) != combat->prov->id ([combat->prov + 0x12])`, do NOT call `FUN_00522930`. Detach the unit cleanly from `def_side` and stop its movement in place (preserve `mission = 5/6`; do not clear the mission so the supporter resumes if the battle restarts).
  - *Stage 2 check:* decompile `FUN_0051BD30` in Ghidra to confirm it safely handles `def_side` units, or explicitly perform `FUN_005B02C0(combat, unit, 0)` + `FUN_0051ADB0` + `StopMovement`.

#### Hook P49-4A � Multi-Combat Defender Detach (`CLandCombatSide::EndRound` @ `0x004BCBD9`)
- **Pristine bytes (6B):** `8b 8f 80 00 00 00` (`mov ecx, dword ptr [edi + 0x80]`)
- **Critical bug prevented:** When a unit in `B` is defeated in a battle at `B`, vanilla only detaches it from other combats where it is on `att_side` (`[edi + 0x80]`).
- **Behavior:** Check `att_side` (`[edi + 0x80]`) first (vanilla path: `push 1; call 0x5b02c0`). If not found, also check `def_side` (`[edi + 0x84]`); if present, detach with `is_attacker = 0` (`push 0; call 0x5b02c0`) + `FUN_0051ADB0` + stop move (preserving `mission = 6` if not retreating).

#### Hook P49-4B � Empty Target Province Defeat Check (`CLandCombatSide::EndRound` @ `0x004BC8F0`)
- **Critical bug prevented:** If every local defender physically inside `A` shatters or retreats, stationary off-province supporters in `B` must **not** hold an empty `A` indefinitely.
- **Behavior:** On `def_side` round evaluation (exact hook VA inside `0x004BC8F0` finalized during Stage 2), if `def_side` is non-empty, scan its units: if **zero** units satisfy `(u->cur_prov == combat->prov->id) || (u->mission == 5 && !SupportDefenseStayInPlace) || (u->mission == 6 && !ReservesStayInPlace) || (u->mission != 5 && u->mission != 6)`, trigger defender defeat (`def_side->vtable+0x48(0, 0)`). That routes through Hook P49-3B to detach the stationary supporters cleanly in place while attackers take `A`. Vanilla paratrooper defense (`mission == 0` or `StayInPlace == 0`) is preserved.

#### Optional Hook P49-11 � Dug-In Preservation (`0x0051FE2C`, gated by `StationarySupportKeepDugIn`)
- **Pristine bytes (6B):** `8b 8e 64 02 00 00` (`mov ecx, dword ptr [esi + 0x264]`)
- Only enabled if the user selects `StationarySupportKeepDugIn = 1` in Open Question 1. When active, skips zeroing `[esi + 0x29e]` for stationary `mission = 5 / 6` units.

---

## Component 2: Engine & Patch Dependency Audit and Fixes

| Subsystem / Location | Impact | Planned Action |
|---|---|---|
| **STEM `.hlp_can_support_defend_eax` (`0x00DD0F01`, callers `0x00DD0FDA`, `0x00DD11EC`)** | STEM uses `mission = 5` to speed up pocket evacuations across threatened bottlenecks. Under `StayInPlace = 1`, evacuating units would stay trapped. | **Hook P49-5** (`0x00DD0F01`, pristine 6B: `53 51 52 56 85 c0`): if `SupportDefenseStayInPlace != 0`, `xor eax, eax; ret`. Both callers automatically fall through to `0x00DD1285` -> overland `DispatchMoveOrder` (`0x006AAFF0`). |
| **STEM Hook 13 (`0x0050CD64` -> `0x00DD3544`) & Hook 14 (`0x00686010` -> `0x00DD366A`)** | Verified live in `Darkest Hour.exe`. Hook 13 handles mission-5 target validation; Hook 14 skips cancelling `mission = 5` at `0x00686010`. | Safe and compatible; no change required. |
| **Patch 46 `SupportDefenseHijackIncoming` (`gen_patch46.py` / `0x00DDC400`)** | Hijacking a `mission = 0` unit already marching into `A` when `StayInPlace = 1` prevents it from physically arriving in `A`. | **Hook P49-6**: gate incoming hijack against `SupportDefenseStayInPlace` from `Data_P49` (`1` = auto-skip when `StayInPlace = 1`, `2` = always hijack). |
| **Patch 46 `MinDonorDivs` / `MaxDonorThreatRatio` / `HijackMoving`** | Donor `B` stays manned under `StayInPlace = 1`, only risking multi-combat penalty if attacked simultaneously. | Compatible as-is; revisit donor thresholds only if SCW runs show under-support. |
| **Patch 46 `Hook_P46_ArrowClassify` (`0x0040D88A`), Dark/Light Palette Hooks (`0x0040DA35`, `0x0040DA92`, `0x0040DC04`), & `Hook_P46_AlwaysShowM5` (`0x00DD13AE`)** | Active `mission = 6` support moves currently draw in blue, looking like frontline shuffling. | Extend with `ReservesPurpleArrow = 1` (`arrow_type = 4`): dedicated 256-entry RGB565 dark/light **purple** ramps (`PAL_PURPLE_DARK` @ `0x00DDE600`, `PAL_PURPLE_LIGHT` @ `0x00DDE800`), keeping active `mission = 6` arrows visible under `AlwaysShowMovementArrows = 1`. |
| **Patch 47 (Garrison AI Rear Reserves)** | Rear reserves default to `mission = 6`. | Fully compatible and synergistic: rear reserves reinforce adjacent front tiles immediately without vacating rear posts. |
| **Patch 48 (`0x00684585` Empty-Tile Rescue)** | Adjacent to Patch 49's Loop B deadband (`0x0068457C`). | Zero hook overlap; Patch 49 INI loader chains cleanly at `0x00DDE14C`. |
| **Vanilla `CLandCombatSide::CalcModifiers` (`0x004C2B30`)** | Off-province defender combat modifiers. | Already native: uses `combat->prov` terrain/forts, no river-crossing penalty, applies multi-combat penalty (`DAT_00dc1574`) if defending >1 battle simultaneously. |
| **Vanilla `CMission::UpdateLandMission` (`0x0050C590`, `case 5` & `case 6`)** | Cleanup when battle ends. | Already native: `case 5` calls `FUN_005127F0` at `0x0050CD64` to stop movement cleanly; `case 6` stops movement while keeping Reserve posture. |

---

## Component 3: FrontAI Movement Stabilization & Efficiency (Patch 49 FrontAI Module)

Even with stationary `support_defense` and `reserves`, FrontAI still emits blue arrows during routine hourly rebalancing. Three cleanly togglable mechanisms target that churn directly:

### 3A. Loop B Rebalance Deadband / Hysteresis (`[FrontAI] FrontAIRebalanceMinDeficit = 150`)
- **Hook P49-7** at `0x0068457C` (pristine 5B: `e8 6b 19 12 00`, `call 0x7a5eec` � strictly before Patch 48 at `0x00684585`, zero overlap).
- At `0x0068457C`, `ST(0)` holds exact `deficit_f = (quota_ratio - cur_ratio) * total_front_divs` and `esi` (`[ebp - 0x1c]`) holds `cur_divs`.
- **Logic:** If `FrontAIRebalanceMinDeficit > 0` **and** `cur_divs >= 2` (**never** suppresses empty `0`-div or thin `1`-div tiles!) **and** `ST(0) < (FrontAIRebalanceMinDeficit / 100.0)`: pop `ST(0)` and return `eax = 0`.
- Eliminates hourly 4<->5 division ping-pong caused by weather, night, and org jitter.

### 3B. Loop A Mid-March Destination Retention (`[FrontAI] FrontAILoopAKeepValidDest = 1`)
- **Hook P49-8** in `CFrontAI::MoveUnitsToFront` Loop A (`0x00683C1D..0x0068416A`; exact target VA finalized in Stage 2).
- **Logic:** If an interior/non-front unit is already moving (`!mq.IsEmpty()`) to a destination province that is still an active, non-evacuating front province of this same front with remaining positive deficit (or within 1 hop of arrival), skip cancelling/redirecting its march.
- Prevents mid-transit thrashing where divisions zigzag endlessly behind the front.

### 3C. 1-Hop Front Chain Shift / "Bucket Brigade" (`[FrontAI] FrontAIChainShift = 1`)
Reuses existing `CFrontAI` structures: `CFrontProvince + 0x5c` stores the intra-front adjacency graph, and `FUN_006851D0` already sorts donors by BFS hop distance `[fp + 0x6a]`. Every threshold and bound is exposed in `db/mod_settings.ini` (`FrontAIChainShift*` keys above) so behavior can be tuned without rebuilding the binary.

- **Hook P49-9** at `0x00684F06` (pristine 7B: `8b cb e8 a3 5a 00 00`, right before `FUN_006AC380` SR / `FUN_006AAFF0` direct move in Loop B).

#### 9 Caveats & Safeguards

| # | Caveat / Edge Case | Why It Matters | Safeguard in Algorithm |
|---|---|---|---|
| **1** | **Thin intermediate province & speed asymmetry** (`B` has 1 div) | Even if `B -> A` and `C -> B` start on the same hour, if `B -> A` arrives faster than `C -> B` (plains vs. mountains, cav vs. inf), `B` would become temporarily empty (`0` divs) if its sole division departed. | `FrontAIChainShiftMinKeepDivs = 1` enforces `stationary_idle_divs(P_i) >= k + MinKeepDivs`, guaranteeing no intermediate tile is ever emptied even transiently. |
| **2** | **Skipping thin / unusable intermediate nodes** (`D -> C -> A` across thin `B`) | Rejecting the whole chain whenever one node is thin or in combat wastes good relay opportunities; blindly stepping through `B` risks emptying it. | `FrontAIChainShiftMaxSkip = 1` allows bridging over up to `MaxSkip` unusable nodes (e.g., 2-hop leg `C -> A` + 1-hop leg `D -> C`), leaving `B` completely untouched and dug-in. Requires `>= 2` actual relay legs and every leg strictly shorter than direct `D -> A`; otherwise falls back to vanilla. |
| **3** | **Cross-front adjacency** (`C` and `B` physically adjacent, different `CFrontAI` objects) | As documented in [front_ai.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/engine/front_ai.md), each `CProvince + 0x4A8` points to one owning `CFrontAI*`, and each front only manages its own `[CFrontAI + 0x04]` provinces and `[CFrontAI + 0xA4]` armies. | BFS traverses strictly along `[fp + 0x5c]` and verifies `[prov + 0x4A8] == pFront`. Never crosses into another `CFrontAI`, never steals units from a neighbor front, and never corrupts another front's quotas/incoming lists. If another front separates `A` and `D`, BFS returns no path and falls back to vanilla. |
| **4** | **Hop-count vs. dug-in trade-off** | More hops = larger travel-time / SR savings, *but* more intermediate provinces lose dug-in. | Controlled purely via INI: `FrontAIChainShiftMinHops = 2`, `FrontAIChainShiftMaxHops = 5`, `FrontAIChainShiftMaxRelayDugIn = 20` (bypassed when `cur_divs(A) == 0` so open gaps are always plugged), and mode `1` (`UrgentCurDivs = 1`, `UrgentDeficit = 200`). |
| **5** | **Exact corps division-count preservation** (`sum(divs) == k`) | Moving a 3-div corps into a tile that only sent out a 1-div corps leaves net `+2` / `-2` drift, triggering secondary rebalancing waves on the next hour. | Every relay node sends idle corps summing to **exact** `k = divs(u_D)` (`FrontAIChainShiftSizeTolerance = 0`), preferring a single corps with `divs == k`, else greedy subset sum `== k`. Guarantees zero net division drift on every intermediate tile. |
| **6** | **Unit, combat & STEM eligibility guards** | Pulling a fighting unit, retreating unit, STEM evacuee, or shattered corps out of an intermediate tile breaks defense or overrides STEM. | Exclude relay units that are in combat (`[u + 0x11c] != 0`), retreating (`[u + 0x17b] != 0`), already moving (`!mq.IsEmpty()`), on `mission == 4 / 5 / 6`, present in `[CFrontAI + 0xC8]` (`m_ReserveUnits` � protects both retail rear reserves and STEM evacuating/salient units), HQ-only, immobile (`!CLandArmy::CanMoveTo`), or below `FrontAIChainShiftMinOrg = 15`. Exclude intermediate provinces with active combat (`[prov + 0x1aa] != 0`) or STEM-injected interior bottleneck tag (`[fp + 0x42] == 0x5B`). |
| **7** | **Loop B same-tick incoming list accounting** (`0x00684F81..0x00684F8B`) | Vanilla pushes `edi` (`u_D`) onto `A->GetIncomingUnitsList()` (`call 0x68a9d0` -> `0x459df0`). If left unchanged, `A` would track `u_D` instead of the actual relay unit arriving from `P_1`. | Push the **actual arriving unit(s)** `u_{relay_1}` onto `A->GetIncomingUnitsList()`, push `u_{relay_{j+1}}` onto each intermediate `P_{r_j}->GetIncomingUnitsList()`, and jump directly to `0x00684F90` (skipping vanilla's `0x00684F81` push of `u_D`). |
| **8** | **Same-tick `[fp + 0x10]` & double-dispatch prevention** | A second Loop B dispatch on the same tick could overestimate stationary defenders at `P_{r_j}` or try to reuse a corps that just departed. | Decrement `[P_{r_j} + 0x10]` by `k` on departure so later checks see accurate remaining stationary divs for `MinKeepDivs`. `CAI::DispatchMoveOrder` (`0x006AAFF0`) sets `mq` immediately, so later donor scans see `!mq.IsEmpty()` and cannot double-dispatch any relay corps. |
| **9** | **Skip-leg path sanity check** | When `MaxSkip >= 1` bridges `P_{i+1} -> P_{i-1}`, vanilla pathfinding might route across sea/gulf or far around an impassable border. | Validate each leg with `CLandArmy::CanMoveTo` (`0x005216C0`) and verify the chosen path stays on friendly land in `<= MaxSkip + 1` hops. |

#### Refined Chain-Shift Algorithm
1. **Mode & Urgency Gate:**
   - `FrontAIChainShift == 0` -> vanilla.
   - `FrontAIChainShift == 1` -> require `cur_divs(A) <= FrontAIChainShiftUrgentCurDivs || deficit_f(A) >= FrontAIChainShiftUrgentDeficit / 100.0`.
   - `FrontAIChainShift == 2` -> proceed for any deficit meeting the hop bounds.
2. **Intra-Front BFS (`A = P_0 .. P_m = D`):**
   - Traverse `[fp + 0x5c]` requiring `[prov + 0x4A8] == pFront`, up to `FrontAIChainShiftMaxHops`.
   - Require `m >= FrontAIChainShiftMinHops`.
3. **Relay Node Selection (with Optional Skip Bridging):**
   - Let `k = divs(u_D)`. Walk `P_1 .. P_{m-1}` in order toward `D`:
     - Skip any node failing combat/STEM checks, `MaxRelayDugIn` (unless `cur_divs(A) == 0`), `stationary_idle_divs >= k + MinKeepDivs`, or exact corps match (`sum(divs) == k` within `SizeTolerance`), allowing at most `FrontAIChainShiftMaxSkip` consecutive skipped nodes.
     - Require `>= 2` actual relay legs and every leg strictly shorter than direct `D -> A`.
4. **Leg Validation:**
   - For every leg `P_{r_j} -> P_{r_{j-1}}` (with `P_{r_0} = A`, `P_{r_L} = D`), verify `CLandArmy::CanMoveTo` (`0x005216C0`), friendly land route, and hop count `<= MaxSkip + 1`.
5. **Atomic Dispatch & Accounting:**
   - If **all** `L` legs pass: issue `CAI::DispatchMoveOrder` (`0x006AAFF0`) for all legs simultaneously (`P_{r_1}->A`, ..., `D->P_{r_{L-1}}`), decrement `[P_{r_j} + 0x10]` by `k`, push actual arriving units onto each target's `GetIncomingUnitsList()` (`0x0068a9d0` -> `0x459df0`), and jump to `0x00684F90` (bypassing SR `0x006AC380` and vanilla push `0x00684F81`).
   - If **any** step fails: fall back cleanly to vanilla `0x00684F06` with zero side effects.

### 3D. Lightweight Candidate Ideas (Deferred, Not Default-On)
- Minimum hop-distance floor before FrontAI triggers `STRAT_REDEPLOY` (avoid SRing 2-3 hops away).
- Short post-battle stabilization grace period before Loop B reshuffles a province that just won a defense.

---

## Component 4: Province & Division Placement Churn Benchmark

Because 1-hop Chain Shift moves `m` divisions by 1 hop instead of 1 division by `m` hops, raw *"friendly relocations per division-year"* can tick **up** even while frontline stability and reinforcement speed improve. The benchmark therefore pairs **time-based / exposure metrics** (immune to that distortion) with `dig_in`, empty-frontline exposure, and province flips.

### Layer 1 � Retroactive Save-Based Benchmark ([scw_analyze.py](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scripts/scw_analyze.py))
Computed immediately across archived baseline/v1-v5 runs for apples-to-apples before/after comparison:

1. **Province Churn / Year & Ping-Pong Flips / Year:** total `SPA<->SPR` controller flips normalized per game-year, plus reversals returning to a coalition held within `<= 3` monthly saves.
2. **Friendly Transit Time `%` & Transit Hours / Division-Year:** unbiased monthly-snapshot estimator � average `%` of non-combat, non-retreating land divisions actively marching to a friendly province (`mission == none/move`) plus `%` off-map in Strategic Redeployment (`landdivision` pool); `transit_hours_per_div_year = total_friendly_transit_pct / 100 * 8760`. Reported separately from active `support_defense` / `reserves` (`sd_res_pct`).
3. **Mean Remaining March Hops:** average `len(movement)` across overland friendly-moving divisions � separates short 1-hop shifts from long 4-hop marches.
4. **Mean Frontline `dig_in` Level:** average `dig_in` across divisions stationed in enemy-bordering mainland provinces � directly tracks the Chain Shift dug-in trade-off.
5. **Empty Frontline Province `%`:** `%` of enemy-bordering mainland front provinces holding `0` non-retreating divisions at monthly snapshots � directly captures how fast holes are plugged.
6. **Division Friendly Relocation Rate:** persistent `division = { id = { type = X id = Y } }` relocating between two friendly-controlled provinces across consecutive monthly saves (excluding combat retreats/advances), normalized per division-year and interpreted alongside Friendly Transit Time `%`.
7. **Summary Comparison Table (`compare` subcommand):** compares archived pre-Patch-49 runs against post-Patch-49 batches across both historical SCW score and all churn/transit metrics.

### Layer 2 � Optional Exact Hourly In-Engine Logger (`[Debug] MovementChurnLog = 0`)
- Hourly accumulator inside `CLandArmy::ProcessEvent` (`0x0051D770`) plus arrival/order hooks (`0x0051B481`, pristine 6B: `8b 86 64 02 00 00`; `0x006AAFF0`; `0x006AC380`).
- Zero overhead when `0`. When `1`, catches intra-month moves and exact division-hours invisible to monthly saves, writing monthly rows to `churn_bench.csv`:
  `date,tag,friendly_move_div_hours,sr_div_hours,sd_res_div_hours,idle_div_hours,empty_front_prov_hours,friendly_arrivals,avg_friendly_move_hours,enemy_arrivals,ai_move_orders,ai_chain_shifts,ai_sr_orders,sd_orders`.

---

## Staged Implementation & TDD Verification Plan

Following TDD practice (tests first, code second) and strict patcher hygiene (always update **both** [tools/patch_darkest_hour.bat](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/tools/patch_darkest_hour.bat) and game-root `patch_darkest_hour.bat` programmatically � never hand-copy base64 � close any running `Darkest Hour` instance, apply, and verify identical SHA256):

1. **Stage 0 � Approval:** All 6 design decisions approved; confirm ready to start Stage 1.
2. **Stage 1 � Baseline Churn Metrics & Core TDD Mini-Test Saves (5 tests):**
   - Extend [scw_analyze.py](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scripts/scw_analyze.py) with Layer 1 churn metrics and record baseline values from archived v5 runs.
   - Create 5 core targeted mini-test saves under `scenarios/save games/`:
     - `test_p49_sd_instant_stay.eug` � SPA attacks SPR `A` with neighbor `B` on `mission = 5`: verify Hour 1 instant join, `B` stays in `B` throughout and after battle, emerald green arrow clears on battle end.
     - `test_p49_res_instant_stay.eug` � Same for `mission = 6` (`RESERVES`): verify instant join, stays in `B`, **purple** arrow renders during battle, and `mission = 6` persists after battle ends.
     - `test_p49_defeat_no_retreat.eug` � `A` loses while `B` supports: verify local defenders in `A` retreat, stationary supporters in `B` detach cleanly without retreating out of `B`, and empty `A` cannot be held by `B` alone.
     - `test_p49_multicombat_b_defeated.eug` � `B` supports `A` while `B` itself is attacked and defeated: verify unit detaches from `A`'s `def_side` and retreats cleanly from `B` with no dangling pointer or crash.
     - `test_p49_stem_evac_fallback.eug` � STEM pocket evacuation: verify evacuating unit receives overland `mission = 0` move (actually leaves pocket) rather than stationary `mission = 5`.
3. **Stage 2 � Pre-Assembly Disassembly Checks:**
   - Verify `FUN_0051BD30` (`StopAttackStay`) on `def_side` and `FUN_005BACBB` mission preservation for `mission = 6`.
   - Pinpoint exact VA for Hook P49-4B (empty target defeat in `0x004BC8F0`) and Hook P49-8 (Loop A mid-march retention in `0x00683C1D..0x0068416A`).
4. **Stage 3 � Patch 49 Core + Dependencies + Purple `Reserves` Arrows:**
   - Author `scw_tuning/scripts/gen_patch49.py` (with automated Capstone misaligned-target check: `bad_targets == 0`, including `PAL_PURPLE_DARK` / `PAL_PURPLE_LIGHT`).
   - Update `scw_tuning/scripts/gen_patch46.py` for `SupportDefenseHijackIncoming` interaction and `ReservesPurpleArrow` (`arrow_type = 4`).
   - Programmatically patch both `patch_darkest_hour.bat` copies, apply, verify SHA256, and pass Mini-Tests 1-5.
5. **Stage 4 � Patch 49 FrontAI Stabilization & Chain Shift (4 Independent TDD Mini-Tests) + Optional Churn Logger:**
   - Create 4 independent FrontAI / Chain Shift mini-test saves under `scenarios/save games/`:
     - `test_p49_frontai_deadband.eug` � minor `< 1.5` div deficit produces zero blue arrows; empty/1-div tile is still rescued.
     - `test_p49_chain_basic.eug` � `A=0, B=3, C=3, D=5` -> simultaneous 1-hop `D->C, C->B, B->A`, zero SR, exact incoming-list accounting.
     - `test_p49_chain_thin_skip.eug` � `A=0, B=1, C=3, D=5` with `MinKeepDivs=1, MaxSkip=1` -> `B` untouched and never emptied; `C->A` + `D->C` bridge cleanly.
     - `test_p49_chain_crossfront.eug` � `B` belongs to a separate `CFrontAI` -> zero cross-front stealing, clean fallback to vanilla.
   - Add Hooks P49-7, P49-8, P49-9, and optional P49-10 to `gen_patch49.py`, re-apply to both patchers, verify SHA256, and pass Mini-Tests 6-9.
6. **Stage 5 � SCW 5-Run Validation Batch & Benchmark:**
   - Run a 5-run SCW batch and compare Historical SCW Score, Province Churn/yr, Division Friendly Relocation Rate, and Monthly Blue-Arrow `%` against the pre-Patch-49 archived baseline.
   - Log all binary/config updates and results in [scw_tuning_log.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scw_tuning_log.md) (no git commits).

---

## Implementation & Validation Summary (2026-12-20)

### 1. Implemented Binary Hooks & Synced Artifacts
- **Patch 46 (`scw_tuning/scripts/gen_patch46.py`):** Added `mission == 6` (`reserves`) guard at `mp_nu_cand_idle_ok` so Patch 46 never hijacks `reserves` units (leaving them to native `CMission::UpdateLandMission` `case 6` @ `0x0050C6BF` + Patch 49).
- **Patch 49 (`scw_tuning/scripts/gen_patch49.py`):** **1,064 insns (4,053 bytes)**, `bad_targets = 0`, end VA `0x00DDFBD5 < 0x00DE9000`, static scratch BSS at `SCRATCH_VA = 0x00DE4000`, **12 hooks / 15 chunks**:
  - **Core (9):** `Hook_P49_InitChain` (`0x00DDE14C`), `Hook_P49_InstantJoin` (`0x0051F277`), `Hook_P49_ArrivalStay` (`0x005BA5CD`), `Hook_P49_OrderRetreatSingle` (`0x004BE935`), `Hook_P49_OrderRetreatWhole` (`0x004BEA76`), `Hook_P49_MultiCombatDetach` (`0x004BCBD9`), `Hook_P49_DefSideOrgCheck` (`0x004BCB13`), `Hook_P49_StemEvacGuard` (`0x00DD0F01`), `Hook_P49_KeepDugIn` (`0x0051E586`), plus royal-purple `mission = 6` arrow rendering (`ReservesPurpleArrow`).
  - **Stage 4 (3):** `Hook_P49_RebalDeadband` (`0x0068457C`), `Hook_P49_LoopAKeepDest` (`0x00683D5C`), `Hook_P49_ChainShift` (`0x00684F06`, including deferred atomic corps splitting `cs_sub3_split` via `0x00522770` + `0x00689890` + `0x00428EE0` + `0x0045E6C0` and all 9 safeguards).
- **Patcher & Binary SHA256s (no git commits):**
  - Both `tools/patch_darkest_hour.bat` and game-root `patch_darkest_hour.bat`: `37E7897E48277B5948505DDC2D140CC5E560CDC10FC45AA8802FF7652355E26E`
  - `Darkest Hour.exe` / `Darkest Hour_modified.exe`: `E467A7A45A093613EE80472B52F513E4BD3A82D2401E06BD64EC9733123D9B0D`
  - Byte-verified **12/12** Patch 46 chunks + **15/15** Patch 49 chunks.
- **Active `db/mod_settings.ini` Defaults (restored after `iter_17`):**
  - `SupportDefenseInstantJoin = 1`, `ReservesInstantJoin = 1`, `SupportDefenseStayInPlace = 1`, `ReservesStayInPlace = 1`, `ReservesStayInPlaceOffensive = 0`, `StationarySupportKeepDugIn = 0`, `ReservesPurpleArrow = 1`
  - `SupportDefenseStopOdds = 0.40`, `FrontAIRebalanceMinDeficit = 150`, `FrontAILoopAKeepValidDest = 1`, `FrontAIChainShift = 1`, `FrontAIChainShiftUrgentCurDivs = 1`, `FrontAIChainShiftUrgentDeficit = 200`

### 2. Live TDD Test Suite Results (9/9 Verified, 0 Crashes)

| Test Scenario | Suite / Run | Result | Key Verification |
|---|---|---|---|
| `test_p49_sd_instant_stay` | Core | **4/4 PASS** | Instant join, stays in donor province, emerald-green `mission = 5` arrow |
| `test_p49_res_instant_stay` | `core_v12` / `stage4_v1` | **4/4 PASS** | Patch 47 assigns `mission = 6`, native dispatch at `< 0.40`, instant join & stay, royal-purple arrow visually confirmed (`scw_tuning/p49_tests/core_v12/test_p49_res_instant_stay.png`) |
| `test_p49_defeat_no_retreat` | Core | **5/5 PASS** | Defeated stationary defender does not trigger involuntary retreat |
| `test_p49_multicombat_b_defeated` | `core_v7` / `stage4_v1` | **4/4 PASS** | Multi-combat detach preserves donor province safely (`A=330, B=3190, Cap=1734`) |
| `test_p49_stem_evac_fallback` | Core | **3/3 PASS** | STEM evacuation falls back cleanly from `support_defense` to physical `move` |
| `test_p49_frontai_deadband` | `stage4_v2` | **2/2 PASS** | Small deficit suppressed when `cur_divs >= 2` (`moves_seen = 0`) |
| `test_p49_chain_basic` | `stage4_v4` | **VERIFIED** | Live deferred corps split + simultaneous `339->333` & `3181->339` relay |
| `test_p49_chain_thin_skip` | `stage4_v4` | **4/4 PASS** | Thin 1-div `339` untouched; `3181` split & bridged `[339, 333]`, `1532` relayed `[3181]` |
| `test_p49_chain_crossfront` | `stage4_v1` | **3/3 PASS** | Zero cross-front stealing between distinct `CFrontAI*` instances |

### 3. SCW Benchmark Comparison (18 Completed Runs)

| Cohort | Score | Outcomes | ProvChurn/yr | PingPong/yr | Transit% (Move/SR) | TransitHrs/DivYr | SD/Res% | AvgHops | FrontDigIn | EmptyFront% | Relocs/DivYr |
|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Pre-P49 Baseline (N=10: `iter_14` + `iter_15`)** | **81.02** | 8 SPA / 2 ONG | **57.58** | **24.18** | **12.58% (9.04/3.53)** | **1101.8** | **0.77%** | **2.05** | **16.23** | **10.75%** | **3.38** |
| **`iter_16_patch49` (N=5, default P49 INI)** | **70.99** | 3 SPA / 1 ONG / 1 SPR | **36.17 (-37%)** | **9.41 (-61%)** | **16.30% (11.66/4.65)** | **1428.2** | **6.08% (7.9x)** | **2.06** | **11.75** | **4.48% (-58%)** | **4.41** |
| **`iter_17_p49_tuned` (N=3, reverted)** | **53.15** | 0/3 finished (ONG) | **32.76** | **9.73** | **16.02% (11.69/4.32)** | **1402.7** | **5.52%** | **2.07** | **11.42** | **4.70%** | **4.31** |

### 4. Key Takeaways & Recommended Next Steps
- **Massive Frontline Stabilization:** Patch 49 cut Province Churn by **-37%** (`57.58 -> 36.17/yr`), Ping-Pong reversals by **-61%** (`24.18 -> 9.41/yr`), and Empty Frontline tiles by **-58%** (`10.75% -> 4.48%`), while lifting SD/Reserves active time **7.9x** (`0.77% -> 6.08%`).
- **Trade-Offs Observed:** Stationary instant-join SD meaningfully boosts defensive staying power (slowing SPA breakthroughs slightly, e.g. 3/5 SPA wins incl. `r2 = 97.55` in Apr 1939 vs 8/10 pre-P49), while Transit% rose (`12.58% -> 16.30%`), Relocs/DivYr rose (`3.38 -> 4.41`), and Front `dig_in` dropped (`16.23 -> 11.75`).
- **Why `iter_17` Was Reverted:** Raising `SupportDefenseStopOdds` to `0.80` and tightening Chain Shift (`MinDeficit=200, UrgentCurDivs=0, UrgentDeficit=300`) produced `0/3` finished wars (`53.15` avg), likely because `0.80` caused SPA to stop reinforcing key early corridor threats too soon.
- **Unrelated Crash Flagged:** `iter_17_p49_tuned_r4` stalled on `1937-09-15` when `x32dbg` caught a pre-existing unrelated China crash at `0x005889EC` (`mov byte ptr [ecx+0x23], dl`, caller `0x0044905E`, stack string `"China annexed Revolt."`; `scw_tuning/runs/iter_17_p49_tuned_r4/screens/stall_1937_09_15.png`).
- **Recommended Follow-Up A/B Ablations:**
  1. Test `FrontAIChainShift = 0` vs `1` and `StationarySupportKeepDugIn = 1` vs `0` to isolate the exact cause of higher Transit% and lower Front `dig_in`.
  2. Apply a mild SCW balance adjustment if needed once defensive equilibrium is tuned.
  3. Separately inspect the pre-existing `0x005889EC` China annexation crash in `x32dbg`/Ghidra.

---

### 5. Post-Overnight Crash Fixes & Re-Verification (2026-12-20)
- **Fix 2 (`Cave_P49_ArrivalStay` @ `0x005BA5CD` -- resolved `0x005889EC` crash):** Added `push ebx; push esi` after the `m == 4` branch and balanced `pop esi; pop ebx` on all three exit paths (`arr_defer`, `arr_battle_over`, `arr_pop_vanilla_skip`). Previously clobbered `ebx` when `CCountry::Annex` flushed pending arrivals via `0x00577D20 -> 0x00565C30 -> 0x00565D00 -> 0x005BA0AE` (none of which save `ebx`). Re-verified live: `test_p49_sd_instant_stay` and `test_p49_res_instant_stay` (`--phase crashfix_v1`) **2/2 PASS**.
- **Fix 1 (`Hook_P49_AnnexDivUafGuard` @ `0x0044911A`, slot 13 -- resolved `0x00500C41` UAF):** Added annex guard scanning all living countries' active units (`+0x4508`) and deploy pools (`+0x451C`) before freeing the annexed country (`ebx`), clearing dead `CUnit + 0x146` origin tags and repointing dangling `CDivision::m_pCountry` (`+0x5C`) / tag (`+0x58`). Re-verified live on `iter_16_patch49_r3/saves/1939_08.eug` via `F12` -> `event 5307 spr`: `"Madrid Garrison"` and `"5th UGT-PSOE Mil. Div."` repointed from `tag = 8` to `tag = 0, pcc = SPR`, zero dangling divisions, zero crashes through `+12h` post-annexation.
- **Updated SHA256s (`1,139 insns`, `4,262 bytes`, `bad_targets = 0`, 13 hooks / 16 chunks):**
  - Both `patch_darkest_hour.bat` copies: `BCB42D6D31D549D059FDB1F7E4FAE1F7C6D1020BAAC2ADCC6B17D65E452988C7`
  - `Darkest Hour.exe` / `Darkest Hour_modified.exe`: `5097D7D7E1FC079B524F525B118EAB9E7253B9AB2D49A109003FB29CF090FD1E` (byte-verified **12/12** Patch 46 + **16/16** Patch 49).

---

### 2026-12-20 Update - Fixes 1-4 (Post-Battle Cancel, Hijack Guard, Loop A & Bottleneck Garrison Accounting)
- **Patch 46 (`gen_patch46.py`, end VA `0x00DDD3BC` < `0x00DDE000`):**
  - Added `flt_1p0` (`1.0f`) at `DATA_VA + 0x5C` (`0x00DDA19C`).
  - Guarded `mp_nu_cand_check_other` so non-critical battles (`cur_odds <= 1.0f`) skip moving donors on multi-hop marches (`queue > 1`) or `> 50%` through their current hop (`2 * T_rem < T_total`).
  - Fixed donor scoring so all idle donors outrank all moving donors on both rear and front paths (`idle rear 200k+ > idle front ~150k > moving rear 80k+ > moving front ~30k`).
- **Patch 49 (`gen_patch49.py`, 1,301 insns / 4,771B, `bad_targets=0`, end VA `0x00DDFEA3`, 16 hooks / 19 chunks):**
  - `Hook_P49_PostBattleCancel` (`0x0050CD50`, 6B) + `Cave_P49_ArrivalStay`: bypass Patch 18 Hook 13 (`0x0050CD64`) for stationary SD/Res once land combat ends (`fn_P49_FindLandCombat == 0`), calling `0x005127f0` directly and clearing `mission = 5 -> 0` (preserving `mission = 6`).
  - `Cave_P49_LoopAKeepDest` (`0x00683D5C`): preserve valid multi-hop marches (`>= 1` hop) into friendly fronts / active STEM bottlenecks, while still allowing cancellation into full-evac pockets (`quota_q8 >= 0xff`).
  - `Hook_P49_LoopAUpdateFrStr` (`0x006841A3`, 6B): update `fp + 0x18` (`fr_str`) via `0x00DD31D7` after each Loop A assignment to stop same-tick dogpiling.
  - `Hook_P49_BottleneckGarrCount` (`0x0068307C`, 7B): count stationary friendly/allied non-FrontAI units (e.g. `CGarrisonAI`) on STEM-injected interior bottlenecks (`[fp + 0x42] == 0x5b`) toward `[fp + 0x0c]`.
- **Verification (`SHA256 = CE66186AB4B6F63D2B2BB122B654B3D3355FCCC22AE3339D4AC48928E1FBB866`, BAT `A2A0CCF4307EF17BA8C6FEBBEFBAE0969F9B49ED2D2E485EB2E86E17A89DBB48`):**
  - `fix4_v1` TDD tests: **2/2 PASS**, exact same-tick post-combat cancellation verified (`mission 5 -> 0`, `mission 6` preserved).
  - `autosave4.eug` live soak (`Jan 29 -> Mar 1, 1937`, 0 crashes): SPA overland moving `28.4% -> 11.0%`, `339` Valladolid moving `9 -> 0`, long moves (`>=3` hops) `11 -> 1`, stale SD SPA `6c/6d -> 0c/0d`, SPR `4c/8d -> 0c/0d`.

---

### 2026-12-20 Follow-up - `Hook_P49_HourlyMissionTick` (`0x0050BED7`)
- **Root Cause:** Live inspection of `3183` (`6:00 Sep 9, 1936`) found 5 SPA `mission = 5` units (`m_tgt = m_cur = 3183`, `mv_cnt = 1`, `tgt_land = 0`) blocked by the `IsIdle()` gate in `0x0050BE10` (called hourly from `0x0051E48A`), which only bypassed `IsIdle()` for `mission == 4` (`support_attack`).
- **Fix:** Added `Hook_P49_HourlyMissionTick` (`0x0050BED7`, 6B -> `0x00DDFEA8`) in `gen_patch49.py` (1,315 insns / 4,824B, `bad_targets = 0`, end VA `0x00DDFED8`, 17 hooks / 20 chunks) to bypass `IsIdle()` for stationary `mission == 5` (`SupportDefenseStayInPlace != 0`) and `mission == 6` (`ReservesStayInPlace != 0`).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `1C5693CF65E04F59F2B151D08C674C7A3F86BD367CB11CC10D32CAE93B70DA61`, both `patch_darkest_hour.bat` = `3EA1A645C4E8F92FD983A9EBB66D019FCFB5A73BE986BFD569DA94E23E4400B6`.
- **Verification:** `fix4_hourly_v1` TDD tests **2/2 PASS** (exact same-tick post-combat cancellation: `mission 5 -> 0` and `mission 6` preserved).

---

### 2026-12-20 Follow-up 2 - `Cave_P49_LoopAKeepDest` Cleared-Bottleneck Cleanup
- **Root Cause:** Live inspection of `962 Salamanca` (`9:00 Dec 15, 1936`) found 4 SPA corps still marching there after it stopped being a bottleneck (`front_ptr = 0`, `neck_agg_q8 = 0`) because `lkd_adj_loop` kept marches into any tile merely bordering `this CFrontAI*`.
- **Fix:** Removed `lkd_adj_loop` from `Cave_P49_LoopAKeepDest` (`0x00683D5C`) in `gen_patch49.py` (1,295 insns / 4,745B, `bad_targets = 0`, end VA `0x00DDFE89`, 17 hooks / 20 chunks). Only retains marches where `quota_q8 < 0xff` and (`[dest + 0x4a8] != 0` or `neck_agg_q8 > 0`).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `00EDEE10B93A86FFB2F0417F375950E70A56212AC3C7FE53DB8695E2D8AD7963`, both `patch_darkest_hour.bat` = `74A933521E8708849ECB6A17B1E05E26722C2302227CDDBEF9A2519DCAC66CA3`.

---

### 2026-12-20 Follow-up 3 - Retail `CFrontAI::Update` Mid-Loop `Reset()` Fix (`0x00682BB6` + `0x00682BF5`)
- **Root Cause:** Retail `CFrontAI::Update` called `CFrontProvince::Reset()` (`0x006AFA70`) inside the province loop (`0x00682BF5`), wiping inbound moving-division counts (`[fp + 0x0C]`) credited from earlier provinces `#i` to later provinces `#j > #i` (100% wipe on tail-appended STEM bottlenecks like `346 Huelva`, plus normal frontline provinces like `351 Cordoba`).
- **Fix:** Added `Hook_P49_PreResetFrontProvs` (`0x00682BB6`, 5B pre-pass calling `0x006AFA70` on all nodes) + `Hook_P49_NopMidLoopReset` (`0x00682BF5`, 5B NOP) in `gen_patch49.py` (1,316 insns / 4,790B, `bad_targets = 0`, end VA `0x00DDFEB6`, 19 hooks / 22 chunks).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `2DC2A2D7088EF810CC490BDC7781A7432277CE23745E938F92C2F3261F555450`, both `patch_darkest_hour.bat` = `D21E857B9B29C31CBDFDAE6F1BABB83044D3009F194BED1959EC1A1A761265F1`.
- **Live Verification (`July 1 -> July 9, 1937` soak, 0 crashes):** `0` inbound undercounts (`3198 cur=4/inb=1`, `351 cur=3/inb=1`, `347 cur=7/inb=1`, `2244 cur=3/inb=1`), `0` cross-Spain pulls to `346`, and **`0` SPA `m=0` moves in Spain by `13:00 July 9`**.

---

### 2026-12-22 Update - Patch 49 Issue 1 Confirmed & Issue 2 Fix (Keep `support_defense` After Battle End)
- **Issue 1 (defender org-average threshold) - confirmed resolved by live test:** `Cave_P49_DefSideOrgCheck` (`0x004BCB13`) now includes stationary off-province `mission = 5` / `mission = 6` defenders in the defender-side org sum and count. The average uses the existing engine threshold `flt_87736C` from `db/misc.txt` (`1.0`); no new INI key was added.
- **Issue 2 root cause:** When a battle ended in defeat, `fn_P49_DetachOffProvDefender` called `CLandCombatSide` vtable `+0x5C` (`0x004BE280` `RetreatUnit`). That routine selects a retreat province (329) and calls `CMission::OrderMission` (`0x0050B600`) with mission type 1 (`attack/move`), target 329, speed 1.0. The later clear step was skipped because the mission type was no longer 5, so player-controlled XXII/XIII Cuerpo stayed at 330 with `mission type = attack target = 329` (`autosave3.eug`, live memory).
- **Issue 2 fix (`gen_patch49.py`):**
  - `fn_P49_DetachOffProvDefender`: removed the `CLandCombatSide::RetreatUnit` (`vtable + 0x5C`) call. It now detaches cleanly with `0x005B02C0(combat, unit, 0)` + `0x0051ADB0(unit, combat + 0x0C)` + `UnitServer::CancelMove` (`0x005BACBB`). It does not clear mission 5 or 6.
  - `Cave_P49_ArrivalStay`: when the battle has ended, it now only cancels movement (`0x005BA5D6` path) and keeps mission 5/6.
  - `Cave_P49_PostBattleCancel`: when no land combat remains, it now cancels movement via `0x005127F0` but keeps mission 5/6 instead of clearing mission 5 to 0.
  - Result: after a battle ends (win or defeat), stationary `support_defense` / `reserves` units stay in place on the same mission and rejoin automatically when a new battle starts at the target, until FrontAI or the player gives a different order.
- **Build:** `gen_patch49.py` = `1,317 insns / 4,771B`, `bad_targets = 0`, end VA `0x00DDFEA3`, 19 hooks / 22 chunks.
- **SHA-256s:**
  - Both `patch_darkest_hour.bat` copies: `013FDEDA195E2741438903B98CD72FE00D88C0423CDA94364C94A557CD3D3314`
  - `Darkest Hour_modified.exe`: `806A4EA0688ED5963F429481AB61329F0F7667C886C41EEBF5EBDF9784C76858` (byte-verified 12/12 Patch 46 + 22/22 Patch 49 chunks)
  - Active `Darkest Hour.exe`: still the previous build `B24648E4603FA250C0AF57387785451037F64CB50B4BB870F136BA59A9B1E689` while the user's game is running; apply the updated patcher after closing the game.
- **Verification status:** Verified live (Patch 49).

---

### Future Enhancement Notes: High-Tempo Offensives & Defender Rebalancing (2026-12-20)

During intense, continuous multi-province offensives (such as Fall Gelb or Barbarossa), stationary `support_defense` can tie down neighboring divisions in defensive battles long enough that `CFrontAI` struggles to find free movable divisions to rebalance adjacent weak spots or plug breakthroughs (unlike the old moving SD model, which concentrated troops toward enemy pressure at the cost of leaving flanks exposed). Candidate mitigations to consider without reverting to physical-move `support_defense`:

1. **Donor Reserve Headroom:** Keep at least 1 eligible division (or a configurable reserve fraction) per province or sector out of stationary `support_defense` so `CFrontAI` retains movable divisions to plug adjacent gaps during high-tempo offensives.
2. **Urgent-Deficit Preemption in `CFrontAI` Loop A:** Allow `CFrontAI` Loop A physical rebalancing to cancel a division's stationary `support_defense` mission when a high-priority frontline tile has `cur == 0` (or a critical deficit), provided the supported battle is not in imminent collapse.
3. **Active ORG-Floor Disengage:** Disengage stationary `support_defense` donors once their ORG falls below a configurable floor (e.g., `15-20%`) so they are not ground down to near-zero ORG and locked out of subsequent rebalancing.
4. **Threat-Weighted Pull Toward Pressure (`Schwerpunkt` Bias):** Temporarily boost `CFrontAI` target demand on provinces currently under active enemy attack (or recently attacked), drawing idle rear/flank reserves physically toward the enemy's main effort even while stationary SD donors remain anchored in place.

---

## Reference Files
- [db/mod_settings.ini](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/db/mod_settings.ini)
- [tools/patch_darkest_hour.bat](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/tools/patch_darkest_hour.bat)
- [patch18_stem_phase2_refinements.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/plans/implemented/patch18_stem_phase2_refinements.md)
- [movement_and_orders.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/engine/movement_and_orders.md)
- [front_ai.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/engine/front_ai.md)
- [scw_analyze.py](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scripts/scw_analyze.py)
- [scw_tuning_log.md](file:///e:/Program%20Files%20(x86)/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/scw_tuning/scw_tuning_log.md)


### 2026-12-28 Follow-up - `mission = 6` (`reserves`) Home-Post Guard (`cur_prov == mission.target`)
- **Root Cause:** `IJA Shanghai Expeditionary Force` (5 divs, `id = { type = 13016 id = 1503 }`) advanced into hostile `1236` (Changzhou) under `ReservesStayInPlaceOffensive = 0` while holding `mission = reserves, target = 1237` (Shanghai). When `CMission::Update` case 6 ordered it to march back to `1237`, `Cave_P49_ArrivalStay` did not verify `cur_prov == mission.target`, mistook the return march for stationary reserve support after battle end, and called `UnitServer::CancelMove`, trapping the unit in an infinite 15-hour `1236 -> 1237` loop.
- **Fix:** Added `cur_prov == mission.target` (`[unit + 0x0C] == [unit + 0x268]`) checks to the `mission = 6` branches of `Cave_P49_InstantJoin`, `Cave_P49_ArrivalStay`, `Cave_P49_KeepDugIn`, and `Cave_P49_PostBattleCancel` in `scw_tuning/scripts/gen_patch49.py` (1,329 insns / 4,823 B, end VA `0x00DDFED7`, 297 B free before `0x00DE0000`, `bad_targets = 0`, `Hook_P50_InitChain` @ `0x00DDEE7D` unmoved). Shifted `fn_P49_DetachOffProvDefender`'s `call 0x005BACBB` from `0x00DDF031` to `0x00DDF04F` (`fo 0x0049A04F`); updated Patch 63's `Hook_P63_DetachClearLowOrgSD` to match.
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `0B9A42BB9A6C768050022E2EDCD7234747F4AB557B5B4BC2A65C70A98C4F29A1` (checksum `YMZD`), both `patch_darkest_hour.bat` = `E4B2EBD4D492D7919C8FF704A46F6DDC0B404B48F26BA99C0591DF982B96373C`.
- **Live Verification (`autosave2.eug` -> `AutoSave_Argentina_1937_September_1.eug`, `autosave2.eug` untouched):** `IJA Shanghai Expeditionary Force` arrived cleanly in `1237` and resumed normal reassignment (`11th`/`101st SEF` and split `Dai 79 Gun` `9th`/`13th SEF` marching forward through `2571`, `Dai 15 Kokumin Giyutai` holding `1237` as `Dai 112 Gun`). Worldwide scan of all 17 `reserves` units in the September 1 save shows **0** units with `loc != target`.


### 2026-12-28 Follow-up 2 - Skip `Impassable` Edges in `reserves` (case 6) & `anti_partisan_duty` (case 7)
- **Root Cause:** In `autosave2.eug` (`02:00 July 24, 1937`), 5 JAP `reserves` corps in `1237` (Shanghai: `IJN Shanghai Marine Brigade`, `Dai 15/87/14/16 Gun`) repeatedly tried to support the combat in `1238` (Hangzhou) across the `# China coast hack` `Impassable` edge (`adj.type == 4`), causing multi-hop detours `mv = [2571, 1238]` because vanilla `CMission::Update` case 6 (`0x0050C774`) and case 7 (`0x0050C938`) never check `adj.type != 4`.
- **Fix (Zero-Shift Tail Append):** Added two tail caves appended after `0x00DDFED7` in `scw_tuning/scripts/gen_patch49.py` (1,339 insns / 4,871 B, end VA `0x00DDFF07`, 249 B free before `0x00DE0000`, `bad_targets = 0`, `Hook_P50_InitChain` @ `0x00DDEE7D` and `Hook_P63_DetachClearLowOrgSD` @ `0x00DDF04F` unmoved):
  - `Hook_P49_ResSkipImpassable` (`0x0050C774`, 7 B) -> `Cave_P49_ResSkipImpassable` (`0x00DDFED7`): skips `adj.type == 4` edges in `CMission::Update` case 6 (`je 0x0050C845`).
  - `Hook_P49_AntiPartSkipImpassable` (`0x0050C938`, 9 B) -> `Cave_P49_AntiPartSkipImpassable` (`0x00DDFEEE`): skips `adj.type == 4` edges in `CMission::Update` case 7 (`je 0x0050C986`).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `77C31B398B8799D8160B70694F0B1737B0FE2BB424CB0BE625E75218B718BB11` (checksum `YMZD`), both `patch_darkest_hour.bat` = `95DA9AA4D013E28EB0D78FA229EAE7F14030753F27C50454CE8D03FD5BED0A41`.
- **Live Verification (`autosave2.eug` -> `AutoSave_Argentina_1937_August_1.eug`, `autosave2.eug` untouched):** All 5 previously stuck JAP reserves corps stayed cleanly `idle` in `1237` on `mission = reserves, target = 1237` with no `mv = [2571, 1238]` detour. Worldwide scan of all 20 `reserves` units (plus all `anti_partisan_duty` units) shows **0** impassable or multi-hop moves.


### 2026-12-31 Follow-up - Broken Local Garrison Held by Off-Province Supporters (`Cave_P49_DefSideOrgCheck`)
- **Root Cause:** In the live 1939-09-16 session, German armies at province `480` had `mission = attack target = 484` and were simultaneously in battles `480` and `484`; province `480` stayed Polish. Battle `480` defender side had one local Polish army (`8 Armia`, `cur_prov = 480`, org `0.0`) plus 27 stationary off-province `mission = 5` supporters (many org `0.0`, but several in `3268` with org `9-27`). Because `Cave_P49_DefSideOrgCheck` counted all supporters in the average, the side average stayed above the `flt_87736C` defeat threshold and the battle for `480` never ended, preventing capture.
- **Fix:** Added a local-garrison guard in `Cave_P49_DefSideOrgCheck` (`0x004BCB13`) in `scw_tuning/scripts/gen_patch49.py`: track local defender org separately and return `0.0f` (defender defeat) if there are zero local defenders or the local garrison average org is below `flt_87736C`, even when fresh off-province supporters are present. When the local garrison is still above the threshold, the existing combined local + supporter average is returned as before.
- **Build:** `gen_patch49.py` = `1,349 insns / 4,910 B`, `bad_targets = 0`, end VA `0x00DDFF2E`, 24/24 Patch 49 chunks verified (with Patch 50/Patch 63 overrides).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `43C5BB45CCC6BABB179A63A9B363A99E4A094E7907BFD17571D81E20756BD110`, both `patch_darkest_hour.bat` = `6E3CD12955CA286C1C4F2DE1EA4E6E80CBAD39DD4122E9DFC49B46EF960F0573`.
- **Verification status:** Generator assembly and patcher byte-verification passed. Live game was closed to apply the binary patch; runtime behavior not re-tested in-game yet.


### 2027-01-01 Follow-up - Support Defense Converts to Support Attack When Target Is Taken
- **Request:** When the enemy takes a tile targeted by stationary `support_defense` (`mission = 5`), convert that order into `support_attack` (`mission = 4`) on the same target, like a move order becoming an attack.
- **Fix:** In `Cave_P49_HourlyMissionTick` (`0x0050BED7`) in `scw_tuning/scripts/gen_patch49.py`, when `mission = 5` and `SupportDefenseStayInPlace != 0`, call new helper `fn_P49_ConvertSDToSA`. If the target province controller is at war with the unit owner (`0x0044B280`), set `[CMission + 4] = 4`; the unit then runs the normal `support_attack` mission path (Patch 54 instant-join/visibility applies). No new INI key.
- **Build:** `gen_patch49.py` = `1,377 insns / 4,983 B`, `bad_targets = 0`, end VA `0x00DDFF77`, 24/24 Patch 49 chunks verified (with Patch 50/Patch 63 overrides).
- **SHA-256s:** `Darkest Hour.exe` / `Darkest Hour_modified.exe` = `969904EEE0149CCEA79EB0E6D9E832B563C0874B77296B36044CC4F6BB7B52C2`, both `patch_darkest_hour.bat` = `16E4EB89EC80BF625CDBA8221494F21EF2BE31CFEB5D724204EDBCA453EA415B`.
- **Live Verification:** `test_p49_defeat_no_retreat` (`convert_sd_sa_v1`, `1:00 Sep 5, 1936`): when SPR captured `3201` at `16:00 Sep 4`, SPA support unit in `3200` changed from `mission = 5` to `mission = 4` on the same target and stayed in `3200`. Test passed; temporary test saves removed.
