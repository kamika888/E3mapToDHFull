"""
dh_runner.py - Config-driven hands-free Darkest Hour AI-vs-AI theatre playthrough orchestrator,
live watcher, archiver (monthly .eug, stem_debug.csv, Diplomatic zoom=0 screenshots), and analyzer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Set

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dh_calibrate as dc  # noqa: E402
import dh_analyze as da    # noqa: E402
import dh_map as dm        # noqa: E402

MOD_DIR = dc.MOD_DIR
DH_ROOT_DIR = dc.DH_ROOT_DIR
SAVE_GAMES_DIR = MOD_DIR / "scenarios" / "save games"
SWITCH_AI_PATH = DH_ROOT_DIR / "SwitchAI.txt"

VK_SCROLL = 0x91
HWND_BOTTOM = 1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

MONTH_MAP = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}


def _wait_file_stable(path: Path, stable_sec: float = 2.0, timeout_sec: float = 30.0) -> bool:
    t0 = time.time()
    last_size = -1
    last_change = time.time()
    while time.time() - t0 < timeout_sec:
        if not path.exists():
            time.sleep(0.25)
            continue
        sz = path.stat().st_size
        if sz > 0 and sz == last_size:
            if time.time() - last_change >= stable_sec:
                return True
        else:
            last_size = sz
            last_change = time.time()
        time.sleep(0.35)
    return path.exists() and path.stat().st_size > 0


def _git_snapshot() -> Dict[str, Any]:
    st = subprocess.run(["git", "status", "--short"], cwd=str(MOD_DIR), capture_output=True, text=True)
    df = subprocess.run(["git", "diff"], cwd=str(MOD_DIR), capture_output=True)
    return {
        "git_status": st.stdout.strip().splitlines(),
        "git_diff_sha256": hashlib.sha256(df.stdout).hexdigest(),
        "git_diff_bytes": len(df.stdout),
    }


def _grab_theatre_screen(
    pid: int,
    hwnd: int,
    cfg: Dict[str, Any],
    out_png: Path,
    ocean_park: bool,
) -> None:
    cam_theatre = cfg["ingame"].get("camera_theatre", cfg["ingame"].get("camera_spain"))
    cam_ocean = cfg["ingame"].get("camera_ocean")
    park = cfg["ingame"].get("cursor_park", [100, 420])
    if cam_theatre:
        dc.set_camera(pid, cam_theatre[0], cam_theatre[1])
    dc.move_client(hwnd, park[0], park[1])
    time.sleep(0.45)
    dc.capture_client(hwnd, out_png, with_grid=False, focus=False)
    if ocean_park and cam_ocean:
        dc.set_camera(pid, cam_ocean[0], cam_ocean[1])


def _is_pause_requested(pause_file: Path, use_scroll_lock: bool = True) -> bool:
    """Scroll Lock ON = free to proceed; Scroll Lock OFF or PAUSE file = pause requested."""
    if pause_file.exists():
        return True
    if use_scroll_lock:
        return (dc.user32.GetKeyState(VK_SCROLL) & 1) == 0
    return False


def _wait_until_unpaused(
    pid: Optional[int],
    hwnd: Optional[int],
    cfg: Dict[str, Any],
    pause_file: Path,
    ocean_park: bool,
    use_scroll_lock: bool,
) -> bool:
    if not _is_pause_requested(pause_file, use_scroll_lock):
        return False

    if pid and hwnd:
        d0 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
        time.sleep(1.5)
        d1 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
        if d0 and d1 and d0 != d1:
            dc.bring_to_front(hwnd)
            dc.press_key("pause", use_vk=True)
            time.sleep(0.4)
            d2 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
            time.sleep(1.0)
            d3 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
            if d2 and d3 and d2 != d3:
                dc.press_key("pause", use_vk=True)
                time.sleep(0.4)
        dc.user32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    print(
        f"[PAUSE] Paused DH and sent to background (Scroll Lock OFF or {pause_file.name}). Turn Scroll Lock ON to resume...",
        flush=True,
    )
    while _is_pause_requested(pause_file, use_scroll_lock):
        if pid and not dc.find_dh_pids():
            break
        time.sleep(1.0)

    if pid and hwnd and pid in dc.find_dh_pids():
        dc.bring_to_front(hwnd)
        cam_theatre = cfg["ingame"].get("camera_theatre", cfg["ingame"].get("camera_spain"))
        cam = cfg["ingame"].get("camera_ocean") if ocean_park else cam_theatre
        if cam:
            dc.set_camera(pid, cam[0], cam[1])
        d0 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
        time.sleep(1.5)
        d1 = dc.probe_memory(pid).get("date", {}).get("formatted", "")
        if d0 == d1:
            dc.press_key("pause", use_vk=True)
            time.sleep(0.3)
        print("[RESUME] Resumed playthrough.", flush=True)
    return True


def run_playthrough(
    run_id: str,
    theatre_cfg_path: Path,
    ui_cfg_path: Path,
    work_dir: Path,
    max_year: int = 1939,
    max_month: int = 9,
    ocean_park: bool = True,
    midmonth: bool = True,
    early_abort: bool = False,
    use_scroll_lock: bool = True,
) -> Dict[str, Any]:
    with open(ui_cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    tcfg = da.load_theatre_config(theatre_cfg_path)

    pause_file = work_dir / "PAUSE"
    runs_dir = work_dir / "runs"
    observer_name = tcfg.get("observer_name", "Andorra")
    autosave_glob = f"AutoSave_{observer_name}_*"
    autosave_re = re.compile(rf"^AutoSave_{re.escape(observer_name)}_(\d{{4}})_([A-Za-z]+)_1\.eug$")

    start_ym = tcfg.get("start_ym", "1936_07")
    active_start_ym = tcfg.get("active_start_ym", "1936_08")
    min_year = int(start_ym.split("_")[0])
    a_key = tcfg["side_a"]["key"]
    b_key = tcfg["side_b"]["key"]
    a_core_n = len(tcfg["side_a"]["cores"])
    b_core_n = len(tcfg["side_b"]["cores"])
    mm_win = tcfg.get("midmonth_window")

    _wait_until_unpaused(None, None, cfg, pause_file, ocean_park, use_scroll_lock)

    existing = dc.find_dh_pids()
    if existing:
        raise RuntimeError(f"Darkest Hour.exe already running (PIDs={existing}). Kill it first.")

    run_dir = runs_dir / run_id
    if run_dir.exists():
        raise FileExistsError(f"Run directory already exists: {run_dir}")
    for sub in ("saves", "stem", "screens", "maps", "logs"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    # Save a copy of the theatre config inside the run folder so future run/compare is self-contained
    (run_dir / "theatre_config.json").write_text(json.dumps(tcfg, indent=2), encoding="utf-8")

    for stale in SAVE_GAMES_DIR.glob(autosave_glob):
        stale.unlink()
    if SWITCH_AI_PATH.exists():
        SWITCH_AI_PATH.write_bytes(b"")

    meta: Dict[str, Any] = {
        "run_id": run_id,
        "theatre": tcfg.get("name", "theatre"),
        "observer_name": observer_name,
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "max_ym": f"{max_year:04d}_{max_month:02d}",
        "ocean_park": ocean_park,
        "midmonth": midmonth,
        "early_abort": early_abort,
        "git": _git_snapshot(),
    }
    (run_dir / "run_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    t_run_start = time.time()
    archived_files: Set[str] = set()
    midmonth_captured: Set[str] = set()
    stop_reason = "unknown"

    proc, pid, hwnd, startup_meta = dc.prepare_session(cfg, capture_dir=None, min_year=min_year)
    meta["startup"] = startup_meta
    print(
        f"[{run_id}] Started PID={pid} in {startup_meta['startup_elapsed_sec']}s "
        f"(menu={startup_meta['main_menu_load_sec']}s, scen={startup_meta['scenario_load_sec']}s)",
        flush=True,
    )

    try:
        opening_name = tcfg.get("opening_screen_name", f"{start_ym}_open.png")
        dc.capture_client(hwnd, run_dir / "screens" / opening_name, with_grid=False, focus=False)
        if ocean_park and cfg["ingame"].get("camera_ocean"):
            oc = cfg["ingame"]["camera_ocean"]
            dc.set_camera(pid, oc[0], oc[1])

        last_date_str = ""
        last_date_ts = time.time()
        stall_recovery_tried = False

        while True:
            if _wait_until_unpaused(pid, hwnd, cfg, pause_file, ocean_park, use_scroll_lock):
                last_date_ts = time.time()
                stall_recovery_tried = False

            if proc.poll() is not None:
                stop_reason = f"process_exited_code_{proc.returncode}"
                print(f"[{run_id}] WARNING: Darkest Hour exited prematurely ({stop_reason})", flush=True)
                break

            pm = dc.probe_memory(pid)
            d = pm.get("date", {})
            d_str = d.get("formatted", "")
            yr, mo, dy = d.get("year", 0), d.get("month", 0), d.get("day", 0)

            if d_str and d_str != last_date_str:
                last_date_str = d_str
                last_date_ts = time.time()
                stall_recovery_tried = False
            elif time.time() - last_date_ts > 120.0:
                if not stall_recovery_tried:
                    stall_recovery_tried = True
                    print(f"[{run_id}] Stall detected at '{last_date_str}' (>120s). Capturing & trying Enter/Pause...", flush=True)
                    _grab_theatre_screen(pid, hwnd, cfg, run_dir / "screens" / f"stall_{yr:04d}_{mo:02d}_{dy:02d}.png", ocean_park)
                    dc.bring_to_front(hwnd)
                    dc.press_key("enter")
                    time.sleep(1.5)
                    pm2 = dc.probe_memory(pid)
                    if pm2.get("date", {}).get("formatted") == last_date_str:
                        dc.press_key("pause", use_vk=True)
                        time.sleep(1.5)
                elif time.time() - last_date_ts > 240.0:
                    stop_reason = f"stalled_at_{last_date_str}"
                    print(f"[{run_id}] ERROR: Unrecoverable stall ({stop_reason})", flush=True)
                    break

            if midmonth and mm_win:
                mw_y = int(mm_win.get("year", 0))
                mw_sm = int(mm_win.get("start_month", 1))
                mw_em = int(mm_win.get("end_month", 12))
                mw_d = int(mm_win.get("day", 15))
                if yr == mw_y and mw_sm <= mo <= mw_em and dy >= mw_d:
                    ym_key = f"{yr:04d}_{mo:02d}"
                    if ym_key not in midmonth_captured:
                        midmonth_captured.add(ym_key)
                        _grab_theatre_screen(pid, hwnd, cfg, run_dir / "screens" / f"{ym_key}_{mw_d:02d}.png", ocean_park)

            new_saves = []
            for p in sorted(SAVE_GAMES_DIR.glob(f"AutoSave_{observer_name}_*.eug")):
                if p.name in archived_files:
                    continue
                m = autosave_re.match(p.name)
                if not m:
                    continue
                s_yr = int(m.group(1))
                s_mo = MONTH_MAP.get(m.group(2), 0)
                if s_mo == 0:
                    continue
                new_saves.append((s_yr, s_mo, p))
            new_saves.sort()

            should_stop = False
            for s_yr, s_mo, src_eug in new_saves:
                if not _wait_file_stable(src_eug, stable_sec=2.0, timeout_sec=30.0):
                    continue
                archived_files.add(src_eug.name)
                ym = f"{s_yr:04d}_{s_mo:02d}"
                dst_eug = run_dir / "saves" / f"{ym}.eug"
                shutil.copy2(src_eug, dst_eug)

                stem_src = DH_ROOT_DIR / "stem_debug.csv"
                if stem_src.exists():
                    shutil.copy2(stem_src, run_dir / "stem" / f"stem_{ym}.csv")

                _grab_theatre_screen(pid, hwnd, cfg, run_dir / "screens" / f"{ym}_01.png", ocean_park)

                snap = da.parse_save(dst_eug, tcfg)
                sa_d = snap["coalition"][a_key]
                sb_d = snap["coalition"][b_key]
                g = snap["graph"]
                corr_str = " ".join(f"{cid}:{'Y' if ok else 'N'}" for cid, ok in g.get("corridors", {}).items())
                pkt_str = " ".join(
                    f"{pid}:{'CUT/' if (info.get('linked') is False) else ''}{info['held']}/{info['total']}"
                    for pid, info in g.get("pockets", {}).items()
                )
                print(
                    f"[{ym}] {a_key}:{sa_d['provs_theatre']:2d}p/{sa_d['land_divs']:2d}d(str={sa_d['total_str']:.0f},org={sa_d['avg_org']:.1f}) "
                    f"vs {b_key}:{sb_d['provs_theatre']:2d}p/{sb_d['land_divs']:2d}d(str={sb_d['total_str']:.0f},org={sb_d['avg_org']:.1f}) | "
                    f"C:{g['side_a_cores_held']}/{a_core_n}-{g['side_b_cores_held']}/{b_core_n} "
                    f"{corr_str} {pkt_str} Enc:{g['enc_side_a_divs']}/{g['enc_side_b_divs']} active={snap['war_active']}",
                    flush=True,
                )

                if ym >= active_start_ym and not snap["war_active"]:
                    stop_reason = f"war_ended_{ym}"
                    should_stop = True
                    break
                if (s_yr, s_mo) >= (max_year, max_month):
                    stop_reason = f"time_limit_{ym}"
                    should_stop = True
                    break
                if early_abort and ym >= active_start_ym:
                    if (a_core_n >= 3 and g["side_a_cores_held"] <= a_core_n - 2) or (
                        b_core_n >= 3 and g["side_b_cores_held"] <= b_core_n - 2
                    ):
                        stop_reason = f"early_abort_{ym}"
                        should_stop = True
                        break

            if should_stop:
                break
            time.sleep(2.0)

    finally:
        killed = dc.kill_dh()
        for log_name in ("history.txt", "SwitchAI.txt", "savedebug.txt"):
            src_log = DH_ROOT_DIR / log_name
            if src_log.exists() and (log_name != "SwitchAI.txt" or src_log.stat().st_size > 0):
                shutil.copy2(src_log, run_dir / "logs" / log_name)
        meta["finished_at"] = datetime.now().isoformat(timespec="seconds")
        meta["wall_sec"] = round(time.time() - t_run_start, 2)
        meta["stop_reason"] = stop_reason
        meta["killed_pids"] = killed
        (run_dir / "run_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    save_list = sorted((run_dir / "saves").glob("*.eug"))
    result: Dict[str, Any] = {"run_id": run_id, "stop_reason": stop_reason, "wall_sec": meta["wall_sec"], "saves": len(save_list)}
    if save_list:
        metrics = da.analyze_run(run_dir, tcfg)
        timelines = dm.render_run_timelines(run_dir, tcfg)
        result["scorecard"] = metrics["scorecard"]
        result["timelines"] = timelines
        result["report"] = str(run_dir / "report.md")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run unattended Darkest Hour theatre AI-vs-AI playthrough")
    parser.add_argument("--run-id", required=True, help="Unique run folder name under <work-dir>/runs/")
    parser.add_argument("--theatre-config", type=Path, default=SCRIPT_DIR.parent / "examples" / "scw_theatre.json")
    parser.add_argument("--ui-config", "--config", dest="ui_config", type=Path, default=dc.DEFAULT_COORDS_PATH)
    parser.add_argument("--work-dir", type=Path, default=None, help="Output root dir (default: <mod>/<theatre>_tuning)")
    parser.add_argument("--max-year", type=int, default=1939)
    parser.add_argument("--max-month", type=int, default=9)
    parser.add_argument("--no-ocean-park", action="store_true")
    parser.add_argument("--no-midmonth", action="store_true")
    parser.add_argument("--early-abort", action="store_true")
    parser.add_argument("--no-scroll-lock", action="store_true", help="Ignore Scroll Lock key state; only honor <work-dir>/PAUSE")
    parser.add_argument("--runs", type=int, default=1, help="Number of sequential runs (suffixed _r1.._rN when >1)")
    args = parser.parse_args()

    tcfg = da.load_theatre_config(args.theatre_config)
    work_dir = args.work_dir or (MOD_DIR / f"{tcfg.get('name', 'theatre')}_tuning")
    use_sl = not args.no_scroll_lock

    if args.runs <= 1:
        res = run_playthrough(
            run_id=args.run_id,
            theatre_cfg_path=args.theatre_config,
            ui_cfg_path=args.ui_config,
            work_dir=work_dir,
            max_year=args.max_year,
            max_month=args.max_month,
            ocean_park=not args.no_ocean_park,
            midmonth=not args.no_midmonth,
            early_abort=args.early_abort,
            use_scroll_lock=use_sl,
        )
        print("\n=== RUN COMPLETE ===")
        print(json.dumps(res, indent=2))
    else:
        batch = []
        for idx in range(1, args.runs + 1):
            sub_id = f"{args.run_id}_r{idx}"
            res = run_playthrough(
                run_id=sub_id,
                theatre_cfg_path=args.theatre_config,
                ui_cfg_path=args.ui_config,
                work_dir=work_dir,
                max_year=args.max_year,
                max_month=args.max_month,
                ocean_park=not args.no_ocean_park,
                midmonth=not args.no_midmonth,
                early_abort=args.early_abort,
                use_scroll_lock=use_sl,
            )
            sc_tot = res.get("scorecard", {}).get("scores", {}).get("total_100")
            winner = res.get("scorecard", {}).get("winner")
            war_end = res.get("scorecard", {}).get("war_end_ym")
            batch.append({
                "run_id": sub_id,
                "score": sc_tot,
                "winner": winner,
                "war_end": war_end,
                "stop_reason": res.get("stop_reason"),
                "wall_sec": res.get("wall_sec"),
            })
        scores = [b["score"] for b in batch if b["score"] is not None]
        summary = {
            "base_run_id": args.run_id,
            "work_dir": str(work_dir),
            "runs": batch,
            "mean_score": round(sum(scores) / len(scores), 2) if scores else None,
        }
        print("\n=== BATCH COMPLETE ===")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
