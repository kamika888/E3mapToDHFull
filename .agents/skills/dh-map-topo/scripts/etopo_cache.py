"""Cache a downsampled ETOPO1 elevation grid for fast lookup.

Source: data/ref/etopo1_ice_g_i2.bin
21601 x 10801 int16 (little endian), 1 arc-minute, cell centers lon -180..180,
lat -90..90.  Row 0 is the northernmost row (lat +90).
"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _paths import REF
BIN = os.path.join(REF, 'etopo1_ice_g_i2.bin')
NC, NR = 21601, 10801
STEP = 5  # -> 4321 x 2161 grid, 3 arc-minutes


def main():
    a = np.memmap(BIN, dtype='<i2', mode='r', shape=(NR, NC))
    print('row0 mean', float(a[0].mean()), 'last row mean', float(a[-1].mean()))
    # sanity: Himalayas box ec=80..100, lat 25..40 should be high
    # row = (90 - lat)/step index; col = (lon + 180)/step index
    print('sample London (51.5,-0.13):', int(a[int((90 - 51.5) * 60), int((-0.13 + 180) * 60)]))
    print('sample Everest (27.99,86.93):', int(a[int((90 - 27.99) * 60), int((86.93 + 180) * 60)]))
    print('sample Pacific (0,-140):', int(a[int(90 * 60), int(40 * 60)]))
    sub = a[::STEP, ::STEP].astype(np.int16)
    print('sub shape', sub.shape, 'min max', int(sub.min()), int(sub.max()))
    np.save(os.path.join(REF, 'etopo_4320.npy'), sub)
    print('saved etopo_4320.npy')


if __name__ == '__main__':
    main()
