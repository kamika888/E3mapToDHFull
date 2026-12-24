"""Refine the reference-raster -> E3 map warp with iterative coastline registration (zoom 3)."""
import os
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF
from ref_relief import ZOOMS, fit_inverse, inverse_lonlat, load_hyp, sample_bilinear, MAP_W, MAP_H
from preview import load_terrain


def box_blur(a, r):
    if r <= 0:
        return a
    k = 2 * r + 1
    p = np.pad(a, r, mode='edge')
    c = np.cumsum(p, axis=0, dtype=np.float32)
    c = np.vstack([np.zeros((1, p.shape[1]), np.float32), c])
    a1 = (c[k:] - c[:-k]) / k
    c = np.cumsum(a1, axis=1, dtype=np.float32)
    c = np.hstack([np.zeros((a1.shape[0], 1), np.float32), c])
    return (c[:, k:] - c[:, :-k]) / k


def game_land_mask(prov=None):
    if prov is None:
        prov = np.load(os.path.join(OUT, 'z3_cache.npz'))['prov']
    terrain = load_terrain()
    sea = np.zeros(prov.shape, bool)
    for pid in np.unique(prov):
        if pid <= 8021 and terrain.get(int(pid), '') in ('Ocean', 'River'):
            sea |= (prov == pid)
    return ~sea


def ref_landmask(rgb, th=8):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return ~((b - g > th) & (g - r > th))


def coast_points(mask):
    """Pixel coords (x, y) of land/water boundary."""
    m = mask.astype(bool)
    edge = np.zeros_like(m)
    edge[:, :-1] |= m[:, :-1] != m[:, 1:]
    edge[:-1, :] |= m[:-1, :] != m[1:, :]
    edge[:, 1:] |= m[:, 1:] != m[:, :-1]
    edge[1:, :] |= m[1:, :] != m[:-1, :]
    ys, xs = np.nonzero(edge)
    return np.stack([xs, ys], 1).astype(np.int32)


