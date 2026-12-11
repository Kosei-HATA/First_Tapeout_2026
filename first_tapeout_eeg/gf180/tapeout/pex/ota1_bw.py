#!/usr/bin/env python3
"""OTA1's bandwidth in the ADC's loop model, and the sine test with it (FGS audit, item B6, 12/12).

The loop model of the sine test (adc_beh_mc.simulate, used by enob_sine.py) has the two integrators as states and the
OTAs as DC gains. With the supply wires of item B6 in, OTA1's current falls and its loop's unity-gain frequency goes
from 102 MHz to 57 MHz and lower; the sine test of supply_r.py could not show what that does (it said so). Here the
first integrator gets OTA1's dynamics:

  node X (the virtual ground), node O (OTA1's output), per side, differential quantities:
    (Cx + C1) vx' - C1 vo'     = Gin u - Gd d - (Gin + Gd) vx
    -C1 vx' + (CL + C1) vo'    = -gm q - Gl vo                   (Gl: the OTA's output conductance with R21)
    q' = wp (vx - q),  q2' = wp2 (q - q2)                        (two more poles of the OTA; gm acts on q2)
  x1 = -vo is the model's first state; the second integrator and everything else stay as adc_beh_mc has them.
  The element values are the die's (adc_beh_mc.Die: the model's RIN, DAC1 full scale, C1, the DC gain a1 = gm / Gl),
  taken per side (the chip's integrator is the model's with RIN and RD1 doubled and C1 halved); gm, Cx, CL and wp
  and the two poles come from the OTA1 bench.

ac     the OTA1 bench (supply_r.ota1_job; typical, 27 C, 3.3 V, both chopper phases) for the cases below, keeping the
       AC curves: the OTA's gain A(f), the loop gain T(f), the feedback factor (all from the bench's double
       injection), and one more AC run from VSIG with the loop closed (the integrator's transfer vo / vsig and the
       virtual ground vx / vsig).
fit    per case: Rx = RIN || RD1 and Cx from the feedback factor (C1 from the netlist's 2 fF/um2 MIM areas), gm from
       the operating point, Gl from A(0), and CL, the two poles and a factor on gm by least squares on the complex A(f)
       up to 500 MHz. Reported:
       the model's loop-gain unity frequency, phase margin and gain margin against the bench's, and the closed-loop
       transfers against the bench's VSIG run (not used in the fit).
loop   the model loop on the stimulus of the extracted loop runs (20 kHz, 0.28 V pk), each clock in 512 steps: the
       virtual ground's rms and peak against the transistor runs (supply_r_loop.json: 107 / 141 / 202 uV rms).
enob   enob_sine.py --quick (the sine test: a full-scale sine at the electrodes to DATA, ENOB from the SINAD over
       0.5-100 Hz, 9 records) with the 4-state loop: per case OTA1's DC gain and noise as supply_r.py's enob, the
       static nonlinearity of the case's sweep (--ota-nl) where it exists, and the dynamics of the fit. "ideal" runs
       the 4-state code with gm x 1000 (must reproduce the 2-state model's ENOB); --mutate runs "none" with gm / 100
       (loop unity frequency near 1 MHz, the modulator's clock: the test has to show it).
check  the N-state simulation with N = 2 against adc_beh_mc.simulate (codes identical), and the 4-state one with
       gm x 1e4 against it.

Cases (bias wire, OTA1's networks, bulk): none; ota_nominal, ota_high_gbulk (round 7's cases, without the bias wire:
the extracted loop runs exist for them); full_nominal, full_high_gbulk (the bias block's networks on both rails as
well: supply_r_bias.py --sides ds, the chip's state); both_nominal, both_high_gbulk (the bias block's AVDD wire alone
with OTA1's networks, --sides dd: the first pass of 12/12, kept as a decomposition; no sine test).

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/ota1_bw.py ac | fit | loop | check | enob [--cases ...] [--mutate]
       loop and enob take --dac2 K: DAC2's full-scale current x K (the bias block's supply networks raise the DAC2
       references, supply_r_quant.py dc; the result's tag gets _dac2x<K>). loop also fits DAC1's level against the
       input, as tr_window.py does on the extracted runs
Output: runs/ota1_bw/ (per case the bench folders with AT.npz; ota1_bw_fit.json, ota1_bw_loop.json, ota1_bw_enob.json)
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy.linalg import expm
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_r as S        # noqa: E402
import supply_r_bias as SB  # noqa: E402

OUT = os.path.join(HERE, "runs", "ota1_bw")
CASES = {"none": ("none", "none", "local"), "ota_nominal": ("none", "nominal", "local"), "ota_high_gbulk": ("none", "high", "global"),
         "both_nominal": ("nominal", "nominal", "local"), "both_high_gbulk": ("high", "high", "global"),
         "full_nominal": ("nominal", "nominal", "local"), "full_high_gbulk": ("high", "high", "global")}
SIDES_OF = {"both_nominal": "dd", "both_high_gbulk": "dd"}       # the bias block's sides per case (supply_r_bias.SIDES); others: both rails
LOOP_TAG = {"none": "none", "ota_nominal": "nominal", "ota_high_gbulk": "high_gbulk"}     # supply_r_loop.json
C1_SIDE = None
K_SIDE = 2.0                 # the chip's integrator per side: the model's RIN, RD1 x 2, C1 / 2
FIT_FMAX = 5e8


def c1_side():
    """C1 per side from the netlist: the MIM areas of eeg_c1 at 2 fF/um2 (typical)"""
    global C1_SIDE
    if C1_SIDE is None:
        import re
        text = open(os.path.join(S.REPO, "gf180", "tapeout", "adc", "eeg_adc.spice")).read()
        tot = 0.0
        for sub in ("eeg_c1a", "eeg_c1x"):
            body = text[text.index(f".subckt {sub} "):]
            body = body[:body.index(".ends")]
            for ln, w in re.findall(r"cap_mim_2f0ff c_length=([0-9.]+)u c_width=([0-9.]+)u", body):
                tot += float(ln) * float(w) * 2e-15
        C1_SIDE = tot
    return C1_SIDE


def case_dir(tag):
    return os.path.join(OUT, tag)


def bias_variant(tag):
    """supply_r_bias's folder name of a case's bias block (chip state)"""
    brm, r, bulk = CASES[tag]
    SB.STATE, SB.SIDES = "chip", SIDES_OF.get(tag, "ds")
    return SB.variant(brm, bulk)


def run_ac(tags, force=False):
    M = S.bench()
    V = M.V
    SB.STATE = "chip"
    for tag in tags:
        brm, r, bulk = CASES[tag]
        bias_variant(tag)
        SB.patch_block(brm, bulk)
        S.OUT = case_dir(tag)
        os.makedirs(S.OUT, exist_ok=True)
        inner = M.run_deck

        def run_deck(d, deck, files, _run=inner):
            tail = "quit\n.endc"
            assert deck.count(tail) == 1
            deck = deck.replace(tail, "alter @iop[acmag]=0\nalter @ion[acmag]=0\nalter @vsig[acmag]=1\nac dec 40 1 1e9\nlet vo = v(o1p) - v(o1n)\n"
                                      "let vi = v(ixp) - v(ixn)\nwrdata ac_sig.csv real(vo) imag(vo) real(vi) imag(vi)\n" + tail)
            log, err, dt = _run(d, deck, list(files) + ["ac_sig.csv"])
            if err is None:
                f, c = V.read_pairs(os.path.join(d, "ac_vz.csv"), 6)
                v1 = c[2] + 1j * c[3]
                _, c = V.read_pairs(os.path.join(d, "ac_iz.csv"), 6)
                i2 = c[4] + 1j * c[5]
                _, c = V.read_pairs(os.path.join(d, "ac_inj.csv"), 6)
                beta = (c[2] + 1j * c[3]) / (c[0] + 1j * c[1])
                t = V.middlebrook(v1, i2)
                _, c = V.read_pairs(os.path.join(d, "ac_sig.csv"), 4)
                np.savez(os.path.join(d, "AT.npz"), f=f, a=-t / beta, t=t, beta=beta, sig_vo=c[0] + 1j * c[1], sig_vx=c[2] + 1j * c[3])
                os.remove(os.path.join(d, "ac_sig.csv"))
            return log, err, dt
        M.run_deck = run_deck
        for ph in ("A", "B"):
            res = S.ota1_job(("corner", "typical"), ph, r, 27.0, False, force, 3.3, bulk)
            print(f"{tag:16s} {ph}: {'ok' if res['ok'] else res['error']}  Iss {res['iss'] * 1e3:.3f} mA  gm {(res['gmp'] + res['gmn']) / 2 * 1e3:.2f} mS  A0 {res['A_dc_db']:.2f} dB  "
                  f"fu(T) {res['T_ugf_hz'] / 1e6:.2f} MHz  PM {res['PM_deg']:.1f}  GM {res['GM_db']:.1f} dB", flush=True)
    return 0


def load_case(tag, phase):
    brm, r, bulk = CASES[tag]
    d = os.path.join(case_dir(tag), S.job_name(("corner", "typical"), phase, r, 27.0, False, 3.3, bulk))
    return json.load(open(os.path.join(d, "res.json"))), np.load(os.path.join(d, "AT.npz"))


def stage(p, s):
    """the stage model at s = j w: (A, beta, T, vo / u, vx / u) for p = dict(gm, gl, c1, cx, cl, wp, wp2, gin, gd)"""
    gt = p["gin"] + p["gd"]
    gmf = p["gm"] / ((1 + s / p["wp"]) * (1 + s / p["wp2"]))
    yx = s * (p["cx"] + p["c1"]) + gt
    yo = s * (p["cl"] + p["c1"]) + p["gl"]
    beta = s * p["c1"] / yx
    a = gmf / (yo - (s * p["c1"]) ** 2 / yx)
    # closed loop from u (d = 0): [yx, -s c1; -s c1 + gmf, yo] [vx, vo] = [gin u, 0]
    det = yx * yo - s * p["c1"] * (s * p["c1"] - gmf)
    vx = p["gin"] * yo / det
    vo = p["gin"] * (s * p["c1"] - gmf) / det
    return a, beta, a * beta, vo, vx


def fit_case(tag):
    M = S.bench()
    V = M.V
    out = {}
    for ph in ("A", "B"):
        res, at = load_case(tag, ph)
        f, a, t, beta = at["f"], at["a"], at["t"], at["beta"]
        s = 2j * np.pi * f
        c1 = c1_side()
        gm = 0.5 * (res["gmp"] + res["gmn"])
        a0 = float(abs(a[0]))
        # beta = s c1 rx / (1 + s (c1 + cx) rx): rx from the low end, cx from the plateau
        lo = f < 2e3
        rx = float(np.mean(np.abs(beta[lo]) / (2 * np.pi * f[lo] * c1)))
        hi = (f > 3e6) & (f < 3e7)
        cx = float(c1 * (1 / np.mean(np.abs(beta[hi])) - 1))
        sel = f <= FIT_FMAX
        base = dict(gm=gm, gl=gm / a0, c1=c1, cx=cx, gin=0.5 / rx, gd=0.5 / rx)     # gin + gd = 1 / rx is all the loop sees

        def resid(q):
            p = base | dict(cl=np.exp(q[0]), wp=np.exp(q[1]), gm=gm * np.exp(q[2]), wp2=np.exp(q[3]))
            am = stage(p, s[sel])[0]
            e = np.log(am / a[sel])
            return np.concatenate([e.real, e.imag])
        sol = least_squares(resid, [np.log(5e-12), np.log(2 * np.pi * 3e8), 0.0, np.log(2 * np.pi * 6e8)])
        p = base | dict(cl=float(np.exp(sol.x[0])), wp=float(np.exp(sol.x[1])), gm=float(gm * np.exp(sol.x[2])), wp2=float(np.exp(sol.x[3])))
        p["gl"] = p["gm"] / a0
        am, bm, tm, vom, vxm = stage(p, s)
        fu, pm = V.margins(f, tm)
        f180, gmar = V.gain_margin(f, tm)
        # the closed-loop transfers of the bench's VSIG run: the bench's RIN and RD1 apart (RD1 19.355 k per side)
        rd1 = 19.355e3
        rin = 1 / (1 / rx - 1 / rd1)
        pc = p | dict(gin=1 / rin, gd=1 / rd1)
        _, _, _, voc, vxc = stage(pc, s)
        # the bench's output probe has the opposite polarity to the model's vo (checked at the lowest frequency);
        # magnitude (dB) and phase (degrees) of model / bench apart, up to 1, 10 and 30 MHz
        assert (voc[0] / at["sig_vo"][0]).real < 0 and (vxc[0] / at["sig_vx"][0]).real > 0, "closed loop: polarity"
        cl = {}
        for nm, q in (("vo", -voc / at["sig_vo"]), ("vx", vxc / at["sig_vx"])):
            for fm in (1e6, 1e7, 3e7):
                band = f <= fm
                cl[f"{nm}_to_{fm / 1e6:.0f}MHz"] = dict(mag_db=float(np.max(np.abs(20 * np.log10(np.abs(q[band]))))), phase_deg=float(np.max(np.abs(np.degrees(np.angle(q[band]))))))
        out[ph] = dict(p | dict(rx=rx, rin_bench=rin, a0=a0, gm_op=gm), fit_rms=float(np.sqrt(np.mean(sol.fun ** 2))),
                       model=dict(T_ugf_hz=fu, PM_deg=pm, GM_db=gmar), bench=dict(T_ugf_hz=res["T_ugf_hz"], PM_deg=res["PM_deg"], GM_db=res["GM_db"], A_ugf_hz=res["A_ugf_hz"]),
                       closed_loop_error_max=cl, iss_a=res["iss"], A_dc_db=res["A_dc_db"], nin4k=res["nin4k"])
        print(f"{tag:16s} {ph}: gm {p['gm'] * 1e3:6.2f} mS (op {gm * 1e3:6.2f})  A0 {20 * np.log10(a0):.2f} dB  Rx {rx / 1e3:.3f} k  Cx {cx * 1e12:.2f} pF  CL {p['cl'] * 1e12:.2f} pF  "
              f"fp {p['wp'] / 2e6 / np.pi:.0f}, {p['wp2'] / 2e6 / np.pi:.0f} MHz  fit rms {out[ph]['fit_rms']:.4f}  T: fu {fu / 1e6:.2f} / {res['T_ugf_hz'] / 1e6:.2f} MHz  PM {pm:.1f} / {res['PM_deg']:.1f}  "
              f"GM {gmar if gmar is None else round(gmar, 1)} / {res['GM_db']:.1f} dB  closed loop (model / bench, largest deviation) to 10 MHz: vo {cl['vo_to_10MHz']['mag_db']:.3f} dB {cl['vo_to_10MHz']['phase_deg']:.1f} deg, "
              f"vx {cl['vx_to_10MHz']['mag_db']:.3f} dB {cl['vx_to_10MHz']['phase_deg']:.1f} deg")
    return out


def run_fit(tags):
    out = {t: fit_case(t) for t in tags}
    path = os.path.join(OUT, "ota1_bw_fit.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    with open(path + ".tmp", "w") as fh:
        json.dump(old | out, fh, indent=1)
    os.replace(path + ".tmp", path)
    print("C1 per side", round(c1_side() * 1e12, 2), "pF; wrote", path)
    return 0


# ----------------------------------------------------------------------------------
# the loop with OTA1's dynamics
# ----------------------------------------------------------------------------------
NS = 5                       # states: x1 (= -vo), x2, vx, q, q2
_B = None


def beh():
    """adc_beh_mc of r12 (as enob_sine.py takes it)"""
    global _B
    if _B is None:
        os.environ["EEG_PEX_REV"] = "r12"
        import adc_beh_mc
        _B = adc_beh_mc
    return _B


def elements(die):
    B = beh()
    m = B.m
    return dict(rin=m.RIN * die.k_rin, c1=m.C1 * die.k_c * die.k_c1, vfs=die.vfs, r21=m.R21_0 / B.S2 * die.k_r, rd2=m.RD2_0 / B.S2 * die.k_rd2,
                c2=m.C2_0 * B.S2 * die.k_c * die.k_c2, a1=die.a1, a2=die.a2)


def ct_matrix(el, dyn):
    """the continuous-time matrix of [x1, x2, vx, q, q2, u, y1, y2] (the inputs constant): see the docstring.
    el: adc_beh_mc's element values of a die; dyn: gm, cx, cl, wp, wp2 per side"""
    vr = beh().m.VREF
    rd1 = vr * el["rin"] / el["vfs"]
    gin, gd, c1 = 1 / (K_SIDE * el["rin"]), 1 / (K_SIDE * rd1), el["c1"] / K_SIDE
    gt, gm, cx, cl = gin + gd, dyn["gm"], dyn["cx"], dyn["cl"]
    gl = gm / el["a1"]
    det = cx * cl + c1 * (cx + cl)
    a_, b_, c_ = (cl + c1) / det, c1 / det, (cx + c1) / det
    g2 = (1 / el["r21"] + 1 / el["rd2"]) / (el["a2"] * el["c2"])
    mm = np.zeros((NS + 3, NS + 3))
    X1, X2, VX, Q, Q2, U, Y1, Y2 = range(8)
    mm[X1, [X1, VX, Q2, U, Y1]] = [-c_ * gl, b_ * gt, c_ * gm, -b_ * gin, b_ * gd * vr]
    mm[X2, [X1, X2, Y2]] = [1 / (el["r21"] * el["c2"]), -g2, -vr / (el["rd2"] * el["c2"])]
    mm[VX, [X1, VX, Q2, U, Y1]] = [b_ * gl, -a_ * gt, -b_ * gm, a_ * gin, -a_ * gd * vr]
    mm[Q, [VX, Q]] = [dyn["wp"], -dyn["wp"]]
    mm[Q2, [Q, Q2]] = [dyn["wp2"], -dyn["wp2"]]
    return mm


