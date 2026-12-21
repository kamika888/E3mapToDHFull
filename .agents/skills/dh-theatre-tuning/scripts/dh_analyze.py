"""
dh_analyze.py - Config-driven Darkest Hour E3mapToDHFull theatre savegame, graph,
STEM telemetry, churn/transit-time, and 100-point historical scorecard analyzer.
"""

from __future__ import annotations

import argparse
from collections import Counter, deque
import csv
import glob
import json
import re
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


def find_mod_dir(start: Optional[Path] = None) -> Path:
    """Locate the mod root by walking upward for db/ and scenarios/ directories."""
    for base in [Path.cwd().resolve(), (start or Path(__file__)).resolve().parent]:
        for cand in [base, *base.parents]:
            if (cand / "db").is_dir() and (cand / "scenarios").is_dir():
                return cand
    raise FileNotFoundError("Could not locate Darkest Hour mod directory (expected db/ and scenarios/).")


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_THEATRE_CONFIG = SCRIPT_DIR.parent / "examples" / "scw_theatre.json"
MOD_DIR = find_mod_dir(SCRIPT_DIR)

PROVINCE_CSV = MOD_DIR / "map" / "Map_3" / "Province.csv"
PROVINCE_NAMES_CSV = MOD_DIR / "config" / "province_names.csv"
ADJACENT_TBL = MOD_DIR / "map" / "Map_3" / "adjacent.tbl"
ADJ_DEFS_CSV = MOD_DIR / "map" / "Map_3" / "adj-defs.csv"

MONTH_TO_NUM = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}

DIV_TYPE_NAMES = {
    0: "infantry",
    1: "cavalry",
    2: "motorized",
    3: "mechanized",
    4: "light_armor",
    5: "armor",
    6: "paratrooper",
    7: "marine",
    8: "bergsjaeger",
    9: "garrison",
    10: "hq",
    11: "militia",
}

AI_ROLE_NAMES = {
    0: "unassigned",
    1: "garrison",
    2: "front",
    3: "invasion",
}


