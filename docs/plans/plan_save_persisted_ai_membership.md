# Patch 45 (Proposed): Persisting Unit AI Membership Across Save/Reload and Strategic Redeployment

> [!NOTE]
> **Status: Implemented (Patch 45).**
> Applied to `Darkest Hour_modified.exe` (`SHA256: 1A4683E10D4E583D8232E2720AF46B31C254676CCEAF70C088900B31B479413A`),
> registered in `tools/patch_darkest_hour.bat` (`$PATCH45_CHUNKS`), and exposed via
> `[AI] PersistUnitAIMembership = 1` in `db/mod_settings.ini`.
> `.mod` caves occupy `0x00DD9E80..0x00DDA122` (file offset `0x00494E80..0x00495122`).
>
> **Important Update (Supersedes Prior Design A & Design B):**
> Static analysis against `Darkest Hour_original.exe` **disproved** the earlier Design A (`all[12]`
> at `CDivision+0x11C`): it is the live `out_of_fuel_speed` model stat, overwritten on every unit
> upgrade and read during out-of-fuel movement. Design B (appending an 18th float to `all` and
> reordering save serialization) is also unnecessary because **`flag` bits 16..18** in `division = { }`
> and `landdivision = { }` provide a zero-overflow, 100% retail-compatible 32-bit integer carrier
> paired with an unused 1-byte compiler alignment gap (`CBaseDivision + 0x231`) in RAM.

---

## 1. Root Cause Evidence (July 1, 1939 Reload Case & SR Lifecycle)

### 1.1 Empirical Trace: `AutoSave_Argentina_1939_July_1.eug` -> `autosave.eug`

Comparing the July 1, 1939 00:00 save (`scenarios/save games/AutoSave_Argentina_1939_July_1.eug`,
198 `CHI` landunits) against `scenarios/save games/autosave.eug` advanced 7 hours to 07:00
(172 `CHI` landunits):

* **78 `CHI` landunits changed location or movement state within 7 hours of reload**, including
  **51 idle divisions** (`movement = { }` at 00:00) that immediately began marching toward frontline
  provinces by 07:00.
* **44 of those 51 divisions held `mission = anti_partisan_duty` at 00:00** (`anti_partisan_duty -> none`),
  identifying them as `CGarrisonAI` divisions stationed 1 tile behind the front:
  * `1227 -> 1228`: 3 divisions (`Di'73 Jun`, `Di'126 Jun`, `Di'3 Jun`)
  * `1327 -> 695`: 5 divisions (`Di'94 Jun`, `Di'60 Jun`, `Di'118 Jun`, `Di'57 Jun`, `Di'120 Jun`)
  * `5560 -> 5563`: 4 divisions (`Di'48 Jun`, `Di'95 Jun`, `5. Corps`, `Di'2 Jun`)
  * `1910 -> 5617`: 3 divisions (`Di'52 Jun`, `Di'79 Jun`, `Di'120 Jun`)
  * `2508 -> 1222`: 3 divisions (`Di'51 Jun`, `Di'6 Jun`, etc.)
  * `2502 -> 1230`: 3 divisions (`Di'132 Jun`, `Di'57 Jun`, etc.)
  * `5562 -> 2515`: 3 divisions (`Di'125 Jun`, `Di'5 Jun`, `Di'45 Jun`)

### 1.2 Why Existing Guards (Patches 24, 31, 33) Do Not Stop This

1. **Reload State Reset:** Savegames store `CArmy` and `CDivision` without AI controller
   assignments. Upon reload, every `CFrontAI` is destroyed/rebuilt from 0 divisions, and every
   `CLandArmy->m_pAIController` (`+0x1F4`) initializes to `NULL`.
2. **Pass Execution Order in `CMilitaryAI::Update` (`0x0069161B`..`0x00691645`):**
   * `0x0069161D`: `CGarrisonAI` / theater prep (`FUN_00691e70`)
   * `0x00691624`: `CMilitaryAI::UpdateFronts` (`FUN_00693ee0`)
   * `0x0069162B`: `CMilitaryAI::BalanceFrontsAndGarrisons` (`FUN_00695a00`)
   * `0x00691632`: `ManageExpeditionaryForces` (`0x006939f0`)
