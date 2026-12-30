# Map & Lightmap Engine Architecture (Europa Engine / Darkest Hour)

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Binary Executable**: `Darkest Hour.exe` (Image Base: `0x00400000`, Checksum: `TENE`)  
**Scope**: In-depth specification of the map rendering pipeline, lightmap binary table format, coordinate mapping, zoom level indexing, and the hardcoded 60-entry tile header limit.

---

## 1. Map Coordinates & Tile Dimensions

Darkest Hour renders maps using a tiled grid system. Each tile is uniformly $32 \times 32$ pixels.

### Dimension Reference
* **Vanilla Map**: $18,432 \times 7,680$ pixels ($576 \times 240$ tiles = 138,240 tiles).
* **E3 Map (`Map_3`)**: $29,952 \times 11,520$ pixels ($936 \times 360$ tiles = 336,960 tiles).

```
Full Map Dimensions (E3): 29,952 (W) x 11,520 (H)
Tile Size: 32 x 32 pixels
Grid Dimensions: 936 tiles (columns) x 360 tiles (rows)
```

---

## 2. Zoom Levels & Lightmap Files

The engine manages zoom levels via the global variable `DAT_00a98464` (`0x00A98464`).  
Although the engine memory structure has slots for 5 zoom levels (`lightmap1.tbl` to `lightmap5.tbl`), in Darkest Hour (and specifically with the E3 map), **4 zoom levels are effectively active in-game (Levels 0 through 3)**; `lightmap5.tbl` is a legacy HoI2 asset.

| In-Game Zoom | Engine `DAT_00a98464` | File Name | Scale | Grid Size (E3) | Total Tiles | Index Size |
|---|---|---|---|---|---|---|
| **Max In (0)** | `0` | `lightmap1.tbl` | 1:1 | $936 \times 360$ | 336,960 | 1,347,840 bytes |
| **Step 1** | `1` | `lightmap2.tbl` | 1:2 | $468 \times 180$ | 84,240 | 336,960 bytes |
| **Step 2 (Mid)** | `2` | `lightmap3.tbl` | 1:4 | $234 \times 90$ | 21,060 | 84,240 bytes |
| **Max Out (3)** | `3` | `lightmap4.tbl` | 1:8 | $117 \times 45$ | 5,265 | 21,060 bytes |
| *(Unused)* | `4` | `lightmap5.tbl` | 1:16 | $58 \times 22$ | 1,276 | 5,104 bytes |

---

## 3. Binary Structure of `lightmapX.tbl`

Each `lightmapX.tbl` file is an independent binary archive containing:

```
+-------------------------------------------------------------+
| Index Table: uint32[num_tiles]                              |
| (Byte offsets from data start to each tile record)          |
+-------------------------------------------------------------+
| uint32: Total Data Block Byte Size                          |
+-------------------------------------------------------------+
| Tile Data Block:                                            |
|   Tile 0: [Header Words...] [Pixel / Palette Run Data...]   |
|   Tile 1: [Header Words...] [Pixel / Palette Run Data...]   |
|   ...                                                       |
|   Tile N: ...                                               |
+-------------------------------------------------------------+
```

### Tile Header Word Format
Each tile begins with a sequence of 16-bit little-endian words (`uint16`):
* **Province IDs**: Words $\le \text{MaxProvinces}$ (`[0x00877690]`, typically 8021 for E3). These define the provinces whose territory appears in this $32 \times 32$ tile.
* **Boundary Definitions**: Words $> \text{MaxProvinces}$ ($> 8021$). These define border pixels, rivers, and province outlines within the tile.

#### Boundary Word Bitmask Layout
```
 15    14   13              8   7                           0
+----+----+-------------------+-------------------------------+
|TERM| ?  | Province Reference|       Other entry bits        |
| 1b | 1b |      6 bits       |            8 bits             |
+----+----+-------------------+-------------------------------+
```
* **Bit 15 (`0x8000`)**: Loop Terminator bit. Set on the final word of the tile's header list.
* **Bit 14 (`0x4000`)**: Not independently decoded here; do not assume it is a boundary flag without further validation.
* **Bits 8–13 (`0x3F00`)**: 6-bit **Biased Province Index**:
  $$\text{encoded\_ref} = (\text{province\_index\_in\_tile} + 4) \ \& \ 0x3F$$
* **Bits 0–7 (`0x00FF`)**: Semantics remain unresolved. The tile decoder uses selected low bits (including `(entry >> 1) & 0x0F`) during province/boundary resolution; they should not yet be described as sub-pixel offsets or a standalone line-style code.

---

## 4. Tile Decoding Pipeline & The 60-Entry Limit

### Decoding Logic (`FUN_004dafb0` @ `0x004DAFB0`)
The engine reads the tile header into a flat global scratch buffer at `DAT_00aa4320` (`0x00AA4320`, base `0x00A98470`):

```c
// Decompiled from FUN_004dafb0:
do {
    DAT_00aa7324++;
    word = read_uint16();
    buffer[DAT_00aa7324] = ((word >> 8) & 0x7F) << 8 | (word & 0xFF);
} while ((word & 0x8000) == 0);
```

When evaluating boundary entries:
```c
if (entry_value > MaxProvinces) {
    int ref_index = (entry_value >> 8) & 0x3F;
    int eff_index = ref_index - 4;  // <-- Engine reverses bias
    int province_id = buffer[eff_index];
    
    // Bounds check bug in engine:
    if (province_id <= MaxProvinces) {  // JLE (signed comparison)
        // Look up province structure:
        Province* prov = ProvinceArrayBase + (province_id * 0x4B2);
        int val = prov->field_290;      // Offending instruction
    }
}
```

### The 60-Entry Overflow Crash Mechanics
Because the reference field in the binary format is strictly **6 bits** ($0 \dots 63$):
1. **Valid Range**: $0 \dots 59$ (since $59 + 4 = 63$).
2. **Overflow**: If a tile header has a province placed at index **$\ge 60$**:
   $$\text{encoded\_ref} = (60 + 4) \ \& \ 0x3F = 64 \ \& \ 0x3F = \mathbf{0}$$
3. **Negative Indexing**: During playback, the engine reverses the bias:
   $$\text{eff\_index} = 0 - 4 = \mathbf{-4}$$
