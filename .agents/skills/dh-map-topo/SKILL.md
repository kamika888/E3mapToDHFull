---
name: dh-map-topo
description: >-
  Workflow and scripts for Darkest Hour E3 map lightmaps and terrain relief:
  decode/encode lightmap*.tbl quadtrees, build ETOPO1 relief targets, update
  coast alignment warps, validate, back up and install map/Map_3 lightmaps.
  Use whenever changing map topography, relief, warps or lightmap files.
---

# Darkest Hour Map Topography & Lightmaps

Self-contained toolkit for rebuilding the E3 map relief lightmaps
(`lightmap4.tbl` zoom 3 bold, `lightmap3.tbl` zoom 2 medium, `lightmap2.tbl`
zoom 1 soft, and (since v7) `lightmap1.tbl` zoom 0).

- Scripts: [scripts/](./scripts/)
- Local working data: [data/](./data/) (large binaries; ignored by git, see
  [data/README.md](./data/README.md))
- Engine and rebuild notes: [references/lightmap_engine_and_pitfalls.md](./references/lightmap_engine_and_pitfalls.md)

Run commands from the repository root with `.venv/Scripts/python.exe` (numpy
and Pillow required). Scripts resolve the repo root and data folder themselves.

## Current installed state

- Installed (v7 experiment): `map/Map_3/lightmap1.tbl` = 87,903,591 bytes
  (zoom 0, ETOPO 2022 15s relief, sha256
  `3dc6e5402684ee3acadd1a11671d0db2b19b3518ab819523aa5610198bd97312`),
  `lightmap2.tbl` = 39,178,791 bytes (zoom 1, intermediate relief, sha256
  `957ed7c5321d6b1740fd2840a4f8238b2008a5e19c76813bebaa2a0f2a00e997`);
  `lightmap3.tbl` = 16,786,464 bytes and `lightmap4.tbl` = 4,729,504 bytes are
  unchanged v6 files (see below).
- Previous v6 files: `lightmap4.tbl` = 4,729,504 bytes,
  `lightmap3.tbl` = 16,786,464 bytes, `lightmap2.tbl` = 36,826,481 bytes;
  `lightmap1.tbl` (original, no relief) was 45,947,670 bytes.
- Current output suffix: `v7` for zooms 0/1; `v6` for zooms 2/3. Current warp:
  `data/ref/warp_lon_z3_v6.npy` / `warp_lat_z3_v6.npy`.
- Backups: `data/backup/lightmap{2,3,4}_{orig,v2,v3,v6}.tbl` and
  `lightmap1_orig.tbl` (original zoom-0 file, needed for zoom-0 rebuild). Never
  overwrite these. `lightmap*_orig.tbl` is required for every rebuild.

## Workflow

*(v7 zoom-0 note: zoom 0 uses the former zoom-1 relief parameters with the
ETOPO 2022 15s source; zoom 1 uses the mean of the old zoom-1 and zoom-2
parameters. Zoom-0 writer uses `tol=1` and preserves every original leaf with
shade > 0 as ink/name detail.)*

### 1. Check data and current codec

If `data/ref/etopo1_ice_g_i2.bin` is missing, download the NOAA ETOPO1 ice
surface 1-arcmin binary and header into `data/ref/`. Then rebuild missing
caches from the original lightmaps:

```bash
python .agents/skills/dh-map-topo/scripts/prepare_data.py
```

Validate all four map lightmap files (format only, no changes):

```bash
python .agents/skills/dh-map-topo/scripts/validate_codec.py
```

### 2. Warp and coast alignment (only if relief alignment changes)

The warp maps each zoom-3 pixel to lon/lat. Pipeline:

1. `warp_e3.py` - clean control points (city pixel positions from
   `Province.csv` against `distances.csv` lon/lat) and fit the smooth warp
   grid. Saves `data/ref/warp_grid_glon/glat.npy`.
2. `coast_refine.py` - coastline refinement against ETOPO1; rebuilds and saves
   `data/ref/warp_lon_z3.npy` / `warp_lat_z3.npy` (v2).
3. `make_warp_v3.py` - smooths the warp and builds the regional blend mask
   (`warp_lon/lat_z3_v3.npy`, `warp_blend_v3.npy`). Northern Eurasia,
   Greenland and Iceland only; rest of map unchanged.
4. `make_warp_v5.py` - adds local coast-mask matching on top of v3, inside the
   same blend mask.

```bash
python .agents/skills/dh-map-topo/scripts/make_warp_v5.py \
  .agents/skills/dh-map-topo/data/ref/warp_lon_z3_v3.npy \
  .agents/skills/dh-map-topo/data/ref/warp_lat_z3_v3.npy v7 \
  .agents/skills/dh-map-topo/data/ref/warp_blend_v3.npy 8.0
```

The last argument is the total-shift cap in zoom-3 pixels (use 8.0 as in v6).
The correction has a 40 px border fade. Use `diag_align.py` to inspect
land/sea agreement and mismatch overlays.

### 3. Build relief targets

Targets are 6-bit shade arrays (0 light .. 63 dark) for zoom 3/2/1/0. They use
native ETOPO1 (1 arcmin) for zooms 1-3 and native ETOPO 2022 ice surface
(15 arcsec, `fetch_etopo2022.py`) for zoom 0, the old low-pass shade as
brightness base (constant 5.5 for zooms 0/1), one-sided coastal hillshade
gradients, and mirrored coastal elevation to fill game-land / ETOPO-sea
mismatch bands.