3. **Why Patch 31 & Patch 33 Miss Reload Capture:** When `FUN_00693ee0` (`UpdateFronts`) registers
   a frontline province, two inner loops unconditionally assign every domestic army where
   `[pArmy + 0x1F4] == NULL || !IsFrontAI()`:
   * **Loop 1 (`0x00694851`)**: armies located *on* the newly added frontline province.
   * **Loop 2 (`0x00694955`)**: armies located on every *non-impassable adjacent* province (1 tile
     behind the front).
   Patch 31's `GuardDomesticFrontRecapture` (`0x00DD8864` / `0x00DD88A4`) only blocks capture when
   `[esi + 0x1F4] != NULL && IsGarrisonAI() && FrontOverCap()`. On savegame reload, `[esi + 0x1F4]`
   is `NULL` **and** the newly reconstructed front has `0` divisions (`ratio = 0.0 < cap`), so Loop 2
   vacuums all 44 rear `anti_partisan_duty` garrison divisions into `CFrontAI`, causing
   `CGarrisonAI` to drag replacement divisions from deep interior provinces while `CFrontAI`
   eventually releases surplus back, sustaining an endless reshuffle cycle.

### 1.3 Strategic Redeployment (SR) Membership Loss Lifecycle

When a land army enters Strategic Redeployment via `CCountry::StrategicRedeploy` (`FUN_0045fed0`):

1. The `CLandArmy` container is dissolved and destroyed (wiping `m_pAIController` at `+0x1F4`).
2. Each `CDivision` is moved into `CCountry::m_listStrategicRedeployment` (`+0x451C`, serialized in
   saves as `landdivision = { }` without a `landunit` wrapper).
3. On arrival (`FUN_00484810`), a new `CLandArmy` wrapper is allocated with `m_pAIController = NULL`.
4. Consequences in both directions:
   * A **`CGarrisonAI` SR arriving on a frontline port/province** arrives with `m_pAIController = NULL`
     and is immediately captured by `CFrontAI` in `UpdateFronts` (`0x00694851`) or
     `BalanceFrontsAndGarrisons` (`0x00695FF4`) if the front is below Patch 31/33 thresholds.
   * A **`CFrontAI` reinforcement SR** sent by `SendReinforcementsToFront` (`0x0069530D`) or
     Patch 31 `MoveUnitsToFront` arrives with `m_pAIController = NULL`; if the target front is
     already over cap or has `>= FrontRecaptureMinDivs`, Patch 31 blocks `CFrontAI` capture and
     the division falls into `CGarrisonAI` (`0x00696031`).

---

## 2. Verified Parser Rules & Carrier Audit

### 2.1 Parser Asymmetry (`FUN_0053F730` vs `FUN_00552C70`)

* **`landunit = { }` (`FUN_0053F730`)**: Unknown keywords hit the `default` switch branch and are
  silently skipped (never populates `DAT_00dc4b60`). However, `landunit` wrappers do not exist for
  units inside Strategic Redeployment (`landdivision = { }`).
* **`division = { }` and `landdivision = { }` (`FUN_00552C70` via thunk `0x00552C60`)**: Both
  fielded divisions and SR `landdivision` blocks are loaded through `FUN_00552C70` (shared vtable
  slot `[1]` on `0x007E6A3C`, `0x007E69E4`, `0x007E698C`, `0x007E848C`), and all three division
  writers (`CLandDivision::Save` `0x005541B0` @ `0x00554228`, `CAirDivision::Save` `0x00556B70` @
  `0x00556BE8`, `CNavalDivision::Save` `0x00559620` @ `0x00559698`) call `FUN_0054F830`.
  Inside `FUN_00552C70`, any unrecognized keyword reaches `switchD_00552e0f_caseD_33` ->
  `FUN_005349b0(s_Unknown_00852ac8)`, incrementing `DAT_00dc4b60` and breaking retail save loading.
  Therefore **no new key may be introduced inside `division = { }` or `landdivision = { }`**.

### 2.2 Static Disproof of Old Design A (`all[12]` at `CDivision + 0x11C`)

Scanning `Darkest Hour_original.exe` `.text` for `0x11C` accesses and `0xC6` model writes proved
that `all[12]` (`CDivision + 0x11C`, `0` in default WWII saves only because `out_of_fuel_speed` is
not non-zero on base models) is **live gameplay state**:

1. **Model Parser & Token Table:** `FUN_0052bb4a` @ `0x0053269A` registers token `0x584` as
   `"out_of_fuel_speed"`. `FUN_004f7a80` (`case 0x584`) parses it into `model + 0xC6` (alongside
   `0x586 = "no_supplies_combat_mod"` and `0x587 = "no_fuel_combat_mod"` which populate `all[13..14]`).
2. **Overwritten on Upgrade (`FUN_004fcfd0`):** `CDivision::ApplyModel` writes `CDivision + 0x11C`
   (`param_1[0x47]`) at `0x004FD0AF` and `0x004FD1B1` directly from `model + 0xC6` (plus brigade
   modifier), **clobbering any custom tag whenever a division upgrades**.
3. **Modified by Techs (`FUN_0048b990`):** `case 0x22` (`0x0048C1E8`..`0x0048C206`) performs `fld` /
   `fadd` / `fstp` on `dword ptr [esi + 0x11C]`.
4. **Read in Movement Calculation (`0x0050841E`..`0x0050842F`):** When a division's out-of-fuel
   flag `[esi + 0x157]` is non-zero, movement speed logic executes `fld dword ptr [esi + 0x11C]` and
   uses it as a speed clamp; `FUN_00455cd0` @ `0x00455D8F` also reads `[edi + 0x11C]`.