4. **Buffer Underrun**: `buffer[-4]` accesses memory 16 bytes before `0x00A98470`, hitting the global pointer `DAT_00a98460` (the DirectDraw surface structure pointer, e.g. `0x9B909E00`).
5. **Signed Comparison Defect & LAA Intermittency**:
   ```assembly
   004DB0C3: cmp esi, edx   ; edx = 8021 (MaxProvinces)
   004DB0C5: jle 0x004db0c9 ; signed jump if <= 8021
   004DB0C7: xor esi, esi   ; clamp to province 0 (skipped if negative!)
   ```
6. **Access Violation**: The engine treats `0x9B909E00` as a valid province ID, computes an out-of-bounds pointer (`base + 0x9B909E00 * 0x4B2 = 0x7985DC04`), and crashes at `0x004DB0DF: mov edx, [ecx + 0x290]` (`c0000005`).

### 4.1 Why the Crash is Intermittent (The LAA High-Memory Variable)

The reason this crash does **not** reproduce on a clean scenario startup or in a standard 32-bit environment without Large Address Aware (LAA) is due to pointer sign interpretation:

1. **Standard 32-Bit / Fresh Startup State (No Crash)**:
   * By default (or early in a game session), all heap and surface allocations reside in low virtual memory ($0\text{x}00000000$ to $0\text{x}7FFFFFFF$, $< 2\text{ GB}$).
   * Pointers in low memory (e.g. `0x0A714D80` = $+175,197,568$) have bit 31 cleared and are **positive** signed 32-bit integers.
   * When `buffer[-4]` fetches `DAT_00a98460`, `ESI` is positive and vastly greater than 8021:
     $$\text{ESI} = 175,197,568 > 8021$$
   * The signed comparison `JLE` evaluates to **FALSE**.
   * The engine executes `004DB0C7: xor esi, esi`, clamping `ESI` to **Province 0**.
   * **Result**: The engine silently absorbs the map overflow and recovers without crashing!

2. **LAA Extended Play Session State (Fatal Crash)**:
   * When **Patch 7 (Large Address Aware)** is active on 64-bit Windows, the operating system allows user-mode allocations in the upper 2 GB range ($0\text{x}80000000$ to $0\text{xFFFFFFFF}$).
   * After prolonged gameplay (such as the 1941 state where the crash occurred), surface reallocations or heap fragmentation push `DAT_00a98460` into the high address space (e.g. `0x9B909E00`).
   * Any address $\ge 0\text{x}80000000$ has bit 31 set, making it a **negative** signed integer in two's complement:
     $$\text{0x9B909E00} = \mathbf{-1,685,021,184}$$
   * The engine compares:
     $$-1,685,021,184 \le 8021 \quad (\mathbf{TRUE})$$
   * `JLE` jumps directly to `004DB0C9`, **bypassing the `xor esi, esi` clamp**!
   * The negative address is multiplied by `0x4B2`, resulting in an invalid pointer and an immediate `c0000005` access violation.

This explains why the defect can lie dormant across countless normal test sessions and only strikes intermittently during deep, memory-heavy campaigns with LAA enabled.

---

## 5. Mod Audit (`Map_3` Status)

Automated inspection of all four active lightmap files in `map/Map_3/` reveals:
* `lightmap1.tbl` (Zoom 0): Max tile header words = 42 (0 bad tiles).
* `lightmap2.tbl` (Zoom 1): Max tile header words = 63, all provinces $< 60$ (0 bad tiles).
* `lightmap4.tbl` (Zoom 3): Max tile header words = 30 (0 bad tiles).
* **`lightmap3.tbl` (Zoom 2)**: **17 tiles exceed the 60-entry limit** due to high province density.

### Bad Tiles in `lightmap3.tbl`
| Tile ID | Grid ($T_x, T_y$) | Full Map Coordinates | Region | Word Count |
|---|---|---|---|---|
| 3874 | (130, 16) | $X=16640, Y=2048$ | Central / Eastern Europe | 76 |
| 4100 | (122, 17) | $X=15616, Y=2176$ | Northern Germany (Hamburg/Kiel/Lübeck) | 62 |
| 4567 | (121, 19) | $X=15488, Y=2432$ | Western / Central Europe | 77 |
| 4799 | (119, 20) | $X=15232, Y=2560$ | France / Rhineland | 68 |
| 4806 | (126, 20) | $X=16128, Y=2560$ | Bohemia / Silesia (Katowice/Ostrava/Brno) | 83 |
| 5507 | (125, 23) | $X=16000, Y=2944$ | Italy / Alps / Balkans | 70 |
| 5975 | (125, 25) | $X=16000, Y=3200$ | Balkans / Greece | 71 |
| 5976 | (126, 25) | $X=16128, Y=3200$ | Balkans / Greece | 68 |
| 5979 | (129, 25) | $X=16512, Y=3200$ | Aegean / Western Anatolia | 71 |
| 5993 | (143, 25) | $X=18304, Y=3200$ | Ukraine / Black Sea | 71 |
| 6227 | (143, 26) | $X=18304, Y=3328$ | Crimea / Sea of Azov | 74 |
| 6229 | (145, 26) | $X=18560, Y=3328$ | North Caucasus / Kuban | 68 |
| 6446 | (128, 27) | $X=16384, Y=3456$ | Eastern Mediterranean | 78 |
| 6447 | (129, 27) | $X=16512, Y=3456$ | Cyprus / Levant Coast | 64 |
| 6682 | (130, 28) | $X=16640, Y=3584$ | Palestine / Sinai | 72 |
| 7652 | (164, 32) | $X=20992, Y=4096$ | Kashmir / Punjab (Dharmsala/Jammu/Amritsar) | 63 |
| 7861 | (139, 33) | $X=17792, Y=4224$ | Egypt / Red Sea | 79 |

---

## 6. Remediation Strategies

1. **Asset-Level Clamping (Implemented & Verified)**:
   * **Status**: Implemented on `map/Map_3/lightmap3.tbl` (original backed up as `lightmap3.tbl.bak`).
   * **Action**: All 72 boundary entries across the 17 tiles that had wrapped indices ($0 \dots 3$, pointing before the buffer) were clamped to reference field value `4` (Province index 0 of the respective tile).
   * **Verification**: Re-scanned all 21,060 tiles in `lightmap3.tbl`; bad tile count reduced from **17 to 0**. The buffer underrun is fully eliminated at the asset level without requiring executable modifications.

2. **Binary Engine Fix (Implemented & Verified - Patch 9)**:
   * **Status**: Implemented on `Darkest Hour.exe` at `0x004DB0C5` (file offset `0x000DB0C5`).
   * **Opcode Patch**: Changed `7E 02` (`JLE 0x004DB0C9` - signed) to `76 02` (`JBE 0x004DB0C9` - unsigned).
   * **Result**: Any out-of-bounds pointer in high address space ($\ge 0\text{x}80000000$) is interpreted as unsigned $> 8021$, executing `xor esi, esi` and safely falling back to province 0 instead of crashing. Fully integrated into the automated patcher script.

