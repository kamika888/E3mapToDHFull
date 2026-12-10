# Patch 40: Home Territory Terrain Combat Bonus

Status: **IMPLEMENTED - static verification complete (section 8.1). In-game testing showed the bonus reaching
defending divisions only; `EnableHomeTerrainBonus = 2` was added so attacks into an occupied national province
are covered too (mode table in section 1, rebuild recorded in 8.8). The remaining dynamic tests (8.2-8.6) are
still outstanding.**

The combat-tooltip line is **in scope for this patch** (section 5.5), so the bonus is observable in the UI the
moment the numbers are tuned.

## 1. Objective & Gameplay Semantics

Add a new land-combat modifier that makes a division fight better while it is fighting **inside its own
national (core) territory**. The bonus is configured in `db/mod_settings.ini` and is broken down **per terrain
type**, so a country can be given a small bonus on plains and a large one in forests/mountains.

Explicit rules requested:

1. **Home territory = a national province of the unit's country.** Core-set membership is always required; who
   controls the province depends on the mode:
   * `1` (defence mode) additionally requires province controller equality, i.e. the province is still held by
     that country. A national province lost to occupation gives no bonus, and neither does one held by an ally.
   * `2` (attack and defence) drops the controller test, so a division attacking into an occupied national
     province of its own country also benefits. Defending on own-held core soil behaves exactly as in mode `1`.
   The controller test matters because `GetCombatValue` is called with the province being fought over: for a
   defender that is its own province, but for an attacker it is the target province, which is not controlled by
   the attacker whenever it attacks foreign or occupied soil. Mode `1` is therefore defence-only in practice.
   Ownership is irrelevant in both modes.
2. **Expeditionary forces use the origin country, not the recipient.** A Chinese division lent to Japan is
   evaluated as Chinese: it gets the bonus on Chinese core soil and does not get it on Japanese core soil.
3. The bonus is **configurable per terrain type** (plains, forest, mountain, desert, marsh, hills, jungle, urban).
4. The bonus applies to **combat value** and stacks multiplicatively with the existing weather and terrain
   modifiers. Mode `1` reaches defending divisions only (rule 1); mode `2` reaches both attacking and defending
   divisions.

Formula, applied to the division's combat value once per evaluation:

```
combat_value_after = combat_value_before * (1 + HomeBonus[terrain])
```

`HomeBonus[terrain]` is a signed fraction (`0.15` = +15%, `-0.10` = -10%).

## 2. Engine Hook Selection

### 2.1 The single place where terrain reaches a division's combat value

`CDivision::GetCombatValue` at **`0x005005B0`** (`__thiscall`, `RET 0x10`) is the engine helper that turns a
division's raw stats into the value used for combat resolution and for AI strength estimates. Its arguments are
`(CDivision* this, char use_toughness, char org_flag, int province_id, char unknown)`; the province id arrives
on the stack and the province is resolved through `0x004E9370`.

Relevant block, verified byte-for-byte in `Darkest Hour_modified.exe`:

| VA | Instruction | Meaning |
|---|---|---|
| `0x005007B1` | `MOV EAX,[ESP+0x18]` | load `province_id` argument |
| `0x005007B7` | `JLE 0x005008AF` | no province -> skip terrain block |
| `0x005007BD` | `PUSH EAX; CALL 0x004E9370` | `CProvince*` -> `EDI` |
| `0x005007C8` | `MOV EAX,[EDI+0x254]` | terrain id |
| `0x005007D1` | `JZ 0x005008AF` | terrain 8 (sea) -> skip |
| `0x005007D8` | `JZ 0x005008AF` | terrain 9 (ocean) -> skip |
| `0x005007E9` | `CALL 0x0044D5B0` | weather modifier -> `[ESP+0x14]` |
| `0x00500813` | `CALL 0x0044D660` | terrain modifier -> `[ESP+0x14]` |
| `0x00500832` | `MOV ECX,EDI; CALL 0x004ECF60` | province factor, result in `ST(0)` |
| `0x00500839` | `FCOMP [0x007E3380]` | consumes that `ST(0)` |

`[ESP+0x14]` is the running multiplicative accumulator. Both weather and terrain fold into it with the exact
same pattern (`FLD modifier; FADD 1.0f; FMUL [ESP+0x14]; FSTP [ESP+0x14]`), which is the pattern the new bonus
should copy so it lands in the same multiplication chain.

`0x005005B0` is also what `CFrontAI` uses for `en_str` (see `docs/engine/front_ai.md`, section on
`0x006829B0`), so the bonus automatically becomes visible to AI strength scoring - intended, because the AI
should evaluate a homeland defender as stronger.

### 2.2 Hook site

**`0x00500832`**, 7 bytes `8B CF E8 27 C7 FE FF` (`MOV ECX,EDI; CALL 0x004ECF60`), relative to the function
start, i.e. `/F` offset `0x00100832`.

Why here:

* `EDI` is already the live `CProvince*` and `ESI` is the live `CDivision*`; no reloading is needed.
* The x87 stack is empty at this point, so a cave can use `ST(0)` freely as long as it restores the single
  return value of `0x004ECF60`.
* The value is applied before the `FCOMP` at `0x00500839`, so it is part of the final combat value.
* It is *inside* the `province_id > 0` and `terrain != 8/9` guards, so no water/global-province special cases
  are needed.

Replacement: `E9 <rel32 to cave>` + `90 90`. The cave re-executes the two displaced instructions and jumps back
to `0x00500839`.

## 3. Data Sources

### 3.1 National / core province membership

`CCountry + 0xE8B2` (`59570`) is `CSet<int> m_CoreProvinces` (see `docs/engine/nuclear_ai.md` and
`docs/engine/README.md`). Membership is tested through the container vtable:

```
PUSH prov_id
LEA  ECX, [country + 0xE8B2]
MOV  EAX, [ECX]
CALL dword ptr [EAX + 0x24]        ; -> AL = 1 / 0
ADD  ESP, 4
```

This is the same sequence already used by the Patch 26 cave (`0x00DD6C5C`) in this executable, so the calling
convention and vtable slot are proven in this build.

