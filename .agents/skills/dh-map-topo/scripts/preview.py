"""Render lightmap previews the way Diplomatic mapmode does for neutral land:
  land  -> colorscale 2 (Orange), sea/ocean -> colorscale 23 (water)
  colour index = 6-bit shade (base offset 15 -> LUT 47+shade-15 = 32+shade -> ramp pos = shade)
Also can write plain shade maps.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import ROOT
import struct
import colorsys
import numpy as np
from PIL import Image
from lightmap_codec import ZOOMS, load_lightmap, decode_tile

TRANSFORM_A = 0.00234375


def _xf(v):
    t = (v * TRANSFORM_A + 0.5) * v * 0.9
    return max(0, min(255, int(round(t)))) if t >= 0 else max(0, int(round(t)))


def load_ramps(path=None):
    if path is None:
        path = os.path.join(ROOT, 'map', 'Map_3', 'colorscales.csv')
    lines = open(path, encoding='latin-1').read().splitlines()
    ramps = []
    cur = None
    for ln in lines:
        r = ln.split(';')
        if not r or not r[0].strip():
            continue
        a = r[0].strip()
        if a.lower() == 'red':
            continue
        if a.lstrip('-').replace('.', '', 1).isdigit():
            if cur is None or len(cur['stops']) >= 4:
                cur = {'name': '(unnamed)', 'stops': []}
                ramps.append(cur)
            cur['stops'].append((int(float(r[3] or 0)), int(a), int(float(r[1] or 0)), int(float(r[2] or 0))))
        else:
            cur = {'name': a, 'stops': []}
            ramps.append(cur)
    # build 65-entry LUT
    luts = []
    names = []
    for ramp in ramps:
        stops = [(i, _xf(r), _xf(g), _xf(b)) for (i, r, g, b) in ramp['stops']]
        lut = np.zeros((65, 3), dtype=np.uint8)
        for x in range(65):
            # find bracketing stops
            if x <= stops[0][0]:
                c = stops[0][1:]
            elif x >= stops[-1][0]:
                c = stops[-1][1:]
            else:
                for k in range(len(stops) - 1):
                    if stops[k][0] <= x <= stops[k + 1][0]:
                        i0, r0, g0, b0 = stops[k]
                        i1, r1, g1, b1 = stops[k + 1]
                        f = 0 if i1 == i0 else (x - i0) / (i1 - i0)
                        c = (round(r0 + (r1 - r0) * f), round(g0 + (g1 - g0) * f), round(b0 + (b1 - b0) * f))
                        break
            lut[x] = c
        luts.append(lut)
        names.append(ramp['name'])
    return luts, names


def load_terrain(path=None):
    if path is None:
        path = os.path.join(ROOT, 'map', 'Map_3', 'Province.csv')
    ter = {}
    with open(path, encoding='utf-8-sig') as f:
        header = f.readline().rstrip('\n').split(';')
        try:
            i_id = header.index('Id')
            i_ter = header.index('Terrain')
        except ValueError:
            i_id, i_ter = 0, 6
        for ln in f:
            parts = ln.rstrip('\n').split(';')
            if len(parts) > max(i_id, i_ter) and parts[i_id].lstrip('-').isdigit():
                ter[int(parts[i_id])] = parts[i_ter].strip()
    return ter


def tile_shade_grid(tile):
    """32x32 float shade per pixel (bilinear from leaf corner samples)."""
    g = np.full((33, 33), np.nan, dtype=np.float32)
    for (x, y, size, iv, sv) in tile.covers:
        g[y, x] = sv
    # neighbour-fill: propagate edge columns/rows from last known
    for yy in range(33):
        last = np.nan
        for xx in range(33):
            if not np.isnan(g[yy, xx]):
                last = g[yy, xx]
            elif not np.isnan(last):
                g[yy, xx] = last
    for xx in range(33):
        last = np.nan
        for yy in range(33):
            if not np.isnan(g[yy, xx]):
                last = g[yy, xx]
            elif not np.isnan(last):
                g[yy, xx] = last
    g = np.nan_to_num(g, nan=0.0)
    out = np.zeros((32, 32), dtype=np.float32)
    for (x, y, size, iv, sv) in tile.covers:
        v00 = g[y, x]; v10 = g[y, x + size]; v01 = g[y + size, x]; v11 = g[y + size, x + size]
        if size == 1:
            out[y, x] = (v00 + v10 + v01 + v11) * 0.25
        else:
            u = (np.arange(size) + 0.5) / size
            uu, vv = np.meshgrid(u, u)
            out[y:y + size, x:x + size] = (v00 * (1 - uu) * (1 - vv) + v10 * uu * (1 - vv) +
                                           v01 * (1 - uu) * vv + v11 * uu * vv)
    return out


def tile_prov_grid(tile):
    """32x32 int province-id grid (raw header entry value per leaf)."""
    out = np.zeros((32, 32), dtype=np.int32)
    he = tile.header_entries
    for (x, y, size, iv, sv) in tile.covers:
        out[y:y + size, x:x + size] = he[iv]
    return out


def render(zoom, tx0, ty0, tx1, ty1, out_path, mode='diplo', terrain=None, luts=None,
           shade_transform=None, land_color=2, water_color=23, border_color=25, scale=1):
    """mode: 'diplo' (orange/water), 'shade' (grayscale), 'terrain' (by Province terrain)."""
    cols, rows = ZOOMS[zoom]
    offs, blk = load_lightmap(os.path.join(ROOT, 'map', 'Map_3', 'lightmap%d.tbl' % (zoom + 1)), zoom)
    if terrain is None:
        terrain = load_terrain()
    if luts is None:
        luts, _names = load_ramps()
    W = (tx1 - tx0) * 32
    H = (ty1 - ty0) * 32
    img = np.zeros((H, W, 3), dtype=np.uint8)
    TERRAIN_COLOR = {'Plains': 2, 'Forest': 1, 'Mountain': 10, 'Desert': 7, 'Marsh': 17,
                     'Hills': 22, 'Jungle': 11, 'Urban': 8, 'Ocean': 23, 'River': 23,
                     'Clear': 2, '': 2}
    for ty in range(ty0, ty1):
        for tx in range(tx0, tx1):
            t = ty * cols + tx
            s, e = offs[t], offs[t + 1] if t + 1 < len(offs) else len(blk)
            tile = decode_tile(bytes(blk[s:e]))
            sh = tile_shade_grid(tile)
            pv = tile_prov_grid(tile)
            if shade_transform is not None:
                sh = shade_transform(sh, pv, terrain)
            shi = np.clip(np.rint(sh), 0, 63).astype(np.uint8)
            y0 = (ty - ty0) * 32
            x0 = (tx - tx0) * 32
            if mode == 'shade':
                img[y0:y0 + 32, x0:x0 + 32] = shi[..., None] * 4
                continue
            # colour per pixel
            colidx = np.full((32, 32), land_color, dtype=np.int32)
            is_sea = np.zeros((32, 32), dtype=bool)
            is_border = np.zeros((32, 32), dtype=bool)
            for pid in np.unique(pv):
                m = pv == pid
                if pid > 8021:
                    is_border |= m
                elif terrain.get(int(pid), '') in ('Ocean', 'River'):
                    is_sea |= m
            colidx[is_sea] = water_color
            colidx[is_border] = border_color
            if mode == 'terrain':
                for pid in np.unique(pv):
                    if pid <= 8021:
                        m = pv == pid
                        colidx[m] = TERRAIN_COLOR.get(terrain.get(int(pid), ''), 2)
            block = np.zeros((32, 32, 3), dtype=np.uint8)
            for ci in np.unique(colidx):
                m = colidx == ci
                block[m] = luts[ci & 0x1F][shi[m]]
            img[y0:y0 + 32, x0:x0 + 32] = block
    if scale != 1:
        img = np.asarray(Image.fromarray(img).resize((int(W * scale), int(H * scale)), Image.NEAREST))
    Image.fromarray(img).save(out_path)
    print('saved', out_path, img.shape)
    return img


if __name__ == '__main__':
    luts, names = load_ramps()
    print('ramps', len(names))
    for i in (2, 23, 24, 25):
        print(i, names[i], luts[i][0], luts[i][32], luts[i][63])
