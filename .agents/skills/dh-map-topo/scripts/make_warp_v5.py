"""Build warp v5: local block-coastline alignment correction on top of warp v3.

Uses binary land/sea mask agreement (ETOPO1 vs game provinces) to estimate
smooth integer pixel shifts in blocks, then applies the smoothed correction
inside the v3 blend mask only.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from _paths import OUT, REF
from register_ref import box_blur
from build_etopo_relief import sample_etopo
from preview import load_terrain
BASE_LON = sys.argv[1] if len(sys.argv) > 1 else REF + '/warp_lon_z3_v3.npy'
BASE_LAT = sys.argv[2] if len(sys.argv) > 2 else REF + '/warp_lat_z3_v3.npy'
SUF = sys.argv[3] if len(sys.argv) > 3 else 'v5'
MAX_SHIFT = float(sys.argv[5]) if len(sys.argv) > 5 else 8.0

lon0 = np.load(BASE_LON).astype(np.float32)
lat0 = np.load(BASE_LAT).astype(np.float32)
H, W = lon0.shape
wt = np.load(REF + '/warp_blend_v3.npy').astype(np.float32)
if len(sys.argv) > 4:
    wt = np.load(sys.argv[4]).astype(np.float32)

terr = load_terrain()
prov = np.load(OUT + '/z3_cache.npz')['prov']
SEA = set(p for p, t in terr.items() if t in ('Ocean', 'River'))
sea = np.isin(prov, np.fromiter(SEA, dtype=prov.dtype))
G = (prov <= 8021) & ~sea
et = np.memmap(REF + '/etopo1_ice_g_i2.bin', dtype='<i2', mode='r', shape=(10801, 21601))


def sample_field(field, xx, yy):
    from ref_relief import sample_bilinear
    return sample_bilinear(field[..., None], np.clip(xx, 0, W - 1.001), np.clip(yy, 0, H - 1.001))[..., 0]


def grid_mean(g, block):
    ny = (H + block - 1) // block
    nx = (W + block - 1) // block
    out = np.zeros((ny, nx), np.float32)
    for j in range(ny):
        for i in range(nx):
            out[j, i] = g[j * block:(j + 1) * block, i * block:(i + 1) * block].mean()
    return out


def grid_sum(g, block):
    ny = (H + block - 1) // block
    nx = (W + block - 1) // block
    out = np.zeros((ny, nx), np.int32)
    for j in range(ny):
        for i in range(nx):
            out[j, i] = int(g[j * block:(j + 1) * block, i * block:(i + 1) * block].sum())
    return out


def up_grid(g, block):
    ny, nx = g.shape
    xs = (np.arange(W, dtype=np.float32) + 0.5) / block - 0.5
    ys = (np.arange(H, dtype=np.float32) + 0.5) / block - 0.5
    x0 = np.clip(np.floor(xs).astype(int), 0, nx - 1)
    y0 = np.clip(np.floor(ys).astype(int), 0, ny - 1)
    x1 = np.minimum(x0 + 1, nx - 1); y1 = np.minimum(y0 + 1, ny - 1)
    fx = np.clip(xs - x0, 0, 1)[None, :]
    fy = np.clip(ys - y0, 0, 1)[:, None]
    return (g[np.ix_(y0, x0)] * (1 - fx) * (1 - fy) + g[np.ix_(y0, x1)] * fx * (1 - fy) +
            g[np.ix_(y1, x0)] * (1 - fx) * fy + g[np.ix_(y1, x1)] * fx * fy)


xx, yy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
wt_b = wt > 0.0

steps = [(64, 12, 0.012), (64, 8, 0.010)]
# fade the correction to zero at the map borders so sampling never leaves the
# map (which would otherwise clamp and smear the border rows)
BORDER = 40
fade_y = np.clip(np.arange(H, dtype=np.float32) / BORDER, 0, 1)
fade_y = np.minimum(fade_y, np.clip((H - 1 - np.arange(H, dtype=np.float32)) / BORDER, 0, 1))
fade_x = np.clip(np.arange(W, dtype=np.float32) / BORDER, 0, 1)
fade_x = np.minimum(fade_x, np.clip((W - 1 - np.arange(W, dtype=np.float32)) / BORDER, 0, 1))
border = (fade_y[:, None] * fade_x[None, :]).astype(np.float32)
border = border * border * (3 - 2 * border)
wt = wt * border
total_dx = np.zeros((H, W), np.float32)
total_dy = np.zeros((H, W), np.float32)

for k, (block, S, min_gain) in enumerate(steps):
    lon = sample_field(lon0, xx + total_dx, yy + total_dy)
    lat = sample_field(lat0, xx + total_dx, yy + total_dy)
    R = sample_etopo(lon, lat, et) > 0
    mm = (G != R).astype(np.uint8)
    ny = (H + block - 1) // block
    nx = (W + block - 1) // block
    msum = grid_sum(mm, block)
    maskfrac = grid_mean(wt_b.astype(np.float32), block)
    dxg = np.zeros((ny, nx), np.float32)
    dyg = np.zeros((ny, nx), np.float32)
    active = (msum >= 20) & (maskfrac > 0.05)
    n_tested = n_taken = 0
    for j in range(ny):
        for i in range(nx):
            if not active[j, i]:
                continue
            y0 = j * block; x0 = i * block
            y1 = min(H, y0 + block); x1 = min(W, x0 + block)
            gb = G[y0:y1, x0:x1]
            best_s = 0; best_a = -1.0
            base_a = float((gb == R[y0:y1, x0:x1]).mean())
            for sy in range(-S, S + 1):
                ya = y0 + sy; yb = y1 + sy
                if ya < 0 or yb > H:
                    continue
                if sy == 0:
                    pass
                for sx in range(-S, S + 1):
                    xa = x0 + sx; xb = x1 + sx
                    if xa < 0 or xb > W:
                        continue
                    a = float((gb == R[ya:yb, xa:xb]).mean())
                    if a > best_a:
                        best_a = a; best_s = (sx, sy)
            n_tested += 1
            if best_a - base_a >= min_gain:
                dxg[j, i] = best_s[0]
                dyg[j, i] = best_s[1]
                n_taken += 1
    print(f'iter {k} block {block} S {S}: blocks tested {n_tested} taken {n_taken}', flush=True)
    # normalized smoothing of the sparse correction grid: spreads the
    # correction to neighbours without attenuating it at active blocks
    known = np.where(active, 1.0, 0.0).astype(np.float32)
    for _ in range(3):
        den = box_blur(known, 1)
        dxg = np.where(den > 1e-4, box_blur(dxg * known, 1) / np.maximum(den, 1e-4), 0.0)
        dyg = np.where(den > 1e-4, box_blur(dyg * known, 1) / np.maximum(den, 1e-4), 0.0)
        known = (den > 0.05).astype(np.float32)
    dx = up_grid(dxg, block) * wt
    dy = up_grid(dyg, block) * wt
    total_dx += dx; total_dy += dy
    print('  corr dx range', float(total_dx.min()), float(total_dx.max()),
          'dy', float(total_dy.min()), float(total_dy.max()), flush=True)

# clip total correction magnitude smoothly to MAX_SHIFT
r = np.hypot(total_dx, total_dy)
scale = np.where(r > MAX_SHIFT, MAX_SHIFT / np.maximum(r, 1e-6), 1.0).astype(np.float32)
total_dx *= scale; total_dy *= scale
print('max total correction after clip', float(np.hypot(total_dx, total_dy).max()), flush=True)
lon = sample_field(lon0, xx + total_dx, yy + total_dy).astype(np.float32)
lat = sample_field(lat0, xx + total_dx, yy + total_dy).astype(np.float32)
zm = wt == 0
lon = np.where(zm, lon0, lon)
lat = np.where(zm, lat0, lat)
np.save(REF + f'/warp_lon_z3_{SUF}.npy', lon)
np.save(REF + f'/warp_lat_z3_{SUF}.npy', lat)

# metrics
for nm, (lo, la) in [('base', (lon0, lat0)), (SUF, (lon, lat))]:
    R = sample_etopo(lo, la, et) > 0
    mm = G != R
    print(nm, 'global agree', round(float((~mm).mean()), 5),
          'mask agree', round(float((~mm[wt > 0]).mean()), 5),
          'okh', round(float((~mm[0:470, 3250:3744]).mean()), 5),
          'gl', round(float((~mm[0:520, 1120:1800]).mean()), 5),
          'baf', round(float((~mm[0:320, 900:1260]).mean()), 5))
    dlx = np.gradient(lo, axis=1); dtx = np.gradient(la, axis=1)
    dly = np.gradient(lo, axis=0); dty = np.gradient(la, axis=0)
    det = dlx * dty - dtx * dly
    print('  folds', int((det >= 0).sum()),
          'okh', int((det[0:470, 3250:3744] >= 0).sum()),
          'gl', int((det[0:520, 1120:1800] >= 0).sum()))
print('saved', SUF)
