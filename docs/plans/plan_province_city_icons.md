# Patch 32: Province City Icons Without the Capital Requirement

**Status**: Implemented; runtime verification of the capital re-check pending
**Engine**: Darkest Hour 1.05.2 (TENE)
**Target File**: `Darkest Hour.exe`
**Hook Sites**: `0x004E4FE0` (file `0x000E4FE0`), `0x004E50C9` (file `0x000E50C9`), `0x004E511E` (file `0x000E511E`), `0x004E51A7` (file `0x000E51A7`)
**Code Caves**: `0x00DD8A00` - `0x00DD8A8C` and `0x00DD8D30` - `0x00DD8D94` (file `0x00493A00` - `0x00493A8C`, `0x00493D30` - `0x00493D94`)
**Patch Category**: Map Graphics / Province Rendering

---

## 1. Overview & Motivation

`CProvince::Draw` (`0x004E4D70`) is the only code path in the executable that loads and blits a
province city icon. Vanilla restricts that icon to a single province per country: the province must
be the **capital province of its controller**. Every other province is drawn without an icon, or -
when a capital has no dedicated file - with the generic `gfx\map\city.bmp`.

Retail condition (`0x004E4FDA` - `0x004E4FF7`):

```assembly
004E4FDA  MOV ECX, [ESI + 0x3D8]   ; CProvince::m_pController (Country*)
004E4FE0  MOV byte [ESP + 0x13], 0 ; "is drawn as capital" flag
004E4FE5  TEST ECX, ECX
004E4FE7  JZ 0x004E51E5            ; no controller -> no icon
004E4FED  MOV EDI, [ESI + 0x12]    ; province id
004E4FF0  CALL 0x0044E1B0          ; Country::GetCapitalProvince(ECX)
004E4FF5  CMP EAX, EDI
004E4FF7  JNZ 0x004E51E5           ; not the controller's capital -> no icon
```

The icon file name is built from `[province + 0x1BE]` (equal to the province id in practice) and is
probed with the following format strings (selected by whether the mod and map directories are set),
each probe being `fopen(path, "rb")`:

| # | Format string | Resolves to (with `Mods\<mod>` and map dir `map\map_3` set) |
|---|---|---|
| 1 | `%s\%s\gfx\city_%d.bmp` (`0x00848240`) | `<mod>\map\map_3\gfx\city_<id>.bmp` |
| 2 | `%s\gfx\city_%d.bmp` (`0x00848214`) | `map\map_3\gfx\city_<id>.bmp` |
| 3 | `%s\gfx\map\city_%d.bmp` (`0x00848228`) | `<mod>\gfx\map\city_<id>.bmp` (mod set, map dir empty) |
| 4 | `gfx\map\city_%d.bmp` (`0x00848200`) | `gfx\map\city_<id>.bmp` (mod and map dir empty) |
| 5 | `gfx\map\city.bmp` (`0x008481EC`) | generic fallback, loaded unconditionally |

This patch removes requirement 4 entirely: **any** province whose `city_<id>.bmp` exists gets the
icon, whether or not it is a capital. Provinces without a dedicated file keep vanilla behaviour if
they are a capital (generic `city.bmp`) and draw nothing if they are not.

## 2. Why the fallback had to be gated as well

Bypassing the capital test alone is not sufficient. The generic `gfx\map\city.bmp` fallback is
reached whenever probes 1 and 2 fail, so every province on the map would then render a city icon.
The patch therefore splits the two cases:

* **Specific icon exists** -> load and draw (vanilla load path, `+0x4B0 = 1`, image cached at `+0x432`).
* **No specific icon, province is the controller's capital** -> vanilla generic `city.bmp`, cached
  in its own state (`+0x4B0 = 3`, image cached at `+0x432`).
* **No specific icon, not a capital** -> draw nothing (`+0x4B0 = 2`).

Capital status is **not** permanent, so the two capital-only states are re-evaluated every frame:

* `+0x4B0 = 3` (generic capital icon) is re-tested with `Country::GetCapitalProvince`; when the
  province is no longer its controller's capital the icon is simply not drawn (the image stays
  cached, exactly like vanilla's cached-icon behaviour), and it reappears immediately if the
  province becomes a capital again.
* `+0x4B0 = 2` is also re-tested, so a province that becomes a capital after having been cached
  as "no icon" receives the generic `city.bmp` without re-running the `fopen()` probes.
* `+0x4B0 = 1` (dedicated `city_<id>.bmp`) is **never** re-tested and stays drawn regardless of
  capital status.

## 3. Binary Modification

### 3.1 Hook 1 - capital gate replaced (`0x004E4FE0`, 29 bytes)

The whole gate block (`MOV byte [ESP+0x13],0` ... `JNZ 0x004E51E5`) is replaced by a jump to
`Cave_P32_IconGate` plus 24 `NOP`s, so the instruction boundaries of the following
`MOV AL,[ESI+0x4B0]` load path are untouched.

```text
004E4FE0  E9 1B 3A 8F 00   JMP 0x00DD8A00
004E4FE5  90 * 24          NOP
```

### 3.2 Cave 1 - icon gate (`0x00DD8A00`, 39 bytes)

```assembly
00DD8A00  C6 44 24 13 00        MOV byte [ESP+0x13], 0    ; not drawn as capital by default
00DD8A05  8A 86 B0 04 00 00     MOV AL, [ESI+0x4B0]       ; 0 unknown, 1 dedicated, 2 absent, 3 generic
00DD8A0B  84 C0                 TEST AL, AL
00DD8A0D  74 13                 JZ  .attempt              ; state 0 -> build path and probe
00DD8A0F  3C 01                 CMP AL, 1
00DD8A11  74 05                 JE  .dedicated            ; dedicated icon -> always blit
00DD8A13  E9 18 03 00 00        JMP 0x00DD8D30            ; state 2/3 -> re-test capital status
00DD8A18  C6 44 24 13 01        .dedicated: MOV byte [ESP+0x13], 1
00DD8A1D  E9 8C C7 70 FF        JMP 0x004E51AE            ; cached image -> blit
00DD8A22  E9 D6 C5 70 FF  .attempt:   JMP 0x004E4FFD    ; build path, probe, load
```

### 3.3 Hooks 2a / 2b - probe sites (`0x004E50C9`, `0x004E511E`, 5 bytes each)

Both blocks end with `PUSH 0x0082EEB4` (`"rb"`) on a clean instruction boundary, so the two 5-byte
pushes are replaced by jumps to the same cave. Entry state is identical for both (EAX = path buffer
at `[ESP+0x20]`, ESP unchanged), so one cave serves the mod-directory and no-mod-directory paths.

```text
004E50C9  E9 72 39 8F 00   JMP 0x00DD8A40
004E511E  E9 1D 39 8F 00   JMP 0x00DD8A40
```

### 3.4 Cave 2 - map-directory probe and gated fallback (`0x00DD8A40`, 77 bytes)

