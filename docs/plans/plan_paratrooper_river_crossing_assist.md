# Patch 41: Paratrooper River-Crossing Assist

Status: **IMPLEMENTED (Patch 41). Static verification passed; in-game functional testing pending.**

## 1. Objective & Gameplay Semantics

When an attacking division crosses a river, the engine applies the division's `ATT_RIVER` combat
modifier (a penalty, e.g. `-30` = `-30%`) to that attack. Paratroopers dropped directly into the
target province do not cross the river and therefore receive no such penalty. The requested change
is that **friendly paratroopers already standing in the target province reduce the river penalty of
all other friendly/allied divisions attacking that province across the river**.

Explicit rules:

1. The assist applies only to an attacking side whose armies are crossing a **river** connection
   (`connection type == 1`). Straits (`2`) and all other attack modifiers are untouched.
2. The assist is scaled by the **current strength** of friendly paratroopers in the target province
   versus the **current strength** of all attacking divisions crossing that river.
3. The reduction is capped by a configurable maximum (`1.0` = the penalty can be fully negated).
4. The same reduction is applied to every allied attacking division in that battle, not only to the
   country that owns the paratroopers.
5. Only paratroopers allied to the attacking side count. Enemy paratroopers in the province do not
   help the attacker, and paratroopers in unrelated provinces do not count.
6. The reduction is visible in the existing combat tooltip river line because the displayed value is
   the same value used by combat resolution.
7. The feature is configurable in `db/mod_settings.ini` under `[Combat]` and can be disabled.

### 1.1 Formula

For one river-crossing battle the penalty is scaled by a `coverage` fraction:

```
reduction       = coverage * ParatrooperRiverPenaltyReduction
effective_mod   = original_river_mod * (1 - reduction)
```

`coverage` is produced by one of two selectable formulas (`ParatrooperRiverAssistLinear`).
With `C` = crossing strength, `P` = friendly paratrooper strength in the province,
`R` = `ParatrooperRiverStrengthRatio` and `S` = `ParatrooperRiverAssistSpan`:

```
curve  (default, mode 0): coverage = min(1, P / (C * R))
linear (mode 1):          coverage = clamp(1 - (C - P/R) / (S * P/R), 0, 1)
```

Both formulas share the same anchor: paratroopers cover `P/R` of crossing strength, and
up to that point the penalty is fully negated (one full-strength division at `R = 0.625`
covers 160 crossing strength, i.e. 1.6 full divisions). They differ only in how the
assist fades out beyond that anchor:

* **curve** is a hyperbola in `C`, so it saturates quickly. Each extra attacking division
  adds less penalty than the one before: with one full paratrooper division a -30 penalty
  is -6.00 at two crossing divisions, -18.00 at four and -25.20 at ten.
* **linear** rises at a constant rate from the anchor up to `P/R * (1 + S)`, where the
  assist is exhausted and the full penalty applies. With `S = 4` and one full
  paratrooper division the assist ends at `5 * 160 = 800` crossing strength (about eight
  full divisions) and every division in between adds `30 / 640 = 4.69` points of penalty.

`S` must be greater than zero; zero or a negative value falls back to the curve formula.
The linear path also falls back to the curve when `R <= 0` or `P == 0`, so a bad config
value can never produce a division by zero or a NaN modifier.

All strengths are current `CDivision + 0xF0` values (0..100 for a full-strength division).

`original_river_mod` is the final per-division `ATT_RIVER` modifier after the vanilla `+0.20` bonus
and the vanilla clamp to `<= 0.0` (see section 2).

### 1.2 Default values and the requested example

Proposed defaults:

```
EnableParatrooperRiverAssist        = 1
ParatrooperRiverPenaltyReduction    = 1.00
ParatrooperRiverStrengthRatio       = 0.625
```

With those values:

| Paratrooper strength in province | Attacking strength crossing | coverage | penalty removed |
|---|---|---|---|
| 100 | 100 | `min(1, 100 / (100 * 0.625)) = 1.0` | 100% (fully negated) |
| 100 | 200 | `min(1, 100 / (200 * 0.625)) = 0.8` | 80% |
| 100 | 300 | `min(1, 100 / (300 * 0.625)) = 0.533` | 53.3% |
| 50 | 200 | `min(1, 50 / (200 * 0.625)) = 0.4` | 40% |

This reproduces the example in the request: one full-strength paratrooper division versus one
full-strength crossing division completely negates the penalty, while two crossing divisions leave
about 20% of it. (These numbers are the default curve formula. The linear formula with the default
`ParatrooperRiverAssistSpan = 4.0` leaves -1.88 at two divisions, -11.25 at four and -20.63 at six.)
If a designer wants the linear 1:1 semantics instead, setting
`ParatrooperRiverStrengthRatio = 1.0` makes the curve reduction equal to `para_strength /
crossing_strength` directly.

`ParatrooperRiverPenaltyReduction` is the absolute ceiling on how much of the penalty can ever be
removed. For example, `0.5` means paratroopers can at best halve the river penalty.

## 2. Engine Hook: Where the River Penalty Is Applied

The river penalty is applied in the large land-combat modifier resolver `FUN_004C2B30`
(`0x004C2B30`, `__thiscall`). Its arguments are `(CLandCombatSide* this, CLandArmy* army,
CLandCombatSide* other_side)`. For each division in `army` it builds the attack multiplier that is
later stored at `CDivision + 0x74` / `+0x78`.

Verified block in `Darkest Hour_original.exe`:

| VA | Instruction | Meaning |
|---|---|---|
| `0x004C2EE4` | `MOV EBP,[ESP+0x3C]` | `EBP` = this `CLandCombatSide*` (saved from `ECX` at `0x004C2B61`) |
| `0x004C2EE8` | `MOV AL,[EBP+0x4E]` | attacker-side flag; `1` = attacker side |
| `0x004C2EF3` | `MOV EAX,[ESP+0x30]` | battle `CProvince*` |
| `0x004C2EFD` | `MOV ECX,[EAX+0x290]` | neighbour count |
| `0x004C2F0B` | `MOV EAX,[EAX+0x298]` | neighbour array, 12 bytes per record |
| `0x004C2F15` | `MOV EDX,[EAX]` | neighbour province id |
| `0x004C2F1B` | `CMP DWORD [EAX+4],1` | river connection -> `BL = 1` |
| `0x004C2F38` | `TEST BL,BL` | no river -> skip block |
| `0x004C2F3C` | `MOV ECX,[ESI+0x1A4]` | `CDivision::m_fCombatModifiers[16]` = `ATT_RIVER` |
| `0x004C2F42` | `MOV EBX,[ESP+0xC4]` | attacking `CLandArmy*` |
| `0x004C2F4F` | `CALL 0x0051C480` | country/army modifier object |
| `0x004C2F54..0x004C2F69` | bit `0x20` test, `FADD 0.20` | vanilla river-crossing tech/doctrine bonus |
| `0x004C2F6D..0x004C2F7C` | clamp `river_mod <= 0.0` | penalty cannot become a bonus |
| `0x004C2F86` | `FLD [ESP+0x2C]` | load final river modifier |
| `0x004C2F8A` | `FADD 1.0` | `1 + river_mod` |
| `0x004C2F90` | `MOV ECX,[ESP+0x2C]` | reload modifier for the tooltip call |
| `0x004C2F94` | `MOV EAX,[EBP+0x40]` | owning `CCombat*` |
| `0x004C2F97` | `PUSH ECX` | modifier value (`float` bits) for the tooltip |
| `0x004C2F98` | `PUSH 0x16` | modifier id `0x16` = river penalty |
| `0x004C2F9A` | `FSTP [ESP+0x1C]` | store `1 + river_mod` into the attack multiplier |
| `0x004C2F9E` | `MOV ECX,ESI` | `this` = the division for `0x005031F0` |
| `0x004C2FA0` | `MOV BYTE [EAX+0x3A],1` | mark river crossing for the combat counter |
| `0x004C2FA4` | `CALL 0x005031F0` | record `river_mod` for the tooltip |

### 2.1 Hook site

**`0x004C2F86`**, 5 bytes `D9 44 24 2C D8` (the first byte of the following `FADD` is included in the
5-byte jump). Replacement: `E9 <rel32 to Cave_P41_RiverAssist>`.

The cave re-executes the displaced `FLD [ESP+0x2C]` and `FADD [0x007E3374]` and jumps back to
**`0x004C2F90`**. The following `MOV ECX,[ESP+0x2C]` then loads the modified value, so the same value
is used by both the multiplier (`FSTP [ESP+0x1C]`) and the tooltip (`PUSH ECX` / `FUN_005031F0(0x16,
value)`). The river counter flag at `CCombat + 0x3A` is deliberately left set even when the penalty
reaches `0.0`; the division did cross a river, it simply suffered no penalty.

Why this site is safe:

* `ESI` is the live `CDivision*`, `EBP` the live attacker `CLandCombatSide*`,
  `EBX` the live attacking `CLandArmy*`.
* `[ESP+0x2C]` holds the final clamped river modifier, `[ESP+0x30]` the battle `CProvince*`,
  `[ESP+0x3C]` the attacker side and `[ESP+0xC4]` the attacking army.
* The x87 stack is empty before `0x004C2F86` (the previous `FCOMP` consumed its operand), so the
  cave can use SSE without touching x87 until the final `FLD`/`FADD`.
* The cave does not need to preserve `EAX/ECX/EDX`; the vanilla path uses `ECX`, `EAX` and `EBP`
  after `0x004C2F90`, and the cave restores all general registers with `POPAD`.

## 3. Data Sources

### 3.1 Per-division river modifier

`CDivision + 0x1A4` is `m_fCombatModifiers[16]`, the `ATT_RIVER` entry of the 51-float runtime
modifier array at `CDivision + 0x164`. It is already resolved per country, per model/unit type and
per researched tech/event modifier, so scaling this single value automatically preserves the
country/division variation that already exists.

Index `16` follows `db/units/modifiers.csv` (`ATT_RIVER` is the 17th row, 0-based 16). The map from
terrain to the defender/attacker modifier indices is `0x0044D660`; `ATT_RIVER` is not produced by
that helper, it is written by the combat resolver from the adjacency type.

### 3.2 Division strength

`CDivision + 0xF0` is `m_fStrength` (current strength, e.g. `100.0f`). This is the same field used
by the Front AI and by the in-game division list. Strength is summed, not division count, matching
the request ("total strength").

### 3.3 Paratrooper identification

`CDivision + 0x130` is the unit-type/model index stored by the division parser
(`mod[0]`, `0x8C` = none). `FUN_004FE7E0` (`0x004FE7E0`, cdecl, one argument) maps that index to the
engine's canonical real unit-type id. The canonical paratrooper id is **`0x90`**:

* `FUN_00533DF2(0x90, "paratrooper")` registers `0x90` as the paratrooper token at `0x005348D0`
  initialization.
* `FUN_004FE7E0` case `6` returns `0x90`; the unit-type order in `db/units/division_types.txt` is
  infantry, cavalry, motorized, mechanized, light armor, armor, **paratrooper**, so index 6 is
  paratrooper in the retail order.
* Calling `FUN_004FE7E0` (rather than comparing `[div+0x130]` to a hardcoded 6) keeps the check
  correct if a scenario reorders or adds unit-type definitions.

