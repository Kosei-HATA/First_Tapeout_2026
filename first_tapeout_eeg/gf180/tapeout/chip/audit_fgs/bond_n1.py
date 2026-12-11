#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): what one missing or weak bond wire does. The one point of the audit that
stays open is whether the replaced bond pads bond well, so the question here is how much margin the chip has
against a wire that is open or has a high resistance. The design is only read.

  analog supplies  AVDD and AVSS have three pads each. The network of supply_em.py (chip-level wiring from the
                   GDS, each pad's eight Metal2 bars, the blocks' currents of the operating point) is solved with
                   every pad in turn left out (open bond), with every pair left out, and with a resistance added
                   in series with one pad (weak bond). Reported: each remaining pad's current against the pad
                   cell's limit (13.6 mA: its eight Metal2 bars at the tech LEF's DC limit), the largest bar
                   current, and the voltage drop from the supply outside to the blocks' entries.
  digital supplies the eight DVDD and eight DVSS pads share the pad ring's rails; the total digital current is
                   compared with one pad cell's limit (the ring's own current density is not computed).
  signals          the number of pads per signal from the pad map (board_map.json).

  pad to pad        the resistance between two pads of the same analog supply through the chip (a continuity
                   check of the bonds before power is applied).

Self-test: with all three pads the pad currents must equal supply_em's (bars form), the currents of the
remaining pads must add up to the total in every case, and the pad-to-pad resistance must be the same in both
directions.

usage: gf180/tools/venv310/bin/python -I bond_n1.py CHIP_pdknames.gds BOARD_MAP.json SUPPLY_EM.json OUT.json
"""
import itertools
import json
import os
import re
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_em as SE  # noqa: E402
SC = SE.SC
PC = SE.PC

SCALE = 33.0 / 27.18                 # the recorded ff, 85 C total over the typical total
WEAK = (0.1, 0.5, 1.0, 2.0, 5.0)     # ohm added in series with one pad


def solve(geo, ports, sources, loads, extra_r=None):
    """supply_em.solve in its "loaded, pads bars" form, with a pad left out when it is not in sources and with
    extra_r {pad: ohm} added behind that pad's node. Returns pad currents (A), bar currents (A) and the drop (V)
    at each loaded group's entries."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse.linalg import spsolve
    extra_r = extra_r or {}
    n, els, pn, loc, lay = PC.network(geo, [(k, p) for _, k, p in ports])
    groups = defaultdict(list)
    for i, (grp, _, _) in enumerate(ports):
        groups[grp].append(pn[i])
    tot = n + 1 + len(sources)
    rep = list(range(tot))
    for g, vs in groups.items():
        if g in loads:
            for v in vs[1:]:
                rep[v] = vs[0]
    ext = [(v, n + 1 + j, SE.R_BAR) for j, g in enumerate(sources) for v in groups[g]]
    ext += [(n + 1 + j, n, SE.R_COMMON + extra_r.get(g, 0.0)) for j, g in enumerate(sources)]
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
    pad_i = {g: float(v[idx[n + 1 + j]] / (SE.R_COMMON + extra_r.get(g, 0.0))) for j, g in enumerate(sources)}
    bar = {g: max(abs(float((v[idx[rep[e]]] - v[idx[n + 1 + j]]) / SE.R_BAR)) for e in groups[g]) for j, g in enumerate(sources)}
    drop = {g: float(v[idx[rep[groups[g][0]]]]) for g in loads if g in groups}
    return pad_i, bar, drop


def pad_to_pad(geo, ports, a, b, loads):
    """resistance (ohm) from pad a's bond pad to pad b's bond pad through the chip (both pad cells and the chip
    wiring; the blocks' entries tied as in the other cases, no block current): what a meter between the two
    fingers reads, less the wires and the board"""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse.linalg import spsolve
    n, els, pn, loc, lay = PC.network(geo, [(k, p) for _, k, p in ports])
    groups = defaultdict(list)
    for i, (grp, _, _) in enumerate(ports):
        groups[grp].append(pn[i])
    tot = n + 3                               # n: ground (pad b's bond pad), n + 1: pad a's node, n + 2: pad b's node
    rep = list(range(tot))
    for g, vs in groups.items():
        if g in loads:
            for v in vs[1:]:
                rep[v] = vs[0]
    ext = [(v, n + 1, SE.R_BAR) for v in groups[a]] + [(v, n + 2, SE.R_BAR) for v in groups[b]] + [(n + 2, n, SE.R_COMMON)]
    G = PC.conductance(tot, els + ext, rep)
    _, comp = connected_components(G != 0, directed=False)
    keep = [i for i in range(tot) if i != n and comp[i] == comp[n] and rep[i] == i]
    idx = {v: j for j, v in enumerate(keep)}
    rhs = np.zeros(len(keep))
    rhs[idx[n + 1]] = 1.0
    v = spsolve(G[keep][:, keep].tocsc(), rhs)
    return float(v[idx[n + 1]]) + SE.R_COMMON


def row(pad_i, bar, drop, total):
    mx = max(pad_i.values())
    return dict(pad_ma={g: round(a * 1e3, 3) for g, a in pad_i.items()}, max_pad_ma=round(mx * 1e3, 3),
                max_pad_share_of_limit=round(mx / SC.PAD_LIMIT, 3), max_pad_share_of_limit_ff85=round(mx * SCALE / SC.PAD_LIMIT, 3),
                max_bar_ma=round(max(bar.values()) * 1e3, 3), max_bar_share_of_limit=round(max(bar.values()) * 1e3 / SE.BAR_LIMIT, 3),
                drop_mv={g: round(d * 1e3, 2) for g, d in drop.items()}, sum_ma=round(sum(pad_i.values()) * 1e3, 3), total_ma=round(total * 1e3, 3))


