"""Darkest Hour lightmap*.tbl decoder (E3 map, 4 zoom levels).

Format (verified against FUN_004dafb0 / FUN_004dc010 / FUN_004db9b0):
  uint32 offsets[n_tiles]
  uint32 data_size
  data block; tile record = header (uint16 words, MSB terminator) + pixel data

Pixel data:
  byte0 bit0 == 0 -> uniform tile: 1 header entry for all pixels, shade stream (3 bytes)
  byte0 bit0 == 1 -> quadtree 32x32: leaf bit 0 = leaf, 1 = split into 4 quadrants
                     (order BR, BL, TR, TL); at size 2 split = 4 single-pixel leaves.
  Then leaf index stream (bit width from header entry count):
      N==1 -> 0 bits, N==2 -> 1, N in 3..4 -> 2, N in 5..16 -> 4, N>=17 -> 8
  Then leaf shade stream: 6 bits per leaf, packed 4 per 3 bytes.
"""
import struct

MAX_PROVINCES = 8021

# zoom -> (cols, rows, tile_px)
ZOOMS = {
    0: (936, 360),
    1: (468, 180),
    2: (234, 90),
    3: (117, 45),
}


class BitReader:
    """LSB-first bit reader matching the engine's rotating mask, start at bit `start_bit`."""
    def __init__(self, buf, pos, start_bit=1):
        self.buf = buf
        self.pos = pos          # byte offset
        self.bit = start_bit    # next bit within byte, 0..7

    def read_bit(self):
        b = (self.buf[self.pos] >> self.bit) & 1
        self.bit += 1
        if self.bit == 8:
            self.bit = 0
            self.pos += 1
        return b


class Tile:
    __slots__ = ("header_entries", "idx_grid", "shade", "covers", "offset", "length")

    def __init__(self):
        self.header_entries = []   # raw header values
        self.idx_grid = None       # 32*32 entry indices (into header_entries)
        self.shade = None          # 33*33 corner shade values (0..63)
        self.covers = None         # list of (x, y, size, entry_index, shade)


def parse_quadtree(br, x, y, size, order_blocks, out_nodes):
    """Walk the quadtree in the engine's BR,BL,TR,TL order.
    out_nodes gets leaves as (x, y, size). size is power of two."""
    bit = br.read_bit()
    if bit == 0:
        out_nodes.append((x, y, size))
        return
    if size <= 2:
        # 4 leaves of 1x1, order BR, BL, TR, TL
        out_nodes.append((x + 1, y + 1, 1))
        out_nodes.append((x, y + 1, 1))
        out_nodes.append((x + 1, y, 1))
        out_nodes.append((x, y, 1))
        return
    h = size >> 1
    parse_quadtree(br, x + h, y + h, h, order_blocks, out_nodes)
    parse_quadtree(br, x, y + h, h, order_blocks, out_nodes)
    parse_quadtree(br, x + h, y, h, order_blocks, out_nodes)
    parse_quadtree(br, x, y, h, order_blocks, out_nodes)


