"""Render a Diplomatic-mode (orange land / water sea) crop of any lightmap file.

Usage:
  python preview_variant.py <zoom> <lightmap.tbl> <tx0> <ty0> <tx1> <ty1> <out.png> [scale]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from lightmap_codec import ZOOMS, load_lightmap, decode_tile
from preview import load_ramps, load_terrain, tile_prov_grid, tile_shade_grid
from _paths import OUT, REF, VARIANTS


def render(path, zoom, tx0, ty0, tx1, ty1, out_path, scale=1):
    cols, rows = ZOOMS[zoom]
    offs, blk = load_lightmap(path, zoom)
    terrain = load_terrain()
    luts, _ = load_ramps()
    W = (tx1 - tx0) * 32
    H = (ty1 - ty0) * 32
    img = np.zeros((H, W, 3), dtype=np.uint8)
    for ty in range(ty0, ty1):
        for tx in range(tx0, tx1):
            t = ty * cols + tx
            s = int(offs[t]); e = int(offs[t + 1]) if t + 1 < len(offs) else len(blk)
            tile = decode_tile(bytes(blk[s:e]))
            sh = tile_shade_grid(tile)
            pv = tile_prov_grid(tile)
            shi = np.clip(np.rint(sh), 0, 63).astype(np.uint8)
            col = np.full((32, 32), 2, np.int32)
            for pid in np.unique(pv):
                m = pv == pid
                if pid > 8021:
                    col[m] = 25
                elif terrain.get(int(pid), '') in ('Ocean', 'River'):
                    col[m] = 23
            block = np.zeros((32, 32, 3), dtype=np.uint8)
            for ci in np.unique(col):
                m = col == ci
                block[m] = luts[int(ci)][shi[m]]
            img[(ty - ty0) * 32:(ty - ty0) * 32 + 32,
                (tx - tx0) * 32:(tx - tx0) * 32 + 32] = block
    im = Image.fromarray(img)
    if scale != 1:
        im = im.resize((int(W * scale), int(H * scale)), Image.NEAREST)
    im.save(out_path, quality=92)
    print('saved', out_path, im.size)


if __name__ == '__main__':
    path = sys.argv[2]
    if not os.path.isabs(path):
        path = os.path.join(os.getcwd(), path)
    render(path, int(sys.argv[1]), int(sys.argv[3]), int(sys.argv[4]),
           int(sys.argv[5]), int(sys.argv[6]), sys.argv[7],
           float(sys.argv[8]) if len(sys.argv) > 8 else 1.0)
