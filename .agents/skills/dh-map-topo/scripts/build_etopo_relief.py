"""ETOPO1 sampling helpers for the dh-map-topo relief pipeline.

sample_etopo() is used by build_targets_v2.py, make_warp_v5.py and diag_align.py.
It samples data/ref/etopo1_ice_g_i2.bin by default.  The legacy main() below
built experimental Natural Earth aridity variants and is not part of the
current workflow.

Shade semantics: 0 = light, 63 = dark.  Sea pixels keep the original shade.
"""
import os
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF
from register_ref import game_land_mask, box_blur
from preview import load_ramps, ZOOMS

ET_PATH = os.path.join(REF, 'etopo1_ice_g_i2.bin')


def fill_neighbors(a, valid, iters=16):
    out = a.copy()
    ok = valid.copy()
    for _ in range(iters):
        if ok.all():
            break
        s = np.zeros_like(out); c = np.zeros_like(out)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sv = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            sk = np.roll(np.roll(ok, dy, axis=0), dx, axis=1)
            s += np.where(sk, sv, 0); c += sk
        fill = (~ok) & (c > 0)
        out[fill] = s[fill] / c[fill]
        ok |= fill
    return out, ok


def sample_etopo(lon, lat, et=None):
    if et is None:
        et = np.memmap(ET_PATH, dtype='<i2', mode='r', shape=(10801, 21601))
    EH, EW = et.shape
    u = ((lon + 180.0) % 360.0) / 360.0 * (EW - 1)
    # lat is within [-90, 90]
    v = (90.0 - np.clip(lat, -90.0, 90.0)) / 180.0 * (EH - 1)
    x0 = np.floor(u).astype(np.int32); y0 = np.floor(v).astype(np.int32)
    fx = u - x0; fy = v - y0
    x1 = (x0 + 1) % EW; y1 = np.minimum(y0 + 1, EH - 1)
    a = et[y0, x0].astype(np.float32); b = et[y0, x1].astype(np.float32)
    c = et[y1, x0].astype(np.float32); d = et[y1, x1].astype(np.float32)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def sample_equirect_rgb(img, lon, lat):
    H, W = img.shape[:2]
    u = ((lon + 180.0) % 360.0) / 360.0 * W - 0.5
    v = (90.0 - np.clip(lat, -90, 90)) / 180.0 * H - 0.5
    v = np.clip(v, 0, H - 1.001)
    u = np.mod(u, W)
    x0 = np.floor(u).astype(np.int32); y0 = np.floor(v).astype(np.int32)
    fx = (u - x0)[..., None]; fy = (v - y0)[..., None]
    x1 = (x0 + 1) % W; y1 = np.minimum(y0 + 1, H - 1)
    return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + \
           (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy


def masked_grad(E, land, dxm, dym):
    """Central/one-sided gradient of E using only land neighbours."""
    E = np.where(land, E, 0.0).astype(np.float32)
    L = land.astype(np.float32)
    # x direction
    Er = np.roll(E, -1, axis=1); Lr = np.roll(L, -1, axis=1)
    El = np.roll(E, 1, axis=1); Ll = np.roll(L, 1, axis=1)
    # invalidate wrap columns
    Lr[:, -1] = 0; Ll[:, 0] = 0
    numx = Er * Lr - El * Ll
    denx = (Lr + Ll) * dxm
    dzdx = np.where(denx > 0, numx / np.maximum(denx, 1e-6), 0.0)
    Ed = np.roll(E, -1, axis=0); Ld = np.roll(L, -1, axis=0)
    Eu = np.roll(E, 1, axis=0); Lu = np.roll(L, 1, axis=0)
    Ld[-1, :] = 0; Lu[0, :] = 0
    numy = Ed * Ld - Eu * Lu
    deny = (Ld + Lu) * dym
    dzdy = np.where(deny > 0, numy / np.maximum(deny, 1e-6), 0.0)
    return dzdx, dzdy


def hillshade(E, land, lon, lat, ve=8.0, az=315.0, alt=45.0):
    """Return normalised hillshade (flat terrain = 1.0)."""
    # local metric per zoom-3 pixel
    dlon_dx = np.gradient(lon.astype(np.float32), axis=1)   # deg / px
    dlat_dy = np.gradient(lat.astype(np.float32), axis=0)   # deg / px (negative going down)
    dxm = np.maximum(np.abs(dlon_dx) * 111320.0 * np.cos(np.radians(lat)), 1000.0)
    dym = np.maximum(np.abs(dlat_dy) * 111320.0, 1000.0)
    dzdx, dzdy = masked_grad(E, land, dxm, dym)
    zx = dzdx * ve
    zy = dzdy * ve
    a = np.radians(az); b = np.radians(alt)
    lx = np.sin(a) * np.cos(b)
    ly = -np.cos(a) * np.cos(b)   # y points south; north is -y
    lz = np.sin(b)
    norm = np.sqrt(zx * zx + zy * zy + 1.0)
    dot = (-zx * lx - zy * ly + lz) / norm
    hs = dot / lz
    return hs.astype(np.float32), dzdx, dzdy


def build_shade(E, lon, lat, land, refland, rgb_arid, orig_shade, G,
                ve=8.0, az=315.0, alt=45.0,
                base=24.0, k_rel=16.0, k_arid=9.0, k_elev=2.0,
                hs_lo=-0.1, hs_hi=1.8, smooth_arid=4, elev_scale=3500.0):
    hs, dzdx, dzdy = hillshade(E, refland, lon, lat, ve=ve, az=az, alt=alt)
    m = (land & refland).astype(np.float32)

    def mblur(a, rad):
        if rad <= 0:
            return a
        wgt = np.maximum(box_blur(m, rad), 1e-4)
        return box_blur(a * m, rad) / wgt

    r, g, b = rgb_arid[..., 0], rgb_arid[..., 1], rgb_arid[..., 2]
    warm = r - b
    warm_s = mblur(warm, smooth_arid)
    arid = np.clip((warm_s - 5.0) / 25.0, 0.0, 1.3)
    arid = mblur(arid, 2)
    hs_c = np.clip(hs, hs_lo, hs_hi)
    elev_n = np.clip(E / elev_scale, 0.0, 1.3)
    shade = base + k_rel * (1.0 - hs_c) - k_arid * arid - k_elev * elev_n
    return shade, hs, dzdx, dzdy


def preview(shade, sea, out_path, crop=None, scale=1):
    luts, _ = load_ramps()
    shi = np.clip(np.rint(shade), 0, 63).astype(np.uint8)
    img = luts[2][shi].copy()
    img[sea] = luts[23][shi][sea]
    if crop is not None:
        x0, x1, y0, y1 = crop
        img = img[y0:y1, x0:x1]
    if scale != 1:
        img = np.asarray(Image.fromarray(img).resize((img.shape[1] * scale, img.shape[0] * scale), Image.NEAREST))
    Image.fromarray(img).save(out_path)


def load_all():
    lon = np.load(REF + '/warp_lon_z3.npy').astype(np.float32)
    lat = np.load(REF + '/warp_lat_z3.npy').astype(np.float32)
    d = np.load(OUT + '/z3_cache.npz')
    orig_shade = d['shade'].astype(np.float32)
    prov = d['prov']
    G = game_land_mask(prov)
    land = G
    et = np.load(ET_PATH)
    E = sample_etopo(lon, lat, et)
    refland = E > 0
    hyp = np.load(REF + '/hyp_4320.npy')
    rgb_arid = sample_equirect_rgb(hyp, lon, lat)
    return lon, lat, orig_shade, prov, G, E, refland, rgb_arid


def main():
    lon, lat, orig_shade, prov, G, E, refland, rgb_arid = load_all()
    sea = ~G
    valid = G & refland
    variants = {
        'et_a': dict(ve=6.0, alt=50.0, base=24.0, k_rel=14.0, k_arid=8.0, k_elev=1.5),
        'et_b': dict(ve=12.0, alt=45.0, base=24.0, k_rel=20.0, k_arid=10.0, k_elev=2.5),
        'et_c': dict(ve=22.0, alt=40.0, base=24.0, k_rel=26.0, k_arid=12.0, k_elev=3.5),
    }
    for name, kw in variants.items():
        sh, hs, dzdx, dzdy = build_shade(E, lon, lat, G, refland, rgb_arid, orig_shade, G, **kw)
        sh, ok = fill_neighbors(sh, valid)
        sh = np.where(ok, sh, orig_shade)
        sh = np.where(sea, orig_shade, sh)
        sh = np.clip(sh, 3, 55)
        np.save(REF + f'/shade_{name}_z3.npy', sh.astype(np.float32))
        preview(sh, sea, REF + f'/preview_{name}_world.jpg')
        im = Image.open(REF + f'/preview_{name}_world.jpg')
        im.resize((1872, 720), Image.LANCZOS).save(REF + f'/preview_{name}_world_small.jpg', quality=88)
        preview(sh, sea, REF + f'/preview_{name}_europe.png', crop=(1760, 2560, 96, 640))
        preview(sh, sea, REF + f'/preview_{name}_centralasia.png', crop=(2300, 3150, 320, 680))
        preview(sh, sea, REF + f'/preview_{name}_alps.png', crop=(1920, 2240, 272, 464), scale=3)
        preview(sh, sea, REF + f'/preview_{name}_scand.png', crop=(1820, 2250, 0, 300), scale=2)
        m = G & refland
        print(name, 'land mean/std', round(float(sh[m].mean()), 2), round(float(sh[m].std()), 2),
              'min/max', round(float(sh[m].min()), 1), round(float(sh[m].max()), 1),
              'hs p5/p95', round(float(np.percentile(hs[m], 5)), 2), round(float(np.percentile(hs[m], 95)), 2),
              'valid frac', round(float(valid.sum()) / float(G.sum()), 4))


if __name__ == '__main__':
    main()
