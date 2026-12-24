"""Diagnose coast alignment of warp versions against ETOPO1 in Greenland and Far East crops."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from _paths import OUT, REF
from preview import load_terrain, load_ramps
from build_etopo_relief import sample_etopo
from register_ref import box_blur
terr = load_terrain()
prov = np.load(OUT + '/z3_cache.npz')['prov']
SEA = set(p for p, t in terr.items() if t in ('Ocean', 'River'))
sea = np.isin(prov, np.fromiter(SEA, dtype=prov.dtype))
G = (prov <= 8021) & ~sea
et = np.memmap(REF + '/etopo1_ice_g_i2.bin', dtype='<i2', mode='r', shape=(10801, 21601))

lon2 = np.load(REF + '/warp_lon_z3.npy').astype(np.float32)
lat2 = np.load(REF + '/warp_lat_z3.npy').astype(np.float32)
lon3 = np.load(REF + '/warp_lon_z3_v3.npy').astype(np.float32)
lat3 = np.load(REF + '/warp_lat_z3_v3.npy').astype(np.float32)


def g3(a, s):
    out = a.astype(np.float32)
    for _ in range(3):
        out = box_blur(out, s)
    return out


def edge(m):
    e = np.zeros_like(m)
    e[:, :-1] |= m[:, :-1] != m[:, 1:]
    e[:-1, :] |= m[:-1, :] != m[1:, :]
    e[:, 1:] |= m[:, 1:] != m[:, :-1]
    e[1:, :] |= m[1:, :] != m[:-1, :]
    return e


def overlay(lo, la, x0, x1, y0, y1, name):
    sl = (slice(y0, y1), slice(x0, x1))
    E = sample_etopo(lo[sl], la[sl], et)
    R = E > 0
    g = G[sl]
    agree = float((R == g).mean())
    # directional mismatch areas
    land_refsea = g & ~R
    sea_refland = ~g & R
    img = np.zeros(R.shape + (3,), np.uint8)
    img[...] = (30, 90, 140)
    img[g] = (235, 225, 200)
    img[g & ~R] = (200, 80, 80)   # game land, ETOPO sea
    img[~g & R] = (80, 200, 80)   # game sea, ETOPO land
    img[edge(g)] = (255, 0, 0)
    img[edge(R)] = (0, 255, 255)
    Image.fromarray(img).save(OUT + f'/align_{name}.png')
    print(f'{name}: agree {agree:.4f} game_land/ref_sea {int(land_refsea.sum())} '
          f'game_sea/ref_land {int(sea_refland.sum())} area {g.size}')


crops = {
    'okhotsk': (3250, 3744, 0, 470),
    'greenland': (1120, 1800, 0, 520),
    'baffin': (900, 1260, 0, 320),
    'iceland': (1480, 1800, 0, 220),
}
variants = [('v2', lon2, lat2), ('v3', lon3, lat3)]
for vn in ('v4', 'v5', 'v6'):
    p = REF + f'/warp_lon_z3_{vn}.npy'
    if os.path.exists(p):
        variants.append((vn, np.load(p).astype(np.float32),
                         np.load(REF + f'/warp_lat_z3_{vn}.npy').astype(np.float32)))
for nm, b in crops.items():
    print('==', nm)
    for vn, lo, la in variants:
        overlay(lo, la, *b, f'{vn}_{nm}')
