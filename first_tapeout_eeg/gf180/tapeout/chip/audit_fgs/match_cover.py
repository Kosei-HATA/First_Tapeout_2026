#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): what lies over the poly resistors and under the MIM capacitors (the
manual's guidelines 5.4, MP.10 and the MIM guideline: no unrelated conductor over or under matched components, no
sensitive matching circuitry under a MIM capacitor; none of them is in a DRC deck). The design is only read.

  resistors  every resistor strip (Poly2 inside RES_MK, between its contacts' ends): the share of its body under
             Metal1 to Metal5, strip by strip. Strips of the same drawn size inside one cell form a group; inside
             a group the strips should see the same metal. Reported per group: strips, the range of the covered
             share per layer, and how many distinct values occur. For cells that form the two halves of a
             differential circuit (PAIRS) the two halves are compared size class by size class.
  mim        the devices of the extracted netlist whose position lies under a MIM top plate (FuseTop), by model
             and block, with their gate area; and the MIM plates that have such devices under them.

Self-test: a Metal3 box drawn over one strip of the largest group (in memory) must widen that group's range.

usage: gf180/tools/venv310/bin/python -I match_cover.py CHIP.gds LAYOUT.cir OUT.json
"""
import json
import os
import sys
from collections import Counter, defaultdict

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist_same as ns  # noqa: E402

LD = {"poly": (30, 0), "comp": (22, 0), "res_mk": (110, 5), "fusetop": (75, 0), "m1": (34, 0), "m2": (36, 0), "m3": (42, 0),
      "m4": (46, 0), "m5": (81, 0), "hres": (62, 0)}
METALS = ("m1", "m2", "m3", "m4", "m5")
SKIP = ("padring", "chip_decap")
PAIRS = (("odp_r", "odn_r"),)            # the two halves of the AFE's offset DAC


def load(path):
    ly = kdb.Layout()
    ly.read(path)
    return ly, ly.cell("chip_top")


def blocks(top):
    return [(i.cell.name, i.bbox()) for i in top.each_inst() if i.cell.name not in SKIP and not i.cell.name.endswith("_FILL")]


def block_of(bl, x, y):
    for nm, b in bl:
        if b.contains(kdb.Point(x, y)):
            return nm
    return "chip level"


def marker_cells(ly, top):
    """[(box in top coordinates, leaf cell name)] of every RES_MK shape."""
    out = []
    it = top.begin_shapes_rec(ly.find_layer(*LD["res_mk"]))
    while not it.at_end():
        out.append((it.shape().bbox().transformed(it.trans()), it.cell().name))
        it.next()
    return out


def resistors(ly, top, extra=None):
    dbu = ly.dbu
    bl = blocks(top)
    marks = marker_cells(ly, top)
    out = []
    for nm, box in bl + [("chip level", top.bbox())]:
        def reg(k):
            return kdb.Region(top.begin_shapes_rec_overlapping(ly.find_layer(*LD[k]), box)).merged()
        body = reg("poly") & reg("res_mk")
        if nm == "chip level":
            for _, b in bl:
                body -= kdb.Region(b)
        if body.is_empty():
            continue
        hres = reg("hres")
        met = {k: reg(k) for k in METALS}
        if extra and extra[0] in met:
            met[extra[0]] += kdb.Region(extra[1])
        for p in body.each():
            b = p.bbox()
            a = p.area()
            w, l = sorted((b.width(), b.height()))
            pr = kdb.Region(p)
            cell = next((c for mb, c in marks if mb.contains(b.center())), "?")
            out.append({"block": nm, "cell": cell, "kind": "ppolyf_u_1k" if not (pr & hres).is_empty() else "ppolyf_u",
                        "w_um": round(w * dbu, 3), "l_um": round(l * dbu, 3), "x": b.center().x, "y": b.center().y,
                        "cover": {k: round((pr & met[k]).area() / a, 4) for k in METALS}})
    return out


def groups(strips):
    g = defaultdict(list)
    for s in strips:
        g[(s["block"], s["cell"], s["kind"], s["w_um"], s["l_um"])].append(s)
    rows = []
    for (blk, cell, kind, w, l), ss in sorted(g.items(), key=lambda kv: -len(kv[1])):
        row = {"block": blk, "cell": cell, "kind": kind, "w_um": w, "l_um": l, "strips": len(ss), "cover": {}}
        for k in METALS:
            v = [s["cover"][k] for s in ss]
            row["cover"][k] = {"min": min(v), "max": max(v), "distinct": len(set(v)), "strips_covered": sum(1 for x in v if x > 0)}
        row["spread_max"] = max(row["cover"][k]["max"] - row["cover"][k]["min"] for k in METALS)
        rows.append(row)
    return rows


def cells(strips):
    """Per leaf cell: strips, body area, and the area-weighted covered share per layer."""
    g = defaultdict(list)
    for s in strips:
        g[(s["block"], s["cell"], s["kind"])].append(s)
    rows = []
    for (blk, cell, kind), ss in sorted(g.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
        a = sum(s["w_um"] * s["l_um"] for s in ss)
        rows.append({"block": blk, "cell": cell, "kind": kind, "strips": len(ss), "body_um2": round(a, 1),
                     "cover": {k: round(sum(s["cover"][k] * s["w_um"] * s["l_um"] for s in ss) / a, 4) for k in METALS},
                     "strips_with_any_metal": sum(1 for s in ss if any(s["cover"][k] > 0 for k in METALS)),
                     "strip_cover_max": {k: max(s["cover"][k] for s in ss) for k in METALS}})
    return rows


def pairs(strips):
    """The two halves of a differential circuit: same size classes, and per class the largest difference of the
    covered share between the sorted strips of the two halves."""
    out = []
    for a, b in PAIRS:
        sa = [s for s in strips if s["cell"] == a]
        sb = [s for s in strips if s["cell"] == b]
        if not sa and not sb:
            continue
        ca = Counter((s["w_um"], round(s["l_um"], 1)) for s in sa)
        cb = Counter((s["w_um"], round(s["l_um"], 1)) for s in sb)
        row = {"cells": [a, b], "strips": [len(sa), len(sb)], "same_size_classes": ca == cb, "diff_max": {}, "weighted": {}}
        for k in METALS:
            d = 0.0
            for cls in set(ca) | set(cb):
                va = sorted(s["cover"][k] for s in sa if (s["w_um"], round(s["l_um"], 1)) == cls)
                vb = sorted(s["cover"][k] for s in sb if (s["w_um"], round(s["l_um"], 1)) == cls)
                if len(va) == len(vb):
                    d = max([d] + [abs(x - y) for x, y in zip(va, vb)])
            row["diff_max"][k] = round(d, 4)
            for nm, ss in ((a, sa), (b, sb)):
                ar = sum(s["w_um"] * s["l_um"] for s in ss)
                row["weighted"].setdefault(nm, {})[k] = round(sum(s["cover"][k] * s["w_um"] * s["l_um"] for s in ss) / ar, 4) if ar else None
        out.append(row)
    return out


def under_mim(ly, top, cir):
    dbu = ly.dbu
    mim = kdb.Region(top.begin_shapes_rec(ly.find_layer(*LD["fusetop"]))).merged()
    bl = blocks(top)
    pins, devs = ns.read(cir)
    hit = defaultdict(lambda: {"devices": 0, "gate_um2": 0.0})
    plates = Counter()
    boxes = [(p.bbox(), p) for p in mim.each()]
    for key, (kind, model, nets, par) in devs.items():
        x, y = int(round(float(key[1]) / dbu)), int(round(float(key[2]) / dbu))
        pt = kdb.Point(x, y)
        for i, (b, p) in enumerate(boxes):
            if b.contains(pt) and p.inside(pt):
                d = hit[(block_of(bl, x, y), model)]
                d["devices"] += 1
                if kind == "M":
                    q = dict(t.split("=") for t in par.split())
                    d["gate_um2"] += float(q["L"].rstrip("U")) * float(q["W"].rstrip("U"))
                elif kind == "C" and "A=" in par:
                    d["gate_um2"] += float(par.split("A=")[1].split("P")[0])
                plates[i] += 1
                break
    return {"mim_plates": len(boxes), "plates_with_devices_under": len(plates),
            "devices_under_mim": [{"block": k[0], "model": k[1], "devices": v["devices"], "gate_or_plate_um2": round(v["gate_um2"], 1)}
                                  for k, v in sorted(hit.items(), key=lambda kv: -kv[1]["gate_um2"])]}


def main():
    path, cir, outpath = sys.argv[1:4]
    ly, top = load(path)
    strips = resistors(ly, top)
    rows = groups(strips)
    res = {"input": os.path.basename(path), "strips": len(strips), "groups": rows, "cells": cells(strips), "pairs": pairs(strips),
           "mim": under_mim(ly, top, cir)}
    # self-test: Metal3 over one strip of the largest group
    big = rows[0]
    key = lambda r: (r["block"], r["cell"], r["kind"], r["w_um"], r["l_um"])  # noqa: E731
    s0 = next(s for s in strips if key(s) == key(big))
    h = int(1 / ly.dbu)
    planted = groups(resistors(ly, top, extra=("m3", kdb.Box(s0["x"] - h, s0["y"] - h, s0["x"] + h, s0["y"] + h))))
    r1 = next(r for r in planted if key(r) == key(big))
    res["selftest_planted_metal3_widens_the_range"] = bool(r1["cover"]["m3"]["max"] - r1["cover"]["m3"]["min"] > big["cover"]["m3"]["max"] - big["cover"]["m3"]["min"]
                                                           or r1["cover"]["m3"]["distinct"] > big["cover"]["m3"]["distinct"])
    json.dump(res, open(outpath, "w"), indent=1)
    print(f"resistor strips: {len(strips)} in {len(rows)} groups (block, cell, kind, width, length)")
    for r in rows:
        c = r["cover"]
        print(f"  {r['block']:11s} {r['cell']:28s} {r['kind']:12s} W {r['w_um']:5.2f} L {r['l_um']:7.2f} um  strips {r['strips']:4d}  "
              + "  ".join(f"{k} {c[k]['min']:.3f}..{c[k]['max']:.3f} ({c[k]['distinct']})" for k in METALS))
    print("per cell (area-weighted covered share):")
    for r in res["cells"]:
        print(f"  {r['block']:11s} {r['cell']:28s} {r['kind']:12s} strips {r['strips']:4d} body {r['body_um2']:9.1f} um2  with metal {r['strips_with_any_metal']:4d}  "
              + "  ".join(f"{k} {r['cover'][k]:.3f}" for k in METALS))
    print("pairs:", json.dumps(res["pairs"]))
    print("under the MIM plates:", json.dumps(res["mim"], indent=1))
    print("selftest (planted Metal3 widens the range):", res["selftest_planted_metal3_widens_the_range"])
    print("MATCH_COVER_DONE", outpath)


if __name__ == "__main__":
    main()
