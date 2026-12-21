"""
dh_map.py - Config-driven programmatic theatre map renderer and Diplomatic/Programmatic
timeline contact-sheet builder for Darkest Hour AI-vs-AI tuning runs.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from dh_analyze import get_map_data, load_theatre_config, parse_save


def _to_px(wx: int, wy: int, bbox: Tuple[int, int, int, int], size: Tuple[int, int], pad_x: int = 30, pad_y: int = 52) -> Tuple[int, int]:
    x_min, x_max, y_min, y_max = bbox
    w, h = size
    px = pad_x + int((wx - x_min) / max(1, (x_max - x_min)) * (w - 2 * pad_x))
    py = pad_y + int((wy - y_min) / max(1, (y_max - y_min)) * (h - pad_y - 24))
    return px, py


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    p1: Tuple[int, int],
    p2: Tuple[int, int],
    color: Tuple[int, int, int],
    width: int = 2,
) -> None:
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    dist = math.hypot(dx, dy)
    if dist < 4:
        return
    ux, uy = dx / dist, dy / dist
    sx, sy = p1[0] + ux * 6, p1[1] + uy * 6
    ex, ey = p2[0] - ux * 6, p2[1] - uy * 6
    draw.line([(sx, sy), (ex, ey)], fill=color, width=width)
    ah = 6
    px1, py1 = ex - ux * ah - uy * (ah * 0.5), ey - uy * ah + ux * (ah * 0.5)
    px2, py2 = ex - ux * ah + uy * (ah * 0.5), ey - uy * ah - ux * (ah * 0.5)
    draw.polygon([(ex, ey), (px1, py1), (px2, py2)], fill=color)


def _auto_bbox(theatre_provs: set[int], mdata: Any) -> Tuple[int, int, int, int]:
    xs = [mdata.provs[p]["x"] for p in theatre_provs if p in mdata.provs and mdata.provs[p]["x"] > 0]
    ys = [mdata.provs[p]["y"] for p in theatre_provs if p in mdata.provs and mdata.provs[p]["y"] > 0]
    if not xs or not ys:
        return (0, 1000, 0, 1000)
    return (min(xs) - 80, max(xs) + 80, min(ys) - 80, max(ys) + 80)


def render_month_map(snap: Dict[str, Any], out_png: Path, theatre_cfg: Optional[Dict[str, Any]] = None) -> Path:
    """Render an operational theatre map PNG from a parsed save snapshot."""
    tcfg = theatre_cfg or load_theatre_config(None)
    mdata = get_map_data(tcfg)
    theatre_provs = mdata.theatre_provs

    map_cfg = tcfg.get("map", {})
    w, h = tuple(map_cfg.get("size", [900, 580]))
    raw_bbox = map_cfg.get("bbox")
    bbox = tuple(raw_bbox) if (raw_bbox and len(raw_bbox) == 4) else _auto_bbox(theatre_provs, mdata)

    side_a = tcfg["side_a"]
    side_b = tcfg["side_b"]
    a_key, b_key = side_a["key"], side_b["key"]
    a_tags = set(side_a["tags"])

    tag_colors: Dict[str, Tuple[int, int, int]] = {}
    for side in (side_a, side_b):
        for tag, rgb in side.get("colors", {}).items():
            tag_colors[tag] = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
    for tag in side_a["tags"]:
        tag_colors.setdefault(tag, (72, 160, 72))
    for tag in side_b["tags"]:
        tag_colors.setdefault(tag, (210, 70, 70))

    city_labels: Dict[int, str] = {}
    for side in (side_a, side_b):
        for pid_s, name in side.get("cores", {}).items():
            city_labels[int(pid_s)] = name
    for pid_s, name in map_cfg.get("city_labels", {}).items():
        city_labels[int(pid_s)] = name

    img = Image.new("RGB", (w, h), (22, 34, 48))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    prov_ctrl: Dict[int, str] = snap.get("prov_ctrl", {})
    prov_stacks: Dict[int, Dict[str, Any]] = snap.get("prov_stacks", {})
    enc_set = set(snap["graph"].get("enc_side_a_provs", [])) | set(snap["graph"].get("enc_side_b_provs", []))

    drawn_edges = set()
    for pid in theatre_provs:
        pinfo = mdata.provs.get(pid)
        if not pinfo or pinfo["x"] <= 0:
            continue
        p1 = _to_px(pinfo["x"], pinfo["y"], bbox, (w, h))
        for nb in mdata.land_adj.get(pid, ()):
            if nb not in theatre_provs:
                continue
            key = (min(pid, nb), max(pid, nb))
            if key in drawn_edges:
                continue
            drawn_edges.add(key)
            ninfo = mdata.provs.get(nb)
            if not ninfo or ninfo["x"] <= 0:
                continue
            p2 = _to_px(ninfo["x"], ninfo["y"], bbox, (w, h))
            c1 = prov_ctrl.get(pid)
            c2 = prov_ctrl.get(nb)
            is_front = (c1 in a_tags) != (c2 in a_tags)
            edge_col = (240, 220, 90) if is_front else (55, 75, 95)
            draw.line([p1, p2], fill=edge_col, width=2 if is_front else 1)

    for pid in sorted(theatre_provs):
        pinfo = mdata.provs.get(pid)
        if not pinfo or pinfo["x"] <= 0:
            continue
        px, py = _to_px(pinfo["x"], pinfo["y"], bbox, (w, h))
        tag = prov_ctrl.get(pid, "")
        col = tag_colors.get(tag, (120, 120, 120))
        r = 11 if pid in city_labels else 7
        if pid in enc_set:
            draw.ellipse([px - r - 3, py - r - 3, px + r + 3, py + r + 3], outline=(255, 255, 0), width=2)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=col, outline=(20, 20, 20), width=1)

    for _tag, cdata in snap.get("countries", {}).items():
        if not isinstance(cdata, dict) or not cdata.get("exists"):
            continue
        for mv in cdata.get("moves", []):
            p_from = mdata.provs.get(mv["from"])
            p_to = mdata.provs.get(mv["to"])
            if not p_from or not p_to or p_from["x"] <= 0 or p_to["x"] <= 0:
                continue
            a1 = _to_px(p_from["x"], p_from["y"], bbox, (w, h))
            a2 = _to_px(p_to["x"], p_to["y"], bbox, (w, h))
            acol = (255, 60, 60) if mv.get("attack") else ((180, 180, 180) if mv.get("retreat") else (70, 160, 255))
            _draw_arrow(draw, a1, a2, acol, width=2)

    for pid, st in prov_stacks.items():
        if pid not in theatre_provs:
            continue
        pinfo = mdata.provs.get(pid)
        if not pinfo or pinfo["x"] <= 0:
            continue
        px, py = _to_px(pinfo["x"], pinfo["y"], bbox, (w, h))
        divs = st["divs"]
        if divs <= 0:
            continue
        txt = str(divs)
        tw = len(txt) * 6 + 4
        draw.rectangle([px - tw // 2, py - 6, px + tw // 2, py + 6], fill=(15, 15, 15), outline=(230, 230, 230))
        draw.text((px - tw // 2 + 2, py - 5), txt, fill=(255, 255, 255), font=font)

    for pid, label in city_labels.items():
        pinfo = mdata.provs.get(pid)
        if not pinfo or pinfo["x"] <= 0:
            continue
        px, py = _to_px(pinfo["x"], pinfo["y"], bbox, (w, h))
        draw.text((px + 10, py - 12), label, fill=(245, 245, 210), font=font)

    sa_data = snap["coalition"][a_key]
    sb_data = snap["coalition"][b_key]
    g = snap["graph"]
    corr_str = " ".join(f"{cid}:{'Y' if ok else 'N'}" for cid, ok in g.get("corridors", {}).items())
    pkt_str = " ".join(
        f"{pid}:{'CUT/' if (info.get('linked') is False) else ''}{info['held']}/{info['total']}"
        for pid, info in g.get("pockets", {}).items()
    )
    header = (
        f"{snap['date']['ym']} | {a_key}:{sa_data['provs_theatre']}p/{sa_data['land_divs']}d(org {sa_data['avg_org']:.0f}) "
        f"vs {b_key}:{sb_data['provs_theatre']}p/{sb_data['land_divs']}d(org {sb_data['avg_org']:.0f}) | "
        f"C:{g['side_a_cores_held']}/{len(side_a['cores'])}-{g['side_b_cores_held']}/{len(side_b['cores'])} "
        f"{corr_str} {pkt_str}"
    )
    draw.rectangle([0, 0, w, 32], fill=(12, 16, 24))
    draw.text((12, 10), header.strip(), fill=(235, 240, 255), font=font)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def build_contact_sheet(
    image_paths: List[Path],
    titles: List[str],
    out_png: Path,
    cols: int = 3,
    crop_bbox: Optional[Tuple[int, int, int, int]] = None,
    thumb_w: int = 640,
    max_items: int = 18,
) -> Optional[Path]:
    """Assemble a grid contact sheet from images (sampling evenly if > max_items)."""
    if not image_paths:
        return None

    if len(image_paths) > max_items:
        idxs = [0]
        step = (len(image_paths) - 1) / (max_items - 1)
        for k in range(1, max_items - 1):
            idxs.append(round(k * step))
        idxs.append(len(image_paths) - 1)
        idxs = sorted(set(idxs))
        image_paths = [image_paths[i] for i in idxs]
        titles = [titles[i] for i in idxs]

    thumbs: List[Image.Image] = []
    for p in image_paths:
        im = Image.open(p).convert("RGB")
        if crop_bbox:
            im = im.crop(crop_bbox)
        tw = thumb_w
        th = max(1, int(im.height * (tw / im.width)))
        thumbs.append(im.resize((tw, th), Image.Resampling.LANCZOS))

    cell_w = max(t.width for t in thumbs)
    cell_h = max(t.height for t in thumbs) + 22
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, (im, title) in enumerate(zip(thumbs, titles)):
        r, c = divmod(idx, cols)
        x0, y0 = c * cell_w, r * cell_h
        draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + 21], fill=(30, 34, 44))
        draw.text((x0 + 8, y0 + 5), title, fill=(240, 240, 240), font=font)
        sheet.paste(im, (x0, y0 + 22))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return out_png


def render_run_timelines(run_dir: Path, theatre_cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Optional[str]]:
    """Render monthly programmatic maps + Diplomatic & Programmatic contact sheets for a run."""
    tcfg = theatre_cfg or load_theatre_config(None, run_dir=run_dir)
    saves_dir = run_dir / "saves"
    maps_dir = run_dir / "maps"
    screens_dir = run_dir / "screens"

    map_paths: List[Path] = []
    map_titles: List[str] = []
    for sf in sorted(saves_dir.glob("*.eug")):
        snap = parse_save(sf, tcfg)
        ym = snap["date"]["ym"]
        mp = maps_dir / f"{ym}.png"
        render_month_map(snap, mp, tcfg)
        map_paths.append(mp)
        map_titles.append(ym)

    prog_sheet = build_contact_sheet(
        map_paths, map_titles, run_dir / "timeline_programmatic.png", cols=3, thumb_w=600, max_items=18
    )

    scr_paths = sorted(screens_dir.glob("*.png"))
    scr_titles = [p.stem for p in scr_paths]
    raw_crop = tcfg.get("map", {}).get("diplo_crop_bbox", [205, 65, 1910, 960])
    crop_bbox = tuple(raw_crop) if raw_crop and len(raw_crop) == 4 else None
    diplo_sheet = build_contact_sheet(
        scr_paths,
        scr_titles,
        run_dir / "timeline_diplomatic.png",
        cols=3,
        crop_bbox=crop_bbox,
        thumb_w=620,
        max_items=18,
    )

    return {
        "timeline_programmatic": str(prog_sheet) if prog_sheet else None,
        "timeline_diplomatic": str(diplo_sheet) if diplo_sheet else None,
        "maps_rendered": len(map_paths),
        "screens_found": len(scr_paths),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Render theatre operational maps & timeline sheets")
    parser.add_argument("--theatre-config", type=Path, default=None, help="Path to theatre JSON config")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_save = sub.add_parser("save", help="Render one savegame map PNG")
    p_save.add_argument("eug", type=Path)
    p_save.add_argument("out", type=Path)

    p_run = sub.add_parser("run", help="Render all maps & contact sheets for a run directory")
    p_run.add_argument("run_dir", type=Path)

    args = parser.parse_args()
    if args.cmd == "save":
        tcfg = load_theatre_config(args.theatre_config)
        snap = parse_save(args.eug, tcfg)
        out = render_month_map(snap, args.out, tcfg)
        print(f"Rendered {out}")
    elif args.cmd == "run":
        tcfg = load_theatre_config(args.theatre_config, run_dir=args.run_dir)
        res = render_run_timelines(args.run_dir, tcfg)
        print(res)


if __name__ == "__main__":
    main()
