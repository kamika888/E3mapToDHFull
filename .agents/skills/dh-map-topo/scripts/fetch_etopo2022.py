"""Download ETOPO 2022 15-arcsecond ice-surface GeoTIFF tiles and build a
global int16 mosaic for the zoom-0 relief target.

Only the latitude bands used by the E3 map (-75..+90 deg) are downloaded.
Output tiles: data/ref/etopo2022_15s/ETOPO_2022_v1_15s_<tile>_surface.tif
Output mosaic: data/ref/etopo2022_15s.bin  (43200 rows x 86400 cols, int16 m,
row 0 = +90 N, col 0 = -180 E, pixel centre convention).

Usage:
  python .agents/skills/dh-map-topo/scripts/fetch_etopo2022.py [--threads 8]
  python .agents/skills/dh-map-topo/scripts/fetch_etopo2022.py --mosaic-only
"""
import argparse
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import REF  # noqa: E402

BASE = ('https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/'
        '15s_surface_elev_gtif/')
DIR = os.path.join(REF, 'etopo2022_15s')
MOSAIC = os.path.join(REF, 'etopo2022_15s.bin')

# Latitude bands used by the E3 map: -75 .. +90 (skip S90).
LAT_TOPS = [90, 75, 60, 45, 30, 15, 0, -15, -30, -45, -60, -75]
LONS = list(range(-180, 180, 15))
TILE_PX = 3600          # 15 deg / 15 arcsec
ROWS = 12 * TILE_PX     # 43200
COLS = 24 * TILE_PX     # 86400


def tile_name(lat_top, lon):
    ns = 'N%02d' % lat_top if lat_top >= 0 else 'S%02d' % (-lat_top)
    ew = 'E%03d' % lon if lon >= 0 else 'W%03d' % (-lon)
    return '%s%s' % (ns, ew)


def tile_path(lat_top, lon):
    nm = tile_name(lat_top, lon)
    return nm, os.path.join(DIR, 'ETOPO_2022_v1_15s_%s_surface.tif' % nm)


def download_one(args):
    lat_top, lon = args
    nm, path = tile_path(lat_top, lon)
    if os.path.exists(path) and os.path.getsize(path) > 100000:
        return nm, 'skip'
    url = BASE + os.path.basename(path)
    tmp = path + '.part'
    for attempt in range(4):
        try:
            with requests.get(url, stream=True, timeout=(20, 120)) as r:
                r.raise_for_status()
                with open(tmp, 'wb') as f:
                    for chunk in r.iter_content(1 << 20):
                        if chunk:
                            f.write(chunk)
            os.replace(tmp, path)
            return nm, 'ok'
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + attempt * 3)
    if os.path.exists(tmp):
        os.remove(tmp)
    return nm, 'FAIL %r' % (last,)


def build_mosaic():
    import tifffile
    t0 = time.time()
    mm = np.memmap(MOSAIC, dtype='<i2', mode='w+', shape=(ROWS, COLS))
    missing = []
    for lat_top in LAT_TOPS:
        r0 = (90 - lat_top) // 15 * TILE_PX
        for lon in LONS:
            nm, path = tile_path(lat_top, lon)
            if not os.path.exists(path):
                missing.append(nm)
                mm[r0:r0 + TILE_PX].fill(0)
                continue
            c0 = (lon + 180) // 15 * TILE_PX
            with tifffile.TiffFile(path) as tf:
                a = tf.pages[0].asarray()
            if a.shape != (TILE_PX, TILE_PX):
                raise RuntimeError('%s shape %r' % (nm, a.shape))
            mm[r0:r0 + TILE_PX, c0:c0 + TILE_PX] = np.rint(a).astype('<i2')
        print('mosaic band lat_top %d rows %d/%d t=%.0fs' % (lat_top, r0 + TILE_PX, ROWS, time.time() - t0),
              flush=True)
    mm.flush()
    del mm
    if missing:
        raise RuntimeError('missing tiles: ' + ', '.join(missing))
    print('wrote', MOSAIC, os.path.getsize(MOSAIC), 'bytes in %.0fs' % (time.time() - t0), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--threads', type=int, default=10)
    ap.add_argument('--mosaic-only', action='store_true')
    args = ap.parse_args()
    os.makedirs(DIR, exist_ok=True)
    # move a manual test download if present
    test = os.path.join(DIR, 'test.tif')
    if os.path.exists(test):
        dst = os.path.join(DIR, 'ETOPO_2022_v1_15s_N45E000_surface.tif')
        if not os.path.exists(dst):
            os.replace(test, dst)
        else:
            os.remove(test)
    if not args.mosaic_only:
        jobs = [(lat, lon) for lat in LAT_TOPS for lon in LONS]
        print('tiles to fetch:', len(jobs), flush=True)
        t0 = time.time()
        done = 0
        fails = []
        with ThreadPoolExecutor(args.threads) as ex:
            for nm, st in ex.map(download_one, jobs):
                done += 1
                if st.startswith('FAIL'):
                    fails.append((nm, st))
                    print('FAILED', nm, st, flush=True)
                if done % 12 == 0:
                    print('downloaded %d/%d t=%.0fs' % (done, len(jobs), time.time() - t0), flush=True)
        if fails:
            raise SystemExit('failed tiles: %r' % fails)
    build_mosaic()


if __name__ == '__main__':
    main()
