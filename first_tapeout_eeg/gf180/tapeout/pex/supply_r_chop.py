#!/usr/bin/env python3
"""The AFE's chopper ripple with the booster trunks' resistance (FGS audit item B6, 12/12, round 8).

supply_r.py afe put the two 0.38 um booster trunks into the chip bench of the noise table, which holds one chopper
phase. There the trunks leave a systematic difference of 0.06-0.26 mV at the amplifier's output between the choppers
(the two halves' boosters sit on different rows of the trunks). With the choppers running that difference is a square
wave at the chopper frequency on OUTP - OUTN. This script computes it in time: pex_afe.py's chopped transient (afe_top
extracted, r13; both choppers at 128 kHz from the block's own clock driver with the blanking, a DC input, the ADC's
input resistors as the load, 200 us) with supply_r.rewrite_afe's networks in the AFE's netlist copy.

This bench is a labeled diagnostic, as pex_afe.py tran is: the bias is ideal (VBN, VBCM as voltages, BLN / BLP as
currents), afe_top sits on 3.3 V / 0 V without the chip wiring, typical, 27 C. The booster bias currents are set by
--bias:
  bench    125 / 125 uA, pex_afe.py's own (BLP about 4 units)
  map      125.48 / 64.20 uA: the bias block's currents at the documented typical trims (BLN 4, BLP 2 units; the chip
           bench without the bias wire, supply_r_bias.py)
  wire_nominal, wire_high   118.35 / 59.89 and 113.97 / 57.41 uA: the same with the bias block's AVDD wire alone
           (supply_r_bias.py --sides dd: nominal / local bulks, high / global bulks; the first pass)
  net_nominal, net_high     115.37 / 58.36 and 106.97 / 53.87 uA: with the bias block's networks on both rails and the
           booster trunks (supply_r_bias.py --sides ds, the chip bench at typical: nominal / local, high / global)

Measured over 12 whole chopper periods from 100 us, outside the blanking windows (CDA or CDB high):
  mean        the output's mean (the offset that stays at DC)
  square      half the difference of the output's mean in phase A and in phase B (the square wave an offset between
              the choppers makes)
  fund        the amplitude of the output's component at the chopper frequency (all points, the blanking included)
  pp          peak-to-peak outside the blanking (pex_afe.py's ripple number)
  inner       the mean of OPI - ONI (between the choppers) in phase A and in phase B
R model zero (every resistance x 1e-4) must reproduce none. --swap: the other assignment of the two halves to the rows.
--vin 0.5 -0.5 gives the gain (from the mean: the DC path between the summing nodes and the outputs, a switched
capacitor of about 143 Mohm on 2 pF, removes what the reset leaves between the two phases with 138 us, afe_dcpath.py,
so in the 100-194 us window the two phases' levels still differ by a part of the signal and of the offset).

--tstop 1.5e-3: the same run kept on until the DC path has settled. Then the measures are also taken over the last 12
whole periods ("end"), the held level of each phase is stored for every period (history.npy: the settling), and the
peak-to-peak outside the blanking is taken from 0.1 ms to the end (the window of the AFE layout document's 3.44 mV).

--corner C with --bias chip_none / chip_nominal / chip_high (12/12, round 9): the corner's model libraries
(afe_startup.head) and the AFE's bias as the chip bench has it at that corner (CHIP below: VBN, VBCM, the booster
currents at the documented trims and the AFE's own supply, without the networks, with them at nominal and at high
resistance); the folder gets the corner's name. --out NAME writes under runs/NAME (runs/supply_r_chop is archived).

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_chop.py run [--r none zero nominal high] [--bias map]
           [--vin 0] [--swap] [--jobs 2] [--corner ss --bias chip_none] [--out NAME]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_chop.py report     (runs/supply_r_chop/supply_r_chop.json)
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_chop.py selftest   (the measures on a made waveform)
"""
import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_r as S  # noqa: E402