`CProvince + 0x12` is the province id. `CProvince + 0x3D8` is the controlling `CCountry*` and is compared
against the origin country pointer (pointer equality - both come from the same country table):

```
CMP [prov + 0x3D8], <origin country>
JNE  no_bonus                      ; lost to occupation -> no bonus
```

`CProvince + 0x3D4` (legal owner) is deliberately **not** consulted: occupation changes the controller, not the
owner, so only the controller test can implement "no bonus once the homeland is occupied".

Two consequences worth stating explicitly: in mode `1` an allied country controlling your national province
suppresses the bonus, and a division attacking into an enemy-occupied province of its own country gets no bonus
until the province is retaken. Mode `2` skips the controller comparison entirely, which is what makes the bonus
reach attackers: the core-set test alone then decides, so the value applies while a country fights over its own
national provinces regardless of who currently holds them.

Implementation note: pointer equality is correct because both pointers come from the global country table. If
testing ever shows a mismatch, compare the 16-bit tags instead - `[prov + 0x0E]` (controller tag) against
`[country + 0x06]` (country tag) - which is independent of object identity.

### 3.2 Expeditionary origin country

`0x00522770` (`__thiscall`, `ECX = CLandArmy*`, no arguments) returns the **origin** country:

```
EAX = *(COUNTRY_TABLE + army[+0x146] * 4)   ; +0x146 = original owner tag
if (EAX == NULL) EAX = army[+0x248]         ; fallback: current owner Country*
```

For expeditionary forces `+0x146` keeps the donor's tag while `+0x248` is the recipient, so this getter already
implements the requested semantics (also relied on by the STEM/`ground_def_eff` fixes in
`docs/plans/plan_stem_phase4_scenario_fixes_and_gde.md`). The parent army of a division is `CDivision + 0x6C`
(confirmed at `0x0050071B` / `0x00500769`, where it is dereferenced as `[army + 0x22]` = division list and
`[army + 0x248]` = owner pointer).

Both the pointer and the returned country must be NULL-checked.

### 3.3 Terrain enumeration

Index order is the engine's own, taken from the string table at `0x00848EC0` and cross-checked against
`CProvince + 0x254` values in `map/Map_3/Province.csv`:

| Index | Terrain | INI key |
|---|---|---|
| 0 | Plains | `HomeBonusPlains` |
| 1 | Forest | `HomeBonusForest` |
| 2 | Mountain | `HomeBonusMountain` |
| 3 | Desert | `HomeBonusDesert` |
| 4 | Marsh | `HomeBonusMarsh` |
| 5 | Hills | `HomeBonusHills` |
| 6 | Jungle | `HomeBonusJungle` |
| 7 | Urban | `HomeBonusUrban` |
| 8 | Ocean | (never reached; excluded upstream) |
| 9 | River | (never reached; excluded upstream) |
| 10+ | None / unknown | (masked by the `>= 8` guard) |

## 4. Configuration Surface (`db/mod_settings.ini`)

New section, appended after `[FrontAI]` (all other sections in that file follow the same blank-line + comment
style):

```ini
[Combat]
; Home territory combat bonus: divisions fighting inside a province that is a
; NATIONAL (core) province of their own country.
; Expeditionary forces use their ORIGIN country, not the recipient.
; Legal ownership is not checked.
; 0 = feature disabled (vanilla behaviour)
; 1 = enabled only while that country still controls the province (defense only;
;     a national province lost to occupation gives no bonus)
; 2 = enabled for both attack and defense (controller is ignored, so a division
;     attacking into an occupied national province of its own country benefits)
EnableHomeTerrainBonus = 0

; Multipliers, as a fraction: 0.15 = +15% combat value in that terrain.
; Applied multiplicatively with terrain/weather.
HomeBonusPlains = 0.00
HomeBonusForest = 0.00
HomeBonusMountain = 0.00
HomeBonusDesert = 0.00
HomeBonusMarsh = 0.00
HomeBonusHills = 0.00
HomeBonusJungle = 0.00
HomeBonusUrban = 0.00
```

Defaults are deliberately **off / all zero** so an unmodified installation behaves exactly like the current
build and the bonus only appears once a designer tunes the numbers. Suggested starting values, for the comment
block only (not active): Plains `0.05`, Desert `0.00`, Hills `0.10`, Forest `0.15`, Jungle `0.15`,
Urban `0.10`, Marsh `0.10`, Mountain `0.20`.

Note: `db/mod_settings.ini` is folded into the multiplayer checksum by the checksum patch, so all players in a
session must use the same file - this is normal for every existing toggle in that file.

## 5. Implementation Blueprint

All new code and data live in a **new 64 KB tail appended to the `.mod` section** (see 5.6). No existing cave is
moved, so no relative jump anywhere else has to be re-assembled.

### 5.1 Data block - `0x00DD9000` (208 bytes, plus the tooltip scratch below)

| VA | Size | Initial | Contents |
|---|---|---|---|
| `0x00DD9000` | 4 | `0` | `g_bEnableHomeTerrainBonus` |
| `0x00DD9004` | 32 | `0.0` x8 | `g_HomeBonus[0..7]` |
| `0x00DD9024` | 4 | `0.0` | `g_HomeBonusScratch` (saved `ST(0)`) |
| `0x00DD9030` | 7 | | `"Combat\0"` |
| `0x00DD9038` | 24 | | `"EnableHomeTerrainBonus\0"` |
| `0x00DD9050` | 16 | | `"HomeBonusPlains\0"` |
| `0x00DD9060` | 16 | | `"HomeBonusForest\0"` |
| `0x00DD9070` | 18 | | `"HomeBonusMountain\0"` |
| `0x00DD9082` | 16 | | `"HomeBonusDesert\0"` |
| `0x00DD9092` | 15 | | `"HomeBonusMarsh\0"` |
| `0x00DD90A1` | 15 | | `"HomeBonusHills\0"` |
| `0x00DD90B0` | 16 | | `"HomeBonusJungle\0"` |
| `0x00DD90C0` | 15 | | `"HomeBonusUrban\0"` |
| `0x00DD90D0` | 18 | | `"BM_HOME_TERRITORY\0"` (localization key for the tooltip line) |
| `0x00DD9300` | 256 | `0` | `g_TooltipScratch` (one formatted line, see 5.5) |