---

## 7. Unit Counter Sprites & Mouse Hover Hit-Testing

Separate from tile rendering, the map window hit-tests unit counters on every mouse move or scroll.

### Call chain
* `FUN_00652570`: map hover/selection dispatch. It loops over every country slot in `DAT_0089CAD8` (`0x0089CAD8`-`0x0089D038`) and each country's unit list at `+0x4508`. For each unit it calls the counter sprite's vtable `+0x20` (sprite pointer at unit `+0x15A` / `+0x15E`).
* `0x004170C0`: unit counter sprite hit-test (sprite vtable `0x007E3738`, constructor `FUN_00416730`). It projects the unit's map position to the screen (`FUN_004d8ba0`), tests the screen bounding box, then samples the sprite surface for transparency.
* `FUN_004060b0`: surface pixel test (`8bpp`: byte != 0 means opaque; `16bpp`: compared to color key `DAT_0088CEE8`). It has **no bounds check** and calls `GetPixelAddress` (`FUN_00409090`: `base + x*[+0x0C] + y*[+0x18]`).

### Counter sprite fields (relative to sprite object)
| Offset | Meaning |
|---|---|
| `+0x0E` | base scale shift (0 for counters) |
| `+0x52` | current frame index in the counter strip |
| `+0x56` | frame width (32) |
| `+0x62` | surface pointer (surface `+0x04` width, `+0x08` height, `+0x18` pitch) |
| `+0x82` | scale bias vs. map zoom (`-1` for counters, so they stay full size at zoom 1) |
| `+0x86` / `+0x8A` | map X / Y position |

### Effective scale
$$\text{effective\_scale} = \max(0,\ [+0x82] + \text{zoom})$$
The counter draw path (`0x00416FED`) also adds `[+0x0E]` and caps at 4. The result is full-size counters (32 x 34) at zoom 0 and 1, half size at zoom 2, and quarter size at zoom 3.

### Vanilla defect (fixed by Patch 13)
The bounding box uses `effective_scale`, but the texture-coordinate conversion at `0x00417178` shifted by the raw global zoom (`[0x00A98464]`). At zoom 1 or higher, the lower half of a counter maps to rows past the 34-pixel surface, giving an out-of-bounds read and an intermittent AV at `0x00406100`. See [`patch13_unit_counter_hover_hit_test_scale_fix.md`](../plans/implemented/patch13_unit_counter_hover_hit_test_scale_fix.md).

## 8. Shade Stream, Colour Pipeline, Overlay Atlas & Topographic Editing

The subsections below replace the earlier investigation notes. The earlier notes correctly stated that the lightmap pixel grammar and render-colour pipeline were not yet documented; both have since been verified against the retail binary, live process memory, and the E3 map assets. Facts that are still unverified are marked as such.

### 8.1 Runtime map-mode state (verified in live memory)

The map-mode renderer reads these globals:

| Symbol | Meaning | Observed values |
|---|---|---|
| `DAT_00a98440` | current map mode | Diplomatic = 3, Political = 0, Terrain = 1, Weather = 2 |
| `DAT_00a98444` | map-mode filter mask | Diplomatic `0x5001`, Political `0x441ff`, Terrain `0x241ff`, Weather `0xa41ff` |
| `DAT_00a98448` | selected country index | changes when a country is selected |
| `DAT_00a98464` | current zoom level | 0 .. 3 |

The map-mode buttons under the minimap sit at window y = 779, with x = 23, 47, 72, 96, 121, 146, 170, 195, 219. Clicking them switched the live game to modes 1, 0, 2, 6, 9, 11, 14, 12, 3 respectively (mode 3 = Diplomatic at x = 219). These coordinates apply to the captured window layout only; re-check if window size changes.

These values were read from the live process (OpenProcess with `0x0410`, no debugger) and by clicking the mode buttons. The one-off live-memory helper scripts were not kept.

### 8.2 Lightmap format and codec (verified)

Each `map/Map_3/lightmapN.tbl` contains, in order:

```
uint32 offsets[num_tiles]        per-tile offset from data-block start
uint32 data_size                 byte length of the data block
data block                       concatenated tile records
(trailing bytes may follow; lightmap4.tbl has 108,374 bytes after the block)
```

Zoom mapping and grid sizes are listed in section 2. A single tile record is:

1. **Header words**: `uint16` little-endian words until a word with bit 15 (`0x8000`) set; the stored entry is `word & 0x7FFF`. Entries up to `MaxProvinces` (8021) are province IDs; values above that are boundary/pseudo entries. The header-entry limit of 60 rows per tile is documented in sections 3-6.
2. **Quadtree bitmap**: starts at the next byte, LSB-first. One bit per node: `0` = leaf, `1` = split. Splits recurse in order **BR, BL, TR, TL**. A split at size 2 emits four 1x1 leaves in that same order. Leaf tiles carry their last bit position; the stream starts at the next byte boundary (`br.pos + 1` if the bit counter is not zero).
3. **Leaf index stream**: each leaf stores an index into the tile header list, with a bit width chosen from the header entry count `N`:

   | `N` | bits per leaf |
   |---|---|
   | 1 | 0 |
   | 2 | 1 |
   | 3-4 | 2 |
   | 5-16 | 4 |
   | >= 17 | 8 |

   Values are packed LSB-first. Byte count is `ceil(L * width / 8)` for `L` leaves.
4. **Leaf shade stream**: 6 bits per leaf, 4 values packed into 3 bytes (`byte0 = v0 | ((v1 & 3) << 6)`, `byte1 = (v1 >> 2) | ((v2 & 15) << 4)`, `byte2 = (v2 >> 4) | (v3 << 2)`). The tail length is `ceil(L / 4) * 3`; unused padding slots keep their original bits. This is the last stream in the record.

Record size check: `header_bytes + ceil(L * index_width / 8) + ceil(L / 4) * 3 == tile record length`. The codec in `.agents/skills/dh-map-topo/scripts/lightmap_codec.py` decodes all four active lightmaps (336,960 + 84,240 + 21,060 + 5,265 tiles) and re-encodes every tile byte-identically (`scripts/validate_codec.py` passes with zero mismatches and zero invalid leaf indices).

