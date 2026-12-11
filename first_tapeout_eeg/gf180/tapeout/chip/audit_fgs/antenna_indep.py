#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): antenna ratios of every net, under two readings of the connectivity.

The organizers' antenna check (precheck step 11, rule_decks/antenna.rb of the PDK's KLayout deck) reports only
the nets over the limit, so a pass says nothing about the margin. And the deck joins layers by 2-D overlap:
with the MIM option B of this chip it connects Via4 both to Metal4 and to FuseTop (the MIM top plate), so a
Via4 that lands on a top plate also joins the bottom plate under it, and at the Via3 and Metal4 steps it
joins FuseTop to any Via3 under it. A diode on one plate's net then counts for the other plate's net.

This script computes the ratio of every net, step by step as the deck does, in two readings:

  deck    the connections exactly as antenna.rb sets them (to reproduce what the organizers evaluate)
  stack   the connections of the real stack: FuseTop does not exist before Via4; a Via4 on FuseTop joins
          Metal5 to the top plate only, a Via4 off FuseTop joins Metal5 to Metal4

Formulas, limits and diode factors are the deck's: metal steps use perimeter x thickness (0.54 um, top metal
1.19 um for the 11K option) over gate area + mf x (n diode + p diode + n-well area), limit 400; via steps
use via area, limit 20; mf 2 for thin gates, 15 for thick gates and for the MIM top plate; Poly2 uses
perimeter x 0.2 um over gate area, limit 200; Contact uses contact area over gate area, limit 10.

Only nets above MIN_FRAC of the limit are written out (the count of all nets is not kept).

Self-test (--selftest): a drawn test layout with hand-computed ratios: a gate with a Metal1 wire (with and
without a diode), a MIM whose top plate carries a Metal5 wire while only the bottom plate has a diode, and a
gate on that top plate. The two readings must give the hand values, and must differ on the MIM cases.

usage: gf180/tools/venv310/bin/python -I antenna_indep.py CHIP.gds OUT.json [MIN_FRAC]
       gf180/tools/venv310/bin/python -I antenna_indep.py --selftest