def load_theatre_config(cfg_path: Optional[Path] = None, run_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load theatre JSON config from explicit path, <run_dir>/theatre_config.json, or bundled SCW example."""
    if cfg_path is not None:
        return json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    if run_dir is not None:
        rd_cfg = Path(run_dir) / "theatre_config.json"
        if rd_cfg.exists():
            return json.loads(rd_cfg.read_text(encoding="utf-8"))
    return json.loads(DEFAULT_THEATRE_CONFIG.read_text(encoding="utf-8"))


class StaticMapData:
    def __init__(self) -> None:
        self.pnames: Dict[int, str] = {}
        self.provs: Dict[int, Dict[str, Any]] = {}
        self.land_adj: Dict[int, Set[int]] = {}
        self.theatre_provs: Set[int] = set()
        self._load()

    def _load(self) -> None:
        if PROVINCE_NAMES_CSV.exists():
            with open(PROVINCE_NAMES_CSV, encoding="latin1") as f:
                for row in csv.reader(f, delimiter=";"):
                    if row and row[0].startswith("PROV"):
                        try:
                            self.pnames[int(row[0][4:])] = row[1]
                        except ValueError:
                            pass

        with open(PROVINCE_CSV, encoding="latin1") as f:
            for row in csv.reader(f, delimiter=";"):
                if not row or not row[0].isdigit():
                    continue
                pid = int(row[0])
                area = row[2] if len(row) > 2 else ""
                region = row[3] if len(row) > 3 else ""
                terrain = row[6] if len(row) > 6 else ""
                port_sea = int(row[13]) if len(row) > 13 and row[13].isdigit() else 0
                ic = int(row[14]) if len(row) > 14 and row[14].isdigit() else 0
                city_x = int(row[20]) if len(row) > 20 and row[20].isdigit() else 0
                city_y = int(row[21]) if len(row) > 21 and row[21].isdigit() else 0
                army_x = int(row[22]) if len(row) > 22 and row[22].isdigit() else city_x
                army_y = int(row[23]) if len(row) > 23 and row[23].isdigit() else city_y
                is_land = terrain not in ("", "Ocean", "Lake", "River") and region != ""
                self.provs[pid] = {
                    "id": pid,
                    "name": self.pnames.get(pid, row[1]),
                    "area": area,
                    "region": region,
                    "terrain": terrain,
                    "port_seazone": port_sea,
                    "ic": ic,
                    "x": city_x,
                    "y": city_y,
                    "army_x": army_x,
                    "army_y": army_y,
                    "is_land": is_land,
                }

        raw = ADJACENT_TBL.read_bytes()
        n_prov = 8022
        offs = struct.unpack_from(f"<{n_prov}I", raw, 0)
        ds = n_prov * 4
        adj: Dict[int, Set[int]] = {}
        for pid in range(1, 8021):
            pinfo = self.provs.get(pid)
            if not pinfo or not pinfo["is_land"]:
                continue
            s_set: Set[int] = set()
            for idx in range(offs[pid], offs[pid + 1]):
                tgt, _atype, _pad = struct.unpack_from("<3I", raw, ds + idx * 12)
                tinfo = self.provs.get(tgt)
                if tinfo and tinfo["is_land"]:
                    s_set.add(tgt)
            adj[pid] = s_set

        if ADJ_DEFS_CSV.exists():
            with open(ADJ_DEFS_CSV, encoding="latin1") as f:
                for row in csv.reader(f, delimiter=";"):
                    if len(row) < 3 or not row[0].isdigit() or not row[1].isdigit():
                        continue
                    a, b = int(row[0]), int(row[1])
                    kind = row[2].strip().lower()
                    if kind in ("impassable", "sea"):
                        adj.get(a, set()).discard(b)
                        adj.get(b, set()).discard(a)
        self.land_adj = adj

    def select_theatre_provs(self, tcfg: Dict[str, Any]) -> Set[int]:
        regions = set(tcfg.get("regions", []))
        areas = set(tcfg.get("areas", []))
        extras = {int(p) for p in tcfg.get("extra_provinces", [])}
        selected: Set[int] = set(extras)
        for pid, info in self.provs.items():
            if not info["is_land"]:
                continue
            if info["region"] in regions or info["area"] in areas:
                selected.add(pid)
        return selected


_MAP_CACHE: Optional[StaticMapData] = None


def get_map_data(tcfg: Optional[Dict[str, Any]] = None) -> StaticMapData:
    global _MAP_CACHE
    if _MAP_CACHE is None:
        _MAP_CACHE = StaticMapData()
    if tcfg is not None:
        _MAP_CACHE.theatre_provs = _MAP_CACHE.select_theatre_provs(tcfg)
    return _MAP_CACHE


def _extract_brace_block(text: str, open_brace_idx: int) -> Tuple[str, int]:
    depth = 1
    i = open_brace_idx + 1
    n = len(text)
    in_quote = False
    while i < n and depth > 0:
        ch = text[i]
        if ch == '"':
            in_quote = not in_quote
        elif not in_quote:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
        i += 1
    return text[open_brace_idx:i], i


def _bfs_reachable(start: int, allowed: Set[int], adj: Dict[int, Set[int]]) -> Set[int]:
    if start not in allowed:
        return set()
    seen = {start}
    q = deque([start])
    while q:
        cur = q.popleft()
        for nb in adj.get(cur, ()):
            if nb in allowed and nb not in seen:
                seen.add(nb)
                q.append(nb)
    return seen


def _connected_components(nodes: Set[int], adj: Dict[int, Set[int]]) -> List[Set[int]]:
    rem = set(nodes)
    comps: List[Set[int]] = []
    while rem:
        seed = next(iter(rem))
        comp = _bfs_reachable(seed, rem, adj)
        comps.append(comp)
        rem -= comp
    comps.sort(key=len, reverse=True)
    return comps


def parse_save(eug_path: Path, theatre_cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Parse a Darkest Hour .eug savegame and compute theatre metrics."""
    tcfg = theatre_cfg or load_theatre_config(None)
    mdata = get_map_data(tcfg)
    theatre_provs = mdata.theatre_provs

    side_a = tcfg["side_a"]
    side_b = tcfg["side_b"]
    a_key, b_key = side_a["key"], side_b["key"]
    a_tags = tuple(side_a["tags"])
    b_tags = tuple(side_b["tags"])
    all_tags = a_tags + b_tags
    a_cores = {int(k): v for k, v in side_a["cores"].items()}
    b_cores = {int(k): v for k, v in side_b["cores"].items()}
    island_offmap = {int(p) for p in tcfg.get("island_or_offmap_provs", [])}
    key_events = {int(e) for e in tcfg.get("key_events", [])}

    raw = eug_path.read_bytes().decode("latin1")
    prov_marker = raw.find("\nprovince = {")
    if prov_marker == -1:
        prov_marker = raw.find("\ncountry = {")
    gd = raw[: prov_marker if prov_marker != -1 else len(raw)]

    date_dict = {"year": 0, "month": 0, "day": 0, "hour": 0, "ym": "0000_00"}
    sd_m = re.search(r"\bstartdate\s*=\s*\{([^}]*)\}", gd)
    if sd_m:
        sb = sd_m.group(1)
        ym_m = re.search(r"\byear\s*=\s*(\d+)", sb)
        mm_m = re.search(r"\bmonth\s*=\s*(\w+)", sb)
        dm_m = re.search(r"\bday\s*=\s*(\d+)", sb)
        hm_m = re.search(r"\bhour\s*=\s*(\d+)", sb)
        yr = int(ym_m.group(1)) if ym_m else 0
        mo = MONTH_TO_NUM.get(mm_m.group(1).lower(), 0) if mm_m else 0
        dy = (int(dm_m.group(1)) + 1) if dm_m else 1
        hr = int(hm_m.group(1)) if hm_m else 0
        date_dict = {"year": yr, "month": mo, "day": dy, "hour": hr, "ym": f"{yr:04d}_{mo:02d}"}

    war_active = False
    active_wars: List[Dict[str, Any]] = []
    a_set, b_set = set(a_tags), set(b_tags)
    for wm in re.finditer(r"\bwar\s*=\s*\{", gd):
        wblk, _ = _extract_brace_block(gd, wm.end() - 1)
        att_tags: List[str] = []
        def_tags: List[str] = []
        att_m = re.search(r"\battackers\s*=\s*\{", wblk)
        def_m = re.search(r"\bdefenders\s*=\s*\{", wblk)
        if att_m:
            ablk, _ = _extract_brace_block(wblk, att_m.end() - 1)
            pm = re.search(r"\bparticipant\s*=\s*\{([^}]*)\}", ablk)
            if pm:
                att_tags = pm.group(1).split()
        if def_m:
            dblk, _ = _extract_brace_block(wblk, def_m.end() - 1)
            pm = re.search(r"\bparticipant\s*=\s*\{([^}]*)\}", dblk)
            if pm:
                def_tags = pm.group(1).split()
        all_p = set(att_tags) | set(def_tags)
        if (a_set & all_p) and (b_set & all_p):
            war_active = True
            active_wars.append({"attackers": att_tags, "defenders": def_tags})

    combats: List[Dict[str, Any]] = []
    for cm in re.finditer(r"(?m)^combat\s*=\s*\{", raw):
        cblk, _ = _extract_brace_block(raw, cm.end() - 1)
        lm = re.search(r"\b(?:province|location)\s*=\s*(\d+)", cblk)
        if lm:
            loc = int(lm.group(1))
            if loc in theatre_provs:
                pm = re.search(r"\bprogress\s*=\s*([\d\.\-]+)", cblk)
                combats.append({
                    "province": loc,
                    "name": mdata.provs.get(loc, {}).get("name", str(loc)),
                    "progress": float(pm.group(1)) if pm else None,
                })

    fired_events: List[int] = []
    hist_idx = raw.rfind("\nhistory = {")
    if hist_idx != -1:
        hblk, _ = _extract_brace_block(raw, raw.find("{", hist_idx))
        ev_set = {int(x) for x in re.findall(r"\d+", hblk)}
        fired_events = sorted(ev_set & key_events) if key_events else sorted(ev_set)[:50]

    country_marker = raw.find("\ncountry = {")
    prov_cur_ic: Dict[int, float] = {}
    if prov_marker != -1:
        prov_sec = raw[prov_marker : country_marker if country_marker != -1 else len(raw)]
        for pm in re.finditer(r"(?m)^province\s*=\s*\{\s*\n\tid\s*=\s*(\d+)(.*?)(?=\n^province\s*=\s*\{|\Z)", prov_sec, re.S):
            pid = int(pm.group(1))
            icm = re.search(r"(?m)^\tic\s*=\s*\{[^}]*?\bcurrent_size\s*=\s*([\d.]+)", pm.group(2))
            if icm:
                prov_cur_ic[pid] = float(icm.group(1))

    countries: Dict[str, Dict[str, Any]] = {}
    prov_ctrl: Dict[int, str] = {}
    prov_stacks: Dict[int, Dict[str, Any]] = {}
    div_locs: Dict[str, Tuple[str, int]] = {}
    unit_records: Dict[str, List[Dict[str, Any]]] = {a_key: [], b_key: []}

    for tag in all_tags:
        pat = r"\ncountry\s*=\s*\{\s*\n\s*tag\s*=\s*" + re.escape(tag) + r"\b"
        cm = re.search(pat, raw)
        if not cm:
            countries[tag] = {"exists": False}
            continue
        brace_pos = raw.find("{", cm.start())
        blk, _ = _extract_brace_block(raw, brace_pos)

        cap_m = re.search(r"(?m)^\tcapital\s*=\s*(\d+)", blk)
        dis_m = re.search(r"(?m)^\tdissent\s*=\s*([\d\.\-]+)", blk)
        mp_m = re.search(r"(?m)^\tmanpower\s*=\s*([\d\.\-]+)", blk)
        gde_m = re.search(r"(?m)^\tground_def_eff\s*=\s*([\d\.\-]+)", blk)
        ic_mod_m = re.search(r"(?m)^\tic_modifier\s*=\s*([\d\.\-]+)", blk)
        reinf_m = re.search(r"(?m)^\treinforcement\s*=\s*([\d\.\-]+)", blk)
        free_m = re.search(r"(?m)^\tfree\s*=\s*\{([^}]*)\}", blk)
        free_ic = 0.0
        if free_m:
            fic_m = re.search(r"\bic\s*=\s*([-\d\.]+)", free_m.group(1))
            if fic_m:
                free_ic = float(fic_m.group(1))

        owned_m = re.search(r"\bownedprovinces\s*=\s*\{([^}]*)\}", blk)
        owned_set = {int(x) for x in owned_m.group(1).split()} if owned_m else set()
        nat_m = re.search(r"\bnationalprovinces\s*=\s*\{([^}]*)\}", blk)
        nat_set = {int(x) for x in nat_m.group(1).split()} if nat_m else set()

        ctrl_m = re.search(r"\bcontrolledprovinces\s*=\s*\{([^}]*)\}", blk)
        ctrl_all = [int(x) for x in ctrl_m.group(1).split()] if ctrl_m else []
        ctrl_theatre = sorted(p for p in ctrl_all if p in theatre_provs)
        for p in ctrl_theatre:
            prov_ctrl[p] = tag

        base_ic = 0.0
        for pid in ctrl_all:
            cur_sz = prov_cur_ic.get(pid, float(mdata.provs.get(pid, {}).get("ic", 0)))
            if cur_sz <= 0.0:
                continue
            mult = 1.0 if (pid in owned_set and pid in nat_set) else (0.28 if pid in nat_set else 0.30)
            base_ic += cur_sz * mult
        dis_val = float(dis_m.group(1)) if dis_m else 0.0
        ic_mod_val = float(ic_mod_m.group(1)) if ic_mod_m else 1.0
        eff_ic = max(0.0, (base_ic + free_ic) * max(0.0, ic_mod_val - dis_val / 100.0))

        local_flags: Dict[str, int] = {}
        fl_m = re.search(r"\bflags\s*=\s*\{([^}]*)\}", blk)
        if fl_m:
            for k, v in re.findall(r"(\w+)\s*=\s*(-?\d+)", fl_m.group(1)):
                if k in (
                    "stem_evac_modifier", "stem_soft_mode", "stem_no_evac",
                    "FrontAICautious", "FrontAINormal", "FrontAIAggressive",
                    "FrontAILock", "Z_lock", "SPASnowball",
                ):
                    local_flags[k] = int(v)

        by_type: Counter[str] = Counter()
        ai_roles: Counter[str] = Counter()
        total_str = 0.0
        org_sum = 0.0
        max_org_sum = 0.0
        land_divs = 0
        sr_divs = 0
        moving_divs = 0
        attacking_divs = 0
        retreating_divs = 0
        corps_moves: List[Dict[str, Any]] = []

        def _parse_div_block(dblk: str) -> Tuple[str, float, float, float, str]:
            mm = re.search(r"\bmod\s*=\s*\{\s*(\d+)", dblk)
            dtype = DIV_TYPE_NAMES.get(int(mm.group(1)), f"type_{mm.group(1)}") if mm else "unknown"
            am = re.search(r"\ball\s*=\s*\{([^}]*)\}", dblk)
            s_cur, o_cur, o_max = 100.0, 0.0, 40.0
            if am:
                nums = [float(x) for x in am.group(1).split()]
                if len(nums) >= 4:
                    s_cur, _s_max, o_cur, o_max = nums[0], nums[1], nums[2], nums[3]
            fm = re.search(r"\bflag\s*=\s*(\d+)", dblk)
            role = AI_ROLE_NAMES.get((int(fm.group(1)) >> 16) & 7, "other") if fm else "none"
            return dtype, s_cur, o_cur, o_max, role

        coal = a_key if tag in a_set else b_key
        for lm in re.finditer(r"\n\tlandunit\s*=\s*\{", blk):
            lublk, _ = _extract_brace_block(blk, lm.end() - 1)
            loc_m = re.search(r"\blocation\s*=\s*(\d+)", lublk)
            loc = int(loc_m.group(1)) if loc_m else 0
            dig_m = re.search(r"(?m)^\t\tdig_in\s*=\s*([\d.]+)", lublk)
            dig_in_val = float(dig_m.group(1)) if dig_m else 0.0
            is_retreat = bool(re.search(r"\bretreat\s*=\s*yes\b", lublk))
            mov_m = re.search(r"\bmovement\s*=\s*\{([^}]*)\}", lublk)
            mov_path = [int(x) for x in mov_m.group(1).split()] if mov_m else []
            mis_m = re.search(r"\bmission\s*=\s*\{([^}]*)\}", lublk)
            mis_type = ""
            if mis_m:
                tm = re.search(r"\btype\s*=\s*(\w+)", mis_m.group(1))
                mis_type = tm.group(1) if tm else ""

            corps_divs = 0
            corps_str = 0.0
            corps_org = 0.0
            corps_front = 0
            corps_gar = 0
            for dm in re.finditer(r"\bdivision\s*=\s*\{", lublk):
                dblk, _ = _extract_brace_block(lublk, dm.end() - 1)
                idm = re.search(r"\bid\s*=\s*\{\s*type\s*=\s*(\d+)\s+id\s*=\s*(\d+)\s*\}", dblk)
                if idm and loc > 0:
                    div_locs[f"{idm.group(1)}:{idm.group(2)}"] = (coal, loc)
                dtype, s_cur, o_cur, o_max, role = _parse_div_block(dblk)
                by_type[dtype] += 1
                ai_roles[role] += 1
                total_str += s_cur
                org_sum += o_cur
                max_org_sum += o_max
                land_divs += 1
                corps_divs += 1
                corps_str += s_cur
                corps_org += o_cur
                if role == "front":
                    corps_front += 1
                elif role == "garrison":
                    corps_gar += 1

            unit_records[coal].append({
                "tag": tag,
                "loc": loc,
                "divs": corps_divs,
                "dig_in": dig_in_val,
                "is_retreat": is_retreat,
                "mov_path": mov_path,
                "mis_type": mis_type,
            })

            if mov_path:
                moving_divs += corps_divs
                if mis_type == "attack":
                    attacking_divs += corps_divs
            if is_retreat:
                retreating_divs += corps_divs

            if loc in theatre_provs:
                st = prov_stacks.setdefault(
                    loc,
                    {
                        "controller": prov_ctrl.get(loc, tag),
                        "owners": Counter(),
                        "divs": 0,
                        "str": 0.0,
                        "org_sum": 0.0,
                        "front_divs": 0,
                        "gar_divs": 0,
                        "moving_to": [],
                        "attacking_to": [],
                        "retreating_divs": 0,
                    },
                )
                st["owners"][tag] += corps_divs
                st["divs"] += corps_divs
                st["str"] += corps_str
                st["org_sum"] += corps_org
                st["front_divs"] += corps_front
                st["gar_divs"] += corps_gar
                if is_retreat:
                    st["retreating_divs"] += corps_divs
                if mov_path:
                    nxt = mov_path[0]
                    if mis_type == "attack" or is_retreat:
                        st["attacking_to"].append(nxt)
                    else:
                        st["moving_to"].append(nxt)
                    corps_moves.append({
                        "from": loc,
                        "to": nxt,
                        "divs": corps_divs,
                        "attack": mis_type == "attack",
                        "retreat": is_retreat,
                        "tag": tag,
                    })

        for srm in re.finditer(r"\n\tlanddivision\s*=\s*\{", blk):
            dblk, _ = _extract_brace_block(blk, srm.end() - 1)
            dtype, s_cur, o_cur, o_max, role = _parse_div_block(dblk)
            by_type[dtype] += 1
            ai_roles[role] += 1
            total_str += s_cur
            org_sum += o_cur
            max_org_sum += o_max
            land_divs += 1
            sr_divs += 1

        air_wings = 0
        for am in re.finditer(r"\n\tairunit\s*=\s*\{", blk):
            aublk, _ = _extract_brace_block(blk, am.end() - 1)
            air_wings += len(re.findall(r"\bdivision\s*=\s*\{", aublk))

        naval_ships = 0
        for nm in re.finditer(r"\n\tnavalunit\s*=\s*\{", blk):
            nublk, _ = _extract_brace_block(blk, nm.end() - 1)
            naval_ships += len(re.findall(r"\bdivision\s*=\s*\{", nublk))

        countries[tag] = {
            "exists": len(ctrl_all) > 0,
            "capital": int(cap_m.group(1)) if cap_m else 0,
            "dissent": round(dis_val, 2),
            "manpower": round(float(mp_m.group(1)), 1) if mp_m else 0.0,
            "gde": round(float(gde_m.group(1)), 3) if gde_m else 0.0,
            "base_ic": round(base_ic, 1),
            "eff_ic": round(eff_ic, 1),
            "free_ic": round(free_ic, 1),
            "reinf_slider": round(float(reinf_m.group(1)), 3) if reinf_m else 0.0,
            "controlled_theatre_count": len(ctrl_theatre),
            "controlled_total_count": len(ctrl_all),
            "controlled_theatre": ctrl_theatre,
            "local_flags": local_flags,
            "land_divs": land_divs,
            "sr_divs": sr_divs,
            "moving_divs": moving_divs,
            "attacking_divs": attacking_divs,
            "retreating_divs": retreating_divs,
            "total_str": round(total_str, 1),
            "avg_org": round(org_sum / land_divs, 1) if land_divs else 0.0,
            "avg_max_org": round(max_org_sum / land_divs, 1) if land_divs else 0.0,
            "by_type": dict(by_type),
            "ai_roles": dict(ai_roles),
            "air_wings": air_wings,
            "naval_ships": naval_ships,
            "moves": corps_moves,
        }

    side_a_provs = {p for p, t in prov_ctrl.items() if t in a_set}
    side_b_provs = {p for p, t in prov_ctrl.items() if t in b_set}

    a_cores_status = {pid: (pid in side_a_provs) for pid in a_cores}
    b_cores_status = {pid: (pid in side_b_provs) for pid in b_cores}

    corridors_status: Dict[str, bool] = {}
    for corr in tcfg.get("corridors", []):
        owned = side_a_provs if corr.get("side", "SIDE_A") == "SIDE_A" else side_b_provs
        reach = _bfs_reachable(int(corr["from_prov"]), owned, mdata.land_adj)
        corridors_status[corr["id"]] = any(int(tp) in reach for tp in corr.get("to_provs", []))

    pockets_status: Dict[str, Dict[str, Any]] = {}
    excluded_from_enc: Set[int] = set(island_offmap)
    for pkt in tcfg.get("pockets", []):
        owned = side_b_provs if pkt.get("side", "SIDE_B") == "SIDE_B" else side_a_provs
        ordered = [(int(p), str(nm)) for p, nm in pkt.get("provinces_ordered", [])]
        pset = {p for p, _ in ordered}
        if pkt.get("exclude_from_encirclement", False):
            excluded_from_enc |= pset
        status_map = {p: (p in owned) for p, _ in ordered}
        linked: Optional[bool] = None
        if "link_from_prov" in pkt and pkt.get("link_to_provs"):
            reach = _bfs_reachable(int(pkt["link_from_prov"]), owned, mdata.land_adj)
            linked = any(int(tp) in reach for tp in pkt["link_to_provs"])
        pockets_status[pkt["id"]] = {
            "label": pkt.get("label", pkt["id"]),
            "status": status_map,
            "held": sum(1 for v in status_map.values() if v),
            "total": len(ordered),
            "linked": linked,
        }

    def _count_encircled(coal_provs: Set[int], coal_tags: Tuple[str, ...]) -> Tuple[List[int], int]:
        mainland = coal_provs - excluded_from_enc
        comps = _connected_components(mainland, mdata.land_adj)
        if not comps:
            return [], 0
        hub = comps[0]
        for c in comps:
            if any(countries.get(t, {}).get("capital") in c for t in coal_tags) and len(c) >= 4:
                hub = c
                break
        enc_p: List[int] = []
        enc_d = 0
        for comp in comps:
            if comp is hub:
                continue
            if any(mdata.provs.get(p, {}).get("port_seazone", 0) > 0 for p in comp):
                continue
            for p in sorted(comp):
                st = prov_stacks.get(p)
                if st and st["divs"] > 0:
                    enc_p.append(p)
                    enc_d += st["divs"]
        return enc_p, enc_d

    enc_a_p, enc_a_d = _count_encircled(side_a_provs, a_tags)
    enc_b_p, enc_b_d = _count_encircled(side_b_provs, b_tags)

    def _coalition_sum(tags: Tuple[str, ...]) -> Dict[str, Any]:
        c_list = [countries[t] for t in tags if countries.get(t, {}).get("exists")]
        divs = sum(c["land_divs"] for c in c_list)
        str_tot = sum(c["total_str"] for c in c_list)
        org_w = sum(c["avg_org"] * c["land_divs"] for c in c_list)
        return {
            "provs_theatre": sum(c["controlled_theatre_count"] for c in c_list),
            "land_divs": divs,
            "sr_divs": sum(c["sr_divs"] for c in c_list),
            "total_str": round(str_tot, 1),
            "avg_org": round(org_w / divs, 1) if divs else 0.0,
            "manpower": round(sum(c["manpower"] for c in c_list), 1),
            "base_ic": round(sum(c.get("base_ic", 0.0) for c in c_list), 1),
            "eff_ic": round(sum(c.get("eff_ic", 0.0) for c in c_list), 1),
            "air_wings": sum(c["air_wings"] for c in c_list),
            "naval_ships": sum(c["naval_ships"] for c in c_list),
        }

    coal_a = _coalition_sum(a_tags)
    coal_b = _coalition_sum(b_tags)

    def _calc_churn_side(
        side_key: str,
        own_tags: Set[str],
        own_provs: Set[int],
        enemy_provs: Set[int],
        coal_sum: Dict[str, Any],
    ) -> Dict[str, Any]:
        front_provs = {
            p for p in (own_provs - island_offmap)
            if any(nb in enemy_provs for nb in mdata.land_adj.get(p, ()))
        }
        empty_front = 0
        for p in front_provs:
            st = prov_stacks.get(p)
            stat_divs = (st["divs"] - st["retreating_divs"]) if st else 0
            if stat_divs <= 0:
                empty_front += 1

        front_dig_in_sum = 0.0
        front_divs_cnt = 0
        friendly_move_divs = 0
        friendly_move_hops_w = 0
        sd_res_divs = 0
        for u in unit_records[side_key]:
            if u["loc"] in front_provs and not u["is_retreat"]:
                front_dig_in_sum += u["dig_in"] * u["divs"]
                front_divs_cnt += u["divs"]
            if u["mov_path"] and not u["is_retreat"]:
                dest = u["mov_path"][-1]
                mt = u["mis_type"]
                if mt in ("support_defense", "reserves"):
                    sd_res_divs += u["divs"]
                elif mt not in ("attack", "support_attack") and prov_ctrl.get(dest) in own_tags:
                    friendly_move_divs += u["divs"]
                    friendly_move_hops_w += len(u["mov_path"]) * u["divs"]

        land_divs_s = coal_sum["land_divs"]
        sr_divs_s = coal_sum["sr_divs"]
        move_pct = (100.0 * friendly_move_divs / land_divs_s) if land_divs_s else 0.0
        sr_pct = (100.0 * sr_divs_s / land_divs_s) if land_divs_s else 0.0
        return {
            "land_divs": land_divs_s,
            "sr_divs": sr_divs_s,
            "friendly_move_divs": friendly_move_divs,
            "friendly_move_hops_w": friendly_move_hops_w,
            "sd_res_divs": sd_res_divs,
            "front_provs": len(front_provs),
            "empty_front_provs": empty_front,
            "front_divs": front_divs_cnt,
            "front_dig_in_sum": round(front_dig_in_sum, 3),
            "overland_friendly_move_pct": round(move_pct, 2),
            "sr_pct": round(sr_pct, 2),
            "total_friendly_transit_pct": round(move_pct + sr_pct, 2),
            "sd_res_pct": round((100.0 * sd_res_divs / land_divs_s) if land_divs_s else 0.0, 2),
            "avg_friendly_move_hops": round((friendly_move_hops_w / friendly_move_divs) if friendly_move_divs else 0.0, 2),
            "avg_front_dig_in": round((front_dig_in_sum / front_divs_cnt) if front_divs_cnt else 0.0, 2),
            "empty_front_pct": round((100.0 * empty_front / len(front_provs)) if front_provs else 0.0, 2),
        }

    cs_a = _calc_churn_side(a_key, a_set, side_a_provs, side_b_provs, coal_a)
    cs_b = _calc_churn_side(b_key, b_set, side_b_provs, side_a_provs, coal_b)
    comb_divs = cs_a["land_divs"] + cs_b["land_divs"]
    comb_sr = cs_a["sr_divs"] + cs_b["sr_divs"]
    comb_fm = cs_a["friendly_move_divs"] + cs_b["friendly_move_divs"]
    comb_hw = cs_a["friendly_move_hops_w"] + cs_b["friendly_move_hops_w"]
    comb_sd = cs_a["sd_res_divs"] + cs_b["sd_res_divs"]
    comb_fp = cs_a["front_provs"] + cs_b["front_provs"]
    comb_ef = cs_a["empty_front_provs"] + cs_b["empty_front_provs"]
    comb_fd = cs_a["front_divs"] + cs_b["front_divs"]
    comb_dg = cs_a["front_dig_in_sum"] + cs_b["front_dig_in_sum"]
    comb_move_pct = (100.0 * comb_fm / comb_divs) if comb_divs else 0.0
    comb_sr_pct = (100.0 * comb_sr / comb_divs) if comb_divs else 0.0
    churn_snap = {
        a_key: cs_a,
        b_key: cs_b,
        "COMBINED": {
            "land_divs": comb_divs,
            "sr_divs": comb_sr,
            "friendly_move_divs": comb_fm,
            "friendly_move_hops_w": comb_hw,
            "sd_res_divs": comb_sd,
            "front_provs": comb_fp,
            "empty_front_provs": comb_ef,
            "front_divs": comb_fd,
            "front_dig_in_sum": round(comb_dg, 3),
            "overland_friendly_move_pct": round(comb_move_pct, 2),
            "sr_pct": round(comb_sr_pct, 2),
            "total_friendly_transit_pct": round(comb_move_pct + comb_sr_pct, 2),
            "sd_res_pct": round((100.0 * comb_sd / comb_divs) if comb_divs else 0.0, 2),
            "avg_friendly_move_hops": round((comb_hw / comb_fm) if comb_fm else 0.0, 2),
            "avg_front_dig_in": round((comb_dg / comb_fd) if comb_fd else 0.0, 2),
            "empty_front_pct": round((100.0 * comb_ef / comb_fp) if comb_fp else 0.0, 2),
        },
    }

    clean_stacks: Dict[int, Dict[str, Any]] = {}
    for p, st in prov_stacks.items():
        clean_stacks[p] = {
            "controller": st["controller"],
            "owners": dict(st["owners"]),
            "divs": st["divs"],
            "str": round(st["str"], 1),
            "avg_org": round(st["org_sum"] / st["divs"], 1) if st["divs"] else 0.0,
            "front_divs": st["front_divs"],
            "gar_divs": st["gar_divs"],
            "moving_to": st["moving_to"],
            "attacking_to": st["attacking_to"],
            "retreating_divs": st["retreating_divs"],
        }

    return {
        "file": str(eug_path),
        "date": date_dict,
        "war_active": war_active,
        "active_wars": active_wars,
        "combats": combats,
        "fired_events": fired_events,
        "countries": countries,
        "coalition": {a_key: coal_a, b_key: coal_b},
        "prov_ctrl": prov_ctrl,
        "prov_stacks": clean_stacks,
        "churn_snap": churn_snap,
        "_div_locs": div_locs,
        "graph": {
            "side_a_cores": a_cores_status,
            "side_a_cores_held": sum(1 for v in a_cores_status.values() if v),
            "side_b_cores": b_cores_status,
            "side_b_cores_held": sum(1 for v in b_cores_status.values() if v),
            "corridors": corridors_status,
            "pockets": pockets_status,
            "enc_side_a_provs": enc_a_p,
            "enc_side_a_divs": enc_a_d,
            "enc_side_b_provs": enc_b_p,
            "enc_side_b_divs": enc_b_d,
        },
    }


def parse_stem_csv(csv_path: Path, theatre_cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Summarize theatre rows from a stem_debug.csv snapshot."""
    if not csv_path.exists():
        return {"exists": False}
    tcfg = theatre_cfg or load_theatre_config(None)
    all_tags = set(tcfg["side_a"]["tags"]) | set(tcfg["side_b"]["tags"])
    key_provs_set = {int(k) for k in tcfg["side_a"]["cores"]} | {int(k) for k in tcfg["side_b"]["cores"]}
    rows: List[Dict[str, Any]] = []
    with open(csv_path, encoding="latin1") as f:
        for r in csv.DictReader(f, delimiter=";"):
            tag = r.get("CountryTag", "")
            if tag in all_tags:
                try:
                    quota = float(r.get("SalientEvacuationQuota", "0") or 0)
                except ValueError:
                    quota = 0.0
                try:
                    budget = int(float(r.get("EvacDivBudget", "0") or 0))
                except ValueError:
                    budget = 0
                rows.append({
                    "tag": tag,
                    "prov": int(r["ProvID"]),
                    "name": r.get("ProvName", ""),
                    "dist": int(r.get("Dist", 0) or 0),
                    "f_paths": int(r.get("F_Paths", 0) or 0),
                    "quota": quota,
                    "budget": budget,
                    "norm": float(r.get("NormAIPrio", 0) or 0),
                    "final": float(r.get("FinalAIPrio", 0) or 0),
                    "flags": int(r.get("StatusFlags", 0) or 0),
                    "evac_mult": float(r.get("EvacMult", 0) or 0),
                })

    evac = sorted([x for x in rows if x["quota"] > 0.0], key=lambda x: (-x["quota"], -x["budget"]))
    special = {x["prov"]: x for x in rows if x["prov"] in key_provs_set}
    return {
        "exists": True,
        "total_rows": len(rows),
        "evac_rows": len(evac),
        "total_evac_budget": sum(x["budget"] for x in evac),
        "top_evac": evac[:6],
        "key_provs": special,
    }


def _ym_to_int(ym: str) -> int:
    y, m = ym.split("_")
    return int(y) * 12 + int(m)


def score_run(snapshots: List[Dict[str, Any]], theatre_cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compute a generalized 100-point historical scorecard from theatre JSON config."""
    if not snapshots:
        return {"error": "No snapshots"}
    tcfg = theatre_cfg or load_theatre_config(None)
    side_a = tcfg["side_a"]
    side_b = tcfg["side_b"]
    a_key, b_key = side_a["key"], side_b["key"]
    a_prim, b_prim = side_a["primary_tag"], side_b["primary_tag"]
    a_cores = {int(k): v for k, v in side_a["cores"].items()}
    b_cores = {int(k): v for k, v in side_b["cores"].items()}
    start_ym = tcfg.get("start_ym", "1936_07")
    active_start_ym = tcfg.get("active_start_ym", "1936_08")
    war_end_cfg = tcfg.get("war_end", {})
    target_winner = war_end_cfg.get("target_winner", a_prim)

    last = snapshots[-1]
    war_end_ym = None
    winner = "ONGOING"
    for snap in snapshots:
        if snap["date"]["ym"] <= start_ym:
            continue
        a_ex = snap["countries"].get(a_prim, {}).get("exists", False)
        b_ex = snap["countries"].get(b_prim, {}).get("exists", False)
        if not b_ex and a_ex:
            winner = a_prim
            war_end_ym = snap["date"]["ym"]
            break
        if not a_ex and b_ex:
            winner = b_prim
            war_end_ym = snap["date"]["ym"]
            break
        if not snap["war_active"]:
            war_end_ym = snap["date"]["ym"]
            winner = a_prim if snap["coalition"][a_key]["provs_theatre"] >= snap["coalition"][b_key]["provs_theatre"] else b_prim
            break

    active_snaps = [s for s in snapshots if s["date"]["ym"] >= active_start_ym and (war_end_ym is None or s["date"]["ym"] <= war_end_ym)]
    if not active_snaps:
        active_snaps = snapshots
    end_idx = _ym_to_int(war_end_ym) if war_end_ym else _ym_to_int(last["date"]["ym"])

    # 1. Side A starting centers (25 pts)
    a_core_first_loss: Dict[str, Optional[str]] = {}
    a_pts = 0.0
    if a_cores:
        per = 25.0 / len(a_cores)
        for pid, name in a_cores.items():
            lost = [s["date"]["ym"] for s in active_snaps if not s["graph"]["side_a_cores"].get(pid, False)]
            a_core_first_loss[name] = lost[0] if lost else None
            if not lost:
                a_pts += per
            elif winner == target_winner and len(lost) <= 2 and last["graph"]["side_a_cores"].get(pid, False):
                a_pts += per * 0.4
    else:
        a_pts = 25.0

    # 2. Side B heartland centers held until late war (15 pts)
    b_core_first_loss: Dict[str, Optional[str]] = {}
    b_pts = 0.0
    late_min_ym = war_end_cfg.get("late_loss_min_ym", "1938_06")
    late_gap = int(war_end_cfg.get("late_loss_months_before_end", 3))
    if b_cores:
        per = 15.0 / len(b_cores)
        for pid, name in b_cores.items():
            lost = [s["date"]["ym"] for s in active_snaps if not s["graph"]["side_b_cores"].get(pid, False)]
            fl = lost[0] if lost else None
            b_core_first_loss[name] = fl
            if fl is None:
                b_pts += per
            else:
                fl_idx = _ym_to_int(fl)
                if winner == target_winner and (end_idx - fl_idx) <= late_gap and fl_idx >= _ym_to_int(late_min_ym):
                    b_pts += per
                elif fl_idx >= _ym_to_int(late_min_ym):
                    b_pts += per * 0.6
    else:
        b_pts = 15.0

    # 3. Strategic corridors (15 pts split across configured corridors)
    corridors_cfg = tcfg.get("corridors", [])
    corr_pts = 0.0
    corr_milestones: Dict[str, Any] = {}
    if corridors_cfg:
        per_c = 15.0 / len(corridors_cfg)
        for c in corridors_cfg:
            cid = c["id"]
            first_link = None
            lost_after: List[str] = []
            for s in active_snaps:
                linked = s["graph"]["corridors"].get(cid, False)
                if linked and first_link is None:
                    first_link = s["date"]["ym"]
                elif not linked and first_link is not None:
                    lost_after.append(s["date"]["ym"])
            corr_milestones[cid] = {"first_link": first_link, "lost_after": lost_after}
            if first_link is not None:
                ideal_ym = c.get("ideal_by_ym", "9999_12")
                ok_ym = c.get("ok_by_ym", "9999_12")
                corr_pts += per_c * (0.55 if first_link <= ideal_ym else (0.40 if first_link <= ok_ym else 0.25))
                if not lost_after:
                    corr_pts += per_c * 0.45
                elif len(lost_after) <= 2:
                    corr_pts += per_c * 0.20
    else:
        corr_pts = 15.0

    # 4. Pockets / campaign sequence & optional cutoffs (20 pts split across configured pockets)
    pockets_cfg = tcfg.get("pockets", [])
    pkt_pts = 0.0
    pkt_milestones: Dict[str, Any] = {}
    if pockets_cfg:
        per_p = 20.0 / len(pockets_cfg)
        prev_all_fell: Optional[str] = None
        for pcfg in pockets_cfg:
            pid = pcfg["id"]
            ordered = [(int(x[0]), str(x[1])) for x in pcfg.get("provinces_ordered", [])]
            fall_by_prov: Dict[str, Optional[str]] = {}
            for p_num, p_name in ordered:
                lost = [s["date"]["ym"] for s in active_snaps if not s["graph"]["pockets"][pid]["status"].get(p_num, False)]
                fall_by_prov[p_name] = lost[0] if lost else None
            all_fell = next((s["date"]["ym"] for s in active_snaps if s["graph"]["pockets"][pid]["held"] == 0), None)
            cutoff_ym = next((s["date"]["ym"] for s in active_snaps if s["graph"]["pockets"][pid].get("linked") is False), None)
            pkt_milestones[pid] = {"fall_by_prov": fall_by_prov, "all_fell": all_fell, "cutoff": cutoff_ym}

            score_p = 0.0
            if all_fell is not None:
                fw = pcfg.get("fall_window")
                if fw and len(fw) == 2 and fw[0] <= all_fell <= fw[1]:
                    score_p += per_p * 0.50
                else:
                    score_p += per_p * 0.25
                if prev_all_fell is None or _ym_to_int(prev_all_fell) < _ym_to_int(all_fell):
                    score_p += per_p * 0.20
                prev_all_fell = all_fell
            if pcfg.get("check_order") and len(ordered) >= 2:
                idxs = [_ym_to_int(fall_by_prov[nm]) if fall_by_prov[nm] else 99999 for _, nm in ordered]
                total_pairs = len(idxs) * (len(idxs) - 1) // 2
                ok_pairs = sum(1 for i in range(len(idxs)) for j in range(i + 1, len(idxs)) if idxs[i] <= idxs[j])
                score_p += per_p * 0.30 * (ok_pairs / total_pairs)
            elif "link_from_prov" in pcfg:
                if cutoff_ym is not None and (all_fell is None or _ym_to_int(cutoff_ym) <= _ym_to_int(all_fell)):
                    score_p += per_p * 0.30
            else:
                if all_fell is not None:
                    score_p += per_p * 0.30
            pkt_pts += score_p
    else:
        pkt_pts = 20.0

    # 5. Outcome & victory timing (25 pts)
    end_pts = 0.0
    if winner == target_winner and war_end_ym is not None:
        iw = war_end_cfg.get("ideal_window")
        ows = war_end_cfg.get("ok_windows", [])
        if iw and len(iw) == 2 and iw[0] <= war_end_ym <= iw[1]:
            end_pts = 25.0
        elif any(len(w) == 2 and w[0] <= war_end_ym <= w[1] for w in ows):
            end_pts = 18.0
        else:
            end_pts = 10.0

    total = round(a_pts + b_pts + corr_pts + pkt_pts + end_pts, 2)
    return {
        "winner": winner,
        "war_end_ym": war_end_ym,
        "last_ym": last["date"]["ym"],
        "scores": {
            "side_a_cores_25": round(a_pts, 2),
            "side_b_cores_15": round(b_pts, 2),
            "corridors_15": round(corr_pts, 2),
            "pockets_20": round(pkt_pts, 2),
            "victory_timing_25": round(end_pts, 2),
            "total_100": total,
        },
        "milestones": {
            "side_a_core_first_loss": a_core_first_loss,
            "side_b_core_first_loss": b_core_first_loss,
            "corridors": corr_milestones,
            "pockets": pkt_milestones,
        },
    }


def parse_switch_ai(switch_path: Path, theatre_cfg: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    if not switch_path.exists():
        return []
    tcfg = theatre_cfg or load_theatre_config(None)
    sw = tcfg.get("switch_ai", {})
    c_names = {x.lower() for x in sw.get("country_names", [])}
    f_toks = [x.lower() for x in sw.get("file_tokens", [])]
    r_toks = [x.lower() for x in sw.get("raw_tokens", [])]
    entries: List[Dict[str, str]] = []
    pat = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*:\s*\[\s*(.*?)\s*\]\s*->\s*\[\s*(.*?)\s*\]")
    for raw_ln in switch_path.read_text(encoding="latin1", errors="replace").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        m = pat.match(ln)
        if m:
            dt, ctry, aifile = m.group(1), m.group(2), m.group(3)
            if not c_names and not f_toks:
                entries.append({"date": dt, "country": ctry, "ai_file": aifile, "raw": ln})
            elif ctry.lower() in c_names or any(tok in aifile.lower() for tok in f_toks):
                entries.append({"date": dt, "country": ctry, "ai_file": aifile, "raw": ln})
        elif r_toks and any(tok in ln.lower() for tok in r_toks):
            entries.append({"date": "", "country": "", "ai_file": "", "raw": ln})
    return entries


def compute_churn_metrics(
    snapshots: List[Dict[str, Any]],
    war_end_ym: Optional[str],
    theatre_cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    tcfg = theatre_cfg or load_theatre_config(None)
    a_key, b_key = tcfg["side_a"]["key"], tcfg["side_b"]["key"]
    a_tags, b_tags = set(tcfg["side_a"]["tags"]), set(tcfg["side_b"]["tags"])
    active_start_ym = tcfg.get("active_start_ym", "1936_08")

    active_snaps = [
        s for s in snapshots
        if s["date"]["ym"] >= active_start_ym and (war_end_ym is None or s["date"]["ym"] <= war_end_ym)
    ] or snapshots
    if not active_snaps:
        return {}

    war_months = max(1, _ym_to_int(active_snaps[-1]["date"]["ym"]) - _ym_to_int(active_snaps[0]["date"]["ym"]))
    war_years = war_months / 12.0

    mdata = get_map_data(tcfg)
    prov_hist: Dict[int, List[Tuple[int, str]]] = {}
    prov_flips = 0
    ping_pong_flips = 0
    for idx, s in enumerate(active_snaps):
        pctrl = s.get("prov_ctrl", {})
        for p in mdata.theatre_provs:
            t = pctrl.get(p)
            c = a_key if t in a_tags else (b_key if t in b_tags else "")
            if not c:
                continue
            hist = prov_hist.setdefault(p, [])
            if hist and hist[-1][1] != c:
                prov_flips += 1
                if any(prev_c == c and (idx - prev_i) <= 3 for prev_i, prev_c in hist):
                    ping_pong_flips += 1
            hist.append((idx, c))

    friendly_relocs = {a_key: 0, b_key: 0}
    for i in range(1, len(active_snaps)):
        prev_s, cur_s = active_snaps[i - 1], active_snaps[i]
        prev_locs, cur_locs = prev_s.get("_div_locs", {}), cur_s.get("_div_locs", {})
        prev_ctrl, cur_ctrl = prev_s.get("prov_ctrl", {}), cur_s.get("prov_ctrl", {})
        for dk, (prev_coal, lp) in prev_locs.items():
            cur_entry = cur_locs.get(dk)
            if not cur_entry:
                continue
            cur_coal, lc = cur_entry
            if cur_coal != prev_coal or lp == lc:
                continue
            tags = a_tags if cur_coal == a_key else b_tags
            if (
                prev_ctrl.get(lp) in tags
                and cur_ctrl.get(lp) in tags
                and prev_ctrl.get(lc) in tags
                and cur_ctrl.get(lc) in tags
            ):
                friendly_relocs[cur_coal] += 1

    sides: Dict[str, Any] = {}
    for key in (a_key, b_key, "COMBINED"):
        tot_land = sum(s["churn_snap"][key]["land_divs"] for s in active_snaps)
        tot_sr = sum(s["churn_snap"][key]["sr_divs"] for s in active_snaps)
        tot_fm = sum(s["churn_snap"][key]["friendly_move_divs"] for s in active_snaps)
        tot_hw = sum(s["churn_snap"][key]["friendly_move_hops_w"] for s in active_snaps)
        tot_sd = sum(s["churn_snap"][key]["sd_res_divs"] for s in active_snaps)
        tot_fp = sum(s["churn_snap"][key]["front_provs"] for s in active_snaps)
        tot_ef = sum(s["churn_snap"][key]["empty_front_provs"] for s in active_snaps)
        tot_fd = sum(s["churn_snap"][key]["front_divs"] for s in active_snaps)
        tot_dg = sum(s["churn_snap"][key]["front_dig_in_sum"] for s in active_snaps)

        avg_divs = tot_land / len(active_snaps)
        move_pct = (100.0 * tot_fm / tot_land) if tot_land else 0.0
        sr_pct = (100.0 * tot_sr / tot_land) if tot_land else 0.0
        transit_pct = move_pct + sr_pct
        relocs = (friendly_relocs[a_key] + friendly_relocs[b_key]) if key == "COMBINED" else friendly_relocs[key]
        relocs_per_div_yr = (relocs / (avg_divs * war_years)) if (avg_divs > 0 and war_years > 0) else 0.0
        sides[key] = {
            "avg_land_divs": round(avg_divs, 1),
            "overland_friendly_move_pct": round(move_pct, 2),
            "sr_pct": round(sr_pct, 2),
            "total_friendly_transit_pct": round(transit_pct, 2),
            "transit_hours_per_div_year": round(transit_pct / 100.0 * 8760.0, 1),
            "sd_res_pct": round((100.0 * tot_sd / tot_land) if tot_land else 0.0, 2),
            "avg_friendly_move_hops": round((tot_hw / tot_fm) if tot_fm else 0.0, 2),
            "avg_front_dig_in": round((tot_dg / tot_fd) if tot_fd else 0.0, 2),
            "empty_front_pct": round((100.0 * tot_ef / tot_fp) if tot_fp else 0.0, 2),
            "friendly_relocs": relocs,
            "friendly_relocs_per_div_year": round(relocs_per_div_yr, 2),
        }

    return {
        "months": war_months,
        "years": round(war_years, 3),
        "snapshots_used": len(active_snaps),
        "prov_flips": prov_flips,
        "prov_flips_per_year": round(prov_flips / war_years, 2),
        "ping_pong_flips": ping_pong_flips,
        "ping_pong_per_year": round(ping_pong_flips / war_years, 2),
        "sides": sides,
    }


def analyze_run(run_dir: Path, theatre_cfg: Optional[Dict[str, Any]] = None, write_outputs: bool = True) -> Dict[str, Any]:
    tcfg = theatre_cfg or load_theatre_config(None, run_dir=run_dir)
    a_key, b_key = tcfg["side_a"]["key"], tcfg["side_b"]["key"]
    a_prim, b_prim = tcfg["side_a"]["primary_tag"], tcfg["side_b"]["primary_tag"]
    all_tags = list(tcfg["side_a"]["tags"]) + list(tcfg["side_b"]["tags"])

    saves_dir = run_dir / "saves"
    stem_dir = run_dir / "stem"
    save_files = sorted(saves_dir.glob("*.eug"))
    if not save_files:
        raise FileNotFoundError(f"No .eug saves found in {saves_dir}")

    snapshots: List[Dict[str, Any]] = []
    for sf in save_files:
        snap = parse_save(sf, tcfg)
        ym = snap["date"]["ym"]
        snap["stem"] = parse_stem_csv(stem_dir / f"stem_{ym}.csv", tcfg)
        snapshots.append(snap)

    scorecard = score_run(snapshots, tcfg)
    churn = compute_churn_metrics(snapshots, scorecard["war_end_ym"], tcfg)
    switch_ai_entries = parse_switch_ai(run_dir / "logs" / "SwitchAI.txt", tcfg)

    metrics = {
        "run_id": run_dir.name,
        "theatre": tcfg.get("name", "theatre"),
        "scorecard": scorecard,
        "churn": churn,
        "switch_ai": switch_ai_entries,
        "monthly": [
            {
                "ym": s["date"]["ym"],
                "war_active": s["war_active"],
                "combats": len(s["combats"]),
                a_key: s["coalition"][a_key],
                b_key: s["coalition"][b_key],
                "a_dissent": s["countries"].get(a_prim, {}).get("dissent"),
                "b_dissent": s["countries"].get(b_prim, {}).get("dissent"),
                "graph": s["graph"],
                "churn_snap": s["churn_snap"],
                "stem": s.get("stem", {}),
                "fired_events": s["fired_events"],
            }
            for s in snapshots
        ],
    }

    if not write_outputs:
        return metrics

    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    sc = scorecard["scores"]
    ms = scorecard["milestones"]
    lines = [
        f"# {tcfg.get('display_name', 'Theatre')} Run Report: `{run_dir.name}`",
        "",
        f"- **Outcome**: `{scorecard['winner']}` (War End: `{scorecard['war_end_ym'] or 'N/A'}`, Last Snapshot: `{scorecard['last_ym']}`)",
        f"- **Total Score**: **`{sc['total_100']} / 100`**",
        "",
        "## Scorecard Breakdown",
        "",
        "| Criterion | Score | Max | Details |",
        "|---|---:|---:|---|",
        f"| 1. {a_key} Starting Centers | {sc['side_a_cores_25']} | 25 | First losses: {ms['side_a_core_first_loss']} |",
        f"| 2. {b_key} Heartland Cities Late | {sc['side_b_cores_15']} | 15 | First losses: {ms['side_b_core_first_loss']} |",
        f"| 3. Strategic Corridors | {sc['corridors_15']} | 15 | {ms['corridors']} |",
        f"| 4. Pockets & Cutoffs | {sc['pockets_20']} | 20 | {ms['pockets']} |",
        f"| 5. Outcome & Victory Timing | {sc['victory_timing_25']} | 25 | Winner: `{scorecard['winner']}` @ `{scorecard['war_end_ym']}` |",
        "",
    ]
    if churn:
        lines.extend([
            "## Movement & Churn Benchmark",
            "",
            f"- **Province Flips**: `{churn['prov_flips']}` (`{churn['prov_flips_per_year']}/yr`), **Ping-Pong (<=3m)**: `{churn['ping_pong_flips']}` (`{churn['ping_pong_per_year']}/yr`) over `{churn['months']}` active months",
            "",
            "| Side | Avg Divs | Overland Move % | SR % | Total Transit % | Transit Hrs/DivYr | SD/Res % | Avg Hops | Front Dig-In | Empty Front % | Relocs/DivYr |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for sk in (a_key, b_key, "COMBINED"):
            cs = churn["sides"][sk]
            lines.append(
                f"| {sk} | {cs['avg_land_divs']} | {cs['overland_friendly_move_pct']:.2f}% | {cs['sr_pct']:.2f}% "
                f"| {cs['total_friendly_transit_pct']:.2f}% | {cs['transit_hours_per_div_year']:.1f} | {cs['sd_res_pct']:.2f}% "
                f"| {cs['avg_friendly_move_hops']:.2f} | {cs['avg_front_dig_in']:.2f} | {cs['empty_front_pct']:.2f}% | {cs['friendly_relocs_per_div_year']:.2f} |"
            )
        lines.append("")

    lines.extend([
        "## Force Composition Snapshots",
        "",
    ])
    for idx in sorted({0, len(snapshots) // 2, len(snapshots) - 1}):
        s = snapshots[idx]
        lines.append(f"### {s['date']['ym']}")
        for tag in all_tags:
            c = s["countries"].get(tag, {})
            if not c.get("exists"):
                lines.append(f"- **{tag}**: annexed / non-existent")
            else:
                lines.append(
                    f"- **{tag}**: provs={c['controlled_theatre_count']}, divs={c['land_divs']} (SR={c['sr_divs']}, mov={c['moving_divs']}, atk={c['attacking_divs']}), "
                    f"str={c['total_str']}, org={c['avg_org']}/{c['avg_max_org']}, ic={c.get('eff_ic',0):.1f}/{c.get('base_ic',0):.1f}, mp={c['manpower']}, dis={c['dissent']}, gde={c['gde']}, air={c['air_wings']}, navy={c['naval_ships']}"
                )

    lines.extend(["", "## Fired Key Events (Latest Save)", "", f"`{snapshots[-1]['fired_events']}`", ""])
    if switch_ai_entries:
        lines.extend(["## AI File Switches (SwitchAI.txt)", ""])
        for sw in switch_ai_entries:
            lines.append(f"- `{sw['raw']}`")
        lines.append("")
    (run_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return metrics


def _expand_run_dirs(specs: List[str]) -> List[Path]:
    dirs: List[Path] = []
    seen: Set[str] = set()
    for sp in specs:
        matches = sorted(glob.glob(sp))
        if not matches and Path(sp).is_dir():
            matches = [sp]
        for m in matches:
            p = Path(m)
            if p.is_dir() and (p / "saves").is_dir():
                key = str(p.resolve())
                if key not in seen:
                    seen.add(key)
                    dirs.append(p)
    return dirs


def _print_compare_table(run_dirs: List[Path], side: str = "COMBINED", theatre_cfg: Optional[Dict[str, Any]] = None) -> None:
    rows: List[Dict[str, Any]] = []
    for rd in run_dirs:
        tcfg = theatre_cfg or load_theatre_config(None, run_dir=rd)
        m = analyze_run(rd, tcfg, write_outputs=False)
        sc = m["scorecard"]
        ch = m["churn"]
        cs = ch["sides"].get(side, ch["sides"]["COMBINED"])
        rows.append({
            "run": rd.name,
            "score": sc["scores"]["total_100"],
            "outcome": f"{sc['winner']}/{sc['war_end_ym'] or 'ONGOING'}",
            "prov_yr": ch["prov_flips_per_year"],
            "pp_yr": ch["ping_pong_per_year"],
            "transit_pct": cs["total_friendly_transit_pct"],
            "move_pct": cs["overland_friendly_move_pct"],
            "sr_pct": cs["sr_pct"],
            "transit_hrs": cs["transit_hours_per_div_year"],
            "sd_res_pct": cs["sd_res_pct"],
            "avg_hops": cs["avg_friendly_move_hops"],
            "dig_in": cs["avg_front_dig_in"],
            "empty_pct": cs["empty_front_pct"],
            "relocs_yr": cs["friendly_relocs_per_div_year"],
        })

    print("| Run | Score | Winner/End | ProvChurn/yr | PingPong/yr | Transit% (Move/SR) | TransitHrs/DivYr | SD/Res% | AvgHops | FrontDigIn | EmptyFront% | Relocs/DivYr |")
    print("|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        print(
            f"| {r['run']} | {r['score']:.2f} | {r['outcome']} | {r['prov_yr']:.2f} | {r['pp_yr']:.2f} "
            f"| {r['transit_pct']:.2f}% ({r['move_pct']:.2f}/{r['sr_pct']:.2f}) | {r['transit_hrs']:.1f} "
            f"| {r['sd_res_pct']:.2f}% | {r['avg_hops']:.2f} | {r['dig_in']:.2f} | {r['empty_pct']:.2f}% | {r['relocs_yr']:.2f} |"
        )
    if len(rows) >= 2:
        n = len(rows)
        avg = lambda k: sum(x[k] for x in rows) / n
        print(
            f"| **AVG ({n})** | **{avg('score'):.2f}** | - | **{avg('prov_yr'):.2f}** | **{avg('pp_yr'):.2f}** "
            f"| **{avg('transit_pct'):.2f}% ({avg('move_pct'):.2f}/{avg('sr_pct'):.2f})** | **{avg('transit_hrs'):.1f}** "
            f"| **{avg('sd_res_pct'):.2f}%** | **{avg('avg_hops'):.2f}** | **{avg('dig_in'):.2f}** | **{avg('empty_pct'):.2f}%** | **{avg('relocs_yr'):.2f}** |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze Darkest Hour theatre savegames and run directories")
    parser.add_argument("--theatre-config", type=Path, default=None, help="Path to theatre JSON config")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_save = sub.add_parser("save", help="Parse a single .eug savegame")
    p_save.add_argument("eug", type=Path)
    p_save.add_argument("--stem", type=Path, default=None)

    p_run = sub.add_parser("run", help="Analyze a full <work-dir>/runs/<run_id> directory")
    p_run.add_argument("run_dir", type=Path)

    p_cmp = sub.add_parser("compare", help="Compare churn & transit-time metrics across run dirs/globs (read-only)")
    p_cmp.add_argument("runs", nargs="+", help="Run directories or glob patterns")
    p_cmp.add_argument("--side", default="COMBINED", help="Side key (e.g., COMBINED, NAT, REP)")

    args = parser.parse_args()
    if args.cmd == "save":
        tcfg = load_theatre_config(args.theatre_config)
        snap = parse_save(args.eug, tcfg)
        if args.stem:
            snap["stem"] = parse_stem_csv(args.stem, tcfg)
        out = {k: v for k, v in snap.items() if k not in ("prov_ctrl", "prov_stacks", "_div_locs")}
        for _t, c in out["countries"].items():
            if isinstance(c, dict):
                c.pop("controlled_theatre", None)
                c.pop("moves", None)
        print(json.dumps(out, indent=2))
    elif args.cmd == "run":
        tcfg = load_theatre_config(args.theatre_config, run_dir=args.run_dir)
        res = analyze_run(args.run_dir, tcfg)
        print(json.dumps(res["scorecard"], indent=2))
    elif args.cmd == "compare":
        run_dirs = _expand_run_dirs(args.runs)
        if not run_dirs:
            raise FileNotFoundError(f"No matching run directories with saves/ found for: {args.runs}")
        explicit_cfg = load_theatre_config(args.theatre_config) if args.theatre_config else None
        _print_compare_table(run_dirs, side=args.side, theatre_cfg=explicit_cfg)


if __name__ == "__main__":
    main()
