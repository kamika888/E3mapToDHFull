import struct
import sys

path = sys.argv[1]
d = open(path, "rb").read()
pe = struct.unpack_from("<I", d, 0x3C)[0]
mach = struct.unpack_from("<H", d, pe + 4)[0]
assert mach == 0x14C, f"Expected x86 (0x14C), got {hex(mach)}"
opt = pe + 24
nsec = struct.unpack_from("<H", d, pe + 6)[0]
osz = struct.unpack_from("<H", d, pe + 20)[0]
secs = [struct.unpack_from("<IIII", d, opt + osz + i * 40 + 8) for i in range(nsec)]

def r2o(r):
    for vs, va, rs, raw in secs:
        if va <= r < va + max(vs, rs):
            return raw + (r - va)
    raise ValueError(hex(r))

def cstr(p):
    return d[p:d.index(0, p)].decode("ascii", "ignore")

exp_rva = struct.unpack_from("<I", d, opt + 96)[0]
imp_rva = struct.unpack_from("<I", d, opt + 104)[0]

dlls = set()
o = r2o(imp_rva)
while True:
    nr = struct.unpack_from("<I", d, o + 12)[0]
    if not nr:
        break
    dlls.add(cstr(r2o(nr)).upper())
    o += 20

eo = r2o(exp_rva)
nn = struct.unpack_from("<I", d, eo + 24)[0]
np = r2o(struct.unpack_from("<I", d, eo + 32)[0])
exps = [cstr(r2o(struct.unpack_from("<I", d, np + i * 4)[0])) for i in range(nn)]

print(f"PE_MACHINE: {hex(mach)} SIZE: {len(d)} IMPORTS: {sorted(dlls)} EXPORTS: {exps}")
allowed = {"KERNEL32.DLL", "USER32.DLL", "GDI32.DLL"}
assert dlls <= allowed, f"Disallowed imports: {dlls - allowed}"
assert "DHPerf_Init" in exps, "Missing DHPerf_Init export"
print("PE_AUDIT: PASS")
