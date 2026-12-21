"""
dh_calibrate.py - DirectDraw-safe Win32 UI automation, calibration, and live
read-only memory probe for Darkest Hour (v1.05.2) in E3mapToDHFull.

Designed for windowed mode at any resolution via ClientToScreen().
Reused by dh_runner.py for unattended AI-vs-AI theatre playthroughs.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import glob
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageGrab

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
def find_mod_dir(start: Optional[Path] = None) -> Path:
    """Locate the mod root by walking upward for db/ and scenarios/ directories."""
    for base in [Path.cwd().resolve(), (start or Path(__file__)).resolve().parent]:
        for cand in [base, *base.parents]:
            if (cand / "db").is_dir() and (cand / "scenarios").is_dir():
                return cand
    raise FileNotFoundError("Could not locate Darkest Hour mod directory (expected db/ and scenarios/).")


SCRIPT_DIR = Path(__file__).resolve().parent
MOD_DIR = find_mod_dir(SCRIPT_DIR)
DH_ROOT_DIR = MOD_DIR.parent.parent
DH_EXE = DH_ROOT_DIR / "Darkest Hour.exe"
CALIB_SCREENS_DIR = MOD_DIR / "dh_tuning_calib"
DEFAULT_COORDS_PATH = SCRIPT_DIR.parent / "examples" / "ui_coords_1910x1012.json"

# ---------------------------------------------------------------------------
# Engine memory addresses (Darkest Hour v1.05.2, 32-bit x86)
# ---------------------------------------------------------------------------
ADDR_GAMESTATE_PTR = 0x00893530
OFF_GAMESTATE_DATE = 0x14
ADDR_UI_CLOCK_STR = 0x00D0B68C
ADDR_MAPMODE = 0x00A98440
ADDR_MAP_PTR = 0x00A98460
ADDR_MAP_ZOOM = 0x00A98464
ADDR_MAP_X = 0x00A98468
ADDR_MAP_Y = 0x00A9846C

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

# ---------------------------------------------------------------------------
# Win32 / DPI / SendInput bindings
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

SW_RESTORE = 9
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_TERMINATE = 0x0001
HIGH_PRIORITY_CLASS = 0x00000080
TH32CS_SNAPPROCESS = 0x00000002
MAX_PATH = 260

SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUTUNION),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ULONG_PTR),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * MAX_PATH),
    ]


# Key definitions: (vk, scan, extended)
KEY_MAP: Dict[str, Tuple[int, int, bool]] = {
    "enter": (0x0D, 0x1C, False),
    "esc": (0x1B, 0x01, False),
    "space": (0x20, 0x39, False),
    "pause": (0x13, 0x45, False),
    "home": (0x24, 0x47, True),
    "up": (0x26, 0x48, True),
    "down": (0x28, 0x50, True),
    "left": (0x25, 0x4B, True),
    "right": (0x27, 0x4D, True),
    "minus": (0xBD, 0x0C, False),
    "plus": (0xBB, 0x0D, False),
    "numpad_minus": (0x6D, 0x4A, False),
    "numpad_plus": (0x6B, 0x4E, False),
    "f11": (0x7A, 0x57, False),
    "f10": (0x79, 0x44, False),
    "ctrl": (0x11, 0x1D, False),
}


def find_dh_pids() -> List[int]:
    """Return PIDs matching 'Darkest Hour.exe' (never touches x32dbg)."""
    pids: List[int] = []
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == wintypes.HANDLE(-1).value:
        return pids
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() == "darkest hour.exe":
                cand_pid = int(entry.th32ProcessID)
                hproc = kernel32.OpenProcess(0x1000, False, cand_pid)  # PROCESS_QUERY_LIMITED_INFORMATION
                if hproc:
                    try:
                        exit_code = wintypes.DWORD(0)
                        if kernel32.GetExitCodeProcess(hproc, ctypes.byref(exit_code)) and exit_code.value == 259:
                            pids.append(cand_pid)
                    finally:
                        kernel32.CloseHandle(hproc)
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return pids


def find_window_for_pid(pid: int) -> Optional[int]:
    """Find main visible top-level window HWND with non-zero client rect for PID."""
    found: List[int] = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        wpid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value != pid:
            return True
        crect = wintypes.RECT()
        if user32.GetClientRect(hwnd, ctypes.byref(crect)):
            if crect.right - crect.left > 100 and crect.bottom - crect.top > 100:
                found.append(int(hwnd))
                return False
        return True

    user32.EnumWindows(WNDENUMPROC(_cb), 0)
    return found[0] if found else None


def get_window_geometry(hwnd: int) -> Dict[str, Any]:
    """Return window rect, client rect, and screen-space client bbox."""
    wrect = wintypes.RECT()
    crect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(wrect))
    user32.GetClientRect(hwnd, ctypes.byref(crect))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    cw = crect.right - crect.left
    ch = crect.bottom - crect.top
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return {
        "hwnd": hwnd,
        "title": buf.value,
        "window_rect": [wrect.left, wrect.top, wrect.right, wrect.bottom],
        "client_size": [cw, ch],
        "client_bbox": [pt.x, pt.y, pt.x + cw, pt.y + ch],
    }


def bring_to_front(hwnd: int) -> bool:
    """Restore and bring hwnd to foreground, working around Windows foreground lock."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.15)
    fg = user32.GetForegroundWindow()
    if fg == hwnd:
        return True
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    cur_tid = kernel32.GetCurrentThreadId()
    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
    try:
        user32.BringWindowToTop(hwnd)
        ok = bool(user32.SetForegroundWindow(hwnd))
        if not ok:
            # Brief Alt tap bypasses foreground lock
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, KEYEVENTF_KEYUP, 0)
            ok = bool(user32.SetForegroundWindow(hwnd))
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
    time.sleep(0.35)
    return user32.GetForegroundWindow() == hwnd


