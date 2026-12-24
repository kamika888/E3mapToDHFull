# Patch 30: Invasion AI Sizing, Pre-Assault Odds, CAdmiralAI Transport Guard, Patch 22 Fix & Silent-Cancellation Audit Logging

**Status:** Implemented, Built & Verified (`.mod` `0x00DD7400..0x00DD848F`, `4,240` bytes, `Darkest Hour.exe SHA256 = F6F3ABD095740B96137BF814D5443FDA396F8C5A4326FF755679AC8B9A81044D`)  
**Target Binary:** `Darkest Hour.exe` (Darkest Hour v1.05.2, Base `0x00400000`, Checksum `TENE`, built on top of Patches 1-29)  
**Scope:** Five `.text` hooks (`0x00692C31`, `0x006A1040`, `0x00692220`, `0x0069F9F4`, `0x006618C9`) + 1 five-byte INI chain jump in `.mod` (`0x00DD7257`), code/data block at `0x00DD7400..0x00DD848F` (`4,240` bytes of `7,380` free bytes in `.mod` `0x00DD732C..0x00DD8FFF`), reusing Patch 22, Patch 24, and STEM helpers.

---

## Executive Summary

Investigation of Japan's 1937-1939 China invasions identified three separate Invasion AI defects:

1. **Patch 22 `InvasionMinGarrisonRatio` Overcount (`local_78`)**: `CMilitaryAI::UpdateInvasions` (`0x006927D0`) reads the raw count of divisions in candidate list `local_a0` into `[ebp - 0x74]` (`local_78`) before Patch 22's garrison floor blocks conscription. Whenever `localRegular > floor`, every army in that `CArea` enters `local_a0` and inflates `local_78` by `floor` per `CArea`, triggering immediate same-day initialize/abort loops (`assigned * 2 < needed`; 12 loops for Japan in Sept 1937).
2. **Silent Invasion Cancellations Missing from `invasions.txt`**: Vanilla only calls `FUN_0068f420` (`invasions.txt` logger) at 4 call sites (1 initialization + 3 aborts). All other `CInvasionAI::RemoveUnit` (`0x006A1040`) callers and Patch 11's external AI takeover (`0x00DCA870`) silently clear staging/target fields without logging, leaving dangling `"initializing invasion ..."` entries.
3. **Oversized `CalculateInvasionDivisionsNeeded` (`FUN_00692220`)**: Hardcoded 500 km full-weight radius (`5.0`), 100% weighting of distant/adjacent-area enemies already pinned on active land fronts, and blind division counting (ignoring massive `GDE`, `soft_attack`, and effective `max_org` disparities such as 1939 `CHI` vs `JAP`) routinely demand 36-70 divisions for an undefended beach/island like `Qiongshan (1321)`.

Patch 30 resolves all three with minimal binary changes and exposes full configuration under `[AI]` in `db/mod_settings.ini`, with exact vanilla toggles.

---

## Verified Root Cause Analysis

### 1. Patch 22 `local_78` Overcount (`CMilitaryAI::UpdateInvasions` @ `0x006927D0`)
- At `0x00692C2B..0x00692C3B`:
  - `lea ecx, [ebp - 0x9c]; call 0x00527B40` (`CLandArmyList::GetTotalDivisions`) sums raw division counts across all `CLandArmy*` nodes in `local_a0` (`[ebp - 0x98]`).
  - `mov [ebp - 0x74], eax` (`local_78`) stores that total, which is subsequently read at `0x00692E36`, `0x006933C6`, and `0x006933F5` to gate candidate target viability and total invasion feasibility.
- Patch 22's `Cave_InvasionScoreAdjust` (`0x00DD5E5A`) only rejects armies when `localRegular <= floor`; if `localRegular > floor`, every army in that `CArea` enters `local_a0`, inflating `local_78` by the protected garrison floor per `CArea`.
- `Cave_InvasionAssignLoop` (`0x00DD5EE1`) then enforces the floor per `CArea` and assigns fewer divisions than `needed`, causing immediate abort loops.

### 2. Silent Invasion Cancellations (`CInvasionAI::RemoveUnit` @ `0x006A1040`)
- `FUN_0068f420(const char* fmt, ...)` is a `cdecl` variadic `vfprintf` logger using `FILE*` at `0x00D123A0` (`invasions.txt`), prepending `"YYYY-MM-DD : "` and appending `"\n"`.
- Cross-referencing all `call 0x0068F420` sites in `.text` confirms vanilla logs only 4 places:
  - `0x00693959`: `"<Country> initializing invasion of <Target> with <Assigned> (<Needed>) divisions from <Port>."`
  - `0x0069E7E1`: `LaunchInvasion` abort (`0x0069E76D` -> ret `0x0069E773`).
  - `0x0069F07E`: `total_divs * 2 < needed || !IsAtWar || !CanSeaReach` abort (`0x0069F008` -> ret `0x0069F00E`).
  - `0x0069F637`: insufficient transports at staging (`0x0069F5BE` -> ret `0x0069F5C4`).
- Every removal of a land army from `CInvasionAI` funnels through `CInvasionAI::RemoveUnit` (`0x006A1040` / `vtable[+0x1AC]`), including Patch 11's external AI takeover (`0x00DCA870 -> call 0x006A1040` -> `ret 0x00DCA87D`).
- The remaining callers (e.g. `0x0069E943` no transports, `0x0069EC38` target unreachable at sea, `0x0069DBDC` straggler at launch, `0x0069F856` friendly/garrison/stale, `0x0069F99C` cannot unload, `0x0069FE6A` retreating/low org/bad odds, `0x006A0156`/`0x006A017C` no embark port/path fail, `0x006A089A`/`0x006A08F7` low org/inland stationary, `0x006A1648` low org at staging, `0x0069D6E5` arrival cleanup, `0x006A1DBD` successful beach unload, and `0x00DCA87D` external steal) clear `[pArmy + 0x294]` (`staging_port`), `[+0x298]` (`target_prov`, via Patch 19 Hook D at `0x00DD4A44`), and `[+0x29C]` (`bIsAttack`) with no `invasions.txt` entry.