def nearest_coast_pairs(game_pts, ref_pts, max_dist=20.0, cell=20):
    """For each game coast point, nearest reference coast point within max_dist."""
    buckets = {}
    for x, y in ref_pts:
        buckets.setdefault((x // cell, y // cell), []).append((x, y))
    buckets = {k: np.array(v, np.int32) for k, v in buckets.items()}
    out = []
    d2max = max_dist * max_dist
    reach = int(np.ceil(max_dist / cell)) + 1
    for gx, gy in game_pts:
        cx, cy = gx // cell, gy // cell
        best = None
        bestd = d2max
        bxy = None
        for bx in range(cx - reach, cx + reach + 1):
            for by in range(cy - reach, cy + reach + 1):
                arr = buckets.get((bx, by))
                if arr is None:
                    continue
                d2 = (arr[:, 0] - gx) ** 2 + (arr[:, 1] - gy) ** 2
                j = int(np.argmin(d2))
                if d2[j] < bestd:
                    bestd = float(d2[j]); best = arr[j]
        if best is not None:
            out.append((gx, gy, best[0] - gx, best[1] - gy, bestd ** 0.5))
    return np.array(out, np.float32)


def displacement_grid(pairs, W, H, block=64, min_pts=6):
    nx = (W + block - 1) // block
    ny = (H + block - 1) // block
    dxg = np.full((ny, nx), np.nan, np.float32)
    dyg = np.full((ny, nx), np.nan, np.float32)
    cnt = np.zeros((ny, nx), np.int32)
    if len(pairs) == 0:
        return np.zeros((ny, nx), np.float32), np.zeros((ny, nx), np.float32)
    bx = np.clip((pairs[:, 0] // block).astype(int), 0, nx - 1)
    by = np.clip((pairs[:, 1] // block).astype(int), 0, ny - 1)
    for j in range(ny):
        for i in range(nx):
            m = (bx == i) & (by == j)
            n = int(m.sum())
            cnt[j, i] = n
            if n >= min_pts:
                dx = pairs[m, 2]; dy = pairs[m, 3]
                # robust median, reject > 3 px from median
                mx, my = np.median(dx), np.median(dy)
                mm = (np.abs(dx - mx) < 4) & (np.abs(dy - my) < 4)
                if mm.sum() >= min_pts:
                    dxg[j, i] = float(np.median(dx[mm]))
                    dyg[j, i] = float(np.median(dy[mm]))
    # fill missing cells by repeated neighbor averaging
    for _ in range(60):
        nan = np.isnan(dxg)
        if not nan.any():
            break
        dxx = np.where(nan, 0, dxg); dyy = np.where(nan, 0, dyg)
        w = (~nan).astype(np.float32)
        sw = box_blur(w, 1)
        sx = box_blur(dxx, 1); sy = box_blur(dyy, 1)
        fill = nan & (sw > 0.05)
        dxg[fill] = sx[fill] / sw[fill]
        dyg[fill] = sy[fill] / sw[fill]
    dxg = np.nan_to_num(dxg, nan=0.0)
    dyg = np.nan_to_num(dyg, nan=0.0)
    # smooth
    for _ in range(2):
        dxg = box_blur(dxg, 1)
        dyg = box_blur(dyg, 1)
    return dxg, dyg


def upsample_grid(g, W, H, block=64):
    """Bilinear upsample node grid (cell centers) to full WxH; node = block center."""
    ny, nx = g.shape
    xs = (np.arange(W, dtype=np.float32) + 0.5) / block - 0.5
    ys = (np.arange(H, dtype=np.float32) + 0.5) / block - 0.5
    x0 = np.clip(np.floor(xs).astype(int), 0, nx - 1)
    y0 = np.clip(np.floor(ys).astype(int), 0, ny - 1)
    x1 = np.clip(x0 + 1, 0, nx - 1)
    y1 = np.clip(y0 + 1, 0, ny - 1)
    fx = np.clip(xs - x0, 0, 1)[None, :]
    fy = np.clip(ys - y0, 0, 1)[:, None]
    return (g[np.ix_(y0, x0)] * (1 - fx) * (1 - fy) + g[np.ix_(y0, x1)] * fx * (1 - fy) +
            g[np.ix_(y1, x0)] * (1 - fx) * fy + g[np.ix_(y1, x1)] * fx * fy)


def resample_img(img, dx, dy):
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx + dx
    v = yy + dy
    # clamp edges
    return sample_bilinear(img, np.clip(u, 0, W - 1.001), np.clip(v, 0, H - 1.001))


def run(iters=3, max_dist=24.0, block=64, verbose=True):
    cols, rows = ZOOMS[3]
    W, H = cols * 32, rows * 32
    # initial warped reference
    clon, clat, _ = fit_inverse(5, verbose=False)
    xs = (np.arange(W) + 0.5) * 8.0
    ys = (np.arange(H) + 0.5) * 8.0
    px, py = np.meshgrid(xs, ys)
    lon, lat = inverse_lonlat(px, py, clon, clat, 5)
    hyp = load_hyp()
    RH, RW = hyp.shape[:2]
    u = (lon + 180.0) / 360.0 * RW - 0.5
    v = (90.0 - lat) / 180.0 * RH - 0.5
    rgb = sample_bilinear(hyp, u, v).astype(np.float32)
    G = game_land_mask()
    gpts = coast_points(G)
    if verbose:
        print('game coast pts', len(gpts))
    total_dx = np.zeros((H, W), np.float32)
    total_dy = np.zeros((H, W), np.float32)
    for it in range(iters):
        R = ref_landmask(rgb)
        rpts = coast_points(R)
        pairs = nearest_coast_pairs(gpts, rpts, max_dist=max_dist)
        agree = float((R == G).mean())
        if verbose:
            print(f'iter {it}: ref coast pts {len(rpts)} pairs {len(pairs)} agree {agree:.4f} '
                  f'med|d| {np.median(np.hypot(pairs[:,2],pairs[:,3])):.2f} '
                  f'p90|d| {np.percentile(np.hypot(pairs[:,2],pairs[:,3]),90):.2f}')
        dxg, dyg = displacement_grid(pairs, W, H, block=block)
        dx = upsample_grid(dxg, W, H, block=block)
        dy = upsample_grid(dyg, W, H, block=block)
        if verbose:
            print('  grid shift range dx', float(dxg.min()), float(dxg.max()),
                  'dy', float(dyg.min()), float(dyg.max()))
        rgb = resample_img(rgb, dx, dy)
        total_dx += dx
        total_dy += dy
    R = ref_landmask(rgb)
    if verbose:
        print('final agree', float((R == G).mean()))
    np.save(os.path.join(REF, 'warp_ref_rgb_z3_reg.npy'), rgb)
    np.save(os.path.join(REF, 'warp_ref_total_dx.npy'), total_dx)
    np.save(os.path.join(REF, 'warp_ref_total_dy.npy'), total_dy)
    return rgb


if __name__ == '__main__':
    it = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    run(it)