OUT = os.path.join(HERE, "runs", "supply_r_chop")
BIAS = {"bench": (125e-6, 125e-6), "map": (125.48e-6, 64.20e-6), "wire_nominal": (118.35e-6, 59.89e-6), "wire_high": (113.97e-6, 57.41e-6),   # BLN, BLP
        "net_nominal": (115.37e-6, 58.36e-6), "net_high": (106.97e-6, 53.87e-6)}
# --bias chip_none / chip_nominal / chip_high with --corner (12/12, round 9): the AFE's bias as the chip bench has it at that
# corner with the documented trims (supply_r_bias.py afe, AVDD at the board 3.40 V, phase A = B; runs/supply_r_bias/supply_r_bias.json,
# variants cnone, cds_nominal, cds_high_gbulk): (VBN, VBCM against the AFE's own AVSS, the BLN and BLP currents, the AFE's AVDD - AVSS).
# The bench's own levels (VBN 0.8485 V, VBCM 0.82 V, 3.3 V) stay with the other --bias kinds, which are typical only.
CHIP = {
    ("chip_none", "typical"): (0.84293, 0.79046, 125.478e-6, 64.203e-6, 3.30101),
    ("chip_none", "ss"): (0.94114, 0.89012, 51.016e-6, 52.006e-6, 3.31787),
    ("chip_none", "ff"): (0.74768, 0.69279, 323.634e-6, 82.959e-6, 3.27329),
    ("chip_none", "fs"): (0.75955, 0.70824, 62.558e-6, 63.940e-6, 3.30370),
    ("chip_none", "sf"): (0.92589, 0.87214, 252.084e-6, 64.509e-6, 3.29593),
    ("chip_nominal", "typical"): (0.84362, 0.78397, 115.365e-6, 58.362e-6, 3.30164),
    ("chip_nominal", "ss"): (0.94191, 0.88511, 47.844e-6, 48.202e-6, 3.31798),
    ("chip_nominal", "ff"): (0.74813, 0.68375, 286.319e-6, 72.541e-6, 3.27573),
    ("chip_nominal", "fs"): (0.76059, 0.70234, 58.127e-6, 58.639e-6, 3.30374),
    ("chip_nominal", "sf"): (0.92605, 0.86466, 226.895e-6, 57.467e-6, 3.29774),
    ("chip_high", "typical"): (0.85509, 0.77728, 106.973e-6, 53.874e-6, 3.29358),
    ("chip_high", "ss"): (0.95210, 0.87990, 44.967e-6, 45.077e-6, 3.31157),
    ("chip_high", "ff"): (0.76127, 0.67482, 259.153e-6, 65.328e-6, 3.26576),
    ("chip_high", "fs"): (0.77208, 0.69589, 54.159e-6, 54.352e-6, 3.29520),
    ("chip_high", "sf"): (0.93739, 0.85763, 208.085e-6, 52.451e-6, 3.29056),
}
CHIP_KINDS = ("chip_none", "chip_nominal", "chip_high")
T0, NPER = 100e-6, 12


def pex_afe():
    os.environ["EEG_PEX_REV"] = "r13"
    import pex_afe as P
    assert P.PEXDIR.endswith("afe_top_c_r13"), P.PEXDIR
    return P


def measure(t, vo, va, cda, cdb, tch, t0=T0, nper=NPER):
    """the measures of the docstring on a waveform (trapezoid weights: the points are not equally spaced)"""
    m = (t >= t0) & (t <= t0 + nper * tch + 1e-15)
    t, vo, va, cda, cdb = t[m], vo[m], va[m], cda[m], cdb[m]
    w = np.zeros(len(t))
    dt = np.diff(t)
    w[:-1] += dt / 2
    w[1:] += dt / 2
    a, b = cda > 1.65, cdb > 1.65
    mean_w = lambda x, k: float(np.sum(x[k] * w[k]) / np.sum(w[k]))  # noqa: E731
    ph = 2 * np.pi * (t - t0) / tch
    c = 2 * np.sum(vo * np.exp(-1j * ph) * w) / np.sum(w)
    held = a | b
    return dict(mean=float(np.sum(vo * w) / np.sum(w)), mean_held=mean_w(vo, held), phase_a=mean_w(vo, a), phase_b=mean_w(vo, b),
                square=(mean_w(vo, a) - mean_w(vo, b)) / 2, fund=float(abs(c)), fund_deg=float(np.degrees(np.angle(c))),
                pp=float(vo[held].max() - vo[held].min()), inner_a=mean_w(va, a), inner_b=mean_w(va, b), held_share=float(np.sum(w[held]) / np.sum(w)),
                points=int(len(t)), t_last=float(t[-1]))