```assembly
00DD8A40  8B D0                 MOV EDX, EAX             ; EDX = path buffer
00DD8A42  68 B4 EE 82 00        PUSH 0x0082EEB4          ; "rb"
00DD8A47  52                    PUSH EDX
00DD8A48  E8 C8 DB 9C FF        CALL 0x007A6615          ; fopen(path, "rb")
00DD8A4D  83 C4 08              ADD ESP, 8
00DD8A50  85 C0                 TEST EAX, EAX
00DD8A52  75 23                 JNZ .found               ; icon file exists
00DD8A54  8B 8E D8 03 00 00     MOV ECX, [ESI+0x3D8]     ; controller
00DD8A5A  85 C9                 TEST ECX, ECX
00DD8A5C  74 1E                 JZ  .noicon
00DD8A5E  FF 76 12              PUSH [ESI+0x12]          ; province id
00DD8A61  E8 4A 57 67 FF        CALL 0x0044E1B0          ; Country::GetCapitalProvince
00DD8A66  5A                    POP EDX
00DD8A67  3B C2                 CMP EAX, EDX
00DD8A69  75 11                 JNE .noicon
00DD8A6B  C6 86 B0 04 00 00 03  MOV byte [ESI+0x4B0], 3  ; pre-tag generic capital icon
00DD8A72  E9 B9 C6 70 FF        JMP 0x004E5130           ; capital -> vanilla generic city.bmp
00DD8A77  E9 C8 C6 70 FF  .found:  JMP 0x004E5144      ; fclose in vanilla, then load
00DD8A7C  C6 44 24 13 00  .noicon: MOV byte [ESP+0x13], 0
00DD8A81  C6 86 B0 04 00 00 02  MOV byte [ESI+0x4B0], 2  ; cache "no icon for this province"
00DD8A88  E9 58 C7 70 FF        JMP 0x004E51E5
```

Note the cave keeps deadline semantics of the retail code: `[ESP+0x13]` is reset to `0` on the
no-icon path (retail sets it to `0` for non-capitals), and the cave leaves ESP byte-identical to
the retail sequence it replaces, so the shared continuation at `0x004E5130` still finds the path
buffer at `[ESP+0x20]`.

### 3.5 Hook 3 - generic-icon cache tag (`0x004E51A7`, 7 bytes)

Both the dedicated-file load and the generic fallback converge on `MOV byte [ESI+0x4B0], 1`
(`0x004E51A7`), which cannot distinguish the two. The 7-byte store is replaced by a jump:

```text
004E51A7  E9 D4 3B 8F 00   JMP 0x00DD8D80
004E51AC  90 90            NOP
```

### 3.6 Cave 3 - cache tag (`0x00DD8D80`, 21 bytes)

