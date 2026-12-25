# Patch 47: Garrison AI Reserve Mission Assignment

**Status**: Implemented in patcher; patched copy generated (`Darkest Hour_modified.exe`, SHA256 `52F3AD4F2554E68C7B1AD88E3AB637E92CA6C647C5239AC96127E8356033495C`). Active `Darkest Hour.exe` was left unchanged because the running game holds it locked. The first play-test exposed a cave 1 register bug (the `0x004E9370` lookup clobbers `EDX`, so non-reserve provinces stored a garbage mission type and became `none`); fixed by reloading `EDX = 7` after the call. Runtime switch added: `[GarrisonAI] EnableGarrisonReserveMission = 1/0` in `db\mod_settings.ini`. Play-test verified reserve mission assignment. Resolved follow-up: the Section 9 save/reload AI mission reset has been resolved by Patch 52.
**Target**: Darkest Hour v1.05.2 (`TENE`), Retail `Darkest Hour.exe`
**Related**: [Garrison AI architecture](../../engine/garrison_ai.md), [AI Files Modifiers](../../AI%20Files%20Modifiers.txt), [Plan 46 (reserved Patch 46 slot)](patch46_front_ai_support_defense_fix.md)
**Patch Slot**: **Patch 47** (Patch 46 is reserved for `patch46_front_ai_support_defense_fix.md`)

---

## 1. Problem Statement

Garrison AI divisions stationed in provinces that receive the scripted
`garrison = { reserves = N }` bonus are currently always ordered to
`anti_partisan_duty` (mission type `7`) by the engine. They should instead
default to the `reserves` mission (mission type `6`), while every other
garrison unit must continue to receive `anti_partisan_duty` exactly as before.

Concrete example in `scenarios/save games/autosave.eug`:

- Land unit `type = 4712 id = 374551` ("Di'129 Jun") is at province `5562`.
- It contains division `type = 22000 id = 258` ("9. Central Militia Forces").
- Its saved mission is `anti_partisan_duty`, target `5562`.
- `CHI` controls `5562`; `ai/nations/CHI_normal.ai` has
  `garrison = { beach = 300; reserves = 200; ... }` and lists `5562 = 100`
  in `province_priorities`.
- Runtime inspection confirms province `5562` has
  `CProvince + 0x492 = 0x88` (`0x80` reserves-bonus marker plus `0x08` custom
  priority marker), while `garrison.reserves` is `200`.
- Therefore province `5562` carries the engine's reserves-bonus marker
  (`CProvince + 0x492` bit `0x80`), which is the runtime meaning of the
  scripted `reserves` quota for a province.

The save currently has 2,191 `anti_partisan_duty` land units and zero
`reserves` land units.

---

## 2. Root Cause (Verified via Ghidra)

### 2.1 Mission assignment in `CGarrisonAI::Update` (`0x0068AF50`)

Ghidra does not recognize `0x0068AF50` as a function, but its vtable pointer
exists at VA `0x007F3AE8`. The routine:

1. Calls `FUN_006A9D50` and then `CGarrisonAI::UpdateGarrisons`
   (`FUN_0068BA50`) at `0x0068AF9D`.
2. Iterates `CGarrisonAI::m_ArmyList` (`[EBP + 0x94]`).
3. For each army, calls the idle check at `[pArmy + 0x22E]` vtable slot `+8`
   (`0x0068AFC3`). Non-idle armies are skipped.
4. For idle armies, checks whether the unit is already on mission `7` at its
   current province:
   - `0x0068AFCA`: `cmp dword ptr [ESI+0x264], 7`
     (`83 BE 64 02 00 00 07`)
   - `0x0068AFD1`: `jnz 0x0068AFE0`
   - `0x0068AFD3..0x0068AFDE`: compares target `[ESI+0x268]` with current
     province `[ESI+0x0C]`; if equal, jumps to the loop tail and does nothing.
5. Otherwise it builds the mission-order arguments and at `0x0068B02F..0x0068B03C`
   unconditionally issues mission **7**:

```asm
0068B02F  mov ecx, [esi+0x0c]   ; current province id
0068B032  push ecx              ; target province
0068B033  push 7                ; mission = anti_partisan_duty (hardcoded)
0068B035  push esi              ; pArmy
0068B036  lea ecx, [esi+0x260]  ; CMission
0068B03C  call 0x0050B600       ; CMission::OrderMission
```

