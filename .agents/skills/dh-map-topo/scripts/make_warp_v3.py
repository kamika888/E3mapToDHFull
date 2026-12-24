"""Build warp v3: smooth the refined z3 warp only in the affected northern regions
(northern Eurasia/Siberia, Greenland, Iceland), keeping the rest of the map unchanged."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from _paths import OUT, REF
from register_ref import box_blur
from preview import load_terrain
SIGMA = 64

lon = np.load(REF + '/warp_lon_z3.npy').astype(np.float32)
lat = np.load(REF + '/warp_lat_z3.npy').astype(np.float32)
H, W = lon.shape

def g3(a, s):
    out = a.astype(np.float32)
    for _ in range(3):
        out = box_blur(out, s)
    return out

def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)

lo_s = g3(lon, SIGMA)
la_s = g3(lat, SIGMA)

# ---- mask in geographic coordinates (using the refined warp field)
# Northern Eurasia: lon >= ~35E; lat >= ~60N, dropping to ~48N over the Far East
# (Kamchatka / Sea of Okhotsk / Magadan, lon >= ~148E).
m_lon_eu = smoothstep((lon - 32.0) / 5.0)
lat_min = 60.0 - 12.0 * smoothstep((lon - 140.0) / 10.0)
m_lat_eu = smoothstep((lat - lat_min) / 3.0)
m_eurasia = m_lon_eu * m_lat_eu

# Greenland: lon about -62..-8, lat >= ~58 (fade out Baffin to the west and
# Norway/Scandinavia to the east).
m_green = (smoothstep((lon + 62.0) / 4.0) * smoothstep((-8.0 - lon) / 3.0) *
           smoothstep((lat - 57.0) / 3.0))
# also the far northwest of Greenland (lon down to -70 at lat > 72.5)
m_green = np.maximum(m_green, (smoothstep((lon + 72.0) / 4.0) * smoothstep((-55.0 - lon) / 6.0) *
                               smoothstep((lat - 71.0) / 2.5)))
# Iceland (make sure it is fully covered even if the Greenland box edge cuts it)
m_iceland = (smoothstep((lon + 27.0) / 3.0) * smoothstep((-9.0 - lon) / 3.0) *
             smoothstep((lat - 61.5) / 2.0))
m_green = np.maximum(m_green, m_iceland)

w = np.maximum(m_eurasia, m_green).astype(np.float32)
# Never touch Canada/Alaska (lon < -75) or Europe west of 30E/UK etc.
w = np.where(lon < -75.0, 0.0, w)
# Protect Canada/Alaska: mask off west of -75 is already 0; but Baffin (lon -75..-58)
# is excluded by the Greenland west fade starting at -62; verify later.

lon_v3 = lon + w * (lo_s - lon)
lat_v3 = lat + w * (la_s - lat)
np.save(REF + '/warp_lon_z3_v3.npy', lon_v3.astype(np.float32))
np.save(REF + '/warp_lat_z3_v3.npy', lat_v3.astype(np.float32))
np.save(REF + '/warp_blend_v3.npy', w)

changed = w > 0
print('mask pixels', int(changed.sum()), 'frac', float(changed.mean()))
print('max warp change lon', float(np.abs(lon_v3 - lon).max()), 'lat', float(np.abs(lat_v3 - lat).max()))
print('changed pixels outside mask:', int(((np.abs(lon_v3 - lon) > 0) & ~changed).sum()))

# diagnostic mask image
img = np.zeros((H, W, 3), np.uint8)
img[..., 0] = (w * 255).astype(np.uint8)
img[..., 1] = (changed * 120).astype(np.uint8)
Image.fromarray(img).resize((1872, 720)).save(OUT + '/warp_blend_v3.png')
Image.fromarray(img[0:500, 1000:3744]).save(OUT + '/warp_blend_v3_north.png')
print('saved warp v3 + mask image')