Design A is therefore **rejected** (and Design B's array overflow + child reordering is avoided).

### 2.3 New Primary Carrier: `flag` Bits 16..18 (Save) + `CBaseDivision + 0x231` (RAM)

#### Savegame Format Compatibility (`flag = <int>`, Token `0x3D6`)

Disassembly of `FUN_00552C70` (`case 0x3D6`, `0x00553422`..`0x00553455`) shows how retail loads
`flag = <int>`:

```asm
00553429: call 0x007a7b3c            ; eax = atoi(token_str) (full signed 32-bit int)
...
0055343A: xor  ecx, ecx              ; bit index 0..15
0055343C: mov  edx, 1
00553441: shl  edx, cl
00553443: test eax, edx              ; safe for ecx = 0..15: edx <= 0x8000 (SF=0 in result)
00553445: jle  0x0055344f
00553447: mov  byte ptr [ecx + ebp + 0x154], 1
0055344F: inc  ecx
00553450: cmp  ecx, 0x10             ; strictly stops at bit 15!
00553453: jl   0x0055343c
00553455: jmp  0x00552d1b
```

* Retail parses the full 32-bit integer into `eax` via `atoi` (`0x007a7b3c`) and **only loops bits
  `0..15`** (`ecx < 0x10`), writing to `[ebp + 0x154 .. + 0x163]`.
* Note: all 16 bytes `[+0x154 .. +0x163]` have active gameplay references in `.text` (`flag` max
  observed value across 4,449 division blocks in `autosave.eug` is bit mask `0xFE37`, with bit 6
  being `in_sr`, bit 15 `demobilize`, etc.), so bits `0..15` must not be touched.
* **Bits `16..30` are 100% ignored by retail**:
  * Zero `savedebug.txt` warnings/errors, zero popups, zero memory writes past `+0x163`.
  * Keeping bit 31 clear (`value <= 0x7FFFF = 524,287` for bits `16..18`) guarantees `test eax, edx`
    behavior (`ZF`/`SF` via `jle`) is unaffected even on bit 15, and ensures `atoi` never overflows.
  * Works identically on **both** `landunit = { division = { flag = ... } }` and SR
    `landdivision = { flag = ... }`.
  * **Retail re-save behavior:** Retail writer `FUN_0054F830` (`0x005501F5`..`0x00550211`) loops
    `ecx = 0..15` reading `[CDivision+0x12 + 0x142 + ecx]` and re-emits only bits `0..15`. If a user
    loads a Patch 45 save in vanilla and re-saves it, bits `16..18` cleanly degrade to `0` (`LEGACY`)
    with zero errors.

#### RAM Storage (`CBaseDivision + 0x231`)

In `CBaseDivision` constructor `FUN_004fb840` (base class of `CLandDivision` size `0x300`,
`CNavalDivision` `0x2FC`, `CAirDivision` `0x300`, compiled with `#pragma pack(2)`):

```asm
004FBAA2: mov byte ptr [ebp + 0x0e6], 1
004FBAA9: mov dword ptr [ebp + 0x0e8], ebx
004FBAAF: rep stosd
004FBAB1: mov byte ptr [ebp + 0x230], 1      ; 1-byte bool
004FBAC8: lea edi, [ebp + 0x232]             ; next field starts at +0x232 (rep stosd 0x25 dwords)
```

* **`CBaseDivision + 0x231`** (offset `+0x21F` relative to the `+0x12` sub-object base used in
  `FUN_0054F830`) is a **1-byte compiler alignment gap** between `+0x230` and `+0x232`.
* Verified **0 instructions reference `+0x231` (or `+0x21F`) across the entire `.text` section**
  (`0x00401000`..`0x007E3000`).
* Persists undisturbed in RAM across `CDivision::ApplyModel`, tech updates, brigade swaps, combat,
  and Strategic Redeployment (`CCountry::m_listStrategicRedeployment`).

#### Tag Encoding (3 Bits: `flag[18:16]` <-> `byte [CBaseDivision + 0x231] & 7`)

| Value | Meaning | Source / Assignment Rule |
|---|---|---|
| `0` | `UNKNOWN / LEGACY` | Default for new/recycled divisions, vanilla saves, human units, or post-country-transfer units. Falls back to existing Patch 24/31/33 logic. |
| `1` | `GARRISON` | `CGarrisonAI` (`vtable[+0x100]` == true). Protected from front recapture on reload & live front expansion/reinforcement checks. |
| `2` | `FRONT` | `CFrontAI` (`vtable[+0xFC]` == true) or pre-SR dispatch from `SendReinforcementsToFront`. Allowed to rejoin fronts unconditionally on reload & SR arrival. |
| `3` | `INVASION` | `CInvasionAI` (`vtable[+0x104]` == true). Protected from front capture. |
| `4..7` | *(Reserved)* | Masked via `& 7` (treated as non-front / unknown). |

---

## 3. Patch 45 Hook Architecture & Conflict Audit (Patch 44 Baseline)

All original hook bytes listed below were verified identical in both `Darkest Hour_original.exe` and
`Darkest Hour_modified.exe` (Patch 44). New caves go cleanly at **`0x00DD9E80`+** (file offset
`0x00494E80+`, zero-filled in `.mod` with >0x3000 bytes free; no `.mod` growth required).

### 3.1 Configuration Flag (`db/mod_settings.ini`, `[AI]`)

* **`PersistUnitAIMembership = 1`**: Single master toggle controlling runtime `[CDivision + 0x231]`
  tracking, pre-SR stamping, writing bits `16..18` into `flag` on save, and enforcing persisted
  tags at the 4 capture-filter sites. Setting `= 0` disables all Patch 45 behavior and produces
  saves byte-identical to pre-Patch-45 saves.

### 3.2 Data & Serialization Hooks (3 Hooks)

| # | Hook VA (Orig Bytes) | Purpose & Cave Logic |
|---|---|---|
| **H1** | `0x004FBAA2` (`FUN_004fb840`, 7B: `c6 85 e6 00 00 00 01`) | **Ctor Zero-Init:** Executes `mov byte ptr [ebp+0xe6], 1` and **`mov byte ptr [ebp+0x231], 0`**, jumps back to `0x004FBAA9`. Prevents stale heap values on newly produced or recycled division objects. |
| **H2** | `0x00550213` (`FUN_0054F830`, 7B: `6a 14 e8 42 61 25 00`) | **Save Writer (`flag` bits 16..18):** `eax` = `CDivision + 0x12`, `ebp` = `flag[0..15]`. If `PersistUnitAIMembership != 0`, reads `edx = byte [eax + 0x21F] & 7`, `shl edx, 16`, `or ebp, edx`. Executes `push 0x14; call 0x7a635c`, jumps back to `0x0055021A`. Covers both `division` and SR `landdivision`. (Patch 39 is at `0x0054F96E` -- no conflict.) |
| **H3** | `0x00553455` (`FUN_00552C70`, 5B: `e9 c1 f8 ff ff`) | **Save Loader (`flag` bits 16..18):** In `case 0x3D6`, `eax` holds full parsed 32-bit `flag` and `ebp` holds `CDivision*`. Always reads `shr eax, 16; and al, 7; mov byte [ebp + 0x231], al`, jumps to `0x00552D1B`. Covers both `division` and SR `landdivision`. |

### 3.3 Producer Hooks (2 Required Hooks + 1 Recommended Edge-Case Hook)

* **`CArmy::SetAIController` (`FUN_00524610`)** is verified as the sole runtime setter of
  `[CArmy + 0x1F4]` (`m_pAIController`), called from all 29 assignment sites (`CFrontAI::AddArmy`,
  `CGarrisonAI::AddArmy`, `CInvasionAI::AddArmy`, `CFrontAI::ReleaseOneUnit` at `0x006969A3` &
  `0x00696DF9`, `BalanceFrontsAndGarrisons` SR at `0x00696CBA`, `CMilitaryAI::Reset`, etc.).

| # | Hook VA (Orig Bytes) | Purpose & Cave Logic |
|---|---|---|
| **H4** | `0x00524626` (`FUN_00524610`, 6B: `89 b7 f4 01 00 00`) | **Centralized Controller Tracker:** Stores `mov dword ptr [edi + 0x1f4], esi`. If `esi == 0` **OR** `PersistUnitAIMembership == 0`, returns immediately (**critical:** setting `[edi+0x1F4] = 0` on SR dissolve or scenario unload/reset does **not** wipe `[pDiv + 0x231]`). Otherwise verifies `edi` is a land army (`call [edi->vtbl + 0x28]`), queries `esi` via `IsGarrisonAI` (`+0x100` -> `1`), `IsFrontAI` (`+0xFC` -> `2`), `IsInvasionAI` (`+0x104` -> `3`), and if `tag != 0`, walks `edi->m_Divisions` (`[edi + 0x26]`) writing `byte [pDiv + 0x231] = tag`. |
| **H5** | `0x0069530D` (`FUN_00694be0`, 5B: `e8 be ab dc ff`) | **Pre-SR Reinforcement Stamp (`SendReinforcementsToFront`):** Unlike `0x00696CBA`, `SendReinforcementsToFront` calls `CCountry::StrategicRedeploy` (`0x0045FED0`) directly on a `CGarrisonAI` army (`ebp`) **without** first calling `TargetFrontAI->AddArmy()`. If `PersistUnitAIMembership != 0`, stamps `byte [pDiv + 0x231] = 2 (FRONT)` on every division in `ebp` before calling `0x0045FED0`. *(Note: Patch 31 FrontAI Loop A/B SR at `0x0068416F`/`0x0068439D` already operates on armies that have `tag == 2` from `CFrontAI::AddArmy`.)* |
| **H6** | *(Recommended audit)* Exp-force country transfer (`FUN_00487a10` / `FUN_004469b0` / `FUN_00463240`) | **Cross-Country Control-Transfer Reset:** When Country A loans an expeditionary corps to Country B (or recalls it), clearing `byte [pDiv + 0x231] = 0` ensures Country A's old `GARRISON` tag does not prevent Country B's `CFrontAI` from using the loaned corps on Country B's front. Verify exact hook site before coding. |

### 3.4 Consumer / Capture-Filter Hooks (4 Sites -- Chained With Patches 24, 31, 33)

Shared helper `fn_P45_GetArmyTag(eax = pArmy)` returns `0` if `PersistUnitAIMembership == 0`,
`pArmy == NULL`, or division list `[pArmy + 0x26]` is empty; otherwise walks `[pArmy + 0x26]` and
returns `byte [first_div + 0x231] & 7` (see Section 4.2 for mixed-corps policy).

**Critical Chaining Principle:** Patch 45 MUST execute **before** Patch 33's `FrontRecaptureMinDivs`
cushion (`0x00DD8B98`) and Patch 31's `FrontOverCap` check, because during savegame reload (and at
each province as `UpdateFronts` processes its linked list) the front may temporarily count `0`
divisions (`0 < FrontRecaptureMinDivs` and `0.0 < cap`), which would otherwise let Patch 31/33 allow
the capture of a persisted `GARRISON` unit.

