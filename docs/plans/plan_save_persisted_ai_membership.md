# Patch 36 (Proposed): Persisting Unit AI Membership In The Savegame

> [!NOTE]
> **Status: Analysis and design only. Nothing implemented, no bytes patched, no save edited.**
> All addresses were re-read from `Darkest Hour_original.exe` in Ghidra during this pass.
> Claims marked *unverified* have not been measured in a running game.
>
> **This revision replaces the earlier per-division `aiowner = 1` key design.** That design is
> dead: the savegame `division = { }` sub-parser treats an unknown key as a hard error, so the
> retail loader rejects the whole save (see 1.2). The carrier is now an existing numeric array.

## 1. Verified behaviour of the savegame unit parser

### 1.1 Outer level: `landunit = { }` is silent

The country block reader `FUN_004F14E0` hands each `landunit` block to `FUN_0053F730`. That
function dispatches on the keyword id with a plain `switch` whose `default` is **not** an error:

```
switch (iVar6) {
case 0xf:   ...            ; falls straight through to the loop top
default:    goto switchD_0053f8c9_caseD_10;   ; == read next token
case 0xb8:  ...            ; division  (see 1.2)
case 0xee:  ...            ; landunit
case 0xf4:  ...            ; location
}
FUN_005349b0();            ; only reached by falling out of a case body
```

So an unknown key at `landunit` level is quietly discarded. This is why `horse = 1` produced no
complaint.

### 1.2 Inside `division = { }` it is a hard error

`case 0xb8` reaches `FUN_00552C70` (thunk `0x00552C60`, entry `[1]` of the sub-vtable at
`0x007E848C`). Its keyword dispatch ends in

```
switchD_00552e0f_caseD_33:
  FUN_005349b0(s_Unknown_00852ac8);
```

`FUN_005349B0` logs through `FUN_00429A00` and increments the error counter `DAT_00dc4b60`. The
format string at `0x00850BDC` is `"ERROR : (%s) '%s %s %s' Line = %d file = %s"`.

This is exactly the reported failure:

```
ERROR : (Unknown ) 'aiowner = 1' Line = 199858 file = ...\AutoSave_Argentina_1939_January_1.eug
```

**Consequence: no new key of any kind may be added inside `division = { }` unless we also patch
the loader, and retail must still accept the file. Both of those are constraints the array
carrier avoids entirely.**

### 1.3 Arrays are unbounded

`all` (`case 0x243`), `mod` (`case 0x256`) and `land` (`case 0x145`) are read by
`FUN_00535790` (floats) and `FUN_005357F0` (ints), which loop until the closing token `4` (`}`)
with **no element count and no bounds check**:

```
case 0x243:
  local_b0 = local_b0 + 1;
  iVar8 = FUN_00535790(param_1 + 0x3b);   ; reads until '}', not 17 elements
```

That is why an extra `mod` value loaded without complaint. It also means an extra element writes
past the intended array, which is the hazard the design has to respect (2.3).

## 2. Object layout and field map (verified)

`CDivision` is constructed by `FUN_004FB840`; the constructor's base pointer is the same base the
parser uses, which is what fixes the offsets below. `all` is zeroed as exactly 17 dwords at
`+0xEC`, `mod` as exactly 9 dwords at `+0x130`.