def coeffs_dyn(die, eld):
    """adc_beh_mc.Die.coeffs with OTA1's dynamics (die.dyn): ad, b, ad0, b0 with 5 states"""
    mm = ct_matrix(elements(die), die.dyn)
    T = beh().m.T

    def disc(tseg):
        e = expm(mm * tseg)
        return e[:NS, :NS].copy(), e[:NS, NS:].copy()
    if eld > 0:
        ad0, b0 = disc(eld * T)
        ad, b = disc((1 - eld) * T)
    else:
        ad, b = disc(T)
        ad0, b0 = np.eye(NS), np.zeros((NS, 3))
    return ad, b, ad0, b0


def simulate_n(ad, b, ad0, b0, u, thr, w1, w2, e1, o1, eps2, o2, nl1=None, nl2=None, rec=None):
    """adc_beh_mc.simulate for any number of states (x1 and x2 first): the same order of operations per clock (the
    quantizer on x2 at the start of the clock, the DAC update after the first segment, DWA on both DACs, the even and
    odd charges, the static nonlinearities at the state at the start of the clock)."""
    B = beh()
    S, n, N = thr.shape[0], u.shape[0], ad.shape[1]
    m0 = np.concatenate([ad0, b0], axis=2)
    m1 = np.concatenate([ad, b], axis=2)
    cs1, cs2 = B.prefix(w1), B.prefix(w2)
    die = np.arange(S)
    J = np.arange(31)
    odd1, odd2 = bool(np.any(o1)), bool(np.any(o2))
    z = np.zeros((S, N + 3, 1))
    y1p, y2p = np.zeros(S), np.zeros(S)
    p = np.zeros(S, np.int64)
    prev = np.zeros((S, 31), bool)
    out = np.empty((n, S), np.int8)
    x1max, x2max = np.zeros(S), np.zeros(S)
    dead = np.full(S, n)
    i5 = n // 20
    for i in range(n):
        ui = u[i]
        x1, x2 = z[:, 0, 0], z[:, 1, 0]
        if nl1 is not None:
            ui = ui - B.horner(nl1, x1)
        c = (x2[:, None] > thr).sum(1)
        z[:, N, 0], z[:, N + 1, 0], z[:, N + 2, 0] = ui, y1p, y2p
        mx = m0 @ z
        out[i] = c
        k = 31 - c
        sel = (J - p[:, None]) % 31 < k[:, None]
        tog = sel != prev
        s1 = cs1[die, p, k]
        s2 = cs2[die, p, k]
        t1 = np.cumsum(e1 * tog, axis=1)[:, -1]
        nt = tog.sum(1)
        t2 = eps2 * nt
        if odd1:
            t1 = np.cumsum(np.where(tog, np.where(sel, o1, -o1), 0.0) + e1 * tog, axis=1)[:, -1]
        if odd2:
            t2 = t2 + np.cumsum(np.where(tog, np.where(sel, o2, -o2), 0.0), axis=1)[:, -1]
        prev = sel
        p = (p + k) % 31
        y1 = 1.0 - 2.0 * s1 / 31.0 + t1 / 31.0
        y2 = 1.0 - 2.0 * s2 / 31.0 + t2 / 31.0
        if nl2 is not None:
            y2 = y2 + B.horner(nl2, x2)
        if rec is not None:
            rec["mx1"][i] = mx[:, 0, 0]
        z[:, :N] = mx
        z[:, N + 1, 0], z[:, N + 2, 0] = y1, y2
        z[:, :N] = m1 @ z
        x1, x2 = z[:, 0, 0], z[:, 1, 0]
        if rec is not None:
            rec["x1"][i], rec["x2"][i] = x1, x2
            if "vx" in rec and N > 2:
                rec["vx"][i] = z[:, 2, 0]
        y1p, y2p = y1, y2
        if i > i5:
            np.maximum(x1max, np.abs(x1), out=x1max)
            np.maximum(x2max, np.abs(x2), out=x2max)
        bad = np.abs(x2) > 10.0
        if bad.any():
            dead[bad & (dead == n)] = i
            z[bad, :N, 0] = 0.0
            y1p[bad], y2p[bad] = 0.0, 0.0
    for s_ in range(S):
        out[dead[s_]:, s_] = -1
    return out, x1max, x2max


