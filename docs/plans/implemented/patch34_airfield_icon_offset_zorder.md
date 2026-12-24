# Patch 34: Airfield Icon Offset & City Icon Z-Order

**Status**: Implemented & Verified
**Engine**: Darkest Hour 1.05.2 (TENE)
**Target File**: `Darkest Hour.exe`
**Hook Sites**: `0x004E56AD` (file `0x000E56AD`), `0x004E56B5` (file `0x000E56B5`), `0x004E56C7` (file `0x000E56C7`)
**Code Cave**: `0x00DD8970` - `0x00DD89EA` (file `0x00493970` - `0x004939EA`, 123 bytes)
**Patch Category**: Map Graphics / Province Rendering

---

## 1. Overview & Motivation

In `CProvince::Draw` (`0x004E4D70`), the airfield sprite (`[ESI+0x43A]`, loaded from `gfx\map\airfield.bmp` for building pointer `[ESI+0x1DE]`) is positioned relative to the province's **city coordinates** (`[ESI+0x3F2]`, `[ESI+0x3F6]`):

- **Coordinate source (`FUN_004EA860`)**: The province loader reads the first coordinate pair after `Rare Materials` in `Province.csv` (`City XPos` / `City YPos`) into `CProvince+0x3F2` and `CProvince+0x3F6` (falling back to a computed default from `FUN_004D7870` only if both values are `0`).
- **Vanilla offset (`0x004E568E` - `0x004E56C4`)**:
  - When a city icon was drawn this frame (`[ESP+0x13] != 0`), vanilla shifts the airfield to `(CityX + 16, CityY + 16)` (`0x10` px).
  - When no city icon was drawn (`[ESP+0x13] == 0`), vanilla shifts the airfield to `(CityX + 8, CityY + 8)`.
- **Vanilla draw order**: The city icon (`[ESI+0x432]`) is blitted at `0x004E51AE` - `0x004E51E0`, and the airfield is drawn much later at `0x004E56C7` - `0x004E56D0`. Between them, the supply depot icon (`[ESI+0x45E]`) is drawn at `(CityX - 8, CityY + 8)` (`0x004E537E` - `0x004E53AF`).

Because city icons are `32x32` (with most artwork in the lower portion) and the mod's `airfield.bmp` frames are `34x34` (`68x34` strip), a `+16` px offset leaves heavy overlap, and drawing the airfield after the city causes the airfield icon to cover the city icon (especially noticeable now that Patch 32 draws `city_<id>.bmp` icons on non-capital provinces).

This patch:
1. Increases the airfield offset in the city-icon case (`[ESP+0x13] != 0`) from `+16` (`0x10`) to **`+20` (`0x14`)** pixels on both X and Y, leaving the `+8` no-icon case untouched.
2. Hooks the airfield draw call (`0x004E56C7`) into `Cave_P34_CityOverAirfield` so that when a city icon was drawn (`[ESP+0x13] != 0`), the city icon is re-blitted **on top** of the airfield, followed by re-blitting the supply icon (`[ESI+0x45E]`) if its draw condition holds so the re-blitted city icon does not cover the supply icon.

---

## 2. Vanilla Code & Binary Modification

### 2.1 Inline Offset Increase (`0x004E56AD`, `0x004E56B5`, 1 byte each)

Retail instructions (`0x004E56A9` - `0x004E56C6`):

```assembly
004E56A9  74 0D              JZ  0x004E56B8          ; [ESP+0x13] == 0 (no city icon)
004E56AB  83 C0 10           ADD EAX, 0x10           ; Y += 16  --> patched to 0x14 (20)
004E56AE  50                 PUSH EAX
004E56AF  8B 44 24 18        MOV EAX, [ESP + 0x18]   ; City XPos
004E56B3  83 C0 10           ADD EAX, 0x10           ; X += 16  --> patched to 0x14 (20)
004E56B6  EB 0B              JMP 0x004E56C3
004E56B8  83 C0 08           ADD EAX, 0x08           ; Y += 8 (no city icon, unchanged)
004E56BB  50                 PUSH EAX
004E56BC  8B 44 24 18        MOV EAX, [ESP + 0x18]
004E56C0  83 C0 08           ADD EAX, 0x08           ; X += 8 (no city icon, unchanged)
004E56C3  50                 PUSH EAX
004E56C4  FF 52 18           CALL dword ptr [EDX+0x18] ; SetPos(X, Y)
```

| File Offset | VA | Original | Patched | Meaning |
|---|---|---|---|---|
| `0x000E56AD` | `0x004E56AD` | `0x10` | `0x14` | City-icon airfield Y offset (`16` -> `20` px) |
| `0x000E56B5` | `0x004E56B5` | `0x10` | `0x14` | City-icon airfield X offset (`16` -> `20` px) |

### 2.2 Hook Site (`0x004E56C7`, 12 bytes)

Replaces the original airfield draw sequence:

```assembly
; Original (12 bytes @ 0x004E56C7 - 0x004E56D2):
004E56C7  8B 8E 3A 04 00 00  MOV ECX, [ESI + 0x43A]
004E56CD  55                 PUSH EBP
004E56CE  8B 11              MOV EDX, [ECX]
004E56D0  FF 52 10           CALL dword ptr [EDX + 0x10]

; Patched (12 bytes):
004E56C7  E9 A4 32 8F 00     JMP 0x00DD8970          ; Cave_P34_CityOverAirfield
004E56CC  90 * 7             NOP
```

### 2.3 Cave: `Cave_P34_CityOverAirfield` (`0x00DD8970` - `0x00DD89EA`, 123 bytes)

Located in the free `.mod` gap between Patch 31 (`0x00DD896B`) and Patch 32 (`0x00DD8A00`).

```assembly
00DD8970  8B 8E 3A 04 00 00        MOV ECX, [ESI + 0x43A]       ; replay original airfield draw
00DD8976  55                       PUSH EBP
00DD8977  8B 11                    MOV EDX, [ECX]
00DD8979  FF 52 10                 CALL dword ptr [EDX + 0x10]
00DD897C  80 7C 24 13 00           CMP byte ptr [ESP + 0x13], 0   ; was a city icon drawn?
00DD8981  74 63                    JE  .done
00DD8983  8B 8E 32 04 00 00        MOV ECX, [ESI + 0x432]       ; city sprite CImageBase*
00DD8989  85 C9                    TEST ECX, ECX
00DD898B  74 59                    JE  .done
00DD898D  FF B6 F6 03 00 00        PUSH dword ptr [ESI + 0x3F6]   ; City YPos
00DD8993  FF B6 F2 03 00 00        PUSH dword ptr [ESI + 0x3F2]   ; City XPos
00DD8999  8B 01                    MOV EAX, [ECX]
00DD899B  FF 50 18                 CALL dword ptr [EAX + 0x18]    ; SetPos(CityX, CityY) (callee-clean)
00DD899E  8B 8E 32 04 00 00        MOV ECX, [ESI + 0x432]
00DD89A4  89 59 6A                 MOV [ECX + 0x6A], EBX          ; fog-of-war/visibility flag
00DD89A7  55                       PUSH EBP
00DD89A8  8B 11                    MOV EDX, [ECX]
00DD89AA  FF 52 10                 CALL dword ptr [EDX + 0x10]    ; re-blit city icon on top
00DD89AD  F7 05 44 84 A9 00 00 02 00 00  TEST dword ptr [0x00A98444], 0x200  ; supply mapmode/toggle
00DD89B7  74 2D                    JE  .done
00DD89B9  8B 86 D8 03 00 00        MOV EAX, [ESI + 0x3D8]       ; province controller
00DD89BF  3B 05 90 CA D0 00        CMP EAX, [0x00D0CA90]          ; == player country?
00DD89C5  75 1F                    JNE .done
00DD89C7  D9 86 70 02 00 00        FLD dword ptr [ESI + 0x270]    ; local supply stockpile
00DD89CD  D8 1D 80 33 7E 00        FCOMP dword ptr [0x007E3380]   ; > 0.0f?
00DD89D3  DF E0                    FNSTSW AX
00DD89D5  F6 C4 41                 TEST AH, 0x41
00DD89D8  75 0C                    JNE .done
00DD89DA  8B 8E 5E 04 00 00        MOV ECX, [ESI + 0x45E]       ; supply sprite (pos/+0x6A already set)
00DD89E0  55                       PUSH EBP
00DD89E1  8B 11                    MOV EDX, [ECX]
00DD89E3  FF 52 10                 CALL dword ptr [EDX + 0x10]    ; re-blit supply icon on top
00DD89E6  E9 E8 CC 70 FF     .done: JMP 0x004E56D3
```

---

## 3. Operational & Tuning Notes

- **Other icons**:
  - Harbour (`+0x436`, drawn at `[ESI+0x3E0]`/`+0x3E4`) and AA/forts (`+0x43E`/`+0x442`, drawn at `[ESI+0x412]`/`+0x416`) use separate coordinate pairs and are unaffected.
  - Supply (`+0x45E`, drawn at `(CityX - 8, CityY + 8)`) was originally drawn between city and airfield, so the cave re-blits it after the city icon whenever the supply-icon condition holds.
  - Rocket (`+0x456` at `(CityX + 8, CityY - 8)`), Nuke (`+0x44E` at `(CityX - 8, CityY - 8)`), and beach/radar are drawn after `0x004E56D3` and keep their vanilla Z-order.
- **Stack discipline**: All virtual `SetPos` (`+0x18`) and `Draw` (`+0x10`) calls are callee-clean `__thiscall`, leaving `ESP` and `[ESP+0x13]` unchanged on exit.
- **Adjusting the offset**: To change the city-case airfield offset without re-assembling the cave, edit the two `FA==` (`0x14`, 20 px) chunks at file offsets `0x000E56AD` and `0x000E56B5` in `patch_darkest_hour.bat` (for example, `GA==` = `0x18` = 24 px, or `IA==` = `0x20` = 32 px for zero overlap with `32x32` city icons).