def history(t, vo, va, cda, cdb, tch, tstop):
    """the held level of each phase, period by period from the first whole period after the reset (11 us)"""
    k0 = int(np.ceil((12e-6 - T0) / tch))
    k1 = int(np.floor((tstop - 1e-9 - T0) / tch))
    rows = []
    for k in range(k0, k1):
        i0, i1 = np.searchsorted(t, [T0 + k * tch - 1e-9, T0 + (k + 1) * tch + 1e-9])
        r = measure(t[i0:i1], vo[i0:i1], va[i0:i1], cda[i0:i1], cdb[i0:i1], tch, t0=T0 + k * tch, nper=1)
        rows.append([T0 + k * tch, r["phase_a"], r["phase_b"], r["inner_a"], r["inner_b"], r["mean"]])
    return np.array(rows).T


def job(rmodel, bias, vin, swap=False, force=False, tstop=200e-6, corner="typical"):
    P = pex_afe()
    long = tstop > 200e-6 + 1e-9
    chip = bias in CHIP_KINDS
    assert chip or corner == "typical", "a corner needs the chip's bias levels (--bias chip_none / chip_nominal / chip_high)"
    d = os.path.join(OUT, f"chop_{rmodel}_{bias}_{vin:+g}mV" + ("" if corner == "typical" else f"_{corner}") + ("_swap" if swap else "") + (f"_t{tstop * 1e3:g}ms" if long else ""))
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    deck = P.tran_deck("pex", vin, tstop=tstop)
    levels = {}
    if chip:
        import afe_startup as A
        vbn, vbcm, bln, blp, vdd = CHIP[(bias, corner)]
        assert deck.count(P.head()) == 1
        deck = deck.replace(P.head(), A.head(corner, None, "lin"))           # the chip benches' libraries: the corner's MOS, resistors, MIM, MOS capacitors
        for old, new in (("VBN VBN 0 0.8485\n", f"VBN VBN 0 {vbn:.5f}\n"), ("VBCM VBCM 0 0.82\n", f"VBCM VBCM 0 {vbcm:.5f}\n"), ("VDD VDD 0 3.3\n", f"VDD VDD 0 {vdd:.5f}\n")):
            assert deck.count(old) == 1, old
            deck = deck.replace(old, new)
        levels = dict(corner=corner, vbn=vbn, vbcm=vbcm, vdd=vdd)
    else:
        bln, blp = BIAS[bias]
    for old, new in (("IBLP BLP 0 125u\n", f"IBLP BLP 0 {blp * 1e6:.4f}u\n"), ("IBLN VDD BLN 125u\n", f"IBLN VDD BLN {bln * 1e6:.4f}u\n")):
        assert deck.count(old) == 1, old
        deck = deck.replace(old, new)
    if rmodel != "none":
        lad = json.load(open(S.LADDER))
        i0, i1 = deck.index(".subckt afe_top "), deck.index(".ends afe_top") + len(".ends afe_top\n")
        new, pieces = S.rewrite_afe(deck[i0:i1], lad, rmodel, swap)
        deck = deck[:i0] + new + deck[i1:]
    log, dt = P.run(d, deck)
    res = dict(job=os.path.basename(d), r=rmodel, bias=bias, bln_ua=bln * 1e6, blp_ua=blp * 1e6, vin_mv=vin, swap=swap, tstop=tstop, seconds=round(dt), ok=False, error=None) | levels
    try:
        assert not re.search(r"timestep too small|singular matrix|no convergence|aborted|error on line|unknown subckt", log, re.I), "solver"
        x = np.loadtxt(os.path.join(d, "tr.csv"))
        t, vo, va, cda, cdb, idd = x[:, 0], x[:, 1], x[:, 3], x[:, 5], x[:, 7], x[:, 11]
        assert t[-1] > tstop - 1e-8, f"stopped at {t[-1]}"
        res |= measure(t, vo, va, cda, cdb, P.TCH)
        if long:
            kend = int(np.floor((tstop - 1e-9 - T0) / P.TCH)) - NPER
            tend = T0 + kend * P.TCH
            res["end"] = measure(t, vo, va, cda, cdb, P.TCH, t0=tend) | dict(t0=tend)
            held = (t >= T0) & ((cda > 1.65) | (cdb > 1.65))
            res["pp_all"] = float(vo[held].max() - vo[held].min())
            np.save(os.path.join(d, "history.npy"), history(t, vo, va, cda, cdb, P.TCH, tstop))
            k = np.flatnonzero((t >= tend - 1e-12) & (t <= tend + 2 * P.TCH))
            np.save(os.path.join(d, "two_periods_end.npy"), np.stack([t[k], vo[k], va[k], cda[k], cdb[k]]))
        m = t >= T0
        res |= dict(ok=True, idd_ma=float(-np.trapz(idd[m], t[m]) / (t[m][-1] - t[m][0]) * 1e3), inner_max_mv=float(np.abs(va[m]).max() * 1e3))
        k = np.flatnonzero((t >= T0 - 1e-12) & (t <= T0 + 2 * P.TCH))          # two periods kept for the figure, the rest dropped
        np.save(os.path.join(d, "two_periods.npy"), np.stack([t[k], vo[k], va[k], cda[k], cdb[k]]))
        os.remove(os.path.join(d, "tr.csv"))
    except Exception as e:
        res.update(error=f"{type(e).__name__}: {e}")
    json.dump(res, open(rj, "w"), indent=1)
    return res