The earlier shade-only editor (`encode_tile_with_shade`) copies the header, quadtree bits and index stream verbatim and rewrites only the shade tail; on the original `lightmap4.tbl` that kept the same offset table and size (3,973,231 bytes = 21,064-byte header + 3,843,793-byte data block + 108,374 trailing bytes). It is superseded for relief work by the adaptive quadtree writer in `.agents/skills/dh-map-topo/scripts/rebuild_lightmap.py`, which changes the offset table and data size (see 8.6 and 8.8).

### 8.3 Shade rendering and colour lookup (verified)

- The renderer (`FUN_004df7a0`) draws lightmap tiles, then samples the `tiles.bmp` overlay atlas (section 8.4). It does not draw river or border line primitives itself.
- Shade is evaluated per quadtree leaf from corner samples, interpolated bilinearly across the leaf (`FUN_004dc010`). A leaf stores its sample at its top-left corner, so a tile-local corner `(x, y)` maps to global pixel `(tx * 32 + x, ty * 32 + y)` at zoom 3. Higher shade values are darker.
- Tile-edge corners: the renderer (`FUN_004df7a0`) loads neighbouring tile records before calling the shade recursion, so edge interpolation continues across tile boundaries. An offline decoder that fills missing corners per tile with the last value in the same row/column (the old `preview.tile_shade_grid`) creates visible seams every 32 px. Use `.agents/skills/dh-map-topo/scripts/decode_global.py:decode_world_shade()` instead: it builds one global corner grid and fills gaps from the 4-neighbourhood. With it, tile-edge row/column difference drops to the normal level (about 1.7 vs 1.7 instead of 3.4 vs 1.6).
- Province record stride is `0x4B2`; base pointer `*(uint32*)0x00AB27B4`; `MaxProvinces` at `0x00877690` = 8021. Live reads identified these fields: `+0x13E` base shade, `+0x142` colour/ramp index, `+0x254` terrain index, `+0x46E` flag byte, `+0x3D8` owner pointer. Pseudo-province IDs 8021-8024 were read with ramp indexes `0x18` (border), `0x19` (border outline), `0x38`, `0x39`.
- `map/Map_3/colorscales.csv` parses into **32 physical ramps** in file order. The "dark brown" block contains two inline ramps, so the numeric ramp index is not always the visual block order. Parse result:

  `0 Black, 1 Green, 2 Orange, 3 light blue, 4 light grey, 5 light brown, 6 dark yellow, 7 yellow, 8 dark grey, 9 light yellow, 10 grey, 11 dark green, 12 blue, 13 light red, 14 white, 15 dark brown, 16 (unnamed), 17 light green, 18 light orange, 19 brown, 20 dark blue, 21 dark red, 22 dark orange, 23 water, 24 border, 25 border outline, 26-31 UserColor1-6.`

- Each ramp has up to four stops `(index, r, g, b)` with index 0..64. Each channel is transformed on load: `t = (v * 0.00234375 + 0.5) * v * 0.9`, clamped to 0..255. Stops are linearly interpolated into a 65-entry RGB table.
- The engine colour table at `0x00A44C34` holds 64 columns x 128 rows of `uint16` RGB565. Ramp colours live at rows 32..96 (`row = 32 + ramp_index`). The runtime lookup table at `0x00AA41CB` maps the shaded value with `clamp(k + 47, 4, 127)`; the colour-table row for a pixel is `clamp(shade - province_base + 47, 4, 127)`. Default province base shade is 15 (`FUN_004e89a0(0x0f)`), so neutral land uses `row = 32 + shade` and ramp position equals the 6-bit shade value.
- Diplomatic map mode with a neutral country observed: sea/ocean pixels use colour ramp 23 ("water"), neutral owned land uses ramp 2 ("Orange") with base shade 15. A selected country is drawn with its own ramp, which is why the same shade field looks beige for neutrals and green for a selected country (for example the USSR in Diplomatic mode).
- Weather mode showed the same beige land at zoom 0 on 1 Jan 1936, but grey land at zoom 3 on the same date; the exact weather-mode colour-state rules were not traced.

### 8.4 Overlay atlas: `tiles.bmp` and `index.tbl` (verified)

- `tiles.bmp` is an 8192 x 1888, 8-bit indexed (`P`) BMP. Both dimensions are divisible by 32, giving a **256 x 59** grid of 32 x 32 cells. The stored palette is not the final in-game colour.
- Only six pixel values occur: index 0 (about 12.8M pixels), 17 (641), 55 (4,681), 100 (about 250k), 141 (about 617k), 188 (about 1.77M). Zero pixels are skipped by the draw path; nonzero values are used as lookup indices for render colours.
- `index.tbl` holds 336,960 `uint32` values = 936 x 360, one per full-resolution map tile (0x149100 bytes). Exactly 14,920 entries are nonzero. The table is **column-major**: `idx[tx * 360 + ty]`. A value `v` selects atlas cell `(cx = v % 256, cy = v // 256)`.
- Rebuilding the world from this column-major mapping shows the overlay is the **global river network only**. It contains no province borders. Earlier row-major attempts produced meaningless dashes.
- Remaining uncertainty: in offline previews the overlay cells appear as dotted/dashed strokes, while the live game draws continuous river lines. Either the atlas cell placement/sampling differs subtly from the preview, or the engine also blends/connects these marks in a way not yet traced. Border line rendering was not found in `FUN_004df7a0`; it is probably derived from province changes in the tile index stream / pseudo-province entries, but that path is not yet traced.

### 8.5 Georeferencing sources and E3 map geometry (updated)

