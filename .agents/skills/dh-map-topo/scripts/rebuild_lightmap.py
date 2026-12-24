"""Rebuild lightmap quadtrees so new relief detail is not limited by the old tree.

Preserved original leaves:
  - pseudo-province leaves (borders/names, header > MAXP)
  - sea leaves (terrain Ocean/River)
  - zoom 2: land coast-ink leaves near sea with original shade >= 35
  - zoom 1: land ink leaves with original shade >= 10
Other land leaves are re-encoded from the target shade with adaptive splitting.
"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from lightmap_codec import (ZOOMS, load_lightmap, decode_tile, pack_shade_tail,
                            tile_shade_tail)

MAXP = 8021


class BitWriter:
    __slots__ = ('buf', 'bit')
    def __init__(self):
        self.buf = bytearray()
        self.bit = 0
    def write(self, b):
        if self.bit == 0:
            self.buf.append(0)
        if b:
            self.buf[-1] |= (1 << self.bit)
        self.bit += 1
        if self.bit == 8:
            self.bit = 0


def encode_rebuilt_tile(rec, tile, tx, ty, target, tol, z, preserve_leaf, verbose=False):
    """rec: original tile record; tile: decoded; target: full-map int16/uint8 shade;
    preserve_leaf(x, y, size, pid, sv) -> bool (global zoom coordinates)."""
    hb = rec[:len(tile.header_entries) * 2]
    N = len(tile.header_entries)
    he = tile.header_entries
    bw = BitWriter()
    leaves = []  # (x, y, size, iv, sv)
    covers = tile.covers
    ci = 0
    L = len(covers)

    def land_subtree(x, y, size, iv):
        if size == 1:
            bw.write(0)
            leaves.append((x, y, 1, iv, int(target[ty * 32 + y, tx * 32 + x])))
            return
        gy = ty * 32 + y; gx = tx * 32 + x
        sub = target[gy:gy + size, gx:gx + size]
        if int(sub.max()) - int(sub.min()) <= tol:
            bw.write(0)
            leaves.append((x, y, size, iv, int(target[gy, gx])))
            return
        bw.write(1)
        if size <= 2:
            vals = target[gy:gy + 2, gx:gx + 2]
            for (lx, ly) in ((1, 1), (0, 1), (1, 0), (0, 0)):
                leaves.append((x + lx, y + ly, 1, iv, int(vals[ly, lx])))
            return
        h = size >> 1
        land_subtree(x + h, y + h, h, iv)
        land_subtree(x, y + h, h, iv)
        land_subtree(x + h, y, h, iv)
        land_subtree(x, y, h, iv)

    def emit_single_leaf(x, y, size, iv, sv):
        pid = he[iv]
        gy = ty * 32 + y; gx = tx * 32 + x
        if preserve_leaf(gx, gy, size, pid, sv):
            bw.write(0)
            leaves.append((x, y, size, iv, sv))
        elif size == 1:
            bw.write(0)
            leaves.append((x, y, 1, iv, int(target[gy, gx])))
        else:
            gy2 = ty * 32 + y; gx2 = tx * 32 + x
            sub = target[gy2:gy2 + size, gx2:gx2 + size]
            if int(sub.max()) - int(sub.min()) <= tol:
                bw.write(0)
                leaves.append((x, y, size, iv, int(target[gy2, gx2])))
            else:
                bw.write(1)
                if size <= 2:
                    vals = target[gy2:gy2 + 2, gx2:gx2 + 2]
                    for (lx, ly) in ((1, 1), (0, 1), (1, 0), (0, 0)):
                        leaves.append((x + lx, y + ly, 1, iv, int(vals[ly, lx])))
                else:
                    h = size >> 1
                    land_subtree(x + h, y + h, h, iv)
                    land_subtree(x, y + h, h, iv)
                    land_subtree(x + h, y, h, iv)
                    land_subtree(x, y, h, iv)

    def visit(x, y, size):
        nonlocal ci
        c = covers[ci]
        if c[0] == x and c[1] == y and c[2] == size:
            # original leaf
            ci += 1
            emit_single_leaf(x, y, size, c[3], c[4])
            return
        # original internal node
        bw.write(1)
        if size <= 2:
            # engine forces 4 1x1 leaves, no child leaf bits; covers follow in order
            for (lx, ly) in ((1, 1), (0, 1), (1, 0), (0, 0)):
                cc = covers[ci]; ci += 1
                iv = cc[3]; sv = cc[4]; pid = he[iv]
                gx = tx * 32 + x + lx; gy = ty * 32 + y + ly
                if preserve_leaf(gx, gy, 1, pid, sv):
                    nv = sv
                else:
                    nv = int(target[gy, gx])
                leaves.append((x + lx, y + ly, 1, iv, nv))
            return
        h = size >> 1
        visit(x + h, y + h, h)
        visit(x, y + h, h)
        visit(x + h, y, h)
        visit(x, y, h)

    visit(0, 0, 32)
    assert ci == L, (ci, L)
    # index stream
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
    ib = bytearray()
    if bitw:
        acc = 0; nb = 0
        for lf in leaves:
            acc |= lf[3] << nb
            nb += bitw
            while nb >= 8:
                ib.append(acc & 0xFF)
                acc >>= 8
                nb -= 8
        if nb:
            ib.append(acc & 0xFF)
    vals = [lf[4] & 63 for lf in leaves]
    _, tail = tile_shade_tail(rec, tile)
    shade = pack_shade_tail(vals, tail)
    return hb + bytes(bw.buf) + bytes(ib) + shade, len(leaves)


def write_rebuilt_lightmap(orig_path, out_path, z, target, tol, preserve_leaf,
                           progress=True):
    t0 = time.time()
    cols, rows = ZOOMS[z]
    n = cols * rows
    raw = open(orig_path, 'rb').read()
    offs = np.frombuffer(raw[:4 * n], dtype='<u4')
    header_len = 4 * n + 4
    size = int(np.frombuffer(raw[4 * n:header_len], dtype='<u4')[0])
    trailing = raw[header_len + size:]
    out_tiles = []
    new_offs = np.zeros(n, dtype='<u4')
    p = 0
    total_leaves = 0
    for ty in range(rows):
        for tx in range(cols):
            t = ty * cols + tx
            s = int(offs[t]); e = int(offs[t + 1]) if t + 1 < n else size
            rec = raw[header_len + s:header_len + e]
            tile = decode_tile(rec)
            newrec, nl = encode_rebuilt_tile(rec, tile, tx, ty, target, tol, z, preserve_leaf)
            new_offs[t] = p
            out_tiles.append(newrec)
            p += len(newrec)
            total_leaves += nl
        if progress and ty % 10 == 0:
            print(f'z{z} row {ty}/{rows} leaves {total_leaves} bytes {p} t={time.time()-t0:.0f}s',
                  flush=True)
    data = b''.join(out_tiles)
    out = new_offs.tobytes() + np.array([len(data)], dtype='<u4').tobytes() + data + trailing
    with open(out_path, 'wb') as f:
        f.write(out)
    print('wrote', out_path, len(out), 'orig', len(raw), 'data', len(data),
          'old data', size, 'leaves', total_leaves, 'in', round(time.time() - t0, 1), 's',
          flush=True)
    return len(out)