def _screen_to_abs(sx: int, sy: int) -> Tuple[int, int, int]:
    """Convert virtual desktop screen (sx, sy) to normalized 0..65535 SendInput coords."""
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN) or user32.GetSystemMetrics(SM_CXSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN) or user32.GetSystemMetrics(SM_CYSCREEN)
    nx = int(((sx - vx) * 65535) / max(1, vw - 1))
    ny = int(((sy - vy) * 65535) / max(1, vh - 1))
    return nx, ny, MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK


def _send_inputs(items: List[INPUT]) -> int:
    arr = (INPUT * len(items))(*items)
    sent = user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))
    if sent != len(items):
        err = ctypes.get_last_error()
        raise ctypes.WinError(err)
    return sent


def move_client(hwnd: int, cx: int, cy: int) -> Tuple[int, int]:
    """Move cursor smoothly into client coordinate (cx, cy) so DirectDraw hover triggers."""
    pt = wintypes.POINT(int(cx), int(cy))
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    sx, sy = pt.x, pt.y
    # Two-step move guarantees WM_MOUSEMOVE / DirectInput delta registration
    for ox, oy in ((max(0, sx - 6), max(0, sy - 6)), (sx, sy)):
        nx, ny, abs_flags = _screen_to_abs(ox, oy)
        inp = INPUT(type=INPUT_MOUSE)
        inp.mi = MOUSEINPUT(dx=nx, dy=ny, mouseData=0, dwFlags=MOUSEEVENTF_MOVE | abs_flags, time=0, dwExtraInfo=0)
        _send_inputs([inp])
        time.sleep(0.03)
    return sx, sy


def click_client(
    hwnd: int,
    cx: int,
    cy: int,
    button: str = "left",
    dwell_ms: int = 120,
    hold_ms: int = 80,
) -> Tuple[int, int]:
    """Click client coordinate (cx, cy) using SendInput with hover dwell."""
    bring_to_front(hwnd)
    sx, sy = move_client(hwnd, cx, cy)
    time.sleep(dwell_ms / 1000.0)
    down_flag = MOUSEEVENTF_LEFTDOWN if button == "left" else MOUSEEVENTF_RIGHTDOWN
    up_flag = MOUSEEVENTF_LEFTUP if button == "left" else MOUSEEVENTF_RIGHTUP

    d_inp = INPUT(type=INPUT_MOUSE)
    d_inp.mi = MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=down_flag, time=0, dwExtraInfo=0)
    _send_inputs([d_inp])
    time.sleep(hold_ms / 1000.0)

    u_inp = INPUT(type=INPUT_MOUSE)
    u_inp.mi = MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=up_flag, time=0, dwExtraInfo=0)
    _send_inputs([u_inp])
    return sx, sy