- `map/Map_3/Province.csv` (UTF-8 with BOM, `;` separated) has `City XPos` and `City YPos` in full-resolution map pixels (map 29,952 x 11,520), plus `City`, `Terrain`, and other fields. Comparing several capitals with the decoded zoom-3 province mask shows these coordinates match province centroids (for example London city (14795, 2327) vs mask centroid (14811, 2335)).
- `map/Map_3/distances.csv` (Latin-1) has per-province `Latitude;Longitude` in its first two columns and a `PROVn` ID in column 3; 8,020 rows have usable coordinates. These are real-world coordinates of the city (for example PROV19 London: 51.50015278, -0.12623611).
- The E3 map layout is **not a single standard world projection**. Global land-mask fit tests against an equirectangular reference gave only about 81% agreement for equirectangular, Mercator and Miller projections, versus about 97% for a free smooth warp. Do not stretch a standard Mercator map linearly to fit the E3 map.
- **Seam and axis convention**: the E3 map seam is near longitude -173 deg (not -180 deg); longitudes run roughly -173 to +187 deg. Control points near the right map edge can have raw longitudes -174 to -179 deg and must be unwrapped by +360 deg.
- **Bad control rows**: some `distances.csv` rows (mostly sea zones) have wrong coordinates and polluted earlier warps. Examples: PROV2233 "West Aleutian Basin" (lat -7.04, lon 174.30) at x=28008, y=1630; PROV2492 "Central Black Sea" at x=16357, y=1095 (near Finland); PROV2239 "East New Hebrides" at x=28930, y=534. Filter controls against a smooth prior warp (sigma 900 full-res px) and drop rows with residual > 8 deg: 123 of 7,533 controls are removed (7,410 kept).
- **Control warp** (`.agents/skills/dh-map-topo/scripts/warp_e3.py`): unwrap longitudes (seam -173 deg), clean outliers, then fit a smooth warp at node spacing 384 full-res px with sigma 300 full-res px (79 x 31 nodes). This reaches 97.23% land-mask agreement at zoom 3 (up from about 96.4% with the old LOESS warp).
- **Coastline refinement** (`.agents/skills/dh-map-topo/scripts/coast_refine.py`): compare game land (plus inland water) with the reference land mask; match game coast points to the nearest reference coast point; estimate robust block-median displacement fields (blocks 96/64/48 px, max shift 10 px per iteration, 3 iterations); smooth and add to the warp. Final agreement is **97.71%** (game land plus inland water vs reference land). Regional agreement after refinement: Iceland 84.3%, Greenland 83.1%, Scandinavia 95.4%, Britain 89.3%, Japan 95.5%. Remaining mismatches are mostly thin coastal generalization, lakes, and a few small islands.
- **Elevation reference (current)**: NOAA ETOPO1 ice-surface grid (`etopo1_ice_g_i2.bin`, 21,601 x 10,801 int16, 1 arcmin, row 0 = +90 N, lon -180..180) in `.agents/skills/dh-map-topo/data/ref/`. The renderer (`scripts/build_targets_v2.py`) samples the native 1-arcmin grid directly for all relief zooms. The 5x-stride cache `etopo_4320.npy` remains for `coast_refine.py`; the older 2-arcmin cache was removed. Source size check: `lightmap2.tbl` (zoom 1) is 14,976 x 5,760 pixels; a 1-arcmin global grid (60 px/deg) is 1.4-1.9x oversampled for that zoom. Zoom 0 (`lightmap1.tbl`, 29,952 x 11,520, about 83 x 64 px/deg) is finer than 1-arcmin ETOPO1, so the v7 zoom-0 relief uses native ETOPO 2022 15-arcsecond ice surface (`data/ref/etopo2022_15s.bin`, 240 samples/deg), downloaded with `scripts/fetch_etopo2022.py`.
- **Legacy reference**: Natural Earth `HYP_HR_SR_W` (21,600 x 10,800) was used by the older zooms for an aridity/warmth mask (`R - B` at 4,320 x 2,160, `hyp_4320.npy`). The current relief base uses the original lightmap low-pass instead, so Natural Earth is no longer needed for relief or aridity.

### 8.6 Topographic relief editing workflow and tools (updated)

Tools and working data now live in the `dh-map-topo` skill at `.agents/skills/dh-map-topo/`. Scripts are in `scripts/`, large working data in `data/` (gitignored; see `data/README.md`), and the runbook in `SKILL.md`. Run commands from the repository root with `.venv/Scripts/python.exe`; the scripts resolve the repository root and data folder themselves. The old `tools/map_topo/` folder was removed.

| File | Purpose |
|---|---|
| `scripts/_paths.py` | Shared repository/data path resolution (`ROOT`, `OUT`/`DATA`, `REF`, `BACKUP`, `VARIANTS`) |
| `scripts/lightmap_codec.py` | Quadtree/index/shade decoder and encoder for all four lightmaps |
| `scripts/validate_codec.py` | Whole-file record-length validation (all zooms, byte-exact roundtrip) |
| `scripts/preview.py` | Parses `colorscales.csv` into ramps, loads `Province.csv` terrain, renders Diplomatic-mode look (ramp 2 land, ramp 23 sea) or shade/terrain views |
| `scripts/decode_global.py` | Neighbour-aware whole-map decoder (`decode_world_shade`) matching the engine's cross-tile corner handling |
| `scripts/rebuild_lightmap.py` | Rebuilds lightmap quadtree, index stream, offsets and data-block size for a new shade target while keeping preserved leaves unchanged |
| `scripts/build_targets_v2.py` | Builds native 1-arcmin ETOPO1 relief targets for zoom 3/2/1 with old low-frequency base (desert glow); optional warp paths and output suffix. Uses one-sided coastal gradients and mirrored coastal elevation to fill game-land/ETOPO-sea mismatch bands with relief texture |
| `scripts/write_rebuilt_v2.py` | Writes rebuilt-quadtree `lightmap4/3/2_etopo_<suffix>.tbl` with sea, borders, coast ink and names preserved |
| `scripts/warp_e3.py` | Clean control-point warp: lon unwrap (seam -173 deg), outlier filter, smooth warp grid, sampling helpers |
| `scripts/coast_refine.py` | Coastline-aware refinement of the warp; saves `data/ref/warp_lon_z3.npy`, `warp_lat_z3.npy` |
| `scripts/make_warp_v3.py` | Builds `data/ref/warp_lon_z3_v3.npy` / `warp_lat_z3_v3.npy` / `warp_blend_v3.npy`: blends a smoothed warp (3-pass box, radius 64 px) only over northern Eurasia, Greenland and Iceland |
| `scripts/make_warp_v5.py` | Builds the v6 coast-alignment correction on top of v3 (`data/ref/warp_lon_z3_v6.npy` / `warp_lat_z3_v6.npy`): 64-px block land/sea mask matching (two passes, search 12/8 px), normalized smoothing of the correction grid, 8-px total-shift cap and 40-px border fade; applied only inside the v3 blend mask (zero change outside) |
| `scripts/validate_v3.py` | Validates rebuilt lightmaps (format, indices, record lengths, trailing bytes), compares tile bytes with the v2 baseline, and renders decoded previews (accepts target suffix argument) |
| `scripts/etopo_cache.py` | Reads ETOPO1 binary and saves the 5x downsampled cache |
| `scripts/build_etopo_relief.py` | Provides `sample_etopo` (native ETOPO1 bilinear sampling); its legacy relief experiment main is not used by the current pipeline |
| `scripts/ref_relief.py`, `scripts/register_ref.py` | Shared map geometry helpers; `register_ref.py` exports `box_blur`, `game_land_mask` (legacy Natural Earth paths remain unused) |
| `scripts/diag_align.py` | Renders land/sea mismatch overlays and agreement numbers for warp v2/v3/v6 in Greenland, Okhotsk, Baffin and Iceland |
| `scripts/prepare_data.py` | Rebuilds missing working caches (`etopo_4320`, decoded original shade, province grids, `z3_cache.npz`) from `data/backup` originals |
| `data/z3_cache.npz` | Cached zoom-3 `shade` (1440 x 3744 float) and `prov` (int32) arrays decoded from `lightmap4.tbl` |
| `data/ref/` | ETOPO1 source and caches, warps, targets, province/shade caches |
| `data/backup/` | Original, v2 and v3 lightmaps (`lightmap{2,3,4}_{orig,v2,v3}.tbl`) |
| `data/variants/` | Rebuilt lightmap outputs (`lightmap{2,3,4}_etopo_<suffix>.tbl`) |
| `references/lightmap_engine_and_pitfalls.md` | Concise skill reference for format, preservation rules and rebuild pitfalls |

