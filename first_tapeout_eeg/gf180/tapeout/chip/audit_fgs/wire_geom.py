#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the bond wires on the organizers' default breakout board, in plan view,
against the organizers' wire-bonding rules (no crossing, wire angle not above 45 degrees, length below 3 mm,
at least 1 mm from the die). Both inputs are only read; the board file is outside data, read as text.

  die     the 72 bond openings of the chip GDS (pad layer 37/0, 60 x 60 um boxes), their centres; the die is put
          with its centre on the footprint's origin (the solder-mask opening of the die site, 4.2 x 2.8 mm, is
          centred there), not rotated: the orientation the ground and supply fingers require (board_map.py)
  board   the bond fingers 1..72 of the padring footprint (position, rotation, size 1.0 x 0.2 or 0.25 mm);
          finger order: south west to east, east south to north, north east to west, west north to south
  wire    from the opening's centre to the finger: (a) the finger's centre, (b) the point 0.15 mm inside its
          end nearer to the die; length, the angle to the normal of the die edge the pad sits on, the distance
          of the landing point from the die edge, and crossings between the 72 wires

The footprint's own drawing of the wires (72 lines on Cmts.User between 40 um marks on Dwgs.User and the
fingers) is read too, as the organizers' reference for the same quantities.

usage: gf180/tools/venv310/bin/python -I wire_geom.py CHIP.gds BOARD.kicad_pcb OUT.json
"""
import json
import math
import re
import sys

import klayout.db as kdb

PAD = (37, 0)


def openings(path):
    ly = kdb.Layout()
    ly.read(path)
    top = ly.cell("chip_top")
    dbu = ly.dbu
    die = top.bbox()
    r = kdb.Region(top.begin_shapes_rec(ly.find_layer(*PAD))).merged()
    cx, cy = (die.left + die.right) / 2, (die.bottom + die.top) / 2
    pads = []
    for p in r.each():
        b = p.bbox()
        if not (p.is_box() and b.width() == 60000 and b.height() == 60000):
            continue
        x, y = b.center().x, b.center().y
        d = {"S": y - die.bottom, "N": die.top - y, "W": x - die.left, "E": die.right - x}
        side = min(d, key=d.get)
        pads.append(dict(side=side, x=(x - cx) * dbu / 1000, y=(y - cy) * dbu / 1000, edge_mm=d[side] * dbu / 1000))
    order = sorted([p for p in pads if p["side"] == "S"], key=lambda p: p["x"]) + sorted([p for p in pads if p["side"] == "E"], key=lambda p: p["y"]) + \
        sorted([p for p in pads if p["side"] == "N"], key=lambda p: -p["x"]) + sorted([p for p in pads if p["side"] == "W"], key=lambda p: -p["y"])
    return order, (die.width() * dbu / 1000, die.height() * dbu / 1000)


def footprint(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    i = t.find('(footprint "WaferSpace:waferspace_1x0p5_padring')
    d, j = 0, i
    while True:
        d += (t[j] == "(") - (t[j] == ")")
        if d == 0:
            break
        j += 1
    fp = t[i:j + 1]
    fingers = {}
    for m in re.finditer(r'\(pad "(\d+)" smd (\w+)\s*\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)\s*\(size ([-\d.]+) ([-\d.]+)\)', fp):
        n = int(m.group(1))
        if 1 <= n <= 72 and n not in fingers:
            fingers[n] = dict(x=float(m.group(3)), y=-float(m.group(4)), rot=float(m.group(5) or 0), w=float(m.group(6)), h=float(m.group(7)), shape=m.group(2))
    lines = [tuple(float(v) for v in m.groups()) for m in
             re.finditer(r'\(fp_line\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)(?:(?!\(fp_).)*?\(layer "Cmts.User"\)', fp, re.S)]
    mask = re.search(r'\(fp_rect\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)(?:(?!\(fp_).)*?\(layer "F.Mask"\)', fp, re.S)
    return fingers, [(a, -b, c, -e) for a, b, c, e in lines], [float(v) for v in mask.groups()] if mask else None


def cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


NORMAL = {"S": (0, -1), "N": (0, 1), "W": (-1, 0), "E": (1, 0)}


def measure(pads, land, die):
    rows, segs = [], []
    for i, (p, q) in enumerate(zip(pads, land), 1):
        vx, vy = q[0] - p["x"], q[1] - p["y"]
        ln = math.hypot(vx, vy)
        n = NORMAL[p["side"]]
        ang = math.degrees(math.acos(max(-1, min(1, (vx * n[0] + vy * n[1]) / ln))))
        out = max(abs(q[0]) - die[0] / 2, abs(q[1]) - die[1] / 2)            # the landing point's distance from the die outline
        rows.append(dict(finger=i, side=p["side"], length_mm=round(ln, 3), angle_deg=round(ang, 1), from_die_mm=round(out, 3)))
        segs.append(((p["x"], p["y"]), q))
    xs = [(i + 1, j + 1) for i in range(len(segs)) for j in range(i + 1, len(segs)) if cross(*segs[i], *segs[j])]
    return rows, xs


def summary(rows, xs):
    return dict(length_mm=[min(r["length_mm"] for r in rows), max(r["length_mm"] for r in rows)],
                angle_deg_max=max(r["angle_deg"] for r in rows), worst_angle_finger=max(rows, key=lambda r: r["angle_deg"])["finger"],
                from_die_mm_min=min(r["from_die_mm"] for r in rows), crossings=xs,
                over_45deg=[r["finger"] for r in rows if r["angle_deg"] > 45], over_3mm=[r["finger"] for r in rows if r["length_mm"] >= 3],
                under_1mm=[r["finger"] for r in rows if r["length_mm"] < 1])


def main():
    gds, board, outpath = sys.argv[1:4]
    pads, die = openings(gds)
    fingers, lines, mask = footprint(board)
    assert len(pads) == 72 and sorted(fingers) == list(range(1, 73)), (len(pads), len(fingers))
    res = {"die_mm": die, "mask_opening_mm": mask, "finger_shapes": sorted({(f["shape"], f["w"], f["h"]) for f in fingers.values()}), "cases": {}}
    print("die", die, "mm; solder-mask opening of the die site", mask, "; fingers", res["finger_shapes"])
    # the finger's long axis: which sign of the rotation makes the fingers point at their pads
    best = None
    for sgn in (1, -1):
        s = 0.0
        for i, p in enumerate(pads, 1):
            f = fingers[i]
            u = (math.cos(math.radians(sgn * f["rot"])), math.sin(math.radians(sgn * f["rot"])))
            d = (p["x"] - f["x"], p["y"] - f["y"])
            s += abs(u[0] * d[0] + u[1] * d[1]) / math.hypot(*d)
        if best is None or s > best[0]:
            best = (s, sgn)
    sgn = best[1]
    print(f"finger axis: rotation sign {sgn:+d} (mean |cos| to the pad direction {best[0] / 72:.3f})")
    centre, inner = [], []
    for i, p in enumerate(pads, 1):
        f = fingers[i]
        u = (math.cos(math.radians(sgn * f["rot"])), math.sin(math.radians(sgn * f["rot"])))
        d = (p["x"] - f["x"], p["y"] - f["y"])
        k = 1 if u[0] * d[0] + u[1] * d[1] > 0 else -1
        centre.append((f["x"], f["y"]))
        inner.append((f["x"] + k * u[0] * (f["w"] / 2 - 0.15), f["y"] + k * u[1] * (f["w"] / 2 - 0.15)))
    for name, land in (("to the finger's centre", centre), ("to 0.15 mm inside the finger's near end", inner)):
        rows, xs = measure(pads, land, die)
        res["cases"][name] = dict(summary=summary(rows, xs), wires=rows)
        print(f"== {name}:", res["cases"][name]["summary"])
        for side in "SENW":
            rs = [r for r in rows if r["side"] == side]
            print(f"   {side}: length {min(r['length_mm'] for r in rs):.2f}..{max(r['length_mm'] for r in rs):.2f} mm, angle up to {max(r['angle_deg'] for r in rs):.1f} deg")
    # self-test: two neighbouring wires with their landing points swapped must cross; a longer wire must be flagged
    sw = list(inner)
    sw[9], sw[10] = sw[10], sw[9]
    far = list(inner)
    far[40] = (inner[40][0] * 1.6, inner[40][1] * 1.6)
    res["selftest"] = dict(swapped_landings_cross=bool((10, 11) in measure(pads, sw, die)[1]), clean_has_no_crossing=bool(not measure(pads, inner, die)[1]),
                           long_wire_flagged=bool(summary(measure(pads, far, die)[0], [])["over_3mm"] == [41]))
    print("== self-test:", res["selftest"])
    assert all(res["selftest"].values())
    res["geometry"] = dict(pads=[[p["x"], p["y"], p["side"]] for p in pads], fingers=[[fingers[i][k] for k in ("x", "y", "rot", "w", "h")] for i in range(1, 73)],
                           land_centre=[list(q) for q in centre], land_inner=[list(q) for q in inner], rotation_sign=sgn)
    # the footprint's own wire drawing
    ln = [math.hypot(c - a, e - b) for a, b, c, e in lines]
    res["footprint_drawing"] = dict(lines=len(lines), length_mm=[round(min(ln), 3), round(max(ln), 3)] if ln else None)
    # the die-side ends of the drawn lines against the real openings (nearest)
    ends = []
    for a, b, c, e in lines:
        p1, p2 = (a, b), (c, e)
        die_end = p1 if math.hypot(*p1) < math.hypot(*p2) else p2
        ends.append(min(math.hypot(die_end[0] - p["x"], die_end[1] - p["y"]) for p in pads))
    if ends:
        res["footprint_drawing"]["die_end_to_nearest_opening_mm"] = [round(min(ends), 3), round(max(ends), 3)]
    # finger by finger: the drawn line that ends on the finger, and where its other end lies against our pad
    off = {s: [] for s in "SENW"}
    for i, p in enumerate(pads, 1):
        f = fingers[i]
        best = min(lines, key=lambda l: min(math.hypot(l[0] - f["x"], l[1] - f["y"]), math.hypot(l[2] - f["x"], l[3] - f["y"])))
        e1, e2 = (best[0], best[1]), (best[2], best[3])
        die_end = e2 if math.hypot(e1[0] - f["x"], e1[1] - f["y"]) < math.hypot(e2[0] - f["x"], e2[1] - f["y"]) else e1
        off[p["side"]].append((die_end[0] - p["x"], die_end[1] - p["y"]))
    res["footprint_drawing"]["die_end_minus_our_pad_mm"] = {s: dict(dx=[round(min(v[0] for v in o), 3), round(max(v[0] for v in o), 3)],
                                                                   dy=[round(min(v[1] for v in o), 3), round(max(v[1] for v in o), 3)]) for s, o in off.items()}
    print("== the footprint's own drawing:", res["footprint_drawing"])
    print("   pad openings: distance of the centre from the die edge", sorted({round(p["edge_mm"], 3) for p in pads}), "mm")
    json.dump(res, open(outpath, "w"), indent=1)
    print("WIRE_GEOM_DONE", outpath)


if __name__ == "__main__":
    main()
