# Lightmap engine notes and pitfalls

Detailed reference for the `dh-map-topo` skill. The full architecture is in
`docs/engine/map_and_lightmap_engine.md` section 8.

## Binary format

`map/Map_3/lightmapN.tbl`:
- `uint32 offsets[num_tiles]` (offset from data block start)
- `uint32 data_size`
- concatenated tile records
- optional trailing bytes (zoom 3 has 108,374; zoom 2 has 757,920; zoom 1 none)

Tile record:
1. Header `uint16` words until bit 15 set; stored value = `word & 0x7FFF`.
   Values <= 8021 are province IDs; larger values are border/name/pseudo entries.
2. Quadtree bitmap (LSB-first, 0 leaf / 1 split; split order BR, BL, TR, TL).
3. Leaf index stream (into header entries; width 0/1/2/4/8 bits from entry count).
4. Leaf shade stream: 6 bits per leaf, four values packed into 3 bytes, last in record.

The engine loader reads `data_size` and allocates the data block from it, so a
rebuilt file may change its data-block size. Keep the offset table valid and
preserve trailing bytes.

## Preserved leaves and colours

- Sea leaves (`Province.csv` terrain `Ocean` or `River`) keep original shade
  and geometry. Their decoded difference is only the cross-leaf corner
  interpolation next to land, not changed bathymetry.
- Pseudo-province leaves (`id > 8021`) keep borders, coastline ink and names.
- Zoom 2 preserves land leaves within 2 px of sea with original shade >= 35
  (coast ink); zoom 1 preserves land leaves with original shade >= 10 (names
  and outlines).
- Land shade is 0..63 (higher = darker). Diplomatic neutral land uses ramp 2
  (orange), sea ramp 23 (water), pseudo ramp 25 (border outline). Sea previews
  must use original decoded sea shade.

## Rebuild behaviour

- Old fixed-quadtree writer produced blocky wedges where old large leaves
  sampled new relief only at corners. The adaptive writer splits land leaves
  while target range exceeds `tol` (zoom 3/2: 1, zoom 1: 2) and emits 1x1 leaves
  at size 2.
- Shade-only cast can truncate leaf corners; rebuild must re-encode the full
  quadtree and index stream as `rebuild_lightmap.py` does.
- Whole-map decoding must handle tile-edge corners globally
  (`decode_global.py`); per-tile fallback creates visible 32 px seams.
- Always validate: zero record-length errors, zero invalid leaf indices,
  trailing bytes preserved, sea/pseudo stats unchanged, and inspect previews.
- `lightmap1.tbl` is zoom 0. Since the v7 experiment it has relief from the ETOPO 2022 15-arcsecond source (the former zoom-1 parameters); original zoom-0 ink leaves (shade > 0) are preserved and the writer uses `tol=1`. The original file is backed up as `lightmap1_orig.tbl`.

## Warp and relief pitfalls

- The E3 map is north-up but not a standard projection; control-point warp uses
  `Province.csv` city X/Y and `distances.csv` lon/lat. Longitudes need unwrap
  at the -173 deg seam.
- Sharp folds in the warp produce swirled/streaked relief. Smooth the warp in
  sparse-control regions (v3) and apply local corrections only inside a blend
  mask (v6).
- Coast-mask correction should be smoothed and capped (v6: 8 px cap) and faded
  to zero over 40 px at map borders; otherwise sampling outside row 0 clamps
  and creates vertical barcode stripes.
- Coastal hillshade gradients must use one-sided differences against the
  current pixel, not zero-filled sea neighbours.
- Game-land / ETOPO-sea mismatch bands look flat and olive if diffusion-filled
  with shade; mirror the nearest ETOPO land elevation across the ETOPO coast
  first (up to 36 steps), then fill any remaining pixels with local relief
  detail.
- Keep old low-frequency decoded shade as the base (masked low-pass radius 20
  at zoom 3, 10 at zoom 2, constant 5.5 at zoom 1) so the desert glow and
  regional brightness match the original map.
- Target rebuilds take about 10 s (z3), 50 s (z2), 4 min (z1). Writer takes
  about 5 s / 15 s / 40 s. Full validation is dominated by z1 decoding.