| # | Hook Site | Current Chain Target in Mod | Proposed Patch 45 Filter Decision |
|---|---|---|---|
| **C1** | `0x00694851` (`UpdateFronts` Loop 1: domestic units **on** new frontline province) | `jmp 0x00DD8C50` (Patch 33) -> `0x00DD8864` (Patch 31) | Check `tag = fn_P45_GetArmyTag(esi)`:<br>- `tag == 1` (`GARRISON`) or `tag == 3` (`INVASION`): skip capture (`jmp 0x00694893`)<br>- `tag == 2` (`FRONT`): allow capture (`jmp 0x00DD8891`, bypasses Patch 31 over-cap guard so Front units reload cleanly)<br>- `tag == 0` (`UNKNOWN`): `jmp 0x00DD8C50` (Patch 33 -> Patch 31 legacy path) |
| **C2** | `0x00694955` (`UpdateFronts` Loop 2: domestic units **1 tile behind** frontline province) | `jmp 0x00DD88A4` (Patch 31) | Check `tag = fn_P45_GetArmyTag(esi)`:<br>- `tag == 1` (`GARRISON`) or `tag == 3` (`INVASION`): skip capture (`jmp 0x0069499D`) -- **eliminates the 44-div `anti_partisan_duty` rear vacuum (`1227 -> 1228`) on reload & live front advances**<br>- `tag == 2` (`FRONT`): allow capture (`jmp 0x00DD88D1`, preserves real FrontAI rear-reserve/HQ divisions)<br>- `tag == 0` (`UNKNOWN`): `jmp 0x00DD88A4` (Patch 31 legacy path) |
| **C3** | `0x00695FF4` (`BalanceFrontsAndGarrisons`: unassigned armies **on** a frontline province, including SR arrivals & reload) | `jmp 0x00DD8C20` (Patch 33) -> `0x00DD88EB` (Patch 31) | Check `tag = fn_P45_GetArmyTag(esi)`:<br>- `tag == 1` (`GARRISON`) or `tag == 3` (`INVASION`): skip front capture (`jmp 0x0069600B` -> falls straight to `CGarrisonAI->AddArmy` at `0x00696031`)<br>- `tag == 2` (`FRONT`): allow front capture (`jmp 0x00695FFB` -> guarantees FrontAI SR arrivals rejoin `CFrontAI` even if front is at/near cap)<br>- `tag == 0` (`UNKNOWN`): `jmp 0x00DD8C20` (Patch 33 -> Patch 31 legacy path) |
| **C4** | `0x00693D37` (`ManageExpeditionaryForces`: allied frontline capture; `edi = pArmy`) | `jmp 0x00DD6530` (Patch 24) -> `0x00DD8C80` (Patch 33) -> `0x00DD653D` | Hook `0x00DD8C80` (or redirect `0x00693D37`):<br>- `tag == 1` (`GARRISON`) or `tag == 3` (`INVASION`): skip allied capture (`jmp 0x00693CBD`)<br>- `tag == 2` (`FRONT`): allow capture (`jmp 0x00DD6629`)<br>- `tag == 0` (`UNKNOWN`): `jmp 0x00DD8C80` (Patch 33 -> Patch 24 legacy path) |