### 3. Oversized `CalculateInvasionDivisionsNeeded` (`FUN_00692220`)
- Disassembly confirms `FUN_00692220(CMilitaryAI* this, CProvince* pTargetProv)` has only **3 callers** in `.text`:
  - `0x00692FBD` (target scoring in `UpdateInvasions`),
  - `0x006933AF` (division assignment in `UpdateInvasions`),
  - `0x0069EFC6` (mid-staging abort check in `CInvasionAI::Update`).
- Vanilla runs two passes:
  - **Pass 1 (`pTargetProv->CArea` provinces `[+0x2C]`)**: sums enemy divisions (`[+0xEC] * 0.01`, garrison `== 9` at `0.5x` on target / `0x` elsewhere, militia `== 11` at `0.5x`) weighted by `2.0x` on target, `1.0x` on adjacent provinces (`0x004E7970`), and `0.33333334 * min(1.0, 5.0 / dist)` on the rest of `CArea`.
  - **Pass 2 (adjacent `CArea`s `[+0x3E]`)**: friendly/allied areas bordering `pTargetProv->CArea` credit `0.5 * min(1.0, 5.0 / dist) * div_count`; hostile areas add `0.25 * min(1.0, 5.0 / dist) * divs`.
  - **Final**: `max(round(total_need - credit), round(local_floor))`, clamping `1..2 -> 3` and `< 1 -> 1`.
- Why vanilla oversizes:
  1. `0x0044A9C0` returns distance in 100 km units (`0x0066EEFD` scales by `100.0`), so `5.0` (`[0x007E3848]`) treats everything within **500 km** at 100% weight -- sweeping in huge inland stacks on the dense E3 map (`Guangdong` has 21 provinces, bordering `Jiangxi` with 62 Chinese divisions, `Guangxi`, `Hunan`, etc.).
  2. Distant/adjacent-area enemy divisions already committed to active fronts are counted identically to free reserves.
  3. Aside from a flat `0.5` militia multiplier, division combat power and `GDE` are ignored. In `autosave3.eug` (`1939-11-09`), `JAP` (`GDE = 1.10`, INF `SA = 9.8`, EffMaxOrg `~64.1`) faces `CHI` (`GDE = 0.17`, INF `SA = 7.5` / MIL `SA = 3.3`, EffMaxOrg `~27.8`), making a Japanese infantry division worth several Chinese divisions in combat.

### 4. Unscaled Pre-Assault Beach Odds Check (`CInvasionAI::Update` @ `0x0069F9F4..0x0069FAE8`)
- Discovered during live Oct 1939-Feb 1940 testing (`invasions.txt` + autosaves): Japan repeatedly staged and launched `3` divisions against `Jiangmen (1317)` only to abort off the coast 4-6 days later at `0x0069FE6A`.
- `Jiangmen (1317)` was held by `3-5` weak Chinese divisions (`1` INF `SA=8` + `3-4` MIL `SA=3-4`, `CHI GDE = 0.17`, `EffMaxOrg = 28`). While `FUN_00692220` (`Hook 3`) correctly sized the landing force at `3` Japanese divisions (`~0.9-1.1` JAP-equivalent defenders), `CInvasionAI::Update` (`0x0069F9F4..0x0069FAE8`) summed **raw division count** on the beach (`3.0-5.0`, with no `GDE`, `soft_attack`, `max_org`, `strength`, or militia scaling), scaled by `(1.0 + coastal_fort * 0.1)`, and aborted (`0x0069FAE3: je 0x0069fe5e -> 0x0069FE64`) whenever `def * (1 + fort * 0.1) >= atk_divs`.
- Aligning `0x0069F9F4` with Patch 30's division quality model (`Hook 4`) keeps both invasion planning and beach assault execution consistent.

### 5. `CAdmiralAI` Hijacking Loaded / Pure-Transport Fleets (`0x00661870..0x00661914`)
- Diagnosed via live `x32dbg` breakpoints on `CancelDisembark` (`0x0051FCF0`) and `CSubAI::MoveUnit` (`0x006AAFF0`): while Japan's loaded transport fleet (`0x696BAA60`) sat stationary in `Hainan Strait (2158)` disembarking into undefended `Jiangmen (1317)` (and earlier `Xiamen (1247)` from `Taiwan Strait (2263)`), `CAdmiralAI` (`0x00661870..0x00661914`, `"NAVAL: %s sends %s to attack enemy fleets at %s."`) spotted an enemy fleet in adjacent `Luzon Strait (5713)`.
- Because `0x00661879..0x006618C7` only checked `IsNavalUnit`, owner tag, not in combat, not retreating, and not moving -- **never** checking `HasEmbarkedUnits` (`0x005177F0`) or transport-ship count (`0x00516CC0`) -- `CAdmiralAI` ordered the unarmed, loaded invasion fleet to move into `5713` to attack the enemy fleet.
- Vanilla (`0x0051FC74..0x0051FCF7 -> 0x0051BBD0`) immediately cancels all embarked units' amphibious disembarkation as soon as their carrying transport fleet begins moving, and `CInvasionAI` (`0x0069FC48`) then pulls the fleet back to `2158`, creating an infinite cancel/restart loop every few hours.

---

## Verified Engine Offsets & Existing Helpers Reused

All offsets below were verified in `Darkest Hour_original.exe` / `Darkest Hour.exe` and live memory:

- **Patch 22 (`.mod`)**:
  - `0x00DD5A00`: `float InvasionMinGarrisonRatio`
  - `0x00DD5D6C`: `fn_P22_GetAreaFloor(eax = CArea*) -> eax = floor`
  - `0x00DD5DD2`: `fn_P22_CountAreaGarrisonDivs(eax = CGarrisonAI*, ecx = CArea*) -> eax = count`
  - `0x00DD5E2E`: `fn_P22_CountMarines(ecx = CLandArmy*) -> eax = count`
  - `[ebp - 0x14]` = `CMilitaryAI*`, `[pMilitaryAI + 0x7A]` = `CGarrisonAI*`.