The cave calls `FUN_004FE7E0([div+0x130])` and compares the result with `0x90`. A division whose
unit-type index is `0x8C` (none) safely falls through the function's `default` and returns `0x8B`
(infantry), so it is not counted.

### 3.4 Armies and divisions in the target province

`CProvince + 0x1C2` is the province army-list object; its head node is at `[[prov+0x1C2]+4]`.
Nodes are `{ object@+0x00, ?, next@+0x08 }`. This is the same list vanilla walks at
`0x004C2Fxx` / `0x004C2Bxx` when it counts armies in a province.

For each `CLandArmy*` in that list:

* `army + 0x248` = current owning `CCountry*` (expeditionary recipient, not the donor).
* `army + 0x26` = head node of the army's `CDivision*` list; same node layout (`object@+0x00`,
  `next@+0x08`).

Only divisions whose real unit type resolves to `0x90` contribute their `+0xF0` strength to
`para_strength`.

### 3.5 All attacking divisions crossing the river

`CLandCombatSide + 0x50` is an embedded army list; its head is at `[side+0x54]` (vtable slot `+0x0C`
is literally `LEA EAX,[ECX+0x50]; RET`, so the cave can read `[side+0x54]` directly). Node layout is
the same (`object@+0x00`, `next@+0x08`); `*node` is a `CLandArmy*`.

For every army in that list:

* `army + 0x0C` = current province id (`uint16`).
* Scan the battle province's neighbour array `[prov+0x298]`, `count = [prov+0x290]`, records of
  12 bytes (`id@+0x00`, `type@+0x04`). If `neighbour.id == army_province_id` and
  `neighbour.type == 1`, the army is crossing a river into the battle province.
* Sum `[div+0xF0]` over that army's division list into `crossing_strength`.

Armies attacking from a non-river direction are not counted, because they are not receiving a
river penalty.

### 3.6 Allied check

`FUN_0044A690` (`0x0044A690`, `__thiscall`, `RET 4`) returns non-zero when a country is the same
country, an ally, a puppet/master, or has military access. It takes `ECX = attacker country` and the
other country's tag as the stack argument. The cave calls:

```
push  [para_country + 6]          ; 16-bit country tag
mov   ecx, [attacker_country]
call  0x0044A690                  ; callee pops the tag
```

This is the same helper used by the STEM alliance traversal, so it matches the engine's own notion
of "allied" (including expeditionary relationships).

## 4. Configuration Surface (`db/mod_settings.ini`)

Extend the existing `[Combat]` section (do not create a new section; the Patch 40 INI readers already
read `[Combat]`):

```ini
; Paratrooper river-crossing assist: friendly paratroopers standing in the
; target province reduce the river-crossing penalty of every allied division
; attacking that province across a river.
; 0 = disabled (vanilla river penalty)
; 1 = enabled
EnableParatrooperRiverAssist = 1

; Maximum fraction of the river penalty that paratroopers can remove.
; 1.00 = the penalty can be fully negated, 0.50 = at most halved.
ParatrooperRiverPenaltyReduction = 1.00

; Strength ratio used by the linear coverage formula:
;   coverage = min(1, para_strength / (crossing_strength * ratio))
; 0.625 makes 100 paratrooper strength fully negate 160 crossing strength,
; and removes 80% of the penalty against 200 crossing strength.
ParatrooperRiverStrengthRatio = 0.625
```

```ini
; Formula that turns those strengths into a penalty reduction:
; 0 = curve (default): coverage = min(1, para_strength / (crossing_strength * ratio))
;     The penalty approaches its full value quickly, so extra attacking
;     divisions add very little penalty once the stack is large.
; 1 = linear: the penalty grows at a constant rate per attacking division
;     until the assist is exhausted (see ParatrooperRiverAssistSpan).
ParatrooperRiverAssistLinear = 0

; Linear formula only: how far the assist stretches before it is used up, as a
; multiple of the crossing strength the paratroopers already cover.
; 4.0 means one full paratrooper division (100 strength; at ratio 0.625 it
; covers 160 crossing strength) keeps helping until the attackers reach
; 5 x 160 = 800 strength, i.e. about eight full-strength divisions. Beyond
; that the river penalty is back to normal.
; Must be greater than 0; 0 or a negative value falls back to the curve formula.
ParatrooperRiverAssistSpan = 4.0
```

`ratio` must be greater than zero. A value of `1.0` gives the plain linear
`para_strength / crossing_strength` behaviour; a smaller value makes paratroopers more effective.
`ParatrooperRiverAssistSpan` is only read in linear mode. Changing any of these keys requires a
game restart, like every other `[Combat]` key.

Because `db/mod_settings.ini` is folded into the multiplayer checksum by Patch 5, all players in a
session must use the same values, as with every other key in that file.

## 5. Implementation Blueprint

The `.mod` section is already expanded to 128 KB by Patch 40 (`SetLength 0x004A4000`, `.mod`
`0x00DC9000..0x00DE9000`). Patch 40 uses up to `0x00DD9510`. Patch 41 therefore needs **no PE header
or section-size changes**; it only appends new data/caves in the free tail.

### 5.1 Data block - `0x00DD9600` (file offset `0x00494600`)