def press_key(
    key_name: str,
    repeat: int = 1,
    interval_ms: int = 120,
    hold_ms: int = 60,
    use_vk: bool = False,
) -> None:
    """Send key press via SendInput (scancode by default; optional VK mode for Pause)."""
    k = key_name.lower()
    if k not in KEY_MAP:
        raise ValueError(f"Unknown key '{key_name}'. Available: {sorted(KEY_MAP)}")
    vk, scan, extended = KEY_MAP[k]
    ext_flag = KEYEVENTF_EXTENDEDKEY if extended else 0

    for idx in range(repeat):
        if use_vk:
            flags_down = ext_flag
            flags_up = ext_flag | KEYEVENTF_KEYUP
            in_vk, in_scan = vk, scan
        else:
            flags_down = KEYEVENTF_SCANCODE | ext_flag
            flags_up = KEYEVENTF_SCANCODE | ext_flag | KEYEVENTF_KEYUP
            in_vk, in_scan = 0, scan

        d_inp = INPUT(type=INPUT_KEYBOARD)
        d_inp.ki = KEYBDINPUT(wVk=in_vk, wScan=in_scan, dwFlags=flags_down, time=0, dwExtraInfo=0)
        _send_inputs([d_inp])
        time.sleep(hold_ms / 1000.0)

        u_inp = INPUT(type=INPUT_KEYBOARD)
        u_inp.ki = KEYBDINPUT(wVk=in_vk, wScan=in_scan, dwFlags=flags_up, time=0, dwExtraInfo=0)
        _send_inputs([u_inp])
        if idx + 1 < repeat:
            time.sleep(interval_ms / 1000.0)


def capture_client(
    hwnd: int,
    out_path: Path,
    with_grid: bool = True,
    focus: bool = True,
) -> Dict[str, Any]:
    """Capture the client area via ImageGrab, check luminance, and save grid overlay."""
    if focus:
        bring_to_front(hwnd)
        time.sleep(0.1)
    geom = get_window_geometry(hwnd)
    bbox = tuple(geom["client_bbox"])
    img = ImageGrab.grab(bbox=bbox)
    arr = np.asarray(img, dtype=np.float32)
    mean_luma = float(arr.mean())

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)

    grid_path = None
    if with_grid:
        grid_img = img.copy()
        draw = ImageDraw.Draw(grid_img)
        w, h = grid_img.size
        font = ImageFont.load_default()
        for x in range(0, w, 50):
            major = (x % 100 == 0)
            color = (0, 255, 255) if major else (0, 120, 120)
            draw.line([(x, 0), (x, h)], fill=color, width=1)
            if major:
                draw.rectangle([x + 2, 2, x + 36, 15], fill=(0, 0, 0))
                draw.text((x + 4, 3), str(x), fill=(255, 255, 0), font=font)
        for y in range(0, h, 50):
            major = (y % 100 == 0)
            color = (0, 255, 255) if major else (0, 120, 120)
            draw.line([(0, y), (w, y)], fill=color, width=1)
            if major:
                draw.rectangle([2, y + 2, 36, y + 15], fill=(0, 0, 0))
                draw.text((4, y + 3), str(y), fill=(255, 255, 0), font=font)
        grid_path = out_path.with_name(out_path.stem + "_grid" + out_path.suffix)
        grid_img.save(grid_path)

    return {
        "image": str(out_path),
        "grid_image": str(grid_path) if grid_path else None,
        "size": list(img.size),
        "mean_luminance": round(mean_luma, 2),
        "is_black": mean_luma < 2.0,
    }


def _rpm_bytes(hproc: int, addr: int, size: int) -> Optional[bytes]:
    buf = ctypes.create_string_buffer(size)
    read_cnt = ctypes.c_size_t(0)
    ok = kernel32.ReadProcessMemory(
        hproc,
        ctypes.c_void_p(addr),
        buf,
        size,
        ctypes.byref(read_cnt),
    )
    if not ok or read_cnt.value != size:
        return None
    return buf.raw


