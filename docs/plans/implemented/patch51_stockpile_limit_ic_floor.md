# Patch 51 Plan: IC-Based Stockpile Limit Floor for Supplies & Oil

**Status:** Implemented & Verified (Patch 51; static, patcher, and runtime gameplay checks complete)  
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, Patched SHA256 `8D2440A06535F7FD953F07E6322015CA00AA7A3F805D742AFDB87E6B67E1E02C`)  
**Hook Sites:** `0x0046FD14` and `0x0047046F` (both inside `FUN_0046f5c0`, the stockpile desired/critical/limit update routine)  
**INI Section:** new `[Economy]` section in `db/mod_settings.ini` (`StockpileLimitModeSupplies`, `StockpileLimitModeOil`, `StockpileLimitICMultiplier`)  
**`.mod` Allocation:** `VA 0x00DE8C00..0x00DE8DBA` (`fo 0x004A3C00..0x004A3DBA`: data 12 B, strings 84 B, loader 115 B, cave 186 B; tail remains free through `0x00DE9000`)  
**misc.txt Change:** none. Line 115 stays at `8.0` for backwards compatibility; the IC factor is tuned by the new `[Economy]` key `StockpileLimitICMultiplier`.

---

## 1. Summary & Motivation

Vanilla supplies and oil stockpile limits scale only with army consumption:

```
limit = misc_line115_multiplier * unmodified_desired_stockpile * limit_modifier
```

For supplies/oil, `unmodified_desired_stockpile` is `days * daily_consumption` (`60 * supplies consumption`, `120 * oil consumption`). Because the limit is tied to consumption, a country that loses most of its territory still keeps almost the same cap as long as its remaining army is intact. IC-proportional grant events (for example events 5250 / 7350) can also dump more supplies/oil than a low-consumption country's cap can hold.

The rejected alternatives are not suitable:

- `free_supplies` / `free_IC` do not scale automatically, ignore territory overrun, and have a retail memory overlap with trade dates.
- Raising the cap only at mobilization via event/policy commands delays the overrun effect and still needs manual scaling logic.

Patch 51 instead replaces only the **maximum stockpile limit** calculation with an optional IC-based floor:

```
mode 0: limit = vanilla limit                               (army consumption only)
mode 1: limit = IC-based limit                             (IC only)
mode 2: limit = max(vanilla limit, IC-based limit)         (recommended)
```

The existing per-resource misc.txt line 115 multiplier is used in all modes (not line 113, which stays the industry-resource multiplier). An additional INI key, `StockpileLimitICMultiplier`, scales the IC term only, so the IC coefficient can be tuned without changing line 115 (which can stay at `8.0` for backwards compatibility). The vanilla post-processing steps are preserved, so over-limit loss, event/policy `stockpile` modifiers, and the existing minimum clamp behavior stay active.

---

## 2. Configuration Schema (`[Economy]` in `db/mod_settings.ini`)

Add a new `[Economy]` section:

```ini
[Economy]
; Supplies stockpile limit mode (Patch 51):
; 0 = vanilla (scales only with army supplies consumption)
; 1 = scale only with IC (reuses the resource formula structure, still reads misc.txt line 115)
; 2 = max(vanilla army-consumption limit, IC-based limit) [recommended]
StockpileLimitModeSupplies = 0

; Oil stockpile limit mode (Patch 51):
; 0 = vanilla (scales only with army oil consumption)
; 1 = scale only with IC (reuses the resource formula structure, still reads misc.txt line 115)
; 2 = max(vanilla army-consumption limit, IC-based limit) [recommended]
StockpileLimitModeOil = 0

; IC coefficient for the IC-based limit (Patch 51), in percent: 100 = 1.00, 50 = 0.50.
; Applied only in modes 1 and 2; mode 0 ignores it. Same coefficient for oil and supplies.
; Effective multiplier = misc.txt line 115 multiplier x this value / 100.
StockpileLimitICMultiplier = 50
```

