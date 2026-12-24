import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import ROOT
from lightmap_codec import *
import struct

def check(path, zoom, step=1, max_report=5):
    cols, rows = ZOOMS[zoom]
    offs, blk = load_lightmap(path, zoom)
    n = cols * rows
    mismatches = 0
    checked = 0
    for t in range(0, n, step):
        start = offs[t]
        end = offs[t + 1] if t + 1 < n else len(blk)
        rec = bytes(blk[start:end])
        nw = 0
        while True:
            w = rec[nw * 2] | (rec[nw * 2 + 1] << 8)
            nw += 1
            if w & 0x8000:
                break
        N = nw
        pos = nw * 2
        br = BitReader(rec, pos, 0)
        leaves = []
        parse_quadtree(br, 0, 0, 32, None, leaves)
        L = len(leaves)
        stream_pos = br.pos if br.bit == 0 else br.pos + 1
        if N == 1:
            bitw = 0
        elif N == 2:
            bitw = 1
        elif N <= 4:
            bitw = 2
        elif N <= 16:
            bitw = 4
        else:
            bitw = 8
        idx_bytes = (L * bitw + 7) // 8
        shade_bytes = ((L + 3) // 4) * 3
        expect = stream_pos + idx_bytes + shade_bytes
        checked += 1
        if expect != len(rec):
            mismatches += 1
            if mismatches <= max_report:
                print('MISMATCH t=%d len=%d expect=%d N=%d leaves=%d bitw=%d stream_pos=%d' %
                      (t, len(rec), expect, N, L, bitw, stream_pos))
    print('%s zoom%d: checked %d tiles, mismatches %d' % (path, zoom, checked, mismatches))
    return mismatches

if __name__ == '__main__':
    step = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    total = 0
    m3 = os.path.join(ROOT, 'map', 'Map_3')
    for z, f in [(0, os.path.join(m3, 'lightmap1.tbl')), (1, os.path.join(m3, 'lightmap2.tbl')),
                 (2, os.path.join(m3, 'lightmap3.tbl')), (3, os.path.join(m3, 'lightmap4.tbl'))]:
        total += check(f, z, step)
    print('TOTAL MISMATCHES', total)