- **Patch 24 & Patch 29 INI Chain (`.mod`)**:
  - `0x00DD6380`: `fn_P24_ReadFloatINI(eax = key, edx = dst_float*)`
  - `0x00DD63BB`: `fn_P24_ReadIntINI(eax = key, edx = dst_int*)`
  - `0x00DD7257`: Patch 29 tail `jmp 0x00DCB0C0`.
- **`CDivision` / `CLandDivision`** (verified on live memory `0x65547790` + Ghidra `0x004FF540`, `0x004FD510`, `0x005045E0`):
  - `+0xEC` (`float`): `m_fStrength` (`0.0..100.0`)
  - `+0xF4` (`float`): `m_fOrganization` (unused for sizing -- see Regression Audit)
  - `+0xF8` (`float`): `m_fBaseMaxOrg`
  - `+0x134` (`int`): `m_nType` (`0` = infantry, `9` = garrison, `11` = militia)
  - `+0x155` (`uint8`): `m_bDestroyed` (`!= 0` skipped)
  - `+0x2DC` (`float`): `m_fSoftAttack` (runtime effective value incl. brigades & techs)
  - `0x004FD510`: `CDivision::GetEffectiveMaxOrg()` (`__thiscall`, returns `float` in `ST(0)` = `[+0xF8] * country_org_factor * GetUnitModifier(2)`)
  - `0x005045E0`: `CDivision::GetOriginalCountry()` (`__thiscall`, returns `CCountry*` in `eax`, handles expeditionary forces, fallback `[0x00D0CA90]`).
- **`CCountry`**:
  - `+0x06` (`int`): Country tag
  - `+0x0E`: Name string container (`vtable[+0x0C]` -> `const char*`)
  - `+0x4508` (`ListNode*`): Country land armies list head
  - `+0xE30A` (`float`): `ground_def_eff` (`GDE`).
- **`CLandArmy`**:
  - `+0x0C` (`int`): Current province ID
  - `+0x22`: `CDivisionList` (`vtable[+4]` -> `GetCount()`)
  - `+0x26` (`ListNode*`): Head of child `CDivision*` list
  - `+0x128` (`uint32`): Active combat count (`> 0` = in combat)
  - `+0x1F4` (`void*`): `m_pAIController` (`vtable[+0xFC]()` returns `1` for `CFrontAI`, `0` for `CInvasionAI`/`CGarrisonAI`)
  - `+0x248` (`CCountry*`): Owning/controlling country
  - `+0x294` (`int`): `staging_port` province ID (`0` if non-attack transport)
  - `+0x298` (`int`): `target_prov` province ID
  - `+0x29C` (`uint8`): `bIsAttack` (`1` = amphibious invasion, `0` = peaceful transport).
- **`CFrontAI`**:
  - `+0x20` (`uint8`): Active front flag (`== 0` inactive)
  - `+0x21` (`uint8`): Obsolete flag (`!= 0` stale)
  - `+0x9E` (`uint8`): Evaluated flag (`!= 0` active front evaluation).
- **`CProvince`**:
  - `+0x12` (`int`): Province ID
  - `+0x254` (`int`): Terrain (`8` = Sea, `9` = Ocean)
  - `+0x290` (`int`): Neighbor count
  - `+0x298` (`void*`): Neighbor array (`12` bytes/entry: `+0x00` neighbor ID, `+0x04` connection type `4` = impassable)
  - `+0x3D8` (`CCountry*`): Controller
  - `+0x482` (`CArea*`): Containing area
  - Province array base `[0x00AB27B4]`, stride `0x4B2` bytes.
- **Engine Helpers**:
  - `0x0044A9C0`: `GetProvinceDistance(id1, id2) -> ST(0)`
  - `0x0044B280`: `CCountry::IsAtWar(pThis, targetTag) -> al` (`__thiscall`)
  - `0x004E7970`: `CProvince::IsAdjacent(pProv, otherId) -> al` (`__thiscall`)
  - `0x004E9370`: `GetProvinceById(id) -> CProvince*` (`__cdecl`)
  - `0x0051B230`: `CLandArmy::GetProvince(pArmy) -> CProvince*` (`__thiscall`, also pushed stack convention in some callers -- check call convention carefully: `0x0051B230` uses `ecx = this`, zero stack args!)
  - `0x00527B40`: `CLandArmyList::GetTotalDivisions() -> eax` (`__thiscall`, `ecx = &list`)
  - `0x0068F420`: `LogInvasion(fmt, ...)` (`__cdecl` variadic).

---

## Architecture & Memory Map (Patch 30)

Placed in the unused tail of `.mod` starting at **`0x00DD7400`** (file offset **`0x00492400`**; `7,380` bytes free from `0x00DD732C` to `0x00DD8FFF`, estimated size `~1.8 KB`).

### 1. Data Block (`0x00DD7400..0x00DD753F`)

