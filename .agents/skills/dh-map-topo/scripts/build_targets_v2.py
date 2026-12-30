"""Build native-resolution ETOPO1 relief targets for zoom 3, 2 and 1.

- Elevation source: native 1-arcmin ETOPO1 ice-surface grid (no downsampling).
- Hillshade computed per zoom at pixel spacing, with masked land gradients.
- Low-frequency base:
    zoom 3: masked low-pass of original decoded shade (radius 20 px)
    zoom 2: masked low-pass of original decoded shade (radius 10 px)
    zoom 1: constant background (no low-pass field in the original zoom-1 map)
  This keeps the original desert glow and regional shading while replacing the
  fine relief with ETOPO1.
"""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from _paths import OUT, REF
from preview import ZOOMS, load_terrain, load_ramps
from build_etopo_relief import sample_etopo, fill_neighbors
from register_ref import box_blur, game_land_mask
BIN = REF + '/etopo1_ice_g_i2.bin'
NR, NC = 10801, 21601
BIN2022 = REF + '/etopo2022_15s.bin'
NR2022, NC2022 = 43200, 86400

terr = load_terrain()
SEA = set(p for p, t in terr.items() if t in ('Ocean', 'River'))
MAXP = 8021


def load_etopo1():
    return np.fromfile(BIN, dtype='<i2').reshape(NR, NC)


def load_etopo2022():
    return np.memmap(BIN2022, dtype='<i2', mode='r', shape=(NR2022, NC2022))


def sample_etopo2022(lon, lat, et):
    """Bilinear sample of the ETOPO 2022 15s mosaic (pixel-centre convention)."""
    EH, EW = et.shape
    lon64 = lon.astype(np.float64); lat64 = lat.astype(np.float64)
    u = np.mod(((lon64 + 180.0) % 360.0) / 360.0 * EW - 0.5, EW)
    v = np.clip((90.0 - np.clip(lat64, -90.0, 90.0)) / 180.0 * EH - 0.5, 0.0, EH - 1.0001)
    x0 = np.clip(np.floor(u).astype(np.int32), 0, EW - 1)
    y0 = np.clip(np.floor(v).astype(np.int32), 0, EH - 2)
    fx = np.clip(u - x0, 0.0, 1.0).astype(np.float32)
    fy = np.clip(v - y0, 0.0, 1.0).astype(np.float32)
    x1 = (x0 + 1) % EW; y1 = y0 + 1
    a = et[y0, x0].astype(np.float32); b = et[y0, x1].astype(np.float32)
    c = et[y1, x0].astype(np.float32); d = et[y1, x1].astype(np.float32)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def land_mask_from(prov):
    return (prov <= MAXP) & ~np.isin(prov, np.fromiter(SEA, dtype=prov.dtype))


def masked_blur(a, land, rad):
    m = land.astype(np.float32)
    w = np.maximum(box_blur(m, rad), 1e-4)
    return box_blur(a * m, rad) / w


def upsample_indices(n_src, n_dst, factor):
    jc = (np.arange(n_dst, dtype=np.float32) + 0.5) / factor - 0.5
    x0 = np.clip(np.floor(jc).astype(np.int32), 0, n_src - 1)
    x1 = np.clip(x0 + 1, 0, n_src - 1)
    fx = (jc - x0).astype(np.float32)
    return x0, x1, fx