def probe_memory(pid: int) -> Dict[str, Any]:
    """Read-only probe of DH GameState date, UI clock string, and zoom level."""
    res: Dict[str, Any] = {"pid": pid, "ok": False}
    hproc = kernel32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
    if not hproc:
        res["error"] = f"OpenProcess failed (winerr={ctypes.get_last_error()})"
        return res
    try:
        raw_ptr = _rpm_bytes(hproc, ADDR_GAMESTATE_PTR, 4)
        gs_ptr = struct.unpack("<I", raw_ptr)[0] if raw_ptr else 0
        res["gamestate_ptr"] = hex(gs_ptr)

        if gs_ptr:
            raw_date = _rpm_bytes(hproc, gs_ptr + OFF_GAMESTATE_DATE, 6)
            if raw_date:
                hour, day0, month0, flags, year = struct.unpack("<BBBBH", raw_date)
                m_name = MONTH_NAMES[month0] if 0 <= month0 < 12 else f"M{month0}"
                res["date"] = {
                    "hour": hour,
                    "day": day0 + 1,
                    "month": month0 + 1,
                    "month_name": m_name,
                    "year": year,
                    "flags": hex(flags),
                    "formatted": f"{hour}:00 {m_name} {day0 + 1}, {year}",
                }

        raw_clk = _rpm_bytes(hproc, ADDR_UI_CLOCK_STR, 40)
        if raw_clk:
            nul = raw_clk.find(b"\x00")
            s = raw_clk[: nul if nul != -1 else len(raw_clk)].decode("latin1", errors="replace")
            res["ui_clock"] = s

        raw_zoom = _rpm_bytes(hproc, ADDR_MAP_ZOOM, 4)
        if raw_zoom:
            res["zoom"] = struct.unpack("<i", raw_zoom)[0]

        raw_mm = _rpm_bytes(hproc, ADDR_MAPMODE, 4)
        if raw_mm:
            res["mapmode"] = struct.unpack("<i", raw_mm)[0]

        raw_xy = _rpm_bytes(hproc, ADDR_MAP_X, 8)
        if raw_xy:
            mx, my = struct.unpack("<ii", raw_xy)
            res["map_x"] = mx
            res["map_y"] = my

        res["ok"] = True
    finally:
        kernel32.CloseHandle(hproc)
    return res


def set_camera(pid: int, map_x: int, map_y: int) -> Dict[str, Any]:
    """Write world pixel camera coords (map_x, map_y) into 0x00A98468 / 0x00A9846C."""
    hproc = kernel32.OpenProcess(
        PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION,
        False,
        pid,
    )
    if not hproc:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        payload = struct.pack("<ii", int(map_x), int(map_y))
        written = ctypes.c_size_t(0)
        ok = kernel32.WriteProcessMemory(
            hproc,
            ctypes.c_void_p(ADDR_MAP_X),
            payload,
            len(payload),
            ctypes.byref(written),
        )
        if not ok or written.value != len(payload):
            raise ctypes.WinError(ctypes.get_last_error())
        readback = _rpm_bytes(hproc, ADDR_MAP_X, 8)
        rx, ry = struct.unpack("<ii", readback) if readback else (None, None)
        return {"ok": True, "written": [int(map_x), int(map_y)], "readback": [rx, ry]}
    finally:
        kernel32.CloseHandle(hproc)


def launch_dh(wait_window_sec: float = 30.0) -> Tuple[subprocess.Popen, int, int]:
    """Launch Darkest Hour.exe from DH_ROOT_DIR and wait for its main window."""
    existing = find_dh_pids()
    if existing:
        raise RuntimeError(f"Darkest Hour.exe already running (PIDs={existing}). Kill it first.")
    if not DH_EXE.exists():
        raise FileNotFoundError(f"Executable not found: {DH_EXE}")

    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | HIGH_PRIORITY_CLASS
    proc = subprocess.Popen([str(DH_EXE)], cwd=str(DH_ROOT_DIR), creationflags=flags)
    t0 = time.time()
    hwnd = None
    while time.time() - t0 < wait_window_sec:
        hwnd = find_window_for_pid(proc.pid)
        if hwnd:
            break
        if proc.poll() is not None:
            raise RuntimeError(f"Darkest Hour.exe exited prematurely with code {proc.returncode}")
        time.sleep(0.5)
    if not hwnd:
        raise TimeoutError(f"Timed out waiting for Darkest Hour window (PID={proc.pid})")
    return proc, proc.pid, hwnd