This unconditional re-ordering is why garrison units always end up on
`anti_partisan_duty`, even when their province was prioritized using the
`reserves` bonus.

### 2.2 How the engine marks `reserves`-quota provinces (`0x0068B4F0`)

`FUN_0068B4F0` (province priority calculation) is called from
`CGarrisonAI::UpdateGarrisons` at `0x0068C199`. It stores:

- Province priority float: `[CProvince + 0x48A]`
- Province flags: `[CProvince + 0x492]`

Relevant verified paths and runtime field mapping:

- `CGarrisonAI` parsed weights/settings object is at
  `[CCountry + 0x120] + 0x2E0` (the `CGarrisonAI` pointer is `[CCountry+0x120]`;
  its weights object begins at `CAI + 0x2E0`).
- Verified weights fields:
  - `+0x0E` = `reserves` (`200` for CHI, `30` for SAL)
  - `+0x12` = `beach`
  - `+0x16` = `capital`
  - `+0x1E` = `war_target`
  - `+0x22` = `opposing_alliance`
- Thus the runtime nested address for the reserves quota is
  `[[[EBP+0xA] + 0x120] + 0x2EE]` (country -> CAI+0x2E0 -> +0x0E).
- Neighbor loop `0x0068B6E0..0x0068B7F6`: for a land neighbor controlled by a
  foreign, non-allied country on the current country's war list
  (`FUN_00690970`), the code sets local byte `[ESP+0x10] = 1` and ORs `0x4`
  into the local flag word. This is the **war_target** marker, not reserves.
- At `0x0068B921..0x0068B937`, when `[ESP+0x10] != 0`:

```asm
0068B925  test al, al
0068B927  jz   0x0068B93B
0068B929  mov  eax, [esp+0x20]           ; CGarrisonAI weights object*
0068B92D  or   ebx, 4                    ; province flag bit 0x4 (war_target)
0068B930  fild dword ptr [eax+0x1e]      ; garrison.war_target value
0068B933  fadd float ptr [esp+0x14]      ; add to priority
0068B937  fstp float ptr [esp+0x14]
```

- At `0x0068B93B..0x0068B951`, when `[ESP+0x12] != 0` (reserves-eligible
  province behind a frontline):

```asm
0068B93B  mov  al, [esp+0x12]
0068B93F  test al, al
0068B941  jz   0x0068B955
0068B943  mov  ecx, [esp+0x20]           ; CGarrisonAI weights object*
0068B947  or   bl, 0x80                  ; province flag bit 0x80 (reserves)
0068B94A  fild dword ptr [ecx+0x0e]      ; garrison.reserves value
0068B94D  fadd float ptr [esp+0x14]      ; add to priority
0068B951  fstp float ptr [esp+0x14]
```

- `[weights + 0x0E]` is the parsed `garrison = { reserves = N }` value
  (`200` in `ai/nations/CHI_normal.ai`, `30` in `ai/default.ai`, `0` in
  `CHI_defense.ai`).
- Existing Patch 25A changes `0x0068B8F4` from `EB 45` to `EB 5F`, jumping to
  `0x0068B955` and skipping both the `0x0068B921..0x0068B937` war_target
  addition and the `0x0068B93B..0x0068B951` reserves addition on a wiped
  wartime front border. Since this path skips setting bit `0x80`, the
  reserves marker itself reflects whether the reserves bonus branch ran.
- A non-zero priority is **not** a valid requirement for reserves
  classification: province `5562` live has the reserves bit (`0x88`), but its
  stored priority is `0.0f` because later filtering at `0x0068B965`,
  `0x0068B97c`, or the virtual call at `0x0068B992` can zero priority after
  the flag word has already been formed. Requiring `priority != 0` would
  falsely exclude `5562`.

### 2.3 Mission enum and validation

Verified mission enum values:

| Value | Name |
|-------|------|
| 0 | `none` |
| 1 | `attack` |
| 2 | `rebase` |
| 3 | `strat_redeploy` |
| 4 | `support_attack` |
| 5 | `support_defense` |
| 6 | `reserves` |
| 7 | `anti_partisan_duty` |

