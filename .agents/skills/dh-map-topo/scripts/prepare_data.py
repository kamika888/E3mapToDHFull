"""Create missing working data under ../data from the original lightmaps.

Run this if the local data folder was cleaned:
  python .agents/skills/dh-map-topo/scripts/prepare_data.py

The ETOPO1 source file data/ref/etopo1_ice_g_i2.bin must exist first (NOAA
ETOPO1 ice surface, 1 arcmin, 21,601 x 10,801 int16).  Existing files are
kept unless --force is passed.
"""
import argparse
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import BACKUP, REF  # noqa: E402
from lightmap_codec import ZOOMS, decode_tile, load_lightmap  # noqa: E402
from decode_global import decode_world_shade  # noqa: E402
from preview import tile_prov_grid, tile_shade_grid  # noqa: E402


def ensure(path, builder, force=False):
    if os.path.exists(path) and not force:
        print('exists', path, flush=True)
        return
    print('building', path, flush=True)
    t0 = time.time()
    arr = builder()
    if path.endswith('.npz'):
        np.savez(path, **arr)
    else:
        np.save(path, arr)
    print('  done in %.0fs' % (time.time() - t0), flush=True)


def build_etopo_4320():
    bin_path = os.path.join(REF, 'etopo1_ice_g_i2.bin')
    a = np.memmap(bin_path, dtype='<i2', mode='r', shape=(10801, 21601))
    return a[::5, ::5].astype(np.int16)


def build_prov(z):
    orig = os.path.join(BACKUP, 'lightmap%d_orig.tbl' % (z + 1))
    cols, rows = ZOOMS[z]
    offs, blk = load_lightmap(orig, z)
    prov = np.zeros((rows * 32, cols * 32), np.int32)
    for ty in range(rows):
        for tx in range(cols):
            t = ty * cols + tx
            s = int(offs[t])
            e = int(offs[t + 1]) if t + 1 < len(offs) else len(blk)
            tile = decode_tile(bytes(blk[s:e]))
            prov[ty * 32:ty * 32 + 32, tx * 32:tx * 32 + 32] = tile_prov_grid(tile)
    return prov


def build_z3_cache():
    orig = os.path.join(BACKUP, 'lightmap4_orig.tbl')
    cols, rows = ZOOMS[3]
    offs, blk = load_lightmap(orig, 3)
    sh = np.zeros((rows * 32, cols * 32), np.float32)
    prov = np.zeros((rows * 32, cols * 32), np.int32)
    for ty in range(rows):
        for tx in range(cols):
            t = ty * cols + tx
            s = int(offs[t])
            e = int(offs[t + 1]) if t + 1 < len(offs) else len(blk)
            tile = decode_tile(bytes(blk[s:e]))
            sh[ty * 32:ty * 32 + 32, tx * 32:tx * 32 + 32] = tile_shade_grid(tile)
            prov[ty * 32:ty * 32 + 32, tx * 32:tx * 32 + 32] = tile_prov_grid(tile)
    return {'shade': sh, 'prov': prov}


def build_decoded_orig(z):
    orig = os.path.join(BACKUP, 'lightmap%d_orig.tbl' % (z + 1))
    sh, _ = decode_world_shade(orig, z)
    return sh.astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    os.makedirs(REF, exist_ok=True)

    ensure(os.path.join(REF, 'etopo_4320.npy'), build_etopo_4320, args.force)
    ensure(os.path.join(REF, 'decoded_orig_z3.npy'), lambda: build_decoded_orig(3), args.force)
    ensure(os.path.join(REF, 'decoded_orig_z2.npy'), lambda: build_decoded_orig(2), args.force)
    ensure(os.path.join(REF, 'prov_orig_z2.npy'), lambda: build_prov(2), args.force)
    ensure(os.path.join(REF, 'prov_orig_z1.npy'), lambda: build_prov(1), args.force)
    ensure(os.path.join(REF, 'prov_orig_z0.npy'), lambda: build_prov(0), args.force)
    ensure(os.path.join(os.path.dirname(REF), 'z3_cache.npz'), build_z3_cache, args.force)


if __name__ == '__main__':
    main()
