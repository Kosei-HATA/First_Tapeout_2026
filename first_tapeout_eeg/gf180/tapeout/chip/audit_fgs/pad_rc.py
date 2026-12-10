#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): what the replaced bond pad does electrically. Nothing in
the design is changed; the two GDS files are only read.

For each of the four pad cells, in the PDK form (r15) and in the FGS form:

  1. Resistance of the pad net (Metal1..5, Via1..4 of the flattened cell, traced from the Metal5
     plate under the opening) from the bond to the far side. The bond is the Metal5 under a
     30 x 30 um footprint in the middle of the 60 x 60 um opening (and, as the other extreme, the
     whole opening). The far side is (a) the pad net's shapes at the core edge of the cell (the top
     1 um, tied: what the chip wiring meets) and (b) the pad net's Metal1 (tied: the terminals of
     the ESD devices and drivers). KLayout's R extractor (pex_rin.network): Metal5 meshed
     (Tesselation; a plate fed from a footprint), Metal1..4 by SquareCounting (lines and bars).
  2. For the analog pad (the cell of the AVDD / AVSS supply pads): the current through every
     cross-section y = const of each metal piece, per um of its width, for 1 A into the bond
     (inside the bond pad cell, y < 65.325 um, and beyond it, separately);
     and the current of every via cut. Compared with the tech LEF's DC limits (Metal1..4
     0.67 mA/um, Metal5 1.5 mA/um, vias 0.18 per cut). The 8 Metal2 bars of the cell
     (8 x 2.54 um) are the cell's known bottleneck: their shares are listed too.
     The SquareCounting elements are local (between neighbouring via groups of one line), so a
     cross-section's current is the sum of the elements that cross it; Metal5's meshed network
     is reduced by the extractor to its via nodes, so for Metal5 only the sum over the whole
     cross-section is meaningful. Check: the layers' sums add up to the injected current to within the
     placement of the merged via groups' nodes (printed: 0.91 .. 1.05 A for 1 A).
  3. Capacitance of the bond pad cell alone to the substrate (Magic's extraction, the PDK's
     gf180mcuD tech; flat copy of the cell), PDK form against FGS form.