def show(r):
    if not r["ok"]:
        return f"{r['job']:36s} FAILED {r['error']}"
    s = (f"{r['job']:36s} mean {r['mean'] * 1e3:+8.4f} mV  phase A {r['phase_a'] * 1e3:+8.4f}  B {r['phase_b'] * 1e3:+8.4f}  square {r['square'] * 1e3:+8.4f} mV  "
         f"at fch {r['fund'] * 1e3:7.4f} mV ({r['fund_deg']:+6.1f} deg)  p-p {r['pp'] * 1e3:7.3f} mV  inner A {r['inner_a'] * 1e3:+7.4f} B {r['inner_b'] * 1e3:+7.4f} mV  "
         f"IDD {r['idd_ma']:.3f} mA  ({r['seconds']} s)")
    if "end" in r:
        e = r["end"]
        s += (f"\n{'':36s} last 12 periods from {e['t0'] * 1e6:.2f} us: mean {e['mean'] * 1e3:+8.4f} mV  phase A {e['phase_a'] * 1e3:+8.4f}  B {e['phase_b'] * 1e3:+8.4f}  "
              f"square {e['square'] * 1e3:+8.4f} mV  at fch {e['fund'] * 1e3:7.4f} mV  p-p {e['pp'] * 1e3:7.3f} mV  inner A {e['inner_a'] * 1e3:+7.4f} B {e['inner_b'] * 1e3:+7.4f} mV; "
              f"p-p outside the blanking from 0.1 ms to the end {r['pp_all'] * 1e3:7.3f} mV")
    return s


