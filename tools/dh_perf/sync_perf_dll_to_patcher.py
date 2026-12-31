"""Embed tools/dh_perf/dh_perf.dll (GZip + Base64) into patch_darkest_hour.bat.

Updates tools/patch_darkest_hour.bat deterministically (gzip mtime=0, cp1252, CRLF)
and mirrors it byte-for-byte to <game_root>/patch_darkest_hour.bat if present.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import re
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DLL_PATH = SCRIPT_DIR / "dh_perf.dll"
MOD_DIR = SCRIPT_DIR.parent.parent
BAT_MOD = MOD_DIR / "tools" / "patch_darkest_hour.bat"
GAME_DIR = MOD_DIR.parent.parent
BAT_ROOT = GAME_DIR / "patch_darkest_hour.bat"

BEGIN_MARKER = "# BEGIN EMBEDDED DH_PERF_DLL"
END_MARKER = "# END EMBEDDED DH_PERF_DLL"
WRAP_WIDTH = 120


def sha256_upper(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def build_embedded_block(dll_bytes: bytes) -> tuple[str, str, int]:
    dll_sha256 = sha256_upper(dll_bytes)
    gz_bytes = gzip.compress(dll_bytes, compresslevel=9, mtime=0)
    b64 = base64.b64encode(gz_bytes).decode("ascii")
    wrapped_lines = [b64[i:i + WRAP_WIDTH] for i in range(0, len(b64), WRAP_WIDTH)]
    block_lines = [
        BEGIN_MARKER,
        f'$PERF_DLL_SHA256 = "{dll_sha256}"',
        "$PERF_DLL_GZ_B64 = @'",
        *wrapped_lines,
        "'@",
        END_MARKER,
    ]
    return "\r\n".join(block_lines), dll_sha256, len(gz_bytes)


def main() -> None:
    if not DLL_PATH.is_file():
        raise FileNotFoundError(f"Missing DLL: {DLL_PATH}")
    if not BAT_MOD.is_file():
        raise FileNotFoundError(f"Missing patcher: {BAT_MOD}")

    dll_bytes = DLL_PATH.read_bytes()
    block, dll_sha256, gz_len = build_embedded_block(dll_bytes)

    bat_text = BAT_MOD.read_bytes().decode("cp1252")
    rx = re.compile(
        rf"(?m)^{re.escape(BEGIN_MARKER)}\r?\n[\s\S]*?^{re.escape(END_MARKER)}"
    )
    new_text, count = rx.subn(lambda _: block, bat_text, count=1)
    assert count == 1, f"Expected 1 embedded DLL marker block, replaced {count}"

    # Ensure CRLF consistency across the file
    new_text = new_text.replace("\r\n", "\n").replace("\n", "\r\n")
    encoded = new_text.encode("cp1252")
    BAT_MOD.write_bytes(encoded)
    mod_bat_sha256 = sha256_upper(encoded)

    mirrored = False
    if (GAME_DIR / "Darkest Hour.exe").exists() or BAT_ROOT.exists():
        BAT_ROOT.write_bytes(encoded)
        root_bat_sha256 = sha256_upper(BAT_ROOT.read_bytes())
        assert root_bat_sha256 == mod_bat_sha256, (
            f"Mirror SHA256 mismatch: {mod_bat_sha256} != {root_bat_sha256}"
        )
        mirrored = True

    print(
        f"[OK] Embedded dh_perf.dll: raw={len(dll_bytes)}B, gz={gz_len}B, "
        f"DLL_SHA256={dll_sha256}"
    )
    if mirrored:
        print(
            f"[OK] Synced tools/patch_darkest_hour.bat and {BAT_ROOT} "
            f"(BAT_SHA256={mod_bat_sha256})"
        )
    else:
        print(
            f"[OK] Updated tools/patch_darkest_hour.bat "
            f"(BAT_SHA256={mod_bat_sha256}, no game root mirror target found)"
        )


if __name__ == "__main__":
    main()