- `CMission::OrderMission` (`0x0050B600`) handles mission `6` and `7` in the
  same switch group and uses the same argument layout, so changing the pushed
  mission type is safe.
- `CMission::Update` (`0x0050C590`) handles:
  - Mission `6` (`reserves`): holds at target province; when idle moves toward
    a target if not there, and may respond to adjacent friendly land combats
    where the friendly side is losing.
  - Mission `7` (`anti_partisan_duty`): patrols/anti-partisan behavior and
    stops movement on target reach.
- The save parser/loader already recognizes `reserves` as mission type `6`
  and serializes it; no save format change is required.

---

## 3. Implementation Design

### 3.1 Desired mission rule

For each idle garrison-managed army, compute the desired mission from the
army's current province:

```
reserve_province =
    g_EnableGarrisonReserveMission != 0 &&
    ((prov->flags & 0x80) != 0) &&
    (garrison_ai->weights.reserves > 0)

desired_mission = reserve_province ? 6 : 7
```

`garrison_ai->weights` is `[[country + 0x120] + 0x2E0]`, so `reserves` is read
at `[[[EBP+0xA] + 0x120] + 0x2EE]`.

The existing Skip condition remains dynamic:

```
if (pArmy->mission_type == desired_mission &&
    pArmy->mission_target == pArmy->current_province_id)
    skip;
else
    OrderMission(pArmy, desired_mission, pArmy->current_province_id, ...);
```

For non-reserve provinces `desired_mission == 7`, which exactly reproduces
retail behavior.

### 3.2 Hooks and caves

Place new data/caves in the expanded `.mod` section after the range reserved
by planned Patch 46 (`docs/plans/implemented/patch46_front_ai_support_defense_fix.md`;
`scw_tuning/scripts/gen_patch46.py` currently uses
`0x00DDA140..0x00DDD11D`, including `Data_P46` at `0x00DDA140` and
`Data_P46_Strings` at `0x00DDA1A0`). Patch 45's highest used file offset is
`0x00495122`/VA `0x00DDA122`. `.mod` mapping is RVA `0x9C9000`, raw file offset
`0x484000`; file offset to VA delta is `0x00945000`
(`VA = file_offset + 0x00945000` for `.mod`; `.mod` ends at VA `0x00DE9000`).
This keeps Patch 47 clear of both Patch 45 and Patch 46 chunks and hook sites.

| Symbol | VA | File Offset | Size | Purpose |
|--------|----|-------------|------|---------|
| `Data_P47_MissionType` | `0x00DDE000` | `0x00499000` | 4 | Last computed desired mission (`6` or `7`) |
| `Cave_P47_CheckMission` | `0x00DDE010` | `0x00499010` | 89 (`0x59`) | Select mission, store scratch, perform comparison |
| `Cave_P47_PushOrder` | `0x00DDE070` | `0x00499070` | 15 (`0x0F`) | Push dynamic mission type and continue to `0x0068B036` |
| `Data_P47_EnableReserveMission` | `0x00DDE080` | `0x00499080` | 4 | Runtime switch loaded from `db\mod_settings.ini` (default `1`) |
| `Str_P47_Section` / `Str_P47_Key` | `0x00DDE090` / `0x00DDE0A0` | `0x00499090` / `0x004990A0` | 11 / 29 | `GarrisonAI` / `EnableGarrisonReserveMission` strings |
| `Loader_P47_ReadConfig` | `0x00DDE0C0` | `0x004990C0` | 33 (`0x21`) | Calls `GetPrivateProfileIntA` and resumes at `0x00DCB6F0` |
| `Hook_P47_CheckMission` | `0x0068AFCA` | `0x0028AFCA` | 7 | Replace `cmp dword ptr [esi+0x264],7` |
| `Hook_P47_PushOrder` | `0x0068B02F` | `0x0028B02F` | 7 | Replace `mov ecx,[esi+0xc]; push ecx; push 7; push esi` |
| `Hook_P47_LoadConfig` | `0x00DCB308` | `0x00486308` | 5 | Intercepts P17's `jmp 0x00DCB6F0` to run the Patch 47 INI loader first |

Exact cave offsets remain flexible within `0x00DDE000..0x00DDE0C0`; offsets in
the table are the proposed layout and must be finalized with exact
relative displacements in the patcher. Always recheck
`scw_tuning/scripts/gen_patch46.py --check` and its emitted Patch 46 ranges
before implementation in case Patch 46's reserved range changes.