class WarpSampler:
    """Bilinear upsample of the zoom-3 warp to another zoom's pixel grid."""
    def __init__(self, factor, H, W, lon_path=None, lat_path=None):
        self.factor = factor
        self.H, self.W = H, W
        self.lon3 = np.load(lon_path or (REF + '/warp_lon_z3.npy')).astype(np.float32)
        self.lat3 = np.load(lat_path or (REF + '/warp_lat_z3.npy')).astype(np.float32)
        self.H3, self.W3 = self.lon3.shape
        self.x0, self.x1, self.fx = upsample_indices(self.W3, W, factor)

    def band(self, ya, yb):
        """Rows [ya, yb) (may extend outside 0..H; clamped)."""
        ya = max(0, ya); yb = min(self.H, yb)
        ic = (np.arange(ya, yb, dtype=np.float32) + 0.5) / self.factor - 0.5
        y0 = np.clip(np.floor(ic).astype(np.int32), 0, self.H3 - 1)
        y1 = np.clip(y0 + 1, 0, self.H3 - 1)
        fy = (ic - y0).astype(np.float32)[:, None]
        x0 = self.x0; x1 = self.x1
        fx = self.fx[None, :]
        lon = ((self.lon3[np.ix_(y0, x0)] * (1 - fx) + self.lon3[np.ix_(y0, x1)] * fx) * (1 - fy) +
               (self.lon3[np.ix_(y1, x0)] * (1 - fx) + self.lon3[np.ix_(y1, x1)] * fx) * fy)
        lat = ((self.lat3[np.ix_(y0, x0)] * (1 - fx) + self.lat3[np.ix_(y0, x1)] * fx) * (1 - fy) +
               (self.lat3[np.ix_(y1, x0)] * (1 - fx) + self.lat3[np.ix_(y1, x1)] * fx) * fy)
        return ya, lon, lat


def hillshade_band(E, land, lon, lat, ve, alt, az=315.0):
    """E/land/lon/lat: band with 1-px halo rows; returns hillshade for interior rows."""
    dlon_dx = np.gradient(lon.astype(np.float32), axis=1)
    dlat_dy = np.gradient(lat.astype(np.float32), axis=0)
    dxm = np.maximum(np.abs(dlon_dx) * 111320.0 * np.cos(np.radians(lat)), 1000.0)
    dym = np.maximum(np.abs(dlat_dy) * 111320.0, 1000.0)
    # masked gradients: central difference when both neighbours are land,
    # otherwise a proper one-sided difference against the current pixel
    # (never treat the sea neighbour as elevation 0, which created a false
    # cliff rim along every coast)
    E0 = np.where(land, E, 0.0).astype(np.float32)
    L = land.astype(np.float32)
    Er = np.roll(E0, -1, axis=1); Lr = np.roll(L, -1, axis=1)
    El = np.roll(E0, 1, axis=1); Ll = np.roll(L, 1, axis=1)
    Lr[:, -1] = 0; Ll[:, 0] = 0
    both = (Lr > 0) & (Ll > 0)
    onlyr = (Lr > 0) & ~both
    onlyl = (Ll > 0) & ~both
    numx = np.where(both, Er - El, np.where(onlyr, Er - E0, np.where(onlyl, E0 - El, 0.0)))
    denx = np.where(both, 2.0 * dxm, np.where(onlyr | onlyl, dxm, 1e9))
    dzdx = numx / denx
    Ed = np.roll(E0, -1, axis=0); Ld = np.roll(L, -1, axis=0)
    Eu = np.roll(E0, 1, axis=0); Lu = np.roll(L, 1, axis=0)
    Ld[-1, :] = 0; Lu[0, :] = 0
    bothy = (Ld > 0) & (Lu > 0)
    onlyd = (Ld > 0) & ~bothy
    onlyu = (Lu > 0) & ~bothy
    numy = np.where(bothy, Ed - Eu, np.where(onlyd, Ed - E0, np.where(onlyu, E0 - Eu, 0.0)))
    deny = np.where(bothy, 2.0 * dym, np.where(onlyd | onlyu, dym, 1e9))
    dzdy = numy / deny
    zx = dzdx * ve; zy = dzdy * ve
    a = np.radians(az); b = np.radians(alt)
    lx = np.sin(a) * np.cos(b); ly = -np.cos(a) * np.cos(b); lz = np.sin(b)
    norm = np.sqrt(zx * zx + zy * zy + 1.0)
    dot = (-zx * lx - zy * ly + lz) / norm
    hs = dot / lz
    return hs[1:-1].astype(np.float32)