```bash
# all zooms (~5 min, ETOPO1 only; add '0' for zoom 0 which needs ETOPO 2022)
python .agents/skills/dh-map-topo/scripts/build_targets_v2.py all \
  .agents/skills/dh-map-topo/data/ref/warp_lon_z3_v6.npy \
  .agents/skills/dh-map-topo/data/ref/warp_lat_z3_v6.npy v7
# or one zoom at a time: ... build_targets_v2.py 3 <lon> <lat> v7
# zoom 0 (needs data/ref/etopo2022_15s.bin):
#   python .agents/skills/dh-map-topo/scripts/fetch_etopo2022.py
#   python .agents/skills/dh-map-topo/scripts/build_targets_v2.py 0 <lon> <lat> v7
```

Outputs `data/ref/target_<suffix>_z{3,2,1}.npy` and preview images.

### 4. Write rebuilt lightmaps

The writer rebuilds each tile quadtree with adaptive splitting (`tol=1` for
zoom 3/2, `tol=2` for zoom 1) and preserves original leaves for pseudo
provinces (borders/names), sea (`Ocean`/`River`), zoom-2 coast ink and zoom-1
ink. It updates the offset table and data size and preserves trailing bytes.

```bash
python .agents/skills/dh-map-topo/scripts/write_rebuilt_v2.py 3,2,1 v7 v7
```

Outputs `data/variants/lightmap{2,3,4}_etopo_v7.tbl` (from originals in
`data/backup/lightmap*_orig.tbl`).

### 5. Validate

```bash
python .agents/skills/dh-map-topo/scripts/validate_v3.py v7
```

Checks record lengths, index bounds, trailing bytes, tile diffs against the v2
baseline (`data/backup/lightmap*_v2.tbl`), sea/pseudo preservation and renders
decoded previews to `data/`. A full run decodes zoom 1 too and can take several
minutes; format checks print before decoding. For a quick format-only check use
`validate_codec.py` after installing, or wait for the z1 lines.

### 6. Back up and install

```bash
# 1. Save the currently installed files under a previous version name
cp map/Map_3/lightmap4.tbl .agents/skills/dh-map-topo/data/backup/lightmap4_v6.tbl
cp map/Map_3/lightmap3.tbl .agents/skills/dh-map-topo/data/backup/lightmap3_v6.tbl
cp map/Map_3/lightmap2.tbl .agents/skills/dh-map-topo/data/backup/lightmap2_v6.tbl
# 2. Install the new built files
cp .agents/skills/dh-map-topo/data/variants/lightmap4_etopo_v7.tbl map/Map_3/lightmap4.tbl
cp .agents/skills/dh-map-topo/data/variants/lightmap3_etopo_v7.tbl map/Map_3/lightmap3.tbl
cp .agents/skills/dh-map-topo/data/variants/lightmap2_etopo_v7.tbl map/Map_3/lightmap2.tbl
sha256sum map/Map_3/lightmap*.tbl
```

Do not touch `lightmap3.tbl`/`lightmap4.tbl` unless their relief changes.
Zoom-0 rebuild (`write_rebuilt_v2.py 0 v7 v7`) reads
`backup/lightmap1_orig.tbl` and writes `lightmap1_etopo_v7.tbl`.
The game reads lightmaps at scenario load: reload the scenario or restart the
game. Update `docs/engine/map_and_lightmap_engine.md` section 8 with the new
version details and hashes.

## Important pitfalls

- Lightmap index mapping: `lightmap4.tbl` = zoom 3 (bold), `lightmap3.tbl` =
  zoom 2 (medium), `lightmap2.tbl` = zoom 1 (soft), `lightmap1.tbl` = zoom 0
  (v7 relief since the experiment).
- Zoom-0 ink preservation: original zoom-0 land background is exactly 0; keep
  every leaf with shade > 0. Zoom-0 rebuild is large (81M leaves, 88 MB file).
- Preview sea pixels must use the decoded original sea shade with ramp 23.
  New target sea values are placeholders because the writer preserves sea
  leaves.
- Whole-map previews must use `decode_global.decode_world_shade`; tile-local
  previews show false 32 px seams.
- Never use the old fixed-quadtree writer for relief: it creates blocky wedges.
  Use `write_rebuilt_v2.py` / `rebuild_lightmap.py`.
- Preserve leaves by terrain/ID, not by shade: pseudo-province IDs > 8021,
  `Ocean`/`River`, zoom-2 coastal ink near sea with original shade >= 35,
  zoom-1 ink with original shade >= 10.
- Warp updates must stay fold-free and avoid sampling outside the map at the
  top border; keep shift caps, smoothing and border fade.
- `build_targets_v2.py` uses one-sided coastal gradients. Do not zero-fill sea
  pixels in the elevation grid: that created a false dark cliff rim.
- Map files are tracked in git. `data/` is local and gitignored; keep backups.
  Scenario/event/localization files stay Latin-1 (`cp1252`); map tools read
  `Province.csv` (UTF-8 BOM) and `distances.csv` (Latin-1).