def decode_tile(rec):
    t = Tile()
    t.offset = 0
    t.length = len(rec)
    # --- header ---
    n_words = 0
    while True:
        w = rec[n_words * 2] | (rec[n_words * 2 + 1] << 8)
        t.header_entries.append(w & 0x7FFF)
        n_words += 1
        if w & 0x8000:
            break
    N = len(t.header_entries)
    pos = n_words * 2
    br = BitReader(rec, pos, start_bit=0)
    leaves = []
    parse_quadtree(br, 0, 0, 32, None, leaves)
    L = len(leaves)
    stream_pos = br.pos if br.bit == 0 else br.pos + 1

    # --- index stream ---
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
    idx_vals = [0] * L
    nbytes = (L * bitw + 7) // 8 if bitw else 0
    if bitw:
        data = rec[stream_pos:stream_pos + nbytes]
        acc = 0
        accbits = 0
        k = 0
        mask = (1 << bitw) - 1
        for byte in data:
            acc |= byte << accbits
            accbits += 8
            while accbits >= bitw and k < L:
                idx_vals[k] = acc & mask
                acc >>= bitw
                accbits -= bitw
                k += 1
    shade_pos = stream_pos + nbytes
    # --- shade stream: 6 bits per leaf, packed 4 per 3 bytes, padded per group ---
    groups = (L + 3) // 4
    shade_nbytes = groups * 3
    sdata = rec[shade_pos:shade_pos + shade_nbytes]
    shade_vals = [0] * L
    for i in range(L):
        g = (i // 4) * 3
        j = i % 4
        b0 = sdata[g] if g < len(sdata) else 0
        b1 = sdata[g + 1] if g + 1 < len(sdata) else 0
        b2 = sdata[g + 2] if g + 2 < len(sdata) else 0
        if j == 0:
            v = b0 & 0x3F
        elif j == 1:
            v = (b1 & 0x0F) << 2 | (b0 >> 6)
        elif j == 2:
            v = (b2 & 0x03) << 4 | (b1 >> 4)
        else:
            v = b2 >> 2
        shade_vals[i] = v

    # --- build grids ---
    idx_grid = bytearray(32 * 32)
    shade_nodes = {}  # (x,y) -> value
    covers = []
    for i, (x, y, size) in enumerate(leaves):
        iv = idx_vals[i]
        sv = shade_vals[i]
        covers.append((x, y, size, iv, sv))
        for yy in range(y, y + size):
            row = yy * 32
            for xx in range(x, x + size):
                idx_grid[row + xx] = iv
        shade_nodes[(x, y)] = sv
    t.idx_grid = idx_grid
    t.shade = shade_nodes
    t.covers = covers
    return t


def load_lightmap(path, zoom):
    cols, rows = ZOOMS[zoom]
    n = cols * rows
    with open(path, "rb") as f:
        data = f.read()
    offs = struct.unpack_from("<%dI" % n, data, 0)
    base = 4 * n
    size = struct.unpack_from("<I", data, base)[0]
    blk = memoryview(data)[base + 4:base + 4 + size]
    return offs, blk


def get_tile(offs, blk, cols, tile_x, tile_y):
    t = tile_y * cols + tile_x
    start = offs[t]
    end = offs[t + 1] if t + 1 < len(offs) else len(blk)
    return decode_tile(bytes(blk[start:end]))


def bilinear_shade(tile):
    """Return 32x32 list of interpolated shade values from quadtree corner samples.
    Uses nearest-known-corner extension at tile edges (engine uses neighbor tiles)."""
    # Build 33x33 corner grid by filling known corners; unknown -> 0 then propagate
    g = [[None] * 33 for _ in range(33)]
    for (x, y), v in tile.shade.items():
        g[y][x] = v
    # Fill unknown corners with nearest known in scan order (engine relies on neighbours)
    last = 0
    for y in range(33):
        for x in range(33):
            if g[y][x] is None:
                g[y][x] = last
            else:
                last = g[y][x]
    out = [[0] * 32 for _ in range(32)]
    for y in range(32):
        for x in range(32):
            # find leaf covering pixel
            out[y][x] = g[y][x]
    # simpler: for each cover, bilinear fill using grid corners
    return out


def unpack_shade_tail(tail, L):
    """Unpack L 6-bit shade values from the packed 3-byte-per-4-values tail."""
    vals = [0] * L
    for i in range(L):
        g = (i // 4) * 3
        j = i % 4
        b0 = tail[g] if g < len(tail) else 0
        b1 = tail[g + 1] if g + 1 < len(tail) else 0
        b2 = tail[g + 2] if g + 2 < len(tail) else 0
        if j == 0:
            v = b0 & 0x3F
        elif j == 1:
            v = (b1 & 0x0F) << 2 | (b0 >> 6)
        elif j == 2:
            v = (b2 & 0x03) << 4 | (b1 >> 4)
        else:
            v = b2 >> 2
        vals[i] = v & 0x3F
    return vals


def pack_shade_tail(vals, orig_tail=None):
    """Pack 6-bit shade values (0..63) into 3 bytes per 4 values.
    Padding slots keep bits from orig_tail when given (so untouched tiles round-trip)."""
    L = len(vals)
    n = ((L + 3) // 4) * 3
    out = bytearray(orig_tail[:n]) if orig_tail is not None and len(orig_tail) >= n else bytearray(n)
    for i in range(0, L, 4):
        g = (i // 4) * 3
        v = [vals[i + k] & 0x3F if i + k < L else None for k in range(4)]
        o0, o1, o2 = out[g], out[g + 1], out[g + 2]
        if v[0] is not None:
            b0 = v[0] | ((v[1] & 0x03) << 6 if v[1] is not None else (o0 & 0xC0))
        else:
            b0 = o0
        if v[1] is not None:
            b1 = ((v[1] >> 2) & 0x0F) | ((v[2] & 0x0F) << 4 if v[2] is not None else (o1 & 0xF0))
        else:
            b1 = o1
        if v[2] is not None:
            # low 2 bits of b2 come from v[3]
            b2 = ((v[2] >> 4) & 0x03) | ((v[3] & 0x3F) << 2 if v[3] is not None else (o2 & 0xFC))
        else:
            b2 = o2
        out[g], out[g + 1], out[g + 2] = b0, b1, b2
    return bytes(out)


def tile_shade_tail(rec, tile):
    """Return (shade_pos, tail_bytes) for a decoded tile record."""
    L = len(tile.covers)
    nbytes = ((L + 3) // 4) * 3
    return len(rec) - nbytes, rec[len(rec) - nbytes:]


def encode_tile_with_shade(rec, tile, new_vals):
    """Rebuild a tile record with new shade values for each leaf (same leaf order).
    Header, quadtree bits and index stream are copied verbatim."""
    pos, tail = tile_shade_tail(rec, tile)
    assert len(new_vals) == len(tile.covers)
    return rec[:pos] + pack_shade_tail(new_vals, tail)