`0x00DD9300` sits after the two INI readers (`0x00DD9200` / `0x00DD9240`, each ~`0x40` bytes as their Patch 24
originals are), so no reader overlaps the scratch buffer.

**As built:** the init cave holds 146 bytes (nine keys), so it is placed at `0x00DD90E8` instead of `0x00DD9100` -
the `0x00DD9100..0x00DD917F` gap before the combat cave is only 128 bytes, while `0x00DD90E8..0x00DD9180` is 152.
Everything else uses the addresses in this plan. See 8.7 for the final layout.

### 5.2 Combat hook cave - `Cave_P40_HomeTerrainBonus` @ `0x00DD9180` (~125 bytes)

```
    mov     ecx, edi                        ; displaced 8B CF
    call    0x004ECF60                      ; displaced E8 27 C7 FE FF
    fstp    dword [0x00DD9024]              ; park the province-factor return value
    cmp     dword [0x00DD9000], 0
    je      .done
    mov     eax, [esi+0x6C]                 ; parent CLandArmy*
    test    eax, eax
    je      .done
    mov     ecx, eax
    call    0x00522770                      ; origin country (exp-force aware)
        test eax, eax
    je      .done
    cmp     dword [0x00DD9000], 1           ; mode 1 = defence only
    jne     .skip_controller
    cmp     dword [edi+0x3D8], eax          ; still controlled by that country?
    jne     .done                           ; occupied national province -> no bonus
.skip_controller:
    mov     edx, [edi+0x12]                 ; province id
    push    edx
    lea     ecx, [eax+0xE8B2]               ; &m_CoreProvinces
    mov     eax, [ecx]
    call    dword [eax+0x24]                ; CSet::Contains(prov_id); RET 4, pops its own argument
    test    al, al
    je      .done
    mov     eax, [edi+0x254]                ; terrain id
    cmp     eax, 8
    jae     .done
    fld     dword [eax*4 + 0x00DD9004]      ; g_HomeBonus[terrain]
    fadd    dword [0x007E3374]              ; + 1.0f
    fmul    dword [esp+0x14]                ; * accumulator
    fstp    dword [esp+0x14]
.done:
    fld     dword [0x00DD9024]              ; restore ST(0) for 0x00500839
    jmp     0x00500839
```

Invariants the cave must satisfy:

* `ESI`/`EDI`/`EBX` are never written (they hold the division, the province and the caller's frame value at the
  hook site).
* `ESP` is balanced; the single `push` is undone by the callee before `[ESP+0x14]` is read again - no
  `add esp, 4` after that call. The `CSet` membership slot is callee-cleans: vanilla call sites on the same
  `+0xE8B2` set (`0x00467CB0 call [edx+0x24]`, `0x00486A95 call [eax+0x24]`) never touch `ESP` afterwards and
  continue straight into their own stack accesses, which would break immediately if the argument were left on
  the stack. The `True`/`False` caller-clean case (`0x004E9370`) is the only `add esp, 4` left in either cave.
* The x87 stack is exactly balanced, and `ST(0)` on exit is the untouched return value of `0x004ECF60`.
  Parking it in a global instead of leaving it in `ST(1)` avoids depending on whether `CSet::Contains` or
  `0x00522770` ever touches the FPU.
* `0x007E3374` is the engine's `1.0f` constant already used by both vanilla modifier folds.

### 5.3 INI loader cave - `Cave_P40_Init` @ `0x00DD90E8` (146 bytes)

Same shape as `Cave_P33_Init` (`0x00DD8E90`): save `EAX/ECX/EDX/ESI`, read every key, restore, then
`jmp 0x00DCB0C0`.

```
    push eax
    push ecx
    push edx
    push esi
    mov  eax, <"EnableHomeTerrainBonus">
    mov  edx, 0x00DD9000
    call fn_P40_ReadIntINI
    mov  eax, <"HomeBonusPlains">      ; repeated for all 8 keys
    mov  edx, 0x00DD9004
    call fn_P40_ReadFloatINI
    ...
    pop  esi
    pop  edx
    pop  ecx
    pop  eax
    jmp  0x00DCB0C0
```

`fn_P40_ReadIntINI` / `fn_P40_ReadFloatINI` (`0x00DD9200` / `0x00DD9240`) are byte-copies of the Patch 24
helpers `0x00DD63BB` / `0x00DD6380` with **two changes**: the section-string immediate `0x00DCAB40` (`"AI"`)
becomes `0x00DD9030` (`"Combat"`), and the float reader's external `call 0x00DCAF49` (the string-to-float parser)
must be re-encoded for its new address - a raw byte copy leaves the old displacement and would call `0x00DCDDC9`.

**As built:** the float reader's call was re-encoded from `E8 96 4B FF FF` to `E8 16 1D FF FF` (target still
`0x00DCAF49`); the integer reader has no external relative branch. Everything else (`GetPrivateProfileStringA` via IAT `[0x00DCAAEC]`, key in
`EAX`, destination in `EDX`, buffer `0x00DCAAF0`, size `0x10`, default `0x00DD6360`, file `0x00880830`, float
parse via `0x00DCAF49`) stays identical. That buffer is reused safely because this loader runs after every other
INI chain step and the string is consumed immediately.

Fallback if new readers are judged too invasive: drop the `[Combat]` section and put the same keys under `[AI]`,
which needs no new reader code at all. This is a cosmetic trade-off only, and the plan below assumes `[Combat]`.

### 5.4 Hook sites

| Hook | VA | File offset | Len | Replacement |
|---|---|---|---|---|
| `Hook_P40_InitChain` | `0x00DD8ED2` | `0x00493ED2` | 5 B | `jmp 0x00DD90E8` (replaces the chain tail `jmp 0x00DCB0C0` written by Patch 33) |
| `Hook_P40_HomeTerrainBonus` | `0x00500832` | `0x00100832` | 7 B | `jmp 0x00DD9180; nop; nop` |
| `Hook_P40_TooltipLine` | `0x005E6426` | `0x001E6426` | 5 B | `jmp 0x00DD9400` |

