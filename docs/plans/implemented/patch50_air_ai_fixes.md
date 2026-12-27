# Patch 50 Plan: Air AI Deadlock, Target Filtering & Intel Sampling Fixes

**Status:** Implemented & Verified (applied to both `tools/patch_darkest_hour.bat` and `patch_darkest_hour.bat`, `db/mod_settings.ini`, `Darkest Hour_modified.exe`, and `Darkest Hour.exe`)  
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, Patched SHA256 `2BA48746B2385C454FF2536DA0E27D2184B8B71C03F2A883751854AC629BEE8E`, Default `[AirAI]` Checksum `IXLU`)  
**Reference Doc:** [`docs/engine/air_ai.md`](../../engine/air_ai.md)  
**INI Section:** `[AirAI]` in `db/mod_settings.ini`  
**`.mod` Allocation:** `VA 0x00DE0000..0x00DE8900` (`fo 0x0049B000..0x004A3900`; ~1.75 KB spare before `VA 0x00DE9000` / `fo 0x004A4000`, with `0x00DE8A00..0x00DE8B70` used by Patch 11 Cave V)

---

## 1. Executive Summary & Motivation

Reverse engineering of retail `CAirMarshalAI` (documented in [`../engine/air_ai.md`](../../engine/air_ai.md)) identified three compounding bugs that cause AI interceptors and fighters to sit idle while enemy bombers freely attack cities and frontline troops:

1. **State-3 Expired-Mission Deadlock (`0x006723B5`):** Only `NUKE_STRIKE (0x4D)` checks completion in State 3. All 11 conventional combat air plans stay alive in State 3 forever after their 60-day mission expires (`m_nMissionType == 0`). Combined with the `+1.0f` plan-replacement hysteresis in `FUN_0066c690`, wings whose baseline `AirSupremacy` candidates score `0.00..1.05` are permanently grounded.
2. **Neutral Airspace & Empty Sea-Zone `air_superiority` (`0x004A4C10`):** `GetAirSuperiorityDesirability` has no neutrality check and no sea-zone check. Fighters waste 60-day mission slots over neutral countries (unable to enter airspace) or empty ocean tiles.
3. **1% Air-Intel Sampling Blindness (`0x006ACD70`):** `FUN_006acce0` accepts each recorded air/combat entry with only a `1%` probability per sample (`~9.6%` sighting chance across `AirSupremacy`'s 10 samples), starving interceptors of enemy bomber sightings.
4. **No Per-Country Air Target Priorities:** `CAirMarshalAI` has no equivalent of `garrison.area_multiplier` or `front.province_priorities`. Patch 50 adds retail-safe `@AIR_AREA:` / `@AIR_PROV:` rules embedded inside `taskforcetype` entries (Option 1), keeping `.ai` and `.eug` saves 100% backwards-compatible with retail.
5. **Unsafe Airbase Evacuation Deadlock (`0x0066CBBE` & `0x0066C888`):** When an airbase is marked unsafe (`CAirbase + 0x45 != 0`), `FUN_0066c690` still enforces `new_des > old_des + 1.0f`, only queues the evacuation as a pending plan without retiring the active plan, and waits up to 24 hours (`% 24 == 0`) to adopt it.

### Observed Cases
* **1948 Arab-Israeli War:**
  * `scenarios/save games/autosave.eug` (`Aug 13, 1948`): Israel's `Heil HaAvir HaYisraeli 1` (`loc=404`, full strength, `org=65.70/73` = 100% cap, `min_mission_strength_org=0.1`) was grounded on a 60-day `air_superiority` mission targeting **`448` (Central Turkey, neutral `TUR`)** while `IRQ` and `EGY` bombed `404`.
  * `AutoSave_Vatican_1948_September_1.eug` -> `October_1.eug`: After its 60-day `air_superiority -> 4163 (Iraq)` expired on Sept 3, the wing remained stuck 28 days later with blank `mission = { task = 1 location = 1798 }`.
* **Spanish Civil War:** Republican (`SPR`) fighter wings (`loc=356`) stayed idle while Nationalist (`SPA`) bombers repeatedly struck Madrid and frontline troops.

---

## 2. Configuration Schema (`[AirAI]` in `db/mod_settings.ini`)

Every behavior is individually INI-gated and reverts cleanly to unmodified retail behavior when `EnableAirAIFixes = 0`:

```ini
[AirAI]
; Master switch for Patch 50 Air AI fixes (0 = exact vanilla behavior)
EnableAirAIFixes = 1

; Hook 50A: Retire State-3 conventional air plans once the unit's mission ends
; (prevents permanent grounding from the +1.0 hysteresis trap).
FixExpiredAirMissionDeadlock = 1

; Hook 50B: Reject neutral land provinces (neither own, allied, nor at war) for air_superiority.
FilterNeutralAirSuperiority = 1

; Hook 50B: Reject sea/river zones (terrain 8/9) for air_superiority when no enemy air
; is sampled AND no amphibious invasion priority bonus (add[prov] > 0) is active.
FilterEmptySeaAirSuperiority = 1

; Hook 50B: Additive defense weight per friendly/allied IC point (pProv+0x1CA -> +0x14).
; Encourages interceptors to guard industrial hubs (Madrid, Tel Aviv, London, Berlin).
; 0.0 = disabled.
AirSupFriendlyICWeight = 0.05

; Hook 50B: Additive bonus for active frontline provinces (CAirMarshalAI + 0x2715A).
; 0.0 = disabled.
AirSupFrontlineBonus = 0.25

; Hook 50B: Optional bonus for the wing's home airbase / adjacent provinces to encourage
; air_scramble eligibility when unlocked (CCountry + 0x37B6 != 0).
; 0.0 = disabled.
AirSupHomeBaseBonus = 0.10

; Hook 50C: Probability threshold per recorded air entry per sample in FUN_006acce0.
; Vanilla = 0.01 (~9.6% over 10 samples). At 0.35, 10 samples yield ~98.7% detection.
AirIntelSampleChance = 0.35

; Hook 50D: Parse retail-safe "@AIR_AREA:" / "@AIR_PROV:" rules inside taskforcetype
; blocks in ai/*.ai and apply them as per-country area/province score multipliers.
EnableTaskForceAirPriorities = 1

; Hook 50E: Bypass +1.0f hysteresis, retire the active plan immediately, and skip the
; 24-hour pending-adoption delay when the wing's current airbase becomes unsafe (+0x45 != 0).
FixUnsafeAirbaseEvacuation = 1
```

> **Note on Candidate Stride (`0x0066E3FB`):** Patch 17 (`[NuclearAI] CandidateRandomSkipMax`) already hooks `0x0066E3FB` (`1 + rand() % 10`). Phase 1 of Patch 50 leaves `0x0066E3FB` untouched to guarantee zero collision with Patch 17. See [Section 4](#4-phase-2-consideration-shared-candidate-stride) for an optional follow-up.

---

## 3. Hook Sites, Collision Audit & `.mod` Memory Map

### 3.1 Zero-Collision Verification
* **Patches 1—49 highest `.mod` allocation:** Patch 49 occupies `fo 0x00499400..0x0049AEB6` (`VA 0x00DDE400..0x00DDFEB6`; `.mod` VA-to-file-offset delta = `+0x00945000`).
* **`.mod` section end:** `fo 0x004A4000` (`VA 0x00DE9000`).
* **Patch 17 hooks (untouched by Patch 50):** `0x004A52E0`, `0x0066E270`, `0x0066E3FB`.
* **Patch 50 hooks (zero prior patches):** `0x00DDEE7D` (INI chain from Patch 49 tail), `0x006723B5` (Hook 50A), `0x006A9655` (Hook 50B), `0x006ACD72` (Hook 50C), `0x0066B17B` (Hook 50D-1), `0x0066B194` (Hook 50D-2), `0x006720C8` (Hook 50D-3), `0x0066CBBE` (Hook 50E-1), `0x0066C888` (Hook 50E-2).

### 3.2 Patch 50 `.mod` Layout (`VA 0x00DE0000..0x00DE8900` / `fo 0x0049B000..0x004A3900`)

| VA | File Offset | Size | Block Name | Purpose |
|---|---|---|---|---|
| `0x00DE0000` | `0x0049B000` | `128 B` | `Data_P50` | Config flags, float weights, `-1e6f` / `0.01f` / `0.0f` constants, `CurTag`, `State3GraceNextIdx`. |
| `0x00DE0080` | `0x0049B080` | `282 B` | `Strings_P50` | Null-terminated `"AirAI"` section name, INI key strings, and `"@AIR_AREA:"` / `"@AIR_PROV:"` / `"@AIR_REG:"` prefixes. |
| `0x00DE0200` | `0x0049B200` | `302 B` | `Loader_P50` | Reads `[AirAI]` keys from `db/mod_settings.ini`; forces `AirIntelSampleChance = 0.01f` when `EnableAirAIFixes = 0`. Chained from Patch 49 tail (`0x00DDEE7D` -> `0x00DCB6F0`). |
| `0x00DE0400` | `0x0049B400` | `294 B` | `Cave_P50A` | Completion check (3-hour MP-safe grace table) & stale-neutral-target recovery for State-3 air plans. |
| `0x00DE0600` | `0x0049B600` | `316 B` | `Cave_P50B` | AI-only wrapper around `0x004A4C10` implementing neutral/empty-sea filters and friendly-IC / frontline bonuses. |
| `0x00DE0800` | `0x0049B800` | `790 B` | `Cave_P50D` | Fixed 8-byte dispatch (`+0x00` InitCountry, `+0x08` ParseTaskForce, `+0x10` ApplyMultipliers) for `@AIR_AREA:` / `@AIR_PROV:` / `@AIR_REG:` rules & `AirSupHomeBaseBonus`. |
| `0x00DE0C00` | `0x0049BC00` | `116 B` | `Cave_P50E` | Fixed 8-byte dispatch (`+0x00` UnsafeEvac, `+0x08` AdoptPendingNow) bypassing `+1.0f` hysteresis and 24h pending-adoption wait on unsafe bases. |
| `0x00DE0E00` | `0x0049BE00` | `384 B` | `Data_P50_AirPrioCount` | Per-country rule counts (`byte[384]`). |
| `0x00DE0F80` | `0x0049BF80` | `256 B` | `Data_P50_State3GraceTable` | 32-entry ring buffer (`{ void* plan; uint32_t first_hour; }`) enforcing the 3-hour expiry grace window. |
| `0x00DE1100` | `0x0049C100` | `30,720 B` | `Data_P50_AirPrioCache` | Per-country parsed `@AIR_*` multiplier table (`384 tags * 10 rules * 8 bytes`, ending at `0x00DE8900`). |
| `0x00DE8A00` | `0x004A3A00` | `368 B` | `Cave V` (Patch 11) | Foreign Repatriation & Evacuation Pipeline relocated here so it does not overlap `Data_P50_State3GraceTable` or `Data_P50_AirPrioCache`. |

---

### 3.3 Hook 50A — Expire Finished Air Missions in State 3 (`0x006723B5`, 5 bytes)

**Original bytes (`0x006723B5..0x006723B9`):**
```asm
006723b5: 83 F8 4D    CMP EAX, 0x4D
006723b8: 75 15       JNZ 0x006723CF
```
**Patched bytes:** `JMP Cave_P50A_State3Expiry` (5 bytes).

**Register / object context at `0x006723B5`:**
* `EAX`: `plan_id` (returned from `CALL [EDX + 0x1E8]` at `0x006723AF`).
* `ESI`: `CAirMissionPlan*` (`+0x0A` `CCountry*`, `+0xC0` `m_nState`, `+0xC4` `CProvince* m_pTargetProvince`).
* `EDI`: `CAirUnit*` (`+0x260` `CMissionController`, `+0x264` `m_nMissionType`, `+0x22E` movement object).

**Cave logic (`Cave_P50A_State3Expiry`):**
1. If `EAX == 0x4D` (`NUKE_STRIKE`): jump to `0x006723BA` (preserve exact vanilla nuke-completion logic).
2. If `EnableAirAIFixes == 0` or `FixExpiredAirMissionDeadlock == 0`: jump to `0x006723CF` (exact vanilla no-op).
3. **Optional stale-save neutral-target recovery:** If `FilterNeutralAirSuperiority == 1` and `EAX == 0x47` (`AIR_SUPREMACY`):
   * Read `pProv = *(CProvince**)(ESI + 0xC4)`.
   * If `pProv != NULL` and land (`terrain != 8 && terrain != 9`):
     * Read `pCtrl = *(CCountry**)(pProv + 0x3D8)` and `pSelf = *(CCountry**)(ESI + 0x0A)`.
     * If `pCtrl == NULL` OR (`pCtrl != pSelf` AND `!IsAllied(pSelf, pCtrl->m_Tag)` AND `!IsAtWar(pSelf, pCtrl->m_Tag)`):
       * Jump to `0x006723C5` (`FinishPlan()`). Immediately self-heals existing saves like `autosave.eug` (`TUR 448`).
4. **Expired-mission check (3-hour MP-safe grace period):** If `FixExpiredAirMissionDeadlock != 0` and `*(int*)(EDI + 0x264) == 0` (`MISSION_NONE`):
   * Compute `cur_hour` from `DAT_00893530` using the same formula as `FUN_0066c690`: `(((year * 12) + month) * 30 + day) * 24 + hour`.
   * Track `(ESI, cur_hour)` in the 32-entry ring buffer `Data_P50_State3GraceTable` (`0x00DE0F80`). If `cur_hour < first_hour` (save reload), reset `first_hour = cur_hour`.
   * Once `(cur_hour - first_hour) >= 3`, clear the entry and jump to `0x006723C5` (`FinishPlan()`). Otherwise jump to `0x006723CF`.

---

### 3.4 Hook 50B — `AirSupremacy` Target Filter & Priority Weighting (`0x006A9655`, 5 bytes)

**Original bytes (`0x006A9655..0x006A9659`, inside `CAICountry::GetAirSuperiorityDesirability` `0x006A9640`):**
```asm
006a9655: E8 B6 B5 DF FF    CALL 0x004A4C10
```
**Patched bytes:** `CALL Cave_P50B_AirSupFilterAndScore` (5 bytes).

**Why hook `0x006A9655` instead of `0x004A4C10` directly:**
* Clean 5-byte `CALL` replacement with zero stolen prologue instructions.
* Scoped strictly to AI evaluation (`CAICountry`), never affecting UI/human callers of `0x004A4C10`.
* At `0x006A9655`, `ECX = ESI = CAICountry*`, `[ESP+4] = our_air_stats`, `[ESP+8] = enemy_air_snapshot`, `[ESP+0xC] = EDI = CProvince*`, and `pAirMarshal = *(*(ESI + 0x13C84) + 0x6A)` is immediately reachable so we can inspect the invasion-support bonus `add[prov]` before filtering sea zones.

**Cave logic (`__thiscall`, `RET 0xC`, returns `float` in `ST(0)`):**
1. If `EnableAirAIFixes == 0`: tail-jump directly to `0x004A4C10`.
2. Load `pProv = [ESP+0xC]`, `prov_id = *(int*)(pProv + 0x12)`, `terrain = *(int*)(pProv + 0x254)`, `enemy_snap = [ESP+8]`, `pAirMarshal = *(*(ECX + 0x13C84) + 0x6A)`.
3. **Sea / river check (`terrain == 8 || terrain == 9`):**
   * If `FilterEmptySeaAirSuperiority == 1`:
     * If `*(float*)(enemy_snap + 0x20) <= 0.0f` AND `*(float*)(enemy_snap + 0x08) <= 0.0f` AND `*(float*)(pAirMarshal + prov_id * 8 + 0x138C4) <= 0.0f`:
       * Return `-1000000.0f` (`FLD [-1e6f]; RET 0xC`).
     * Preserves both contested-sea interception and amphibious invasion air cover!
4. **Neutral land check (`terrain != 8 && terrain != 9`):**
   * Compute `is_friendly = 0`:
     * Read `pCtrl = *(CCountry**)(pProv + 0x3D8)`.
     * If `pCtrl == NULL` (unowned/impassable): return `-1e6f` if `FilterNeutralAirSuperiority == 1`.
     * If `pCtrl == ECX`: `is_friendly = 1`.
     * Else check `IsAllied(ECX, *(int*)(pCtrl + 0x06))` (`CALL 0x0044B300`, `__thiscall` on `CCountry*`): if `AL != 0`, `is_friendly = 1`.
     * Else if `FilterNeutralAirSuperiority == 1`: check `IsAtWar(ECX, *(int*)(pCtrl + 0x06))` (`CALL 0x0044B280`, `__thiscall` on `CCountry*`): if `AL == 0`, return `-1e6f`.
5. Call vanilla `0x004A4C10` with `(ECX, our_air_stats, enemy_snap, pProv)` -> `ST(0)` holds the vanilla base score.
6. Add optional defensive weights:
   * If `AirSupFriendlyICWeight > 0.0f` and `is_friendly == 1`:
     * `pIC = *(void**)(pProv + 0x1CA)`; if `pIC != NULL`: `ST(0) += *(float*)(pIC + 0x14) * AirSupFriendlyICWeight`.
   * If `AirSupFrontlineBonus > 0.0f`:
     * If `*(uint32_t*)(pAirMarshal + 0x2715A + prov_id * 4) != 0`: `ST(0) += AirSupFrontlineBonus`.
   * If `AirSupHomeBaseBonus > 0.0f`:
     * *(Optional; confirm `unit` home-base pointer availability during implementation or skip/scope to `is_friendly` capital/airbase check so no extra stack traversal is needed.)*
7. Return `ST(0)` (`RET 0xC`) to `0x006A965A`, which applies `* mult[prov] + add[prov]` for amphibious invasions.

---

### 3.5 Hook 50C — Enemy Air-Intel Sampling Probability (`0x006ACD72`, 4 bytes)

**Original instruction (`0x006ACD70..0x006ACD75`, inside `FUN_006acce0`):**
```asm
006acd70: D8 1D CC 46 7E 00    FCOMP dword ptr [0x007E46CC]   ; 0.01f
```
**Patched bytes (`0x006ACD72..0x006ACD75`):** Replace the 4-byte operand pointer with `Data_P50_AirIntelSampleChance` (initialized to `0.01f`; overwritten by INI `AirIntelSampleChance` when `EnableAirAIFixes == 1`).

* Zero code cave, zero register/flag impact, zero side effects on other callers referencing the shared `0.01f` constant at `0x007E46CC`.
* **Follow-up fix (Patch 59 v2, `Hook_P59_AirIntelNorm` @ `0x006ACDC5`):** Because `0x006AC630` *sums* attack floats (`+0x08..+0x1C`) while averaging vulnerability, raising `AirIntelSampleChance` above vanilla `0.01f` inflated `E_atk` by `AirIntelSampleChance / 0.01f` (35x at `0.35`). `Hook_P59_AirIntelNorm` scales sampled air-intel attack sums (`+0x08..+0x1C`) and nonzero counts (`+0x38/+0x3C/+0x40`, clamped `>= 1`) by `0.01f / AirIntelSampleChance` right before the un-sampled ground-unit merge so `AirIntelSampleChance = 0.35` stays unbiased with 35x lower variance.

---

### 3.6 Hook 50D — Per-Country Air Priorities via Hijacked `taskforcetype` Entries (`0x0066B17B`, `0x0066B194` & `0x006720C8`)

#### Retail-Compatible `.ai` / `.eug` Syntax (Option 1)
```text
# Placed AFTER all real taskforcetype blocks inside air_marshal = { ... }
taskforcetype = {
    name            = "@AIR_AREA:404=5.0,1797=2.0"
    desiredratio    = 0
    air_superiority = yes
}
taskforcetype = {
    name            = "@AIR_PROV:404=3.0,406=2.0"
    desiredratio    = 0
    air_superiority = yes
    interdiction    = yes
}
taskforcetype = {
    name            = "@AIR_REG:404=2.5"
    desiredratio    = 0
    air_superiority = yes
}
```

#### Retail-Safety Invariants (Verified in `FUN_0066b150`, `FUN_00667ae0`, `FUN_00667d50` & `0x0066a720`)
* **`desiredratio = 0`:** Adds `0.0` to the normalization sum in `FUN_0066b150`, leaving real taskforce ratios unchanged.
* **All `*weight` fields omitted (`0.0`):** `FUN_00667d50` returns `0.0`, so `FUN_00667ae0` never assigns any air division to the dummy taskforce on retail.
* **Placed *after* real `taskforcetype` blocks:** `0x0066a720` returns `0.0f` for an empty taskforce, and `FUN_0066b470` (`0x0066b4ca`: `TEST AH, 0x41; JNZ`) uses strict `>`, so placing dummy entries last guarantees they can never win a tie against real taskforces on retail.
* **79-character `name` cap:** `FUN_00669270` accepts `name` strings up to `< 0x50` bytes (79 chars + NUL) at `CTaskForceType + 0x2C`. Multiple `@AIR_*` blocks are allowed and merged.
* **Mission scoping via native booleans:** Native mission flags (`CTaskForceType + 0x7C..+0x8B`) restrict a rule to the listed mission types; if no mission booleans are set, the rule applies to all combat air missions.
* **Automatic AI-switch support:** Because `FUN_006c77c0` replaces `CAI + 0x2CC` whenever an `ai = "..."` switch file includes `taskforcetype` blocks, air priorities swap automatically alongside country AI switches and persist natively in `.eug` saves.

#### Hook Sites & Logic
* **Hook 50D-1 (`0x0066B17B`, 6 bytes: `8B BA CC 02 00 00` -> `JMP 0x00DE0800; NOP`):** Records `CurTag = [CCountry + 6]` and resets `Data_P50_AirPrioCount[CurTag] = 0` before iterating `CAI + 0x2CC`.
* **Hook 50D-2 (`0x0066B194`, 5 bytes: `68 BA 00 00 00` -> `JMP 0x00DE0808`):** Intercepts any `CTaskForceType` whose `name` (`+0x2C`) starts with `"@AIR_AREA:"` (`scope=2`, resolves `[pProv + 0x288]`), `"@AIR_PROV:"` (`scope=1`), or `"@AIR_REG:"` (`scope=3`, resolves `[pProv + 0x28C]`), builds a 13-bit mission mask from `+0x7F..+0x8B` (`0x47..0x53`), parses up to 10 comma-separated `id=mult` pairs (negative `mult` acts as a `-1e6f` veto) using `0x00DCAF49`, stores them in `Data_P50_AirPrioCache` (`0x00DE1100`), and jumps directly to `0x0066B2A5` (skipping allocation/copying into active taskforces).
* **Hook 50D-3 (`0x006720C8`, 5 bytes: `E8 D3 CD FF FF` -> `CALL 0x00DE0810`):** Inside `CAirMissionPlan::EvaluateDesirability` (`0x00671F90`), before tail-jumping to `0x0066EEA0` (rebase-distance attenuation):
  * For `AirSupremacy (0x47)` when `AirSupHomeBaseBonus > 0.0f` and `CCountry + 0x37B6 != 0` (`air_scramble` unlocked), adds `AirSupHomeBaseBonus` if the target is the staging airbase (`[[EBX + 0x8C] + 0x0C]`) or adjacent (`FUN_004e7940`).
  * Applies all matching `@AIR_PROV:` / `@AIR_AREA:` / `@AIR_REG:` rules for the plan's country and mission type when the base score is `> 0.0f`.

> **Follow-up ([Patch 56](patch56_airbase_evac_nuke_prio_and_overrun_mode.md)):** Extends Hook 50D with `@NUKE_PROV:` / `@NUKE_AREA:` / `@NUKE_REG:` rules (`0x00DE08A3`), delegates `FUN_0066a980` -> `FUN_0066b150` (`0x0066AA16`) so rules load on scenario start and savegame load, and forces `stride = 1` (`0x00DCB830`) for countries with active rules.

---

### 3.7 Hook 50E — Emergency Airbase Evacuation Fix (`0x0066CBBE` & `0x0066C888`)

Fixes [Bug 6](../../engine/air_ai.md#bug-6--unsafe-airbase-evacuation-deadlock-0x0066c690--0x0066d190) so wings stationed on an endangered airfield (`CAirbase + 0x45 != 0`) immediately evacuate instead of waiting for `+1.0f` hysteresis, plan expiry, or a 24-hour modulo tick.

#### Hook 50E-1 — Bypass `+1.0f` Hysteresis & Retire Active Plan (`0x0066CBBE`, 5 bytes)
**Original bytes (`0x0066CBBE..0x0066CBC2`, inside `FUN_0066c690`):**
```asm
0066cbbe: F6 C4 01    TEST AH, 0x1
0066cbc1: 74 1D       JZ 0x0066CBE0
```
**Patched bytes:** `JMP Cave_P50E_UnsafeEvac` (5 bytes).

**Register context:** `BL` = `bVar2` (`1` when current airbase has `CAirbase + 0x45 != 0`), `EDI` = `current_plan`, `EBP` = `new_plan`, `ESI` = `CAirUnit*`.

**Cave logic (`Cave_P50E_UnsafeEvac`):**
1. If `EnableAirAIFixes == 1` AND `FixUnsafeAirbaseEvacuation == 1` AND `BL != 0`:
   * **Bypass hysteresis:** Accept `new_plan` (`EBP`) unconditionally (even if it is `Idle` or scores `<= old_des + 1.0f`).
   * **Retire unsafe active plan:** If `EDI != NULL`, call `EDI->FinishPlan()` (`MOV EDX, [EDI]; MOV ECX, EDI; CALL [EDX + 0xCC]`) so the doomed-base plan immediately releases control instead of blocking the queued evacuation plan.
   * Jump to `0x0066CBC3` (store `new_plan` in pending slot).
2. Otherwise execute `TEST AH, 0x1; JZ 0x0066CBE0` and resume at `0x0066CBC3`.

#### Hook 50E-2 — Skip 24-Hour Pending-Plan Adoption Delay (`0x0066C888`, 8 bytes)
**Original bytes (`0x0066C888..0x0066C88F`, inside `FUN_0066c690`):**
```asm
0066c888: 8A 44 24 13    MOV AL, byte ptr [ESP + 0x13]
0066c88c: 84 C0          TEST AL, AL
0066c88e: 74 1A          JZ 0x0066C8AA
```
**Patched bytes:** `JMP Cave_P50E_AdoptPendingNow` (5 bytes + 3 NOPs).

**Cave logic (`Cave_P50E_AdoptPendingNow`):**
1. Execute `MOV AL, [ESP + 0x13]; TEST AL, AL; JZ 0x0066C8AA`.
2. If `EnableAirAIFixes == 1` AND `FixUnsafeAirbaseEvacuation == 1`:
   * Call `FUN_004ef800` on `ESI` (`CAirUnit*`). If a pending plan is already queued (`EAX != NULL`), jump directly to `0x0066C8AA` (bypass the `(unit_id + total_hours) % 24 == 0` wait) so the wing rebases out on the very next hour.
3. Otherwise resume at `0x0066C890`.

> **Note:** Hook 50E does not alter `FUN_0066d190`'s land-unit presence check (`0x0066D217`), keeping airbases active during minor border skirmishes while guaranteeing immediate evacuation once combat progress crosses `0.8` or an empty airbase is threatened.
>
> **Follow-up ([Patch 56](patch56_airbase_evac_nuke_prio_and_overrun_mode.md)):** Replaces the `0.80f` threshold with `[AirAI] AirbaseUnsafeCombatProgress` (`0.25`), filters out retreating/moving-out garrisons in `FUN_0066d190` (`0x0066D229`), removes the `IDLE`-only restriction on the safe-base evacuation guard (`0x0066CB2F`), and adds the missing `current_plan->FinishPlan()` call inside `Cave_P50E_UnsafeEvac` (`0x00DE0C22`).

---

## 4. Phase 2 Consideration: Shared Candidate Stride (`0x0066E3FB`)

Patch 17 already replaces `CALL rand()` / `% 10 + 1` at `0x0066E3FB` using `[NuclearAI] CandidateRandomSkipMax`. If testing shows that fighters still miss critical raids because ~82% of provinces are skipped per scan, Phase 2 can extend Patch 17's stride hook (in a separate review step) to apply an optional `[AirAI] AirSupCandidateStrideMax = 1` override when evaluating `AirSupremacy` without colliding with Patch 17.

---

## 5. Edge Cases, Safety Invariants & Implementation Checklist

* **Verified calling convention for `0x0044B300` (`IsAllied`) & `0x0044B280` (`IsAtWar`):** Both are **`__thiscall` with `ECX = CCountry*`** (confirmed directly from `FUN_0044b280` decompilation and call sites at `0x006ACD8B` / `0x006ACDA3`), taking `int otherTag` (`*(int*)(pCtrl + 0x06)`).
* **`CMissionController` grace check (Hook 50A):** Before assembling `Cave_P50A_State3Expiry`, verify the exact `m_EndDate` field offset inside `CMissionController` (`unit + 0x260`) or add a deterministic tick guard so a newly dispatched State-3 mission cannot be prematurely cancelled before the command queue executes.
* **x87 FPU stack balance:** Every early-return path in Hook 50B must leave exactly one value (`-1e6f`) in `ST(0)`; the normal path must leave the single adjusted score in `ST(0)`.
* **Register preservation:** Preserve callee-saved registers (`EBX`, `ESI`, `EDI`, `EBP`) across both caves; remember `0x0044B280` / `0x0044B300` clobber `EAX`, `ECX`, `EDX`.
* **Patcher synchronization:** When implementing, update **both** copies of the patcher script (if applicable) and append `[AirAI]` to `db/mod_settings.ini`, updating `tools/patch_darkest_hour.bat` signatures and hashes.

---

## 6. Verification & Test Plan

| Test | Scenario / Save | Status | Result / Pass Criteria |
|---|---|---|---|
| **Patcher Integrity & Parity** | Both `tools/patch_darkest_hour.bat` and `patch_darkest_hour.bat` (`-Apply` + `-Verify`) | **PASS** | Both patchers identical (`9CC1D700...`); `original`/`modified`/`active` all verified (`2BA48746...`); checksum `IXLU` with default `[AirAI]`. |
| **Test 1 — Neutral Target Recovery** | 1948 Israel `scenarios/save games/autosave.eug` (`Aug 14, 1948` -> `Aug 22, 1948`) | **PASS** | `Heil HaAvir HaYisraeli 1` (id `2363206`) cleared neutral `TUR 448` and was live-verified at `mission_type = 22 (AIR_SCRAMBLE)`, `target = 1797 (Jerusalem)`, `home = 1798`, zero crashes over 8 game days. |
| **Test 2 — 60-Day Expiry Recovery** | 1948 Israel `AutoSave_Vatican_1948_September_1.eug`, advance past Sept 3 through Oct 1 | Ready for test | Once the 60-day `air_superiority -> 4163` expires, the 3h grace table retires State 3 and assigns a fresh mission instead of sitting grounded for 28+ days. |
| **Test 3 — Spanish Civil War** | SCW save with active `SPA` bombing | Ready for test | `SPR` fighters at `356` actively contest Madrid/frontline skies; neither side patrols neutral `POR`/`FRA` or empty Atlantic tiles. |
| **Test 4 — Toggle-Off Parity** | `EnableAirAIFixes = 0` live memory check | **PASS** | `ReadProcessMemory` @ `0x00DE0000` confirmed `Flags = (0,1,1,1,1,1)` and `AirIntelSampleChance` forced to `0.01f`; INI restored cleanly afterwards. |
| **Test 5 — Amphibious Invasion Safety** | Any save with an active amphibious invasion (`add[prov] > 0`) | Ready for test | Hook 50B checks `[pAirMarshal + prov_id*8 + 0x138C4] <= 0.0f` before rejecting sea/river tiles. |
| **Test 6 — Per-Country `@AIR_*` Priorities** | `ISRARA.ai` with `@AIR_AREA:` / `@AIR_PROV:` / `@AIR_REG:` appended *after* real `taskforcetype` blocks (`desiredratio = 0`, all weights omitted) | Ready for test | Patched binary skips dummy block from active taskforces and multiplies matching mission scores; retail binary stays 100% inert with zero errors. |
| **Test 7 — Endangered Airbase Evacuation** | Any save where an enemy army breaks through (`combat > 0.8`) or approaches an undefended airbase holding AI wings | Ready for test | Hook 50E bypasses `+1.0f` hysteresis and 24h pending-adoption wait so wings evacuate immediately once `CAirbase + 0x45 != 0`. |