| VA | Size | Initial | Contents |
|---|---|---|---|
| `0x00DD9600` | 4 | `1` | `g_bEnableParatrooperRiverAssist` |
| `0x00DD9604` | 4 | `1.0f` | `g_P41_MaxReduction` |
| `0x00DD9608` | 4 | `0.625f` | `g_P41_StrengthRatio` |
| `0x00DD960C` | 4 | `0.0f` | `g_P41_ParaStrength` (scratch) |
| `0x00DD9610` | 4 | `0.0f` | `g_P41_CrossStrength` (scratch) |
| `0x00DD9614` | 4 | `0` | `g_P41_AttackerCountry` (scratch) |
| `0x00DD9618` | 4 | `0` | `g_P41_BattleProvince` (scratch) |
| `0x00DD961C` | 4 | `0` | `g_P41_Army` (scratch) |
| `0x00DD9620` | 4 | `0` | `g_P41_Division` (scratch) |
| `0x00DD9624` | 4 | `0` | `g_P41_Node` (scratch) |
| `0x00DD9628` | 4 | `0` | `g_P41_NextArmy` (scratch) |
| `0x00DD962C` | 4 | `0` | `g_P41_DivNode` (scratch) |
| `0x00DD9630` | 4 | `0` | `g_P41_NextDiv` (scratch) |
| `0x00DD9634` | 4 | `0` | `g_P41_Side` (scratch) |
| `0x00DD9638` | 4 | `0` | `g_P41_Modifier` (scratch) |
| `0x00DD963C` | 4 | `1.0f` | constant `1.0f` |
| `0x00DD9640` | 29 | | `"EnableParatrooperRiverAssist\0"` |
| `0x00DD9660` | 33 | | `"ParatrooperRiverPenaltyReduction\0"` |
| `0x00DD9688` | 30 | | `"ParatrooperRiverStrengthRatio\0"` |
| `0x00DD96A8` | 4 | `0` | `g_P41_LinearFormula` (0 = curve, 1 = linear) |
| `0x00DD96AC` | 4 | `4.0f` | `g_P41_AssistSpan` |
| `0x00DD96B0` | 29 | | `"ParatrooperRiverAssistLinear\0"` |
| `0x00DD96D0` | 27 | | `"ParatrooperRiverAssistSpan\0"` |

The block is 256 bytes (`0x00DD9600..0x00DD96FF`); the new scalars and key strings occupy the
padding that used to follow the three original strings, so the following `Cave_P41_Init` base at
`0x00DD9700` is unchanged.

The scratch globals are safe because the engine is single-threaded and `FUN_004C2B30` is not
re-entered; they are written and consumed within one invocation of the cave. No game state is
persisted.

### 5.2 INI loader cave - `Cave_P41_Init` @ `0x00DD9700` (file offset `0x00494700`, 86 bytes)

Hook the tail of `Cave_P40_Init`: at `0x00DD9175` the Patch 40 init cave currently ends with
`JMP 0x00DCB0C0`. Replace those 5 bytes with `JMP 0x00DD9700`. The new cave reads the five keys
using the existing Patch 40 readers (section string is already `"Combat"`), restores the registers
and jumps to `0x00DCB0C0`:

```
    push eax
    push ecx
    push edx
    mov  eax, <"EnableParatrooperRiverAssist">
    mov  edx, 0x00DD9600
    call 0x00DD9240                 ; fn_P40_ReadIntINI
    mov  eax, <"ParatrooperRiverPenaltyReduction">
    mov  edx, 0x00DD9604
    call 0x00DD9200                 ; fn_P40_ReadFloatINI
    mov  eax, <"ParatrooperRiverStrengthRatio">
    mov  edx, 0x00DD9608
    call 0x00DD9200                 ; fn_P40_ReadFloatINI
    mov  eax, <"ParatrooperRiverAssistLinear">
    mov  edx, 0x00DD96A8
    call 0x00DD9240                 ; fn_P40_ReadIntINI
    mov  eax, <"ParatrooperRiverAssistSpan">
    mov  edx, 0x00DD96AC
    call 0x00DD9200                 ; fn_P40_ReadFloatINI
    pop  edx
    pop  ecx
    pop  eax
    jmp  0x00DCB0C0
```

The init chain then becomes:

```
... -> Cave_P40_Init (0x00DD90E8) -> Cave_P41_Init (0x00DD9700) -> 0x00DCB0C0
```

Any later patch that wants an INI key must hook `Cave_P41_Init`'s exit instead of `0x00DD9175`.

### 5.3 River-assist cave - `Cave_P41_RiverAssist` @ `0x00DD9800` (file offset `0x00494800`, 1271 bytes)

At entry (after `PUSHAD` adds 32 bytes to `ESP`):

* `[ESP+0x4C]` = original `[ESP+0x2C]` = final river modifier.
* `[ESP+0x50]` = original `[ESP+0x30]` = battle `CProvince*`.
* `[ESP+0x5C]` = original `[ESP+0x3C]` = attacker `CLandCombatSide*`.
* `[ESP+0xE4]` = original `[ESP+0xC4]` = attacking `CLandArmy*`.

Pseudocode (as implemented; every pointer is range-checked with `IsBadReadPtr` at
`[0x007E304C]` before it is dereferenced, and a failed check simply stops that loop):

