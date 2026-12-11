#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): manufacturability of the connections, which no deck checks.

DRC and LVS pass a connection made by one contact or one via as well as one made by twenty, and they pass
metal that connects to nothing. Two measurements on the drawn layers (datatype 0, so no fill):

  single cuts   for each cut level (contact on diffusion, contact on Poly2, Via1..Via4, Via4 on the MIM top
                plate): the places where the conductor below and the conductor above overlap ("overlap
                areas"), and those that hold exactly one cut. One failed cut opens such a connection, unless
                the two conductors also meet somewhere else, so the count is an upper bound of the
                connections that depend on one cut. Counted per block. Outside the digital macro, each
                single cut is assigned to its net in metal (pad signal, or internal) with the extraction of
                soft_connect.py.
  floating      metal (Metal1..5) and MIM top plates on nets that hold no contact at all: islands that reach
                no diffusion and no Poly2 through any chain of vias. Listed with layer, block, box and area.

Self-test (--selftest), on a drawn test layout: one overlap with one via (counted), one with two vias (not
counted), two overlaps of the same two wires with one via each (both counted: the upper bound), a Metal3
island, a Metal2 + Via2 + Metal3 island (both found), a wire with a contact (not found).

usage: gf180/tools/venv310/bin/python -I dfm_cuts.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json
       gf180/tools/venv310/bin/python -I dfm_cuts.py --selftest
"""
import json
import os
import sys
import time

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soft_connect as sc  # noqa: E402

LD = dict(comp=(22, 0), poly=(30, 0), contact=(33, 0), m1=(34, 0), via1=(35, 0), m2=(36, 0), via2=(38, 0), m3=(42, 0), via3=(40, 0), m4=(46, 0), via4=(41, 0), m5=(81, 0), fuse=(75, 0))
BLOCKS = ("afe_top", "adc_top", "eeg_digital_top", "eeg_bias", "eeg_ref", "eeg_testmux")
FRAME = 350.0             # um, depth of the IO cells from the die edge
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def layers(ly, top, dss):
    R = {}
    for n, ld in LD.items():
        li = ly.find_layer(*ld)
        if li is None:
            li = ly.insert_layer(kdb.LayerInfo(*ld))
        R[n] = kdb.Region(kdb.RecursiveShapeIterator(ly, top, li), dss)
    R["diff"] = R["comp"] - R["poly"]
    R["cont_d"] = R["contact"].not_interacting(R["poly"])
    R["cont_p"] = R["contact"].interacting(R["poly"])
    R["via4n"] = R["via4"] - R["fuse"]
    R["via4c"] = R["via4"] & R["fuse"]
    return R


LEVELS = (("contact on diffusion", "cont_d", "diff", "m1"), ("contact on Poly2", "cont_p", "poly", "m1"), ("Via1", "via1", "m1", "m2"), ("Via2", "via2", "m2", "m3"),
          ("Via3", "via3", "m3", "m4"), ("Via4", "via4n", "m4", "m5"), ("Via4 on MIM top plate", "via4c", "fuse", "m5"))


def areas(ly, top):
    """{name: Region} of the pad ring frame, the blocks and the rest of the core"""
    dbu = ly.dbu
    die = top.bbox()
    inner = kdb.Box(die.left + int(FRAME / dbu), die.bottom + int(FRAME / dbu), die.right - int(FRAME / dbu), die.top - int(FRAME / dbu))
    out = {"pad ring": kdb.Region(die) - kdb.Region(inner)}
    rest = kdb.Region(inner)
    for inst in top.each_inst():
        if inst.cell.name in BLOCKS:
            r = kdb.Region(inst.bbox())
            out[inst.cell.name] = r
            rest -= r
    out["top level"] = rest
    return out


def zone_of(ly, top, c):
    """name of the area that holds the point c (database units)"""
    dbu = ly.dbu
    die = top.bbox()
    if not die.contains(c):
        return "outside the die"
    f = int(FRAME / dbu)
    if not kdb.Box(die.left + f, die.bottom + f, die.right - f, die.top - f).contains(c):
        return "pad ring"
    for inst in top.each_inst():
        if inst.cell.name in BLOCKS and inst.bbox().contains(c):
            return inst.cell.name
    return "top level"


def single_cuts(R, zones):
    res, singles = {}, {}
    for name, cut, lo, up in LEVELS:
        ov = R[lo] & R[up]
        with_cut = ov.interacting(R[cut])
        one = ov.interacting(R[cut], 1, 1)
        s = R[cut].interacting(one)
        singles[name] = (s, up)
        row = dict(cuts=R[cut].count(), overlap_areas_with_cuts=with_cut.count(), overlap_areas_with_one_cut=one.count(), by_area={})
        for z, zr in zones.items():
            row["by_area"][z] = dict(cuts=(R[cut] & zr).count(), single=(s & zr).count())
        res[name] = row
        log(name, {k: v for k, v in row.items() if k != "by_area"})
    return res, singles


def floating(dss, R, ly, top):
    dbu = ly.dbu
    l2n = kdb.LayoutToNetlist(dss)
    names = ("contact", "m1", "via1", "m2", "via2", "m3", "via3", "m4", "via4n", "via4c", "m5", "fuse")
    for n in names:
        l2n.register(R[n], n)
        l2n.connect(R[n])
    for a, b in (("contact", "m1"), ("m1", "via1"), ("via1", "m2"), ("m2", "via2"), ("via2", "m3"), ("m3", "via3"), ("via3", "m4"), ("m4", "via4n"), ("via4n", "m5"),
                 ("fuse", "via4c"), ("via4c", "m5")):
        l2n.connect(R[a], R[b])
    l2n.extract_netlist()
    res = {}
    for n in ("m1", "m2", "m3", "m4", "m5", "fuse"):
        out = l2n.evaluate_nets(R[n], {"c": R["contact"]}, "copy(area(c) <= 0.0, layer=0);", {}).merged()
        rows = []
        for p in out.each():
            b = p.bbox()
            rows.append(dict(bbox_um=[round(b.left * dbu, 3), round(b.bottom * dbu, 3), round(b.right * dbu, 3), round(b.top * dbu, 3)], area_um2=round(p.area() * dbu * dbu, 3),
                             area=zone_of(ly, top, b.center())))
        rows.sort(key=lambda r: -r["area_um2"])
        by = {}
        for r in rows:
            by[r["area"]] = by.get(r["area"], 0) + 1
        res[n] = dict(polygons=len(rows), area_um2=round(sum(r["area_um2"] for r in rows), 2), by_area=by, list=rows[:400])
        log("floating", n, res[n]["polygons"], res[n]["area_um2"], by)
    l2n._destroy()
    return res


def classify(ly, top, singles, zones, sig_of_finger, pads_mm, centre, skip=("eeg_digital_top",)):
    """net (in metal) of every single cut outside the areas in skip"""
    dbu = ly.dbu
    x1, RR = sc.extract(ly, top)
    padkey = {}
    for b in sc.openings(ly, top):
        c = b.center()
        key, name, cell = sc.ident(x1, RR["m5"], c, dbu)
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        padkey.setdefault(key, set()).add(sig_of_finger.get(f, "?") if d <= 0.01 else "?")
    padname = {k: " + ".join(sorted(v)) for k, v in padkey.items()}
    log("pad nets", len(padname))
    keep = kdb.Region()
    for z, zr in zones.items():
        if z not in skip:
            keep += zr
    out = {}
    for name, (s, up) in singles.items():
        rows = {}
        n = 0
        for p in (s & keep).each():
            c = p.bbox().center()
            key, nm, cell = sc.ident(x1, RR[up], c, dbu)
            kind = ("pad net " + padname[key]) if key in padname else "internal net"
            k2 = (zone_of(ly, top, c), kind)
            rows[k2] = rows.get(k2, 0) + 1
            n += 1
        out[name] = dict(classified=n, by_area_and_net=[dict(area=a, net=k, single_cuts=v) for (a, k), v in sorted(rows.items(), key=lambda kv: -kv[1])])
        log("classified", name, n)
    return out, sorted(padname.values())


def measure(ly, top, board=None, geom=None):
    dss = kdb.DeepShapeStore()
    dss.threads = 6
    R = layers(ly, top, dss)
    zones = areas(ly, top)
    res = dict(levels={}, floating={})
    res["levels"], singles = single_cuts(R, zones)
    res["floating"] = floating(dss, R, ly, top)
    if board is not None:
        sig = {r[0]: r[5] for r in board}
        res["single_cut_nets"], res["pad_nets"] = classify(ly, top, singles, zones, sig, geom["geometry"]["pads"], top.bbox().center())
    return res


def selftest():
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("T")
    li = {n: ly.layer(*ld) for n, ld in LD.items()}

    def box(layer, x1, y1, x2, y2):
        top.shapes(li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

    box("m1", -1000, -1000, 5000, -999)                 # gives the cell a die-sized box so the areas exist
    box("contact", 0, -999.7, 0.22, -999.48)             # ... and this wire has a contact (not floating)
    # one via between two wires
    box("m2", 1000, 1000, 1010, 1001), box("m3", 1005, 1000, 1006, 1010), box("via2", 1005.2, 1000.2, 1005.46, 1000.46)
    # two vias in one overlap
    box("m2", 1000, 1100, 1010, 1102), box("m3", 1004, 1100, 1006, 1110), box("via2", 1004.2, 1100.2, 1004.46, 1100.46), box("via2", 1005.2, 1100.2, 1005.46, 1100.46)
    # the same two wires meet twice, one via each
    box("m2", 1000, 1200, 1010, 1201), box("m2", 1000, 1200, 1001, 1220), box("m2", 1000, 1219, 1010, 1220)
    box("m3", 1008, 1195, 1009, 1225), box("via2", 1008.2, 1200.2, 1008.46, 1200.46), box("via2", 1008.2, 1219.2, 1008.46, 1219.46)
    # a Metal3 island with nothing on it
    box("m3", 1000, 1300, 1010, 1301)
    # all of the above reach no contact: 1 + 1 + 1 Metal2 nets and their Metal3. Expected floating polygons:
    # Metal2 3 (the wire, the wire, the U), Metal3 4 (three risers and the island)
    res = measure(ly, top)
    v2 = res["levels"]["Via2"]
    f = res["floating"]
    got = dict(via2_cuts=v2["cuts"], via2_overlaps=v2["overlap_areas_with_cuts"], via2_single=v2["overlap_areas_with_one_cut"], float_m1=f["m1"]["polygons"],
               float_m2=f["m2"]["polygons"], float_m3=f["m3"]["polygons"])
    exp = dict(via2_cuts=5, via2_overlaps=4, via2_single=3, float_m1=0, float_m2=3, float_m3=4)
    print("got     ", got)
    print("expected", exp)
    print("SELFTEST", "ok" if got == exp else "FAILED")
    return 0 if got == exp else 1


def main():
    path, boardpath, geompath, outpath = sys.argv[1:5]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    res = measure(ly, top, json.load(open(boardpath)), json.load(open(geompath)))
    res["input"] = path
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print(f"{'level':24s} {'cuts':>10s} {'overlaps':>10s} {'one cut':>9s}   single cuts by area")
    for n, r in res["levels"].items():
        print(f"{n:24s} {r['cuts']:10d} {r['overlap_areas_with_cuts']:10d} {r['overlap_areas_with_one_cut']:9d}   " + ", ".join(f"{z} {v['single']}" for z, v in r["by_area"].items() if v["single"]))
    for n, r in res["floating"].items():
        print(f"floating {n:5s} {r['polygons']:6d} polygons {r['area_um2']:12.2f} um2  {r['by_area']}")
    print("DFM_CUTS_DONE", outpath)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    main()