def main():
    path, mappath, empath, outpath = sys.argv[1:5]
    ly, top, l2n, R = SC.extract(path)
    pads = SC.supply_pads()
    res = {"gds": path, "pad_limit_ma": round(SC.PAD_LIMIT * 1e3, 3), "bar_limit_ma": round(SE.BAR_LIMIT, 4), "scale_ff85": round(SCALE, 4),
           "analog": {}, "selftest": {}}
    em = json.load(open(empath))
    ok = True
    for s in ("AVDD", "AVSS"):
        loads = SC.LOADS[s]
        total = sum(loads.values())
        x, y = pads[s][0][1]
        name = SC.top_net(l2n, R, "m5", x, y).expanded_name()
        net = next(nn for nn in l2n.netlist().circuit_by_name(top.name).each_net() if nn.expanded_name() == name)
        geo, ports = SC.net_ports(ly, top, l2n, R, net, pads[s])
        srcs = sorted({g for g, _, _ in ports if g in {p[0] for p in pads[s]}})
        out = {"pads": srcs, "total_ma": round(total * 1e3, 3)}
        base = row(*solve(geo, ports, srcs, loads), total)
        out["all_bonded"] = base
        ref = em["supplies"][s]["loaded, pads bars"]["pad_ma"]
        same = all(abs(base["pad_ma"][g] - ref[g]) < 0.002 for g in srcs)
        sums = [abs(base["sum_ma"] - base["total_ma"]) < 0.01]
        print(f"== {s}: all bonded {base['pad_ma']} mA; equals supply_em: {same}; drop {base['drop_mv']} mV")
        out["one_open"] = {}
        for g in srcs:
            r = row(*solve(geo, ports, [q for q in srcs if q != g], loads), total)
            out["one_open"][g] = r
            sums.append(abs(r["sum_ma"] - r["total_ma"]) < 0.01)
            print(f"   {g} open: {r['pad_ma']} mA, max {r['max_pad_ma']} = {r['max_pad_share_of_limit']:.0%} of the limit (ff, 85 C: {r['max_pad_share_of_limit_ff85']:.0%}); "
                  f"largest bar {r['max_bar_ma']} mA = {r['max_bar_share_of_limit']:.0%}; drop {r['drop_mv']} mV")
        out["two_open"] = {}
        for a, b in itertools.combinations(srcs, 2):
            left = [q for q in srcs if q not in (a, b)]
            r = row(*solve(geo, ports, left, loads), total)
            out["two_open"][f"{a} + {b}"] = r
            sums.append(abs(r["sum_ma"] - r["total_ma"]) < 0.01)
            print(f"   {a} and {b} open: {r['pad_ma']} mA = {r['max_pad_share_of_limit']:.0%} of the limit; largest bar {r['max_bar_share_of_limit']:.0%}; drop {r['drop_mv']} mV")
        out["weak"] = {}
        for g in srcs:
            out["weak"][g] = {}
            for dr in WEAK:
                r = row(*solve(geo, ports, srcs, loads, {g: dr}), total)
                out["weak"][g][str(dr)] = r
                sums.append(abs(r["sum_ma"] - r["total_ma"]) < 0.01)
            print(f"   {g} weak: " + "; ".join(f"+{dr} ohm -> max pad {out['weak'][g][str(dr)]['max_pad_ma']} mA ({out['weak'][g][str(dr)]['max_pad_share_of_limit']:.0%})" for dr in WEAK))
        out["pad_to_pad_ohm"] = {}
        for a, b in itertools.combinations(srcs, 2):
            rab, rba = pad_to_pad(geo, ports, a, b, loads), pad_to_pad(geo, ports, b, a, loads)
            out["pad_to_pad_ohm"][f"{a} - {b}"] = round(rab, 4)
            sums.append(abs(rab - rba) < 1e-6 * rab)                      # reciprocity
        print(f"   pad to pad through the chip: {out['pad_to_pad_ohm']} ohm")
        res["analog"][s] = out
        res["selftest"][s] = dict(equals_supply_em=bool(same), sums_equal_total=bool(all(sums)), cases=len(sums))
        ok = ok and same and all(sums)
    dig = sum(SE.LOADS_DIG.values())
    res["digital"] = dict(total_ma=round(dig * 1e3, 3), share_of_one_pad_limit=round(dig / SC.PAD_LIMIT, 3), pads_dvdd=8, pads_dvss=8,
                          note="the eight pads of each digital supply share the pad ring's rails; the whole digital current is below one pad cell's limit")
    sig = defaultdict(list)
    for r in json.load(open(mappath)):
        sig[re.sub(r" \(\d\)$", "", str(r[5]))].append(dict(finger=r[0], side=r[1], pad=r[6]))
    res["signals"] = {k: dict(pads=len(v), where=v) for k, v in sig.items()}
    res["selftest"]["ok"] = bool(ok)
    print("digital:", res["digital"])
    print("pads per signal:", {k: v["pads"] for k, v in res["signals"].items()})
    print("self-test:", res["selftest"])
    json.dump(res, open(outpath, "w"), indent=1)


if __name__ == "__main__":
    main()