def dyn_of(tag, k_gm=1.0):
    """the fit's OTA parameters of a case (the mean of the two chopper phases)"""
    fit = json.load(open(os.path.join(OUT, "ota1_bw_fit.json")))[tag]
    d = {k: float(np.mean([fit[ph][k] for ph in ("A", "B")])) for k in ("gm", "cx", "cl", "wp", "wp2")}
    d["gm"] *= k_gm
    return d


def typical_die():
    B = beh()
    return B.corner_dies(B.load_block())[0]


def run_check(nclk=300_000):
    """N = 2 against adc_beh_mc.simulate (codes identical); 5 states with a fast OTA against it (the loop's SNDR
    within 1 dB: the code streams part after some clocks, as any two runs of a modulator do)"""
    B = beh()
    m = B.m
    j = B.load_block()
    dies = B.corner_dies(j)[:3] + B.mc_dies(j)[0][:3]
    co = [d.coeffs(B.ELD) for d in dies]
    ad, b, ad0, b0 = (np.array([c[i] for c in co]) for i in range(4))
    st = lambda a: np.array([getattr(d, a) for d in dies])  # noqa: E731
    u = 0.3 * np.sin(2 * np.pi * 997.0 * (np.arange(nclk) + 0.5) * m.T)
    S_ = len(dies)
    args = (u, st("thr"), st("w1"), st("w2"), st("e1"), st("o1"), np.zeros(S_), np.zeros((S_, 31)))
    c0, x1a, x2a = B.simulate(ad, b, ad0, b0, *args)
    c2, x1b, x2b = simulate_n(ad, b, ad0, b0, *args)
    same2 = bool((c0 == c2).all())
    print(f"2 states, {S_} dies, {nclk} clocks: codes {'identical' if same2 else 'DIFFER'} (differing {int((c0 != c2).sum())}); peak x1 {x1a.max():.4f} / {x1b.max():.4f} V")
    # the loop's own figure (adc_beh_mc.run: 0.3 V pk, 32 Hz, SNDR over 0.5-100 Hz, no noise) with 2 states, with 5 states
    # and a fast OTA (gm x 30, its poles x 100: loop unity frequency near 3 GHz), and with 5 states as fitted
    base = dyn_of("none")
    n = int(round((m.T_SETTLE + m.T_REC + m.T_TAIL) * m.FS))
    u = 0.3 * np.sin(2 * np.pi * m.F0 * (np.arange(n) + 0.5) * m.T)
    dies = dies[:3]
    S_ = len(dies)
    st = lambda a: np.array([getattr(d, a) for d in dies])  # noqa: E731
    args = (u, st("thr"), st("w1"), st("w2"), st("e1"), st("o1"), np.zeros(S_), np.zeros((S_, 31)))
    co = [d.coeffs(B.ELD) for d in dies]
    ad, b, ad0, b0 = (np.array([c[i] for c in co]) for i in range(4))
    c0, _, _ = B.simulate(ad, b, ad0, b0, *args)
    ref = np.array([B.spectrum(c0[:, k])[0] for k in range(S_)])
    print(f"{n} clocks, 3 dies; SNDR (dB), 2 states: " + " ".join(f"{v:.2f}" for v in ref))
    res = {}
    for name, dyn in (("fast", dict(gm=base["gm"] * 30, cx=base["cx"], cl=base["cl"], wp=base["wp"] * 100, wp2=base["wp2"] * 100)), ("fitted", base)):
        for d in dies:
            d.dyn = dyn
        co = [coeffs_dyn(d, B.ELD) for d in dies]
        adn, bn, ad0n, b0n = (np.array([c[i] for c in co]) for i in range(4))
        c5, _, _ = simulate_n(adn, bn, ad0n, b0n, *args)
        sn = np.array([B.spectrum(c5[:, k])[0] for k in range(S_)])
        first = [int(np.flatnonzero(c0[:, k] != c5[:, k])[0]) if (c0[:, k] != c5[:, k]).any() else n for k in range(S_)]
        res[name] = sn
        print(f"5 states, {name}: SNDR " + " ".join(f"{v:.2f}" for v in sn) + f"; first clock with another code {first}; clocks with another code "
              + " ".join(f"{(c0[:, k] != c5[:, k]).mean() * 100:.1f} %" for k in range(S_)))
    ok = same2 and bool(np.all(np.abs(res["fast"] - ref) < 1.0))
    print("CHECK", "ok" if ok else "FAILED")
    return 0 if ok else 1


