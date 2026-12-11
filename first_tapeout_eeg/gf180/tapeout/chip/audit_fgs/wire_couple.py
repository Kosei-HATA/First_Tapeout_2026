#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): coupling between the bond wires on the organizers' default breakout
board, from the wire geometry of wire_geom.py (72 wires from the bond openings to the fingers, landing 0.15 mm
inside the finger's near end) and the pad map (board_map.json: which signal is on which finger). Nothing of the
design is changed; this is an estimate for the board and the bring-up, with its assumptions stated:

  wire     a straight round conductor from the pad (on top of the die, height Z_DIE above the board) to the
           landing point on the board (height 0), radius R_WIRE. The real wire is a loop a little longer.
  L        partial self inductance of a straight wire: mu0 l / (2 pi) (ln(2 l / r) - 3/4)
  M        partial mutual inductance between two wires: Neumann's double integral over the two segments,
           each cut into N pieces (checked against the closed form for two parallel filaments).
  loops    a partial inductance alone means nothing between far wires, so the victims are loops of two wire
           groups (plus and minus): the voltage a wire's current change induces in the loop is
           (M to the plus wires - M to the minus wires) dI/dt. 1 pH is 1 uV per mA/ns. Only the wires are
           counted; the parts of the loops on the chip and on the board are not.
             electrodes, differential   ELP wires against ELN wires
             electrodes, common         the four electrode wires against the AVSS wires beside them
             reference                  VREFP against VREFN
           For a digital signal the return current is put in the two nearest DVSS wires (half each).
  Cm       mutual capacitance to the neighbouring wire only, in free space with no ground plane: the two-wire
           line's pi eps0 / acosh(d / 2r) per length at the local distance d, integrated along the wire. The
           ground copper under the die and the other wires screen part of it, so it is an upper bound; between
           wires that are not neighbours the other wires screen it and no number is given.

Self-test: M of two parallel 2 mm filaments 0.2 mm apart must equal the closed form within 1 %; a loop's value
must change sign when the loop is reversed; a wire of the loop itself is not listed as an aggressor.

usage: gf180/tools/venv310/bin/python -I wire_couple.py WIRE_GEOM.json BOARD_MAP.json OUT.json
"""
import json
import math
import re
import sys

import numpy as np

MU0 = 4e-7 * math.pi
EPS0 = 8.8541878128e-12
Z_DIE = 0.30e-3          # m: die thickness plus die attach (assumed; the organizers give no value)
R_WIRE = 12.5e-6         # m: a 25 um wire (assumed)
N = 200
V_EDGE = 3.3
T_EDGE = 2e-9            # s: edge of a pad output into C_LOAD (the IO library's order of magnitude)
C_LOAD = 15e-12
ANALOG = ("ELP", "ELN", "VREFP", "VREFN", "VCM", "ATP", "AVDD", "AVSS")
DIGITAL = ("MCLK", "RESET_N", "SCLK", "CS_N", "MOSI", "MISO", "DRDY_N", "RAW_DATA", "RAW_CLK")
OUTPUTS = ("MISO", "DRDY_N", "RAW_DATA", "RAW_CLK")


def points(a, b, n=N):
    t = (np.arange(n) + 0.5) / n
    return a[None, :] + (b - a)[None, :] * t[:, None], (b - a) / n


def mutual(a1, b1, a2, b2):
    p1, d1 = points(a1, b1)
    p2, d2 = points(a2, b2)
    r = np.linalg.norm(p1[:, None, :] - p2[None, :, :], axis=2)
    return MU0 / (4 * math.pi) * float(np.dot(d1, d2)) * float(np.sum(1.0 / r))


def self_l(length):
    return MU0 * length / (2 * math.pi) * (math.log(2 * length / R_WIRE) - 0.75)


def cap(a1, b1, a2, b2):
    """two-wire-line capacitance per length at the local distance, integrated along wire 1 (upper bound)"""
    p1, d1 = points(a1, b1)
    p2, _ = points(a2, b2, 2000)
    dl = float(np.linalg.norm(d1))
    c = 0.0
    for p in p1:
        d = float(np.min(np.linalg.norm(p2 - p[None, :], axis=1)))
        c += math.pi * EPS0 / math.acosh(max(d / (2 * R_WIRE), 1.0001)) * dl
    return c


def parallel_closed(l, d):
    return MU0 * l / (2 * math.pi) * (math.log(l / d + math.sqrt(1 + (l / d) ** 2)) - math.sqrt(1 + (d / l) ** 2) + d / l)


def main():
    geompath, mappath, outpath = sys.argv[1:4]
    g = dict(json.load(open(geompath))["geometry"])
    pads, land = g["pads"], g["land_inner"]
    sig = {int(r[0]): re.sub(r" \(\d\)$", "", str(r[5])) for r in json.load(open(mappath))}
    wires = {}
    for i in range(72):
        a = np.array([pads[i][0] * 1e-3, pads[i][1] * 1e-3, Z_DIE])
        b = np.array([land[i][0] * 1e-3, land[i][1] * 1e-3, 0.0])
        wires[i + 1] = (a, b, float(np.linalg.norm(b - a)))
    i_peak = C_LOAD * V_EDGE / T_EDGE
    di_dt = i_peak / (T_EDGE / 2)                           # the charging current rises and falls within the edge
    res = dict(assumptions=dict(z_die_mm=Z_DIE * 1e3, wire_radius_um=R_WIRE * 1e6, straight_wires=True, ground_plane=False, v_edge=V_EDGE, t_edge_ns=T_EDGE * 1e9,
                                c_load_pf=C_LOAD * 1e12, i_peak_ma=round(i_peak * 1e3, 2), di_dt_ma_per_ns=round(di_dt * 1e-6, 2)),
               wires={}, neighbours={}, loops={}, digital_signals={})
    for f, (a, b, l) in wires.items():
        res["wires"][f] = dict(signal=sig[f], side=pads[f - 1][2], length_mm=round(l * 1e3, 3), l_nh=round(self_l(l) * 1e9, 3),
                               pad_mm=[pads[f - 1][0], pads[f - 1][1]], land_mm=[round(land[f - 1][0], 4), round(land[f - 1][1], 4)])
    fingers = {}
    for f in wires:
        fingers.setdefault(sig[f], []).append(f)
    M = {}

    def mm(i, j):
        if (i, j) not in M:
            M[(i, j)] = M[(j, i)] = mutual(*wires[i][:2], *wires[j][:2])
        return M[(i, j)]

    # neighbours of every analog wire
    for s in ANALOG:
        for fv in fingers.get(s, []):
            row = {}
            for fn in (fv - 1 if fv > 1 else 72, fv + 1 if fv < 72 else 1):
                m = mm(fv, fn)
                row[fn] = dict(signal=sig[fn], m_ph=round(m * 1e12, 1), k=round(m / math.sqrt(self_l(wires[fv][2]) * self_l(wires[fn][2])), 3),
                               cm_ff_upper=round(cap(*wires[fv][:2], *wires[fn][:2]) * 1e15, 1),
                               gap_at_pads_um=round(float(np.linalg.norm(wires[fv][0] - wires[fn][0])) * 1e6, 1),
                               gap_at_fingers_um=round(float(np.linalg.norm(wires[fv][1] - wires[fn][1])) * 1e6, 1))
            res["neighbours"][fv] = dict(signal=s, wires=row)
    # victim loops
    el = fingers["ELP"] + fingers["ELN"]
    avss_near = [f for f in fingers["AVSS"] if min(abs(f - e) for e in el) == 1]
    loops = {"electrodes, differential": {**{f: 1.0 / len(fingers["ELP"]) for f in fingers["ELP"]}, **{f: -1.0 / len(fingers["ELN"]) for f in fingers["ELN"]}},
             "electrodes, common": {**{f: 1.0 / len(el) for f in el}, **{f: -1.0 / len(avss_near) for f in avss_near}},
             "reference": {fingers["VREFP"][0]: 1.0, fingers["VREFN"][0]: -1.0}}

    def to_loop(weights_a, loop):
        return sum(wa * wv * mm(i, j) for i, wa in weights_a.items() for j, wv in loop.items() if i != j)

    dvss = fingers["DVSS (ring)"]
    ok_sign, ok_self = True, True
    for name, lp in loops.items():
        per = {}
        for f in wires:
            if f in lp:
                continue
            per[f] = round(to_loop({f: 1.0}, lp) * 1e12, 3)
        ok_self &= not any(f in per for f in lp)
        rev = {k: -w for k, w in lp.items()}
        ok_sign &= all(abs(to_loop({f: 1.0}, rev) * 1e12 + per[f]) < 2e-3 for f in list(per)[:10])
        top = sorted(per.items(), key=lambda kv: -abs(kv[1]))[:8]
        by_class = {}
        for f, v in per.items():
            c = sig[f] if sig[f] in ("DVSS (ring)", "DVDD (ring)", "unused") else ("digital signal" if sig[f] in DIGITAL else "analog")
            d = by_class.setdefault(c, dict(max_abs_ph=0.0, finger=None, sum_ph=0.0))
            d["sum_ph"] = round(d["sum_ph"] + v, 3)
            if abs(v) > d["max_abs_ph"]:
                d["max_abs_ph"], d["finger"] = abs(v), f
        res["loops"][name] = dict(wires=lp, uv_per_ma_per_ns_by_wire=per, largest=[dict(finger=f, signal=sig[f], m_ph=v) for f, v in top], by_class=by_class)
    # digital signals with their return in the two nearest DVSS wires
    for s in DIGITAL:
        fa = fingers[s][0]
        near2 = sorted(dvss, key=lambda f: float(np.linalg.norm(wires[f][0] - wires[fa][0])))[:2]
        wa = {fa: 1.0, **{f: -0.5 for f in near2}}
        loop_l = sum(w * w * self_l(wires[i][2]) for i, w in wa.items()) + sum(wa[i] * wa[j] * mm(i, j) for i in wa for j in wa if i != j)
        out = dict(finger=fa, returns=near2, output=s in OUTPUTS, loop_l_nh=round(loop_l * 1e9, 3), l_di_dt_mv=round(loop_l * di_dt * 1e3, 1))
        for name, lp in loops.items():
            m = to_loop(wa, lp)
            out[name] = dict(m_ph=round(m * 1e12, 3), uv_at_the_edge=round(abs(m) * di_dt * 1e6, 1))
        res["digital_signals"][s] = out
    a1, b1 = np.array([0.0, 0.0, 0.0]), np.array([2e-3, 0.0, 0.0])
    a2, b2 = np.array([0.0, 0.2e-3, 0.0]), np.array([2e-3, 0.2e-3, 0.0])
    mnum, mref = mutual(a1, b1, a2, b2), parallel_closed(2e-3, 0.2e-3)
    res["selftest"] = dict(parallel_2mm_0p2mm_numeric_ph=round(mnum * 1e12, 2), closed_form_ph=round(mref * 1e12, 2), closed_form_ok=bool(abs(mnum / mref - 1) < 0.01),
                           reversal_changes_sign=bool(ok_sign), loop_wires_not_listed=bool(ok_self))
    res["selftest"]["ok"] = bool(res["selftest"]["closed_form_ok"] and ok_sign and ok_self)
    json.dump(res, open(outpath, "w"), indent=1)
    ls = [w["l_nh"] for w in res["wires"].values()]
    print(f"wires: L {min(ls):.2f} to {max(ls):.2f} nH (lengths {min(w['length_mm'] for w in res['wires'].values())} to {max(w['length_mm'] for w in res['wires'].values())} mm); "
          f"output edge: {res['assumptions']['i_peak_ma']} mA peak, {res['assumptions']['di_dt_ma_per_ns']} mA/ns")
    for f, row in res["neighbours"].items():
        print(f"finger {f} {row['signal']}: " + "; ".join(f"{k} {x['signal']}: M {x['m_ph']} pH (k {x['k']}), Cm < {x['cm_ff_upper']} fF, gap {x['gap_at_pads_um']} to {x['gap_at_fingers_um']} um"
                                                           for k, x in row["wires"].items()))
    for name, x in res["loops"].items():
        print(f"loop {name} {x['wires']}:")
        print("   largest:", "; ".join(f"{d['finger']} {d['signal']} {d['m_ph']} pH" for d in x["largest"]))
        print("   by class:", {k: (round(v["max_abs_ph"], 2), v["finger"]) for k, v in x["by_class"].items()})
    for s, x in res["digital_signals"].items():
        print(f"  {s} (finger {x['finger']}, returns {x['returns']}, loop {x['loop_l_nh']} nH, L dI/dt {x['l_di_dt_mv']} mV): " +
              "; ".join(f"{name}: {x[name]['m_ph']} pH -> {x[name]['uv_at_the_edge']} uV" for name in res["loops"]))
    print("self-test:", res["selftest"])


if __name__ == "__main__":
    main()