```
pushad
mod = [esp+0x4c]
if [g_Enable] == 0: goto apply

side   = [esp+0x5c]      ; CLandCombatSide (param_1)
prov   = [esp+0x50]      ; battle CProvince (param_1 of vanilla's own loop)
army   = [esp+0xe4]      ; CLandArmy (param_2)
if side == 0 or bad(side, 0x60):      goto apply
if prov == 0 or bad(prov, 0x2A0):     goto apply
if army == 0 or bad(army, 0x24C):     goto apply
attacker_country = [army+0x248]
if attacker_country == 0: goto apply

; ---- paratrooper strength in the battle province ----
para_sum = 0
node = [[prov+0x1C2]+4]
while node and not bad(node, 12):
    para_army = [node]
    next_army = [node+8]
    if not bad(para_army, 0x24C) and [para_army+0x248]:
        country = [para_army+0x248]
        tag = (uint16)[country+6]
        if not bad(country, 8) and tag < 0x200:
            if CountryByTag[tag] == country and IsAllied(attacker_country, tag):
                divnode = [para_army+0x26]
                while divnode and not bad(divnode, 12):
                    div = [divnode]
                    next_div = [divnode+8]
                    if not bad(div, 0xF4):
                        if FUN_004FE7E0([div+0x130]) == 0x90:
                            para_sum += [div+0xF0]
                    divnode = next_div
    node = next_army

; ---- attacking strength crossing the river ----
cross_sum = 0
node = [side+0x54]
guard = 512
while node and guard > 0 and not bad(node, 12):
    guard -= 1
    cross_army = [node]
    next_army = [node+8]
    if not bad(cross_army, 0x24C):
        prov_id = [cross_army+0x0C]
        if prov_id and battle_prov_neighbour_has(prov_id, type == 1):
            divnode = [cross_army+0x26]
            while divnode and not bad(divnode, 12):
                div = [divnode]
                next_div = [divnode+8]
                if not bad(div, 0xF4): cross_sum += [div+0xF0]
                divnode = next_div
    node = next_army

if cross_sum == 0: goto apply

if mode == 0:                                  ; curve
    denom = cross_sum * ratio
    if denom == 0: goto apply
    coverage = min(1.0, para_sum / denom)
else:                                          ; linear
    if para_sum == 0 or ratio <= 0 or span <= 0:
        coverage = min(1.0, para_sum / (cross_sum * ratio))   ; curve fallback
    else:
        covered  = para_sum / ratio
        denom    = span * covered
        coverage = clamp((covered + denom - cross_sum) / denom, 0, 1)

reduction = coverage * max_reduction
mod = mod * (1.0 - reduction)

apply:
[esp+0x4c] = mod
popad
fld  dword ptr [esp+0x2c]
fadd dword ptr [0x007E3374]        ; 1.0f
jmp  0x004C2F90
```

The arithmetic lives in two places. The original coverage computation starts at `0xDD9B88`; those
seven bytes (`MOV EAX,[0xDD9610]` + `TEST EAX,EAX`) are replaced by `JMP 0x00DD9C00` plus two
`NOP`s, and the replacement block at `0x00DD9C00` performs the `cross_sum == 0` check, dispatches
on `[0x00DD96A8]`, then either runs the unchanged curve arithmetic, the linear arithmetic, or the
curve fallback, and finally jumps back to the shared epilogue at `0xDD9BE1`. Splitting the block out
means no existing byte in the cave moves, so every relative branch inside the cave stays valid.

Assembly notes:

* Use only `EAX/ECX/EDX/ESI/EDI/EBP` inside the `PUSHAD` frame; no register needs to be preserved
  individually.
* The mode dispatch tests `[0x00DD96A8]` first, so a config of `0` (the default) runs exactly the
  same arithmetic as the previous build.
* The linear path clamps with `MINSS`/`MAXSS`; the zero for `MAXSS` comes from `XORPS XMM0,XMM0`
  (no extra data constant is needed). `R <= 0` and `S <= 0` are detected by reading the float bits
  as a signed integer (`TEST` + `JLE`), which falls back to the curve path instead of dividing by
  zero.
* Read loop state from the scratch globals, not from `ESP`-relative temporaries. This keeps the
  nested loops simple and avoids stack imbalance around the two calls.
* The `IsAllied` call is `FUN_0044A690` (`ECX = attacker_country`, tag pushed; callee pops it).
* `FUN_004FE7E0` is cdecl: push the unit-type index, call, `ADD ESP,4`.
* Use `MOVSS`/`MULSS`/`DIVSS`/`MINSS`/`SUBSS` for the four arithmetic steps. `MINSS` (SSE1) is
  available on every CPU that can run Darkest Hour. Guard against division by zero by checking the
  raw float bits: `CMP dword [para_sum], 0` / `CMP dword [cross_sum], 0` before dividing (strength is
  always non-negative, so `0.0f` is exactly the all-zero bit pattern).
* The x87 stack is untouched until the final `FLD`; the cave restores the exact `1 + mod` value that
  vanilla would have produced.
* `IsBadReadPtr` is imported by the executable (`IAT 0x007E304C`) and is called with
  `(ptr, size)`; the two arguments are popped with `ADD ESP,8`. It is the only guard that keeps a
  freed list node from faulting (see 11.2).

### 5.4 Hook summary