def report():
    res = []
    for n in sorted(os.listdir(OUT)):
        f = os.path.join(OUT, n, "res.json")
        if os.path.exists(f):
            res.append(json.load(open(f)))
    json.dump(res, open(os.path.join(OUT, "supply_r_chop.json"), "w"), indent=1)
    for r in res:
        print(show(r))
    key = lambda r: (r["bias"], r["vin_mv"], r.get("tstop", 200e-6), r.get("corner", "typical"))  # noqa: E731
    base = {key(r): r for r in res if r["ok"] and r["r"] == "none"}
    for r in res:
        b = base.get(key(r)) or (base.get(("map",) + key(r)[1:]) if r["bias"].startswith(("wire", "net")) else base.get(("chip_none",) + key(r)[1:]) if r["bias"] in CHIP_KINDS else None)
        if r["ok"] and r["r"] != "none" and b:
            print(f"{r['job']:36s} against {b['job']}: mean {1e6 * (r['mean'] - b['mean']):+8.2f} uV  square {1e6 * (r['square'] - b['square']):+8.2f} uV  "
                  f"at fch {1e6 * (r['fund'] - b['fund']):+8.2f} uV  p-p {1e6 * (r['pp'] - b['pp']):+8.1f} uV  inner A {1e6 * (r['inner_a'] - b['inner_a']):+8.2f}  "
                  f"B {1e6 * (r['inner_b'] - b['inner_b']):+8.2f} uV")
            if "end" in r and "end" in b:
                e, f = r["end"], b["end"]
                print(f"{'':36s} last 12 periods: mean {1e6 * (e['mean'] - f['mean']):+8.2f} uV  square {1e6 * (e['square'] - f['square']):+8.2f} uV  at fch {1e6 * (e['fund'] - f['fund']):+8.2f} uV  "
                      f"p-p {1e6 * (e['pp'] - f['pp']):+8.1f} uV  p-p from 0.1 ms {1e6 * (r['pp_all'] - b['pp_all']):+8.1f} uV")
    for bias in BIAS:                                                        # the gain from +-0.5 mV
        for rm in ("none", "nominal", "high"):
            p = [r for r in res if r["ok"] and r["bias"] == bias and r["r"] == rm and not r["swap"] and abs(r["vin_mv"]) == 0.5 and r.get("tstop", 200e-6) < 201e-6]
            if len(p) == 2:
                p.sort(key=lambda r: r["vin_mv"])
                print(f"gain, {rm:8s} {bias}: {(p[1]['mean'] - p[0]['mean']) / 1e-3:.3f}")
    return res