`0x00DD8ED2` is inside the Patch 33 init block, so the Patch 40 chunk must be applied **after** the Patch 33
chunk (the script already applies patches in numeric order). The chain itself is unchanged:
`... -> Cave_P31_Init2 (0x00DD8B70) -> Cave_P33_Init (0x00DD8E90) -> Cave_P40_Init -> 0x00DCB0C0`.
Any later patch that wants an INI key must then hook `Cave_P40_Init`'s exit instead of `0x00DD8ED2`.

### 5.5 Combat-tooltip display - `Cave_P40_TooltipLine` @ `0x00DD9400` (~180 bytes)

The bonus is printed as its own line in the combat tooltip, with the engine's own modifier-line format, so it
reads exactly like the existing `Forest: +15.00` style entries.

#### 5.5.1 Evidence (verified in `Darkest Hour_original.exe`)

The tooltip text for a combat division is built by the function at **`0x005E6080`** (`__thiscall`, returns a
`char*` that points at the global text buffer `0x00CDB358`). It has no direct caller - it is reached through a
vtable - so it is not a Ghidra-defined function and had to be created manually to decompile it.

| VA | Instruction / fact | Meaning |
|---|---|---|
| `0x005E620F` | `MOV EAX,[EBX+0x6C]` -> `[EAX+0x248]` | `EBX` is the `CDivision*`, `+0x6C` the parent `CLandArmy*`, `+0x248` its country |
| `0x005E6240` | `FLD [EBX+0xF4]` | organisation read, independently confirms `EBX` = `CDivision*` |
| `0x005E638D` | `MOV EBP,[EBX+0x3E]` | walks the per-division modifier node list |
| `0x005E63CC` | `CALL 0x004B85E0` | maps a modifier id to its `BM_*` localization key |
| `0x005E6412`, `0x005E6550` | `MOVSD ... 0x00CDB358` | each formatted line is appended to the global text buffer |
| `0x005E6426` | `MOV EAX,[ESP+0x14]` | first instruction after the modifier loop; both the empty-list and the exhausted-list paths converge here |
| `0x005E642A` | `MOV ECX,[EAX+0x32]` | |
| `0x005E642D` | `MOV EAX,[ESP+0x120]` | |

Formatting resources reused unchanged:

| VA | Value |
|---|---|
| `0x0085C16C` | `"%s: %s%.2f\n"` - the exact format every existing modifier line uses |
| `0x0083D360` | `"+"` (`0x0083D364` is `"-"`, `0x0088EBF8` is the empty prefix) |
| `0x007E4088` | `100.0f` |
| `0x007E3380` | `0.0f` |
| `0x0042B6C9` | localization lookup, `__thiscall` with `ECX = 0x00893508`, key pushed, returns the label text; ends in `RET 4`, so the callee pops the key |
| `0x007A630A` | `sprintf(dest, fmt, ...)`, cdecl |

Province resolution for the display differs from the combat hook (which receives the province id as an
argument), because the tooltip only has the division:

* in combat (`[army+0x128] > 0`): `pCombat = **(CCombat***)(army + 0x120)`, battle province `[pCombat+0x78]` -
  this is the same province `GetCombatValue` scores, including for an attacker standing in the adjacent province;
* otherwise: the army's own province id at `[army+0x0C]`, resolved through `0x004E9370`.

#### 5.5.2 Hook site

**`0x005E6426`**, 5 bytes `8B 44 24 14 8B` (`MOV EAX,[ESP+0x14]` plus the first byte of the following
`MOV ECX,[EAX+0x32]`), file offset `0x001E6426`. Replacement: `jmp 0x00DD9400` (5 bytes, no padding needed).

Because the 5-byte jump cuts the 3-byte `MOV ECX,[EAX+0x32]` at `0x005E642A`, the cave must re-execute **both**
overwritten instructions and return to `0x005E642D`. `ECX` produced by that instruction is live at the
`CALL [EDX+0x20]` at `0x005E643F`, so the two instructions must run **after** `popad`, never before it.

No other patch in `tools/patch_darkest_hour.bat` writes inside `0x005E6xxx`.

#### 5.5.3 Cave

```
Cave_P40_TooltipLine:
    pushad                                  ; every register below is used freely
    cmp     dword [0x00DD9000], 0
    je      .done
    mov     ebx, [ebx+0x6C]                 ; CLandArmy* (EBX = CDivision* at the hook)
    test    ebx, ebx
    je      .done
    mov     ecx, ebx
    call    0x00522770                      ; origin country (exp-force aware) -> EAX
    test    eax, eax
    je      .done
    mov     ebp, eax                        ; origin country
    cmp     dword [ebx+0x128], 0            ; in combat?
    je      .army_prov
    mov     edx, [ebx+0x120]                ; combat list container
    test    edx, edx
    je      .army_prov
    mov     edx, [edx]                      ; CCombat*
    test    edx, edx
    je      .army_prov
    mov     edi, [edx+0x78]                 ; battle CProvince*
    test    edi, edi
    jne     .have_prov
.army_prov:
    movzx   edx, word [ebx+0x0C]            ; army current province id
    push    edx
    call    0x004E9370                      ; CProvince* -> EAX
    add     esp, 4
    mov     edi, eax
.have_prov:
    test    edi, edi
    je      .done
    cmp     dword [0x00DD9000], 1           ; mode 1 = defence only
    jne     .skip_controller
    cmp     dword [edi+0x3D8], ebp          ; still controlled by the origin country?
    jne     .done                           ; occupied national province -> no line
.skip_controller:
    mov     edx, [edi+0x12]                 ; province id
    push    edx
    lea     ecx, [ebp+0xE8B2]               ; &m_CoreProvinces
    mov     eax, [ecx]
    call    dword [eax+0x24]                ; CSet::Contains; RET 4, pops its own argument
    test    al, al
    je      .done
    mov     eax, [edi+0x254]                ; terrain id
    cmp     eax, 8
    jae     .done
    fld     dword [eax*4 + 0x00DD9004]      ; g_HomeBonus[terrain]
    fcomp   dword [0x007E3380]              ; compare with 0.0f
    fnstsw  ax
    test    ah, 0x41                        ; C3|C0 set -> value <= 0
    jnz     .done                           ; nothing to show
    mov     eax, [edi+0x254]
    fld     dword [eax*4 + 0x00DD9004]
    fmul    dword [0x007E4088]              ; fraction -> percent
    sub     esp, 8
    fstp    qword [esp]                     ; sprintf argument (double)
    push    0x0083D360                      ; "+"
    push    0x00DD90D0                      ; "BM_HOME_TERRITORY"
    mov     ecx, 0x00893508
    call    0x0042B6C9                      ; localized label -> EAX; it is RET 4, so no add esp here
    push    eax                             ; %s  (label)
    push    0x0085C16C                      ; "%s: %s%.2f\n"
    push    0x00DD9300                      ; g_TooltipScratch
    call    0x007A630A                      ; sprintf
    add     esp, 0x18
    mov     edi, 0x00CDB358                  ; append to the engine tooltip buffer
    xor     eax, eax
    mov     ecx, -1
    cld
    repne   scasb
    dec     edi                             ; -> terminating NUL
    mov     esi, 0x00DD9300
.copy:
    lodsb
    stosb
    test    al, al
    jnz     .copy
.done:
    popad
    mov     eax, [esp+0x14]                 ; displaced instruction
    mov     ecx, [eax+0x32]                 ; displaced, cut by the jump
    jmp     0x005E642D
```

