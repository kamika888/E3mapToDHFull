# Patch 32: Province City Icons Without the Capital Requirement

**Status**: Implemented & Verified
**Engine**: Darkest Hour 1.05.2 (TENE)
**Target File**: `Darkest Hour.exe`
**Hook Sites**: `0x004E4FE0` (file `0x000E4FE0`), `0x004E50C9` (file `0x000E50C9`), `0x004E511E` (file `0x000E511E`)
**Code Caves**: `0x00DD8A00` - `0x00DD8A86` (file `0x00493A00` - `0x00493A86`)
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
probed in this order, each probe being `fopen(path, "rb")`:

| # | Format string | Resolves to (with `Mods\<mod>` and `map\map_3` set) |
|---|---|---|
| 1 | `%s\%s\gfx\city_%d.bmp` (`0x00848240`) | `<mod>\map\map_3\gfx\city_<id>.bmp` |
| 2 | `%s\gfx\city_%d.bmp` (`0x00848214`) | `map\map_3\gfx\city_<id>.bmp` |
| 3 | `gfx\map\city.bmp` (`0x008481EC`) | generic fallback, loaded unconditionally |

This patch removes requirement 4 entirely: **any** province whose `city_<id>.bmp` exists gets the
icon, whether or not it is a capital. Provinces without a dedicated file keep vanilla behaviour if
they are a capital (generic `city.bmp`) and draw nothing if they are not.

## 2. Why the fallback had to be gated as well

Bypassing the capital test alone is not sufficient. The generic `gfx\map\city.bmp` fallback is
reached whenever probes 1 and 2 fail, so every province on the map would then render a city icon.
The patch therefore splits the two cases:

* **Specific icon exists** -> load and draw (vanilla load path, `+0x4B0 = 1`, image cached at `+0x432`).
* **No specific icon, province is the controller's capital** -> vanilla generic `city.bmp`.
* **No specific icon, not a capital** -> draw nothing.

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
00DD8A05  8A 86 B0 04 00 00     MOV AL, [ESI+0x4B0]       ; icon state: 0 = unknown, 1 = loaded, 2 = absent
00DD8A0B  84 C0                 TEST AL, AL
00DD8A0D  74 0E                 JZ  .attempt
00DD8A0F  3C 02                 CMP AL, 2
00DD8A11  74 0F                 JE  .skip                 ; known absent -> vanilla skip path
00DD8A13  C6 44 24 13 01        MOV byte [ESP+0x13], 1
00DD8A18  E9 91 C7 70 FF        JMP 0x004E51AE            ; cached image -> blit
00DD8A1D  E9 DB C5 70 FF  .attempt: JMP 0x004E4FFD       ; build path, probe, load
00DD8A22  E9 BE C7 70 FF  .skip:    JMP 0x004E51E5       ; vanilla "no city icon" continuation
```

### 3.3 Hooks 2a / 2b - probe sites (`0x004E50C9`, `0x004E511E`, 5 bytes each)

Both blocks end with `PUSH 0x0082EEB4` (`"rb"`) on a clean instruction boundary, so the two 5-byte
pushes are replaced by jumps to the same cave. Entry state is identical for both (EAX = path buffer
at `[ESP+0x20]`, ESP unchanged), so one cave serves the mod-directory and no-mod-directory paths.

```text
004E50C9  E9 72 39 8F 00   JMP 0x00DD8A40
004E511E  E9 1D 39 8F 00   JMP 0x00DD8A40
```

### 3.4 Cave 2 - map-directory probe and gated fallback (`0x00DD8A40`, 70 bytes)

```assembly
00DD8A40  8B D0                 MOV EDX, EAX             ; EDX = path buffer
00DD8A42  68 B4 EE 82 00        PUSH 0x0082EEB4          ; "rb"
00DD8A47  52                    PUSH EDX
00DD8A48  E8 C8 DB 9C FF        CALL 0x007A6615          ; fopen(path, "rb")
00DD8A4D  83 C4 08              ADD ESP, 8
00DD8A50  85 C0                 TEST EAX, EAX
00DD8A52  75 1C                 JNZ .found               ; icon file exists
00DD8A54  8B 8E D8 03 00 00     MOV ECX, [ESI+0x3D8]     ; controller
00DD8A5A  85 C9                 TEST ECX, ECX
00DD8A5C  74 17                 JZ  .noicon
00DD8A5E  FF 76 12              PUSH [ESI+0x12]          ; province id
00DD8A61  E8 4A 57 67 FF        CALL 0x0044E1B0          ; Country::GetCapitalProvince
00DD8A66  5A                    POP EDX
00DD8A67  3B C2                 CMP EAX, EDX
00DD8A69  75 0A                 JNE .noicon
00DD8A6B  E9 C0 C6 70 FF        JMP 0x004E5130           ; capital -> vanilla generic city.bmp
00DD8A70  E9 CF C6 70 FF  .found:  JMP 0x004E5144      ; fclose in vanilla, then load
00DD8A75  C6 44 24 13 00  .noicon: MOV byte [ESP+0x13], 0
00DD8A7A  C6 86 B0 04 00 00 02  MOV byte [ESI+0x4B0], 2  ; cache "no icon for this province"
00DD8A81  E9 5F C7 70 FF        JMP 0x004E51E5
```

Note the cave keeps deadline semantics of the retail code: `[ESP+0x13]` is reset to `0` on the
no-icon path (retail sets it to `0` for non-capitals), and the cave leaves ESP byte-identical to
the retail sequence it replaces, so the shared continuation at `0x004E5130` still finds the path
buffer at `[ESP+0x20]`.

## 4. State Caching & Safety Analysis

Retail uses `[province + 0x4B0]` as a one-shot "icon was loaded" flag and `[province + 0x432]` as
the cached `CImageBase*`. Nothing else in the executable reads either field for this structure:

* `0x004E3346` / `0x004E334C` (province init) write `+0x4B0 = 0` and `+0x432 = 0`.
* `0x004E3912` - `0x004E3928` (cleanup) reads the flag, then reads `+0x432` and bails out when the
  pointer is null before touching any vtable.

The patch therefore reuses the flag as a tri-state (`0` unknown, `1` loaded, `2` known absent) and
never writes `+0x432`, so cleanup always sees a null pointer and takes the early-out. Using a
sentinel value avoids a second bitmap and keeps the "does this file exist" `fopen()` probe to a
single occurrence per province per session: without it every visible non-icon province would run
two `fopen()` calls on every rendered frame.

## 5. Operational Notes

* Icon files are resolved through the vanilla search order, so `map\Map_3\gfx\city_<provid>.bmp`
  (i.e. the mod's `map/Map_3/gfx` folder) is probed first.
* The id used in the file name comes from the province structure (`+0x1BE`), not from the province
  name, so file names must use the engine (E3) province id.
* Capitals that own no dedicated icon still receive the generic `gfx\map\city.bmp`, exactly as in
  retail; non-capitals without a file draw nothing.
* Blocks/terrain filtering earlier in `CProvince::Draw` (`+0x180` blocked flag, `+0x3B0 == 1`) is
  untouched, so sea/marked-blocked provinces never show an icon.