| Hook | VA | File offset | Length | Replacement |
|---|---|---|---|---|
| `Hook_P41_InitChain` | `0x00DD9175` | `0x00494175` | 5 B | `JMP 0x00DD9700` (replaces `Cave_P40_Init`'s tail `JMP 0x00DCB0C0`) |
| `Hook_P41_RiverAssist` | `0x004C2F86` | `0x000C2F86` | 5 B | `JMP 0x00DD9800` |

`0x004C2F86` is not touched by any other patch in `tools/patch_darkest_hour.bat` (Patch 40 hooks
`0x00500832` and `0x005E6426`). The P41 chunks must be applied **after** the Patch 40 chunks,
because the init hook overwrites the P40 cave's exit jump.

### 5.5 Tooltip behaviour

No new localization key and no new tooltip line are needed. The existing river line is produced from
`FUN_005031F0(0x16, value)` at `0x004C2FA4`; the value is supplied from `[ESP+0x2C]` at
`0x004C2F90`, after the cave has written the reduced modifier. The line therefore shows the effective
penalty (for example `River crossing: -6.00` instead of `-30.00`, or `0.00` when fully negated).

When the effective penalty reaches exactly `0.0`, the engine still sets the river-crossing marker at
`CCombat + 0x3A`. This is intentional: the attack did cross a river, but the paratroopers removed the
penalty.

## 6. Edge Cases and Deliberate Behaviour

1. **No paratroopers -> no scan of the attacker side.** `para_sum == 0` exits before the crossing
   scan, so ordinary river battles pay only one province-army-list walk (usually zero or one army)
   per division.
2. **Paratroopers must be in the target province.** Paratroopers still in their staging province,
   in another battle, or in an adjacent province do not count.
3. **Current strength, not nominal strength.** A paratrooper division at 40 strength contributes
   `40`, not `100`; a damaged attacker contributes its current strength to the denominator.
4. **All allied attackers benefit.** The reduction is computed once per battle side and applied to
   each river-crossing division in that battle, including divisions of allied countries and
   expeditionary forces.
5. **Enemy paratroopers do not help.** The `FUN_0044A690` check requires the paratrooper's current
   owner to be the same country, an ally, a puppet/master or a military-access partner of the
   attacking army's current owner.
6. **The vanilla `ATT_RIVER` values are not changed.** Country/unit-type/tech variation is
   preserved; only the final per-battle penalty is scaled.
7. **Straits are untouched.** The hook is inside the `connection type == 1` branch. `type == 2`
   (strait/shore) and all other modifier paths are unchanged.
8. **No persistence.** Only `db/mod_settings.ini` values are read at startup; nothing is written to
   saves. Changing the values requires a restart, like every other `[Combat]` key.
9. **Performance.** The cave runs only for a division that is actually crossing a river. With
   paratroopers present it walks the province army list once and the attacker-side army list once
   per crossing division. A large battle (20 divisions per side, 10 armies) is on the order of a few
   thousand simple iterations per combat update, which is negligible.
10. **AI strength estimates.** `CDivision::GetCombatValue` (`0x005005B0`) is not modified, so the
    Front AI's `en_str` continues to use its own river/strait damping and does not "see" the
    paratrooper assist. This is deliberate for this patch; teaching the AI about the assist would be
    a separate change.

## 7. Patcher Changes

Add a new **Patch 41** block to `tools/patch_darkest_hour.bat` after the Patch 40 block:

```
# Patch 41: Paratrooper River-Crossing Assist (@ 0x004C2F86 / 0x00DD9175 / 0x00DD9600 / 0x00DD9700 / 0x00DD9800)
$SIG41_OFFSET  = 0x000C2F86
$ORIG41_SIG    = [byte[]]@(0xD9, 0x44, 0x24, 0x2C, 0xD8)
$PATCH41_SIG   = [byte[]]@(0xE9, 0x75, 0x68, 0x91, 0x00)

$PATCH41_CHUNKS = @(
    # Data_P41_ConfigAndStrings (VA 0x00DD9600 / fo 0x00494600, ...)
    @{ Offset = 0x00494600; Data = '<base64>' },
    # Cave_P41_Init (VA 0x00DD9700 / fo 0x00494700, ...)
    @{ Offset = 0x00494700; Data = '<base64>' },
    # Cave_P41_RiverAssist (VA 0x00DD9800 / fo 0x00494800, ...)
    @{ Offset = 0x00494800; Data = '<base64>' },
    # Hook_P41_InitChain (@ 0x00DD9175 / fo 0x00494175, 5 bytes)
    @{ Offset = 0x00494175; Data = '6YYFAAA=' },
    # Hook_P41_RiverAssist (@ 0x004C2F86 / fo 0x000C2F86, 5 bytes)
    @{ Offset = 0x000C2F86; Data = '6XVokQA=' }
)
```

Additional plumbing required in the script:

* Add the `$SIG41_*` state detection alongside the existing signatures.
* Add `$PATCH41_CHUNKS` to the apply loop after `$PATCH40_CHUNKS`.
* Add Patch 41 to the `-Verify` feature banner.
* Update `$PATCH_SHA256` to the new expected hash after the first successful rebuild.
* Append the three `[Combat]` keys to `db\mod_settings.ini` via `$combatAppend`, after the existing
  home-territory keys.
* Sync the game-root copy of `patch_darkest_hour.bat` (the two copies must remain byte-identical).

The exact `Data` strings are produced by assembling the caves with Keystone at their base
addresses and base64-encoding the resulting bytes, exactly as Patch 40 was built. The river-assist
cave is **1271 bytes** (`0x00DD9800..0x00DD9CF6`, including the formula block at `0x00DD9C00`); the
init cave is 86 bytes (`0x00DD9700..0x00DD9755`); the data block is 256 bytes
(`0x00DD9600..0x00DD96FF`). The payloads above are the corresponding 5-byte hook jumps.

## 8. Verification Plan

### 8.1 Static verification (before any in-game test)

1. Assemble both caves with Keystone at `0x00DD9700` / `0x00DD9800`; confirm the label addresses and
   that every relative `JMP`/`CALL` points at the intended absolute target.
2. Disassemble the assembled caves with Capstone and review:
   * `PUSHAD`/`POPAD` balance.
   * Both loops terminate on a null node.
   * `FUN_0044A690` is called with `ECX = attacker country` and the tag is popped by the callee.
   * `FUN_004FE7E0` is called with the unit-type index and `ESP` is adjusted by 4 afterwards.
   * The final `FLD [ESP+0x2C]` / `FADD 1.0` / `JMP 0x004C2F90` sequence is byte-exact.
3. Rebuild `Darkest Hour_modified.exe` from `Darkest Hour_original.exe` with the patcher and run
   `-Verify`; confirm the new SHA256 and the Patch 41 banner entry.
4. Disassemble the rebuilt binary and confirm the two hooks:
   * `0x004C2F86` = `E9 <rel32>` to `0x00DD9800`.
   * `0x00DD9175` = `E9 <rel32>` to `0x00DD9700`, and `0x00DD9175+5` is the original `JMP` target's
     replacement (the P41 init cave ends with `JMP 0x00DCB0C0`).
5. Diff the rebuilt `.mod` tail against the Patch 40 build and confirm only
   `0x00DD9600..0x00DD9A40` and the two hook sites changed.

### 8.2 In-game functional tests

1. **Baseline (feature off).** Set `EnableParatrooperRiverAssist = 0`, reload, and confirm a river
   attack produces the same combat odds and the same `River crossing: -XX.XX` tooltip line as the
   Patch 40 build.
2. **Full assist.** Drop one full-strength paratrooper division into an enemy province, attack that
   province from an adjacent province across a river with one full-strength division. The river line
   should read `0.00` (or be absent if the engine suppresses zero lines), and the attack odds should
   match the same attack without a river (within the other terrain/weather modifiers).
3. **Scaling.** Keep the same paratrooper and attack with two full-strength divisions across the
   river. At the defaults the penalty should be reduced by about 80%, i.e. a `-30` penalty becomes
   about `-6`. Repeat with three divisions and confirm the reduction falls to about 53%.
4. **Damage scaling.** Damage the paratrooper division to roughly 50 strength and confirm the
   reduction roughly halves relative to the full-strength case for the same attacking force.
5. **Ally check.** Use paratroopers from an allied country (or an expeditionary force) and confirm
   they still assist the attack. Use enemy paratroopers in the province and confirm they do not.
6. **No paratroopers.** Confirm an ordinary river attack is unchanged (same tooltip and odds).
7. **Non-river attack.** Confirm an attack into the same province from a non-river direction is
   unaffected, even with paratroopers present.
8. **Strait.** Confirm a strait/shore attack is unaffected.
9. **Linear formula.** Set `ParatrooperRiverAssistLinear = 1` (keep `ParatrooperRiverAssistSpan
   = 4.0`), restart, and repeat tests 3 and 4. With one full-strength paratrooper division the
   penalty should now rise by a constant ~4.7 points per added full attacking division (about
   `-1.88` at two divisions, `-11.25` at four, `-20.63` at six) and stop helping entirely at eight
   divisions. Set the key back to `0` and confirm the curve values return.
10. **Save/reload.** Save during the battle setup, reload, repeat the attack, and confirm the same
   result (the feature is stateless).

### 8.3 Regression checks

* Existing Patch 40 home-territory bonus still applies (tooltip line and combat odds).
* Weather/terrain modifier lines still appear and are unchanged.
* Combat tooltip still shows the river line when the penalty is non-zero.
* No crash when a province contains only non-land armies, no armies, or an army with a null owner.
* No crash when `para_strength` is zero, `crossing_strength` is zero, or the config ratio is left at
  its default.

## 9. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Wrong army list offset (`prov+0x1C2` / `side+0x54`) | Both offsets are verified against the vanilla walkers at `0x004C2B30`; the cave checks every pointer for null before dereferencing. |
| `FUN_004FE7E0` clobbers a register used by the loop | The cave keeps loop state in scratch globals and reloads it after every call. |
| `PUSHAD` changes `ESP` so the hook operands are read at the wrong offsets | All five original-stack reads use `+0x20`; this is documented and checked in the static disassembly. |
| A fully negated penalty breaks the tooltip | The cave writes the reduced value before `0x004C2F90`, so both the multiplier and the tooltip use the same value; the river marker is intentionally retained. |
| Paratroopers already in the province are counted even if they are retreating or out of organization | The request is strength-based; current strength naturally falls for damaged units. Retreat state can be added later if needed. |
| AI does not understand the assist | Out of scope; the combat result still changes correctly, and the AI's own `en_str` estimate was already only approximate. |
| Config typo or zero ratio | `ratio` must be `> 0`; `0` produces a division by zero, so the plan clamps/guards zero before dividing and documents the requirement in the INI comment. |

## 10. Checklist Before Implementation

- [x] Confirm the exact base64 payloads by assembling the two caves at `0x00DD9700` / `0x00DD9800`.
- [x] Confirm `$PATCH41_SIG` relative displacement against the assembled jump.
- [x] Add the three `[Combat]` keys to `db/mod_settings.ini` and keep the game-root patcher copy
      byte-identical.
- [x] Rebuild from `Darkest Hour_original.exe` (the patcher rejects an already-expanded source).
- [x] Run `-Verify`, disassemble both hooks, and record the final SHA256 in this document.
- [ ] Run section 8.2 in a save where a river attack and a para drop can be reproduced.
- [ ] Record the observed tooltip values and combat odds in this document.

## 11. Implementation Record

Implemented as Patch 41 in `tools/patch_darkest_hour.bat` (and the byte-identical game-root copy
`patch_darkest_hour.bat`). The patcher now carries the Patch 41 signature, chunks, banner entry and
verification check, and the three `[Combat]` keys were added to `db/mod_settings.ini` (project mod
folder and game-root copy, inside the existing final `[Combat]` section).

Rebuilt from `Darkest Hour_original.exe` (SHA256 `7A1AE8BB802377B6...`).

| Item | Value |
|---|---|
| `Darkest Hour_modified.exe` SHA256 | `9075979B34528D12191FCD142F151824AD32FDC4D030572FEBB40C7A9A10CDC2` |
| File size | `0x004A4000` (128 KB `.mod` section retained) |
| Hook `0x004C2F86` | `E9 75 68 91 00` -> `0x00DD9800` |
| Hook `0x00DD9175` | `E9 86 05 00 00` -> `0x00DD9700` |
| Data / INI strings | `0x00DD9600` (256 bytes: enable / 1.0f / ratio / mode / 4.0f plus the five key strings) |
| `Cave_P41_Init` | `0x00DD9700..0x00DD9755` (86 bytes) |
| `Cave_P41_RiverAssist` | `0x00DD9800..0x00DD9CF6` (1271 bytes; formula block `0x00DD9C00..0x00DD9CF6`) |
| Patcher SHA256 | `42CCDD535CB4E38A215EF1A9AB763ED444CAE2331D767EB46D893E96C0425928` |

`-Verify` reports the modified build as `Patched (... + Home Territory Terrain Bonus + Paratrooper
River Assist)` with the hash above, and both hook sites, the init cave and the river cave were
confirmed by disassembly of the rebuilt binary. The active `Darkest Hour.exe` and the game-root
`patch_darkest_hour.bat` copy are updated to match.

Remaining: run section 8.2 in-game and record the observed tooltip values and combat odds below.

### 11.2 Crash fixes after the in-game paradrop tests

Two crashes were reported from in-game paradrop tests, both inside the Patch 41 river-assist code
path. They had a single root cause.

**Root cause: doubled argument cleanup after `IsBadReadPtr`.**

`IsBadReadPtr` (`IAT 0x007E304C`, imported from `KERNEL32.dll`) is `__stdcall` - the callee pops its
own two arguments. The cave also executed `ADD ESP,8` after every call, so `ESP` ended up 8 bytes
too high for the remainder of the cave:

1. Later stack-relative reads in the cave (`[ESP+0x5C]` for the side, `[ESP+0x50]` for the province)
   returned the neighbouring slots instead of the intended arguments, so the cave walked garbage
   lists. That produced the first crash inside the cave itself
   (`CIP 0x00DD9906`, `MOV EAX,[EBX+0x0C]`, `EBX = 0x93EA701C` in an unmapped page).
2. `POPAD` does not restore `ESP`; it only adds 32. Because the stack had already drifted by 8, the
   cave restored wrong `EBP`/`ESI`/`EDI` values and returned to vanilla code with `ESP` 8 too high.
   Vanilla then read the river modifier from the wrong slot and dereferenced a bogus
   `CLandCombatSide`, faulting at `0x004C2FA0` (`MOV BYTE [EAX+0x3A],1` with `EAX = 0`).

How this was confirmed in the debugger at the second crash:

| Observation | Reading |
|---|---|
| all cave globals at `0x00DD960C`-`0x00DD9628` were zero | the cave bailed early, having read a shifted slot |
| `[ESP+0x2C]` at `0x004C2F90` decoded as `0x3DA97A28` while the real modifier `-0.3` sat 8 bytes lower | `ESP` was 8 bytes too high |
| `EBP = 0x0DA874A8` whose `+0x40` is null, while `[side+0x4E]` was also zero | `POPAD` had restored an unrelated stack value |
| only one `IsBadReadPtr` call site had executed in that run | exactly one 8-byte drift |

Fixes applied:

1. Removed every `ADD ESP,8` after `IsBadReadPtr`. The cave now keeps `ADD ESP,4` only after
   `FUN_004FE7E0` (`cdecl`, plain `RET`) and nothing after `FUN_0044A690` (`__thiscall`, `RET 4`).
2. The attacking side is taken from the saved `EBP` (`[ESP+0x08]` after `PUSHAD`) instead of the
   `[ESP+0x5C]` scratch slot. `EBP` is loaded by vanilla at `0x004C2EE4` from `[ESP+0x3C]` and is the
   exact pointer dereferenced at `0x004C2F94`, so it is the reliable source.
   `[ESP+0x3C]` is reusable scratch: `0x004C2BDB` even hands its address to a virtual call.
3. Every list head, node, army, division and province pointer is validated with `IsBadReadPtr`
   before use; a bad pointer stops that walk instead of faulting.
4. The crossing-army walk is capped at 512 iterations and the neighbour scan at 64.
5. A cold path that jumped back to a loop head instead of the loop exit (possible infinite loop on
   an empty list) was removed; the cave uses explicit `p_next` / `c_next` / `*_done` labels only.

Verified context at the hook, which the cave relies on:

| Value | Meaning |
|---|---|
| `[ESP+0x2C]` | final per-division river modifier (-0.3 in the test battle) |
| `[ESP+0x30]` | battle `CProvince*` (vanilla's own neighbour loop reads `+0x290`/`+0x298`) |
| `EBP` | attacking `CLandCombatSide*` (vanilla loads it at `0x004C2EE4`) |
| `[ESP+0xC4]` | attacking `CLandArmy*` (param_2), country at `+0x248` |
| `ESI` at the hook | the division currently being resolved (`+0x1A4` = its river modifier) |
| `side+0x54` | first attacking army node (`{army, prev, next}`) for this battle |

### 11.3 Formula switch

`ParatrooperRiverAssistLinear` (0 = curve, 1 = linear) and `ParatrooperRiverAssistSpan` (linear
fade length, as a multiple of the covered strength) were added after in-game testing. The binary
changes are:

| Item | Change |
|---|---|
| Data block | 192 -> 256 bytes; new scalars at `0x00DD96A8` / `0x00DD96AC` and strings at `0x00DD96B0` / `0x00DD96D0`, all in previous padding |
| `Cave_P41_Init` | 56 -> 86 bytes; reads the two new keys with the existing P40 readers |
| `Cave_P41_RiverAssist` | 1009 -> 1271 bytes; `0xDD9B88` becomes `JMP 0x00DD9C00` + 2 `NOP`s, and the dispatcher/curve/linear code lives at `0x00DD9C00` |
| `0x000C2F86` hook | unchanged (`E9 75 68 91 00`) |
| `0x00DD9175` init hook | unchanged (`E9 86 05 00 00`) |

Byte offsets used while verifying must use `file_offset = va - 0x945000` for the `.mod` section
(`.mod` RVA `0x9C9000`, raw `0x484000`, image base `0x400000`), not the `0x943000` value quoted in
earlier notes, which is off by `0x2000`.

`-Verify` reports the rebuilt binary as `Patched (... + Paratrooper River Assist)` with
`9075979B34528D12...`, and the rebuilt cave, data block and init cave were byte-compared against
the assembled payloads.

### 11.1 Observed in-game values

- (pending)
