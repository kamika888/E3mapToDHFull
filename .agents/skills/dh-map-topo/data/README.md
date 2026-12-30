# dh-map-topo local data

This folder holds the large working files used by the skill. Most of it is
ignored by git to keep the repository small. Keep it when you keep working on
map relief; rebuild missing caches with `../scripts/prepare_data.py`.

## Layout

- `z3_cache.npz` - original zoom-3 `shade` (float32) and `prov` (int32) arrays.
- `ref/etopo1_ice_g_i2.bin` (+ `.hdr`) - NOAA ETOPO1 ice-surface grid, 1 arcmin,
  10801 x 21601 int16, row 0 = +90 N, lon -180..180. Download source file if
  missing (NOAA ETOPO1 "Ice Surface" binary, 1 arcminute).
- `ref/etopo2022_15s/` - ETOPO 2022 15-arcsecond ice-surface GeoTIFF tiles
  (288 tiles, 15x15 deg each) downloaded by `scripts/fetch_etopo2022.py`.
- `ref/etopo2022_15s.bin` - global int16 mosaic built from those tiles
  (43200 x 86400, row 0 = +90 N, pixel-centre convention), used by the zoom-0
  target builder.
- `ref/etopo_4320.npy` - 5x stride ETOPO1 cache for `coast_refine.py`.
- `ref/decoded_orig_z2.npy`, `decoded_orig_z3.npy` - decoded original lightmap
  shade (base for the low-frequency terrain brightness).
- `ref/prov_orig_z0.npy`, `ref/prov_orig_z1.npy`, `ref/prov_orig_z2.npy` -
  original province grids at zoom 0, 1 and 2 (used by target building, writer
  and validator).
- `ref/warp_lon_z3.npy`, `warp_lat_z3.npy` - v2 refined warp base.
- `ref/warp_lon_z3_v3.npy`, `warp_lat_z3_v3.npy`, `warp_blend_v3.npy` - v3
  smoothed regional warp and its blend mask.
- `ref/warp_lon_z3_v6.npy`, `warp_lat_z3_v6.npy` - current v6 coast-corrected
  warp.
- `ref/target_v7_z0.npy`, `target_v7_z1.npy` - v7 zoom-0 (ETOPO 2022 15s) and
  intermediate zoom-1 relief targets.
- `ref/target_v6_z1.npy`, `target_v6_z2.npy`, `target_v6_z3.npy` - current v6
  relief targets (zooms 2/3 still installed).
- `backup/lightmap1_orig.tbl` - original zoom-0 file (no relief);
  `backup/lightmap{2,3,4}_{orig,v2,v3,v6}.tbl` - original map files, earlier
  v2/v3 installs and the current v6 copies. Never delete these; `orig` is
  needed by every lightmap rebuild.
- `variants/lightmap1_etopo_v7.tbl`, `lightmap2_etopo_v7.tbl` - installed v7
  zoom-0/zoom-1 outputs (zoom-2/3 remain `lightmap{3,4}_etopo_v6.tbl`).

`prepare_data.py` can recreate the ETOPO cache, decoded original shade arrays,
province grids and `z3_cache.npz` from `backup/lightmap*_orig.tbl` plus the
ETOPO1 binary. It does not download ETOPO1.
