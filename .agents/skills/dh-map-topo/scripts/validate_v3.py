"""Validate rebuilt ETOPO lightmaps for a target suffix and render decoded previews."""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from _paths import OUT, REF
from lightmap_codec import load_lightmap, decode_tile, ZOOMS
from decode_global import decode_world_shade
from preview import load_ramps, load_terrain
suffix = sys.argv[1] if len(sys.argv) > 1 else 'v3'
w3 = np.load(REF + '/warp_blend_v3.npy')
terr = load_terrain()
SEA = set(p for p, t in terr.items() if t in ('Ocean', 'River'))
SEA_IDS = np.fromiter(SEA, dtype=np.int32)
luts, _ = load_ramps()

for z in (3, 2, 1):
    path = OUT + f'/variants/lightmap{z + 1}_etopo_{suffix}.tbl'
    v2path = OUT + f'/backup/lightmap{z + 1}_v2.tbl'
    orig = OUT + f'/backup/lightmap{z + 1}_orig.tbl'
    cols, rows = ZOOMS[z]
    n = cols * rows
    raw = open(path, 'rb').read()
    raw2 = open(v2path, 'rb').read()
    orig_raw = open(orig, 'rb').read()
    offs = np.frombuffer(raw[:4 * n], dtype='<u4')
    offs2 = np.frombuffer(raw2[:4 * n], dtype='<u4')
    header_len = 4 * n + 4
    size = int(np.frombuffer(raw[4 * n:header_len], dtype='<u4')[0])
    size2 = int(np.frombuffer(raw2[4 * n:header_len], dtype='<u4')[0])
    osize = int(np.frombuffer(orig_raw[4 * n:header_len], dtype='<u4')[0])
    trailing = raw[header_len + size:]
    otrailing = orig_raw[header_len + osize:]
    assert trailing == otrailing, 'trailing mismatch'
    assert header_len + size == len(raw) - len(trailing)
    assert offs[0] == 0
    assert offs[-1] + (len(raw) - len(trailing) - header_len - int(offs[-1])) == size
    bad = 0; nleaves = 0; maxidxbad = 0; diff_tiles = 0; diff_outside = 0
    factor = 2 ** (3 - z)
    for t in range(n):
        s = int(offs[t]); e = int(offs[t + 1]) if t + 1 < n else size
        rec = raw[header_len + s:header_len + e]
        s2 = int(offs2[t]); e2 = int(offs2[t + 1]) if t + 1 < n else size2
        rec2 = raw2[header_len + s2:header_len + e2]
        if rec != rec2:
            diff_tiles += 1
            # tile footprint in z3 pixels: tile tx,ty; z3 tile = 32/factor
            tx = t % cols; ty = t // cols
            tz = max(1, 32 // factor)
            x0 = tx * tz; y0 = ty * tz; x1 = min(w3.shape[1], x0 + tz); y1 = min(w3.shape[0], y0 + tz)
            if w3[y0:y1, x0:x1].max() == 0:
                # check 1-tile margin (fill_local/diffusion) too
                mx0 = max(0, x0 - tz); my0 = max(0, y0 - tz)
                mx1 = min(w3.shape[1], x1 + tz); my1 = min(w3.shape[0], y1 + tz)
                if w3[my0:my1, mx0:mx1].max() == 0:
                    diff_outside += 1
        tile = decode_tile(rec)
        N = len(tile.header_entries); L = len(tile.covers)
        nleaves += L
        if any(c[3] >= N for c in tile.covers):
            maxidxbad += 1
        hlen = len(tile.header_entries) * 2
        shade_n = ((L + 3) // 4) * 3
        if len(rec) < hlen + shade_n:
            bad += 1
    print(f'--- z{z}: file {len(raw)} (v2 {len(raw2)}, orig {len(orig_raw)}) data {size} (v2 {size2}, orig {osize}) '
          f'tiles {n} leaves {nleaves} badlen {bad} badidx {maxidxbad} trailing {len(trailing)} preserved | '
          f'tiles differing from v2: {diff_tiles}; differing far outside mask: {diff_outside}', flush=True)
    assert bad == 0 and maxidxbad == 0

    sh_new, _ = decode_world_shade(path, z)
    sh_old, _ = decode_world_shade(orig, z)
    if z == 3:
        prov = np.load(OUT + '/z3_cache.npz')['prov']
    else:
        prov = np.asarray(np.load(REF + f'/prov_orig_z{z}.npy', mmap_mode='r'))
    sea = np.isin(prov, SEA_IDS)
    land = (prov <= 8021) & ~sea
    pseudo = prov > 8021
    d = np.abs(sh_new - sh_old)
    print(f'  decoded vs orig: land old {sh_old[land].mean():.2f}/{sh_old[land].std():.2f} '
          f'new {sh_new[land].mean():.2f}/{sh_new[land].std():.2f} | '
          f'sea diff mean {d[sea].mean():.4f} max {d[sea].max():.2f} frac>0.5 {(d[sea]>0.5).mean():.4f} | '
          f'pseudo diff mean {d[pseudo].mean() if pseudo.any() else 0:.4f} max {d[pseudo].max() if pseudo.any() else 0:.2f}',
          flush=True)
    shi = np.clip(np.rint(sh_new), 0, 63).astype(np.uint8)
    col = np.full(prov.shape, 2, np.uint8)
    col[sea] = 23; col[pseudo] = 25
    img = np.empty((prov.shape[0], prov.shape[1], 3), np.uint8)
    for ci in np.unique(col):
        m = col == ci
        img[m] = luts[int(ci)][shi[m]]
    im = Image.fromarray(img)
    if z == 3:
        im.resize((1872, 720), Image.LANCZOS).save(OUT + f'/v3_z3_world_small.jpg', quality=90)
        crops = {
            'ne_sib': (3300, 0, 3744, 420),
            'sib_wide': (2300, 0, 3744, 430),
            'greenland': (1180, 0, 1780, 400),
            'iceland': (1540, 20, 1800, 180),
            'ural': (2250, 0, 2750, 300),
            'kola': (1950, 0, 2300, 300),
            'alps': (1900, 260, 2260, 470),
            'casia': (2250, 270, 2850, 560),
            'canada': (350, 0, 1150, 380),
        }
        for nm, b in crops.items():
            c = im.crop(b)
            c.save(OUT + f'/v3_z3_{nm}.png')
    elif z == 2:
        im.resize((1872, 720), Image.LANCZOS).save(OUT + f'/v3_z2_world_small.jpg', quality=90)
        im.crop((2400, 0, 3600, 1000)).save(OUT + f'/v3_z2_green.png')
        im.crop((6300, 0, 7488, 900)).save(OUT + f'/v3_z2_ne_sib.png')
    else:
        im.resize((1872, 720), Image.LANCZOS).save(OUT + f'/v3_z1_world_small.jpg', quality=90)
        im.crop((6600, 0, 7488, 800)).save(OUT + f'/v3_z1_ne_sib.png')
    del sh_new, sh_old, img, col
    print('  previews saved', flush=True)