The serialiser `FUN_0054F830` is the same object seen from `+0x12` (its `all` loop reads
`base+0xDA`, i.e. `+0x12` below the parser's `+0xEC`). File order in every save is:

```
division = { id, name, flag, mod, all, land }
```

### 2.1 `mod` - 9 ints at `+0x130`

| # | key | meaning | notes |
|---|---|---|---|
| 0 | `mod[0]` | unit type id | written by `0x141`; `0x8C` = none |
| 1 | `mod[1]` | sub-type id | derived from the type table, not independent |
| 2 | `mod[2]` | model index | written by `0x341` (`model`) |
| 3 | `mod[3]` | brigade count | computed from the 5 brigade slots |
| 4 | `mod[4]` | upgrade target type | copied from the model record; `0x8C` = none |
| 5 | `mod[5]` | upgrade target model | copied from the model record; `-1` = none |
| 6 | `mod[6]` | `location` | written by `0xF4` (province id), 97% zero |
| 7 | `mod[7]` | `redep_target` | written by `0x363` (province id), 99.4% zero |
| 8 | `mod[8]` | `reinforcing` | written by `0x3F3`; **0 in all 853,816 arrays** |

Sanity check: a 1939 British infantry division carries `mod = { 0 0 9 0 0 10 0 0 0 }` -
type 0, model 9, upgrade to model 10, no brigades, no upgrade type override. Every `0x8C` in
slot 4 pairs with `-1` in slot 5, which independently confirms slots 4/5 are one upgrade pair.

### 2.2 `all` - 17 floats at `+0xEC`

| # | key | meaning | default (ctor) | observed |
|---|---|---|---|---|
| 0 | `strength` | current strength | 100.0 | 0-100, coarse |
| 1 | `max_strength` | strength ceiling | 100.0 | ~100, occasionally 50/55/60/70/80 |
| 2 | `organisation` | current org | 0 | fractional, 0-100 |
| 3 | `defaultorganisation` | max org | 30.0 | 20-95 |
| 4 | `morale` | morale | 30.0 | 10-90 |
| 5 | `experience` | experience | 0 | 0-90 |
| 6 | `div_upgr_progress` | upgrade progress | 0 | 0 for 72% |
| 7 | `supplyconsumption` | supply use | 0 | 0-2.2 |
| 8 | `fuelconsumption` | fuel use | 0 | 0-4.5 |
| 9 | `maxspeed` | movement speed | 0 | 1-40 by type |
| 10 | `airdefence` | air defence | 0 | 0-35 |
| 11 | `airattack` | air attack | 0 | 0-10 |
| 12 | *(none)* | **no key exists** | 0 | **0 in all 853,817 arrays** |
| 13 | *(none)* | model combat-penalty pair (out-of-supply), `-0.1` typical | 0 | -0.1 / -0.15 / -0.3 / -0.4 |
| 14 | *(none)* | model combat-penalty pair (out-of-fuel), `-0.3` typical | 0 | -0.1 / -0.2 / -0.3 |
| 15 | *(none)* | upgrade cost factor = model record `+0x38` | 1.0 | 0.25-1.0 |
| 16 | *(none)* | upgrade time factor = model record `+0x34` | 1.0 | 0.2-0.6 |

Slots 13/14 carry values matching the `no_supplies_combat_mod` / `no_fuel_combat_mod` model
fields; the exact token-to-slot assignment is not yet confirmed, only the value range and the fact
that no key in `FUN_00552C70` writes them (they arrive via the model-apply path).

### 2.3 `land` - 13 ints at `+0x2CC`

| # | key | meaning | observed |
|---|---|---|---|
| 0 | `defensiveness` | | 5-50 |
| 1 | `toughness` | | 16-70 |
| 2 | `softness` | | 25-100 |
| 3 | `suppression` | | 0-22 |
| 4 | `softattack` | | 0-22 |
| 5 | `hardattack` | | 0-13 |
| 6 | `transportweight` | | 0-40 |
| 7 | `speed_cap_art` | artillery speed cap | **0 in all 658,724 arrays** |
| 8 | `speed_cap_eng` | engineer speed cap | **0 in all 658,724 arrays** |
| 9 | `speed_cap_aa` | AA speed cap | **0 in all 658,724 arrays** |
| 10 | `speed_cap_at` | AT speed cap | **0 in all 658,724 arrays** |
| 11 | *(none)* | unidentified persisted value | 0 in 79%, else 5-22 |
| 12 | *(none)* | "division has artillery" flag, `1.0f` set when a brigade of type 3 is present | 0 or 1 |

### 2.4 Slot audit - what can be repurposed

Corpus: every `.eug` in `scenarios/save games/` (185 files, 853,817 division blocks).

| slot | always zero? | written by a key? | read by gameplay? | verdict |
|---|---|---|---|---|
| `mod[8]` `reinforcing` | yes, 853,816 / 853,816 | yes (`0x3F3`, and the writer re-emits it when > 0) | it is live reinforcement state | **not free** |
| `all[12]` | yes, 853,817 / 853,817 | **no key exists** | *unverified* | **only candidate** |
| `land[7..10]` speed caps | yes, 658,724 / 658,724 | yes, four distinct keys | feeds the speed formula; a non-zero cap clamps movement | **not free** |
| `land[11]` | no (79%) | no key | unknown | **not free** - carries data |
| `land[12]` | no (0/1) | computed from brigades | combat-relevant | **not free** |

Conclusion: nothing in these three arrays is provably dead except `all[12]`, and even that rests
on *absence of evidence* (no key writes it, no save ever contains a non-zero value) rather than on
a confirmed read/write survey. That single slot is worth one targeted test before it is relied on.

## 3. Design A (preferred, pending one test): overload `all[12]`

If `CDivision+0x11C` is confirmed unused, the whole feature collapses to three small edits and no
new storage at all:

* **Writer:** no change. `FUN_0054F830` already dumps all 17 floats verbatim, so whatever sits in
  slot 12 is saved automatically. Retail does the same, so the value survives a retail re-save.
* **Loader:** no change. `case 0x243` already reads 17 floats straight into `+0xEC`, so the value
  comes back on load in the right place.
* **Producer:** set slot 12 in the capture/reassignment code that already knows the controller
  class. One store, ~8 bytes of patch.
* **Consumer:** one compare in the capture filter, same injection site as the geometric plan.
* **Encoding:** `0` = unknown/legacy (today's behaviour), `1` = garrison, `2` = unassigned,
  `3` = other. Keep it a small integer float so a retail load is numerically harmless.

Because `all` is written before nothing that overwrites slot 12, there is no ordering constraint,
no parser change, no `.mod` growth, and saves stay loadable by retail byte-for-byte.

**The one blocking test:** confirm nothing reads `+0x11C`. Plan: attach the debugger, find a live
`CDivision`, set a hardware read watchpoint on `+0x11C`, run a game hour with fighting, movement
and reinforcement happening, and confirm zero hits. If it fires, Design A is dead and Design B
applies.

## 4. Design B (fallback): an 18th `all` element

Only if `all[12]` turns out to be live.

An 18th float in `all` lands at `+0x130` - which is `mod[0]`, the unit type. That is survivable
**only** because the parser is order-driven and `mod` can be rewritten afterwards:

* Our writer must emit the division children in the order `id, name, flag, all, mod, land`
  (retail emits `flag, mod, all, land`). Then a retail load of our save parses `all` (18 values,
  the 18th clobbering the unit type), then parses `mod` and restores the real type. Lossless.
* Our loader needs a bounded replacement for `case 0x243` that takes exactly 18 floats: 17 into
  `+0xEC` and the 18th into a side slot, rather than letting the unbounded loop write `+0x130` and
  trash the type in our own binary.
* Retail re-saving our file drops the 18th value (its writer loops 17). That is graceful
  degradation back to today's behaviour, and must be stated in save-compatibility notes.

Cost of Design B over Design A: a writer reordering, a new bounded array reader, and a manual
check that no other code path depends on `all` being 17 long.

## 5. What is *not* settled

* **Per-division vs per-landunit granularity.** The capture loop in `UpdateFronts` walks divisions
  and the earlier `+0x1F4` controller reading was not re-verified against the decompiler's own
  differing sub-object bases. Decide before writing the producer patch.
* **Stale values on division death.** Slot 12 travels with the division, so a recycled division
  object must have slot 12 cleared where the rest of the struct is reset.
* **Front identity is still not persistable.** Fronts have no stable id; matching them across a
  load needs a canonical key (e.g. lowest descriptor province). Out of scope.
* **Checksum.** Saves are not checksummed (`which = "Darkest Hour v 1.05.2 (TPEO)"` is a version
  string only), so mixed binaries still load.

## 6. Resource budget

| Item | Bytes | Applies to |
|---|---|---|
| Producer store | ~10-15 | A and B |
| Capture-filter test | ~25 | A and B |
| Bounded 18-float reader | ~60-90 | B only |
| Writer child reordering | ~40-60 | B only |
| Side table (only if neither carrier works) | ~40 KB data, needs `.mod` growth | fallback |

Design A needs no `.mod` growth. Design B does not either; only the side-table fallback does, and
that is why `tools/patch_darkest_hour.bat` (still carrying 32 KB-era `SizeOfImage` /
`VirtualSize` / `SizeOfRawData` constants) stays a prerequisite only for the fallback.

## 7. Validation plan

1. Load a hand-edited save with slot 12 set, in **retail**: no `savedebug.txt` line, no popup, and
   unit behaviour identical to today.
2. Same save in the modified binary with the filter enabled: the tagged division is not taken by a
   front that would otherwise take it; count `present()` per CHI front before/after.
3. Save from the modified binary: slot 12 reappears on the same division and on no other; save
   again and confirm byte-identical output.
4. Load that save in retail and save from retail: slot 12 survives (Design A) or is dropped
   (Design B).
5. Feature disabled: modified binary must produce saves byte-identical to today's.
6. Kill a division, save, reload: no stale classification on a recycled object.

## 8. Files that would be touched

* `tools/patch_darkest_hour.bat` - the producer store and the capture filter (plus the bounded
  reader and writer reordering only for Design B).
* `db/mod_settings.ini` - `[AI] PersistUnitAIMembership`, `[AI] UsePersistedMembershipOnLoad`.
* `docs/engine/scripting_and_parser_compatibility.md` - currently documents only the top-level
  token rule; add the unit-block rule (silent at `landunit` level, hard error inside `division`)
  and the `FUN_0053F730` / `FUN_00552C70` split.
* `docs/plans/plan_front_creation_rear_capture_scope.md` - cross-reference: same injection site.

No `.eug`, `.inc` or `.ai` content changes; with both settings at `0` the binary behaves exactly
as today and emits exactly the same saves.