*(Self-healing fallback guarantee: if a front is created on a province whose garrison units were tagged `1`, `BalanceFrontsAndGarrisons` (`0x00695a00`) runs immediately after `UpdateFronts` (`0x00691624` -> `0x0069162B`) in the **same tick**, computes `ratio = 0.0 < reinforce_threshold`, and invokes `SendReinforcementsToFront`, which selects the nearest `CGarrisonAI` units -- i.e., those right on/behind the border -- and promotes only the configured ratio of divisions to `CFrontAI`, updating their tag to `2` via `SetAIController` or H5.)*

---

## 4. Resolved Design Questions & Edge Cases

1. **Per-division vs. per-landunit granularity:**
   * Persisted per-division in `CBaseDivision + 0x231` and `flag` bits `16..18`, so membership
     survives **both** `division` (landunit reload) and `landdivision` (SR pool dissolution/arrival)
     as well as manual/AI corps splits.
2. **Mixed-tag corps (e.g., player/AI merges a `GARRISON` and `FRONT` division):**
   * On AI assignment via `SetAIController`, all divisions in `[edi + 0x26]` are stamped uniformly
     with the new controller's tag. Before assignment (if `fn_P45_GetArmyTag` encounters mixed tags
     on reload), reading the first division's tag is simplest and deterministic; alternatively,
     prioritizing `GARRISON (1)` over `FRONT (2)` prevents accidental garrison capture.