#### Hook 1 (`0x0068AFCA`)

Original 7 bytes:

```text
83 BE 64 02 00 00 07    cmp dword ptr [esi+0x264], 7
```

Replacement:

```text
E9 <rel32 to Cave_P47_CheckMission> 90 90
```

Cave pseudocode/assembly:

```asm
Cave_P47_CheckMission:
    push eax
    push ecx
    push edx

    mov  edx, 7                      ; default anti_partisan_duty
    cmp  dword ptr [0x00DDE080], 0   ; EnableGarrisonReserveMission
    je   .store

    mov  eax, dword ptr [ebp+0x0A]   ; country
    mov  eax, dword ptr [eax+0x120]  ; CGarrisonAI*
    cmp  dword ptr [eax+0x2EE], 0    ; weights.reserves (CAI+0x2E0+0x0E)
    jle  .store

    mov  eax, dword ptr [esi+0x0C]   ; current province id
    push eax
    call 0x004E9370                  ; CProvince* from province id (cdecl); clobbers EDX
    add  esp, 4
    mov  edx, 7                      ; restore default after call clobbers EDX

    test dword ptr [eax+0x492], 0x80 ; reserves-bonus marker
    jz   .store

    mov  edx, 6                      ; reserves mission
.store:
    mov  dword ptr [0x00DDE000], edx
    cmp  dword ptr [esi+0x264], edx  ; recreate original CMP flags
    pop  edx
    pop  ecx
    pop  eax
    jmp  0x0068AFD1                  ; original JNZ 0x0068AFE0
```

Invariants:

- `EAX`, `ECX`, `EDX` are preserved. `ESI`, `EDI`, `EBP`, and `ESP` are never
  modified except the balanced call cleanup.
- The final `cmp` sets `ZF` for the original `JNZ` at `0x0068AFD1`; `pop`
  instructions do not affect flags.
- The call to `0x004E9370` is cdecl; the 4-byte argument is cleaned up.
- `0x0068AFE0..0x0068B02B` (mission-order payload construction) is untouched.
- Returning to `0x0068AFD1` preserves the original equal-mission path that
  checks target == current province and skips re-ordering when already set.

#### Hook 2 (`0x0068B02F`)

Original 7 bytes:

```text
8B 4E 0C 51 6A 07 56    mov ecx,[esi+0xc]; push ecx; push 7; push esi
```

Replacement:

```text
E9 <rel32 to Cave_P47_PushOrder> 90 90
```

Cave:

```asm
Cave_P47_PushOrder:
    push dword ptr [esi+0x0C]        ; target = current province id
    push dword ptr [0x00DDE000]      ; mission = 6 or 7
    push esi                         ; pArmy
    jmp  0x0068B036                  ; lea ecx,[esi+0x260]; call 0x0050B600
```

Invariants:

- Recreates the original three pushes with the same stack order.
- `ECX` is immediately overwritten by `lea ecx,[esi+0x260]` at `0x0068B036`,
  matching the original `mov ecx,[esi+0xc]` overwrite behavior.
- `MOV` and `PUSH` do not set flags, and the replacement preserves that.
- The scratch slot is initialized on every Hook 1 execution before Hook 2 is
  reached.

---

## 4. Preservation of Non-Reserve Garrison Behavior

| Unit / Province state | Desired mission | Result |
|---|---|---|
| Province has reserves marker (`flags & 0x80`) and `reserves > 0` | 6 (`reserves`) | Ordered to `reserves` target current province |
| War-target-only province (`flags & 0x4`, no `0x80`) | 7 (`anti_partisan_duty`) | Exactly original behavior |
| Any other province (custom priority only, no reserves marker) | 7 (`anti_partisan_duty`) | Exactly original behavior |
| Script has `reserves = 0` (e.g. `CHI_defense.ai`) | 7 | Original behavior; no reserves mission |
| Hook 25A wiped wartime front border | 7 | Original behavior; Patch 25A skips setting marker `0x80` |
| Army not idle (moving/fighting) | unchanged | Original loop already skips it |
| Army already on desired mission at current province | skip | No repeated order packet, same as original |
| Army on mission 6 outside a reserve province | 7 | Vanilla overwrite behavior preserved |
| Non-garrison units outside `CGarrisonAI::m_ArmyList` | unchanged | Not visited by `0x0068AF50` |