def kill_dh() -> List[int]:
    """Terminate any running Darkest Hour.exe processes (never touches x32dbg)."""
    killed: List[int] = []
    for pid in find_dh_pids():
        hproc = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
        if hproc:
            try:
                if kernel32.TerminateProcess(hproc, 0):
                    killed.append(pid)
            finally:
                kernel32.CloseHandle(hproc)
    return killed


def get_active_dh() -> Tuple[int, int]:
    pids = find_dh_pids()
    if not pids:
        raise RuntimeError("No running Darkest Hour.exe found.")
    pid = pids[0]
    hwnd = find_window_for_pid(pid)
    if not hwnd:
        raise RuntimeError(f"Darkest Hour.exe PID={pid} has no visible client window yet.")
    return pid, hwnd


def find_screensave_files() -> List[Path]:
    """Find ScreenSave*.bmp in both MOD_DIR and DH_ROOT_DIR."""
    hits: List[Path] = []
    for folder in (MOD_DIR, DH_ROOT_DIR):
        hits.extend(sorted(folder.glob("ScreenSave*.bmp")))
    return hits


def wait_for_main_menu(proc: subprocess.Popen, hwnd: int, timeout_sec: float = 150.0) -> float:
    """Poll until top-right version text on the Main Menu appears (handles cold HDD loads)."""
    t0 = time.time()
    time.sleep(3.0)
    while time.time() - t0 < timeout_sec:
        if proc.poll() is not None:
            raise RuntimeError(f"Darkest Hour.exe exited prematurely with code {proc.returncode}")
        bring_to_front(hwnd)
        geom = get_window_geometry(hwnd)
        x0, y0, _, _ = geom["client_bbox"]
        crop_bbox = (x0 + 1260, y0 + 120, x0 + 1465, y0 + 170)
        img = ImageGrab.grab(bbox=crop_bbox)
        arr = np.asarray(img, dtype=np.float32)
        if float(arr.max()) > 180.0 and float(arr.mean()) > 3.0:
            time.sleep(1.0)
            return round(time.time() - t0, 2)
        time.sleep(2.0)
    raise TimeoutError(f"Main menu did not become ready within {timeout_sec}s")