3. **New wars / frontline breakthroughs onto rear provinces:**
   * Safe because `BalanceFrontsAndGarrisons` (`0x00695a00`) follows `UpdateFronts` in the same
     `CMilitaryAI::Update` call and drafts only the required ratio of nearest `CGarrisonAI` units via
     `SendReinforcementsToFront`, avoiding over-drafting all adjacent garrison corps at once.
4. **Human players & tag switching:**
   * Human-controlled countries do not run `CMilitaryAI`, so player divisions stay `0` (`UNKNOWN`).
     If a country transitions from human to AI (e.g., observer save), `0` cleanly falls back to
     standard Patch 24/31/33 capture rules.
5. **Savegame backward/forward compatibility:**
   * Vanilla saves loaded under Patch 45 default to `0` until saved once by Patch 45.
   * Patch 45 saves loaded under `Darkest Hour_original.exe` parse cleanly with zero `savedebug.txt`
     errors, zero UI popups, and zero gameplay impact; re-saving in retail strips bits `16..18`.

---

## 5. Resource Budget, Validation Plan & Files To Touch

### 5.1 Cave Resource Budget (No `.mod` Expansion Needed)

All code/data fits comfortably inside existing zero space in `.mod` starting at `0x00DD9E80`
(file offset `0x00494E80`):

| Item | Estimated Bytes | Purpose |
|---|---|---|
| Data block (`PersistUnitAIMembership`) | 16 | Runtime INI toggle |
| Shared INI load hook extension | ~45 | Read `[AI]` keys in `db/mod_settings.ini` |
| H1 (`0x004FBAA2`) + H2 (`0x00550213`) + H3 (`0x00553455`) | ~85 | Ctor zero-init + `flag[18:16]` read/write |
| H4 (`0x00524626`) + H5 (`0x0069530D`) + `fn_P45_GetArmyTag` | ~180 | Controller tracking + pre-SR stamp + tag lookup |
| C1..C4 capture-filter caves | ~180 | Chain into Patches 24/31/33 |
| **Total** | **~506 bytes** | Leaves >12 KB unused in current `.mod` |

### 5.2 Validation Plan (Post-Implementation)

1. **Retail Compatibility Check:** Hand-edit a save adding `+65536` (`tag = 1`) to `flag` inside both a
   fielded `division = { }` and an SR `landdivision = { }`; load in **`Darkest Hour_original.exe`**
   and confirm 0 `savedebug.txt` errors, 0 popups, and identical unit behavior/stats.
2. **July 1, 1939 China Reload Case (`1227 -> 1228`):** Run `AutoSave_Argentina_1939_July_1.eug`
   with Patch 45 enabled until AI ticks once, save, reload that save, advance 7 hours, and verify
   `anti_partisan_duty` garrison divisions behind the front (e.g., `1227`, `1327`, `5560`, `2502`,
   `2508`, `5562`) stay in `CGarrisonAI` instead of marching to frontline tiles.
3. **Strategic Redeployment Round-Trip (Both Directions):**
   * Verify a `CGarrisonAI` division in SR arriving on a frontline port/province retains `tag = 1`
     and returns to `CGarrisonAI` rather than being absorbed by `CFrontAI`.
   * Verify a `SendReinforcementsToFront` SR (`0x0069530D`) or Patch 31 FrontAI SR arriving on a
     frontline province retains `tag = 2` and rejoins `CFrontAI`.
4. **Upgrade Preservation Test:** Upgrade a tagged division (`FUN_004fcfd0`) and confirm
   `byte [CDivision + 0x231]` is unchanged and `out_of_fuel_speed` (`all[12]`) functions normally.
5. **New-War Front Creation Test:** Trigger a war where border provinces only hold `tag = 1`
   garrisons; verify `BalanceFrontsAndGarrisons` cleanly promotes border units to `CFrontAI` on the
   same tick.
6. **Feature-Disabled Parity & Heap-Recycle Test:** Verify `PersistUnitAIMembership = 0`
   yields byte-identical saves and pre-Patch-45 behavior; destroy a tagged division, spawn a
   new one, save/reload, and verify `0x004FBAA2` cleared any stale tag.

### 5.3 Files To Touch (When Implementing)

* `tools/patch_darkest_hour.bat` -- Register Patch 45 hooks/caves.
* `db/mod_settings.ini` -- Add `[AI] PersistUnitAIMembership = 1`.
* `docs/plans/README.md` -- Index Patch 45 under front/garrison stabilization.