| VA | Type | Default | INI Key (`[AI]`) | Notes / Vanilla Fallback |
|---|---|---|---|---|
| `0x00DD7400` | `u32` | `1` | `LogSilentInvasionAborts` | `0` = vanilla; `1` = log 1 line when full invasion silently cancelled |
| `0x00DD7404` | `u32` | `1` | `EnableSmartInvasionSizing` | `0` = exact vanilla `FUN_00692220` |
| `0x00DD7408` | `f32` | `0.25` | `InvasionFrontCommittedWeight` | Weight for distant/adjacent-area enemies on active fronts (`1.0` = vanilla) |
| `0x00DD740C` | `f32` | `0.50` | `InvasionGDEWeight` | Exponent on `DefOrigGDE / AtkGDE` (`0.0` = vanilla) |
| `0x00DD7410` | `f32` | `0.50` | `InvasionSoftAttackWeight` | Exponent on `DefSoftAttack / AtkInfAvgSoftAttack` (`0.0` = vanilla) |
| `0x00DD7414` | `f32` | `0.35` | `InvasionMaxOrgWeight` | Exponent on `DefEffMaxOrg / AtkInfAvgEffMaxOrg` (`0.0` = vanilla) |
| `0x00DD7418` | `f32` | `0.333` | `InvasionSameAreaWeight` | Pass 1 distant-province weight (exact vanilla `0.333`) |
| `0x00DD741C` | `f32` | `0.25` | `InvasionAdjAreaWeight` | Pass 2 hostile adjacent-area weight (exact vanilla `0.25`) |
| `0x00DD7420` | `f32` | `5.0` | `InvasionDistanceScale` | Distance scaling numerator `min(1.0, scale / dist)` (exact vanilla `5.0`) |
| `0x00DD7424` | `u32` | `0` | `InvasionMaxDivisions` | Optional upper cap (`0` = uncapped/vanilla) |
| `0x00DD7430..` | `ascii` | - | Key names + log strings | Format string `"%s silently aborted invasion of %s from %s (%s, 0x%08X)."` + reason strings + float clamp constants |

### 2. INI Init (`Cave_P30_InitINI`)
- Re-chains Patch 29's tail at `0x00DD7257` (`jmp Cave_P30_InitINI`).
- Calls `fn_P24_ReadIntINI` (`0x00DD63BB`) and `fn_P24_ReadFloatINI` (`0x00DD6380`) for all 10 keys above under `[AI]`, then exits via `jmp 0x00DCB0C0`.

### 3. Component 1 -- `Hook 1` @ `0x00692C31` (5 bytes -> `call Cave_P30_CountAssignableDivs`)
- Displaced bytes: `e8 0a 4f e9 ff` (`call 0x00527B40`, `ecx = &local_a0`, head at `[ecx + 4]`).
- Fast path: if `[0x00DD5A00] <= 0.0` (`InvasionMinGarrisonRatio == 0`), tail-jump directly to `0x00527B40`.
- Otherwise, reserves a compact **128-slot** stack table (`128 * 16 = 2048` bytes; `< 4 KB` Windows stack page limit -- see Regression Audit) storing `(CArea* area, u32 garr_reg, u32 garr_marines, u32 unass_reg)` per distinct `CArea*`, plus `total_marines`:
  1. Walks `local_a0` (`[ecx + 4]` linked list). For each army `esi`:
     - Calls `[esi + 0x22]->vtable[+4]` (`div_count`) and `fn_P22_CountMarines` (`0x00DD5E2E`, `mar_count`).
     - Adds `mar_count` to `total_marines`. Let `reg = div_count - mar_count`.
     - Looks up `pArea = ([0x0051B230(esi)] + 0x482)`. If `pArea == NULL`, adds `reg` directly to `unconstrained_reg` (matches `0x00DD5F32`/`0x00DD5F40` which skip floor gating when `pArea == NULL`).
     - Inserts/updates `pArea` slot: if `[esi + 0x1F4] == [pMilitaryAI + 0x7A]` (`pGarrisonAI`), adds `reg` to `garr_reg` and `mar_count` to `garr_marines`; else adds `reg` to `unass_reg`. (If > 128 distinct `CArea*`s are seen, cleanly falls back to `0x00527B40`.)
  2. Iterates populated `CArea` slots and mirrors `Cave_InvasionAssignLoop` (`0x00DD5F4D..0x00DD5FC0`) 1:1:
     - `floor = fn_P22_GetAreaFloor(eax = pArea)` (`0x00DD5D6C`).
     - `garr_total_divs = fn_P22_CountAreaGarrisonDivs(eax = pGarrisonAI, ecx = pArea)` (`0x00DD5DD2`).
     - Per-area headroom for armies in `local_a0`: `avail = max(0, (garr_total_divs + unass_reg) - garr_marines - floor)`.
     - Adds `min(garr_reg + unass_reg, avail)` to `assignable_reg`.
  3. Returns `eax = total_marines + assignable_reg` into `[ebp - 0x74]` (`local_78`).