def prepare_session(
    cfg: Dict[str, Any],
    capture_dir: Optional[Path] = None,
    min_year: int = 1936,
) -> Tuple[subprocess.Popen, int, int, Dict[str, Any]]:
    """Cold-launch Darkest Hour, load configured scenario as observer, unpause, collapse ledger, and frame theatre."""
    t_start = time.time()
    meta: Dict[str, Any] = {"steps": {}}
    existing = find_dh_pids()
    if existing:
        raise RuntimeError(f"Darkest Hour.exe already running: {existing}")

    proc, pid, hwnd = launch_dh()
    geom = get_window_geometry(hwnd)
    meta["pid"] = pid
    meta["hwnd"] = hwnd
    meta["client_size"] = geom["client_size"]

    menu_timeout = float(cfg["timings"].get("main_menu_timeout_sec", 150.0))
    meta["main_menu_load_sec"] = wait_for_main_menu(proc, hwnd, timeout_sec=menu_timeout)
    if capture_dir is not None:
        meta["steps"]["01_main_menu"] = capture_client(
            hwnd, capture_dir / "verify_01_main_menu.png", with_grid=False
        )
    else:
        geom = get_window_geometry(hwnd)
        menu_arr = np.asarray(ImageGrab.grab(bbox=tuple(geom["client_bbox"])), dtype=np.float32)
        meta["steps"]["01_main_menu"] = {"mean_luminance": round(float(menu_arr.mean()), 2)}

    sp_x, sp_y = cfg["main_menu"]["single_player"]
    menu_luma = meta["steps"]["01_main_menu"]["mean_luminance"]
    for _attempt in range(2):
        click_client(hwnd, sp_x, sp_y)
        time.sleep(float(cfg["timings"]["after_single_player_sec"]))
        if capture_dir is not None:
            cap_scen = capture_client(
                hwnd, capture_dir / "verify_02_scenario_screen.png", with_grid=False
            )
            scen_luma = cap_scen["mean_luminance"]
        else:
            geom = get_window_geometry(hwnd)
            scen_arr = np.asarray(ImageGrab.grab(bbox=tuple(geom["client_bbox"])), dtype=np.float32)
            scen_luma = float(scen_arr.mean())
            cap_scen = {"mean_luminance": round(scen_luma, 2)}
        if abs(scen_luma - menu_luma) > 2.0:
            break
    meta["steps"]["02_scenario_screen"] = cap_scen

    sc_cfg = cfg["scenario_screen"]
    scw_x, scw_y = sc_cfg.get("scenario_entry", sc_cfg.get("scw_entry"))
    click_client(hwnd, scw_x, scw_y)
    time.sleep(0.8)

    and_x, and_y = sc_cfg.get("observer_flag", sc_cfg.get("andorra_flag"))
    click_client(hwnd, and_x, and_y)
    time.sleep(0.8)

    st_x, st_y = cfg["scenario_screen"]["start_button"]
    click_client(hwnd, st_x, st_y)
    load_timeout = float(cfg["timings"].get("scenario_load_timeout_sec", 150.0))
    t_load = time.time()
    loaded = False
    while time.time() - t_load < load_timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"Darkest Hour.exe exited during scenario load with code {proc.returncode}")
        pmem = probe_memory(pid)
        if pmem.get("ok") and pmem.get("date", {}).get("year", 0) >= min_year and pmem.get("ui_clock"):
            loaded = True
            break
        time.sleep(1.0)
    meta["scenario_load_sec"] = round(time.time() - t_load, 2)
    if not loaded:
        raise TimeoutError(f"Scenario did not load within {load_timeout}s (last={probe_memory(pid)})")
    time.sleep(1.0)
    if capture_dir is not None:
        meta["steps"]["03_briefing"] = capture_client(
            hwnd, capture_dir / "verify_03_briefing.png", with_grid=False
        )

    # Dismiss briefing
    if cfg.get("briefing", {}).get("use_enter", True):
        press_key("enter")
    else:
        bx, by = cfg["briefing"]["start_game_button"]
        click_client(hwnd, bx, by)
    time.sleep(1.5)

    # Ensure unpaused
    p1 = probe_memory(pid)
    time.sleep(2.5)
    p2 = probe_memory(pid)
    d1 = p1.get("date", {}).get("formatted")
    d2 = p2.get("date", {}).get("formatted")
    if d1 == d2:
        pause_mode = cfg.get("ingame", {}).get("pause_method", "vk")
        if pause_mode == "vk":
            press_key("pause", use_vk=True)
        elif pause_mode == "click_clock":
            cx, cy = cfg["ingame"]["clock_widget"]
            click_client(hwnd, cx, cy)
        else:
            press_key("pause", use_vk=False)
        time.sleep(3.0)
        p2 = probe_memory(pid)
    meta["clock_before"] = p1.get("date")
    meta["clock_after"] = p2.get("date")

    park = cfg["ingame"].get("cursor_park", [100, 420])

    # Collapse bottom ledger so it never obscures lower map region
    ledger_btn = cfg["ingame"].get("close_ledger_click")
    if ledger_btn:
        click_client(hwnd, ledger_btn[0], ledger_btn[1])
        move_client(hwnd, park[0], park[1])
        time.sleep(0.3)

    # Optional mapmode/home/zoom if scenario wasn't preset, then direct camera & province focus
    pm = cfg["ingame"].get("political_mapmode")
    if pm:
        click_client(hwnd, pm[0], pm[1])
        time.sleep(0.4)
    hkey = cfg["ingame"].get("home_key")
    if hkey:
        press_key(hkey)
        time.sleep(0.4)
    mm = cfg["ingame"].get("minimap_theatre", cfg["ingame"].get("minimap_spain"))
    if mm:
        click_client(hwnd, mm[0], mm[1])
        time.sleep(0.4)
    zkey = cfg["ingame"].get("zoom_out_key", "numpad_minus")
    zrep = int(cfg["ingame"].get("zoom_out_repeats", 0))
    if zrep > 0:
        press_key(zkey, repeat=zrep, interval_ms=250)
        time.sleep(0.6)

    cam = cfg["ingame"].get("camera_theatre", cfg["ingame"].get("camera_spain"))
    if cam:
        meta["camera_set"] = set_camera(pid, cam[0], cam[1])
        press_key("left")
        time.sleep(0.15)
        press_key("right")
        time.sleep(0.4)

    sel = cfg["ingame"].get("select_province_click")
    if sel:
        click_client(hwnd, sel[0], sel[1])
        move_client(hwnd, park[0], park[1])
        time.sleep(0.5)

    meta["probe_final"] = probe_memory(pid)
    meta["startup_elapsed_sec"] = round(time.time() - t_start, 2)
    return proc, pid, hwnd, meta