Invariants:

* `pushad`/`popad` bracket everything, so `EBX`/`EBP`/`ESI`/`EDI` reach `0x005E642D` unchanged apart from the two
  deliberately re-executed instructions; the stack is balanced because every push pair is consumed.
* The x87 stack is empty on both entry and exit - the two `FLD`s are both popped.
* `0x00CDB358` is the same buffer the surrounding code has just written the modifier lines into; appending
  there makes the new line appear after the last modifier line and inside the measured tooltip text.
* The buffer is a `.data` BSS scratch region; the next referenced global begins at `0x00CDB8C3`, i.e. the region
  is at most `0x56B` bytes, and the engine already appends ~10-20 lines to it for a normal division.
* `g_TooltipScratch` is private to this cave, so a re-entrant call (tooltip for a second division) cannot mix
  lines.

#### 5.5.4 Localization

One new row in `config/modtext.csv` (the mod's localization file; the engine parses all `config/*.csv`), in the
same 11-column layout as the existing `BM_*` rows in `config/text.csv`:

```
BM_HOME_TERRITORY;Home Territory;Home Territory;Home Territory;Home Territory;Home Territory;Home Territory;Home Territory;Home Territory;;;X
```

Wording deliberately parallels the `BM_*` terrain labels, so the line reads `Home Territory: +15.00` next to
`Forest: +10.00`. The percentage sign is omitted because the shared format string does not print one for any
existing modifier; adding one would make this the only line with a trailing `%`.

### 5.6 `.mod` section expansion (64 KB -> 128 KB)

The section is full: the last code byte in use is `0x00DD8FFC` (Patch 33 block), leaving only 3 unused bytes
before `0x00DD9000`. Existing patches account for 104 chunks, and the largest free gap anywhere in the section is
237 bytes (`0x00DCC313`) - not enough for the ~700 bytes of new code, strings and scratch buffers, so the section is extended. This is the same operation the script performed when it grew
`.mod` from 32 KB to 64 KB, and `.mod` is the last section, so no other RVA moves.

| File offset | Current bytes | Current value | New bytes | New value |
|---|---|---|---|---|
| `0x00000150` | `AJCdAA==` (`00 90 9D 00`) | `SizeOfImage = 0x009D9000` | `AJCeAA==` (`00 90 9E 00`) | `0x009E9000` |
| `0x000002A0` | `AAABAA==` (`00 00 01 00`) | `.mod` VirtualSize `0x10000` | `AAACAA==` (`00 00 02 00`) | `0x20000` |
| `0x000002A8` | `AAABAA==` | `.mod` SizeOfRawData `0x10000` | `AAACAA==` | `0x20000` |

Plus `SetLength` at script line ~1944: `0x00494000` -> `0x004A4000` (raw `0x00484000` + `0x20000`).
`VirtualAddress` (`0x9C9000` RVA), `PointerToRawData` (`0x00484000`) and the RWX characteristics are unchanged.
`0x00DD9000` (`RVA 0x9D9000`) is the first byte of the new tail, i.e. file offset `0x00494000`
(`PointerToRawData 0x00484000` + the original `0x10000` section size).

## 6. Patcher Integration (`tools/patch_darkest_hour.bat`)

Follow the existing per-patch idiom:

1. Add a `Patch 40: Home Territory Terrain Combat Bonus` comment block describing the feature, the INI keys and
   the `.mod` expansion.
2. Add the chunk array: the three header/expansion chunks above, the `0x00DD9000` data block (INI values,
   strings, `BM_HOME_TERRITORY` key, `g_TooltipScratch`; one chunk per logical block), the `0x00DD90E8` init
   cave, the `0x00DD9180` combat hook cave, the `0x00DD9200` reader pair, the `0x00DD9400` tooltip cave, and the
   three hook bytes (`0x00500832`, `0x00DD8ED2`, `0x005E6426`).
3. Add `Sig40Orig` / `Sig40Patch` signatures and extend the `Check-FileState` / `Apply-PatchToFile` verify list
   so the patch stays idempotent and refuses to run on an unexpected build.
4. Extend the version banner text (`Patch 40 - Home Territory Terrain Combat Bonus`).
5. Add the `[Combat]` append block next to the existing `[NuclearAI]` append (script line ~2016) so a user with
   an older `mod_settings.ini` still gets the section. Because the file ships with the section, this is only a
   safety net; the ini itself is edited directly.
6. Keep `tools/patch_darkest_hour.bat` and the game-root copy
   (`.../Darkest Hour A HOI Game/patch_darkest_hour.bat`) byte-identical, as the repo docs require.

Keep all base64 chunks single-line and the file CRLF, as the existing script does.

## 7. Regression / Interaction Audit

1. **Water, province 0, occupied provinces**: the bonus never executes for terrain 8/9 or `province_id <= 0`
   because the cave is inside the existing guards. An extra `cmp eax, 8 / jae` guard protects against future
   terrain ids, and in mode `1` the `[prov+0x3D8] == origin country` comparison suppresses the bonus in any
   province the country no longer controls (mode `2` deliberately omits that test). Province control does not
   change mid-battle, so a defender keeps the bonus for the whole battle even while losing it.
2. **Naval and air units**: only `CDivision::GetCombatValue` is hooked, so ships and air wings are untouched.
3. **Rebels / partisans**: `REB` typically has no core set entries; `Contains` simply returns 0 and no bonus
   applies. No NULL dereference because both the army and the country are checked.
4. **Reserves / support units with no parent army**: `[div+0x6C] == 0` is skipped.
5. **AI strength scoring**: because `CFrontAI` scores hostile divisions through the same helper, AI estimates
   will include the bonus. That is desirable, but it changes front ratios in savegames where the bonus is
   enabled - document it in the feature description.
6. **Double application**: `0x005005B0` is a pure function of its inputs; each division contributes once per
   side per evaluation, so the multiplier cannot accumulate across hours.
7. **Multiplayer**: no new savegame fields and no new network messages, so the save format is unchanged. The
   config file is already part of the checksum.
8. **Checksum**: changing `db/mod_settings.ini` changes the displayed checksum (expected, same as any toggle).
9. **Performance**: one extra virtual call plus a handful of loads per `GetCombatValue`, and only when the
   feature is enabled. Must be measured on a large late-war save (see 8.5).
10. **Existing patches**: nothing is relocated; the only shared byte ranges are the Patch 33 chain tail (5 bytes),
    the two vanilla instructions at `0x00500832` and the five bytes at `0x005E6426`, which the caves
    re-execute verbatim.
11. **Tooltip cost**: the display cave runs once per tooltip build (hover/selection), not per hour tick, and only
    calls accessors the same function already uses. It cannot affect simulation results, because it never
    writes to `CDivision`, `CProvince` or any config value.

## 8. Verification Plan

Executed after approval, in this order. No step may be skipped, and results are recorded in this document.

### 8.1 Static / build
* Run the unified patcher against a pristine `Darkest Hour.exe`; confirm `Apply-PatchToFile` reports every
  signature (1..40) as applied and a second run reports "already patched".
* Confirm the patched executable is byte-identical to the mod's `Darkest Hour_modified.exe` once that file is
  regenerated from the same script.
* Disassemble the patched binary and confirm: `0x00DD9000` data block contents, `0x00DD90E8` init cave with the
  correct key pointers and `jmp 0x00DCB0C0`, `0x00DD9180` combat hook cave, `0x00DD9400` tooltip cave with
  correct displacements, and the three hook sites `0x00500832` / `0x00DD8ED2` / `0x005E6426`.
* Confirm the localization key resolves: load the game and check that `BM_HOME_TERRITORY` is found in
  `config/modtext.csv` (a missing key would print `UNKNOWN_STRING_WANTED` and log the failure).
* Confirm the PE header now reports `.mod` VirtualSize/SizeOfRawData `0x20000` and `SizeOfImage 0x009E9000`, and
  that the file length is `0x004A4000`.

### 8.2 Boot and config parse
* Launch the game with `EnableHomeTerrainBonus = 0` and confirm it reaches the main menu and loads the E3Map
  scenario without exceptions (this alone proves the expanded section is mapped and the chain still terminates).
* Set `EnableHomeTerrainBonus = 1` and a single non-zero value (`HomeBonusPlains = 1.00`) and confirm the value
  lands in `0x00DD9004` after startup (debugger read; `0x00DD9000` must read `1`). Repeat with `2` and confirm
  the flag reads `2`.

### 8.3 Combat-value check (deterministic)
* Use a save where a country is fighting on its own core soil. With the savedebug/telemetry output, compare a
  front's `en_str` for the same enemy divisions before and after setting `HomeBonusPlains = 1.00`: the value must
  exactly double for plains-province targets, and stay unchanged for a non-core province of the same terrain.
* Repeat with `HomeBonusForest = 0.15` on a forest province and confirm a `x1.15` delta.

### 8.4 Expeditionary-origin check
* Lend divisions from country A to country B (e.g. `CHI` expeditionary forces to `JAP`).
* In an A-core province, the lent divisions must receive A's bonus; in a B-core province they must receive none
  (and vice versa for B's own divisions). This is the key semantic test for `0x00522770`.
* Also test an occupied homeland province (core of A, controller B): with mode `1` **no** bonus may apply to
  A's divisions, because the controller check is an explicit requirement. With mode `2` the bonus **must** apply
  when A attacks into that province (and the tooltip line must appear).

### 8.5 Disabled-path equivalence
* With `EnableHomeTerrainBonus = 0`, run the same save for several in-game months and confirm combat outcomes
  and `en_str` telemetry are identical to the pre-patch build (git-checkout the old executable for comparison).
* Measure hour-tick wall time on a large 1944 save with the feature on (all bonuses non-zero) versus off; record
  both numbers. Any regression above a few percent must be reported.

### 8.6 Combat-tooltip check
* Hover a division in a combat in a core province of its own country with `HomeBonusPlains = 1.00`: the tooltip
  must contain exactly one line `Home Territory: +100.00`, placed after the existing modifier lines, and the
  tooltip box must grow to include it.
* Update the bonus while the game is running only through a restart (the INI is read once); after restarting with
  `HomeBonusForest = 0.15`, the same line must read `+15.00` in a forest province and disappear in a plains
  province with `HomeBonusPlains = 0`.
* With a stack of divisions from two countries (one national, one expeditionary) verify each tooltip shows the
  line for its own origin country: lent divisions must show `+0.00`-equivalent absence on foreign soil and a
  value on their own core soil.
* Confirm the line is absent when: feature disabled, province occupied (`controller != origin`, mode `1` only),
  province not a core of the origin, terrain 8/9, or the configured value is `0`.
* Verify the tooltip still renders correctly for a large stack and in each of the vanilla terrains, i.e. the
  appended line does not clip the existing lines (buffer/`0x00CDB358` sanity).

### 8.1 Results (static / build) - PASS

Executed 2026-12-09 against the pristine `Darkest Hour_original.exe`
(SHA256 `7A1AE8BB802377B6C9EC808F420ACE58475D1816464390422CF97AD450A51EB4`).

* `tools\patch_darkest_hour.bat "Darkest Hour_original.exe"` completed and wrote
  `Darkest Hour_modified.exe` with SHA256
  `B9BAD3508B4CBE802BED3D903451CD282099771BDA30FFB1374A8A8A2581BA72` (the pre-mode-2 build was
  `5D1A57E1D052FD08D4CBB906EEF9AC96B7B1563CBD6C0E3B559E84D4812C2F24`).
* A second run from the same pristine source produced the identical hash - the patch is idempotent.
* `-Verify` reports `Darkest Hour_original.exe : Original` and `Darkest Hour_modified.exe : Patched
  (All Fixes + ... + DivName NULL Guard + Home Territory Terrain Bonus)`.
* PE header: `.mod` VirtualSize = SizeOfRawData = `0x20000`, `SizeOfImage = 0x009E9000`, file length
  `0x004A4000`.
* Byte-level checks of the regenerated binary:
  * `0x00DD9000`: enable flag `0`, eight `0.0f` bonuses, and the `"Combat"`, `EnableHomeTerrainBonus`,
    `HomeBonus*` and `BM_HOME_TERRITORY` strings at the documented offsets.
  * `0x00DD9200`: the copied float reader resolves `call 0x00DCAF49` (verified by disassembly), and
    `0x00DD9240` reads the enable flag.
  * `0x00DD90E8`: init cave reads all nine keys and ends with `jmp 0x00DCB0C0`.
  * `0x00DD9180`: combat cave ends with `jmp 0x00500839`; `0x00DD9400`: tooltip cave ends with
    `jmp 0x005E642D`.
  * Hook bytes: `0x00500832` = `E9 49 89 8D 00 90 90`, `0x005E6426` = `E9 D5 2F 7F 00`,
    `0x00DD8ED2` = `E9 11 02 00 00` (jumps to the init cave at `0x00DD90E8`).
  * In both caves the `CSet::Contains` call is followed directly by `test al, al` - no stack cleanup, because
    the slot is callee-cleans (see 5.2). Cave sizes therefore settled at 110 bytes (`0x00DD9180`) and
    263 bytes (`0x00DD9400`) rather than the initially estimated 113/266; the mode-2 gate later added 9 bytes
    to each cave (119 / 272, see 8.8).
  * Two build-level defects found and fixed during verification (not present in the regenerated binary): a raw
    byte copy of the Patch 24 float reader left a stale relative `call` (`0x00DCDDC9` instead of `0x00DCAF49`),
    and both caves initially carried a spurious `add esp, 4` after the membership test. Both are documented in
    5.2 and 5.3.
* `config/modtext.csv` contains the `BM_HOME_TERRITORY` row immediately before `#EOF`; the engine's
  resolution of that key is covered by the tooltip test in 8.6.

### 8.2 - 8.6 Status (OUTSTANDING)

Not run. A `Darkest Hour.exe` process was already running when the patch was built, so the boot test, the
combat-value/exeditionary checks and the tooltip checks could not be executed without terminating the user's
session. They must be run on the next game launch with the patched binary; 8.1 only proves that the file is
structurally correct.

### 8.7 As-built layout

| VA | Size | Item |
|---|---|---|
| `0x00DD9000` | 232 | data block (flag, 8 bonuses, scratch, strings) |
| `0x00DD90E8` | 146 | `Cave_P40_Init` |
| `0x00DD9180` | 119 | `Cave_P40_HomeTerrainBonus` |
| `0x00DD9200` | 59 | `fn_P40_ReadFloatINI` |
| `0x00DD9240` | 77 | `fn_P40_ReadIntINI` |
| `0x00DD9300` | 256 | `g_TooltipScratch` |
| `0x00DD9400` | 272 | `Cave_P40_TooltipLine` |

### 8.8 Mode-2 rebuild (`EnableHomeTerrainBonus = 2`)

In-game testing reported that the bonus applied while **defending** but never while **attacking**, which is the
behaviour mode `1` predicts: an attacker's `GetCombatValue` is scored against the target province, and that
province is not controlled by the attacker as soon as it is foreign or occupied, so the controller comparison
rejected every attack. The fix keeps mode `1` intact and adds mode `2`, which skips only the controller test:

```
cmp     dword [0x00DD9000], 1
jne     .skip_controller
...existing controller comparison...
.skip_controller:
```

Both caves received the same 9-byte gate (combat `0x00DD9180` 110 -> 119 bytes, tooltip `0x00DD9400`
263 -> 272 bytes, both still inside their reserved gaps). Nothing else changed: the hook bytes, the data block,
the init cave, the readers, the tooltip scratch buffer and the PE expansion are identical to 8.1.

Rebuilt 2026-12-09 from the pristine `Darkest Hour_original.exe`:

* `Darkest Hour_modified.exe` SHA256
  `B9BAD3508B4CBE802BED3D903451CD282099771BDA30FFB1374A8A8A2581BA72`, length `0x004A4000`.
* Disassembly of the regenerated binary confirms `cmp dword [0x00DD9000], 1` / `jne` immediately before the
  controller compare in both caves, both internal branch targets landing on the province-id load, and the two
  cave exits still `jmp 0x00500839` / `jmp 0x005E642D`.
* The three hook sites are unchanged: `0x00500832` = `E9 49 89 8D 00 90 90`, `0x005E6426` =
  `E9 D5 2F 7F 00`, `0x00DD8ED2` = `E9 11 02 00 00`.
* Same three `-Verify` states as 8.1; the patcher still refuses to re-apply to an already-expanded file, so
  rebuilds always start from the pristine binary.

Still to confirm in game: an attacker into an occupied national province receives the bonus in mode `2`, and the
tooltip line appears there; mode `1` must remain defence-only. These fold into 8.4 and 8.6.

## 9. Risks & Unknowns

1. **Parent-army identity for expeditionary forces.** The plan assumes `CDivision + 0x6C` still points at the
   donor-owned army object (with `+0x146` intact) after being lent. Step 8.4 verifies this; if exp forces are
   reparented into a recipient army object, the origin must instead be read from wherever the donor tag is
   stored for the division.
2. **`m_CoreProvinces` semantics for annexed/puppeted land.** A province that a country considers national but
   never owned is still in the set, and the mode-`1` controller test does not exclude it once the claimant holds
   it (such a province is usually controlled by the claimant only after conquest). That is the intended reading
   of "national province"; in mode `1` the occupation rule is enforced purely through the controller pointer,
   while mode `2` bypasses it by design.
3. **Global x87 scratch re-entrancy.** `g_HomeBonusScratch` is safe only if `0x004ECF60` and `CSet::Contains`
   never call back into `0x005005B0`. They do not in this build; if that changes, switch to a stack slot.
4. **`.mod` expansion.** Growing the section is precedented but still a PE header change. Boot test in 8.2 is the
   gate; if the loader rejects it, fall back to splitting the code across the existing 237/224/208-byte gaps and
   reusing the `[AI]` readers (no new readers, fewer bytes needed).
5. **AI balance drift.** Once enabled with non-zero values, the Front AI will over-value homeland defenders. The
   defaults are off so this only happens after deliberate tuning.
6. **Tooltip buffer capacity.** `0x00CDB358` is an unbounded `strcpy`-appended scratch buffer in `.data` BSS; the
   next referenced global starts at `0x00CDB8C3`, so the region is at most `0x56B` bytes and the vanilla tooltip
   already fills much of it. One ~30-byte line is within the margin, but step 8.6 must check a worst-case
   tooltip (large stack, many active modifiers). If clipping appears, shorten the label or fall back to a
   shorter format (`"%s%.2f"` with the label already containing the separator).
7. **Display conditions diverge from combat conditions.** The tooltip uses the battle province when the army is
   in combat and the army's own province otherwise, while `GetCombatValue` always receives the scored province.
   For an attacker those differ by design (its own province is the staging one), which is why the combat branch
   is taken first. If step 8.6 shows an attacker line that does not match the combat result, the fix is to read
   the province from the combat side object instead of `CCombat + 0x78`.
8. **Tooltip-only surface.** The line appears in the combat tooltip provider (`0x005E6080`); the separate army
   unit modifier panel (`FUN_00455150`, `CDivision + 0x164`) is deliberately not touched, so the bonus is not
   listed there. That is a documentation point, not a defect.

## 10. Out of Scope

* No `misc.txt` modifier, no new event command or trigger.
* No change to `CDivision::GetCombatValue`'s other callers beyond the multiplier itself.
* No savegame-format change, no new diplomacy/AI settings.
* No per-country bonus table (the config is global, as requested).

## 11. Combat UI display (included in Patch 40)

The bonus is shown as **its own line in the combat tooltip**, e.g. `Home Territory: +15.00`, using the same
format string, prefix and percent conversion as every existing modifier line. The implementation is section
5.5; this section records why that shape was chosen over the alternatives.

The engine has two modifier surfaces:

1. **Combat modifier list (per division).** A division carries a singly-linked list of modifier nodes at
   `CDivision + 0x3E`; the tooltip walks it and prints one line per node, resolving the name through
   `FUN_004B85E0(id)` (`0x004B85E0`), which maps ids `0x00`-`0x38` to `BM_*` localization keys (terrain already
   has one id per terrain: `BM_FOREST` `0x09`, `BM_MARSH` `0x0F`, `BM_MOUNTAIN` `0x10`, `BM_HILLS` `0x11`,
   `BM_URBAN` `0x19`, `BM_DESERT` `0x23`, `BM_CLEAR` `0x37`, `BM_PLAIN` `0x38`).
2. **Army unit modifier panel (per division).** `FUN_00455150` prints the non-zero entries of the 51-float
   array at `CDivision + 0x164` under the `EYRLANDVAL` header.

Inserting a new node into surface 1 was rejected: the node list is allocated and cleared by the combat code,
so a node added by a display path either duplicates on the next rebuild, leaks when the battle ends, or is
destroyed before the frame is drawn - and the insertion point requires an extra reverse-engineering pass on the
list writers. Surface 2 would additionally double-count, because `CDivision + 0x164` is the array
`GetCombatValue` already reads (the new bonus deliberately does not go through it).

Instead, **Patch 40 appends the line directly in the tooltip text builder** (`0x005E6080`), right after the
modifier loop at `0x005E6426`. That has three advantages:

* the value is computed per division with the same rule as the combat hook (origin country, core membership,
  mode-dependent controller equality, terrain lookup), so a mixed stack shows the correct line for each
  division;
* nothing is allocated, cached or freed - the line exists only for the duration of one tooltip build, so there
  is no lifecycle to manage and no savegame or combat-state coupling;
* the line is appended before the builder returns the buffer, so the tooltip's own measurement includes it and
  the box grows to fit.

Limitations, documented on purpose: the line is only in the combat tooltip (not the army unit modifier panel),
and it reports the same condition the combat maths uses - so on non-core soil, or on occupied soil in mode `1`,
there is no line at all, which is the honest representation of a bonus that is not being applied.

## 12. Implementation Checklist

- [x] `db/mod_settings.ini`: append `[Combat]` section (Latin-1/cp1252, CRLF).
- [x] `config/modtext.csv`: append the `BM_HOME_TERRITORY` row (Latin-1/cp1252, CRLF, before `#EOF`).
- [x] Build data block + init cave + combat hook cave + tooltip cave + two `[Combat]` readers as base64 chunks.
- [x] Add Patch 40 chunks, signatures and banner text to `tools/patch_darkest_hour.bat`.
- [x] Add the three `.mod` expansion chunks and raise `SetLength` to `0x004A4000`.
- [x] Regenerate `Darkest Hour_modified.exe` (static checks in 8.1 pass; boot test still outstanding).
- [x] Add the mode-2 (`EnableHomeTerrainBonus = 2`) controller bypass to both caves and rebuild (8.8).
- [ ] Run 8.1 - 8.6 and record the results in this document (8.1 done; 8.2 - 8.6 outstanding).
- [x] Sync the game-root copy of the patcher.
- [x] Add the Patch 40 row to `docs/plans/README.md`.
