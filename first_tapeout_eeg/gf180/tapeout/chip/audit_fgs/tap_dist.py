#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): how far the active areas and the MOS transistors are from a well or
substrate tap (the latch-up view). The PDK's public DRC decks hold no tap-distance rule, so the DRC result says
nothing about it. The design is only read.

  taps     from the flat chip: p-substrate taps (COMP & PPLUS outside NWELL, not under poly) and n-well taps
           (COMP & NPLUS inside NWELL, not under poly), as supply_check.py takes them
  active   n+ active in the substrate (COMP & NPLUS outside NWELL) and p+ active in a well (COMP & PPLUS inside
           NWELL, without the taps), under the gates included: the geometry itself, so that a transistor the
           extraction merged from many fingers (one position in the netlist) is measured over its whole area
  distance on a GRID um raster of the die (exact Euclidean distance transform): n+ active to the nearest p tap;
           p+ active to the nearest n tap of its own n-well (the wells are labelled on the raster and the
           distance is computed well by well; a well without a tap gives infinity)
  partner  for the active area beyond the reference: the distance to the other half of a parasitic thyristor
           (for n+ active the nearest n-well, for p+ active the nearest n+ active in the substrate)
  devices  the positions of the MOS in the netlist extracted from the same GDS, read on the same maps
  blocks   by the top-level instance whose box holds the point (the fill cells and the pad ring excluded)

The limits are those of the foundry's design manual, section 14.3.1 (core latch-up rules; "Rule", but not coded
in the public KLayout decks):
  LU.3  n+ active outside the n-wells: the largest distance of every point of its boundary to a p-substrate tap
  LU.4  p+ active inside an n-well: the largest distance of every point of its boundary to an n-well tap
  both: 50 um for the 3.3 V devices (LV) if, within 50 um, no n+ active outside the wells is nearer than 2.0 um
        to an n-well; 30 um if the nearest is 1.0 to 2.0 um; 15 um if it is below 1.0 um; 15 um for the 5 / 6 V
        devices (MV, under the Dualgate layer) in every case