### Runtime switch (`db\mod_settings.ini`)

The behavior is gated by a runtime INI switch so the original mission-7
behavior can be restored without rebuilding the binary:

```ini
[GarrisonAI]
EnableGarrisonReserveMission = 1
```

- `1` (default): apply the reserves-mission classification above.
- `0`: cave 1 immediately stores `7` and reproduces the original retail
  `anti_partisan_duty` behavior for every garrison army.
- `Loader_P47_ReadConfig` is inserted into the existing startup Garrison AI
  configuration chain at `0x00DCB308` (Patch 15/P17 loader continuation).
  It uses the chain's already-resolved `GetPrivateProfileIntA` in `EBX`, reads
  the key from the existing `.\\db\\mod_settings.ini` path buffer
  `0x00880830`, stores the result at `0x00DDE080` with default `1`, preserves
  all registers/flags, then jumps to the original continuation `0x00DCB6F0`.

---

## 5. Patcher Integration Plan

File: `tools/patch_darkest_hour.bat` (mirror the identical game-root copy at
`../../patch_darkest_hour.bat` once implementation starts).

1. Add Patch 47 signature constants near Patch 45's constants:
   - `$SIG47_OFFSET = 0x0028AFCA`
   - `$ORIG47_SIG` = bytes `83 BE 64 02 00 00 07`
   - `$PATCH47_SIG` = 7 bytes (`E9 rel32 90 90`)