### 4. Component 2 -- `Hook 2` @ `0x006A1040` (6 bytes -> `jmp Cave_P30_LogSilentRemoveUnit; nop`)
- Displaced bytes: `8b 81 b0 00 00 00` (`mov eax, [ecx + 0xB0]`).
- Original continuation trampoline `Cave_P30_OrigRemoveUnit` executes `mov eax, [ecx + 0xB0]; jmp 0x006A1046` (which finishes at `0x006A1076: ret 4`, including Patch 19 Hook D at `0x006A1061`).
- Wrapper logic (`Cave_P30_LogSilentRemoveUnit`):
  1. Fast bypass (`jmp Cave_P30_OrigRemoveUnit`) if:
     - `[0x00DD7400] == 0` (`LogSilentInvasionAborts == 0`), OR
     - `[pArmy + 0x29C] == 0 && [pArmy + 0x294] <= 0` (ordinary peaceful sea-transport, not an amphibious invasion), OR
     - `ret_addr` (`[esp + 0]`) matches one of the **already-logged vanilla abort sites**:
       - `0x0069E773` (`LaunchInvasion` abort -> logs at `0x0069E7E1`)
       - `0x0069F00E` (`total * 2 < needed` / peace / unreachable abort -> logs at `0x0069F07E`)
       - `0x0069F5C4` (transports `< at_staging/3 + 1` abort -> logs at `0x0069F637`)
     - OR `ret_addr == 0x006A1DBD` (normal fleet unload upon reaching beach -- NOT a cancellation), OR
     - `target_prov > 0 && [pArmy + 0x0C] == target_prov` (army already landed on/captured the invasion target -- NOT an abort).
  2. Snapshots `staging_port = [pArmy + 0x294]`, `target_prov = [pArmy + 0x298]`, `pCountry = [pInvasionAI + 0x0A]`, `loc_prov = [pArmy + 0x0C]`, and `is_steal = (ret_addr == 0x006AA035)` **before** removal. When `ret_addr == 0x006AA035` (`CSubAI::AddUnit`), unwraps `[esp + 0x28]` to extract the **outer AI caller VA** that actually claimed the army.
  3. Calls `Cave_P30_OrigRemoveUnit` via internal `call` (`ecx = pInvasionAI`, `push pArmy`) so `[pInvasionAI + 0xB4]`, mission state, and Patch 19 Hook D are completely finalized.
  4. Scans remaining list `[pInvasionAI + 0xB4]` for any surviving army on the same invasion: when `staging_port > 0`, matches `staging_port` (regardless of `bIsAttack`, eliminating per-division spam when staging units are reassigned); when `staging_port <= 0` (launched), requires `bIsAttack != 0` and `target_prov`.
  5. Only if `remaining == 0` (entire invasion silently cancelled):
     - Maps caller VA (unwrapped outer caller for `0x006AA035`) to reason string:
       - `0x0069E943`: `"no transports"`
       - `0x0069EC38`: `"target unreachable at sea"`
       - `0x0069DBDC`: `"straggler left behind at launch"`
       - `0x0069F856`: `"target no longer hostile/stale"`
       - `0x0069F99C`: `"cannot unload at target"`
       - `0x0069FE6A`: `"beach odds/low org abort"`
       - `0x006A0156`, `0x006A017C`: `"no embark port or path failed"`
       - `0x006A089A`, `0x006A08F7`: `"low org or inland stationary"`
       - `0x006A1648`: `"low org at staging"`
       - `0x00DCA87D`: `"reassigned to another AI"`
       - `0x00689AC2`, `0x00689E6A` (via `0x006AA035`): `"reassigned to Front AI"`
       - `0x0068EE3C`, `0x0068EE8A`, `0x0068EE9A` (via `0x006AA035`): `"reassigned to Garrison AI"`
       - `0x00697CD9`, `0x00697D65`, `0x00697E13` (via `0x006AA035`): `"reassigned to Military AI"`
       - `0x0069F171`, `0x006A1032`, `0x006A1206` (via `0x006AA035`): `"reassigned within Invasion AI"`
       - Fallback: `"reassigned to another AI"` if `is_steal == 1`, else `"other"`.
     - Resolves country name (`[pCountry + 0x0E]->vtable[+0x0C]()`, fallback `"?"`), target name (`[0x004E9370(target)]->vtable[+0x0C]()`, fallback `"none"`), and location/port context:
       - `staging_port > 0`: uses `"%s silently aborted invasion of %s from %s (%s, 0x%08X)."` with `<StagingPort>`.
       - `staging_port <= 0`: uses `"%s silently aborted invasion of %s at %s (%s, 0x%08X)."` with `"sea"` if `loc_prov <= 0` else `<CurrentProv>`.
     - Calls `FUN_0068f420` (`call 0x0068F420`) **directly** with the chosen static format literal and 5 arguments, then cleans stack cleanly.

### 5. Component 3 -- `Hook 3` @ `0x00692220` (6 bytes -> `jmp Cave_P30_CalcInvasionDivsNeeded; nop`)
- Displaced bytes: `55 8b ec 83 ec 28` (`push ebp; mov ebp, esp; sub esp, 0x28`).
- Toggle fallback: if `[0x00DD7404] == 0`, executes `push ebp; mov ebp, esp; sub esp, 0x28; jmp 0x00692226` (zero overhead exact vanilla).
- **Step A -- Attacker Baseline (computed once at entry)**:
  - `atk_GDE = clamp([pAttacker + 0xE30A], 0.05, 5.0)`.
  - Walks `pAttacker`'s land armies at `[pAttacker + 0x4508]` (and child divisions `[pArmy + 0x26]` with `[pDiv + 0x155] == 0`):
    - Averages `m_fSoftAttack` (`[pDiv + 0x2DC]`) and `CDivision::GetEffectiveMaxOrg()` (`0x004FD510`) across all attacker `type == 0` (infantry) divisions.
    - Fallback 1: if attacker has 0 infantry divisions, averages over all alive non-garrison (`type != 9`) land divisions.
    - Fallback 2: if still 0 divisions or baseline <= epsilon, uses `(atk_inf_SA = 10.0, atk_inf_MaxOrg = 50.0)`.
    - Clamps `atk_inf_SA >= 1.0` and `atk_inf_MaxOrg >= 10.0`.
- **Step B -- Helper `fn_P30_DivQualityFactor(pDiv, bOnTarget)`**:
  - Skips dead divisions (`[pDiv + 0x155] != 0`).
  - `base = clamp([pDiv + 0xEC], 0.0, 100.0) * 0.01`.
  - Type `== 9` (garrison): `base *= (bOnTarget ? 0.5 : 0.0)`. (If `0.0`, early return `0.0`.)
  - **No hardcoded `0.5` militia factor** -- organic quality scaling via:
    1. `gde_f`: if `InvasionGDEWeight > 0`, `def_GDE = clamp([GetOriginalCountry(pDiv) + 0xE30A], 0.05, 5.0)`, `gde_f = pow_clamped(def_GDE / atk_GDE, InvasionGDEWeight, 0.20, 2.00)`.
    2. `sa_f`: if `InvasionSoftAttackWeight > 0`, `def_SA = max([pDiv + 0x2DC], 0.5)`, `sa_f = pow_clamped(def_SA / atk_inf_SA, InvasionSoftAttackWeight, 0.25, 2.00)`.
    3. `mo_f`: if `InvasionMaxOrgWeight > 0`, `def_MO = max(GetEffectiveMaxOrg(pDiv), 5.0)`, `mo_f = pow_clamped(def_MO / atk_inf_MaxOrg, InvasionMaxOrgWeight, 0.30, 1.80)`.
    4. `q = clamp(gde_f * sa_f * mo_f, 0.15, 2.50)` (skipping `pow` calls cleanly when weight `<= 0.0`).
  - Returns `base * q`.
