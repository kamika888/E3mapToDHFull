"""Write rebuilt-quadtree ETOPO lightmaps (zoom 3, 2, 1) from native targets."""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from _paths import OUT, REF, VARIANTS
from rebuild_lightmap import write_rebuilt_lightmap, MAXP
from preview import load_terrain

VAR = VARIANTS
os.makedirs(VAR, exist_ok=True)
terr = load_terrain()
SEA = set(p for p, t in terr.items() if t in ('Ocean', 'River'))
SEA_IDS = np.fromiter(SEA, dtype=np.int32)


def near_sea_mask(z):
    if z == 3:
        prov = np.load(OUT + '/z3_cache.npz')['prov']
    else:
        prov = np.load(REF + f'/prov_orig_z{z}.npy', mmap_mode='r')
    sea = np.isin(prov, SEA_IDS)
    near = sea.copy()
    for _ in range(2):
        pr = near.copy()
        near[1:, :] |= pr[:-1, :]
        near[:-1, :] |= pr[1:, :]
        near[:, 1:] |= pr[:, :-1]
        near[:, :-1] |= pr[:, 1:]
    return near


def make_preserve(z, near_sea=None):
    def pres(gx, gy, sz, pid, sv):
        if pid > MAXP:
            return True
        if terr.get(int(pid), '') in ('Ocean', 'River'):
            return True
        if z == 2 and near_sea is not None and near_sea[gy, gx] and sv >= 35:
            return True
        if z == 1 and sv >= 10:
            return True
        # zoom 0 original land background is exactly 0; every shade > 0 is
        # ink/name/outline detail and must be preserved.
        if z == 0 and sv > 0:
            return True
        return False
    return pres


def run(z, tol, target_suffix='v2', out_suffix='v2'):
    tgt = np.load(REF + f'/target_{target_suffix}_z{z}.npy')
    if z != 0:
        tgt = tgt.astype(np.int16)
    near = near_sea_mask(z) if z == 2 else None
    pres = make_preserve(z, near)
    out = VAR + f'/lightmap{z + 1}_etopo_{out_suffix}.tbl'
    orig = OUT + f'/backup/lightmap{z + 1}_orig.tbl'
    return write_rebuilt_lightmap(orig, out, z, tgt, tol, pres)


if __name__ == '__main__':
    zs = [int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else [3, 2, 1]
    target_suffix = sys.argv[2] if len(sys.argv) > 2 else 'v2'
    out_suffix = sys.argv[3] if len(sys.argv) > 3 else 'v2'
    tols = {3: 1, 2: 1, 1: 2, 0: 1}
    for z in zs:
        run(z, tols[z], target_suffix, out_suffix)
