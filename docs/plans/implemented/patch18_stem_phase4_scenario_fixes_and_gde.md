# Plan: STEM Phase 4 -- Scenario Regressions, Wartime AI Refresh, Sensitivity Refinements & GDE Scaling

**Status:** Implemented, Built & Verified (`Cave: 10,723 instructions, 32,622 bytes`, `Darkest Hour_modified.exe SHA256 = DA816F5EC549CD0EA2B74D4BD0079C576CB1A7E49C9B3D0ADA107D7376D7E125`)  
**Target Binary:** `Darkest Hour_modified.exe` (Darkest Hour v1.05.2, Base `0x00400000`)  
**Prerequisite:** [patch18_stem_phase3_scenario_refinements.md](file:///e:/Program%20Files%20%28x86%29/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/plans/implemented/patch18_stem_phase3_scenario_refinements.md)  
**Companion Reference Docs:**  
- [stem_test_scenarios.md](file:///e:/Program%20Files%20%28x86%29/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/stem_test_scenarios.md)  
- [stem_testing_guide.md](file:///e:/Program%20Files%20%28x86%29/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/stem_testing_guide.md)  
- [stem_debug_columns.md](file:///e:/Program%20Files%20%28x86%29/Steam/steamapps/common/Darkest%20Hour%20A%20HOI%20Game/Mods/E3mapToDHFull/docs/stem_debug_columns.md)

---

## 1. Overview

Following live testing across the **Bialystok/Grodno (`SOV`)**, **Spanish Civil War (`SPA`)**, and **Inner Mongolia / Suiyuan (`MEN`)** scenarios, five targeted engine refinements were implemented on top of Phase 3:

1. **Bialystok / Grodno Salient Regression Fix**: Restored `SalientEvacuationQuota = 1.000` retention on upstream salient provinces (`7335 Augustow`) when evacuating divisions arrive at the rally neck (`102 Wolkowysk`), preventing premature quota collapse and re-entry back into the pocket.
2. **Stale Wartime `CFrontAI` Distribution Refresh (`Cave_STEM_RefreshStaleWartimeAI`)**: Fixed `SPA`'s 7-day peacetime `0xAC` delay leaving newly mobilized wartime armies unassigned in `[pAI + 0x20C]` with stale `[pAI + 0x50]` front counts and near-zero `NormAIPrio`.
3. **Bottleneck Quota & Shoulder Refinements (`SPA`)**: Capped `AggNeckQuota` by the country's `country_evac_mult` (`+0xF2000`) and `stem_no_evac` (`+0xF6000 & 0x02`), and updated `.hlp_is_viable_shoulder_eax` to allow unthreatened `F_Crit == 1` intermediate shoulders (`338 Caceres` behind `3196 Plasencia`) when `quota < 0.50` and upstream cuts have `IsThreatened == 0`.
4. **Inner Mongolia (`MEN`) Sensitivity & Topology Fixes**:
   - Net breakthrough surplus in `.hlp_calc_cut_enstr_eax` (`ActiveEnStr - (FrStr + InboundWeight * InbStr)`).
   - Pure-interior cut cap (`<= 0.75`, never `F_Crit = 1`) in `.hlp_merge_vertex_into_slot` when `(prov_flags[v] & 8) == 0`.
   - Averaged `T_Neck` across `F_Paths` (`T_sum / F_Paths`, while `V_Ref` remains the highest-threat cut).
   - Smooth partial-evacuation threshold (`max(NormAIPrio, 1.0) * (1 - Q) < 0.50`) replacing the `< 1.0` full-evacuation cliff.
   - Per-slot matching in `.par_do_replace` (`.hlp_is_land_adj_eax_ecx` + `.hlp_par_can_map`), fixing `3754 Wenduremiao` (`F_Exp = 2 -> 1`).
5. **Original-Owner Ground Defense Efficiency (`GDEWeight`) Scaling**: Added power-law `(GDE / 0.80)^GDEWeight` scaling in `.hlp_push_div_eff_str_eax` using each division's original-owner `CCountry` (`+0xE30A`), configurable via `[FrontAI] GDEWeight` in `db/mod_settings.ini`.
6. **Poland 1939 Telemetry & Pass-2 Parent Tie-Breaker**:
   - Guarded `Cave_STEM_SyncTelemetryPrio` against stale `FinalAIPrio` readouts (`+0xF8000` `front_final_q_snap` matching current `(agg_neck_quota << 8) | quota_q8`) so `stem_debug.csv` falls back cleanly whenever `Quota` or `AggNeckQuota` changed since `Hook 8D` last ticked.
   - Added equal-distance parent tie-breaking for Pass-2-only (`F_Paths == 0`) provinces in `.neighbor_loop` (`.hlp_p2_parent_rank_eax`), preferring unthreatened -> lower `F_Crit` -> higher `F_Paths` -> lower `F_Exp` at the same shortest `dist`.

---

## 2. Detailed Changes

### 2.0 Poland 1939 Telemetry Snapshot & Pass-2 Parent Tie-Breaker
- **Stale `FinalAIPrio` Snapshot Validation (`+0xF8000` `front_final_q_snap`)**:
  - `Cave_STEM_UpdateGraphTable` runs every hour and on Save, whereas `front_final_divs` (`+0x118000`) is only recomputed when `CFrontAI::MoveUnitsToFront` (`Hook 8D`) ticks for that front. Previously, `Cave_STEM_SyncTelemetryPrio` printed cached `+0x118000` even after a province flipped between evacuating (`3265 Dirschau`) and bottleneck (`2628 Bielsko`), making `FinalAIPrio` appear inverted in `stem_debug.csv`.
  - `Hook 8D` now packs `(agg_neck_quota << 8) | quota_q8` into `g_pGraphTable + 0xF8000`, and `Cave_STEM_SyncTelemetryPrio` falls back to `.stp_calc_rear_final` (with Stage B's sub-`0.50` / full-evac zeroing + current bottleneck boost) whenever the cached snapshot no longer matches live state.
- **Pass-2 Equal-Distance Parent Tie-Breaker (`.neighbor_loop` + `.hlp_p2_parent_rank_eax`)**:
  - When a Pass-2-only (`F_Paths == 0`) province like `3265 Dirschau` has multiple equal-distance (`dist = 3`) exits (e.g., `208 Bydgoszcz` with `F_Paths = 1` vs `307 Torun` with `F_Paths = 2`), `.neighbor_loop` previously kept whichever neighbor was popped first.
  - `.hlp_p2_parent_rank_eax` now compares candidates at exact shortest distance (`dist[eax] == edi + 1`), ranking `!IsThreatened > lower F_Crit > higher F_Paths > lower F_Exp` without altering distances or re-enqueuing nodes.

### 2.1 Wartime AI Distribution Refresh (`Cave_STEM_RefreshStaleWartimeAI`)
- **Problem**:
  - For mobilized nations like `SPA`, `CAI` remained gated behind its 7-day peacetime `[pAI + 0xAC]` delay, leaving `[pAI + 0x50]` at its small peacetime count while dozens of armies sat unassigned in `[pAI + 0x20C]` and `CFrontAI::MoveUnitsToFront` computed `NormAIPrio ~ 0.1`.
  - For defenders already garrisoned at peacetime like `POL` when Germany invaded, `[pAI + 0x214] == 0` and `[pAI + 0x50]` matched peacetime count, yet `[pAI + 0x278] == NULL` (`0` fronts created) left `POL` completely absent from `stem_debug.csv` and idle for 1-2 days until vanilla's periodic front update timer fired.
- **Fix**: Added `Cave_STEM_RefreshStaleWartimeAI` (called in `Cave_STEM_UpdateGraphTable` when at war, `[pCountry + 0xE880] != 0`, and all fronts are idle `[pFront + 0x9E] == 0`):
  - **Trigger A/B**: Triggers when `[pAI + 0x50]` is stale relative to active land unit count + `[pAI + 0x54]`, or unassigned armies in `[pAI + 0x20C]` grew.
  - **Trigger C (One-Shot War-Outbreak Front Creation)**: When newly at war (`rsw_init[tag]` `+0xD6800 == 0`) with `0` active fronts (`[pAI + 0x278] == NULL`), runs `.rsw_do_refresh` (`CAI::UpdateFronts` @ `0x00693EE0` + `0x00695A00`) once and sets `rsw_init[tag] = 1` so defenders create their fronts and wake up immediately on hour 1 (without recurring on overseas/island countries).

### 2.2 Bottleneck Quota Cap & Intermediate Shoulder Locking (`SPA`)
- **Problem 1**: Lowering `stem_evac_modifier` / `EvacMult` for `SPA` reduced `SalientEvacuationQuota`, yet `.s5e_fin_threat_floor` still elevated `AggNeckQuota` above what `EvacMult` allowed (e.g., `3196 Plasencia`).
  - **Fix**: Capped `.s5e_fin_threat_floor` by `country_evac_mult` (`+0xF2000`) and skipped it entirely when `stem_no_evac` (`+0xF6000 & 0x02`) is set.
- **Problem 2**: `338 Caceres` (the mandatory approach behind `3196 Plasencia`) was not locked/boosted as a bottleneck shoulder.
  - **Fix**: Updated `.hlp_is_viable_shoulder_eax` to permit unthreatened `F_Crit == 1` intermediate shoulders when `quota < 128` (`< 0.50`) and upstream `CutProv1`/`CutProv2` (`+0x78000`/`+0x78002`) have `IsThreatened == 0`.

### 2.3 Inner Mongolia (`MEN`) Sensitivity & `.par_do_replace` Fix
- **Net Breakthrough Surplus (`.hlp_calc_cut_enstr_eax`)**: When propagating indirect threat from an adjacent `IsThreatened == 1` province, only the net breakthrough surplus `ActiveEnStr - (FrStr + InboundWeight * InbStr)` (when `> 0.05`) is propagated, preventing held/well-defended neighbors from inflating downstream `EnStr`.
- **Pure-Interior Cut Cap (`.hlp_merge_vertex_into_slot`)**: If a cut vertex has `(prov_flags[v] & 8) == 0` (no direct land exposure to an enemy province), its local threat `T` is capped at `0.75` and it is never marked `F_Crit = 1` unless `is_threatened == 1`.
- **Averaged `T_Neck` Across `F_Paths`**: Replaced max-over-cuts `T_Neck` with `T_sum / F_Paths` (`[ebp - 0x88] / [ebp - 0x3C]`) while keeping `V_Ref` pointing to the highest-threat cut vertex.
- **Smooth Partial-Evacuation Threshold**: Replaced the `< 1.0` full-evacuation cliff in Pass 2, `.uae_is_full_evac_dst_eax`, and Stage B `.nfs_b_p1_partial` with `max(NormAIPrio, 1.0) * (1 - Q) < 0.50`.
- **Per-Slot Matching in `.par_do_replace` (`3754 Wenduremiao`)**:
  - Previously, `.par_do_replace` ORed `slot0_exp | slot1_exp` and copied `max(T0, T1)` into both slots when contracting `{3753, 5631} -> {5628, 5632}`, smearing `3753`'s direct `U65` border exposure onto the completely unexposed `3754 -> 5631 -> 5632 -> 1386 -> 5629` corridor (`F_Exp = 2`, `D_Width = 0.800`, `T_Neck = 0.85`).
  - Added `.hlp_is_land_adj_eax_ecx` and `.hlp_par_can_map` to match `(old0, old1)` to `(u0, u1)` via cut-vertex membership (`+0x78000`) and direct passable land adjacency (`conn_type != 4`), with an exposure tie-breaker when symmetric. `3754` now stays at `F_Exp = 1`, preserving the safe `5631 -> 5632` route.

### 2.4 Original-Owner `GDEWeight` Scaling (`.hlp_push_div_eff_str_eax`)
- **Verified Engine Offsets (`Darkest Hour_original.exe`)**:
  - `CCountry::GetGroundDefEff` (`0x0070A480`): `fld dword ptr [ecx + 0xE30A]` (`float`, `ground_def_eff`, token `0x387`).
  - `CUnit::GetOriginalCountry` (`0x00522770`) & `CDivision::UpdateMods` (`0x005054D0`): resolves `[pDiv + 0x6C]` ? `[pUnit + 0x146]` via `0x0089CAD8`, then `[pUnit + 0x248]`, falling back to `[pDiv + 0x58]` via `0x0089CAD8` and `[pDiv + 0x5C]`. This ensures expeditionary divisions (e.g., `JAP` forces lent to `MEN` with `GDE ? 1.13`) use their original owner's `ground_def_eff` rather than the host's (`MEN ? 0.71`, `CHI ? 0.29`).
- **Formula & Config**:
  - Stage 4 of `.hlp_push_div_eff_str_eax` (also reached by unscaled `ecx == 0` idle enemy strength calls) clamps `GDE` to `[0.05, 5.0]` and multiplies division strength by:
    $$\text{GDEFactor} = \left(\frac{\text{GDE}}{0.80}\right)^{\text{GDEWeight}}$$
  - At `GDEWeight = 1.0`, ratios are exact linear GDE ratios; at `GDEWeight = 0.0`, scaling is disabled; default **`GDEWeight = 0.60`** in `db/mod_settings.ini` (`tbl_FrontAIFloatConfigs`, 24 entries).

### 2.5 Evacuation Hash-Table Tombstone Exhaustion Fix (`0x00DD01BA -> 0x00DD3ED0`)
- **Root Cause**:
  - STEM stores persistent evacuation orders in a fixed 4,096-slot open-addressing hash table at `g_pGraphTable + 0x34000..+0x3BFFF` (`{uint32 unit_id, uint16 unit_type, uint16 dest_prov}`).
  - Clearing an evacuation (`0x00DD0428`, `0x00DD0469`, `0x00DD080B`, `0x00DD12B7`) only zeroed `dest_prov` (`[slot + 6] = 0`) without freeing `unit_id` (`[slot + 0]`) or compacting dead entries.
  - Over ~4.7 game years without a save reload (reloads zero the table in `Cave_PostLoadInit`), newly created/split armies accumulated until zero empty slots remained. In the frozen **September 25, 1940, 06:00** session (`32 KB` live dump), the table contained **28 active entries**, **4,068 dead tombstones** (`dest_prov == 0`), and **0 empty slots**, causing the unbounded linear-probe loop at `0x00DD01CE..0x00DD01E7` to hang forever on lookup miss for army `(0x0005637C, 0x1268)`.
- **Fix (Self-Contained Inside `$PATCH18_CHUNKS[0]`, Generator: `scw_tuning/scripts/patch_p18_evac_hash_fix.py`)**:
  - Replaced `0x00DD01BA..0x00DD01ED` (`52 B`) with `jmp 0x00DD3ED0` (`5 B`), `nop` (`1 B`), 8-byte zeroed `g_DummyEvacSlot` at **`0x00DD01C0..0x00DD01C7`**, and `38 B` of NOP padding.
  - Installed `Cave_STEM_FindEvacSlot_Safe` (`299 / 304 B`, `111` insns, `0` OOB branches) at **`0x00DD3ED0..0x00DD3FFA`** (exact ABI preserved across all 10 callers: `eax = unit_id`, `dx = unit_type`, returns `eax = slot*`; preserves `ebx, esi, edi, ebp, esp, edx`):
    1. Bounds linear probing to `4,096` iterations (`esi` countdown).
    2. Records and reuses the first dead tombstone slot (`dest_prov == 0`) on miss.
    3. Triggers a zero-extra-memory 3-pass in-place rehash/compaction (Pass 1 zeroes empty/tombstone slots; Pass 2 rehashes active entries using bit 15 `0x8000` of `dest_prov` / bit 31 of `[slot + 4]` as placed mark; Pass 3 strips bit 15) whenever a lookup probes `> 64` slots (`esi < 4032`) or exhausts all `4,096` slots, keeping lookups $O(1)$ across multi-year campaigns.
    4. Returns zeroed `g_DummyEvacSlot` (`0x00DD01C0`) if `g_pGraphTable == 0` or if all `4,096` slots remain simultaneously active after compaction.
- **Verification**:
  - All 6 simulation tests passed (including the live 1940 dump: 28 active entries preserved verbatim, 0 tombstones left, `post-compact probes = 1`; 4,096 tombstones; 4,095 active + 1 tombstone; 4,096 all active & NULL `g_pGraphTable`; wraparound chain `4094 -> 4095 -> 0`; 10,000 sequential insert/clear/lookup cycles with `compactions = 2`, `max_post_probes = 1`).
  - Applied and verified via `tools/patch_darkest_hour.bat -Apply -Auto` and `-Verify` (Patches 1–61 exit `0`; `Darkest Hour.exe == Darkest Hour_modified.exe`, `SHA256 = A2C36A2812E2DB9C74A492ADBBC607E6F487A21F26A8311062CA3234A244324D`).
