#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): the manual's rules and guidelines that no public deck evaluated
(drm_cover.py lists them), measured on the layout itself where this chip has their subject. The design is only read.

  pad      chapter 9.1 / 9.2 (bond pad rule PAD.4 and guidelines PAD.1 to PAD.20), for the 72 openings: opening
           size and spacing, top-metal overlap of the opening, metal overlap of the vias in the 2 um ring around the
           opening (the manual checks those; the vias under the opening are listed too), opening to the seal ring's
           marker, to COMP, to Poly2, to metal that is not pad metal, pad metal to pad metal. "Pad metal" as the
           manual defines it: the metal polygons that interact with the opening.
  corner   14.6.2 (die corner guidelines): the nearest gate, COMP and metal (the seal ring left out) to each corner
  mim      10.4.2 guideline and 5.4 / MP.10: what lies under the MIM capacitors (gates, resistor bodies, metal)
  res      PRES.8 / HRES.11 (poly resistor current density, 1 mA/um): every resistor of the extracted netlist with
           the whole supply limit (VMAX) across it alone: an upper bound that needs no simulation
  fill     DPF.12 / DPF.13 (dummy Poly2 to circuit Metal1 / Metal2, 2 um), DCF.9 (dummy COMP to pad opening, 7 um),
           DCF.8b (RES_MK regions wider than 80 um both ways), dummy metal on consecutive layers (DM.9)
  seal     GR.7 / GR.8 (contact and via spacing 0.7 um inside the seal ring's marker), and whether the ring's metal
           meets any other metal (12.3.2 asks for a connection to a ground pad)
  lu7      LU.7 guideline: tap contact area against gate area (3 %), per block
  shapes   5.1 SH.5: gates (Poly2 over COMP) that are not rectangles, per block
  marks    where ESD_MK and Latchup_MK exist (the ESD device guidelines of 14.4 concern marked devices only)

Self-tests (in memory, on the same data): a COMP box 5 um from one opening, a via without metal overlap in one
opening's ring, a gate under one MIM capacitor, a gate 100 um from one die corner, a dummy Poly2 square 1 um from a
Metal1 line: each must change its measurement.

usage: gf180/tools/venv310/bin/python -I drm_uncoded.py CHIP.gds LAYOUT.cir OUT.json
       gf180/tools/venv310/bin/python -I drm_uncoded.py seal-selftest CHIP.gds      (the seal ring's plants alone)
"""
import json
import os
import sys
import time

from collections import Counter, defaultdict

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist_same as ns  # noqa: E402

LD = {"comp": (22, 0), "comp_dummy": (22, 4), "poly": (30, 0), "poly_dummy": (30, 4), "nplus": (32, 0), "pplus": (31, 0),
      "nwell": (21, 0), "contact": (33, 0), "m1": (34, 0), "m2": (36, 0), "m3": (42, 0), "m4": (46, 0), "m5": (81, 0),
      "v1": (35, 0), "v2": (38, 0), "v3": (40, 0), "v4": (41, 0), "pad": (37, 0), "gr_mk": (167, 5), "fusetop": (75, 0),
      "res_mk": (110, 5), "esd_mk": (24, 5), "latchup_mk": (137, 5), "sab": (49, 0),
      "m1_dummy": (34, 4), "m2_dummy": (36, 4), "m3_dummy": (42, 4), "m4_dummy": (46, 4), "m5_dummy": (81, 4)}
VIA = {"v1": ("m1", "m2", "PAD.14", "PAD.13"), "v2": ("m2", "m3", "PAD.12", "PAD.11"),
       "v3": ("m3", "m4", "PAD.10", "PAD.9"), "v4": ("m4", "m5", "PAD.8", "PAD.7 (PAD.5: top via in top metal)")}
PROJ = kdb.Region.Projection
EUCL = kdb.Region.Euclidian
VMAX = 3.63          # V: the manual's limit for the 3.3 V supply (14.1), taken across every resistor alone
SKIP = ("padring", "chip_decap")


class Chip:
    def __init__(self, path):
        self.ly = kdb.Layout()
        self.ly.read(path)
        self.top = self.ly.cell("chip_top")
        self.dbu = self.ly.dbu
        self.cache = {}
        self.dss = kdb.DeepShapeStore()       # whole-chip layers are kept hierarchical (flat Metal1 alone takes GBs)

    def um(self, v):
        return round(v * self.dbu, 4)

    def flat(self, name):
        if name not in self.cache:
            li = self.ly.find_layer(*LD[name])
            self.cache[name] = kdb.Region() if li is None else kdb.Region(self.top.begin_shapes_rec(li), self.dss)
        return self.cache[name]

    def reset(self):
        self.cache = {}
        self.dss = kdb.DeepShapeStore()

    def near(self, name, box):
        li = self.ly.find_layer(*LD[name])
        return kdb.Region() if li is None else kdb.Region(self.top.begin_shapes_rec_overlapping(li, box)).merged()

    def openings(self):
        li = self.ly.find_layer(*LD["pad"])
        return [p.bbox() for p in kdb.Region(self.top.begin_shapes_rec(li)).merged().each()
                if p.is_box() and p.bbox().width() == 60000 and p.bbox().height() == 60000]

    def blocks(self):
        return [(i.cell.name, i.bbox()) for i in self.top.each_inst() if i.cell.name not in SKIP and not i.cell.name.endswith("_FILL")]


def dmin(pairs, dbu):
    v = [p.distance() for p in pairs.each()]
    return (round(min(v) * dbu, 4), len(v)) if v else (None, 0)


def sep(a, b, lim, dbu):
    """Smallest distance between two regions if below lim (um), with the number of edge pairs."""
    if a.is_empty() or b.is_empty():
        return None, 0
    return dmin(a.separation_check(b, int(lim / dbu), True, EUCL), dbu)


def pad_checks(c):
    dbu = c.dbu
    ops = c.openings()
    allop = kdb.Region()
    for b in ops:
        allop.insert(b)
    out = {"openings": len(ops), "PAD.1_opening_um": sorted({(c.um(b.width()), c.um(b.height())) for b in ops})}
    out["PAD.2_opening_space_min_um"] = dmin(allop.space_check(int(200 / dbu), True, EUCL), dbu)[0]
    gr = c.flat("gr_mk")
    # PAD.15 / PAD.16: each opening's distance to the marker of the seal ring (its inner edge is the nearest part)
    d_gr = []
    for b in ops:
        d_gr.append(sep(kdb.Region(b), gr & kdb.Region(b.enlarged(int(250 / dbu), int(250 / dbu))), 250, dbu)[0])
    out["PAD.15_16_opening_to_seal_ring_marker_um"] = dict(min=min(d_gr), max=max(d_gr))
    worst = {}

    def keep(key, val, smaller=True):
        if val is None:
            return
        if key not in worst or (val < worst[key] if smaller else val > worst[key]):
            worst[key] = val

    counts = {}
    padmetal = {k: kdb.Region() for k in ("m1", "m2", "m3", "m4", "m5")}
    for b in ops:
        op = kdb.Region(b)
        win = b.enlarged(int(30 / dbu), int(30 / dbu))
        met = {k: c.near(k, win) for k in ("m1", "m2", "m3", "m4", "m5")}
        pm = {k: r.interacting(op) for k, r in met.items()}
        for k in pm:
            padmetal[k] += pm[k]
        # PAD.4: top metal overlap of the opening
        e = pm["m5"].enclosing_check(op, int(10 / dbu), True, PROJ)
        keep("PAD.4_top_metal_overlap_of_opening_um", dmin(e, dbu)[0])
        if (op - pm["m5"]).area():
            keep("PAD.4_top_metal_overlap_of_opening_um", 0.0)
        ring = op.sized(int(2 / dbu)) - op
        for v, (lo, hi, g_lo, g_hi) in VIA.items():
            vv = c.near(v, win)
            for part, sel in (("ring", vv.interacting(ring).not_inside(op)), ("under", vv.inside(op))):
                counts[f"{v}_{part}"] = counts.get(f"{v}_{part}", 0) + sel.count()
                if sel.is_empty():
                    continue
                for m_, g in ((lo, g_lo), (hi, g_hi)):
                    bare = (sel - met[m_]).count()
                    en = dmin(met[m_].enclosing_check(sel, int(0.5 / dbu), True, PROJ), dbu)
                    val = 0.0 if bare else (en[0] if en[0] is not None else 0.5)      # 0.5: no edge nearer than the guideline
                    keep(f"{part}:{v}_in_{m_}_min_overlap_um [{g.split(' ')[0]}]", val)
                    counts[f"{part}:{v}_in_{m_}_below_0.5"] = counts.get(f"{part}:{v}_in_{m_}_below_0.5", 0) + en[1]
        # PAD.17 / PAD.18: opening to COMP and Poly2 (drawn, not dummy)
        for k, g in (("comp", "PAD.17"), ("poly", "PAD.18")):
            keep(f"{g}_opening_to_{k}_um", sep(op, c.near(k, win), 30, dbu)[0])
        # PAD.19a / PAD.19b: opening to metal that is not pad metal
        for k in met:
            keep(f"PAD.19{'b' if k == 'm5' else 'a'}_opening_to_other_{k}_um", sep(op, met[k] - pm[k], 30, dbu)[0])
    out["worst_over_pads"] = dict(sorted(worst.items()))
    out["via_counts_over_pads"] = dict(sorted(counts.items()))
    # PAD.20: pad metal to pad metal
    # between different pads' metal only (isolated_check: a plate's own slots are not a pad-to-pad space)
    out["PAD.20_pad_metal_space_min_um"] = {k: dmin(r.merged().isolated_check(int(20 / dbu), True, EUCL), dbu)[0] for k, r in padmetal.items()}
    out["pad_metal_polygons"] = {k: r.merged().count() for k, r in padmetal.items()}
    return out


def nearest(pt, region, dbu, start=50.0, stop=800.0):
    """Distance (um) from a point to the nearest polygon of a region, searched in growing boxes around the point
    (a separation check with a large distance would return every edge in range)."""
    r = start
    while r <= stop:
        h = int(r / dbu)
        part = region & kdb.Region(kdb.Box(pt.x - h, pt.y - h, pt.x + h, pt.y + h))
        if not part.is_empty():
            d = min(e.distance_abs(pt) for p in part.each() for e in p.each_edge()) * dbu
            if d <= r:
                return round(d, 3)
            r = d + 0.001                              # something nearer may lie just outside this box
            continue
        r *= 2
    return None


def corner_checks(c):
    dbu = c.dbu
    die = c.top.bbox()
    gr_li = c.ly.find_layer(*LD["gr_mk"])
    res = {}
    lim = int(800 / dbu)
    for nm, (x, y) in (("SW", (die.left, die.bottom)), ("SE", (die.right, die.bottom)), ("NW", (die.left, die.top)), ("NE", (die.right, die.top))):
        pt = kdb.Point(x, y)
        box = kdb.Box(x - lim, y - lim, x + lim, y + lim)
        gr = kdb.Region(c.top.begin_shapes_rec_overlapping(gr_li, box)).merged()
        comp = c.near("comp", box)
        gates = c.near("poly", box) & comp
        comp = comp.not_interacting(gr)                              # the seal ring's own COMP left out
        d = {"gate_um": nearest(pt, gates, dbu), "comp_um": nearest(pt, comp, dbu)}
        mm = None
        for k in ("m1", "m2", "m3", "m4", "m5"):
            v = nearest(pt, c.near(k, box).not_interacting(gr), dbu)        # the seal ring's metal left out
            d[f"{k}_um"] = v
            if v is not None and (mm is None or v < mm[0]):
                mm = (v, k)
        d["metal_um"], d["metal_layer"] = mm if mm else (None, None)
        r400 = kdb.Region(kdb.Box(x - int(400 / dbu), y - int(400 / dbu), x + int(400 / dbu), y + int(400 / dbu)))
        d["gate_area_within_400um_box_um2"] = round((gates & r400).area() * dbu * dbu, 1)
        d["gates_within_400um_box"] = (gates & r400).count()
        res[nm] = d
    return res


def mim_checks(c):
    dbu = c.dbu
    mim = c.flat("fusetop")
    gates = c.flat("poly") & c.flat("comp")
    resb = c.flat("poly") & c.flat("res_mk")
    a = mim.area() * dbu * dbu
    out = {"mim_polygons": mim.count(), "mim_area_um2": round(a, 1),
           "gate_area_under_mim_um2": round((gates & mim).area() * dbu * dbu, 3),
           "comp_area_under_mim_um2": round((c.flat("comp") & mim).area() * dbu * dbu, 3),
           "resistor_body_under_mim_um2": round((resb & mim).area() * dbu * dbu, 3),
           "poly_under_mim_um2": round((c.flat("poly") & mim).area() * dbu * dbu, 3)}
    for k in ("m1", "m2", "m3"):
        out[f"{k}_share_under_mim"] = round((c.flat(k) & mim).area() * dbu * dbu / a, 4) if a else None
    ra = resb.area() * dbu * dbu
    out["resistor_body_um2"] = round(ra, 1)
    for k in ("m1", "m2", "m3", "m4", "m5"):
        out[f"{k}_share_over_resistor_bodies"] = round((c.flat(k) & resb).area() * dbu * dbu / ra, 4) if ra else None
    return out


def res_checks(cir):
    pins, devs = ns.read(cir)
    out = {}
    above = defaultdict(list)
    for key, (kind, model, nets, par) in devs.items():
        if kind != "R":
            continue
        r = float(par.split()[0])
        w = float(par.split("W=")[1].split("U")[0])
        j = VMAX / r / w * 1e3                       # mA per um of width with VMAX across this resistor alone
        d = out.setdefault(model, {"count": 0, "j_bound_max_ma_per_um": 0.0, "r_min_ohm": r, "w_um": set()})
        d["count"] += 1
        d["w_um"].add(w)
        d["r_min_ohm"] = min(d["r_min_ohm"], r)
        if j > d["j_bound_max_ma_per_um"]:
            d["j_bound_max_ma_per_um"], d["at"] = round(j, 5), list(key[1:3])
        if j > 1.0:
            above[(model, round(r, 2), w)].append([float(key[1]), float(key[2])])
    for d in out.values():
        d["w_um"] = sorted(d["w_um"])
    return {"vmax_v": VMAX, "limit_ma_per_um": 1.0, "models": out,
            "bound_above_the_limit": [{"model": m, "ohm": r, "w_um": w, "devices": len(v), "j_bound_ma_per_um": round(VMAX / r / w * 1e3, 3),
                                       "current_at_the_limit_ma": round(w * 1.0, 2), "voltage_at_the_limit_v": round(w * 1e-3 * r, 4), "first_at_um": v[0]}
                                      for (m, r, w), v in sorted(above.items(), key=lambda kv: -VMAX / kv[0][1] / kv[0][2])]}


def fill_checks(c):
    dbu = c.dbu
    out = {}
    pd = c.flat("poly_dummy")
    out["dummy_poly_shapes"] = pd.count()
    for k, g in (("m1", "DPF.12"), ("m2", "DPF.13")):
        v, n = sep(pd, c.flat(k), 2, dbu)
        out[f"{g}_dummy_poly_to_{k}_min_um"] = v
        out[f"{g}_pairs_below_2um"] = n
        out[f"{g}_dummy_poly_overlapping_{k}"] = pd.interacting(c.flat(k)).count()
    ops = kdb.Region()
    for b in c.openings():
        ops.insert(b)
    out["DCF.9_dummy_comp_to_pad_opening_min_um"] = sep(c.flat("comp_dummy"), ops, 7, dbu)[0]
    out["dummy_comp_under_openings"] = c.flat("comp_dummy").interacting(ops).count()
    big = [p.bbox() for p in c.flat("res_mk").merged().each() if p.bbox().width() * dbu > 80 and p.bbox().height() * dbu > 80]
    out["DCF.8b_res_mk_regions"] = c.flat("res_mk").count()
    out["DCF.8b_res_mk_over_80um_both_ways"] = [[c.um(b.left), c.um(b.bottom), c.um(b.right), c.um(b.top)] for b in big]
    # DM.9: the dummy metal of consecutive layers should not be exact copies (an offset is asked for)
    for a, b in (("m1_dummy", "m2_dummy"), ("m2_dummy", "m3_dummy"), ("m3_dummy", "m4_dummy"), ("m4_dummy", "m5_dummy")):
        ra, rb = c.flat(a), c.flat(b)
        if ra.is_empty() or rb.is_empty():
            out[f"DM.9_{a}_vs_{b}"] = None
            continue
        out[f"DM.9_{a}_vs_{b}"] = dict(shapes=[ra.count(), rb.count()], share_of_lower_covered_by_upper=round((ra & rb).area() / ra.area(), 4))
    return out


def seal_checks(c):
    """The seal ring (manual 12.3, 12.4). Everything is taken flat from four bands along the die edges that hold
    the ring's marker plus 14 um, not from the whole chip."""
    dbu = c.dbu
    li = c.ly.find_layer(*LD["gr_mk"])
    gr = kdb.Region(c.top.begin_shapes_rec(li)).merged()
    out = {"marker_polygons": gr.count(), "marker_holes": sum(p.holes() for p in gr.each())}
    die, gb = c.top.bbox(), gr.bbox()
    hole = None
    for p in gr.each():
        for h in range(p.holes()):
            hb = kdb.Polygon(list(p.each_point_hole(h))).bbox()
            hole = hb if hole is None or hb.area() > hole.area() else hole
    out["die_um"] = [round(die.width() * dbu, 3), round(die.height() * dbu, 3)]
    out["marker_bbox_to_die_edge_um"] = [round((gb.left - die.left) * dbu, 3), round((die.right - gb.right) * dbu, 3)]
    out["marker_width_um"] = None if hole is None else [round((hole.left - gb.left) * dbu, 3), round((hole.bottom - gb.bottom) * dbu, 3),
                                                        round((gb.right - hole.right) * dbu, 3), round((gb.top - hole.top) * dbu, 3)]
    m = int(14 / dbu)
    inner = hole if hole is not None else gb.enlarged(-int(30 / dbu), -int(30 / dbu))
    bands = [kdb.Box(gb.left - m, gb.bottom - m, inner.left + m, gb.top + m), kdb.Box(inner.right - m, gb.bottom - m, gb.right + m, gb.top + m),
             kdb.Box(gb.left - m, gb.bottom - m, gb.right + m, inner.bottom + m), kdb.Box(gb.left - m, inner.top - m, gb.right + m, gb.top + m)]

    def band(k):
        r = kdb.Region()
        lk = c.ly.find_layer(*LD[k])
        if lk is not None:
            for bx in bands:
                r += kdb.Region(c.top.begin_shapes_rec_overlapping(lk, bx))
        return r.merged()
    co = band("contact") & gr
    out["GR.7_contacts_in_ring"] = co.count()
    out["GR.7_contact_shapes"] = dict(Counter(f"{min(p.bbox().width(), p.bbox().height()) * dbu:.2f} wide, "
                                              + ("long" if max(p.bbox().width(), p.bbox().height()) > 10 * min(p.bbox().width(), p.bbox().height()) else "short")
                                              for p in co.each()))
    out["GR.7_contact_space_min_um"], out["GR.7_pairs_below_0.7"] = dmin(co.space_check(int(0.7 / dbu), True, EUCL), dbu)
    for v in ("v1", "v2", "v3", "v4", "v5"):
        if v not in LD:
            continue
        r = band(v) & gr
        mn, n = dmin(r.space_check(int(0.7 / dbu), True, EUCL), dbu)
        out[f"GR.8_{v}"] = dict(cuts=r.count(), space_min_um=mn, pairs_below_07=n)
    out["ring_layers"] = {}
    ringmetal, others = kdb.Region(), {}
    for k in ("comp", "pplus", "nplus", "nwell", "poly", "m1", "m2", "m3", "m4", "m5"):
        allk = band(k)
        ring = allk.interacting(gr)
        others[k] = allk.not_interacting(gr)
        if k.startswith("m"):
            ringmetal += ring
        out["ring_layers"][k] = {"ring_polygons": ring.count(), "ring_area_um2": round(ring.area() * dbu * dbu, 1),
                                 "ring_polygons_leaving_the_marker": ring.not_inside(gr).count()}
    ringmetal = ringmetal.merged()
    # 12.3.1: the ring's metal to any unrelated N-well, COMP, Poly2 and metal (10 um)
    out["12.3.1_ring_metal_to_other_min_um"] = {k: sep(ringmetal, others[k], 14, dbu)[0] for k in ("nwell", "comp", "poly", "m1", "m2", "m3", "m4", "m5")}
    return out


def lu7_checks(c):
    """Guideline LU.7: the contact area on the taps against the gate area, block by block (flat inside each block's box)."""
    dbu = c.dbu
    out = {}
    for nm, b in c.blocks():
        comp, poly, nw = c.near("comp", b), c.near("poly", b), c.near("nwell", b)
        box = kdb.Region(b)
        gates = (comp & poly) & box
        ptap = (comp & c.near("pplus", b)) - nw - poly
        ntap = ((comp & c.near("nplus", b)) & nw) - poly
        co = c.near("contact", b) & box
        d = out.setdefault(nm, {"gate_um2": 0.0, "n_gate_um2": 0.0, "p_gate_um2": 0.0, "p_tap_contact_um2": 0.0, "n_tap_contact_um2": 0.0,
                                "gates_not_rectangles": 0, "gates": 0})
        d["gate_um2"] += gates.area() * dbu * dbu
        d["n_gate_um2"] += (gates - nw).area() * dbu * dbu
        d["p_gate_um2"] += (gates & nw).area() * dbu * dbu
        d["p_tap_contact_um2"] += (co & ptap).area() * dbu * dbu
        d["n_tap_contact_um2"] += (co & ntap).area() * dbu * dbu
        d["gates"] += gates.count()
        d["gates_not_rectangles"] += gates.non_rectangles().count()
    for d in out.values():
        d["p_tap_contact_over_n_gate"] = round(d["p_tap_contact_um2"] / d["n_gate_um2"], 4) if d["n_gate_um2"] else None
        d["n_tap_contact_over_p_gate"] = round(d["n_tap_contact_um2"] / d["p_gate_um2"], 4) if d["p_gate_um2"] else None
        d["all_tap_contact_over_gate"] = round((d["p_tap_contact_um2"] + d["n_tap_contact_um2"]) / d["gate_um2"], 4) if d["gate_um2"] else None
        for k in ("gate_um2", "n_gate_um2", "p_gate_um2", "p_tap_contact_um2", "n_tap_contact_um2"):
            d[k] = round(d[k], 1)
    return out


def mark_checks(c):
    dbu = c.dbu
    core = kdb.Region()
    for nm, b in c.blocks():
        core.insert(b)
    out = {}
    for k in ("esd_mk", "latchup_mk", "sab"):
        r = c.flat(k)
        out[k] = dict(area_um2=round(r.area() * dbu * dbu, 1), area_inside_block_boxes_um2=round((r & core).area() * dbu * dbu, 1))
    return out


def selftest(path):
    """Plant one fault per measurement in memory and see the measurement move."""
    res = {}
    c = Chip(path)
    dbu = c.dbu
    b = c.openings()[0]
    u = int(1 / dbu)
    cx, cy = b.center().x, b.center().y
    before_pad = pad_checks(c)
    before_corner = corner_checks(c)
    before_mim = mim_checks(c)
    before_fill = fill_checks(c)
    top = c.top
    # a COMP box 1 um outside the opening (the PDK's pad already has a tap 3.485 um away, so the plant must be nearer)
    top.shapes(c.ly.layer(*LD["comp"])).insert(kdb.Box(b.right + u, cy, b.right + 2 * u, cy + u))
    # a via1 in the ring without metal: 1 um outside the opening
    top.shapes(c.ly.layer(*LD["v1"])).insert(kdb.Box(b.right + u, cy + 3 * u, b.right + u + 260, cy + 3 * u + 260))
    # a gate under the first MIM capacitor
    m = next(kdb.Region(top.begin_shapes_rec(c.ly.find_layer(*LD["fusetop"]))).each()).bbox().center()
    top.shapes(c.ly.layer(*LD["comp"])).insert(kdb.Box(m.x, m.y, m.x + 2 * u, m.y + 2 * u))
    top.shapes(c.ly.layer(*LD["poly"])).insert(kdb.Box(m.x + u // 2, m.y - u, m.x + u, m.y + 3 * u))
    # a gate 100 um from the south-west corner
    die = top.bbox()
    top.shapes(c.ly.layer(*LD["comp"])).insert(kdb.Box(die.left + 70 * u, die.bottom + 70 * u, die.left + 72 * u, die.bottom + 72 * u))
    top.shapes(c.ly.layer(*LD["poly"])).insert(kdb.Box(die.left + 70 * u + u // 2, die.bottom + 69 * u, die.left + 71 * u, die.bottom + 73 * u))
    # a dummy Poly2 square 1 um from a Metal1 line
    mb = next(sh.shape().bbox().transformed(sh.trans()) for sh in top.begin_shapes_rec(c.ly.find_layer(*LD["m1"])).each()
              if sh.shape().bbox().width() > 2 * u)
    top.shapes(c.ly.layer(*LD["poly_dummy"])).insert(kdb.Box(mb.left, mb.top + u, mb.left + u, mb.top + 2 * u))
    c.reset()
    after_pad = pad_checks(c)
    after_corner = corner_checks(c)
    after_mim = mim_checks(c)
    after_fill = fill_checks(c)
    w0, w1 = before_pad["worst_over_pads"], after_pad["worst_over_pads"]
    res["comp_1um_from_opening"] = w1["PAD.17_opening_to_comp_um"] is not None and w1["PAD.17_opening_to_comp_um"] <= 1.0 and (w0["PAD.17_opening_to_comp_um"] is None or w0["PAD.17_opening_to_comp_um"] > 1.0)
    k = next(x for x in w1 if x.startswith("ring:v1_in_m1"))
    res["bare_via_in_ring"] = w1[k] == 0.0 and w0.get(k) != 0.0
    res["gate_under_mim"] = after_mim["gate_area_under_mim_um2"] > before_mim["gate_area_under_mim_um2"]
    res["gate_near_corner"] = after_corner["SW"]["gate_um"] is not None and after_corner["SW"]["gate_um"] < 110 and (before_corner["SW"]["gate_um"] is None or before_corner["SW"]["gate_um"] > 110)
    res["dummy_poly_1um_from_m1"] = after_fill["DPF.12_pairs_below_2um"] > before_fill["DPF.12_pairs_below_2um"]
    return res


def selftest_seal(path):
    """Plant faults in the seal ring in memory: two contacts 0.3 um apart, two Via2 cuts 0.3 um apart, and a Metal1
    wire that leaves the ring's marker. Each must move its measurement."""
    c = Chip(path)
    dbu = c.dbu
    before = seal_checks(c)
    die = c.top.bbox()
    u = int(1 / dbu)
    x, y = die.left + 8 * u, die.center().y                    # the middle of the west side of the ring
    co, v2, m1 = (c.ly.layer(*LD[k]) for k in ("contact", "v2", "m1"))
    for li, dy in ((co, 0), (v2, 3 * u)):
        # between the ring's own cuts there may be no room: the planted pair only has to be closer than 0.7 um
        c.top.shapes(li).insert(kdb.Box(x, y + dy, x + 220, y + dy + 220))
        c.top.shapes(li).insert(kdb.Box(x + 220 + 300, y + dy, x + 440 + 300, y + dy + 220))
    c.top.shapes(m1).insert(kdb.Box(die.left + 10 * u, y + 10 * u, die.left + 40 * u, y + 11 * u))
    c.reset()
    after = seal_checks(c)
    return {"contacts_0.3um_apart": after["GR.7_pairs_below_0.7"] > before["GR.7_pairs_below_0.7"],
            "via2_0.3um_apart": after["GR.8_v2"]["pairs_below_07"] > before["GR.8_v2"]["pairs_below_07"],
            "metal1_leaving_the_ring": after["ring_layers"]["m1"]["ring_polygons_leaving_the_marker"] > before["ring_layers"]["m1"]["ring_polygons_leaving_the_marker"]}


def main():
    if sys.argv[1] == "seal-selftest":
        r = selftest_seal(sys.argv[2])
        print("seal selftest:", r, "ALL DETECTED" if all(r.values()) else "FAILED")
        return
    path, cir, outpath = sys.argv[1:4]
    t = time.time()
    c = Chip(path)
    res = {"input": os.path.basename(path)}
    for name, fn in (("pad", pad_checks), ("corner", corner_checks), ("mim", mim_checks), ("fill", fill_checks),
                     ("seal", seal_checks), ("lu7", lu7_checks), ("marks", mark_checks)):
        res[name] = fn(c)
        print(f"== {name} ({time.time() - t:.0f} s)")
        print(json.dumps(res[name], indent=1, default=str)[:6000])
        sys.stdout.flush()
    res["res"] = res_checks(cir)
    print("== res")
    print(json.dumps(res["res"], indent=1))
    del c
    res["selftest"] = selftest(path)
    res["selftest"].update(selftest_seal(path))
    print("selftest:", res["selftest"], "ALL DETECTED" if all(res["selftest"].values()) else "FAILED")
    json.dump(res, open(outpath, "w"), indent=1, default=str)
    print("DRM_UNCODED_DONE", outpath, f"{time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