def run_verify_flow(cfg_path: Path, calib_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Run full cold-start verification using calibrated ui_coords JSON."""
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    t_start = time.time()
    out_dir = calib_dir or CALIB_SCREENS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    _proc, _pid, hwnd, report = prepare_session(cfg, capture_dir=out_dir)
    report["steps"]["04_theatre_framed"] = capture_client(
        hwnd, out_dir / "verify_04_theatre_framed.png", with_grid=False
    )
    report["elapsed_sec"] = round(time.time() - t_start, 2)

    killed = kill_dh()
    report["killed_pids"] = killed
    return report


prepare_scw_session = prepare_session


def main() -> None:
    parser = argparse.ArgumentParser(description="Darkest Hour theatre UI calibration & probe tool")
    parser.add_argument("--work-dir", type=Path, default=None, help="Directory for calibration screenshots (default: <mod>/dh_tuning_calib)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_launch = sub.add_parser("launch", help="Launch Darkest Hour.exe and capture initial screen")
    p_launch.add_argument("--wait-menu", type=float, default=20.0, help="Seconds to wait after window appears")
    p_launch.add_argument("--capture", default="01_main_menu", help="Output screenshot stem (empty to skip)")
    p_launch.add_argument("--hold", action="store_true", help="Keep process running until DH exits (for daemon tasks)")

    sub.add_parser("status", help="Show active Darkest Hour window geometry & PIDs")

    p_cap = sub.add_parser("capture", help="Capture client screenshot (+ grid)")
    p_cap.add_argument("name", help="Screenshot stem under calib_screens/")
    p_cap.add_argument("--no-grid", action="store_true")
    p_cap.add_argument("--no-focus", action="store_true")

    p_clk = sub.add_parser("click", help="Click client (cx, cy) via SendInput")
    p_clk.add_argument("cx", type=int)
    p_clk.add_argument("cy", type=int)
    p_clk.add_argument("--button", choices=["left", "right"], default="left")
    p_clk.add_argument("--after-wait", type=float, default=1.5)
    p_clk.add_argument("--capture", default="")

    p_key = sub.add_parser("key", help="Send keypress via SendInput")
    p_key.add_argument("keyname", choices=sorted(KEY_MAP.keys()))
    p_key.add_argument("--repeat", type=int, default=1)
    p_key.add_argument("--use-vk", action="store_true")
    p_key.add_argument("--after-wait", type=float, default=1.0)
    p_key.add_argument("--capture", default="")

    sub.add_parser("probe", help="Read live date/clock/zoom/camera from process memory")

    p_cam = sub.add_parser("set-camera", help="Write map camera (map_x, map_y) via WriteProcessMemory")
    p_cam.add_argument("x", type=int)
    p_cam.add_argument("y", type=int)
    p_cam.add_argument("--after-wait", type=float, default=0.5)
    p_cam.add_argument("--capture", default="")

    p_wclk = sub.add_parser("wait-clock", help="Sample memory clock over N seconds")
    p_wclk.add_argument("--seconds", type=float, default=5.0)

    p_ver = sub.add_parser("verify-flow", help="Run full automated verify flow from ui_coords.json")
    p_ver.add_argument("--config", type=Path, default=DEFAULT_COORDS_PATH)

    sub.add_parser("kill", help="Terminate running Darkest Hour.exe")

    args = parser.parse_args()
    global CALIB_SCREENS_DIR
    if args.work_dir is not None:
        CALIB_SCREENS_DIR = Path(args.work_dir) / "notes" / "calib_screens"

    if args.cmd == "launch":
        t0 = time.time()
        proc, pid, hwnd = launch_dh()
        win_sec = round(time.time() - t0, 2)
        if args.wait_menu > 0:
            time.sleep(args.wait_menu)
        geom = get_window_geometry(hwnd)
        out: Dict[str, Any] = {
            "pid": pid,
            "hwnd": hwnd,
            "window_appear_sec": win_sec,
            "total_wait_sec": round(time.time() - t0, 2),
            "geometry": geom,
        }
        if args.capture:
            out["capture"] = capture_client(hwnd, CALIB_SCREENS_DIR / f"{args.capture}.png")
        print(json.dumps(out, indent=2), flush=True)
        if args.hold:
            proc.wait()

    elif args.cmd == "status":
        pids = find_dh_pids()
        out = {"pids": pids, "windows": []}
        for p in pids:
            hw = find_window_for_pid(p)
            if hw:
                out["windows"].append(get_window_geometry(hw))
        print(json.dumps(out, indent=2))

    elif args.cmd == "capture":
        _pid, hwnd = get_active_dh()
        res = capture_client(
            hwnd,
            CALIB_SCREENS_DIR / f"{args.name}.png",
            with_grid=not args.no_grid,
            focus=not args.no_focus,
        )
        print(json.dumps(res, indent=2))

    elif args.cmd == "click":
        _pid, hwnd = get_active_dh()
        sx, sy = click_client(hwnd, args.cx, args.cy, button=args.button)
        time.sleep(args.after_wait)
        out = {"clicked_client": [args.cx, args.cy], "clicked_screen": [sx, sy]}
        if args.capture:
            out["capture"] = capture_client(hwnd, CALIB_SCREENS_DIR / f"{args.capture}.png")
        print(json.dumps(out, indent=2))

    elif args.cmd == "key":
        _pid, hwnd = get_active_dh()
        bring_to_front(hwnd)
        press_key(args.keyname, repeat=args.repeat, use_vk=args.use_vk)
        time.sleep(args.after_wait)
        out = {"key": args.keyname, "repeat": args.repeat, "use_vk": args.use_vk}
        if args.capture:
            out["capture"] = capture_client(hwnd, CALIB_SCREENS_DIR / f"{args.capture}.png")
        print(json.dumps(out, indent=2))

    elif args.cmd == "probe":
        pid, _hwnd = get_active_dh()
        print(json.dumps(probe_memory(pid), indent=2))

    elif args.cmd == "set-camera":
        pid, hwnd = get_active_dh()
        res = set_camera(pid, args.x, args.y)
        move_client(hwnd, 955, 506)
        time.sleep(args.after_wait)
        out: Dict[str, Any] = {"camera": res, "probe": probe_memory(pid)}
        if args.capture:
            out["capture"] = capture_client(hwnd, CALIB_SCREENS_DIR / f"{args.capture}.png")
        print(json.dumps(out, indent=2))

    elif args.cmd == "wait-clock":
        pid, _hwnd = get_active_dh()
        p1 = probe_memory(pid)
        time.sleep(args.seconds)
        p2 = probe_memory(pid)
        print(json.dumps({"before": p1, "after": p2, "elapsed": args.seconds}, indent=2))

    elif args.cmd == "verify-flow":
        res = run_verify_flow(args.config, calib_dir=CALIB_SCREENS_DIR)
        print(json.dumps(res, indent=2))

    elif args.cmd == "kill":
        killed = kill_dh()
        print(json.dumps({"killed_pids": killed}, indent=2))


if __name__ == "__main__":
    main()