"""
import json
import sys
import time

import klayout.db as kdb

LD = dict(comp=(22, 0), dnwell=(12, 0), nwell=(21, 0), lvpwell=(204, 0), dualgate=(55, 0), poly=(30, 0), nplus=(32, 0), pplus=(31, 0), res_mk=(110, 5), fuse=(75, 0),
          contact=(33, 0), m1=(34, 0), via1=(35, 0), m2=(36, 0), via2=(38, 0), m3=(42, 0), via3=(40, 0), m4=(46, 0), via4=(41, 0), m5=(81, 0))
THICK = 0.54
THICK_TOP = 1.19          # metal_top 11K (gf180mcuD), as the flow's log reports
BLOCKS = ("padring", "afe_top", "adc_top", "eeg_digital_top", "eeg_bias", "eeg_ref", "eeg_testmux")
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def layers(ly, top, dss):
    R = {}
    for n, ld in LD.items():
        li = ly.find_layer(*ld)
        R[n] = kdb.Region(kdb.RecursiveShapeIterator(ly, top, li), dss) if li is not None else kdb.Region(kdb.RecursiveShapeIterator(ly, top, ly.insert_layer(kdb.LayerInfo(*ld))), dss)
    # the deck's derived layers (generic_layers.rb)
    R["dnwell_n"] = R["dnwell"] - R["lvpwell"]
    R["all_nwell"] = R["dnwell_n"] + R["nwell"]
    R["ncomp"] = R["comp"] & R["nplus"]
    R["pcomp"] = R["comp"] & R["pplus"]
    R["tgate"] = (R["poly"] & R["comp"]) - R["res_mk"]
    R["n_diode"] = (R["ncomp"] - R["poly"]) - R["nwell"]
    R["p_diode"] = (R["pcomp"] - R["poly"]) & R["nwell"]
    R["ntap"] = (R["ncomp"] & R["all_nwell"]) - R["res_mk"]
    R["nom_gate"] = R["tgate"] - R["dualgate"]
    R["thick_gate"] = R["tgate"] & R["dualgate"]
    R["via4n"] = R["via4"] - R["fuse"]
    R["via4c"] = R["via4"] & R["fuse"]
    return R


def plan(reading):
    """[(step, connections, rules)]; a rule is (id, primary, antenna layer, kind, thickness, limit, mf, diodes)"""
    c_poly = [("poly", "tgate"), ("poly", "nom_gate"), ("poly", "thick_gate")]
    c_cont = c_poly + [("poly", "contact"), ("contact", "n_diode"), ("contact", "p_diode"), ("contact", "ntap"), ("ntap", "nwell")]
    c_m1 = c_cont + [("contact", "m1")]
    c_v1 = c_m1 + [("m1", "via1")]
    c_m2 = c_v1 + [("via1", "m2")]
    c_v2 = c_m2 + [("m2", "via2")]
    c_m3 = c_v2 + [("via2", "m3")]
    c_v3 = c_m3 + [("m3", "via3")]
    c_m4 = c_v3 + [("via3", "m4")]

    def gates(tag, layer, kind, thick, limit):
        return [(f"ANT.16_i_{tag}", "nom_gate", layer, kind, thick, limit, 2.0, True), (f"ANT.16_ii_{tag}", "thick_gate", layer, kind, thick, limit, 15.0, True)]

    def mim(tag, layer, kind, thick, limit):
        return [(f"ANT.16_iii_{tag}", "fuse", layer, kind, thick, limit, 15.0, True)]

    out = [("poly2", c_poly, [("ANT.1", "tgate", "poly", "perim", 0.2, 200.0, 0.0, False)]),
           ("contact", c_cont, [("ANT.8", "tgate", "contact", "area", 0.0, 10.0, 0.0, False)]),
           ("metal1", c_m1, gates("ANT.2", "m1", "perim", THICK, 400.0)),
           ("via1", c_v1, gates("ANT.9", "via1", "area", 0.0, 20.0)),
           ("metal2", c_m2, gates("ANT.3", "m2", "perim", THICK, 400.0)),
           ("via2", c_v2, gates("ANT.10", "via2", "area", 0.0, 20.0)),
           ("metal3", c_m3, gates("ANT.4", "m3", "perim", THICK, 400.0))]
    if reading == "deck":
        out += [("via3", c_v3 + [("via3", "fuse")], gates("ANT.11", "via3", "area", 0.0, 20.0) + mim("ANT.15_V3_MIMB", "via3", "area", 0.0, 20.0)),
                ("metal4", c_m4 + [("via3", "fuse")], gates("ANT.5", "m4", "perim", THICK, 400.0) + mim("ANT.14_M4_MIMB", "m4", "perim", THICK, 400.0)),
                ("via4", c_m4 + [("m4", "via4"), ("via4", "fuse")], gates("ANT.12", "via4", "area", 0.0, 20.0) + mim("ANT.15_V4_MIMB", "via4", "area", 0.0, 20.0)),
                ("metal5", c_m4 + [("m4", "via4"), ("via4", "m5"), ("via4", "fuse")],
                 gates("ANT.6", "m5", "perim", THICK_TOP, 400.0) + mim("ANT.14_M5_MIMB", "m5", "perim", THICK_TOP, 400.0))]
    elif reading == "stack":
        out += [("via3", c_v3, gates("ANT.11", "via3", "area", 0.0, 20.0)),
                ("metal4", c_m4, gates("ANT.5", "m4", "perim", THICK, 400.0)),
                ("via4", c_m4 + [("m4", "via4n"), ("fuse", "via4c")], gates("ANT.12", "via4n", "area", 0.0, 20.0) + mim("ANT.15_V4_MIMB", "via4c", "area", 0.0, 20.0)),
                ("metal5", c_m4 + [("m4", "via4n"), ("via4n", "m5"), ("fuse", "via4c"), ("via4c", "m5")],
                 gates("ANT.6", "m5", "perim", THICK_TOP, 400.0) + mim("ANT.14_M5_MIMB", "m5", "perim", THICK_TOP, 400.0))]
    else:
        raise ValueError(reading)
    return out


def expression(kind, diodes):
    d = "area(n_diode) + area(p_diode) + area(nwell)" if diodes else "0.0"
    a = "perimeter(antenna_layer) * thickness" if kind == "perim" else "area(antenna_layer)"
    return (f"var garea = area; var darea = {d}; var ant = {a}; var ar = ant / (garea + mf * darea); "
            "put('GATE_AREA', garea); put('DIODES_AREA', darea); put('ANT', ant); put('RATIO', ar); copy(ar > thr, layer=0, limit=1);")


def evaluate(dss, R, reading, min_frac):
    """{rule: {"limit", "step", "nets": [(ratio, gate area, diode area, antenna, x um, y um)]}}"""
    res = {}
    for step, conns, rules in plan(reading):
        l2n = kdb.LayoutToNetlist(dss)
        names = []
        for a, b in conns:
            for n in (a, b):
                if n not in names:
                    names.append(n)
        for n in names:
            l2n.register(R[n], n)
            l2n.connect(R[n])
        for a, b in conns:
            l2n.connect(R[a], R[b])
        l2n.extract_netlist()
        dbu = l2n.internal_layout().dbu
        for rid, prim, ant, kind, thick, limit, mf, diodes in rules:
            sec = {"antenna_layer": R[ant]}
            if diodes:
                sec.update(n_diode=R["n_diode"], p_diode=R["p_diode"], nwell=R["nwell"])
            out = l2n.evaluate_nets(R[prim], sec, expression(kind, diodes), {"thickness": thick, "mf": mf, "thr": limit * min_frac})
            nets = []
            for p in out.each():
                b = p.bbox()
                nets.append((float(p.property("RATIO")), float(p.property("GATE_AREA")), float(p.property("DIODES_AREA")), float(p.property("ANT")),
                             round(b.center().x * dbu, 3), round(b.center().y * dbu, 3)))
            nets.sort(reverse=True)
            res[rid] = dict(step=step, primary=prim, antenna_layer=ant, limit=limit, mf=mf, nets=nets)
            log(reading, rid, "nets above the floor", len(nets), "max", round(nets[0][0], 3) if nets else 0.0)
        l2n._destroy()
    return res


def block_boxes(ly, top):
    out = {}
    for inst in top.each_inst():
        n = inst.cell.name
        if n in BLOCKS:
            b = inst.bbox()
            out[n] = [b.left * ly.dbu, b.bottom * ly.dbu, b.right * ly.dbu, b.top * ly.dbu]
    return out


def block_of(boxes, x, y):
    for n in BLOCKS[1:]:
        if n in boxes and boxes[n][0] <= x <= boxes[n][2] and boxes[n][1] <= y <= boxes[n][3]:
            return n
    core = [boxes[n] for n in BLOCKS[1:] if n in boxes]
    if core:
        x1, y1, x2, y2 = min(b[0] for b in core), min(b[1] for b in core), max(b[2] for b in core), max(b[3] for b in core)
        if not (x1 - 60 <= x <= x2 + 60 and y1 - 60 <= y <= y2 + 60):
            return "padring"
    return "top level"


def summary(res, boxes, top_n=10):
    out = {}
    for rid, d in res.items():
        lim = d["limit"]
        r = [n[0] for n in d["nets"]]
        out[rid] = dict(step=d["step"], primary=d["primary"], antenna_layer=d["antenna_layer"], limit=lim, mf=d["mf"], nets_listed=len(r), max_ratio=round(r[0], 4) if r else 0.0,
                        max_over_limit=round(r[0] / lim, 4) if r else 0.0,
                        over={f: sum(1 for v in r if v > lim * f) for f in (0.25, 0.5, 0.75, 1.0)},
                        top=[dict(ratio=round(n[0], 4), gate_area_um2=round(n[1], 4), diode_area_um2=round(n[2], 4), antenna_um2=round(n[3], 4), x_um=n[4], y_um=n[5],
                                  block=block_of(boxes, n[4], n[5])) for n in d["nets"][:top_n]],
                        hist=[sum(1 for v in r if lim * a < v <= lim * b) for a, b in ((0.1, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0), (1.0, 1e30))],
                        # every listed net: ratio, gate area, diode area, antenna perimeter area or via area, x, y (antenna_deck_scaled.py compares these values)
                        nets=[[float(f"{n[0]:.9g}"), float(f"{n[1]:.9g}"), float(f"{n[2]:.9g}"), float(f"{n[3]:.9g}"), n[4], n[5]] for n in d["nets"]])
    return out


def run(path, out_path, min_frac):
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    dss = kdb.DeepShapeStore()
    dss.threads = 6
    R = layers(ly, top, dss)
    log("layers", {n: R[n].count() for n in ("nom_gate", "thick_gate", "fuse", "via4n", "via4c")})
    boxes = block_boxes(ly, top)
    rep = dict(input=path, top=top.name, min_frac=min_frac, thickness_um=THICK, top_metal_thickness_um=THICK_TOP, blocks=boxes,
               counts={n: R[n].count() for n in ("tgate", "nom_gate", "thick_gate", "fuse", "via4", "via4n", "via4c")}, readings={})
    for reading in ("deck", "stack"):
        rep["readings"][reading] = summary(evaluate(dss, R, reading, min_frac), boxes)
    with open(out_path, "w") as f:
        json.dump(rep, f, indent=1)
    print(f"{'rule':24s} {'limit':>6s} | {'deck max':>10s} {'/limit':>7s} {'>50%':>6s} {'>100%':>6s} | {'stack max':>10s} {'/limit':>7s} {'>50%':>6s} {'>100%':>6s}")
    for rid in rep["readings"]["deck"]:
        a, b = rep["readings"]["deck"][rid], rep["readings"]["stack"].get(rid)
        s = f"{rid:24s} {a['limit']:6.0f} | {a['max_ratio']:10.3f} {a['max_over_limit']:7.3f} {a['over'][0.5]:6d} {a['over'][1.0]:6d} | "
        s += f"{b['max_ratio']:10.3f} {b['max_over_limit']:7.3f} {b['over'][0.5]:6d} {b['over'][1.0]:6d}" if b else "     (the MIM does not exist at this step)"
        print(s)
    print("ANTENNA_INDEP_DONE", out_path)


def selftest_layout():
    """a drawn test layout and the hand-computed ratio of each case in each reading"""
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("T")
    li = {n: ly.layer(*ld) for n, ld in LD.items()}

    def box(layer, x1, y1, x2, y2):
        top.shapes(li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

    def gate(x, y):
        """thin n-channel gate 0.5 x 1 um at (x, y), with a contact on its poly at (x + 0.9 .. x + 1.1, y + 1.2 .. y + 1.4)"""
        box("comp", x, y, x + 2, y + 1)
        box("nplus", x - 0.2, y - 0.2, x + 2.2, y + 1.2)
        box("poly", x + 0.75, y - 0.5, x + 1.25, y + 1.6)
        box("contact", x + 0.9, y + 1.2, x + 1.1, y + 1.4)
        return 0.5

    def diode(x, y, s):
        """n+ diffusion s x s um outside n-well with a contact at (x + 0.1 .. x + 0.3, y + 0.1 .. y + 0.3)"""
        box("comp", x, y, x + s, y + s)
        box("nplus", x - 0.2, y - 0.2, x + s + 0.2, y + s + 0.2)
        box("contact", x + 0.1, y + 0.1, x + 0.3, y + 0.3)
        return s * s

    def mim(x, y):
        """MIM: top plate 10 x 10 um on a 12 x 12 um Metal4 plate. The top plate carries a Metal5 wire
        200 x 1 um through one Via4. The bottom plate goes down a via stack to a 2 x 2 um n diode."""
        box("m4", x, y, x + 12, y + 12)
        box("fuse", x + 1, y + 1, x + 11, y + 11)
        box("via4", x + 5, y + 5, x + 5.26, y + 5.26)
        box("m5", x + 4.5, y + 4.5, x + 204.5, y + 5.5)
        box("m4", x + 12, y, x + 21, y + 1)
        for v, m in (("via3", "m3"), ("via2", "m2"), ("via1", "m1")):
            box(v, x + 20.1, y + 0.1, x + 20.36, y + 0.36)
            box(m, x + 20, y, x + 21, y + 1)
        return 100.0, diode(x + 20, y, 2.0)

    exp = {}
    # A: gate + Metal1 wire 100 x 0.4 um, no diode
    ga = gate(0, 0)
    box("m1", 0.8, 1.1, 100.8, 1.5)
    v = 2 * (100 + 0.4) * THICK / ga
    exp["A gate"] = dict(rule="ANT.16_i_ANT.2", xy=(1.0, 0.5), deck=v, stack=v)
    # B: the same with a 1 x 1 um n diode under the wire
    gb = gate(0, 100)
    box("m1", 0.8, 101.1, 100.8, 101.5)
    db = diode(50, 101.0, 1.0)
    v = 2 * (100 + 0.4) * THICK / (gb + 2 * db)
    exp["B gate"] = dict(rule="ANT.16_i_ANT.2", xy=(1.0, 100.5), deck=v, stack=v)
    # C: MIM alone; only the bottom plate has a diode
    fa, dc = mim(0, 300)
    per = 2 * (200 + 1.0)
    exp["C MIM"] = dict(rule="ANT.16_iii_ANT.14_M5_MIMB", xy=(6.0, 306.0), deck=per * THICK_TOP / (fa + 15 * dc), stack=per * THICK_TOP / fa)
    # D: the same MIM, and a gate that reaches the top plate's Metal5 wire through a stack of its own
    fd, dd = mim(0, 600)
    gd = gate(150, 580)
    for m in ("m1", "m2", "m3", "m4"):
        box(m, 150.8, 581.1, 151.8, 582.1)
    for v_ in ("via1", "via2", "via3", "via4"):
        box(v_, 151.2, 581.5, 151.46, 581.76)
    box("m5", 150.8, 581.1, 151.8, 605.0)          # arm from the stack up into the wire (y 604.5 .. 605.5)
    per = 2 * (200 + 1.0) + 2 * (604.5 - 581.1)      # wire plus the arm's two long sides below the wire
    exp["D gate"] = dict(rule="ANT.16_i_ANT.6", xy=(151.0, 580.5), deck=per * THICK_TOP / (gd + 2 * dd), stack=per * THICK_TOP / gd)
    exp["D MIM"] = dict(rule="ANT.16_iii_ANT.14_M5_MIMB", xy=(6.0, 606.0), deck=per * THICK_TOP / (fd + 15 * dd), stack=per * THICK_TOP / fd)
    return ly, top, exp


def run_selftest():
    ly, top, exp = selftest_layout()
    dss = kdb.DeepShapeStore()
    R = layers(ly, top, dss)
    got = {r: evaluate(dss, R, r, 0.0) for r in ("deck", "stack")}
    ok = True
    for name, e in exp.items():
        for reading in ("deck", "stack"):
            near = [n for n in got[reading][e["rule"]]["nets"] if abs(n[4] - e["xy"][0]) < 12 and abs(n[5] - e["xy"][1]) < 12]
            val = near[0][0] if len(near) == 1 else None
            good = val is not None and abs(val - e[reading]) <= 1e-6 * e[reading]
            ok = ok and good
            print(f"{name:7s} {reading:5s} {e['rule']:26s} expected {e[reading]:12.5f} got {val if val is None else round(val, 5)} {'ok' if good else 'DIFFERENT'}")
    differ = all(exp[k]["stack"] > 1.5 * exp[k]["deck"] for k in ("C MIM", "D gate", "D MIM"))
    print("the two readings differ on the MIM cases:", differ)
    print("SELFTEST", "ok" if ok and differ else "FAILED")
    return 0 if ok and differ else 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(run_selftest())
    run(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.1)