2. Add `$PATCH47_CHUNKS` with:
   - `Data_P47_MissionType` (fo `0x00499000`)
   - `Cave_P47_CheckMission` (fo `0x00499010`)
   - `Cave_P47_PushOrder` (fo `0x00499070`)
   - `Data_P47_EnableReserveMission` + strings + `Loader_P47_ReadConfig`
     (fo `0x00499080`)
   - `Hook_P47_LoadConfig` (fo `0x00486308`, overriding P17's `jmp 0x00DCB6F0`)
   - `Hook_P47_CheckMission` (fo `0x0028AFCA`)
   - `Hook_P47_PushOrder` (fo `0x0028B02F`)
3. Extend `Check-FileState` to read 7 bytes at `$SIG47_OFFSET`, calculate
   `sig47Orig` / `sig47Patch`, return `Sig47Orig` / `Sig47Patch`, and include
   Patch 47 in the state classification strings.
4. Add the `PATCH47_CHUNKS` apply loop after Patch 45 in `Apply-PatchToFile`.
5. Add `Sig47Patch` to verification failure reporting.
6. Update the `.mod` allocation comments and patched-file `$PATCH_SHA256` /
   verification hash after generating and testing the new patched binary.
7. Confirm the existing Patch 25A bytes at `0x0028B8F4` and all other hooks in
   the `0x0068Axxx`/`0x0068Bxxx` range remain untouched.

---

## 6. Verification Plan

### Stage 0 - Runtime confirmation before patching (debugger gate)

Completed via x64dbg on the running game:

1. Located CHI `CCountry*` through `g_pCountryTable` (`0x0089CAD8`, CHI tag
   enum `12`): country `0x5028A008`, CAI `0x696CA868`, weights `0x696CAB48`.
2. Confirmed `[weights + 0x0E] = 200` for CHI (`reserves`), matching
   `ai/nations/CHI_normal.ai`; nested expression
   `[[[ebp+0xA]+0x120]+0x2EE]` evaluates to `200` in the live game.
3. Located province `5562` at `0x29B62378` (`[0x00AB27B4]` base +
   `5562 * 0x4B2`). Confirmed `+0x12 == 5562`, controller `CHI`,
   `+0x492 == 0x88` (bit `0x80` reserves marker present),
   `+0x48A == 0.0f` (priority zeroed by later filtering despite bit `0x80`).
4. Corrected the classification rule from the pre-debug draft: use flag
   `0x80` + `reserves > 0`; do **not** require `priority != 0`. The earlier
   `flags & 0x4` / `+0x1E` mapping was actually `war_target`.
5. Verified existing Patch 25A live at `0x0068B8F4` is `EB 5F`, which skips
   the reserves branch on its wiped-border path; unrelated non-reserve
   provinces remain on mission `7`.

### Stage 1 - Static patcher verification

1. Verify hook bytes and exact relative jumps against the original binary.
2. Confirm displacement targets:
   - Hook 1 -> `Cave_P47_CheckMission`, cave return -> `0x0068AFD1`
   - Hook 2 -> `Cave_P47_PushOrder`, cave return -> `0x0068B036`
3. Confirm all overwritten instructions are exactly 7 bytes and land on
   instruction boundaries; no overlap with existing patches.
4. Run the patcher's own verification mode on a generated patched copy and
   confirm Patch 47 signature matching plus all prior patches still pass.
5. Completed: generated `Darkest Hour_modified.exe` verifies as
   `Patched (... + Save/SR AI Membership + Garrison AI Reserve Mission)` with
   SHA256 `52F3AD4F2554E68C7B1AD88E3AB637E92CA6C647C5239AC96127E8356033495C`
   (including the `EnableGarrisonReserveMission` switch loader).
   Diff against the prior patched build is limited to the Patch 47 data/caves,
   the `0x00DCB308` config-loader hook, and the two mission hook sites;
   Patch 25A remains `EB 5F` at `0x0068B8F4`; the paused Patch 46 generator
   `--check` still passes with 8/8 pristine hooks and no `.mod` cave conflicts.
6. First play-test (`autosave` vs `autosave2`) found that non-reserve garrison
   units became `none` instead of staying on `anti_partisan_duty`: the
   `0x004E9370` lookup clobbered `EDX` (used to compute the province address),
   and cave 1 stored that clobbered value into `0x00DDE000` when the reserves
   flag test failed. Cave 1 now reloads `EDX = 7` after the call (89 bytes total
   after adding the switch check, still fitting before cave 2 at `0x00DDE070`).

### Stage 2 - Functional verification with debugger/save

The first play-test discovered and corrected the cave 1 `EDX` clobber bug
described in Stage 1 (reserve units were correct; all other garrison units
became `none`). The active game process still holds the old buggy `Darkest
Hour.exe` locked, so verification of the corrected build awaits closing the
game and applying/replacing with the newly generated `Darkest Hour_modified.exe`.

1. Load the autosave on the patched binary, advance at least one game hour,
   and save (or inspect live army state).
2. Verify land unit `type = 4712 id = 374551` / division `22000, 258` now has
   `mission = { type = reserves target = 5562 ... }` (save serialization uses
   `reserves`).
3. Verify a unit in a non-reserve province (e.g. a province without flag
   `0x80`) remains on `anti_partisan_duty` with target equal to its location.
4. Verify a script with `reserves = 0` (e.g. `CHI_defense.ai`) still produces
   only `anti_partisan_duty` for its garrison units.
5. Verify save/reload round-trip keeps `reserves` mission type and does not
   produce errors in the engine log.
6. Verify no mass reassignment or crash; check that non-garrison army
   missions (attack, support_defense, etc.) are unchanged.

### Stage 3 - Regression check

- Confirm existing Patch 25A behavior on wiped wartime front borders still
  holds: such provinces keep mission 7 rather than becoming reserves.
- Confirm Patch 45's save/SR membership logic and other `0x0068xxxx` patches
  remain intact; run the existing verification command if available.

---

## 7. Risks and Open Points

- `FUN_0068AF50` is not defined as a Ghidra function; all patching relies on
  verified byte offsets and instruction boundaries in this plan. Re-disassemble
  before writing hook bytes.
- `province_priorities = 100` alone is not proof of reserve quota; the
  authoritative runtime marker is `CProvince + 0x492` bit `0x80` combined with
  the parsed `reserves` value (`weights + 0x0E`). Priority is intentionally
  not checked because the engine can zero it after setting the marker.
- The Stage 0 debugger check has been completed; it corrected the draft's
  mistaken `+0x1E` reserves / bit `0x4` mapping to `war_target`.
- The scratch mission slot (`0x00DDE000`) is only safe because Hook 1 always
  executes before Hook 2 in the same army iteration; do not add other entry
  paths that reach Hook 2 without Hook 1.

---

## 8. Rollback

- Patch 47 is implemented solely through additive patch chunks and three hook
  sites in `patch_darkest_hour.bat` (two mission hooks plus the config-loader
  interception at `0x00DCB308`).
- Reverting removes Patch 47 chunks/hooks from the patcher and regenerates
  the patched executable from the original; no save data or script files need
  migration because mission type `6` is already valid save format.

---

## 9. Save/Reload Mission Reset Observation (Resolved by Patch 52)

**Status**: **Resolved** by **Patch 52** ([`patch52_persist_ai_missions_on_reload.md`](patch52_persist_ai_missions_on_reload.md)),
controlled by `[AI] PersistAIMissionsOnReload = 1` (default) in `db/mod_settings.ini`.
Root cause was unconditional `CMission::StopMovement` (`0x0050BCA0`) / `CLandArmy::CancelMovement`
calls in `CMilitaryAI::AddLandArmy` (`0x00697CCC`), `CInvasionAI::AddLandArmy` (`0x006A1025`), and
`CInvasionAI::AddNavy` (`0x006A10A9`) during `CMilitaryAI::Activate` (`0x0068FCA0`), followed by
`CFrontAI::AddLandArmy` (`0x00DD3D9E`, Patch 18 Hook 22B tail) and `CGarrisonAI::AddLandArmy`
(`0x0068EE21`) on the first post-reload AI update tick.
*(Historical investigation notes preserved below.)*

### 9.1 Observed save difference

- `scenarios/save games/autosave2.eug` contains 2,093
  `anti_partisan_duty` missions and 100 `reserves` missions.
- `scenarios/save games/autosave3.eug` contains 0 `anti_partisan_duty` and
  0 `reserves` missions. It also has no ordinary land missions; only a few
  `attack` and air/naval orders remain.
- Both saves have `saved = ARG` in the header. Argentina has only 4 land
  units in `autosave2` (3 with no mission, 1 `attack`), so Argentina has no
  garrison missions of its own.
- Therefore the disappearance in `autosave3` is not reserve-specific. All
  ordinary land missions are missing.

### 9.2 Live reload behavior (verified under x32dbg)

- Loading `autosave2` as Germany: Germany kept its 203 saved
  `anti_partisan_duty` missions; every AI-controlled country had mission
  type 0 immediately after load.
- Loading `autosave2` as China: China kept 96 `reserves` and 56
  `anti_partisan_duty` missions; every AI-controlled country had mission
  type 0 immediately after load.
- Immediately after load, `CProvince + 0x492` reserve flags were 0 because
  those flags are runtime data rebuilt by `UpdateGarrisons`, not saved data.
- After the game ran, AI countries rebuilt their missions. On 29 August
  1939, AI China had 69 `reserves` and 41 `anti_partisan_duty` missions;
  later it had 60 and 32. Total AI reserves were 73 and total
  `anti_partisan_duty` missions were 2,021 at that point.

### 9.3 Current conclusion

- On load, the engine keeps the saved land missions of the selected player
  country and clears the land missions of AI-controlled countries.
- The cleared AI missions are temporary. `CGarrisonAI::Update` /
  `UpdateGarrisons` recomputes province flags and reassigns missions on a
  later AI update.
- `autosave3` was saved immediately after reloading `autosave2` as Argentina,
  before the AI had run. That snapshot therefore contains no garrison
  missions.
- The save parser (`CMission::Read` at `0x00514620`) is not the cause; saved
  player-country missions load correctly.
- The exact routine that clears AI missions during load is still unknown.
  It is likely in post-load AI initialization or the load path, but this has
  not been proven.

### 9.4 Next investigation steps

1. Set a hardware write watchpoint on `CLandArmy + 0x264` for a non-player
   unit during save load to catch the exact instruction that writes 0.
2. Trace callers of mission reset paths (`FUN_0050BCA0`, `FUN_0051BD30`,
   `CMission::OrderMission` with type 0) and AI initialization during load.
3. Check whether the same behavior occurs on the unpatched original binary,
   to confirm it is retail engine behavior rather than a patch side effect.
4. Decide whether to preserve AI missions across reload or force an AI
   garrison refresh immediately after load.

### 9.5 Practical workaround

After reloading a save, let the game run at least one AI update/day before
saving or checking the mission list. Saving during the initial paused window
captures the cleared state.