Verified zoom-3 shade statistics by province terrain class: Plains 23.44 (std 5.75), Forest 27.93 (3.99), Mountain 23.83 (5.25), Desert 16.03 (2.58), Marsh 28.74 (3.93), Hills 23.48 (5.25), Jungle 27.94 (3.91), Urban 25.27 (5.39), Ocean 24.38 (5.36). Higher shade is darker; Desert is the brightest class (the visible Central Asia "glow" in Diplomatic mode), and Forest/Jungle/Marsh are darkened by terrain styling.

The earlier terrain-class de-biasing approach looked artificial because province-level terrain flags create blocky patches, and the old Natural Earth height-shading pipeline is superseded. Both are replaced by the ETOPO1 pipeline below; their experimental scripts and variants were removed when the work moved into the `dh-map-topo` skill.

ETOPO1 relief pipeline (`scripts/`: `warp_e3.py` -> `coast_refine.py` -> `make_warp_v3.py` -> `make_warp_v5.py` -> `build_targets_v2.py` -> `write_rebuilt_v2.py` -> `validate_v3.py`):

1. Sample the native 1-arcmin ETOPO1 grid at each relief zoom's pixel centres: zoom 3 uses `data/ref/warp_lon_z3.npy`/`warp_lat_z3.npy` (or a newer suffix such as `v6`); zoom 2 and zoom 1 bilinearly upsample the zoom-3 warp by 2x/4x. Processing is banded to keep memory low. Reference land is `E > 0`; sea leaves are preserved separately. The earlier pipeline had downsampled ETOPO to 2 arcmin in a cache and upsampled lower-zoom targets; both sources of blur are gone.
2. Compute hillshade in each band from the elevation grid using local metric pixel spacing from warp derivatives and masked land-only differences (central differences inside land, one-sided differences at coasts). Light is northwest (azimuth 315 deg). Settings: zoom 3 `ve=48, alt=40`; zoom 2 `ve=32, alt=42`; zoom 1 `ve=20, alt=45`. Normalised so flat terrain = 1.0: `shade = base + k_rel * (1 - clip(hs, -0.1, 1.8)) - k_elev * clip(E / 3500, 0, 1.3)` with `k_rel=20/16/11`, `k_elev=1.5/1.5/0.6` for zooms 3/2/1. The land mean is shifted back to the base mean so brightness stays consistent.
3. Low-frequency base restores the original regional brightness and desert glow without re-introducing old high-frequency dirt: zoom 3 uses a masked low-pass of the original decoded shade (radius 20 zoom-3 px), zoom 2 radius 10 px; zoom 1 uses constant 5.5 because the original zoom-1 land background was flat. This brings back the Sahara/Arabia/Central Asia/Australia glow and gives old-looking broad terrain tint under crisp ETOPO relief.
4. Targets are saved as `data/ref/target_<suffix>_z{3,2,1}.npy`. Coastal gradients use one-sided differences against the current pixel (not sea treated as elevation 0), removing a false cliff rim along every coast. Mismatch bands (game land where ETOPO1 is water) are filled by mirroring the nearest ETOPO land elevation across the shoreline (reflection, up to 36 steps), with nearest-valid shade detail as fallback; this keeps relief texture continuous up to the game coast. Shade values are clipped to 0..63.
5. Rebuild each tile quadtree with `scripts/rebuild_lightmap.py`: preserved original leaves keep geometry, index and shade; other land leaves are adaptively split on target range (`tol=1` zoom 3/2, `tol=2` zoom 1). Preserved leaves: pseudo-province entries (`>8021`, borders/names), sea leaves (`Ocean`/`River` terrain), zoom-2 coast ink (land within 2 px of sea with original shade >= 35), zoom-1 ink (`shade >= 10`, preserving province names and coastline outlines). This removes the blocky wedge artifacts that the fixed old quadtree caused in Greenland, Iceland and northern Russia (large old leaves sampled new relief only at corners), and keeps water relief exact because sea leaf corner samples are not re-quantized from the smooth decoded array.
6. `scripts/write_rebuilt_v2.py` rebuilds the offset table and data-block size; trailing bytes are preserved (zoom 3: 108,374; zoom 2: 757,920; zoom 1: none). The engine lightmap loader (`FUN_004d8f50`) allocates the data buffer from the file's `data_size` field and reads that many bytes, so changed data-block size is supported (verified in Ghidra).
7. Installed v2 files (user-verified in-game except northern latitudes): zoom-3 4,723,633 bytes, zoom-2 16,753,115 bytes, zoom-1 36,726,331 bytes; all tiles decode with zero invalid indices and no record-length errors. Decoded sea difference vs original: zoom 3 mean 0.040 (1.2% pixels > 0.5, confined to land-adjacent corner interpolation), zoom 2 mean 0.009 (0.29%), zoom 1 0.000. Decoded previews use `scripts/decode_global.py`; earlier tile-local previews show false 32-px seams.
8. **v3 northern warp fix**: the v2 warp had strong folds/shear in northern Siberia, Greenland and Iceland (sparse or conflicting city controls, amplified by coastline refinement). That produced swirled/streaked relief in those regions. `scripts/make_warp_v3.py` smooths the zoom-3 warp (3-pass box blur, radius 64 px) and blends it in only over northern Eurasia (lon >= ~32 deg E, lat >= ~60 deg N, dropping to ~48 deg N from lon ~148 deg E to cover Kamchatka/Magadan) and Greenland/Iceland (lon ~-62..-8 deg, lat >= ~57 deg, with transition). Canada, Alaska, Scandinavia and western Europe keep the v2 warp exactly. Coast agreement in the affected regions improves slightly (for example NE Siberia 95.6% -> 96.2%, Iceland 93.3% -> 93.8%). Rebuilt targets are `data/ref/target_v3_z{3,2,1}.npy`; rebuilt lightmaps are `data/variants/lightmap{4,3,2}_etopo_v3.tbl`.
9. Installed v3 files (superseded by v6): `map/Map_3/lightmap4.tbl` = 4,725,712 bytes (zoom 3, sha256 `1f69a3f06bbf40039c16c6635304fde0ff6f3f5e28ad57b35855b83471be0718`), `lightmap3.tbl` = 16,763,887 bytes (zoom 2, sha256 `90edd303c333d902c4d595d57b640ef85da60500e53e79e5737e2ceba4315233`), `lightmap2.tbl` = 36,765,212 bytes (zoom 1, sha256 `ad3f41dc8f46631fcfe351a65f6b166c0e21d4da19c99dbec2650abfc5c84652`); `lightmap1.tbl` (zoom 0) is untouched. All tiles decode with zero invalid indices and no record-length errors; trailing bytes are preserved (zoom 3: 108,374; zoom 2: 757,920). Tile-by-tile comparison with v2: all differing tiles are inside or adjacent to the northern-areas blend mask; zero differing tiles far outside. Sea and pseudo-leaf preservation matches v2 (zoom 3 sea diff mean 0.041, pseudo diff 0; zoom 2 sea 0.009, pseudo 2.125; zoom 1 sea 0, pseudo 0.009). Previous v2 files are backed up as `data/backup/lightmap{2,3,4}_v2.tbl`.
10. **v6 coast alignment and coastal fill fix**: v3 removed the warp folds but left coast misalignment and flat/olive mismatch bands along Greenland, Okhotsk/Kamchatka, Tatar/Sakhalin and Baffin coasts. `scripts/make_warp_v5.py` adds a smooth local coast-matching correction on top of v3 inside the same blend mask only (land/sea mask agreement: Okhotsk 95.24% -> 96.48%, Greenland 95.69% -> 96.06%, Iceland 95.23% -> 95.70%, Tatar 93.24% -> 95.53%; 0 pixels changed outside the mask). The target builder uses one-sided coastal gradients and mirrors coastal elevation into mismatch bands (valid land fraction zoom 3 96.78% -> 98.86%). Rebuilt targets are `data/ref/target_v6_z{3,2,1}.npy`; rebuilt lightmaps are `data/variants/lightmap{4,3,2}_etopo_v6.tbl`.
11. Installed v6 files (final; confirmed in-game by the user): `map/Map_3/lightmap4.tbl` = 4,729,504 bytes (zoom 3, sha256 `c18d214b2406f85e71ae39dd013e695cf2f22dcf44de3640963b9b56f9ee4b70`), `lightmap3.tbl` = 16,786,464 bytes (zoom 2, sha256 `de01a81043e4bfeb9a0e1b4c6d0d5ea179777ba3706475ec103dcd726f8f0a79`), `lightmap2.tbl` = 36,826,481 bytes (zoom 1, sha256 `d9e331bbd8a64d0f044f09d320b9c8ea6f599c7861116b63a058c57f2b5333f7`); `lightmap1.tbl` (zoom 0) is untouched. All tiles decode with zero invalid indices and no record-length errors; trailing bytes are preserved (zoom 3: 108,374; zoom 2: 757,920). Sea/pseudo preservation matches v2 (zoom 3 sea diff mean 0.042, pseudo diff 0; zoom 2 sea 0.009, pseudo 2.120; zoom 1 sea 0.000, pseudo 0.009). Differences outside the warp blend mask are confined to coastal strips (gradient/fill fix); interior terrain is unchanged except +/-1 rounding from mean re-centering (zoom-3 far-interior mean diff 0.008). Previous v3 files are backed up as `data/backup/lightmap{2,3,4}_v3.tbl`.
12. Superseded earlier variants were removed; v6 outputs are `data/variants/lightmap{2,3,4}_etopo_v6.tbl`, with `orig`, `v2` and `v3` backups under `data/backup/`.
13. **v7 zoom-0 relief + intermediate zoom-1 experiment** (installed; not yet checked in-game): zoom 0 (`lightmap1.tbl`) now has relief using the former zoom-1 style (`ve=20, alt=45, k_rel=11, k_elev=0.6`, constant base 5.5) sampled per zoom-0 pixel (zoom-3 warp upsampled 8x) from the native ETOPO 2022 15-arcsecond ice surface (`data/ref/etopo2022_15s.bin`, 288 tiles fetched by `scripts/fetch_etopo2022.py`; 15s grid is about 2.4-2.9x oversampled for zoom 0). Zoom 1 (`lightmap2.tbl`) now uses the mean of the old zoom-1 and zoom-2 parameters (`ve=26, alt=43.5, k_rel=13.5, k_elev=1.05`) on ETOPO1, giving a smoother relief progression: land shade std zoom 0 = 3.69, zoom 1 = 4.49 (was 3.27), zoom 2 = 6.89, zoom 3 = 9.09. Zoom-0 writer uses `tol=1` and preserves every original leaf with shade > 0 (original zoom-0 land background is exactly 0, so borders, names and antialias ink survive). Zoom-0 high-pass (radius-2) detail is about 1.5x the upsampled old zoom-1 target (Alps crop 3.09 vs 2.03). Installed: `map/Map_3/lightmap1.tbl` = 87,903,591 bytes (81,007,470 leaves, sha256 `3dc6e5402684ee3acadd1a11671d0db2b19b3518ab819523aa5610198bd97312`), `lightmap2.tbl` = 39,178,791 bytes (34,110,741 leaves, sha256 `957ed7c5321d6b1740fd2840a4f8238b2008a5e19c76813bebaa2a0f2a00e997`); `lightmap3.tbl` (16,786,464 bytes, sha256 `de01a81043e4bfeb9a0e1b4c6d0d5ea179777ba3706475ec103dcd726f8f0a79`) and `lightmap4.tbl` (4,729,504 bytes, sha256 `c18d214b2406f85e71ae39dd013e695cf2f22dcf44de3640963b9b56f9ee4b70`) remain the v6 files. `scripts/validate_v7.py` and `validate_codec.py` pass: zero record-length errors, zero invalid leaf indices, trailing bytes preserved, zero missing preserved leaves (zoom 0: 33,140,335 preserved; zoom 1: 20,961,731). New helper scripts: `fetch_etopo2022.py`, `validate_v7.py`, `preview_variant.py`; `prepare_data.py` now also builds `prov_orig_z0.npy`. Targets: `data/ref/target_v7_z{0,1}.npy`; outputs: `data/variants/lightmap{1,2}_etopo_v7.tbl`. Backups include `lightmap1_orig.tbl` and `lightmap{2,3,4}_v6.tbl` under `data/backup/`.

