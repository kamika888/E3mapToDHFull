"""Build the E3-map longitude/latitude warp (pixel -> lon/lat).

Key facts discovered:
- The E3 map is a rectangular, north-up map whose x axis is roughly linear in
  longitude, but the seam is near -173 deg (not -180): longitudes run from about
  -173 to +187.  A few provinces near the right edge have raw longitudes around
  -174..-179 and must be unwrapped (+360) before fitting.
- The map is NOT a single standard projection.  A smooth local-affine fit to
  province city positions (Province.csv City XPos/YPos <-> distances.csv
  Latitude/Longitude) works well, and the smoothness scale (sigma) can be
  reduced to follow regional distortions.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF
from ref_relief import MAP_W, MAP_H, load_controls, ZOOMS
GRID_FULL = 384.0     # node spacing in full-res map pixels (48 zoom-3 px)
SIGMA_FULL = 300.0    # Gaussian weight scale in full-res pixels
SEAM = -173.0         # approximate left-edge longitude of the E3 map


def load_controls_unwrapped(land_only=False):
    P = load_controls()
    lon = P[:, 1].copy()
    x = P[:, 3]
    expect = SEAM + (x / MAP_W) * 360.0
    # unwrap into [expect - 180, expect + 180]
    lon = np.where(lon < expect - 180.0, lon + 360.0, lon)
    lon = np.where(lon > expect + 180.0, lon - 360.0, lon)
    P = P.copy()
    P[:, 1] = lon
    if land_only:
        from preview import load_terrain
        ter = load_terrain()
        keep = np.array([ter.get(int(pid), '') not in ('Ocean', 'River') for pid in P[:, 0]])
        P = P[keep]
    return P


def sample_grid_at(g, x, y, spacing=GRID_FULL):
    gx = np.clip(x / spacing, 0, g.shape[1] - 1.001)
    gy = np.clip(y / spacing, 0, g.shape[0] - 1.001)
    i = np.floor(gx).astype(int); j = np.floor(gy).astype(int)
    fx = gx - i; fy = gy - j
    return (g[j, i] * (1 - fx) * (1 - fy) + g[j, i + 1] * fx * (1 - fy) +
            g[j + 1, i] * (1 - fx) * fy + g[j + 1, i + 1] * fx * fy)


def clean_controls(P, sigma_prior=900.0, max_resid_deg=8.0, verbose=True):
    """Drop control points that disagree strongly with a smooth prior warp.

    This removes clear data errors (mostly sea-zone rows with wrong coordinates)
    without rejecting legitimate high-latitude or coastal cities.
    """
    glon, glat = build_grid(P, sigma=sigma_prior, verbose=False)
    rl = sample_grid_at(glon, P[:, 3], P[:, 4])
    rt = sample_grid_at(glat, P[:, 3], P[:, 4])
    res = np.hypot(rl - P[:, 1], rt - P[:, 2])
    keep = res < max_resid_deg
    if verbose:
        print(f'cleaned controls: kept {int(keep.sum())}/{len(P)}, dropped {int((~keep).sum())} '
              f'(residual > {max_resid_deg} deg)')
    return P[keep], res, keep


def fit_node(x0, y0, P, sigma, min_n=20):
    d2 = (P[:, 3] - x0) ** 2 + (P[:, 4] - y0) ** 2
    sig = sigma
    for _ in range(8):
        w = np.exp(-0.5 * d2 / (sig * sig))
        idx = np.argsort(d2)[:500]
        ww = w[idx]
        sel = ww > 1e-4
        idx = idx[sel]; ww = ww[sel]
        if len(idx) >= min_n:
            break
        sig *= 1.6
    q = P[idx]
    A = np.stack([(q[:, 3] - x0) / 1000.0, (q[:, 4] - y0) / 1000.0, np.ones(len(q))], 1)
    # coarse outlier prefilter to keep the fit well-conditioned at map edges
    keep = np.hypot(q[:, 1] - np.median(q[:, 1]), q[:, 2] - np.median(q[:, 2])) < 12.0
    if keep.sum() < min_n:
        keep = np.ones(len(q), bool)
    for _ in range(4):
        Aw = A[keep] * np.sqrt(ww[keep])[:, None]
        bw = np.sqrt(ww[keep])
        clon = np.linalg.lstsq(Aw, q[keep, 1] * bw, rcond=None)[0]
        clat = np.linalg.lstsq(Aw, q[keep, 2] * bw, rcond=None)[0]
        r = np.hypot(A @ clon - q[:, 1], A @ clat - q[:, 2])
        mad = np.median(r[keep]) + 1e-6
        nk = keep & (r < max(0.4, 3.0 * mad))
        if nk.sum() < min_n:
            break
        keep = nk
    return float(clon[2]), float(clat[2])


def build_grid(P=None, sigma=SIGMA_FULL, spacing=GRID_FULL, verbose=True):
    if P is None:
        P = load_controls_unwrapped()
    nx = int(np.ceil(MAP_W / spacing)) + 1
    ny = int(np.ceil(MAP_H / spacing)) + 1
    glon = np.zeros((ny, nx), np.float32)
    glat = np.zeros((ny, nx), np.float32)
    for j in range(ny):
        y0 = min(j * spacing, MAP_H)
        for i in range(nx):
            x0 = min(i * spacing, MAP_W)
            lo, la = fit_node(x0, y0, P, sigma)
            glon[j, i] = lo; glat[j, i] = la
    if verbose:
        print('grid', glon.shape, 'spacing', spacing, 'sigma', sigma,
              'lon range', float(glon.min()), float(glon.max()),
              'lat range', float(glat.min()), float(glat.max()))
    return glon, glat


def upsample_field(g, W, H, spacing=GRID_FULL):
    ny, nx = g.shape
    xs = np.arange(W, dtype=np.float32) * 8.0 / spacing
    ys = np.arange(H, dtype=np.float32) * 8.0 / spacing
    xs = np.clip(xs, 0, nx - 1.001); ys = np.clip(ys, 0, ny - 1.001)
    x0 = np.floor(xs).astype(int); y0 = np.floor(ys).astype(int)
    x1 = np.minimum(x0 + 1, nx - 1); y1 = np.minimum(y0 + 1, ny - 1)
    fx = (xs - x0)[None, :]; fy = (ys - y0)[:, None]
    return (g[np.ix_(y0, x0)] * (1 - fx) * (1 - fy) + g[np.ix_(y0, x1)] * fx * (1 - fy) +
            g[np.ix_(y1, x0)] * (1 - fx) * fy + g[np.ix_(y1, x1)] * fx * fy)


def sample_equirect(img, lon, lat, lon0=-180.0, lat0=90.0, lon_span=360.0, lat_span=180.0):
    """Bilinear sample an equirectangular image at lon/lat arrays (wrap lon)."""
    H, W = img.shape[:2]
    u = (lon - lon0) / lon_span * W - 0.5
    v = (lat0 - lat) / lat_span * H - 0.5
    v = np.clip(v, 0, H - 1.001)
    u = np.mod(u, W)
    x0 = np.floor(u).astype(np.int32)
    y0 = np.floor(v).astype(np.int32)
    fx = (u - x0)[..., None] if img.ndim == 3 else (u - x0)
    fy = (v - y0)[..., None] if img.ndim == 3 else (v - y0)
    x1 = (x0 + 1) % W
    y1 = np.minimum(y0 + 1, H - 1)
    return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + \
           (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy


def make_warp(sigma=SIGMA_FULL, max_resid_deg=8.0, verbose=True):
    P = load_controls_unwrapped()
    Pc, res, keep = clean_controls(P, max_resid_deg=max_resid_deg, verbose=verbose)
    glon, glat = build_grid(Pc, sigma=sigma, verbose=verbose)
    return glon, glat, Pc, keep


if __name__ == '__main__':
    import time
    sigma = float(sys.argv[1]) if len(sys.argv) > 1 else SIGMA_FULL
    t0 = time.time()
    glon, glat, Pc, keep = make_warp(sigma=sigma)
    print('built in', round(time.time() - t0, 1), 's')
    np.save(os.path.join(REF, 'warp_grid_glon.npy'), glon)
    np.save(os.path.join(REF, 'warp_grid_glat.npy'), glat)
