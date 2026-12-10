#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): what lies under the bond pad openings, and how the replaced bond pad
compares with the two pad libraries the organizers list as silicon-verified. The design is only read.

  1. the chip, flat: every layer's area under the 72 pad openings (37/0), FGS and r15: which layers exist there
     at all (a crack under a bond can only join what is there)
  2. the analog pad cell of r15 (the foundry library's), of FGS, and of the community library (gf180mcu_ocd_io):
     Metal1..Metal5 coverage under the opening; the line widths and the slot widths of the slotted plates;
     the via counts, the via spacing and the metal enclosure of the vias (the smallest values, with how often)
  3. whether the metal polygons under the opening are one net (each plate joined to the plate above by vias),
     and the nearest metal of another net around the opening
  self-test: a 1 um box put on Metal1, COMP and Poly2 under one opening (in memory) must appear in the census
  4. XOR of the bond pad cell (Bondpad_5LM) of the foundry library against the community library's

usage: gf180/tools/venv310/bin/python -I pad_stack.py R15.gds FGS.gds OCD_IO.gds OUT.json
"""
import json
import sys
from collections import Counter

import klayout.db as kdb

M = {"m1": (34, 0), "m2": (36, 0), "m3": (42, 0), "m4": (46, 0), "m5": (81, 0)}
V = {"v1": ((35, 0), "m1", "m2"), "v2": ((38, 0), "m2", "m3"), "v3": ((40, 0), "m3", "m4"), "v4": ((41, 0), "m4", "m5")}
PAD = (37, 0)
PROJ = kdb.Region.Projection


def reg(ly, cell, ld, box=None):
    li = ly.find_layer(*ld)
    if li is None:
        return kdb.Region()
    it = cell.begin_shapes_rec(li) if box is None else cell.begin_shapes_rec_overlapping(li, box)
    return kdb.Region(it).merged()


def dist_hist(pairs, dbu, top=3):
    c = Counter(round(p.distance() * dbu, 3) for p in pairs.each())
    if not c:
        return None
    return dict(min_um=min(c), values=[[k, v] for k, v in sorted(c.items())[:top]], pairs=sum(c.values()))


def under_openings(path, inject=()):
    """Every layer's area under the pad openings of the flat chip. inject: layers that get a 1 x 1 um box under
    the first opening, in memory only (the self-test: the census must then list them)."""
    ly = kdb.Layout()
    ly.read(path)
    top = ly.cell("chip_top")
    dbu = ly.dbu
    if inject:
        c = next(p.bbox().center() for p in reg(ly, top, PAD).each() if p.is_box() and p.bbox().width() == 60000)
        for ld in inject:
            top.shapes(ly.layer(*ld)).insert(kdb.Box(c.x - 500, c.y - 500, c.x + 500, c.y + 500))
    allop = reg(ly, top, PAD)
    # the bond openings are the 60 x 60 um boxes; the pad layer also holds other shapes (listed apart): a polygon
    # whose box is the whole die must not be taken as a window (the first version did, and counted the whole chip)
    boxes = [p.bbox() for p in allop.each() if p.is_box() and p.bbox().width() == 60000 and p.bbox().height() == 60000]
    op = kdb.Region()
    for b in boxes:
        op.insert(b)
    out = {"openings": len(boxes), "opening_um2": round(op.area() * dbu * dbu, 1), "layers": {},
           "other_pad_layer_shapes": [dict(bbox_um=str(p.bbox().to_dtype(dbu)), area_um2=round(p.area() * dbu * dbu, 1), points=p.num_points())
                                      for p in allop.each() if not (p.is_box() and p.bbox().width() == 60000 and p.bbox().height() == 60000)]}
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        a = 0
        for b in boxes:
            r = kdb.Region(top.begin_shapes_rec_overlapping(li, b)).merged() & kdb.Region(b)
            a += r.area()
        if a:
            out["layers"][f"{info.layer}/{info.datatype}"] = round(a * dbu * dbu / out["opening_um2"], 4)
    return out


def pad_cell(path, suffix):
    ly = kdb.Layout()
    ly.read(path)
    cell = next(c for c in ly.each_cell() if c.name.endswith(suffix))
    dbu = ly.dbu
    op = reg(ly, cell, PAD)
    box = op.bbox()
    res = {"cell": cell.name, "opening_um": [box.left * dbu, box.bottom * dbu, box.right * dbu, box.top * dbu], "metal": {}, "via": {}}
    met = {k: reg(ly, cell, ld) for k, ld in M.items()}
    plate = {k: r.interacting(op) for k, r in met.items()}          # the polygons that reach under the opening
    for k, r in met.items():
        u = r & op
        d = dict(coverage=round(u.area() / op.area(), 4), polygons_under_opening=plate[k].count())
        if k != "m5" and not plate[k].is_empty():
            inner = op.sized(-2000)                                   # away from the plate's frame
            w = plate[k].width_check(6000, False, PROJ)
            s = plate[k].space_check(6000, False, PROJ)
            d["line_width"] = dist_hist(kdb.EdgePairs([p for p in w.each() if inner.bbox().contains(p.bbox().center())]), dbu)
            d["slot_width"] = dist_hist(kdb.EdgePairs([p for p in s.each() if inner.bbox().contains(p.bbox().center())]), dbu)
        res["metal"][k] = d
    one_net = True
    for k, (ld, lo, hi) in V.items():
        v = reg(ly, cell, ld)
        vu = v.interacting(op)
        d = dict(cuts_under_opening=vu.count(), cuts_in_bond_pad=v.interacting(plate[hi]).count() if not plate[hi].is_empty() else 0)
        if not vu.is_empty():
            sz = Counter((round(p.bbox().width() * dbu, 3), round(p.bbox().height() * dbu, 3)) for p in vu.each())
            d["cut_size_um"] = [list(k2) + [n] for k2, n in sz.most_common(2)]
            d["cut_space"] = dist_hist(vu.space_check(2000, False, PROJ), dbu)
            d["enclosure_by_" + lo] = dist_hist(met[lo].enclosing_check(vu, 1000, False, PROJ), dbu)
            d["enclosure_by_" + hi] = dist_hist(met[hi].enclosing_check(vu, 1000, False, PROJ), dbu)
            d["cuts_not_covered"] = (vu - met[lo]).count() + (vu - met[hi]).count()
        if k != "v1":
            joined = plate[lo].interacting(v.interacting(plate[hi])).count() if not plate[lo].is_empty() else 0
            d["lower_plates_joined_to_upper"] = [joined, plate[lo].count()]
            one_net &= joined == plate[lo].count()
        res["via"][k] = d
    res["plates_under_opening_one_net"] = bool(one_net)
    # other metal near the opening (not part of the plates)
    near = {}
    ring = op.sized(20000)
    for k, r in met.items():
        other = (r & ring) - plate[k]
        if other.is_empty():
            near[k] = None
        else:
            sep = other.separation_check(op, 25000, False, PROJ)
            near[k] = dist_hist(sep, dbu, 1)
    res["other_metal_within_20um_of_opening"] = near
    return res, ly, cell


def main():
    r15, fgs, ocd, outpath = sys.argv[1:5]
    res = {"under_openings": {}, "pad_cell": {}}
    for tag, path in (("r15", r15), ("fgs", fgs)):
        res["under_openings"][tag] = under_openings(path)
        u = res["under_openings"][tag]
        print(f"== {tag}: {u['openings']} openings, {u['opening_um2']} um2; layers under them (share of the opening area):", u["layers"])
        print("   other shapes on the pad layer:", u["other_pad_layer_shapes"])
    # self-test: a 1 um box on Metal1, COMP and Poly2 under one opening must appear in the census
    t = under_openings(fgs, inject=((34, 0), (22, 0), (30, 0)))["layers"]
    base = res["under_openings"]["fgs"]["layers"]
    res["selftest_injected_layers_found"] = {k: bool(k in t and k not in base) for k in ("34/0", "22/0", "30/0")}
    print("== self-test, shapes injected under one opening are listed:", res["selftest_injected_layers_found"])
    assert all(res["selftest_injected_layers_found"].values())
    keep = {}
    for tag, path, suf in (("fd_io (r15)", r15, "gf180mcu_fd_io__asig_5p0"), ("fgs", fgs, "gf180mcu_fd_io__asig_5p0"), ("ocd_io", ocd, "gf180mcu_ocd_io__asig_5p0")):
        d, ly, cell = pad_cell(path, suf)
        keep[tag] = (ly, cell)
        res["pad_cell"][tag] = d
        print(f"== pad cell {tag}: {d['cell']}, opening {d['opening_um']}, one net under the opening: {d['plates_under_opening_one_net']}")
        for k, m in d["metal"].items():
            print(f"   {k}: {m}")
        for k, v in d["via"].items():
            print(f"   {k}: {v}")
        print("   other metal within 20 um of the opening:", d["other_metal_within_20um_of_opening"])
    # the bond pad cell of the two libraries
    (la, ca), (lb, cb) = keep["fd_io (r15)"], keep["ocd_io"]
    box = kdb.Box(-5000, -1000, 80000, 66000)
    x = {}
    for k, ld in list(M.items()) + [(k, v[0]) for k, v in V.items()] + [("pad", PAD)]:
        a, b = reg(la, ca, ld, box) & kdb.Region(box), reg(lb, cb, ld, box) & kdb.Region(box)
        x[k] = round((a ^ b).area() * la.dbu ** 2, 4)
    res["bond_pad_region_xor_fd_io_vs_ocd_io_um2"] = x
    print("== XOR of the bond pad region (y < 66 um of the analog pad cell), foundry library against community library:", x)
    json.dump(res, open(outpath, "w"), indent=1)
    print("PAD_STACK_DONE", outpath)


if __name__ == "__main__":
    main()