def case_ratios(tag):
    """OTA1's DC gain and the ADC's noise entries of a case against the case without networks (the OTA1 bench)"""
    fit = json.load(open(os.path.join(OUT, "ota1_bw_fit.json")))
    mean = lambda t, k: float(np.mean([fit[t][ph][k] for ph in ("A", "B")]))  # noqa: E731
    return 10 ** ((mean(tag, "A_dc_db") - mean("none", "A_dc_db")) / 20), mean(tag, "nin4k") / mean("none", "nin4k")


def wave(die, dyn, f, amp, nclk, nsub=512, hold=False):
    """one die's loop with every clock in nsub steps (the DAC update after 3/32 of the clock): the codes, and x1, x2, vx
    at every step. hold: the input held over each clock at its mid value (as simulate_n has it), else continuous"""
    B = beh()
    m = B.m
    die.dyn = dyn
    mm = ct_matrix(elements(die), dyn)
    e = expm(mm * m.T / nsub)
    n0 = int(round(B.ELD * nsub))
    assert abs(n0 - B.ELD * nsub) < 1e-9
    cs1, cs2 = B.prefix(die.w1[None, :])[0], B.prefix(die.w2[None, :])[0]
    z = np.zeros(NS + 3)
    p, prev, y1p, y2p = 0, np.zeros(31, bool), 0.0, 0.0
    J = np.arange(31)
    codes = np.empty(nclk, np.int8)
    rec = np.empty((nclk * nsub, 3))
    w = 2 * np.pi * f * m.T
    for i in range(nclk):
        c = int((z[1] > die.thr).sum())
        codes[i] = c
        k = 31 - c
        sel = (J - p) % 31 < k
        tog = sel != prev
        t1 = float(np.sum(die.e1 * tog) + np.sum(np.where(tog, np.where(sel, die.o1, -die.o1), 0.0)))
        y1 = 1.0 - 2.0 * cs1[p, k] / 31.0 + t1 / 31.0
        y2 = 1.0 - 2.0 * cs2[p, k] / 31.0
        prev, p = sel, (p + k) % 31
        z[NS + 1], z[NS + 2] = y1p, y2p
        for q in range(nsub):
            if q == n0:
                z[NS + 1], z[NS + 2] = y1, y2
            z[NS] = amp * np.sin(w * (i + 0.5 if hold else i + (q + 0.5) / nsub))
            z = e @ z
            rec[i * nsub + q] = z[0], z[1], z[2]
        y1p, y2p = y1, y2
    return codes, rec