The n+ active to n-well spacings below 2.0 um are taken exactly (KLayout separation check) and spread by 50 um
on the raster; the distances themselves carry the raster's error (below one GRID step, towards smaller values).
The n-wells that hold p+ active beyond its limit are also solved as resistive sheets (the n-well resistor model's
sheet resistance, RSH_NWELL ohm per square, typical; the taps at 0 V, no current through the well's edge): the
voltage at the worst point for a current spread evenly over the well, i.e. how much collected current lifts the
well by one diode drop there. A first-order figure: the well is thinner under the p+ active, and the substrate
side (n+ active far from the p taps) is a three-dimensional spreading problem that is not solved here.
Self-tests: the distance machinery on a hand-made raster (known distances, a well without a tap, a well whose
nearest tap lies in another well), and on the real data with the p taps erased in a window of the digital
macro (the count beyond the reference must rise from 0).

usage: gf180/tools/venv310/bin/python -I tap_dist.py CHIP.gds LAYOUT.cir OUT.json [MAP.npz]
MAP.npz (for the figure): the distance over its limit on a 4 um raster (the largest value in each square), for
the boundary points of the n+ and of the p+ active, and the blocks' boxes.
"""
import json
import os
import sys
import time

import numpy as np
import klayout.db as kdb
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist_same as ns  # noqa: E402

L = {"comp": (22, 0), "poly": (30, 0), "nplus": (32, 0), "pplus": (31, 0), "nwell": (21, 0), "dnwell": (12, 0), "dualgate": (55, 0)}
GRID = 0.5
REF = 20.0          # the spacing of the tap cells in the PDK's digital flow (FP_TAPCELL_DIST), used by the self-test
PADS = ("ELP", "ELN", "ATP", "VCM")
OTHER = "pad ring and chip level"
RSH_NWELL = 1000.0  # ohm per square: rsh_nwell of the PDK's n-well resistor model, typical (800 fast, 1200 slow)
VBE = 0.6           # V: one diode drop


def well_drop(mask, taps):
    """The well as a resistive sheet on its raster: ohm from an evenly spread current (1 A in total) to the
    taps (0 V), at the worst point; returns (ohm, (j, i) of that point, points)."""
    while mask.sum() > 250000:                       # coarser squares for the large wells (same ohm per square)
        h, w = (mask.shape[0] // 2) * 2, (mask.shape[1] // 2) * 2
        mask = mask[:h, :w].reshape(h // 2, 2, w // 2, 2).any(axis=(1, 3))
        taps = taps[:h, :w].reshape(h // 2, 2, w // 2, 2).any(axis=(1, 3))
        well_drop.scale *= 2
    free = mask & ~taps
    n = int(free.sum())
    idx = -np.ones(mask.shape, dtype=np.int64)
    idx[free] = np.arange(n)
    rows, cols, vals = [], [], []
    diag = np.zeros(n)
    for dj, di in ((0, 1), (1, 0)):
        a = (slice(0, mask.shape[0] - dj), slice(0, mask.shape[1] - di))
        b = (slice(dj, None), slice(di, None))
        for (p, q) in ((a, b), (b, a)):
            both = free[p] & mask[q]                 # a free point next to a well point (free or tap)
            i0 = idx[p][both]
            np.add.at(diag, i0, 1.0 / RSH_NWELL)
            j0 = idx[q][both]
            ok = j0 >= 0
            rows.append(i0[ok]); cols.append(j0[ok]); vals.append(np.full(int(ok.sum()), -1.0 / RSH_NWELL))
    rows.append(np.arange(n)); cols.append(np.arange(n)); vals.append(diag)
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsc()
    v = spsolve(A, np.full(n, 1.0 / n))
    k = int(np.argmax(v))
    jj, ii = np.nonzero(free)
    return float(v[k]), (int(jj[k]), int(ii[k])), n


well_drop.scale = 1


def selftest_sheet():
    """A strip of 100 squares with a tap at one end and an even current: the far end sits at rsh * L / 2 squares."""
    m = np.ones((1, 101), dtype=bool)
    t = np.zeros_like(m)
    t[0, 0] = True
    well_drop.scale = 1
    r, at, n = well_drop(m, t)
    return bool(abs(r - RSH_NWELL * (100 + 1) / 2) / (RSH_NWELL * 50) < 1e-6 and at == (0, 100))


def raster(region, dbu, shape, x0, y0):
    a = np.zeros(shape, dtype=bool)
    g = GRID / dbu
    for p in region.decompose_trapezoids_to_region().each():
        b = p.bbox()
        i0, i1 = int(np.floor((b.left - x0) / g)), int(np.ceil((b.right - x0) / g))
        j0, j1 = int(np.floor((b.bottom - y0) / g)), int(np.ceil((b.top - y0) / g))
        a[max(j0, 0):max(j1, j0 + 1), max(i0, 0):max(i1, i0 + 1)] = True
    return a


def same_well_distance(lab, rn):
    """For every raster point inside a well: the distance to the nearest n tap of that well (inf without one)."""
    out = np.full(lab.shape, np.inf, dtype=np.float32)
    for w, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        m = lab[sl] == w
        t = rn[sl] & m
        if not t.any():
            continue
        d = ndimage.distance_transform_edt(~t, sampling=GRID)
        out[sl][m] = d[m]
    return out


def selftest_synthetic():
    rw = np.zeros((60, 200), dtype=bool)
    rn = np.zeros_like(rw)
    rw[10:20, 10:60] = True          # well A, tap at its left end
    rn[15, 12] = True
    rw[10:20, 62:110] = True         # well B, no tap: 1 um from A's right edge
    rw[30:40, 10:110] = True         # well C: its own tap far right, A's tap is nearer to its left end
    rn[35, 105] = True
    lab, n = ndimage.label(rw)
    d = same_well_distance(lab, rn)
    ok = [n == 3,
          abs(d[15, 52] - 40 * GRID) < 1e-6,                       # 40 points to the right of A's tap
          abs(d[18, 16] - np.hypot(3, 4) * GRID) < 1e-6,
          bool(np.isinf(d[15, 70])),                               # B has no tap of its own
          abs(d[35, 12] - 93 * GRID) < 1e-6,                       # C: its own tap, not A's (which is 20 points away)
          bool(np.isinf(d[5, 5]))]                                 # outside every well
    dp = ndimage.distance_transform_edt(~rn, sampling=GRID)
    ok.append(abs(dp[35, 12] - 20 * GRID) < 1e-6)                  # the plain transform does take A's tap
    return [bool(v) for v in ok]


def main():
    gds, cir, outpath = sys.argv[1:4]
    t = time.time()
    st = selftest_synthetic() + [selftest_sheet()]
    print("self-test on a hand-made raster (distances, wells, sheet resistance):", st)
    assert all(st)
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.cell("chip_top")
    dbu = ly.dbu
    die = top.bbox()
    R = {k: (kdb.Region(top.begin_shapes_rec(ly.find_layer(*ld))).merged() if ly.find_layer(*ld) is not None else kdb.Region()) for k, ld in L.items()}
    nwell = R["nwell"]
    diff = R["comp"] - R["poly"]
    ptap = (diff & R["pplus"]) - nwell
    ntap = (diff & R["nplus"]) & nwell
    nact = (R["comp"] & R["nplus"]) - nwell
    pact = (R["comp"] & R["pplus"]) & nwell
    um2 = dbu * dbu
    print(f"regions ({time.time() - t:.0f} s): p taps {ptap.count()} polygons {ptap.area() * um2:.0f} um2, n taps {ntap.count()} polygons {ntap.area() * um2:.0f} um2, "
          f"n-wells {nwell.count()}, deep n-well {R['dnwell'].area() * um2:.0f} um2, n+ active {nact.area() * um2:.0f} um2, p+ active {pact.area() * um2:.0f} um2")
    shape = (int(np.ceil(die.height() * dbu / GRID)) + 1, int(np.ceil(die.width() * dbu / GRID)) + 1)
    rp, rn, rw, ra, rb = (raster(r, dbu, shape, die.left, die.bottom) for r in (ptap, ntap, nwell, nact, pact))
    rdg = raster(R["dualgate"], dbu, shape, die.left, die.bottom)
    # the limit of LU.3 / LU.4 at every point
    lim = np.full(shape, 50.0, dtype=np.float32)
    ysum = {}
    for d_um, value in ((2.0, 30.0), (1.0, 15.0)):
        ep = nact.separation_check(nwell, int(d_um / dbu), False, kdb.Region.Projection)
        ysum[f"n+ active to n-well spacings below {d_um} um"] = ep.count()
        if ep.count():
            near = raster(ep.polygons(), dbu, shape, die.left, die.bottom)
            lim[ndimage.distance_transform_edt(~near, sampling=GRID) <= 50.0] = value
    lim[rdg] = 15.0
    print("limit map:", ysum, "| share of the die at 50 / 30 / 15 um:", [round(float((lim == v).mean()), 3) for v in (50.0, 30.0, 15.0)])
    dp = ndimage.distance_transform_edt(~rp, sampling=GRID).astype(np.float32)
    lab, nlab = ndimage.label(rw)
    dn = same_well_distance(lab, rn)
    dwell = ndimage.distance_transform_edt(~rw, sampling=GRID).astype(np.float32)      # to the nearest n-well
    dnact = ndimage.distance_transform_edt(~ra, sampling=GRID).astype(np.float32)      # to the nearest n+ active
    print(f"raster {shape} at {GRID} um, {nlab} well labels (polygons {nwell.count()}), distance maps ({time.time() - t:.0f} s)")
    # blocks
    names = [OTHER]
    bid = np.zeros(shape, dtype=np.uint8)
    g = GRID / dbu
    for inst in top.each_inst():
        nm = inst.cell.name
        if nm == "padring" or nm.endswith("_FILL"):
            continue
        if nm not in names:
            names.append(nm)
        b = inst.bbox()
        bid[int((b.bottom - die.bottom) / g):int((b.top - die.bottom) / g) + 1, int((b.left - die.left) / g):int((b.right - die.left) / g) + 1] = names.index(nm)

    def cell_at(j, i):
        x, y = die.left + i * g, die.bottom + j * g
        it = top.begin_shapes_rec_overlapping(ly.find_layer(*L["comp"]), kdb.Box(int(x - 800), int(y - 800), int(x + 800), int(y + 800)))
        return "/".join(ly.cell(e.inst().cell_index).name for e in it.path())[:120] if not it.at_end() else None

    res = {"grid_um": GRID, "reference_um": REF, "selftest_synthetic": st, "limit_map": ysum,
           "taps": dict(p_polygons=ptap.count(), n_polygons=ntap.count(), nwells=nwell.count()), "active": {}, "far_regions": {}, "devices": {}, "pad_connected": {}}
    res["taps"]["wells_without_tap"] = int(sum(1 for w, sl in enumerate(ndimage.find_objects(lab), 1) if not (rn[sl] & (lab[sl] == w)).any()))
    print("n-wells without an n tap:", res["taps"]["wells_without_tap"])
    # the active area, block by block
    for typ, act, d, partner, pname in (("n", ra & ~rw, dp, dwell, "nearest n-well"), ("p", rb & rw & ~rn, dn, dnact, "nearest n+ active in the substrate")):
        for k, nm in enumerate(names):
            m = act & (bid == k)
            if not m.any():
                continue
            v = d[m]
            fin = v[np.isfinite(v)]
            far = m & (d > lim)
            edge = m & ~ndimage.binary_erosion(act)                 # the boundary of the active area, as the rule measures
            e = dict(area_um2=round(float(m.sum()) * GRID * GRID, 1), median_um=round(float(np.median(fin)), 2), p99_um=round(float(np.percentile(fin, 99)), 2),
                     max_um=round(float(fin.max()), 2), share_of_area_beyond_limit=round(float(far.sum()) / float(m.sum()), 5),
                     no_tap_in_well_um2=round(float((~np.isfinite(v)).sum()) * GRID * GRID, 1), by_limit={})
            for value, cls in ((50.0, "LV, 50 um"), (30.0, "LV, 30 um"), (15.0, "15 um (MV, or LV near an n-well)")):
                mm = edge & (lim == value)
                if mm.any():
                    dv = d[mm]
                    e["by_limit"][cls] = dict(boundary_points=int(mm.sum()), max_um=round(float(dv[np.isfinite(dv)].max()), 2), share_beyond=round(float((dv > value).mean()), 5),
                                              mv=round(float(rdg[mm].mean()), 3))
            res["active"].setdefault(nm, {})[typ] = e
            print(f"  {nm:26s} {typ}+ active {e['area_um2']:10.1f} um2: median {e['median_um']:6.2f}, 99 % {e['p99_um']:6.2f}, max {e['max_um']:6.2f} um; "
                  f"area beyond its limit: {100 * e['share_of_area_beyond_limit']:.3f} %; in a well without a tap: {e['no_tap_in_well_um2']} um2")
            for cls, b in e["by_limit"].items():
                print(f"      boundary under the limit {cls}: {b['boundary_points']} points, max {b['max_um']} um, beyond the limit {100 * b['share_beyond']:.2f} % (MV share {b['mv']})")
            # the regions beyond the reference, one by one
            fl, nf = ndimage.label(far)
            regs = []
            for w, sl in enumerate(ndimage.find_objects(fl), 1):
                mm = (fl[sl] == w) & edge[sl]
                if not mm.any():
                    continue
                dd = np.where(mm & np.isfinite(d[sl]), d[sl], -1)
                j, i = np.unravel_index(int(np.argmax(dd)), dd.shape)
                regs.append(dict(max_um=round(float(dd[j, i]), 2), at_um=[round(die.left * dbu + (i + sl[1].start) * GRID, 1), round(die.bottom * dbu + (j + sl[0].start) * GRID, 1)],
                                 area_um2=round(float(mm.sum()) * GRID * GRID, 1), partner_min_um=round(float(partner[sl][mm].min()), 2), j=int(j + sl[0].start), i=int(i + sl[1].start)))
            regs.sort(key=lambda r: -r["max_um"])
            bycell = {}
            for n_, r in enumerate(regs):
                j, i = r.pop("j"), r.pop("i")
                if n_ >= 60:
                    continue
                c = bycell.setdefault(cell_at(j, i), dict(regions=0, area_um2=0.0, max_um=0.0, partner_min_um=1e9, at_um=r["at_um"]))
                c["regions"] += 1
                c["area_um2"] = round(c["area_um2"] + r["area_um2"], 1)
                c["max_um"] = max(c["max_um"], r["max_um"])
                c["partner_min_um"] = min(c["partner_min_um"], r["partner_min_um"])
            if regs:
                res["far_regions"].setdefault(nm, {})[typ] = dict(regions=len(regs), partner=pname, by_cell=bycell)
                for c, v2 in sorted(bycell.items(), key=lambda kv: -kv[1]["max_um"]):
                    print(f"      beyond its limit: {c}: {v2['regions']} regions, {v2['area_um2']} um2, up to {v2['max_um']} um; {pname} {v2['partner_min_um']} um away; at {v2['at_um']}")
    # the n-wells that hold p+ active beyond its limit, as resistive sheets (and two wells within the limit, to compare)
    edge_p = (rb & rw & ~rn) & ~ndimage.binary_erosion(rb & rw & ~rn)
    over = np.unique(lab[edge_p & (dn > lim)])
    objs = ndimage.find_objects(lab)
    ref = []
    for nm_ in ("eeg_digital_top", OTHER):
        ww, cnt = np.unique(lab[(bid == names.index(nm_)) & rb & rw], return_counts=True)
        ww, cnt = ww[ww > 0], cnt[ww > 0]
        if len(ww):
            ref.append(int(ww[np.argmax(cnt)]))
    res["wells"] = []
    for w in [int(x) for x in over if x > 0] + ref:
        sl = objs[w - 1]
        m = lab[sl] == w
        well_drop.scale = 1
        r, (j, i), n = well_drop(m, rn[sl] & m)
        sc = well_drop.scale
        j, i = j * sc + sl[0].start, i * sc + sl[1].start
        pa = float((rb[sl] & m).sum()) * GRID * GRID
        e = dict(block=names[bid[j, i]], cell=cell_at(j, i), well_um2=round(float(m.sum()) * GRID * GRID, 0), p_active_um2=round(pa, 0), within_limit=w in ref and w not in over,
                 worst_point_um=[round(die.left * dbu + i * GRID, 1), round(die.bottom * dbu + j * GRID, 1)], p_tap_distance_max_um=round(float(dn[sl][m & rb[sl]].max()), 1),
                 ohm_evenly_spread=round(r, 1), ma_for_one_diode_drop=round(1e3 * VBE / r, 2), squares_um=GRID * sc)
        res["wells"].append(e)
        print(f"  n-well at {e['worst_point_um']} ({e['block']}, {e['cell']}): {e['well_um2']:.0f} um2, p+ active {e['p_active_um2']:.0f} um2, farthest p+ {e['p_tap_distance_max_um']} um from an n tap; "
              f"{e['ohm_evenly_spread']} ohm for an evenly spread current -> {e['ma_for_one_diode_drop']} mA lifts the worst point by {VBE} V" + ("  [within the limit, for comparison]" if e["within_limit"] else ""))
    if len(sys.argv) > 4:
        f = 8
        h, w = (shape[0] // f) * f, (shape[1] // f) * f

        def pool(act, d):
            r = np.where(act, np.minimum(d, 999.0) / lim, 0.0).astype(np.float32)[:h, :w]
            return r.reshape(h // f, f, w // f, f).max(axis=(1, 3))
        boxes = [(inst.cell.name, inst.bbox().left * dbu, inst.bbox().bottom * dbu, inst.bbox().right * dbu, inst.bbox().top * dbu)
                 for inst in top.each_inst() if inst.cell.name != "padring" and not inst.cell.name.endswith("_FILL") and inst.cell.name != "chip_decap"]
        an, ap = ra & ~rw, rb & rw & ~rn                 # the boundary points only, as the rule measures
        np.savez_compressed(sys.argv[4], n=pool(an & ~ndimage.binary_erosion(an), dp), p=pool(ap & ~ndimage.binary_erosion(ap), dn), step_um=GRID * f, die_um=np.array([die.width() * dbu, die.height() * dbu]),
                            box_names=np.array([b[0] for b in boxes]), boxes=np.array([b[1:] for b in boxes]))
    # the devices of the netlist on the same maps
    pins, devs = ns.read(cir)
    pin_net = {nm: net for nm, net in pins}
    padnets = {pin_net[p]: p for p in PADS if p in pin_net}
    rows = []
    for key, (kind, model, nets, par) in devs.items():
        if kind != "M":
            continue
        x, y = float(key[1]), float(key[2])
        j = min(max(int(round((y - die.bottom * dbu) / GRID)), 0), shape[0] - 1)
        i = min(max(int(round((x - die.left * dbu) / GRID)), 0), shape[1] - 1)
        typ = "n" if model.startswith("nfet") else "p"
        d = float(dp[j, i]) if typ == "n" else float(dn[j, i])
        pad = next((padnets[n] for n in (nets[0], nets[2]) if n in padnets), None)
        rows.append((names[bid[j, i]], typ, model, d, x, y, pad))
    for nm in names + ["whole chip"]:
        for typ in "np":
            rs = [r for r in rows if r[1] == typ and (nm == "whole chip" or r[0] == nm)]
            if not rs:
                continue
            d = np.array([r[3] for r in rs])
            fin = d[np.isfinite(d)]
            w = max(rs, key=lambda r: r[3] if np.isfinite(r[3]) else -1)
            res["devices"].setdefault(nm, {})[typ] = dict(devices=len(rs), median_um=round(float(np.median(fin)), 2), p99_um=round(float(np.percentile(fin, 99)), 2), max_um=round(float(fin.max()), 2),
                                                          beyond_reference=int((d > REF).sum()), no_tap_in_well=int((~np.isfinite(d)).sum()), worst=dict(model=w[2], at=[w[4], w[5]]))
            e = res["devices"][nm][typ]
            print(f"  devices {nm:26s} {typ}MOS {e['devices']:6d}: median {e['median_um']:6.2f}, 99 % {e['p99_um']:6.2f}, max {e['max_um']:6.2f} um; beyond {REF:.0f} um: {e['beyond_reference']}; "
                  f"no tap in its well: {e['no_tap_in_well']}")
    for p in PADS:
        rs = [r for r in rows if r[6] == p]
        if rs:
            res["pad_connected"][p] = dict(devices=len(rs), n_max_um=round(max([r[3] for r in rs if r[1] == "n"], default=0), 2),
                                           p_max_um=round(max([r[3] for r in rs if r[1] == "p"], default=0), 2), block=sorted({r[0] for r in rs}))
            print("  devices with a drain or source on the pad", p, res["pad_connected"][p])
    # self-test on the real data: erase the p taps around the middle of the digital macro
    k = names.index("eeg_digital_top")
    jj, ii = np.nonzero(bid == k)
    jc, ic = int(jj.mean()), int(ii.mean())
    h, wwin = int(40 / GRID), int(150 / GRID)
    sl = (slice(jc - wwin, jc + wwin), slice(ic - wwin, ic + wwin))
    sub = rp[sl].copy()
    act = (ra & ~rw)[sl] & (bid[sl] == k)
    before = int((act & (ndimage.distance_transform_edt(~sub, sampling=GRID) > REF)).sum())
    sub[wwin - h:wwin + h, wwin - h:wwin + h] = False
    after = int((act & (ndimage.distance_transform_edt(~sub, sampling=GRID) > REF)).sum())
    res["selftest_erased_taps"] = dict(window_um=2 * h * GRID, points_beyond_reference_before=before, after=after, detected=bool(before == 0 and after > 0))
    print("self-test, p taps erased in an 80 um window of the digital macro: points beyond the reference", before, "->", after, "| detected:", res["selftest_erased_taps"]["detected"])
    json.dump(res, open(outpath, "w"), indent=1)
    print(f"TAP_DIST_DONE {outpath} ({time.time() - t:.0f} s)")


if __name__ == "__main__":
    main()