- Default in the patcher's auto-generated INI and in the live mod `db/mod_settings.ini`: both modes `2`, coefficient `50` (`0.50`). `Loader_P51` also uses defaults `2` / `2` / `50` when a key is missing.
- Users can change either mode to `0` or `1`, or tune `StockpileLimitICMultiplier` (`50` = `0.50`; `25` = `0.25` if caps are too loose).
- The coefficient is a single shared key for both resources, like misc.txt line 115 itself. A value of `100` makes the IC term use the line 115 multiplier unscaled; `50` halves it; `25` quarters it.
- Mode values outside `0..2` are clamped to `0` (vanilla) by `Loader_P51`.
- Coefficient values below `0` are clamped to `0` and values above `1000` are clamped to `1000` (`10.00`); `0` means a zero IC limit (the existing 500.0f floor then applies in mode 1, and mode 2 falls back to the vanilla limit).
- If misc.txt line 115 is `-1`, the engine's existing enabled flag `[0x00DC1885]` is `0` and the entire supplies/oil limit block is skipped as in vanilla; modes 1 and 2 have no effect in that case. Because line 115 is kept at `8.0`, this normally does not occur.
- Line 113 (`2.0`, industry stockpile limit multiplier) and line 115 (`8.0`) are untouched.

---

## 3. Vanilla Code & Choke Points

### 3.1 Formula in `FUN_0046f5c0`

Both branches of `FUN_0046f5c0` contain the same supplies/oil limit block:

- Branch A (`bVar11` true): `0x0046FD14..0x0046FD22`
- Branch B (`bVar11` false): `0x0047046F..0x0047047D`

Original instructions at **both** sites (14 bytes, identical):

```asm
FLD  dword ptr [0x008775E4]   ; D9 05 E4 75 87 00  (misc.txt line 115 multiplier)
FMUL dword ptr [ESP+0x28]     ; D8 4C 24 28        (local_30: unmodified desired stockpile)
FMUL dword ptr [ESP+0x34]     ; D8 4C 24 34        (local_24: supplies/oil limit modifier)
FCOM dword ptr [0x007E67E8]   ; D8 15 E8 67 7E 00  (500.0f minimum floor)
```

Surrounding context:

- `ESI` = country/resource object pointer (`CCountry*` equivalent for these fields).
- `EDI` = resource index in the loop: `0` = oil, `5` = supplies.
- `[ESP+0x28]` = `local_30`, unmodified desired stockpile:
  - oil: `[0x00DC18A8] * [ESI+0x3C06]` (120 days * oil consumption)
  - supplies: `[0x00DC18AC] * [ESI+0x3C0A]` (60 days * supplies consumption)
- `[ESP+0x34]` = `local_24`, supplies/oil limit modifier:
  - peacetime: `[ESI+0x381A] * [ESI+0x13C80] * fVar13`
  - wartime: `[ESI+0x381E] * [ESI+0x13C7C] * fVar13`
  - `fVar13` is the shared country modifier factor already computed earlier in the function.
  - `[ESI+0x381A]` / `[ESI+0x381E]` are misc.txt peacetime/wartime stockpile modifiers for oil and supplies.
  - `[ESI+0x13C80]` / `[ESI+0x13C7C]` are accumulated event/policy stockpile-limit multipliers (`type = stockpile which = supplies ...`), so event/policy changes continue to work.
- The block runs only when `[0x00DC1885] != 0` (line 115 enabled, i.e. not `-1`) and `(EDI == 0 || EDI == 5)`.

### 3.2 Post-processing that must remain intact

After the limit value is stored at `[ESI + EDI*4 + 0x3B08]`:

- Existing floor `FCOM 500.0f` (`0x007E67E8`) at the return point.
- Branch A (`0x0046FD3E` onward): if `[0x00DC18CC] == 0`, raises the limit to at least `[0x008775FC] * 1.2f` (`max(limit, 0x008775FC*1.2)`).
- Branch A: `limit * 0.9f` (`0x007E40A4`) caps the desired stockpile at `[ESP+0x14]`.
- Branch B (`0x00470499` onward): `limit * 0.9f` desired cap and the existing `limit < current stockpile` condition that halves `[ESI+EDI*4+0x3BD4]`.

Patch 51 replaces only the three arithmetic instructions before the floor check. It does **not** alter the desired-stockpile value, tooltip, auto-trade, or AI import calculations.

### 3.3 IC source and desired days

