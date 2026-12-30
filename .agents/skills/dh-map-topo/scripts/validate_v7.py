"""Validate the v7 experimental lightmaps (lightmap1 = zoom 0, lightmap2 = zoom 1).

Checks record lengths, tile indices, offset table, trailing bytes, preserved
leaves (pseudo provinces, sea, zoom-0 ink / zoom-1 ink) and prints leaf-area
shade statistics against the original files.  Does not decode the whole 345M
pixel zoom-0 map into RAM (uses a lighter per-tile summary).

Usage: python .agents/skills/dh-map-topo/scripts/validate_v7.py
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import OUT, REF, VARIANTS  # noqa: E402
from lightmap_codec import ZOOMS, load_lightmap, decode_tile  # noqa: E402
from preview import load_terrain  # noqa: E402

terr = load_terrain()
MAXP = 8021


def is_sea_pid(pid):
    return terr.get(int(pid), '') in ('Ocean', 'River')


def preserve(z, pid, sv):
    if pid > MAXP:
        return True
    if is_sea_pid(pid):
        return True
    if z == 1 and sv >= 10:
        return True
    if z == 0 and sv > 0:
        return True
    return False


def validate(z, new_path, ref_path):
    cols, rows = ZOOMS[z]
    n = cols * rows
    print('=== z%d %s (tiles %d) ===' % (z, os.path.basename(new_path), n), flush=True)
    raw_new = open(new_path, 'rb').read()
    raw_old = open(ref_path, 'rb').read()
    offs_n = np.frombuffer(raw_new[:4 * n], dtype='<u4')
    offs_o = np.frombuffer(raw_old[:4 * n], dtype='<u4')
    hl = 4 * n + 4
    size_n = int(np.frombuffer(raw_new[4 * n:hl], dtype='<u4')[0])
    size_o = int(np.frombuffer(raw_old[4 * n:hl], dtype='<u4')[0])
    trail_n = raw_new[hl + size_n:]
    trail_o = raw_old[hl + size_o:]
    ok_layout = (offs_n[0] == 0 and hl + size_n == len(raw_new) - len(trail_n)
                 and trail_n == trail_o)
    print('file %d bytes (orig %d), data %d (orig %d), trailing %d (orig %d) layout_ok %s'
          % (len(raw_new), len(raw_old), size_n, size_o, len(trail_n), len(trail_o), ok_layout),
          flush=True)
    bad_len = bad_idx = 0
    missing_pres = 0
    total_leaves = 0
    n_pres = 0
    land_area = 0.0
    land_sum = 0.0
    sea_area = 0.0
    sea_sum = 0.0
    pseudo_area = 0.0
    pseudo_sum = 0.0
    t0 = time.time()
    for t in range(n):
        sn = int(offs_n[t]); en = int(offs_n[t + 1]) if t + 1 < n else size_n
        rec = raw_new[hl + sn:hl + en]
        try:
            tile = decode_tile(rec)
        except Exception:
            bad_len += 1
            continue
        N = len(tile.header_entries)
        L = len(tile.covers)
        total_leaves += L
        hlen = N * 2
        bitw = 0 if N == 1 else (1 if N == 2 else (2 if N <= 4 else (4 if N <= 16 else 8)))
        # count quadtree bits from the record bytes: use parity check by re-encoding length
        # quick length check: decode covers count L, shade bytes, index bytes; header+quadtree
        # fraction equals len(rec) - shade - index. Verify header+streams <= len.
        shade_b = ((L + 3) // 4) * 3
        idx_b = (L * bitw + 7) // 8 if bitw else 0
        if hlen + shade_b + idx_b > len(rec):
            bad_len += 1
        if max((c[3] for c in tile.covers), default=0) >= N:
            bad_idx += 1
        he = tile.header_entries
        # stats per leaf area
        for (x, y, sz, iv, sv) in tile.covers:
            pid = he[iv]
            a = sz * sz
            if pid > MAXP:
                pseudo_area += a; pseudo_sum += sv * a
            elif is_sea_pid(pid):
                sea_area += a; sea_sum += sv * a
            else:
                land_area += a; land_sum += sv * a
        # preserved leaf check
        so = int(offs_o[t]); eo = int(offs_o[t + 1]) if t + 1 < n else size_o
        rec_o = raw_old[hl + so:hl + eo]
        tile_o = decode_tile(rec_o)
        he_o = tile_o.header_entries
        new_cov = set((c[0], c[1], c[2], c[3], c[4]) for c in tile.covers)
        for (x, y, sz, iv, sv) in tile_o.covers:
            if preserve(z, he_o[iv], sv):
                n_pres += 1
                if (x, y, sz, iv, sv) not in new_cov:
                    missing_pres += 1
        if t % 50000 == 0 and t:
            print('  t=%d/%d leaves=%d t=%.0fs' % (t, n, total_leaves, time.time() - t0), flush=True)
    print('  records badlen %d badidx %d leaves %d | preserved leaves %d missing %d'
          % (bad_len, bad_idx, total_leaves, n_pres, missing_pres), flush=True)
    print('  leaf-area mean shade: land %.2f (area frac %.3f) sea %.2f pseudo %.2f  in %.0fs'
          % (land_sum / max(land_area, 1), land_area / (land_area + sea_area + pseudo_area),
             sea_sum / max(sea_area, 1), pseudo_sum / max(pseudo_area, 1), time.time() - t0),
          flush=True)
    return bad_len == 0 and bad_idx == 0 and ok_layout and missing_pres == 0


if __name__ == '__main__':
    ok = True
    ok &= validate(0, VARIANTS + '/lightmap1_etopo_v7.tbl', OUT + '/backup/lightmap1_orig.tbl')
    ok &= validate(1, VARIANTS + '/lightmap2_etopo_v7.tbl', OUT + '/backup/lightmap2_orig.tbl')
    print('ALL OK' if ok else 'VALIDATION FAILED')