def selftest():
    """a made waveform: offset 0.3 mV, a square wave of 0.2 mV (+ in phase A), spikes inside the blanking only"""
    tch = 1 / 128e3
    rng = np.random.default_rng(1)
    t = np.sort(np.concatenate([np.arange(0, 200e-6, 4e-9), rng.uniform(0, 200e-6, 20000)]))
    x = ((t - T0) / tch) % 1.0
    a = (x > 0.03) & (x < 0.47)
    b = (x > 0.53) & (x < 0.97)
    sq = np.where(x < 0.5, 1.0, -1.0)
    vo = 0.3e-3 + 0.2e-3 * sq + np.where(a | b, 0.0, 5e-3 * np.sin(2 * np.pi * x * 40))
    va = 0.2e-3 + 0 * t
    r = measure(t, vo, va, 3.3 * a, 3.3 * b, tch)
    # 0.1 uV: the points next to a window's edge carry half an interval of the other side
    ok = (abs(r["square"] - 0.2e-3) < 1e-7 and abs(r["mean_held"] - 0.3e-3) < 1e-7 and abs(r["pp"] - 0.4e-3) < 1e-9 and abs(r["inner_a"] - 0.2e-3) < 1e-12
          and abs(r["held_share"] - 0.88) < 1e-3 and abs(r["fund"] - 0.2e-3 * 4 / np.pi) < 0.2e-3 * 0.05)
    vo2 = 0.3e-3 + 0.2e-3 * sq
    r2 = measure(t, vo2, va, 3.3 * a, 3.3 * b, tch)
    ok &= abs(r2["fund"] - 0.2e-3 * 4 / np.pi) < 5e-7 and abs(r2["mean"] - 0.3e-3) < 1e-7
    r3 = measure(t, 0.3e-3 + 0 * t, va, 3.3 * a, 3.3 * b, tch)
    ok &= abs(r3["square"]) < 1e-12 and r3["fund"] < 1e-8                     # the window's last point is not exactly on the 12th period
    r4 = measure(t, 0.3e-3 - 0.05e-3 * sq, va, 3.3 * a, 3.3 * b, tch)          # the other sign and size must show
    ok &= abs(r4["square"] + 0.05e-3) < 1e-7
    # a square wave that settles from 0.5 mV to 0.2 mV with 30 us: the per-period history must follow it, the later window read less
    dec = 0.2e-3 + 0.3e-3 * np.exp(-(t - 20e-6) / 30e-6)
    vo5 = 0.3e-3 + dec * sq
    h = history(t, vo5, va, 3.3 * a, 3.3 * b, tch, 200e-6)
    sqh = (h[1] - h[2]) / 2
    mid = h[0] + tch / 2
    ok &= len(h[0]) == int(np.floor((200e-6 - 1e-9 - T0) / tch)) - int(np.ceil((12e-6 - T0) / tch)) and bool(np.all(np.diff(sqh) < 0))
    ok &= float(np.abs(sqh - (0.2e-3 + 0.3e-3 * np.exp(-(mid - 20e-6) / 30e-6))).max()) < 3e-6
    r5a, r5b = measure(t, vo5, va, 3.3 * a, 3.3 * b, tch, t0=T0 - 10 * tch, nper=4), measure(t, vo5, va, 3.3 * a, 3.3 * b, tch, t0=T0 + 8 * tch, nper=4)
    ok &= r5a["square"] > r5b["square"] + 0.05e-3 and abs(r5b["square"] - 0.2e-3) < 0.01e-3
    src = os.path.join(HERE, "runs", "supply_r_bias", "supply_r_bias.json")     # the CHIP table against the chip bench's results (when the archive is mounted)
    if os.path.exists(src):
        rows = [x for x in json.load(open(src)) if x["job"].startswith("afe_A_") and x["ok"] and x["trims"] == "map" and x["avdd_board"] == 3.4 and not x.get("swap")]
        n = 0
        for (kind, corner), (vbn, vbcm, bln, blp, vdd) in CHIP.items():
            var, rm = {"chip_none": ("cnone", "none"), "chip_nominal": ("cds_nominal", "nominal"), "chip_high": ("cds_high_gbulk", "high")}[kind]
            x, = [x for x in rows if x["variant"] == var and x["case"] == corner and x["r"] == rm]
            got = (x["vbn"] - x["avss_afe"], x["vbcm"] - x["avss_afe"], abs(x["i_x423"]), abs(x["i_x432"]), x["avdd_afe"] - x["avss_afe"])
            ok &= all(abs(p - q) <= 6e-6 * max(1.0, abs(q)) if q > 1e-3 else abs(p - q) <= 6e-10 for p, q in zip((vbn, vbcm, bln, blp, vdd), got))
            n += 1
        ok &= n == 15
        print(f"CHIP table: {n} entries compared with {os.path.relpath(src, HERE)}")
    else:
        print("CHIP table: not compared (runs/supply_r_bias is not reachable)")
    print("SELFTEST", "ok" if ok else "FAILED", {k: round(v * 1e3, 6) for k, v in r.items() if k in ("mean_held", "square", "fund", "pp")})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "selftest"])
    ap.add_argument("--r", nargs="+", default=["none", "zero", "nominal", "high"], choices=list(S.RMODEL) + ["none"])
    ap.add_argument("--bias", nargs="+", default=["map"], choices=list(BIAS) + list(CHIP_KINDS))
    ap.add_argument("--corner", nargs="+", default=["typical"], choices=["typical", "ss", "ff", "fs", "sf"], help="with --bias chip_*: the corner's libraries and the chip bench's bias levels")
    ap.add_argument("--out", help="folder under runs/ instead of supply_r_chop (archived on 12/12)")
    ap.add_argument("--vin", nargs="+", type=float, default=[0.0])
    ap.add_argument("--swap", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--tstop", type=float, default=200e-6, help="1.5e-3: until the DC path has settled (the end window, the history)")
    a = ap.parse_args()
    if a.out:
        global OUT
        assert re.fullmatch(r"[A-Za-z0-9_.-]+", a.out), a.out
        OUT = os.path.join(HERE, "runs", a.out)
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "report":
        report()
        return 0
    jobs = [(r, b, v, c) for c in a.corner for b in a.bias for v in a.vin for r in a.r]
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda j: job(*j[:3], swap=a.swap, force=a.force, tstop=a.tstop, corner=j[3]), jobs):
            print(show(r), flush=True)
            bad += not r["ok"]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
