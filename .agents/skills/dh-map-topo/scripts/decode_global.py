"""Whole-map lightmap shade decoder using neighbouring tiles for border corners.

preview.tile_shade_grid() fills missing corner samples (tile right/bottom edges)
with the last known value in the same row/column.  The engine instead keeps a
continuing shade/corner buffer shared across adjacent tiles.  This decoder builds
one global corner grid for the whole map, fills the few missing corners by
diffusion from the 4-neighbourhood, then bilinearly interpolates each leaf.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import REF, ROOT
import numpy as np
from lightmap_codec import load_lightmap, decode_tile, ZOOMS


def decode_world_shade(path, zoom=3, fill_iters=200):
    cols, rows = ZOOMS[zoom]
    offs, blk = load_lightmap(path, zoom)
    H, W = rows * 32, cols * 32
    C = np.full((H + 1, W + 1), np.nan, dtype=np.float32)
    ox = np.zeros((H, W), dtype=np.int16)
    oy = np.zeros((H, W), dtype=np.int16)
    sz = np.zeros((H, W), dtype=np.int16)
    for ty in range(rows):
        for tx in range(cols):
            t = ty * cols + tx
            s, e = offs[t], offs[t + 1] if t + 1 < len(offs) else len(blk)
            tile = decode_tile(bytes(blk[s:e]))
            for (x, y, size, iv, sv) in tile.covers:
                gx = tx * 32 + x
                gy = ty * 32 + y
                C[gy, gx] = sv
                ox[ty * 32 + y:ty * 32 + y + size, tx * 32 + x:tx * 32 + x + size] = gx
                oy[ty * 32 + y:ty * 32 + y + size, tx * 32 + x:tx * 32 + x + size] = gy
                sz[ty * 32 + y:ty * 32 + y + size, tx * 32 + x:tx * 32 + x + size] = size
    # global fallbacks for map outer border corners
    last = 0.0
    for y in range(H + 1):
        for x in range(W + 1):
            if np.isnan(C[y, x]):
                C[y, x] = last
            else:
                last = C[y, x]
    # diffusion fill for corners not covered by any leaf top-left
    for _ in range(fill_iters):
        nan = np.isnan(C)
        if not nan.any():
            break
        s = np.zeros_like(C); c = np.zeros_like(C)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sv = np.roll(np.roll(C, dy, axis=0), dx, axis=1)
            sk = ~np.roll(np.roll(nan, dy, axis=0), dx, axis=1)
            s += np.where(sk, sv, 0); c += sk
        fill = nan & (c > 0)
        C[fill] = s[fill] / c[fill]
    C = np.nan_to_num(C, nan=0.0)
    # bilinear interpolation inside each leaf
    yy, xx = np.mgrid[0:H, 0:W]
    v00 = C[oy, ox]
    v10 = C[oy, ox + sz]
    v01 = C[oy + sz, ox]
    v11 = C[oy + sz, ox + sz]
    uu = (xx - ox + 0.5) / sz
    vv = (yy - oy + 0.5) / sz
    out = (v00 * (1 - uu) * (1 - vv) + v10 * uu * (1 - vv) +
           v01 * (1 - uu) * vv + v11 * uu * vv)
    return out.astype(np.float32), C


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'map', 'Map_3', 'lightmap4.tbl')
    sh, C = decode_world_shade(path, 3)
    np.save(os.path.join(REF, 'decoded_global_test.npy'), sh)
    dy = np.abs(np.diff(sh, axis=0)).mean(axis=1); dx = np.abs(np.diff(sh, axis=1)).mean(axis=0)
    iy = np.arange(len(dy)); ix = np.arange(len(dx))
    print('global decode', sh.shape, 'mean/std', round(float(sh.mean()), 2), round(float(sh.std()), 2))
    print('y seam', round(float(dy[(iy + 1) % 32 == 0].mean()), 3), 'other', round(float(dy[(iy + 1) % 32 != 0].mean()), 3),
          '| x seam', round(float(dx[(ix + 1) % 32 == 0].mean()), 3), 'other', round(float(dx[(ix + 1) % 32 != 0].mean()), 3))
