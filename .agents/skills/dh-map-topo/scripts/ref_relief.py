"""Sample a real topographic raster onto the E3 map (zoom 3) via a control-point warp.

Control points: Province.csv city pixel coords <-> distances.csv lat/lon.
"""
import os
import sys
import csv
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF, ROOT
from preview import load_ramps, load_terrain, ZOOMS, load_lightmap, decode_tile, tile_shade_grid, tile_prov_grid
MAP_W, MAP_H = 29952, 11520
HYP_NPY = os.path.join(REF, 'hyp_4320.npy')


def load_controls():
    rows = list(csv.reader(open(os.path.join(ROOT, 'map', 'Map_3', 'Province.csv'), encoding='utf-8-sig', newline=''), delimiter=';'))
    hdr = rows[0]
    ix, iy = hdr.index('City XPos'), hdr.index('City YPos')
    city = {}
    for r in rows[1:]:
        try:
            pid = int(r[0]); x = float(r[ix]); y = float(r[iy])
        except Exception:
            continue
        if 0 < x < MAP_W and 0 < y < MAP_H:
            city[pid] = (x, y)
    lines = open(os.path.join(ROOT, 'map', 'Map_3', 'distances.csv'), 'rb').read().decode('latin-1').splitlines()
    pts = []
    for ln in lines[2:]:
        p = ln.split(';')
        if len(p) < 3:
            continue
        try:
            lat = float(p[0]); lon = float(p[1]); pid = int(p[2].replace('PROV', ''))
        except Exception:
            continue
        if pid in city and (abs(lat) > 0.01 or abs(lon) > 0.01):
            x, y = city[pid]
            pts.append((pid, lon, lat, x, y))
    return np.array(pts, float)


def design(xn, yn, deg):
    cols = []
    for d in range(deg + 1):
        for i in range(d + 1):
            cols.append((xn ** i) * (yn ** (d - i)))
    return np.stack(cols, 1)


def fit_inverse(deg=5, drop_resid_deg=2.0, verbose=True):
    P = load_controls()
    x = 2.0 * P[:, 3] / MAP_W - 1.0
    y = 2.0 * P[:, 4] / MAP_H - 1.0
    lon, lat = P[:, 1], P[:, 2]
    A = design(x, y, deg)
    keep = np.ones(len(P), bool)
    for it in range(6):
        clon = np.linalg.lstsq(A[keep], lon[keep], rcond=None)[0]
        clat = np.linalg.lstsq(A[keep], lat[keep], rcond=None)[0]
        rlon = np.abs(A @ clon - lon)
        rlat = np.abs(A @ clat - lat)
        r = np.hypot(rlon, rlat)
        keep = r < drop_resid_deg
        if keep.sum() < 1000:
            keep = r < np.percentile(r, 80)
    if verbose:
        print('inverse poly deg', deg, 'kept', keep.sum(), '/', len(P),
              'resid deg mean', r[keep].mean(), 'p90', np.percentile(r[keep], 90))
    return clon, clat, P[keep]


def inverse_lonlat(px, py, clon, clat, deg=5):
    xn = 2.0 * px / MAP_W - 1.0
    yn = 2.0 * py / MAP_H - 1.0
    shp = xn.shape
    xn = xn.ravel(); yn = yn.ravel()
    A = design(xn, yn, deg)
    lon = (A @ clon).reshape(shp)
    lat = (A @ clat).reshape(shp)
    return lon, lat


def load_hyp(path=HYP_NPY):
    return np.load(path)


def sample_bilinear(img, u, v):
    """img HxWxC, u/v pixel coords (x right, y down), wrap x, clamp y."""
    H, W = img.shape[:2]
    u = np.mod(u, W)
    v = np.clip(v, 0, H - 1.001)
    x0 = np.floor(u).astype(np.int32)
    y0 = np.floor(v).astype(np.int32)
    fx = (u - x0)[..., None]
    fy = (v - y0)[..., None]
    x1 = (x0 + 1) % W
    y1 = np.minimum(y0 + 1, H - 1)
    # account for wrap: if x0 == W-1, x1=0 and fx stays small; use local offset
    a = img[y0, x0].astype(np.float32)
    b = img[y0, x1].astype(np.float32)
    c = img[y1, x0].astype(np.float32)
    d = img[y1, x1].astype(np.float32)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def ref_sample_zoom3(deg=5, ref_path=HYP_NPY, **fit_kw):
    clon, clat, _ = fit_inverse(deg, **fit_kw)
    cols, rows = ZOOMS[3]
    W, H = cols * 32, rows * 32
    xs = (np.arange(W) + 0.5) * 8.0
    ys = (np.arange(H) + 0.5) * 8.0
    px, py = np.meshgrid(xs, ys)
    lon, lat = inverse_lonlat(px, py, clon, clat, deg)
    hyp = load_hyp(ref_path)
    RH, RW = hyp.shape[:2]
    u = (lon + 180.0) / 360.0 * RW - 0.5
    v = (90.0 - lat) / 180.0 * RH - 0.5
    rgb = sample_bilinear(hyp, u, v)
    return rgb, lon, lat


def ref_landmask(rgb):
    """Classify Natural Earth raster water pixels (ocean/lakes) from color."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    water = (b - g > 18) & (g - r > 18)
    return ~water


if __name__ == '__main__':
    for deg in (3, 4, 5, 6):
        fit_inverse(deg)