Preview caveats: offline previews render the Diplomatic-mode neutral look (Orange land / water ramps). Selected-country tinting and the live river overlay are not previewed. Original water shade is preserved, including its small bright sea dashes. Use previews to judge relief, and the live game for final acceptance.

### 8.7 Validation and safety

- Never overwrite an original asset without a backup. Originals of `lightmap2.tbl`, `lightmap3.tbl`, and `lightmap4.tbl` are saved in `.agents/skills/dh-map-topo/data/backup/` as `lightmap{2,3,4}_orig.tbl`; the original files also exist in git history. Previous v2 and v3 installs are saved there as `lightmap{2,3,4}_v2.tbl` and `lightmap{2,3,4}_v3.tbl`. The installed `*_etopo_v6` files were format-validated off-line, the loader's dynamic allocation was verified in Ghidra, and v6 was confirmed in-game by the user.
- The earlier fixed-quadtree shade-only writer required unchanged offset table and data-block size. The rebuilt-quadtree writer (`scripts/rebuild_lightmap.py` / `scripts/write_rebuilt_v2.py`) intentionally updates both and preserves any trailing bytes.
- The game loads these assets at scenario load; the running process must reload the scenario (or restart) to pick up a changed lightmap.
- Keep scenario/event/localization files in Latin-1 (`cp1252`); the map tools read `Province.csv` (UTF-8 BOM) and `distances.csv` (Latin-1).
- Large working data lives in `.agents/skills/dh-map-topo/data/`, which is gitignored. `scripts/prepare_data.py` rebuilds missing caches from `data/backup` originals and the ETOPO1 binary.