DAC2 = 1.0         # --dac2: DAC2's full-scale current against the model's (the bias block's networks raise the DAC2
#                    references IDP / IDN: x 1.023 nominal, x 1.120 high at typical, a DC run of eeg_bias, 12/12)


def sfx():
    return f"_dac2x{DAC2:g}" if DAC2 != 1.0 else ""


def run_loop_check(tags, nclk=2100):
    """the model loop on the extracted loop runs' stimulus (20 kHz, 0.28 V pk): the virtual ground and O1 against the
    transistor runs; first the stepped loop with the input held against simulate_n (codes identical)"""
    B = beh()
    m = B.m
    ref = json.load(open(os.path.join(S.OUT, "supply_r_loop.json")))
    for tag, (brm, r, bulk) in CASES.items():
        f = os.path.join(SB.OUT, bias_variant(tag), "supply_r_loop.json")
        if brm != "none" and os.path.exists(f):
            x = json.load(open(f))
            ref[tag] = x[r + ("_gbulk" if bulk != "local" else "")]
    out = {}
    nsub, i0, i1 = 512, 20, 102
    for tag in tags:
        die = typical_die()
        k_a, _ = case_ratios(tag)
        die.a1 *= k_a
        die.k_rd2 /= DAC2
        dyn = dyn_of(tag)
        ch, _ = wave(die, dyn, 20e3, 0.28, 400, nsub, hold=True)
        ad, b, ad0, b0 = (x[None] for x in coeffs_dyn(die, B.ELD))
        u = 0.28 * np.sin(2 * np.pi * 20e3 * (np.arange(400) + 0.5) * m.T)
        cn, _, _ = simulate_n(ad, b, ad0, b0, u, die.thr[None], die.w1[None], die.w2[None], die.e1[None], die.o1[None], np.zeros(1), np.zeros((1, 31)))
        same = bool((cn[:, 0] == ch).all())
        codes, rec = wave(die, dyn, 20e3, 0.28, nclk, nsub)
        vx = rec[:, 2]
        win = vx[i0 * nsub:i1 * nsub]
        nw = (nclk - i0) // (i1 - i0)
        rms_w = [float(np.sqrt(np.mean(vx[(i0 + j * (i1 - i0)) * nsub:(i0 + (j + 1) * (i1 - i0)) * nsub] ** 2))) for j in range(nw)]
        x1 = rec[i0 * nsub:, 0]
        # DAC1's level against the input, as tr_window.py fits the extracted runs (level = code / 31 - 0.5)
        tt = (np.arange(i0, nclk) + 0.5) * m.T
        am = np.column_stack([np.sin(2 * np.pi * 20e3 * tt), np.cos(2 * np.pi * 20e3 * tt), np.ones_like(tt)])
        yy = codes[i0:] / 31.0 - 0.5
        cf = np.linalg.lstsq(am, yy, rcond=None)[0]
        fit = dict(dac1_level=float(np.hypot(cf[0], cf[1])), dac1_phase_deg=float(np.degrees(np.arctan2(cf[1], cf[0]))), dac1_residual=float(np.std(yy - am @ cf)))
        o = dict(stepped_equals_simulate_n=same, **fit, vx_rms_uv=float(np.sqrt(np.mean(win ** 2)) * 1e6), vx_pk_mv=float(np.abs(win).max() * 1e3),
                 vx_rms_uv_windows=[min(rms_w) * 1e6, float(np.mean(rms_w)) * 1e6, max(rms_w) * 1e6], vx_pk_mv_all=float(np.abs(vx[i0 * nsub:]).max() * 1e3),
                 o1_mv=[float(-x1.max() * 1e3), float(-x1.min() * 1e3)], a1=die.a1, dyn=dyn, clocks=nclk, mean_code=float(codes[i0:].mean()))
        t = ref.get(LOOP_TAG.get(tag, tag))
        if t is not None:
            o["transistor"] = dict(vx_rms_uv=t["fit"]["i1_rms_uv"], vx_pk_mv=t["fit"]["i1_pk_mv"], o1_mv=t["fit"]["o1_mv"], dac1_level=t["fit"]["dac1_level"],
                                   dac1_phase_deg=t["fit"]["phase_deg"])
        out[tag + sfx()] = o | dict(dac2=DAC2)
        print(f"{tag + sfx():28s} stepped loop = simulate_n: {'yes' if same else 'NO'}; virtual ground {o['vx_rms_uv']:.1f} uV rms (82-clock windows {o['vx_rms_uv_windows'][0]:.1f}..{o['vx_rms_uv_windows'][2]:.1f}, "
              f"mean {o['vx_rms_uv_windows'][1]:.1f}), peak {o['vx_pk_mv']:.3f} mV (all {o['vx_pk_mv_all']:.3f}); O1 {o['o1_mv'][0]:.1f}..{o['o1_mv'][1]:.1f} mV; "
              f"DAC1 level {o['dac1_level']:.4f}, phase {o['dac1_phase_deg']:+.2f} deg"
              + (f" | transistor run: {t['fit']['i1_rms_uv']:.1f} uV rms, {t['fit']['i1_pk_mv']:.3f} mV pk, O1 {t['fit']['o1_mv'][0]:.1f}..{t['fit']['o1_mv'][1]:.1f} mV" if t else ""), flush=True)
    path = os.path.join(OUT, "ota1_bw_loop.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    json.dump(old | out, open(path, "w"), indent=1)
    return 0 if all(o["stepped_equals_simulate_n"] for o in out.values()) else 1


SPECIAL = {"ideal": ("none", dict(gm=30.0, poles=100.0)), "gm_div1": ("none", dict(gm=1.0)),      # gm_div1: the sweep's own reference (run with the sweep's --repeat)
           "gm_div3": ("none", dict(gm=1 / 3)), "gm_div10": ("none", dict(gm=0.1)), "gm_div30": ("none", dict(gm=1 / 30)),
           "gm_div100": ("none", dict(gm=0.01)), "gm_div300": ("none", dict(gm=1 / 300)), "gm_div1000": ("none", dict(gm=1e-3)),
           "gm_div3000": ("none", dict(gm=1 / 3000))}


def run_enob(tags, repeat=8):
    """enob_sine.py --quick --ota-nl with the 5-state loop (see the docstring). A special tag (SPECIAL) is the case
    "none" with the OTA's gm (and poles) scaled: ideal, the fast OTA that must reproduce the 2-state result; gm_div*,
    the sweep that shows where the sine test starts to respond"""
    os.environ["EEG_PEX_REV"] = "r12"
    import enob_sine as E
    B = beh()
    assert E.B is B
    orig = dict(dies=B.corner_dies, noise=dict(E.N_ADC), nl=E.O.loop_nl, coeffs=B.Die.coeffs, sim=B.simulate)
    if not os.path.exists(os.path.join(E.NOISE, "typical_ib3.log")):       # as supply_r.run_enob
        typ_afe = json.load(open(os.path.join(HERE, "runs", "enob_sine_r12", "enob_sine.json")))["meta"]["afe_typical"]
        E.afe_noise = lambda: (typ_afe, {})
    res = {}
    for tag in tags:
        base, scale = SPECIAL.get(tag, (tag, {}))
        brm, r, bulk = CASES[base]
        k_a, k_n = case_ratios(base)
        dyn = dyn_of(base, scale.get("gm", 1.0))
        dyn["wp"] *= scale.get("poles", 1.0)
        dyn["wp2"] *= scale.get("poles", 1.0)
        # the case's static nonlinearity of OTA1 (supply_r.static_fit): round 7's folders, or the bias variant's
        stag = "none" if r == "none" else r + ("_gbulk" if bulk != "local" else "")
        keep = S.OUT
        if brm != "none":
            S.OUT = os.path.join(SB.OUT, bias_variant(base))
        c1 = S.static_fit(stag)[1]
        S.OUT = keep

        def dies(j, k=k_a, dyn=dyn):
            d = orig["dies"](j)
            d[0].a1 *= k
            d[0].k_rd2 /= DAC2
            d[0].dyn = dyn
            return d

        def loop_nl(dies_, m_, c1=c1):
            nl1, nl2, used = orig["nl"](dies_, m_)
            for i, dd in enumerate(dies_):
                assert dd.label == "MOS typical", dd.label
                nl1[i] = c1 * (1.0 + dd.vfs / m_.VREF)
            return nl1, nl2, [x + " (OTA1: supply_r.py static)" for x in used]
        B.corner_dies, E.N_ADC, E.O.loop_nl = dies, {k: v * k_n for k, v in orig["noise"].items()}, loop_nl
        B.Die.coeffs, B.simulate = coeffs_dyn, simulate_n
        base_tag, tag = tag, tag + sfx()
        E.OUT = os.path.join(OUT, "enob_" + tag)
        argv, sys.argv = sys.argv, ["enob_sine.py", "--quick", "--repeat", str(repeat), "--ota-nl"]
        try:
            E.main()
        finally:
            sys.argv = argv
            B.corner_dies, E.N_ADC, E.O.loop_nl, B.Die.coeffs, B.simulate = orig["dies"], orig["noise"], orig["nl"], orig["coeffs"], orig["sim"]
        rows = json.load(open(os.path.join(E.OUT, "enob_sine_otanl.json")))["rows"]
        rec = [x for x in rows if x["group"] in ("typical", "repeat")]
        nl = [x for x in rows if x["label"] == "typical, no noise"]
        ok = [x for x in rec if x.get("enob") is not None and np.isfinite(x.get("sinad", np.nan))]
        mm = ct_matrix(elements(typical_die_with(k_a, dyn)), dyn)
        res[tag] = dict(base=base, dac2=DAC2, a1_ratio=k_a, adc_noise_ratio=k_n, dyn=dyn, records=len(rec), runaway=len(rec) - len(ok),
                        enob=[x["enob"] for x in ok], enob_mean=float(np.mean([x["enob"] for x in ok])) if ok else None,
                        enob_sigma=float(np.std([x["enob"] for x in ok], ddof=1)) if len(ok) > 1 else 0.0, enob_worst=float(min(x["enob"] for x in ok)) if ok else None,
                        thd_mean=float(np.mean([x["thd"] for x in ok])) if ok else None, noiseless_enob=nl[0].get("enob") if nl else None,
                        noiseless_thd=nl[0].get("thd") if nl else None, x1max_mv=[x["x1max"] * 1e3 for x in rec],
                        stage_poles_hz=sorted(float(abs(v) / 2 / np.pi) for v in np.linalg.eigvals(mm[:NS, :NS]) if abs(v) > 1e6))
        x = res[tag]
        print(f"{tag:16s} A1 x {k_a:.4f}  ADC noise x {k_n:.5f}  gm {dyn['gm'] * 1e3:.3f} mS  ENOB (sine test, DATA SINAD) mean {x['enob_mean']} sigma {x['enob_sigma']:.4f} worst {x['enob_worst']} bit "
              f"over {len(ok)} records ({x['runaway']} runaway); without noise {x['noiseless_enob']} bit, THD {x['noiseless_thd']} dBc", flush=True)
        json.dump(res[tag], open(os.path.join(E.OUT, "case.json"), "w"), indent=1)      # one file per case: several processes may run
    return collect()


def collect():
    out = {}
    for n in sorted(os.listdir(OUT)):
        f = os.path.join(OUT, n, "case.json")
        if n.startswith("enob_") and os.path.exists(f):
            out[n[5:]] = json.load(open(f))
    json.dump(out, open(os.path.join(OUT, "ota1_bw_enob.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "ota1_bw_enob.json"), sorted(out))
    return 0


def typical_die_with(k_a, dyn):
    d = typical_die()
    d.a1 *= k_a
    d.dyn = dyn
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ac", "fit", "check", "loop", "enob", "collect"])
    ap.add_argument("--repeat", type=int, default=8)
    ap.add_argument("--cases", nargs="+", default=list(CASES), help="the cases; enob also takes " + ", ".join(SPECIAL))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dac2", type=float, default=1.0, help="DAC2's full-scale current against the model's (loop, enob); the result's tag gets _dac2x<value>")
    a = ap.parse_args()
    global DAC2
    DAC2 = a.dac2
    os.makedirs(OUT, exist_ok=True)
    if a.cmd == "ac":
        return run_ac(a.cases, a.force)
    if a.cmd == "fit":
        return run_fit(a.cases)
    if a.cmd == "check":
        return run_check()
    if a.cmd == "loop":
        return run_loop_check(a.cases)
    if a.cmd == "enob":
        return run_enob(a.cases, a.repeat)
    if a.cmd == "collect":
        return collect()


if __name__ == "__main__":
    sys.exit(main())