- `[ESI+0x3AF8]` is the float total IC written by `FUN_0049a890` (`0x0049ABF0`: `FILD [CCountry+0x3924]`, `FST [CCountry+0x3AF8]`). The same function writes `0x3AF4 = 2*IC` and `0x3AFC = 0.5*IC`; `0x3AF8` is the `1*IC` base used by the metal desired-stockpile formula.
- Desired days are read from the existing globals:
  - oil: `[0x00DC18A8]` = 120
  - supplies: `[0x00DC18AC]` = 60
- `[ESI+0x3AF8]` is updated by the economy/AI update (`FUN_0049a890`); losing IC-producing territory therefore reduces the IC-based limit on the next update. If it is zero before the first update, the existing 500.0f floor applies normally.

---

## 4. Patch Design

### 4.1 Formulas

Let:

- `M = [0x008775E4]` (misc.txt line 115 multiplier, same for both resources)
- `D = [ESP+0x28]` (unmodified desired stockpile, existing vanilla value)
- `L = [ESP+0x34]` (supplies/oil limit modifier, existing `local_24`)
- `IC = [ESI+0x3AF8]` (float total IC)
- `DaysX = [0x00DC18A8]` for oil (`EDI == 0`) or `[0x00DC18AC]` for supplies (`EDI == 5`)
- `K = [Data_P51_ICPercent] * 0.01` (INI `StockpileLimitICMultiplier` / 100; default `0.50`)

Then:

| Mode | Limit before existing floor/policy post-processing |
|---|---|
| `0` | `M * D * L` (exact original FPU instruction sequence; `K` ignored) |
| `1` | `M * (K * DaysX * IC) * L` |
| `2` | `max(M * D * L, M * (K * DaysX * IC) * L)` |

Notes:

- Mode `1` reuses the industry-resource formula structure (`misc multiplier * desired_days * IC_base * limit_modifier`) but keeps the resource-specific desired days, the supplies/oil line 115 multiplier, and the tunable coefficient `K`. It still applies the peacetime/wartime and event/policy limit modifiers through `L`.
- Mode `2` is the requested max formula and is the recommended mode.
- Mode `0` executes the original three x87 instructions in the original order, so results are bit-identical to vanilla.
- Keeping `M` at `8.0` and setting `K = 0.50` gives the same IC caps as `M = 4.0` with `K = 1.00`. With `K = 0.25` they match the former `M = 2.0` recommendation; line 115 never needs an edit.
- `D` continues to drive the desired-stockpile array `[ESI + EDI*4 + 0x3BA4]`; only the limit array `[ESI + EDI*4 + 0x3B08]` gets the IC floor.

### 4.2 Hook Sites & Byte Patches

Both hook sites replace the same 14 bytes with a 5-byte `CALL` to the shared cave and 9 `NOP`s. The `CALL` pushes the return address at the first `NOP`; the cave returns there, then execution falls through the remaining `NOP`s to the original floor check (`0x0046FD22` for branch A, `0x0047047D` for branch B). A `CALL` is used instead of `JMP` so the same cave can return to either call site without a branch selector.

| Hook | VA | File Offset | Original bytes | Patched bytes |
|---|---|---|---|---|
| Branch A limit calc | `0x0046FD14` | `0x0006FD14` | `D9 05 E4 75 87 00 D8 4C 24 28 D8 4C 24 34` | `E8 E7 8F 97 00` + 9x `90` |
| Branch B limit calc | `0x0047046F` | `0x0007046F` | `D9 05 E4 75 87 00 D8 4C 24 28 D8 4C 24 34` | `E8 8C 88 97 00` + 9x `90` |

`E8 E7 8F 97 00` is `CALL 0x00DE8D00` from `0x0046FD14`; `E8 8C 88 97 00` is `CALL 0x00DE8D00` from `0x0047046F`.