### 8.8 Additional lightmap engine and rebuild findings (v2-v6 work)

- The loader file layout assumptions were verified: the offset table (`uint32` per tile) starts with 0; the last record ends exactly at `data_size`; the data-block size is read from the file at `4*n` and controls allocation (`FUN_004d8f50`). Trailing bytes after the data block are not read by this path and are preserved verbatim. Rebuilt files can therefore change both tile offsets and total data-block size.
- Leaf geometry and shade are independent of header/index data: preserved leaves reuse the original header entry index, geometry and shade; rebuilt land leaves keep the original leaf's header index and re-quantise shade to 6 bits. At size 2 the format forces four 1x1 leaves with no extra split bits; `rebuild_lightmap.py` mirrors this, including BR/BL/TR/TL order.
- Rebuilt leaf counts and data sizes (v6): zoom 3 4,065,327 leaves, data block 4,600,066 bytes (v2 4,594,195); zoom 2 12,760,806 leaves, data block 15,944,300 bytes (v2 15,910,951); zoom 1 32,044,962 leaves, data block 36,489,517 bytes (v2 36,389,367).
- Sea preservation is per leaf, not per decoded pixel: the writer keeps sea leaves and their corner shade. Decoded sea differences come only from land-adjacent corner interpolation (zoom 3 about 1.2% of sea pixels > 0.5 shade, zoom 2 0.29%, zoom 1 0). Sea bathymetry and its small bright island dashes remain original.
- Pseudo-province leaves (`>8021`) preserve borders, names and coastline ink exactly (pseudo diff 0 at zoom 3 in v6). Zoom-2 coast-ink and zoom-1 ink preservation use original shade thresholds (35 and 10); they are why province names and outlines survive the relief rebuild at lower zooms.
- Offline previews must use the decoded original sea shade with water ramp 23, because the new target array stores placeholder values for sea pixels. Whole-map previews must use the neighbour-aware decoder (`scripts/decode_global.py`); tile-local previews show false seams every 32 px. `decode_world_shade` fixed tile-edge row/column difference to normal levels (about 1.7 vs 1.7, previously 3.4 vs 1.6).
- The terrain-class approach and fixed-quadtree writer are superseded: the old fixed quadtree split large land leaves only at corners, producing blocky wedges in Greenland, Iceland and northern Russia. Adaptive splitting on target range plus the rebuilt offset table fixed this.
- Relief shading findings: coastal hillshade gradients must be one-sided at land/sea borders (treating sea as elevation 0 creates a false dark cliff rim around every coast); mirroring elevation across the ETOPO shoreline fills game-land/ETOPO-sea bands with continuous relief instead of flat colour. Valid land fraction at zoom 3 rose from 0.9678 to 0.9886 after this fill.
- The v6 coast-matching warp uses normalized smoothing of the correction grid, an 8 px total-shift cap and a 40 px fade at map borders; without the fade, sampling outside the map clamps at row 0 and produces vertical barcode stripes. Fold count stayed slightly below v3 while regional land/sea agreement improved (Okhotsk 95.24% -> 96.48%, Greenland 95.69% -> 96.06%, Iceland 95.23% -> 95.70%, Tatar 93.24% -> 95.53%; Baffin warp unchanged).

### 8.9 Open questions

1. Exact border-line drawing path (tile index boundaries vs pseudo-provinces vs another overlay layer).
2. Why the `tiles.bmp` river overlay previews as dotted strokes while the game draws continuous lines.
3. Weather-mode shade/colour rules at higher zooms.
4. Residual coast mismatches after v6 are limited to generalized coast shapes and small islands; no major alignment failures were reported after the in-game v6 check.
5. The v6 correction keeps v3 smoothness and adds up to 8 px local coast alignment inside the blend mask; if future edits change the mask or shift cap, re-check the blend-boundary seam and the 40-px border fade in-game.
6. Zoom-0 `lightmap1.tbl` originally had no relief. The v7 experiment adds zoom-0 relief from the 15-arcsecond ETOPO 2022 source (1-arcmin ETOPO1 is slightly below the 1:1 zoom-0 pixel resolution); in-game appearance is not yet reviewed, and the original zoom-0 file is backed up as `data/backup/lightmap1_orig.tbl`.
7. River alignment is deliberately deferred: the drawn river network is tied to province boundaries, so changing river positions would require changing province geometry.
