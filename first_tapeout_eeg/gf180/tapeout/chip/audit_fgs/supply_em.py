#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): DC current density in the chip-level wiring of the analog supplies
(AVDD, AVSS), from the GDS alone. The design is only read.

The digital supplies (DVDD, DVSS) are done the same way with the digital currents (LOADS_DIG) and the supply pad
cells' resistance, their entries tied (the supply pad cells join their core-side pins inside the cell).

supply_check.py gives the resistance of that wiring and the split of the current over the three pads of each
supply (the pad cell's limit, 13.6 mA). This script looks at the wires between the pads and the blocks: the same
network (KLayout's R extractor on the shapes drawn in chip_top, SquareCounting; each pad through its cell's
1.27 ohm to the supply outside; each block's entries tied, the block drawing its current of the operating point,
supply_check.LOADS), solved for the node voltages. Then, for cross-sections x = const and y = const every STEP um:
the current through each piece of metal the line cuts (the sum of the elements that cross it there) over the
piece's width, against the tech LEF's DC limits (Metal1..4 0.67 mA/um, Metal5 1.5 mA/um); and the current of
every via cut against 0.18 mA.

The wiring inside the blocks is not in the network, so the result is given for three assumptions about it (MODES):
"all" ties every group's entries (what supply_check.pad_split does; it also ties the 123 decoupling units to one
node, which lets current pass from one unit's 0.5 um strap to another's: not real, kept only to show the effect),
"loaded" ties the pads' and the loaded blocks' entries (a block's inside is an ideal conductor) and leaves the
decoupling units and the blocks without a load as dead ends, "none" ties nothing inside the blocks and splits a
block's current equally over its entries (no conduction inside the block). The truth lies between "loaded" and
"none". Wide plates are counted by squares.

The pad cell: its eight Metal2 bars are separate over their last 216 um, and the chip wiring continues each bar
with its own 2.54 um strip. supply_check ties a pad's eight entries and puts 1.27 ohm behind them, which lets the
chip wiring alone decide the split between the bars; here each entry has its own bar (R_BAR) to the pad's node
(pads "bars"), and the tied form is printed beside it for comparison.

usage: gf180/tools/venv310/bin/python -I supply_em.py CHIP_pdknames.gds OUT.json [SCALE]
       SCALE: factor on the loads for the second set of numbers (default 33 / 27.18: the recorded ff, 85 C total)
"""
import json
import os
import sys
import time
from collections import defaultdict

import numpy as np
import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "gf180", "tapeout", "pex"))
import supply_check as SC  # noqa: E402
PC = SC.PC

LIMIT = {"m1": 0.67, "m2": 0.67, "m3": 0.67, "m4": 0.67, "m5": 1.5}      # mA/um
VIA_LIMIT = 0.18                                                           # mA per cut
STEP = 2.0


MODES = {"all": "every group's entries tied (supply_check.pad_split)",
         "loaded": "only the pads' and the loaded blocks' entries tied; the decoupling units and the blocks without a load are dead ends",
         "none": "only each pad's entries tied; a block's current split equally over its entries (no conduction inside the block)"}


# the pad cell between its bond pad and the chip wiring (pad_rc.py: 1.2706 ohm, typical): eight separate Metal2
# bars of 2.54 um from the ESD devices to the cell's core-side edge (LEF pin, y 134.37..350 um), one chip-level
# entry per bar, and the part they share (bond pad, the Metal2 over the devices)
R_BAR = (350.0 - 134.37) / 2.54 * PC.SHEET["typ"]["m2"]
R_COMMON = 1.2706 - R_BAR / 8
BAR_LIMIT = 2.54 * 0.67                                                    # mA


# the digital supplies: the macro's and the ADC-side digital part's currents (chip final spec PF-20: 6.30 mA,
# SP-05: 1.25 mA; typical, RUN), and the supply pad cells' own resistance bond pad -> core edge (pad_rc.py)
LOADS_DIG = {"DIG": 6.30e-3, "ADC": 1.25e-3}
R_PAD_DIG = {"DVDD": 0.3149, "DVSS": 0.3396}


def solve(geo, ports, sources, loads, mode="loaded", pads="bars", r_pad=None):
    """pads: "bars" each of a pad's entries through its own bar (R_BAR) to the pad's node, then R_COMMON to the
    supply outside; "tied" the pad's entries tied and one R_PAD (supply_check.pad_split)."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse.linalg import spsolve
    n, els, pn, loc, lay = PC.network(geo, [(k, p) for _, k, p in ports])
    groups = defaultdict(list)
    for i, (grp, _, _) in enumerate(ports):
        groups[grp].append(pn[i])
    tot = n + 1 + len(sources)               # node n: the supply outside; n + 1 + j: pad j's node behind its bars
    rep = list(range(tot))
    for g, vs in groups.items():
        if mode == "all" or (g in sources and pads == "tied") or (mode == "loaded" and g in loads):
            for v in vs[1:]:
                rep[v] = vs[0]
    if pads == "tied":
        ext = [(groups[g][0], n, r_pad or SC.R_PAD) for g in sources]
    else:
        ext = [(v, n + 1 + j, R_BAR) for j, g in enumerate(sources) for v in groups[g]]
        ext += [(n + 1 + j, n, R_COMMON) for j, g in enumerate(sources)]
    G = PC.conductance(tot, els + ext, rep)
    _, comp = connected_components(G != 0, directed=False)
    keep = [i for i in range(tot) if i != n and comp[i] == comp[n] and rep[i] == i]
    idx = {v: j for j, v in enumerate(keep)}
    rhs = np.zeros(len(keep))
    for g, amps in loads.items():
        vs = [v for v in groups.get(g, []) if comp[rep[v]] == comp[n]]
        for v in vs:
            rhs[idx[rep[v]]] += amps / len(vs)
    v = spsolve(G[keep][:, keep].tocsc(), rhs)
    V = np.full(n, np.nan)
    for i in range(n):
        r = rep[i]
        if r in idx:
            V[i] = v[idx[r]]
    if pads == "tied":
        pad_i = {g: float(v[idx[rep[groups[g][0]]]] / (r_pad or SC.R_PAD)) for g in sources}
        bars = {}
    else:
        pad_i = {g: float(v[idx[n + 1 + j]] / R_COMMON) for j, g in enumerate(sources)}
        bars = {g: sorted((((round(loc[e][0], 2), round(loc[e][1], 2)), round(float((V[e] - v[idx[n + 1 + j]]) / R_BAR) * 1e3, 4)) for e in groups[g]))
                for j, g in enumerate(sources)}
    return n, els, loc, lay, V, pad_i, groups, bars


def density(geo, dbu, n, els, loc, lay, V):
    X = np.array([loc[i][0] for i in range(n)])
    Y = np.array([loc[i][1] for i in range(n)])
    a = np.array([e[0] for e in els])
    b = np.array([e[1] for e in els])
    r = np.array([e[2] for e in els])
    la = np.array([lay[i] for i in range(n)])
    cur = (V[a] - V[b]) / np.where(np.abs(r) > 1e-12, r, 1e-12)
    ok = np.isfinite(cur)
    out = {"worst": {}, "top": []}
    cand = []
    for k in PC.METALS:
        m = ok & (la[a] == k) & (la[b] == k)
        if not m.any() or geo[k].is_empty():
            continue
        xa, ya, xb, yb, c = X[a][m], Y[a][m], X[b][m], Y[b][m], cur[m]
        bb = geo[k].bbox().to_dtype(dbu)
        for axis, lo, hi in (("y", bb.bottom, bb.top), ("x", bb.left, bb.right)):
            p0, p1 = (ya, yb) if axis == "y" else (xa, xb)
            q0, q1 = (xa, xb) if axis == "y" else (ya, yb)
            for c0 in np.arange(lo + 0.5137, hi, STEP):
                mm = (p0 - c0) * (p1 - c0) < 0
                if not mm.any():
                    continue
                s = c[mm] * np.sign(p1[mm] - p0[mm])
                qc = q0[mm] + (c0 - p0[mm]) / (p1[mm] - p0[mm]) * (q1[mm] - q0[mm])
                if axis == "y":
                    strip = kdb.Region(kdb.DBox(bb.left - 1, c0, bb.right + 1, c0 + 0.005).to_itype(dbu))
                    iv = sorted((p.bbox().left * dbu, p.bbox().right * dbu) for p in (geo[k] & strip).each())
                else:
                    strip = kdb.Region(kdb.DBox(c0, bb.bottom - 1, c0 + 0.005, bb.top + 1).to_itype(dbu))
                    iv = sorted((p.bbox().bottom * dbu, p.bbox().top * dbu) for p in (geo[k] & strip).each())
                if not iv:
                    continue
                mid = np.array([(u + w) / 2 for u, w in iv])
                half = np.array([(w - u) / 2 for u, w in iv])
                j = np.argmin(np.maximum(np.abs(qc[:, None] - mid[None, :]) - half[None, :], 0), axis=1)
                per = np.bincount(j, weights=s, minlength=len(iv))
                for i in np.nonzero(per)[0]:
                    w = 2 * half[i]
                    if w < 0.2:
                        continue
                    cand.append((abs(per[i]) / w * 1e3 / LIMIT[k], k, axis, round(float(c0), 2), round(float(mid[i]), 2), round(float(w), 3),
                                 round(abs(float(per[i])) * 1e3, 4)))
    cand.sort(reverse=True)
    for frac, k, axis, c0, q, w, ma in cand:
        if k not in out["worst"]:
            out["worst"][k] = dict(share_of_limit=round(frac, 4), ma=ma, width_um=w, ma_per_um=round(ma / w, 4),
                                   at_um=[q, c0] if axis == "y" else [c0, q], cut=axis + "=const")
    for frac, k, axis, c0, q, w, ma in cand:                     # Metal2 apart from the 2.54 um strips that continue the pads' bars
        if k == "m2" and abs(w - 2.54) > 0.02:
            out["worst_m2_not_bar_strip"] = dict(share_of_limit=round(frac, 4), ma=ma, width_um=w, ma_per_um=round(ma / w, 4),
                                                 at_um=[q, c0] if axis == "y" else [c0, q], cut=axis + "=const")
            break
    seen = []
    for frac, k, axis, c0, q, w, ma in cand:                     # the top places, one per 30 um neighbourhood
        pt = (q, c0) if axis == "y" else (c0, q)
        if all(abs(pt[0] - s[0]) > 30 or abs(pt[1] - s[1]) > 30 for s in seen):
            seen.append(pt)
            out["top"].append(dict(layer=k, share_of_limit=round(frac, 4), ma=ma, width_um=w, at_um=list(pt), cut=axis + "=const"))
        if len(seen) >= 12:
            break
    # vias
    mv = ok & (la[a] != la[b])
    if mv.any():
        per_cut = np.abs(V[a][mv] - V[b][mv]) / PC.SHEET["typ"]["via"] * 1e3
        i = int(np.argmax(per_cut))
        out["via"] = dict(max_ma_per_cut=round(float(per_cut[i]), 5), share_of_limit=round(float(per_cut[i]) / VIA_LIMIT, 4),
                          at_um=[round(float(X[a][mv][i]), 2), round(float(Y[a][mv][i]), 2)], layers=f"{la[a][mv][i]}-{la[b][mv][i]}",
                          cuts=round(float((PC.SHEET['typ']['via'] / r[mv]).sum())),
                          cuts_over_half_limit=int((per_cut > VIA_LIMIT / 2).sum()))
    return out


def main():
    path, outpath = sys.argv[1:3]
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 33.0 / 27.18
    t = time.time()
    ly, top, l2n, R = SC.extract(path)
    pads = SC.supply_pads()
    res = {"gds": path, "step_um": STEP, "scale": round(scale, 4), "modes": MODES, "r_bar_ohm": round(R_BAR, 4),
           "r_common_ohm": round(R_COMMON, 4), "bar_limit_ma": BAR_LIMIT, "supplies": {}}
    for s in ("AVDD", "AVSS", "DVDD", "DVSS"):
        loads = SC.LOADS.get(s, LOADS_DIG)
        x, y = pads[s][0][1]
        name = SC.top_net(l2n, R, "m5", x, y).expanded_name()
        net = next(nn for nn in l2n.netlist().circuit_by_name(top.name).each_net() if nn.expanded_name() == name)
        geo, ports = SC.net_ports(ly, top, l2n, R, net, pads[s])
        srcs = sorted({g for g, _, _ in ports if g in {p[0] for p in pads[s]}})
        res["supplies"][s] = {}
        entries = defaultdict(int)
        for g, _, _ in ports:
            entries[g] += 1
        print(f"== {s}: entries per group {dict(entries)}")
        cases = (("loaded", "bars"), ("none", "bars"), ("loaded", "tied"), ("all", "tied")) if s in SC.LOADS else (("loaded", "tied"), ("none", "tied"))
        for mode, pd in cases:
            n, els, loc, lay, V, pad_i, groups, bars = solve(geo, ports, srcs, loads, mode, pd, R_PAD_DIG.get(s))
            d = density(geo, ly.dbu, n, els, loc, lay, V)
            d["bars_ma"] = bars
            mode = f"{mode}, pads {pd}"
            d["pad_ma"] = {g: round(a * 1e3, 3) for g, a in pad_i.items()}
            d["loads_ma"] = {g: round(a * 1e3, 3) for g, a in loads.items()}
            d["entries"] = dict(entries)
            res["supplies"][s][mode] = d
            print(f"-- {s}, {mode} ({time.time() - t:.0f} s): pads {d['pad_ma']} mA (max {max(pad_i.values()) / sum(pad_i.values()):.1%} of the total)")
            for k, w in d["worst"].items():
                print(f"   worst {k}: {w['ma_per_um']} mA/um = {w['share_of_limit']:.0%} of {LIMIT[k]} ({w['ma']} mA through {w['width_um']} um at {w['at_um']}, {w['cut']});"
                      f" with the loads x {scale:.3f}: {w['share_of_limit'] * scale:.0%}")
            print("   worst m2 apart from the bar strips:", d.get("worst_m2_not_bar_strip"))
            print("   via:", d.get("via"))
            for g, b in bars.items():
                mx = max(abs(c) for _, c in b)
                print(f"   {g}: bars (x um, mA) {b}; max {mx:.3f} mA = {mx / BAR_LIMIT:.0%} of {BAR_LIMIT:.3f} mA (x {scale:.3f}: {mx / BAR_LIMIT * scale:.0%});"
                      f" equal split would be {pad_i[g] * 1e3 / 8:.3f} mA")
            for tp in d["top"][:4]:
                print("   top:", tp)
    json.dump(res, open(outpath, "w"), indent=1)
    print("SUPPLY_EM_DONE", outpath)


if __name__ == "__main__":
    main()