The two sites that enter the generic fallback (`Cave_P32_ProbeFallback` and
`Cave_P32_CapitalGate`) write `+0x4B0 = 3` **before** jumping to `0x004E5130`. The load-tag cave
therefore only has to preserve an existing `3` and otherwise store the vanilla `1`. This avoids
inspecting the path string: a dedicated icon can also be probed as `gfx\map\city_<id>.bmp`
(format string `0x00848200`), so a `gfx\` prefix is not unique to the fallback.

```assembly
00DD8D80  80 BE B0 04 00 00 03     CMP byte [ESI+0x4B0], 3  ; pre-tagged generic load?
00DD8D87  74 07                    JE  .done
00DD8D89  C6 86 B0 04 00 00 01     MOV byte [ESI+0x4B0], 1  ; dedicated icon
00DD8D90  E9 19 C4 70 FF  .done:  JMP 0x004E51AE         ; continue to the blit
```

### 3.7 Cave 4 - capital re-check for states 2/3 (`0x00DD8D30`, 59 bytes)

Reached from the gate for both capital-only states. It replays the vanilla capital test (without
any `fopen()`), sets `[ESP+0x13]` when the icon is drawn, and either blits the cached generic
image, loads the generic image (state 2 that has just become a capital), or takes the vanilla
"no city icon" continuation. Before entering the generic load it writes `+0x4B0 = 3`, which
`Cave_P32_IconCacheTag` preserves so the load is tagged as the generic fallback.

```assembly
00DD8D30  8B 8E D8 03 00 00        MOV ECX, [ESI+0x3D8]     ; CProvince::m_pController
00DD8D36  85 C9                    TEST ECX, ECX
00DD8D38  74 2C                    JZ  .skip
00DD8D3A  FF 76 12                 PUSH [ESI+0x12]          ; province id (caller cleans)
00DD8D3D  E8 6E 54 67 FF           CALL 0x0044E1B0          ; Country::GetCapitalProvince
00DD8D42  5A                       POP EDX
00DD8D43  3B C2                    CMP EAX, EDX
00DD8D45  75 1F                    JNE .skip                ; no longer a capital -> draw nothing
00DD8D47  C6 44 24 13 01           MOV byte [ESP+0x13], 1
00DD8D4C  80 BE B0 04 00 00 03     CMP byte [ESI+0x4B0], 3
00DD8D53  74 0C                    JE  .blitCached
00DD8D55  C6 86 B0 04 00 00 03     MOV byte [ESI+0x4B0], 3  ; pre-tag generic load
00DD8D5C  E9 CF C3 70 FF           JMP 0x004E5130           ; state 2 + capital -> load generic
00DD8D61  E9 48 C4 70 FF           .blitCached: JMP 0x004E51AE
00DD8D66  E9 7A C4 70 FF           .skip:       JMP 0x004E51E5
```

`EAX` is clobbered by the call, so the state is reloaded from `[ESI+0x4B0]` after the capital test.
The pushed province id / `POP EDX` matches the retail call site (`GetCapitalProvince` is
caller-clean); all other registers used by the continuation (`ESI`, `EBX`, `EBP`) are preserved.

## 4. State Caching & Safety Analysis

Retail uses `[province + 0x4B0]` as a one-shot "icon was loaded" flag and `[province + 0x432]` as
the cached `CImageBase*`. Nothing else in the executable reads either field for this structure:

* `0x004E3346` / `0x004E334C` (province init) write `+0x4B0 = 0` and `+0x432 = 0`.
* `0x004E3912` - `0x004E3928` (cleanup) reads the flag, then reads `+0x432` and bails out when the
  pointer is null before touching any vtable.

The patch therefore reuses the flag as a four-state cache and never writes `+0x432` itself:

| `+0x4B0` | Meaning | Drawing behaviour |
|---|---|---|
| `0` | Unknown | Build path, run the vanilla `fopen()` probe(s), load |
| `1` | Dedicated `city_<id>.bmp` cached | Always blit, regardless of capital status |
| `2` | No dedicated file (not a capital at probe time) | Capital test each frame; if it becomes a capital, load generic `city.bmp` |
| `3` | Generic `city.bmp` cached | Capital test each frame; blit only while it is a capital |

The generic fallback is tagged by the caller (`+0x4B0 = 3`) immediately before jumping into the
vanilla generic loader; `Cave_P32_IconCacheTag` preserves that value and stores `1` for every other
load. No path-string inspection is involved, which matters because the probe at `0x004E50C9` can
legitimately resolve a dedicated icon as `gfx\map\city_<id>.bmp` (format string `0x00848200`).

Since every non-zero value means "an image pointer is cached", cleanup still frees `+0x432` for
states 1 and 3 exactly as vanilla does. Using sentinel values avoids a second bitmap and keeps the
"does this file exist" `fopen()` probe to a single occurrence per province per session: without it
every visible non-icon province would run two `fopen()` calls on every rendered frame. The capital
test itself is the same call vanilla already performed for every visible province on every frame,
so the per-frame re-check adds no cost relative to retail.

## 5. Operational Notes

* Icon files are resolved through the vanilla search order, so `map\Map_3\gfx\city_<provid>.bmp`
  (i.e. the mod's `map/Map_3/gfx` folder) is probed first.
* The id used in the file name comes from the province structure (`+0x1BE`), not from the province
  name, so file names must use the engine (E3) province id.
* Capitals that own no dedicated icon still receive the generic `gfx\map\city.bmp`, but only while
  they remain a capital: losing capital status hides the icon, and regaining it shows the cached
  image again without reloading. Non-capitals without a file draw nothing.
* Dedicated `city_<id>.bmp` icons are unconditional and keep drawing after a province stops being a
  capital.
* Blocks/terrain filtering earlier in `CProvince::Draw` (`+0x180` blocked flag, `+0x3B0 == 1`) is
  untouched, so sea/marked-blocked provinces never show an icon.