- **Step C -- Helper `fn_P30_IsArmyFrontCommitted(pArmy, pProv)`** (called **only** in Pass 1 distant ring and Pass 2 hostile adjacent areas; **never** on target or target-adjacent provinces):
  - Returns `1` (`apply InvasionFrontCommittedWeight`) if ANY of:
    1. `[pArmy + 0x128] > 0` (army is currently in active combat), OR
    2. `pAI = [pArmy + 0x1F4]` is non-null AND `pAI->vtable[+0xFC]() != 0` (`IsFrontAI()`) AND `[pAI + 0x20] != 0` AND `[pAI + 0x21] == 0` AND `[pAI + 0x9E] != 0` (active evaluated front), OR
    3. Province `pProv` has at least one passable land neighbor `pNbr` (`conn_type != 4` in `[pProv + 0x298]`, `terrain < 8` at `[pNbr + 0x254]`, `pNbrCtrl = [pNbr + 0x3D8] != NULL`) whose controller is at war with `[pArmy + 0x248]` (`0x0044B280`).
- **Step D -- Exact Two-Pass `CArea` Summation + Clamp**:
  - **Pass 1 (`pTargetProv->CArea` provinces)**:
    - Target province (`id == targetId`): adds `2.0 * div_q` to both `total_need` and `local_floor`.
    - Target-adjacent province (`0x004E7970`): adds `1.0 * div_q` to both `total_need` and `local_floor`.
    - Other province in `CArea`: per army `div_sum * (IsFrontCommitted ? InvasionFrontCommittedWeight : 1.0)`, scaled by `min(1.0, InvasionDistanceScale / dist) * InvasionSameAreaWeight`, added to `total_need`.
  - **Pass 2 (Adjacent `CArea`s `[pArea + 0x3E]`)**:
    - Friendly / allied `CArea` (`owner == attacker` or `allied && war-check` matching vanilla `0x0069240C..0x00692461`): for provinces bordering `pTargetProv->CArea`, keeps vanilla `0.5 * min(1.0, InvasionDistanceScale / dist) * raw_div_count` added to `friendly_credit` (`local_1c`). *(See Regression Audit: keeps attacker's own adjacent-front pinning symmetric or unpenalized.)*
    - Hostile `CArea`: per army `div_q_sum * (IsFrontCommitted ? InvasionFrontCommittedWeight : 1.0)`, scaled by `min(1.0, InvasionDistanceScale / dist) * InvasionAdjAreaWeight`, added to `total_need`.
  - **Final**: `res = max(round(total_need - friendly_credit), round(local_floor))`; `if (1 <= res <= 2) res = 3; if (res < 1) res = 1; if (InvasionMaxDivisions > 0 && res > InvasionMaxDivisions) res = InvasionMaxDivisions;`.

### 6. Component 4 -- `Hook 4` @ `0x0069F9F4` (6 bytes -> `jmp Cave_P30_CalcBeachDefenders; nop`)
- Displaced bytes: `8b 80 c2 01 00 00` (`mov eax, [eax + 0x1C2]` loading `pTargetProv->m_pUnitList`).
- Toggle fallback: if `[0x00DD7404] == 0` (`EnableSmartInvasionSizing == 0`), executes `mov eax, [eax + 0x1C2]; jmp 0x0069F9FA` (exact vanilla).
- When active:
  - Calls shared helper `fn_P30_CalcAttackerBaseline(pAttacker = [CInvasionAI + 0x0A])` (`0x00DD7E98`) to populate `[ebp - 0x24..-0x2C]` (`atk_GDE`, `atk_inf_SA`, `atk_inf_MaxOrg`).
  - Walks hostile land armies on `pTargetProv` (`IsLandArmy` + `IsAtWar`) and sums `fn_P30_DivQuality(pDiv, bOnTarget = 1)` across child divisions into vanilla's `[esp + 0x2C]` beach defender float (`def_sum`), then resumes at `0x0069FA4C` where vanilla applies `(1.0 + coastal_fort * 0.1)` and compares against total attacking divisions.

### 7. Component 5 -- `Hook 5` @ `0x006618C9` (6 bytes -> `jmp Cave_P30_AdmiralSkipTransports; nop`)
- Displaced bytes: `8b 56 22 8d 4e 22` (`mov edx, [esi + 0x22]; lea ecx, [esi + 0x22]`).
- Inside `CAdmiralAI`'s friendly fleet selection loop (`0x00661870..0x00661926`):
  - Calls `HasEmbarkedUnits(esi)` (`0x005177F0`): if `al != 0` (the fleet is carrying embarked land units), jumps to `0x00661920` to skip the fleet.
  - Calls `CountTransports(esi)` (`0x00516CC0`): if `eax > 0` (the fleet contains transport ships), compares transport count against total ship count (`[esi + 0x22]->vtable[+4]()`): if `transports == total_ships` (pure transport fleet), jumps to `0x00661920` to skip it; if it is a mixed fleet with combat escorts (`transports < total_ships` and empty of troops), resumes at `0x006618D2` with `eax = total_ships`.
  - If `CountTransports == 0`, restores `mov edx, [esi + 0x22]; lea ecx, [esi + 0x22]` and resumes at `0x006618CF`.

---

## Simulated Cross-Theater Quality & Force Sizing Projections (`autosave3.eug`, `1939-11-09`)

Measured live from `scenarios/save games/autosave3.eug`:
- `JAP`: `GDE = 1.10`, INF(70) `SA = 9.8`, EffMaxOrg `~64.1` | MIL(28) `SA = 4.6`, EffMaxOrg `~68.2`
- `CHI`: `GDE = 0.17`, INF(122) `SA = 7.5`, EffMaxOrg `~27.8` | MIL(248) `SA = 3.3`, EffMaxOrg `~27.8`
- `CHC`: `GDE = 0.62`, INF(5) `SA = 5.8`, EffMaxOrg `~33.7` | MIL(52) `SA = 1.3`, EffMaxOrg `~29.1`
- `GER`: `GDE = 1.13`, INF(105) `SA = 10.1`, EffMaxOrg `~58.3`
- `ITA`: `GDE = 0.82`, INF(26) `SA = 10.0`, EffMaxOrg `~49.4` | MIL(25) `SA = 4.9`, EffMaxOrg `~39.9`
- `ENG`: `GDE = 0.85`, INF(21) `SA = 10.8`, EffMaxOrg `~67.3`
- `SOV`: `GDE = 0.21`, INF(122) `SA = 6.5`, EffMaxOrg `~38.3`

| Matchup | `GDE_f` | `SA_f` | `MaxOrg_f` | `q` (`w = 0.50 / 0.50 / 0.35`) | Ratio (1 Atk : N Def) |
|---|---:|---:|---:|---:|---|
| `JAP` vs `CHI` INF | `0.39` | `0.87` | `0.75` | **`0.25`** | 1 : 4.0 |
| `JAP` vs `CHI` MIL | `0.39` | `0.58` | `0.75` | **`0.17`** | 1 : 5.9 |
| `JAP` vs `CHC` MIL | `0.75` | `0.36` | `0.76` | **`0.21`** | 1 : 4.8 |
| `ENG` vs `GER` INF | `1.15` | `0.97` | `0.95` | **`1.06`** | 1 : 0.9 |
| `ENG` vs `ITA` MIL | `0.98` | `0.68` | `0.83` | **`0.55`** | 1 : 1.8 |
| `GER` vs `SOV` INF | `0.43` | `0.80` | `0.86` | **`0.30`** | 1 : 3.3 |
| `USA` vs `JAP` INF | `1.10` | `0.95` | `1.02` | **`1.06`** | 1 : 0.9 |

With `InvasionFrontCommittedWeight = 0.25` and vanilla `5.0 / 0.333 / 0.25`:
- `JAP -> Qiongshan` (undefended, 1939 `CHI` fronts active): drops from **`25-70` -> `3-4`** divisions.
- `JAP -> Guangzhou` (3 `CHI` INF on beach, 4 adj): drops from **`34+` -> `5-7`** divisions.
- `ENG -> Normandy` (2 `GER` INF on beach, 3 adj, fronts active): adjusts from **`18` -> `~12`** divisions.

---

## Regression Audit & Risk Mitigations

A second engineering pass across all three hooks identified **9 concrete regression risks**, all mitigated in the design above:

1. **Patch 22 unassigned armies (`[esi + 0x1F4] != pGarrisonAI`) & garrison marines (`Hook 1`)**:
   - *Risk*: `local_a0` can contain both `CGarrisonAI`-owned armies and unassigned (`[+0x1F4] == 0`) or other non-garrison armies, and `fn_P22_CountAreaGarrisonDivs` counts marines too unless subtracted. Notice `Cave_InvasionAssignLoop` (`0x00DD5F8C`) only lets `CGarrisonAI` armies be shielded by `floor` (`avail = (garr_total - mar) - floor`), while non-`CGarrisonAI` armies in `local_a0` add `unass_reg` cleanly without triggering `garr_total` double counting.
   - *Mitigation*: `Hook 1` tracks `garr_reg`, `garr_marines`, and `unass_reg` separately per `CArea`, matching `Cave_InvasionAssignLoop` (`0x00DD5F4D..0x00DD5FC0`) bit-for-bit, and handles `pArea == NULL` identically.

2. **Stack guard-page safety for area table (`Hook 1`)**:
   - *Risk*: Allocating `>= 4096` bytes on the stack without calling `_chkstk` skips the Windows guard page and causes `STATUS_STACK_OVERFLOW` (exception `0xC00000FD`).
   - *Mitigation*: Cap the stack table at **128 entries x 16 bytes = `2,048` bytes** (`< 4096` bytes) + touch `[esp]` cleanly via standard `sub esp, 0x810`, falling back safely to `0x00527B40` only if a single empire has > 128 distinct `CArea`s in `local_a0` simultaneously.

3. **False-positive silent abort logs on successful landings (`Hook 2`)**:
   - *Risk*: `CInvasionAI::RemoveUnit` is also called at `0x006A1DBD` when an amphibious fleet unloads an army onto the target beach (mission succeeded!), and at `0x0069D6E5` when an army arrives in target province `[pArmy + 0x0C] == target_prov`. Logging those as `"silently aborted invasion"` would pollute `invasions.txt`.
   - *Mitigation*: Explicitly exclude `ret_addr == 0x006A1DBD`, exclude `[pArmy + 0x0C] == target_prov` when `target_prov > 0`, and check `(staging_port, target_prov)` together when counting remaining armies so two concurrent invasions aren't conflated.

4. **Format-string / buffer safety & invalid province IDs in logger (`Hook 2`)**:
   - *Risk*: Passing dynamic unit/country/province names into a `sprintf` buffer followed by `call 0x0068F420(buf)` can corrupt output if any name contains `%` or exceeds buffer size, and `[pArmy + 0x294]` / `[+0x298]` can be `0` or `-1` (`<= 0`). `0x004E9370(<= 0)` returns invalid/null memory.
   - *Mitigation*: Guard `prov_id > 0` before calling `0x004E9370`, fallback to `"none"`/`"?"`, and pass a **static format literal** `"%s silently aborted invasion of %s from %s (%s, 0x%08X)."` directly as arg0 of `0x0068F420` (`vfprintf` inside `0x0068F420` reads our `%s` args safely without `sprintf` intermediate expansion). Verify `0x004E9370` name retrieval (`vtable[+0x0C]`) matches `0x0069E796..0x0069E7B0`.

5. **Patch 19 Hook D (`0x00DD4A44`) interaction & trampoline stack safety (`Hook 2`)**:
   - *Risk*: `0x006A1061` jumps to Patch 19 Hook D (`0x00DD4A44 -> 0x00DD46E8`), which wipes Patch 19's `0xDD4020` table entry by `[esi]` and zeroes `[esi + 0x298]` before jumping to `0x006A1069`.
   - *Mitigation*: Calling `Cave_P30_OrigRemoveUnit` (`ret 4`) preserves Patch 19 Hook D execution completely untouched; snapshot `staging_port`, `target_prov`, `pCountry` before the call and inspect `[pInvasionAI + 0xB4]` only after it returns.

6. **Null controller / sea-zone neighbor dereference in `fn_P30_IsArmyFrontCommitted` (`Hook 3`)**:
   - *Risk*: Sea/ocean neighbors (`terrain == 8 || terrain == 9`) and impassable borders (`conn_type == 4`) have `[pNbr + 0x3D8] == NULL`. Calling `IsAtWar` (`0x0044B280`) on `NULL` crashes.
   - *Mitigation*: Require `conn_type != 4 && terrain < 8 && pNbrCtrl != NULL` before calling `0x0044B280`. Keep Pass 2 friendly-area lookup (`0x004C9F81` / `0x0044B280`) gated identically to vanilla (`0x006923EA..0x00692461`).

7. **Daily oscillation, `pow` NaN/domain hazards & FPU stack balance (`Hook 3`)**:
   - *Risk*: Using live `m_fOrganization` (`+0xF4`) would make `needed` swing hourly during battles/marches and trigger premature aborts at `0x0069EFC6` (`total_divs * 2 < needed`). Also `fyl2x`/`f2xm1` produces NaN if base `<= 0` or `f2xm1` input is outside `[-1, +1]`, and an unbalanced x87 stack leaks across calls.
   - *Mitigation*: Use `0x004FD510` (`GetEffectiveMaxOrg`) + `[+0x2DC]` (`m_fSoftAttack`) + `GDE` (all tech/doctrine-driven, stable across days); clamp every numerator/denominator (`GDE >= 0.05`, `SA >= 0.5`, `MaxOrg >= 5.0`) before division; compute $x^y = 2^{\text{frac}(y \log_2 x)} \times 2^{\text{int}(y \log_2 x)}$ using `fldcw` round-to-nearest/chop (`frndint` + `fsub` guarantees `|st0| <= 1.0` for `f2xm1`) + `fscale`; enforce `q >= 0.15` floor; verify FPU `ST` depth net delta = 0 on every branch via Capstone review.

8. **Strategic over-discounting & `CFrontAI` neutral-border edge case (`Hook 3`)**:
   - *Risk*: Discounting defenders *on* or *adjacent to* the beach, or discounting static coastal garrisons (e.g., German `CGarrisonAI` divisions in France before Barbarossa or while facing a peaceful/truce border like `SOV` pre-1941), could make AI launch suicidal 3-division D-Days.
   - *Mitigation*: Never apply `InvasionFrontCommittedWeight` to target or target-adjacent provinces; only count `CFrontAI` armies as front-committed when `[pFront + 0x20] != 0 && [pFront + 0x21] == 0 && [pFront + 0x9E] != 0` (active non-passive war front).

9. **Zero-infantry attacker & clean toggle disable (`Hook 3`)**:
   - *Risk*: Minor/island attackers with 0 regular infantry (`type == 0`) or disabled feature flags could hit divide-by-zero or deviate from vanilla.
   - *Mitigation*: Attacker baseline falls back cleanly to non-garrison land divisions, then `(10.0, 50.0)`; `[pDiv + 0xEC] == 0` skips quality work safely; `EnableSmartInvasionSizing = 0`, `LogSilentInvasionAborts = 0`, and `InvasionMinGarrisonRatio = 0.0` restore exact retail execution paths.

---

## Files to Modify (Upon Approval)

1. **`tools/patch_darkest_hour.bat`** (and synchronized copy `..\..\patch_darkest_hour.bat`):
   - Add Patch 30 builder block assembling `0x00DD7400+` data/code, hooking `0x00692C31`, `0x006A1040`, `0x00692220`, and re-chaining `0x00DD7257`.
2. **`db/mod_settings.ini`** (saved strictly in `Latin-1` / `cp1252`):
   - Append `[AI]` Patch 30 configuration block with full inline comments matching existing formatting.
3. **`docs/plans/implemented/patch30_invasion_ai_sizing_and_logging.md`** *(this document -- update Status & SHA256 after verification)*.

---

## Verification Plan

### Static & Binary Checks
1. Run `tools\patch_darkest_hour.bat` and verify zero byte-range overlaps across Patches 1-30 and `.mod` end VA `< 0x00DD9000`.
2. Capstone-disassemble all 3 hooks (`0x00692C31`, `0x006A1040`, `0x00692220`), the INI chain (`0x00DD7257`), and every function in `0x00DD7400..` verifying jump offsets, calling conventions, register preservation, and FPU stack balance.
3. Verify `tools/patch_darkest_hour.bat` and `..\..\patch_darkest_hour.bat` are byte-identical and deployed `..\..\Darkest Hour.exe` SHA256 matches `..\..\Darkest Hour_modified.exe`.

### Live / Savegame Testing
1. **INI & Toggle Sanity Check**: Confirm all 10 INI settings load into `0x00DD7400..0x00DD7424` in x32dbg, and toggling `EnableSmartInvasionSizing = 0` / `LogSilentInvasionAborts = 0` behaves identically to Patch 29.
2. **1939 `autosave3.eug` (`JAP` vs `CHI` - Qiongshan `1321`)**:
   - Unpause and run 1-2 weeks; inspect `..\..\invasions.txt` and live `UpdateInvasions`.
   - Confirm `CalculateInvasionDivisionsNeeded(1321)` drops from `>= 69` to `~3-6`, Japan initializes and launches an invasion against undefended Qiongshan, and zero bogus `local_78` abort loops occur.
3. **1937 Early China War Save (`Sept-Nov 1937`)**:
   - Run through early war naval invasions and audit `..\..\invasions.txt`.
   - Confirm zero rapid Patch 22 initialize/abort loops, zero false-positive cancellation logs on successful landings (`0x006A1DBD`), zero duplicate lines on vanilla aborts, and every silent cancellation has a single clear audit line with reason and caller VA.