def _shift(a, dy, dx):
    """Shift array by (dy, dx) with zero fill (no wrap)."""
    out = np.zeros_like(a)
    ys0 = slice(max(0, -dy), min(a.shape[0], a.shape[0] - dy))
    ys1 = slice(max(0, dy), min(a.shape[0], a.shape[0] + dy))
    xs0 = slice(max(0, -dx), min(a.shape[1], a.shape[1] - dx))
    xs1 = slice(max(0, dx), min(a.shape[1], a.shape[1] + dx))
    out[ys1, xs1] = a[ys0, xs0]
    return out


def reflect_coastal_elevation(E, land, lon, lat, et, iters=36, sampler=sample_etopo):
    """Fill ETOPO-sea pixels that are game land by mirroring the nearest real
    coastal elevation across the ETOPO shoreline.  This keeps terrain texture
    continuous up to the game coastline where the two coastlines differ."""
    need = land & ~(E > 0)
    if not need.any():
        return E
    filled = E > 0
    offx = np.zeros(E.shape, np.float32)
    offy = np.zeros(E.shape, np.float32)
    for _ in range(iters):
        if not (need & ~filled).any():
            break
        new_filled = filled.copy()
        for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0),
                       (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sk = _shift(filled, dy, dx)
            take = need & ~new_filled & sk
            if take.any():
                offx[take] = _shift(offx, dy, dx)[take] - dx
                offy[take] = _shift(offy, dy, dx)[take] - dy
                new_filled |= take
        if (new_filled == filled).all():
            break
        filled = new_filled
    take = need & filled
    if not take.any():
        return E
    lonf = lon.astype(np.float32); latf = lat.astype(np.float32)
    glx = np.gradient(lonf, axis=1); gly = np.gradient(lonf, axis=0)
    alx = np.gradient(latf, axis=1); aly = np.gradient(latf, axis=0)
    lon_ref = lon + 2.0 * (offx * glx + offy * gly)
    lat_ref = lat + 2.0 * (offx * alx + offy * aly)
    Er = sampler(lon_ref, lat_ref, et)
    out = E.copy()
    out[take] = Er[take]
    return out


def fill_local(t, valid, base, iters=40):
    """Fill invalid pixels with the local relief detail from the nearest valid
    pixel (base + copied detail), so coastal mismatch bands keep texture
    instead of becoming flat smears."""
    d = np.where(valid, t - base, 0.0).astype(np.float32)
    ok = valid.copy()
    for _ in range(iters):
        if ok.all():
            break
        new_ok = ok.copy()
        for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sk = _shift(ok, dy, dx)
            fill = (~new_ok) & sk
            if fill.any():
                d[fill] = _shift(d, dy, dx)[fill]
                new_ok |= fill
        if (new_ok == ok).all():
            break
        ok = new_ok
    return (base + d).astype(np.float32)


def build_target(z, base_arr, params, desired_mean=None, chunk=192, halo=12,
                 warp_lon=None, warp_lat=None, dem='etopo1'):
    """base_arr: full-map float32 low-frequency base (or scalar)."""
    cols, rows = ZOOMS[z]
    H, W = rows * 32, cols * 32
    factor = 2 ** (3 - z)
    ws = WarpSampler(factor, H, W, warp_lon, warp_lat)
    if dem == 'etopo2022':
        et = load_etopo2022()
        sampler = sample_etopo2022
    else:
        et = load_etopo1()
        sampler = sample_etopo
    if z == 3:
        prov = np.load(OUT + '/z3_cache.npz')['prov']
    else:
        prov = np.load(OUT + f'/ref/prov_orig_z{z}.npy', mmap_mode='r')
    target = np.zeros((H, W), np.uint8)
    t0 = time.time()
    land_full_sum = 0
    valid_sum = 0
    land_val_sum = 0
    for y0 in range(0, H, chunk):
        y1 = min(H, y0 + chunk)
        # halo rows for hillshade and diffusion
        hb0 = max(0, y0 - halo)
        hb1 = min(H, y1 + halo)
        nb = hb1 - hb0
        # rows with one extra halo row on each side (clamped at map edges)
        wb0 = max(0, hb0 - 1)
        wb1 = min(H, hb1 + 1)
        ya, lon, lat = ws.band(wb0, wb1)
        E = sampler(lon, lat, et)
        land = land_mask_from(np.asarray(prov[ya:ya + lon.shape[0]]))
        if hb0 == 0:
            lon = np.vstack([lon[:1], lon]); lat = np.vstack([lat[:1], lat])
            E = np.vstack([E[:1], E]); land = np.vstack([land[:1], land])
        if hb1 == H:
            lon = np.vstack([lon, lon[-1:]]); lat = np.vstack([lat, lat[-1:]])
            E = np.vstack([E, E[-1:]]); land = np.vstack([land, land[-1:]])
        E = reflect_coastal_elevation(E, land, lon, lat, et, sampler=sampler)
        hs = hillshade_band(E, E > 0, lon, lat, params['ve'], params['alt'])
        hs = hs[:nb]
        E_s = E[1:1 + nb]
        land_s = land[1:1 + nb]
        refland_s = E_s > 0
        gy0 = hb0
        if np.isscalar(base_arr):
            base = np.full(hs.shape, float(base_arr), np.float32)
        else:
            base = base_arr[gy0:gy0 + hs.shape[0]]
        rel = 1.0 - np.clip(hs, -0.1, 1.8)
        elev_n = np.clip(E_s / 3500.0, 0.0, 1.3)
        shade = base + params['k_rel'] * rel - params['k_elev'] * elev_n
        valid = land_s & refland_s
        shade = fill_local(shade, valid, base, iters=60)
        # crop to interior y0..y1
        c0 = y0 - gy0; c1 = c0 + (y1 - y0)
        target[y0:y1] = np.clip(np.rint(shade[c0:c1]), 0, 63).astype(np.uint8)
        land_c = land_s[c0:c1]
        land_full_sum += int(land_c.sum())
        valid_sum += int(valid[c0:c1].sum())
        land_val_sum += int(target[y0:y1][land_c].astype(np.int64).sum())
        if y0 % (chunk * 8) == 0:
            print(f'z{z} rows {y0}/{H} t={time.time()-t0:.0f}s', flush=True)
    land_mean = land_val_sum / max(land_full_sum, 1)
    if desired_mean is not None:
        shift = land_mean - desired_mean
        if abs(shift) > 0.05:
            target = np.clip(np.rint(target.astype(np.float32) - shift), 0, 63).astype(np.uint8)
            land_mean -= shift
            print(f'z{z} centered by {-shift:+.2f}', flush=True)
    print(f'z{z} built {target.shape} valid land frac {valid_sum / max(land_full_sum,1):.4f} '
          f'land mean {land_mean:.2f} in {time.time()-t0:.0f}s', flush=True)
    return target


def render_target(z, target, out_prefix, old_shade=None):
    cols, rows = ZOOMS[z]
    H, W = rows * 32, cols * 32
    if z == 3:
        prov = np.load(OUT + '/z3_cache.npz')['prov']
    else:
        prov = np.asarray(np.load(OUT + f'/ref/prov_orig_z{z}.npy', mmap_mode='r'))
    sea = np.isin(prov, np.fromiter(SEA, dtype=prov.dtype))
    luts, _ = load_ramps()
    shi = target
    img = luts[2][shi].copy()
    img[sea] = luts[23][shi][sea]
    im = Image.fromarray(img)
    im.save(OUT + f'/{out_prefix}_world.png')
    im.resize((1872, 720), Image.LANCZOS).save(OUT + f'/{out_prefix}_world_small.jpg', quality=90)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    warp_lon = sys.argv[2] if len(sys.argv) > 2 else None
    warp_lat = sys.argv[3] if len(sys.argv) > 3 else None
    suffix = sys.argv[4] if len(sys.argv) > 4 else 'v2'
    params = {
        3: dict(ve=48.0, alt=40.0, k_rel=20.0, k_elev=1.5),
        2: dict(ve=32.0, alt=42.0, k_rel=16.0, k_elev=1.5),
        # v7: zoom 1 intermediate between old zoom 1 (now used at zoom 0)
        # and zoom 2: mean of ve/alt/k_rel/k_elev.
        1: dict(ve=26.0, alt=43.5, k_rel=13.5, k_elev=1.05),
        # v7: zoom 0 uses the previous zoom-1 relief style, sampled from
        # the 15 arc-second ETOPO 2022 source (base constant 5.5 like zoom 1).
        0: dict(ve=20.0, alt=45.0, k_rel=11.0, k_elev=0.6),
    }
    # ---- zoom 3 base: masked low-pass of original decoded shade
    if which in ('all', '3'):
        d3 = np.load(OUT + '/z3_cache.npz')
        prov3 = d3['prov']
        land3 = land_mask_from(prov3)
        old3 = np.load(REF + '/decoded_orig_z3.npy').astype(np.float32)
        base3 = masked_blur(old3, land3, 20)
        np.save(REF + '/old_lp_z3.npy', base3)
        t3 = build_target(3, base3, params[3], desired_mean=float(base3[land3].mean()),
                          warp_lon=warp_lon, warp_lat=warp_lat)
        np.save(REF + f'/target_{suffix}_z3.npy', t3)
        render_target(3, t3, f'{suffix}_z3')
        print('z3 target mean/std land',
              round(float(t3[land3].mean()), 2), round(float(t3[land3].std()), 2), flush=True)
    # ---- zoom 2 base: masked low-pass of original decoded shade (radius 10)
    if which in ('all', '2'):
        prov2 = np.asarray(np.load(REF + '/prov_orig_z2.npy', mmap_mode='r'))
        sea2 = np.isin(prov2, np.fromiter(SEA, dtype=prov2.dtype))
        land2 = (prov2 <= MAXP) & ~sea2
        old2 = np.load(REF + '/decoded_orig_z2.npy').astype(np.float32)
        base2 = masked_blur(old2, land2, 10)
        np.save(REF + '/old_lp_z2.npy', base2)
        del old2
        t2 = build_target(2, base2, params[2], desired_mean=float(base2[land2].mean()),
                          warp_lon=warp_lon, warp_lat=warp_lat)
        np.save(REF + f'/target_{suffix}_z2.npy', t2)
        render_target(2, t2, f'{suffix}_z2')
        print('z2 target mean/std land',
              round(float(t2[land2].mean()), 2), round(float(t2[land2].std()), 2), flush=True)
    # ---- zoom 1: constant base
    if which in ('all', '1'):
        t1 = build_target(1, 5.5, params[1], desired_mean=5.5,
                          warp_lon=warp_lon, warp_lat=warp_lat)
        np.save(REF + f'/target_{suffix}_z1.npy', t1)
        print('z1 target land mean/std',
              round(float(t1.mean()), 2), round(float(t1.std()), 2), flush=True)
    # ---- zoom 0: constant base, same relief style as old zoom 1, ETOPO 2022 15s
    if which in ('all', '0'):
        t0 = build_target(0, 5.5, params[0], desired_mean=5.5,
                          warp_lon=warp_lon, warp_lat=warp_lat, dem='etopo2022')
        np.save(REF + f'/target_{suffix}_z0.npy', t0)
        print('z0 target land mean/std',
              round(float(t0.mean()), 2), round(float(t0.std()), 2), flush=True)


if __name__ == '__main__':
    main()