usage: gf180/tools/venv310/bin/python -I gf180/tapeout/chip/audit_fgs/pad_rc.py R15.gds FGS.gds OUT [--no-magic]
"""
import json
import os
import re
import sys
import time

import numpy as np
import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "gf180", "tapeout", "pex"))
sys.path.insert(0, HERE)
import pex_rin as pr  # noqa: E402
import pad_equiv as pe  # noqa: E402  (flat_copy, regions, CELLS, STACK)

OPENING = (7.5, 2.0, 67.5, 62.0)          # um in the pad cell (the LEF's Metal5 pin)
FOOT = 30.0                               # um: side of the bond footprint
LIMIT = {"m1": 0.67, "m2": 0.67, "m3": 0.67, "m4": 0.67, "m5": 1.5}   # mA/um (tech LEF, DC)
VIA_LIMIT = 0.18                          # the tech LEF's value for the cut layers
R_CUT = {"typ": 4.5, "high": 15.0}        # ohm per cut (pex_rin.SHEET)
BONDPAD = ("Bondpad_5LM", "T62_Bondpad_5LM_CUP3")
BP_TOP = 65.325                           # um: the bond pad cell ends here (its Metal3, Metal4 and Metal5 too)
METALS = ("m1", "m2", "m3", "m4", "m5")


def box(dbu, x0, y0, x1, y1):
    return kdb.Region(kdb.Box(round(x0 / dbu), round(y0 / dbu), round(x1 / dbu), round(y1 / dbu)))


def pad_net(R, dbu):
    """The pad net of a flat pad cell: {layer: Region}, traced from the Metal5 under the opening."""
    x0, y0, x1, y1 = OPENING
    net = {k: kdb.Region() for k in R}
    net["m5"] = R["m5"].interacting(box(dbu, (x0 + x1) / 2 - 1, (y0 + y1) / 2 - 1, (x0 + x1) / 2 + 1, (y0 + y1) / 2 + 1))
    changed = True
    while changed:
        changed = False
        for v, lo, hi in pe.STACK:
            for a, b in ((lo, hi), (hi, lo)):
                cut = R[v].interacting(net[a])
                add = R[b].interacting(cut) - net[b]
                if not add.is_empty():
                    net[b] = R[b].interacting((net[b] + add).merged())
                    changed = True
            net[v] = R[v].interacting(net[lo]).interacting(net[hi])
    return net


def build(net, dbu, corner, foot, far):
    """Network with the bond port (index 0) and the far ports; returns (n, els, bond node, far nodes, loc)."""
    x0, y0, x1, y1 = OPENING
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    h = foot / 2
    bond = [p for p in (net["m5"] & box(dbu, cx - h, cy - h, cx + h, cy + h)).each()]
    assert len(bond) == 1
    ports = [("m5", bond[0])] + far
    geo = {k: kdb.Region() for k in list(pr.COND) + list(pr.VIAS)}
    for k in net:
        geo[k] = net[k]
    n, els, pn, loc = pr.network(geo, ports, corner, tess=("m5",))
    return n, els, pn[0], [pn[i] for i in range(1, len(ports))], loc


def far_ports(net, dbu, ytop):
    edge = [(k, p) for k in METALS for p in (net[k] & box(dbu, -1, ytop - 1.0, 80, ytop)).each()]
    dev = [("m1", p) for p in net["m1"].each()]
    return edge, dev


def resistance(net, dbu, ytop):
    edge, dev = far_ports(net, dbu, ytop)
    out = {"edge_ports": len(edge), "device_ports": len(dev)}
    for name, far in (("edge", edge), ("dev", dev)):
        if not far:
            continue
        for corner in ("typ", "high"):
            for foot, tag in ((FOOT, "foot"), (OPENING[2] - OPENING[0], "opening")):
                n, els, b, fn, _ = build(net, dbu, corner, foot, far)
                p, _ = pr.solve(n, els, {b: 1.0, fn[0]: -1.0}, ties=[fn])
                out[f"r_{name}_{tag}_{corner}_ohm"] = round(p, 5)
    return out


def sections(net, dbu, ytop, corner="typ"):
    """Current per um of width through the cross-sections y = const (1 A from the bond footprint to
    the core edge), the via currents and the shares of the 8 Metal2 bars."""
    edge, _ = far_ports(net, dbu, ytop)
    n, els, b, fn, loc = build(net, dbu, corner, FOOT, edge)
    _, V = pr.solve(n, els, {b: 1.0, fn[0]: -1.0}, ties=[fn])
    X = np.array([loc[i][0] for i in range(n)])
    Y = np.array([loc[i][1] for i in range(n)])
    lay = {}
    for k in METALS:
        e = [(a, c, r) for a, c, r, key in els if key == k]
        if e:
            a = np.array([x[0] for x in e])
            c = np.array([x[1] for x in e])
            r = np.array([x[2] for x in e])
            lay[k] = (a, c, (V[a] - V[c]) / np.where(np.abs(r) > 1e-12, r, 1e-12))
    ys = np.arange(0.5137, ytop - 0.5, 0.5)
    prof = {k: [] for k in lay}
    worst = {z: {k: dict(a_per_um_per_a=0.0) for k in lay} for z in ("bondpad", "beyond")}
    check = []
    for y0 in ys:
        tot = 0.0
        for k, (a, c, cur) in lay.items():
            ya, yc = Y[a], Y[c]
            m = (ya - y0) * (yc - y0) < 0
            if not m.any():
                prof[k].append(0.0)
                continue
            s = cur[m] * np.sign(yc[m] - ya[m])
            xc = X[a][m] + (y0 - ya[m]) / (yc[m] - ya[m]) * (X[c][m] - X[a][m])
            total = float(s.sum())
            tot += total
            prof[k].append(total)
            iv = sorted((p.bbox().left * dbu, p.bbox().right * dbu) for p in (net[k] & box(dbu, -1, y0, 80, y0 + 0.005)).each())
            if not iv:
                continue
            if k == "m5":                                   # reduced network: the whole cross-section only
                w = sum(x1 - x0 for x0, x1 in iv)
                cand = [(abs(total) / w, w, (iv[0][0] + iv[-1][1]) / 2)]
            else:
                mid = np.array([(x0 + x1) / 2 for x0, x1 in iv])
                half = np.array([(x1 - x0) / 2 for x0, x1 in iv])
                j = np.argmin(np.maximum(np.abs(xc[:, None] - mid[None, :]) - half[None, :], 0), axis=1)
                per = np.bincount(j, weights=s, minlength=len(iv))
                cand = [(abs(per[i]) / (2 * half[i]), 2 * half[i], mid[i]) for i in range(len(iv)) if 2 * half[i] >= 0.5]
            z = "bondpad" if y0 < BP_TOP else "beyond"
            for d, w, x in cand:
                if d > worst[z][k]["a_per_um_per_a"]:
                    worst[z][k] = dict(a_per_um_per_a=round(d, 5), width_um=round(w, 3), x_um=round(x, 2), y_um=round(float(y0), 2))
        check.append(tot)
    check = np.array(check)
    between = (ys > OPENING[3] - (OPENING[3] - OPENING[1] - FOOT) / 2 + 0.5) & (ys < ytop - 1.5)
    # the 8 Metal2 bars: currents through y = 250
    a, c, cur = lay["m2"]
    y0 = 250.0137
    m = (Y[a] - y0) * (Y[c] - y0) < 0
    iv = sorted((p.bbox().left * dbu, p.bbox().right * dbu) for p in (net["m2"] & box(dbu, -1, y0, 80, y0 + 0.005)).each())
    mid = np.array([(x0 + x1) / 2 for x0, x1 in iv])
    xc = X[a][m] + (y0 - Y[a][m]) / (Y[c][m] - Y[a][m]) * (X[c][m] - X[a][m])
    j = np.argmin(np.abs(xc[:, None] - mid[None, :]), axis=1)
    bars = np.bincount(j, weights=cur[m] * np.sign(Y[c][m] - Y[a][m]), minlength=len(iv))
    # vias: current per cut (an element may hold several merged cuts: R_el = R_cut / cuts)
    vias = {}
    for key in ("m1-m2", "m2-m3", "m3-m4", "m4-m5"):
        e = [(a_, c_, r) for a_, c_, r, k in els if k == key]
        if not e:
            continue
        a_ = np.array([x[0] for x in e])
        c_ = np.array([x[1] for x in e])
        r = np.array([x[2] for x in e])
        per_cut = np.abs(V[a_] - V[c_]) / R_CUT[corner]
        i = int(np.argmax(per_cut))
        cuts = R_CUT[corner] / r
        tot = float(np.abs((V[a_] - V[c_]) / r).sum())
        vias[key] = dict(elements=len(e), cuts=round(float(cuts.sum())), max_a_per_cut_per_a=round(float(per_cut[i]), 6),
                         at_um=[round(float(X[a_[i]]), 2), round(float(Y[a_[i]]), 2)], sum_abs_a=round(tot, 4),
                         cuts_over_half_max=int((per_cut > per_cut[i] / 2).sum()))
    return dict(sum_check_min=round(float(check[between].min()), 5), sum_check_max=round(float(check[between].max()), 5),
                worst=worst, vias=vias,
                bars=dict(widths_um=[round(x1 - x0, 3) for x0, x1 in iv], share=[round(float(v), 5) for v in bars]),
                profile=dict(y_um=[round(float(v), 4) for v in ys], **{k: [round(v, 6) for v in prof[k]] for k in prof}))


def magic_cap(gds, cellname, tag, outdir):
    """Capacitance (fF) of the flat bond pad cell's one net to the substrate, with Magic."""
    import gf180lay as g
    ly = kdb.Layout()
    ly.read(gds)
    fl, c = pe.flat_copy(ly, cellname)
    c.name = f"bp_{tag}"
    path = os.path.join(outdir, f"bp_{tag}.gds")
    fl.write(path)
    tcl = os.path.join(outdir, f"bp_{tag}.tcl")
    open(tcl, "w").write(f"gds read {path}\nload bp_{tag}\nselect top cell\nextract do all\nextract all\n"
                         f"ext2spice lvs\next2spice cthresh 0\next2spice rthresh infinite\next2spice -o {outdir}/bp_{tag}.spice\nquit -noprompt\n")
    rc = os.path.join(g.PDK, "libs.tech", "magic", "gf180mcuD.magicrc")
    g._nix(f"cd {outdir} && env PDK_ROOT={os.path.dirname(g.PDK)} PDK=gf180mcuD magic -dnull -noconsole -rcfile {rc} {tcl}",
           os.path.join(outdir, f"bp_{tag}_magic.log"))
    ext = open(os.path.join(outdir, f"bp_{tag}.ext")).read()
    scale = re.search(r"^scale (\S+) (\S+) (\S+)", ext, re.M)
    nodes = re.findall(r'^(?:node|substrate) "([^"]+)" (\S+) (\S+)', ext, re.M)
    cs = float(scale.group(2))
    return dict(nodes=[(nm, round(float(cv) * cs * 1e-3, 3)) for nm, _, cv in nodes if float(cv) != 0.0],
                scale=scale.group(0))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    r15, fgs, outdir = args[:3]
    os.makedirs(outdir, exist_ok=True)
    out = {"footprint_um": FOOT, "opening_um": OPENING, "limits_ma_per_um": LIMIT, "via_limit": VIA_LIMIT, "cells": {}}
    lys = {}
    for tag, path in (("r15", r15), ("fgs", fgs)):
        lys[tag] = kdb.Layout()
        lys[tag].read(path)
    for names in pe.CELLS:
        short = names[0].split("__")[-1]
        out["cells"][short] = {}
        for tag, name in zip(("r15", "fgs"), names):
            t = time.time()
            fl, c = pe.flat_copy(lys[tag], name)
            R = pe.regions(fl, c)
            dbu = fl.dbu
            ytop = c.dbbox().top
            net = pad_net(R, dbu)
            d = dict(cell=name, net_area_um2={k: round(net[k].area() * dbu * dbu, 1) for k in METALS},
                     via_cuts={k: net[k].count() for k in ("v1", "v2", "v3", "v4")})
            d.update(resistance(net, dbu, ytop))
            if short == "asig_5p0":
                d["sections"] = sections(net, dbu, ytop)
            out["cells"][short][tag] = d
            print(f"{short} {tag}: " + ", ".join(f"{k} {v}" for k, v in d.items() if k.startswith("r_") or k.endswith("_ports")), f"({time.time() - t:.0f} s)", flush=True)
            if "sections" in d:
                s = d["sections"]
                print(f"   sum over the layers through the cross-sections: {s['sum_check_min']} .. {s['sum_check_max']} A (1 A injected)")
                for z in s["worst"]:
                    print(f"   worst cross-section per layer, {z} (A/um for 1 A):", s["worst"][z])
                print("   vias:", s["vias"])
                print("   Metal2 bars:", s["bars"])
    if "--no-magic" not in sys.argv:
        sys.path.insert(0, os.path.join(REPO, "gf180", "tapeout", "layout"))
        out["bondpad_cap"] = {}
        for tag, path, name in (("r15", r15, BONDPAD[0]), ("fgs", fgs, BONDPAD[1])):
            out["bondpad_cap"][tag] = magic_cap(os.path.abspath(path), name, tag, os.path.abspath(outdir))
            print("bond pad capacitance to substrate (Magic),", tag, out["bondpad_cap"][tag], flush=True)
    json.dump(out, open(os.path.join(outdir, "pad_rc.json"), "w"), indent=1)
    print("wrote", os.path.join(outdir, "pad_rc.json"))


if __name__ == "__main__":
    main()