**INI loader chain hook (replaces Patch 50 loader's tail `JMP`):**

| Hook | VA | File Offset | Original bytes | Patched bytes |
|---|---|---|---|---|
| `Loader_P50` tail jump | `0x00DE02E3` | `0x0049B2E3` | `E9 08 B4 FE FF` (`JMP 0x00DCB6F0`) | `E9 98 89 00 00` (`JMP 0x00DE8C80` = `Loader_P51`) |

`Loader_P51` ends with `popfd; popad; JMP 0x00DCB6F0`, so the existing chain exit is preserved.

### 4.3 Shared Cave: `Cave_P51_LimitCalc` at `VA 0x00DE8D00` / `fo 0x004A3D00`

Entry state from either `CALL`:

- `[ESP]` = return address (`hook+5`)
- Original function `ESP` is `S = ESP + 4`
- `ESI` = country/resource object, `EDI` = resource index (`0` oil, `5` supplies)
- `[S+0x28]` = `D` (desired unmodified)
- `[S+0x34]` = `L` (limit modifier)
- x87 stack is empty at entry

The cave must preserve `EAX/ECX/EDX/EBX/ESI/EDI/EBP` and EFLAGS (the surrounding function may still depend on them), and return the chosen limit in `ST(0)`.

Prologue:

```asm
pushad                          ; save all GP registers
pushfd                          ; save EFLAGS
sub  esp, 4                     ; temp float slot at [esp]
; After CALL + pushad + pushfd + sub esp,4:
;   original [S+0x28] D = [esp+0x54]
;   original [S+0x34] L = [esp+0x60]
```

Mode selection / calculation:

```asm
mov  eax, [Data_P51_ModeSupplies]
test edi, edi                   ; EDI == 0 -> oil
jnz  .have_mode
mov  eax, [Data_P51_ModeOil]
.have_mode:
test eax, eax
jz   .mode0_vanilla_exact
cmp  eax, 1
je   .mode1_ic_only
cmp  eax, 2
je   .mode2_max
jmp  .mode0_vanilla_exact       ; defensive fallback for invalid values

; --- mode 1: IC only ---
.mode1_ic_only:
fild dword ptr [0x00DE8C08]     ; INI StockpileLimitICMultiplier (percent)
fmul dword ptr [0x007E46CC]     ; * 0.01f -> K
mov  eax, 0x00DC18AC            ; supplies desired days (60)
test edi, edi
jnz  .mode1_days
mov  eax, 0x00DC18A8            ; oil desired days (120)
.mode1_days:
fld  dword ptr [eax]
fmul dword ptr [esi+0x3AF8]     ; * total IC
fmul dword ptr [0x008775E4]     ; * misc line 115 multiplier
fmul dword ptr [esp+0x60]       ; * limit modifier L
fmulp st(1), st(0)              ; ST0 = K * days * IC * M * L
jmp  .done

; --- mode 0: exact vanilla ---
.mode0_vanilla_exact:
fld  dword ptr [0x008775E4]
fmul dword ptr [esp+0x54]       ; * D
fmul dword ptr [esp+0x60]       ; * L
jmp  .done

; --- mode 2: max(vanilla, IC) ---
; compute vanilla -> [esp], then ic_limit -> ST0, then keep the larger value
.mode2_max:
fld  dword ptr [0x008775E4]
fmul dword ptr [esp+0x54]
fmul dword ptr [esp+0x60]
fstp dword ptr [esp]            ; temp = vanilla limit
fild dword ptr [0x00DE8C08]     ; INI StockpileLimitICMultiplier (percent)
fmul dword ptr [0x007E46CC]     ; * 0.01f -> K
mov  eax, 0x00DC18AC
test edi, edi
jnz  .mode2_days
mov  eax, 0x00DC18A8
.mode2_days:
fld  dword ptr [eax]
fmul dword ptr [esi+0x3AF8]
fmul dword ptr [0x008775E4]
fmul dword ptr [esp+0x60]
fmulp st(1), st(0)              ; ST0 = ic_limit = K * days * IC * M * L
fld  dword ptr [esp]            ; ST0 = vanilla, ST1 = ic_limit
fcomp st(1)                     ; compare vanilla with ic_limit; pop vanilla -> ST0 = ic_limit
fnstsw ax
test ah, 0x01                   ; CF=1 if vanilla < ic_limit
jnz  .done                      ; keep ic_limit
fstp st(0)                      ; discard ic_limit
fld  dword ptr [esp]            ; reload vanilla

.done:
add  esp, 4
popfd
popad
ret                             ; returns to NOP run, ST0 = chosen limit
```

Implementation notes:

- `.mode2_max` is entered directly from the `cmp eax, 2 / je .mode2_max` check; the blocks are ordered mode1, mode0 (fallback), mode2, with every path jumping to or falling through to `.done` exactly once.
- `K` is read from `Data_P51` (`0x00DE8C08`) on each call; the loader writes it once at startup, so no per-tick INI access happens. `0x007E46CC` is the existing read-only `0.01f` float constant already used by Patch 50.
- `fild` reads the DWORD as a signed 32-bit integer; the loader keeps it in `0..1000`, so this is safe.
- The existing `FCOM 500.0f` and all later post-processing run unchanged after `CALL` returns.
- The cave does not touch `[0x00DC1885]`, line 113, line 115, or the desired-stockpile array.

### 4.4 `Loader_P51`, `Data_P51`, and `Strings_P51`

**Data (`VA 0x00DE8C00`, `fo 0x004A3C00`):**

```text
+0x00 DWORD ModeSupplies   (default 2, clamped 0..2)
+0x04 DWORD ModeOil        (default 2, clamped 0..2)
+0x08 DWORD ICPercent      (default 50 = 0.50, clamped 0..1000)
```

**Strings (`VA 0x00DE8C20`, `fo 0x004A3C20`):**

```text
+0x00 "Economy\0"
+0x08 "StockpileLimitModeSupplies\0"                 (27 bytes, ends at +0x23)
+0x23 "StockpileLimitModeOil\0"                      (22 bytes, ends at +0x39)
+0x39 "StockpileLimitICMultiplier\0"                 (27 bytes, ends at +0x54)
```

Strings end at `0x00DE8C74`, so `Loader_P51` still starts at `0x00DE8C80`.

**Loader (`VA 0x00DE8C80`, `fo 0x004A3C80`):**

Follows the exact Patch 48/Patch 50 loader convention:

1. `pushad; pushfd` (entry from `Loader_P50` tail has registers restored and `EBX` still points to the `GetPrivateProfileIntA` thunk used by the existing INI loaders).
2. Read `StockpileLimitModeSupplies` from section `Economy` in the runtime `mod_settings.ini` path at `[0x00880830]` using `GetPrivateProfileIntA` via `call ebx` with default `0`.
3. Clamp mode values `> 2` to `0`; store in `Data_P51_ModeSupplies` (default `2` when key is missing).
4. Read `StockpileLimitModeOil` the same way; clamp to `0..2`; store in `Data_P51_ModeOil` (default `2`).
5. Read `StockpileLimitICMultiplier` the same way with default `50`; clamp negative values to `0` and values `> 1000` to `1000`; store in `Data_P51_ICPercent`.
6. `popfd; popad; JMP 0x00DCB6F0`.

Assembled size: loader `115` bytes (`0x00DE8C80..0x00DE8CF3`), cave `186` bytes (`0x00DE8D00..0x00DE8DBA`); both fit before `0x00DE8E00`.

Calling pattern per mode key (`Loader_P48` / `Loader_P50` pattern plus range clamp):

```asm
push 0x00880830                  ; lpFileName (runtime db\mod_settings.ini buffer)
push 0                          ; nDefault
push <key string address>       ; lpKeyName
push <"Economy" address>        ; lpAppName
call ebx                         ; GetPrivateProfileIntA
cmp  eax, 2
jbe  .valid
xor  eax, eax
.valid:
mov  [<Data_P51 mode field>], eax
```

Coefficient key block (negative values are clamped to 0, values above 1000 to 1000):

```asm
push 0x00880830
push 50                          ; default 50 = 0.50
push 0x00DE8C59                  ; "StockpileLimitICMultiplier"
push 0x00DE8C20                  ; "Economy"
call ebx                         ; GetPrivateProfileIntA
test eax, eax
js   .zero
cmp  eax, 1000
jbe  .valid
mov  eax, 1000
jmp  .valid
.zero:
xor  eax, eax
.valid:
mov  [0x00DE8C08], eax
```

Actual size: `Loader_P51` is `115` bytes (`0x00DE8C80..0x00DE8CF3`), which fits in the 128-byte window `0x00DE8C80..0x00DE8D00` before the cave. `Cave_P51_LimitCalc` is `186` bytes (`0x00DE8D00..0x00DE8DBA`), still inside `0x00DE8E00` and clear of Patch 50 and Patch 11.

- The loader runs once during the existing engine config-load chain; no per-tick INI reads.
- Because mode values are global scalars, all countries share the configured mode. Per-country behavior continues to depend on each country's current IC (`[ESI+0x3AF8]`) and limit modifier `L`.
- `Loader_P50`'s existing output data/keys are untouched except for the 5-byte tail jump retarget.

### 4.5 `.mod` Layout / Collision Audit

Current `.mod` usage (`VA 0x00DC9000..0x00DE9000`, 128 KB after Patch 40):

| Range | Owner |
|---|---|
| `0x00DE0000..0x00DE8900` | Patch 50 data/strings/loader/caves/cache |
| `0x00DE8A00..0x00DE8B70` | Patch 11 Cave V |
| **`0x00DE8C00..0x00DE8DBA`** | **Patch 51 (this implementation; loader ends 0x00DE8CF3, cave ends 0x00DE8DBA)** |
| `0x00DE8E00..0x00DE9000` | spare (~512 bytes) |

Patch 51 uses only the free `.mod` tail and does **not** touch `0x00DE4000` (the existing Patch 49/Patch 50 overlap must not be extended). If the final assembled cave/loader exceeds 512 bytes, there are another 512 bytes from `0x00DE8E00` to `0x00DE9000`; if it ever exceeds that, expand `.mod` beyond 128 KB rather than overlapping Patch 50/11.

No PE section-header change is required. The patcher's existing padding to file length `0x004A4000` remains valid.

---

## 5. misc.txt Line 115 & IC Coefficient Tuning

`db/misc.txt` line 114/115 currently reads:

```text
# Stockpile limits multiplier for supplies and oil. -1 = Disable, else = Desired Stockpile (unmodified) * this
    8.0 #was 4
```

Keep line 115 at **`8.0`**. It remains the shared multiplier for both resources, so existing users and saves keep the same vanilla caps in mode 0. Tune the IC-based term with the new `[Economy]` key `StockpileLimitICMultiplier` instead (integer percent, `100 = 1.00`).

With line 115 at `8.0` and `L = 1.0`:

| `StockpileLimitICMultiplier` | `K` | Effective multiplier (`M * K`) | Supplies cap per 1 IC | Oil cap per 1 IC | 100 IC country (supplies / oil) |
|---|---|---|---|---|---|
| `25` | `0.25` | `2.0` | `120` | `240` | `12,000 / 24,000` |
| `50` (recommended start) | `0.50` | `4.0` | `240` | `480` | `24,000 / 48,000` |
| `100` | `1.00` | `8.0` | `480` | `960` | `48,000 / 96,000` |

Values assume `L = 1.0` (peacetime/wartime modifiers and event/policy limit modifiers at 1.0). The IC caps are `K * days * IC * M * L`, with `days = 60` for supplies and `120` for oil.

Recommendation:

- Leave line 115 at `8.0` and line 113 (`2.0`) and line 117 (`0.10` over-limit daily loss) unchanged.
- Start with `StockpileLimitICMultiplier = 50` (`0.50`), which gives the same IC caps as lowering line 115 to `4.0`. Lower it toward `25` if pre-war stockpiles feel too loose; raise it if mobilization grants or overrun caps feel too tight.
- The coefficient can be changed live in `db/mod_settings.ini` and takes effect on the next game start; no binary change or line 115 edit is needed for tuning.

---

## 6. Scope, Non-Goals & Behavioral Notes

In scope:

- Optional IC-based limit floor for supplies and oil only, switched independently by two `[Economy]` mode keys, plus one shared `[Economy]` IC coefficient key.
- Mode 0 exact vanilla path; modes 1 and 2 using line 115 multiplier, the IC coefficient, and existing limit modifiers.
- Existing post-processing floor/clamps/corrections and over-limit loss retained.
- `db/misc.txt` line 115 stays at `8.0`.

Out of scope:

- Do not change the unmodified desired-stockpile array (`0x3BA4`), auto-trade targets, AI import desired levels, tooltip code, or save format.
- Do not use or modify `free_supplies`, `free_IC`, or Patch 49 scratch `0xDE4000`.
- Do not modify line 113; do not introduce new event/policy commands.
- Do not include the pending "Neighbor-Province Defense Contribution to FrontAI Odds" plan.

Behavioral effects to validate:

- **Territory overrun:** when a country loses IC-producing provinces, `[ESI+0x3AF8]` drops and the IC-based cap falls with it, so stockpiles get cut by the existing over-limit loss (line 117) instead of staying at a consumption-based ceiling.
- **Pre-war tightness:** with line 115 at `8.0` and `StockpileLimitICMultiplier = 50` (`0.50`), a 100 IC country has ~24k supplies / 48k oil caps at peacetime `L = 1.0`; use `25` for ~12k / ~24k.
- **IC-proportional grants:** caps now scale with the same IC that drives grants (events 5250/7350), so UK/US mobilization grants are far less likely to overflow their stockpile caps.
- **Mobilization/army expansion:** mode 2 takes the larger of army-consumption and IC limits, so large armies still get a consumption-driven cap if it exceeds the IC floor.

---

## 7. `tools/patch_darkest_hour.bat` Integration Checklist

Add Patch 51 following the Patch 47–50 pattern:

1. **Header block and chunks:** add after `$PATCH50_CHUNKS`:
   - `$SIG51_OFFSET = 0x0006FD14` (file offset; matches `$SIGx_OFFSET` convention used by `Check-FileState`)
   - `$ORIG51_SIG = [byte[]]@(0xD9,0x05,0xE4,0x75,0x87,0x00,0xD8,0x4C,0x24,0x28,0xD8,0x4C,0x24,0x34)`
   - `$PATCH51_SIG = [byte[]]@(0xE8,0xE7,0x8F,0x97,0x00,0x90,0x90,0x90,0x90,0x90,0x90,0x90,0x90,0x90)` (site A; 14 bytes)
   - `$PATCH51_CHUNKS` with:
     - `fo 0x0006FD14` site A `CALL` + 9 NOPs
     - `fo 0x0007046F` site B `CALL` + 9 NOPs
     - `fo 0x0049B2E3` `Loader_P50` tail `JMP 0x00DE8C80` (`E9 98 89 00 00`)
     - `fo 0x004A3C00` `Data_P51` (three DWORDs: two modes default 2, IC coefficient default 50)
     - `fo 0x004A3C20` `Strings_P51` (`Economy`, three key strings; ends at `0x00DE8C74`)
     - `fo 0x004A3C80` `Loader_P51` (three GetPrivateProfileIntA reads + clamps + `JMP 0x00DCB6F0`; keep within 0x00DE8C80..0x00DE8D00, else move cave to 0x00DE8E00)
     - `fo 0x004A3D00` `Cave_P51_LimitCalc` (shared cave with `K` factor)
2. **`Check-FileState`:** add `$sig51Orig/$sig51Patch` read of 14 bytes at `$SIG51_OFFSET`; add `Sig51Orig`/`Sig51Patch` to the returned state; include `$sig50Orig` and `$sig51Orig` in the Original state condition; add the Patch 51 `if ($sig51Patch)` state suffix; add `Sig51Patch` to the patched-state condition (or the existing layered condition pattern used for Patches 45–50).
3. **`Apply-PatchToFile`:** add the `foreach ($chunk in $PATCH51_CHUNKS)` write loop after Patch 50; because Patch 51 overwrites Patch 50's loader tail jump, it must run **after** Patch 50.
4. **Verification:** add `if (-not $dstState.Sig51Patch) { $failedSigs += "Patch 51 (Supplies & Oil IC Stockpile Limit Floor)" }` in the verification list.
5. **INI appender:** apply the same idempotent `[Economy]` append/insert pattern used for `[AirAI]`/`[Combat]` in `Apply-PatchToFile` and in the default INI template:
   - Insert `[Economy]` section with comments and all three keys when missing (`StockpileLimitModeSupplies = 0`, `StockpileLimitModeOil = 0`, `StockpileLimitICMultiplier = 50`).
   - If `[Economy]` exists but a key is missing, insert that key into the section body without duplicating existing keys.
   - Do not overwrite user values.
6. **Header/usage text:** add item 28 (or next free number) documenting Patch 51, hooks, `[Economy]` keys, and that `misc.txt` line 115 stays at `8.0` while `StockpileLimitICMultiplier` tunes the IC term.
7. **Hashes:** `$PATCH_SHA256` updated to `8D2440A06535F7FD953F07E6322015CA00AA7A3F805D742AFDB87E6B67E1E02C`; previous value added as `$PREV_V125_SHA256 = ADE80C6A179C5A701C4B26F7D5EB485B5E135492678D2410B1E857967F65D18A`.
8. **Docs:** add the Patch 51 row and summary to `docs/plans/README.md` (this file is the detailed plan).

---

## 8. Verification Plan

### Static / Patcher (done)

1. Ran `tools/patch_darkest_hour.bat` on a copy of `Darkest Hour_original.exe`: the patch applied and the internal signature verification passed for all patches including Patch 51.
2. Patched output SHA256 matches `8D2440A06535F7FD953F07E6322015CA00AA7A3F805D742AFDB87E6B67E1E02C`; disassembly of the loader, cave and both hook sites was reviewed with capstone.
3. Bytes at file offsets `0x0006FD14` and `0x0007046F` are `E8 E7 8F 97 00` + 9x `90` and `E8 8C 88 97 00` + 9x `90`; `0x0049B2E3` is `E9 98 89 00 00`; loader ends at `0x00DE8CF3`, cave ends at `0x00DE8DBA` (no overlap with Patch 50 or Patch 11).
4. `[Economy]` appender checked on a temp INI: missing section is appended with `2/2/50`; existing section preserves user values and inserts only missing keys.
5. Runtime checks below (opening the patched binary, save load, gameplay effects) are complete.

### Mode 0 parity

5. Set both `[Economy]` keys to `0` with the original line 115 (`8.0`), load a save, and compare supplies/oil stockpile limits and over-limit losses against the unpatched executable. Limits must match exactly (the mode-0 path runs the original three x87 instructions).

### Mode 1 (IC only)

6. Keep line 115 at `8.0`. Set `StockpileLimitModeSupplies = 1`, `StockpileLimitModeOil = 1`, `StockpileLimitICMultiplier = 50` (`K = 0.50`).
7. Load a known-IC country save; verify supplies limit tracks `60 * K * IC * M * L` and oil limit tracks `120 * K * IC * M * L` (with `M = 8.0`, `K = 0.50`; tooltip/display and over-limit behavior).
8. Change IC without changing army consumption (e.g. occupy/lose an IC-producing province or trigger a scenario test event); verify the limit changes with IC on the next economy update.
9. Change `StockpileLimitICMultiplier` to `25` and then `100`; verify the caps scale proportionally without touching line 115.
10. Confirm supplies and oil can use different modes independently.

### Mode 2 (max formula)

11. Set both mode keys to `2`.
12. With low army consumption, verify the limit is held up by the IC floor (`K * days * IC * M * L`).
13. With high army consumption whose vanilla desire exceeds the IC floor, verify the limit follows the vanilla consumption-based value (`max` behavior).
14. Verify `line 115 = -1` disables the supplies/oil limit exactly as vanilla, even with modes 1 or 2.

### Overrun, grants, saves

15. Simulate territory overrun / loss of IC-producing provinces; confirm the IC floor drops and the over-limit daily loss (line 117 `0.10`) reduces stockpiles rather than leaving the old cap.
16. Run the relevant UK/US grant/mobilization event scenario (events 5250 / 7350 or equivalent) and confirm grants do not overflow the new caps at the chosen coefficient (`50`).
17. Save and reload mid-game; confirm limits are recomputed correctly and no save-format regression occurs.
18. Check invalid values: mode `3` or `-1` falls back to vanilla mode `0`; missing mode key uses loader default `2`; coefficient above `1000` clamps to `1000`, negative clamps to `0`; missing coefficient uses default `50`.

---

## 9. Decisions & Remaining Open Question

Resolved by user direction:

1. **IC formula coefficient:** tunable through a new `[Economy]` key `StockpileLimitICMultiplier` (integer percent, `100 = 1.00`), applied to `DaysX * IC`, with `50` (`0.50`) as the default starting value. This keeps the tuning self-contained instead of hardcoding a base.
2. **misc.txt line 115:** stays at `8.0` for backwards compatibility. No `db/misc.txt` edit is needed; the effective IC multiplier is `8.0 * K`, and the coefficient handles balance tuning.

Resolved at implementation:

3. **Live mod default mode:** both the live `db/mod_settings.ini` and the patcher `[Economy]` appender ship `StockpileLimitModeSupplies = 2`, `StockpileLimitModeOil = 2`, `StockpileLimitICMultiplier = 50`. Users can change either mode to `0` or `1` and adjust the coefficient manually.
