"""Refine the control-point warp with coastline registration against ETOPO1.

Approach:
- Game mask G = land provinces (terrain not Ocean/River).
- Inland water (lakes, Caspian, Black Sea, ...) is detected on the sea mask after
  bridging the 1-2 px province-boundary gaps, flood-filling from the map border.
  For alignment, inland water is treated as land, so only open-ocean coastlines
  drive the warp.
- Iteratively match game coast pixels to the nearest warped-reference coast
  pixels, estimate a robust smooth displacement field on coarse blocks, and add
  it to the sampling warp.
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF
import warp_e3 as w
from ref_relief import ZOOMS, sample_bilinear
from register_ref import game_land_mask, box_blur


def dilate4(m, it=1):
    out = m.copy()
    for _ in range(it):
        p = out.copy()
        out[1:, :] |= p[:-1, :]
        out[:-1, :] |= p[1:, :]
        out[:, 1:] |= p[:, :-1]
        out[:, :-1] |= p[:, 1:]
    return out


def make_masks():
    G = game_land_mask(np.load(OUT + '/z3_cache.npz')['prov'])
    S = ~G
    Sd = dilate4(S, 2)
    im = Image.fromarray((Sd.astype(np.uint8) * 255), 'L')
    ImageDraw.Draw(im)
    h, wd = Sd.shape
    for x in range(wd):
        for y in (0, h - 1):
            if im.getpixel((x, y)) == 255:
                ImageDraw.floodfill(im, (x, y), 128)
    for y in range(h):
        for x in (0, wd - 1):
            if im.getpixel((x, y)) == 255:
                ImageDraw.floodfill(im, (x, y), 128)
    ocean_dil = np.array(im) == 128
    ocean_sea = ocean_dil & S
    inland = S & ~ocean_sea
    Galign = ~ocean_sea  # game land + inland water
    return G, Galign, ocean_sea, inland


def etopo_mask(lon, lat, et=None):
    if et is None:
        et = np.load(REF + '/etopo_4320.npy')
    EH, EW = et.shape
    u = (lon + 180.0) / 360.0 * (EW - 1)
    v = (90.0 - lat) / 180.0 * (EH - 1)
    return sample_bilinear(et[..., None], u, v)[..., 0] > 0


def coast_pts(mask, step=2):
    m = mask.astype(bool)
    edge = np.zeros_like(m)
    edge[:, :-1] |= m[:, :-1] != m[:, 1:]
    edge[:-1, :] |= m[:-1, :] != m[1:, :]
    edge[:, 1:] |= m[:, 1:] != m[:, :-1]
    edge[1:, :] |= m[1:, :] != m[:-1, :]
    ys, xs = np.nonzero(edge)
    keep = (xs % step == 0) & (ys % step == 0)
    return np.stack([xs[keep], ys[keep]], 1).astype(np.int32)


def nearest_coast_pairs(game_pts, ref_pts, max_dist=20.0, cell=16):
    buckets = {}
    for x, y in ref_pts:
        buckets.setdefault((int(x) // cell, int(y) // cell), []).append((x, y))
    buckets = {k: np.array(v, np.int32) for k, v in buckets.items()}
    out = []
    d2max = max_dist * max_dist
    reach = int(np.ceil(max_dist / cell)) + 1
    for gx, gy in game_pts:
        cx, cy = int(gx) // cell, int(gy) // cell
        bestd = d2max
        best = None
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


def displacement_grid(pairs, W, H, block, min_pts=6, max_shift=12.0):
    nx = int(np.ceil(W / block))
    ny = int(np.ceil(H / block))
    dxg = np.full((ny, nx), np.nan, np.float32)
    dyg = np.full((ny, nx), np.nan, np.float32)
    if len(pairs):
        bx = np.clip((pairs[:, 0] // block).astype(int), 0, nx - 1)
        by = np.clip((pairs[:, 1] // block).astype(int), 0, ny - 1)
        for j in range(ny):
            for i in range(nx):
                m = (bx == i) & (by == j)
                if m.sum() >= min_pts:
                    dx = pairs[m, 2]; dy = pairs[m, 3]
                    mx, my = np.median(dx), np.median(dy)
                    mm = (np.abs(dx - mx) < 3.0) & (np.abs(dy - my) < 3.0)
                    if mm.sum() >= min_pts:
                        dxg[j, i] = np.median(dx[mm])
                        dyg[j, i] = np.median(dy[mm])
    # fill empty cells by neighbour averaging
    for _ in range(80):
        nan = np.isnan(dxg)
        if not nan.any():
            break
        dxx = np.where(nan, 0, dxg); dyy = np.where(nan, 0, dyg)
        ww = (~nan).astype(np.float32)
        sw = box_blur(ww, 1)
        sx = box_blur(dxx, 1); sy = box_blur(dyy, 1)
        fill = nan & (sw > 0.05)
        dxg[fill] = sx[fill] / sw[fill]
        dyg[fill] = sy[fill] / sw[fill]
    dxg = np.nan_to_num(dxg, nan=0.0)
    dyg = np.nan_to_num(dyg, nan=0.0)
    for _ in range(2):
        dxg = box_blur(dxg, 1)
        dyg = box_blur(dyg, 1)
    dxg = np.clip(dxg, -max_shift, max_shift)
    dyg = np.clip(dyg, -max_shift, max_shift)
    return dxg, dyg


def up_block(g, W, H, block):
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


def sample_field(field, xx, yy):
    H, W = field.shape
    return sample_bilinear(field[..., None], np.clip(xx, 0, W - 1.001), np.clip(yy, 0, H - 1.001))[..., 0]


def run(iters=3, blocks=(96, 64, 48), max_dists=(28.0, 20.0, 14.0),
        max_shift=10.0, sigma=300.0, verbose=True):
    P = w.load_controls_unwrapped()
    Pc, res, keep = w.clean_controls(P, max_resid_deg=8.0, verbose=verbose)
    glon, glat, Pc, keep = w.make_warp(sigma=sigma, verbose=verbose)

    G, Galign, ocean_sea, inland = make_masks()
    cols, rows = ZOOMS[3]
    W, H = cols * 32, rows * 32
    lon = w.upsample_field(glon, W, H)
    lat = w.upsample_field(glat, W, H)
    total_dx = np.zeros((H, W), np.float32)
    total_dy = np.zeros((H, W), np.float32)
    xx, yy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    gpts = coast_pts(Galign, step=2)
    if verbose:
        print('inland water frac', float(inland.mean()), 'game coast pts', len(gpts))
    for it in range(iters):
        R = etopo_mask(lon, lat)
        agree = float((Galign == R).mean())
        rpts = coast_pts(R, step=2)
        pairs = nearest_coast_pairs(gpts, rpts, max_dist=max_dists[it])
        if verbose:
            d = np.hypot(pairs[:, 2], pairs[:, 3])
            print(f'iter {it} block {blocks[it]}: agree {agree:.4f} pairs {len(pairs)} '
                  f'med|d| {np.median(d):.2f} p90 {np.percentile(d, 90):.2f}')
        dxg, dyg = displacement_grid(pairs, W, H, blocks[it], min_pts=6, max_shift=max_shift)
        dx = up_block(dxg, W, H, blocks[it])
        dy = up_block(dyg, W, H, blocks[it])
        total_dx += dx
        total_dy += dy
        lon = sample_field(w.upsample_field(glon, W, H), xx + total_dx, yy + total_dy)
        lat = sample_field(w.upsample_field(glat, W, H), xx + total_dx, yy + total_dy)
    R = etopo_mask(lon, lat)
    agree = float((Galign == R).mean())
    if verbose:
        print('final agree', agree, 'max total shift', float(np.abs(total_dx).max()), float(np.abs(total_dy).max()))
    np.save(REF + '/warp_lon_z3.npy', lon.astype(np.float32))
    np.save(REF + '/warp_lat_z3.npy', lat.astype(np.float32))
    np.save(REF + '/warp_shift_dx_z3.npy', total_dx)
    np.save(REF + '/warp_shift_dy_z3.npy', total_dy)
    return lon, lat, total_dx, total_dy, G, Galign, R


if __name__ == '__main__':
    run()
