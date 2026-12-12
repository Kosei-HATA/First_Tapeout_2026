#!/usr/bin/env python3
"""Power-on with the supply networks of item B6 in the bias block and the AFE (FGS audit, 12/12, round 9).

Sections 4.8 and 4.9 of the audit put the wire and via resistance of the blocks' own supplies into benches that start
from a solved operating point. Whether the bias block still starts from 0 V with them was open (4.9.12): its beta
multiplier has a zero-current state, left through the start-up branch (SB), and the networks move the levels that
branch works with (the mirror's sources fall along the AVDD wire, the grounds of R0 and of the NMOS diodes rise behind
the AVSS vias). Here afe_startup.py's power mode (board regulators that ramp from 0 V, bond wires, pad ring, the
chip's extracted wiring, eeg_ref and eeg_bias extracted, afe_top extracted and held in reset: powerup_checks.py's
bench, figure 37 of the performance set) runs with
  - eeg_bias on its networks (supply_r_bias.rewrite_bias, both rails) and
  - afe_top's two booster trunks (supply_r.rewrite_afe),
in the chip's state after reset (FGS = r15: AFE_IBIAS 3, BTRIM_P 1 = 4 units of BLN, BTRIM_N 0 = 2 units of BLP).

Variants: none (the 0 V probes of the bias outputs only), zero (every resistance x 1e-4: must reproduce none), nominal
(via 4.5 ohm, metal 0.090 ohm/sq, bulks on the networks), high (via 15 ohm, 0.104 ohm/sq, bulks on the pins: the
case with the largest shifts in section 4.9). hot: high x 1.2 (18 ohm, 0.125 ohm/sq: the PDK's slow metal at 85 C), for
the 85 C runs.

  run SET [--jobs N] [--force]   the runs of a set, N at a time at nice 5 (sets: SETS below); a run that has its
                                 tr.csv and reached its end is skipped
  report                         per run: done, the start-up branch (SB below half of AVDD: when, at which AVDD), VBN at
                                 the AFE within 1 % of its end value, the end values (VBN, G1, VSG of the mirror, the
                                 bias outputs' currents, the AVDD current, VCM, the reference), the largest value of
                                 the mirror's reference current on the way (overshoot), each against the none run of
                                 the same condition; runs/supply_r_start/supply_r_start.json
  dc [--temps ...] [--corners ...]   the bias block alone (supply_r_quant.bias_deck: the block in the chip's state on
                                 ideal supplies), AVDD swept 3.6 V -> 0.6 V and back in 25 mV steps: the reference
                                 current against AVDD, the AVDD above which the block carries at least half of its
                                 3.3 V current, and whether the two directions agree (a second state would show as a
                                 difference); the BLN / BLP loads follow AVDD; runs/supply_r_start/dc_sweep.json
  selftest                       the deck of a variant: the rewritten subcircuits are in, the probes exist, none and
                                 zero differ only by the networks; a report on synthetic curves (hand values)

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_start.py run base --jobs 3
Output: runs/supply_r_start/<afe_startup.py's run folder with the tag _su_<variant>_fgs>/, the two json files
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
# runs/supply_r_start was moved to the external drive with a hash manifest on 12/12: later sets go to their own folder
# (SUPPLY_R_START_OUT=supply_r_start_sb for the sets coldtop / overtop and the sweeps with --variants ... cold)
OUT = os.path.join(HERE, "runs", os.environ.get("SUPPLY_R_START_OUT", "supply_r_start"))
VARIANTS = {"none": ("none", "local", "none"), "zero": ("zero", "local", "zero"), "nominal": ("nominal", "local", "nominal"),
            "high": ("high", "global", "high"), "hot": ("hot", "global", "hot"),         # bias R, bias bulk, AFE trunk R
            "cold": ("cold", "global", "cold")}                                          # the high values at -40 C (x 0.78)
PROBES = ("gp", "nt", "na1", "na2", "iq", "bln", "nd")   # bias outputs whose currents are saved (the 0 V sources VIB_<net>)
EXTRA = "v(xb.sb) v(xb.g1) v(xb.s2) " + " ".join(f"i(v.xb.vib_{n})" for n in PROBES)
STATE = ["--ibias-reset", "3", "--ibias", "3", "--btrim-p", "1", "--btrim-n", "0"]      # r15's register reset values
CORNERS = ("typical", "ss", "ff", "fs", "sf")
ALL3 = ("none", "nominal", "high")


def cond(corner="typical", vdd="3.3", temp="27", tramp="1e-3", tstop="0.01", mc=None):
    return dict(corner=corner, vdd=vdd, temp=temp, tramp=tramp, tstop=tstop, mc=mc)


SETS = {
    # the conditions of powerup_checks.py (figure 37): corners x AVDD +-5 %, 1 ms ramp
    "base": [(cond(c, v), ALL3) for c in CORNERS for v in ("3.135", "3.3", "3.465")],
    "zero": [(cond(), ("zero",))],
    # other ramps (10 us: the regulator's output steps; 100 ms: a slow supply)
    "ramp": ([(cond(tramp=tr, tstop=ts), ALL3) for tr, ts in (("1e-5", "0.005"), ("1e-2", "0.02"), ("0.1", "0.12"))]
             + [(cond("ss", "3.135", tramp="0.1", tstop="0.12"), ALL3), (cond("sf", "3.465", tramp="0.1", tstop="0.12"), ALL3)]),
    # temperature: the evaluation's 85 C and two cold points (the documents evaluate at 27 C: sensitivity points)
    "temp": [(cond(c, v, t), ALL3) for t in ("-40", "0", "85") for c, v in (("typical", "3.3"), ("ss", "3.135"), ("ff", "3.465"), ("fs", "3.135"), ("sf", "3.135"))],
    # 85 C with the resistance of the slow metal at 85 C (supply_r.RMODEL's hot: high x 1.2)
    "hot": [(cond(c, v, "85"), ("hot",)) for c, v in (("typical", "3.3"), ("ss", "3.135"), ("ff", "3.465"), ("fs", "3.135"), ("sf", "3.135"))],
    # slow ramp in the cold at the slow corner and the low supply: the weakest start-up branch
    "coldramp": [(cond("ss", "3.135", "-40", "0.1", "0.12"), ALL3), (cond("fs", "3.135", "-40", "0.1", "0.12"), ALL3)],
    # Monte Carlo (afe_startup's --mc: the PDK's statistical section, process + mismatch). The rewrite splits devices, so
    # one seed is not one die across the variants: the three variants are compared as distributions
    "mc": [(cond(mc=s), ALL3) for s in range(1, 11)],
    # the start-up node SB at the top of the supply range in the cold (the DC sweeps: with the high networks the pull-down
    # XSU2, gate on G1, runs out of current against the pull-up, which grows with AVDD; sf, -40 C is the worst)
    "coldtop": [(cond(c, "3.465", "-40"), ALL3 + ("cold",)) for c in CORNERS],
    # the same beyond the supply range (3.6 V = +9 %): a sensitivity point
    "overtop": [(cond(c, "3.6", "-40"), ALL3 + ("cold",)) for c in ("typical", "sf")],
    # Monte Carlo at the top of the range in the cold (process + mismatch around typical; XSU2 is one W10/L1 device)
    "coldtopmc": [(cond(vdd="3.465", temp="-40", mc=s), ("none", "nominal", "high")) for s in range(1, 11)],
}


def tag(variant):
    return f"_su_{variant}_fgs"


def args_of(c, variant):
    a = ["power", "--cvcm", "10n", "--jobs", "1", "--corner", c["corner"], "--vdd", c["vdd"], "--temp", c["temp"], "--tramp", c["tramp"],
         "--tstop", c["tstop"]] + (["--mc", str(c["mc"])] if c.get("mc") is not None else []) + STATE + ["--tag", ("" if float(c["temp"]) == 27 else f"_t{float(c['temp']):g}")
                                           + ("" if float(c["tramp"]) == 1e-3 else f"_ramp{float(c['tramp']):g}") + tag(variant)]
    return a


def folder(c, variant):
    """afe_startup.run's folder name for these arguments"""
    t = args_of(c, variant)[-1]
    return f"power_c1e-08_v{float(c['vdd']):g}_{c['corner'] if c.get('mc') is None else 'mc' + str(c['mc'])}_+0mV_ib3_ibr3_bt10{t}"


def patched(variant):
    """afe_startup with its deck rewritten for the variant (child process)"""
    os.environ["EEG_PEX_REV"] = "r13"
    sys.path.insert(0, HERE)
    import afe_startup as A
    import supply_r_bias as B
    S = B.S
    brm, bulk, afe_r = VARIANTS[variant]
    ladb, lad = json.load(open(B.LADB)), json.load(open(S.LADDER))
    B.SIDES = "ds"
    A.SAVE = A.SAVE + " " + EXTRA
    A.RUNS = OUT
    orig = A.deck

    def deck(a, mode, seed):
        d = orig(a, mode, seed)
        assert d.count(".subckt eeg_bias ") == 1 and d.count(".subckt afe_top ") == 1
        i0, i1 = d.index(".subckt eeg_bias "), d.index(".ends eeg_bias") + len(".ends eeg_bias\n")
        new, seen = B.rewrite_bias(d[i0:i1], ladb, brm, bulk)
        assert all(n.upper() in seen for n in PROBES), sorted(seen)
        d = d[:i0] + new + d[i1:]
        if afe_r != "none":
            j0, j1 = d.index(".subckt afe_top "), d.index(".ends afe_top") + len(".ends afe_top\n")
            new, pieces = S.rewrite_afe(d[j0:j1], lad, afe_r)
            assert set(pieces) == set(S.AFE_DEV)
            d = d[:j0] + new + d[j1:]
        return d
    A.deck = deck
    return A


def one_run(variant, args):
    A = patched(variant)
    sys.argv = ["afe_startup.py"] + args
    A.main()


def finished(d):
    tr, meta, log = (os.path.join(d, f) for f in ("tr.csv", "meta.json", "run.log"))
    if not all(os.path.exists(p) for p in (tr, meta, log)):
        return False
    m = json.load(open(meta))
    with open(tr, "rb") as f:
        f.seek(max(0, os.path.getsize(tr) - 20000))
        last = f.read().decode(errors="replace").strip().splitlines()[-1].split()
    return float(last[0]) >= m["tstop"] * (1 - 1e-6) and "timestep too small" not in open(log, errors="replace").read().lower()


def run_set(name, jobs, force):
    todo = [(c, v) for c, vs in SETS[name] for v in vs]
    os.makedirs(OUT, exist_ok=True)

    def one(cv):
        c, v = cv
        d = os.path.join(OUT, folder(c, v))
        if not force and finished(d):
            return f"{time.strftime('%m/%d %H:%M:%S')} {folder(c, v)}: kept"
        t = time.time()
        r = subprocess.run(["nice", "-n", "5", sys.executable, os.path.abspath(__file__), "_one", v] + args_of(c, v), capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or ["(no output) " + r.stderr.strip()[-300:]])[-1]
        return f"{time.strftime('%m/%d %H:%M:%S')} {last} [{time.time() - t:.0f} s]"

    print(f"{time.strftime('%m/%d %H:%M:%S')} set {name}: {len(todo)} runs, {jobs} at a time", flush=True)
    with ThreadPoolExecutor(jobs) as ex:
        for line in ex.map(one, todo):
            print(line, flush=True)
    print(f"SUPPLY_R_START_SET_{name.upper()}_ENDED", flush=True)


# ----------------------------------------------------------------------------------
# report
# ----------------------------------------------------------------------------------
def settle(t, x, fin, tol):
    """first time after which |x - fin| stays below tol (nan when the last point is outside)"""
    import numpy as np
    bad = np.nonzero(np.abs(x - fin) >= tol)[0]
    return float(t[0]) if not len(bad) else (float(t[bad[-1] + 1]) if bad[-1] + 1 < len(t) else float("nan"))


def measures(t, v, tstop, tramp):
    """the report's numbers from the saved curves (v: {name: array}); voltages against the block's own ground"""
    import numpy as np
    vdd_b = v["avdd_bias"] - v["avss_bias"]
    vbn = v["vbn_afe"] - v["avss_afei"]
    sb = v["sb"] - v["avss_bias"]
    end = t >= t[-1] - 1e-3
    fin = float(vbn[end].mean())
    live = vdd_b > 0.3                                    # below that the branch's level means nothing
    on = np.nonzero(live & (sb > 0.5 * vdd_b))[0]
    t_off = float(t[on[-1] + 1]) if len(on) and on[-1] + 1 < len(t) else float("nan")
    if not len(on):
        t_off = float(t[np.argmax(live)]) if live.any() else float("nan")
    r = dict(t_end_ms=float(t[-1]) * 1e3, t_sb_off_ms=t_off * 1e3, avdd_at_sb_off=float(np.interp(t_off, t, vdd_b)) if np.isfinite(t_off) else float("nan"),
             sb_end_mv=float(sb[end].mean()) * 1e3, sb_never_on=not len(on),
             t_vbn_1pct_ms=settle(t, vbn, fin, 0.01 * abs(fin)) * 1e3, vbn_afe_mv=fin * 1e3,
             vbn_bias_mv=float((v["vbn_bias"] - v["avss_bias"])[end].mean()) * 1e3, g1_mv=float((v["g1"] - v["avss_bias"])[end].mean()) * 1e3,
             vsg_mv=float((v["avdd_bias"] - v["gp"])[end].mean()) * 1e3, avdd_bias_v=float(vdd_b[end].mean()),
             iavdd_ma=float(-v["iavdd"][end].mean()) * 1e3, vcm_v=float(v["vcm_afe"][end].mean()),
             vref_mv=float((v["vrefp_adc"] - v["vrefn_adc"])[end].mean()) * 1e3, vbn_pp_late_uv=float(np.ptp(vbn[end])) * 1e6,
             bln_mv=float((v["bln_afe"] - v["avss_afei"])[end].mean()) * 1e3, blp_mv=float((v["avdd_afei"] - v["blp_afe"])[end].mean()) * 1e3,
             opi_oni_max_mv=float(np.max(np.abs(v["opi"] - v["oni"]))) * 1e3)
    for n in PROBES:
        i = v[f"i.xb.vib_{n}"]
        r[f"i_{n}_ua"] = float(i[end].mean()) * 1e6
    ig = v["i.xb.vib_gp"]
    r["i_gp_max_ua"] = float(ig.max()) * 1e6
    r["i_gp_overshoot"] = float(ig.max() / ig[end].mean()) if ig[end].mean() > 0 else float("nan")
    r["t_igp_1pct_ms"] = settle(t, ig, float(ig[end].mean()), 0.01 * abs(float(ig[end].mean()))) * 1e3
    r["t_igp_1pct_after_ramp_ms"] = r["t_igp_1pct_ms"] - tramp * 1e3
    return r


def load(d):
    import numpy as np
    import pandas as pd
    m = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    x = pd.read_csv(os.path.join(d, "tr.csv"), sep=r"\s+", header=None, engine="c").to_numpy()
    v = {k: x[:, 2 * i + 1] for i, k in enumerate(m["vectors"])}
    assert x.shape[1] == 2 * len(m["vectors"]), (x.shape, len(m["vectors"]))
    return m, x[:, 0], v, np


def report():
    rows = []
    for name, lst in SETS.items():
        for c, vs in lst:
            for var in vs:
                d = os.path.join(OUT, folder(c, var))
                if not os.path.exists(os.path.join(d, "tr.csv")):
                    continue
                m, t, v, np = load(d)
                log = open(os.path.join(d, "run.log"), encoding="utf-8", errors="replace").read()
                r = dict(set=name, run=folder(c, var), variant=var, corner=c["corner"], vdd=float(c["vdd"]), temp=float(c["temp"]), tramp=float(c["tramp"]),
                         tstop=float(c["tstop"]), mc=c.get("mc"), done=bool(t[-1] >= m["tstop"] * (1 - 1e-6) and "timestep too small" not in log.lower()))
                assert m["temp"] == r["temp"] and m["vdd"] == r["vdd"] and m["corner"] == r["corner"] and m["ibias_reset"] == 3 and (m["btrim_p"], m["btrim_n"]) == (1, 0)
                r.update(measures(t, v, m["tstop"], m["tramp"]))
                rows.append(r)
    key = lambda r: (r["set"], r["corner"], r["vdd"], r["temp"], r["tramp"])
    base = {key(r): r for r in rows if r["variant"] == "none" and r["mc"] is None}
    anyset = {key(r)[1:]: r for r in rows if r["variant"] == "none" and r["mc"] is None}        # the hot set has its runs without networks in the temp set
    for r in rows:
        b = base.get(key(r)) or anyset.get(key(r)[1:])
        if b is None or r["variant"] == "none" or r["mc"] is not None:       # one seed is not one die across the variants
            continue
        r["vs_none"] = {k: r[k] / b[k] for k in ("vbn_afe_mv", "iavdd_ma", "i_gp_ua", "i_nt_ua", "i_na1_ua", "i_na2_ua", "i_iq_ua", "i_bln_ua", "i_nd_ua") if b[k]}
        r["vs_none"].update(d_t_sb_off_ms=r["t_sb_off_ms"] - b["t_sb_off_ms"], d_t_igp_1pct_ms=r["t_igp_1pct_ms"] - b["t_igp_1pct_ms"],
                            d_t_vbn_1pct_ms=r["t_vbn_1pct_ms"] - b["t_vbn_1pct_ms"])
    json.dump(rows, open(os.path.join(OUT, "supply_r_start.json"), "w"), indent=1)
    for r in rows:
        vs = r.get("vs_none", {})
        print(f"{r['set']:8s} {r['corner'] if r['mc'] is None else 'mc' + str(r['mc']):7s} {r['vdd']:5.3f} V {r['temp']:+4.0f} C ramp {r['tramp'] * 1e3:7.3f} ms {r['variant']:7s} done {r['done']!s:5s} | SB off "
              f"{r['t_sb_off_ms']:7.3f} ms (AVDD {r['avdd_at_sb_off']:.2f} V), end {r['sb_end_mv']:6.2f} mV | I(GP) {r['i_gp_ua']:6.2f} uA (max x{r['i_gp_overshoot']:.3f}), 1 % at "
              f"{r['t_igp_1pct_ms']:7.3f} ms | VBN {r['vbn_afe_mv']:7.2f} mV, 1 % at {r['t_vbn_1pct_ms']:7.3f} ms | I(AVDD) {r['iavdd_ma']:6.3f} mA | NT {r['i_nt_ua']:6.2f} NA1 {r['i_na1_ua']:6.2f} "
              f"IQ {r['i_iq_ua']:5.2f} uA" + (f" | x none: GP {vs['i_gp_ua']:.3f} NT {vs['i_nt_ua']:.3f} NA1 {vs['i_na1_ua']:.3f} IQ {vs['i_iq_ua']:.3f} I(AVDD) {vs['iavdd_ma']:.3f}" if vs else ""),
              flush=True)
    bad = [r["run"] for r in rows if not r["done"]]
    print(f"{len(rows)} runs, not done: {bad if bad else 'none'}")


# ----------------------------------------------------------------------------------
# the bias block alone: AVDD swept down and up
# ----------------------------------------------------------------------------------
DC_VEC = ("i(v.xb.vib_gp)", "i(v.xb.vib_nt)", "i(v.xb.vib_na1)", "i(vmiq)", "i(vavdd)", "v(xb.gp)", "v(xb.g1)", "v(xb.sb)")
SB_KNEE = 0.3           # V: the start-up node counted as leaving its low level (XSU3, gate on SB, conducts from about 0.7 V)


def dc_deck(corner, temp, bias):
    """supply_r_quant.bias_deck (the quantizer bench with eeg_bias in the chip's state) with the block's 0 V probes in
    every variant, the BLN / BLP loads following AVDD (fixed sources would feed the block from its outputs when AVDD is
    below them), and AVDD swept down and up"""
    import supply_r_quant as Q
    SB, M = Q.SB, Q.S.bench()
    if SB.ORIG_NET is None:
        SB.ORIG_NET = M.net
    SB.STATE, SB.SIDES = "chip", "ds"
    SB.OUT = OUT                                           # the rewritten netlists go under this script's folder (runs/supply_r_bias is archived)
    deck = Q.bias_deck(corner, "none")
    inc = f".include {SB.ORIG_NET('eeg_bias')}\n"
    assert deck.count(inc) == 1 and deck.count(".temp 27\n") == 1 and re.search(r"^VAVDD AVDD 0 3.3$", deck, re.M)
    brm, bulk, _ = VARIANTS[bias]
    deck = deck.replace(inc, f".include {SB.bias_file(brm, bulk)}\n").replace(".temp 27\n", f".temp {temp:g}\n")
    bln, blp = f"VBLNL BLN 0 {SB.BLN_V}\n", f"VBLPL BLP 0 {SB.BLP_V}\n"
    assert deck.count(bln) == 1 and deck.count(blp) == 1
    deck = deck.replace(bln, f"VBLNL BLN BLNX 0\nBBLN BLNX 0 V = min({SB.BLN_V}, max(v(AVDD) - 0.2, 0))\n")
    deck = deck.replace(blp, f"VBLPL BLP BLPX 0\nBBLP BLPX 0 V = max(v(AVDD) - {3.3 - SB.BLP_V:.2f}, 0)\n")
    vec = " ".join(DC_VEC)
    return deck[:deck.index(".control")] + (f".control\nset noaskquit\ndc vavdd 3.6 0.6 -0.025\nwrdata down.csv {vec}\n"
                                            f"dc vavdd 0.6 3.6 0.025\nwrdata up.csv {vec}\nquit\n.endc\n.end\n")


def dc_row(dn, up):
    """the sweep's numbers: dn / up are wrdata tables (down: 3.6 -> 0.6 V, up: 0.6 -> 3.6 V), columns as DC_VEC"""
    import numpy as np
    assert dn.shape == up.shape and dn.shape[1] == 2 * len(DC_VEC) and len(dn) == 121, (dn.shape, up.shape)
    va = dn[::-1, 0]
    assert np.allclose(va, up[:, 0], atol=1e-9)
    col = lambda x, k: x[:, 2 * DC_VEC.index(k) + 1]
    igp, igp_up = col(dn, "i(v.xb.vib_gp)")[::-1], col(up, "i(v.xb.vib_gp)")
    at = lambda y, v: float(np.interp(v, va, y))
    i33 = at(igp, 3.3)
    alive = va[igp >= 0.5 * i33] if i33 > 0 else va[:0]
    dead_below = va[igp < 0.5 * i33]                          # the block is taken as on above the highest AVDD at which it carries less than half
    sb = col(dn, "v(xb.sb)")[::-1]
    on = va >= 2.0                                             # the start-up node while the block runs: low, held by XSU2
    knee = va[on & (sb > SB_KNEE)]
    fit = (va >= 2.0) & (va <= 3.3 + 1e-9)
    line = np.polyfit(va[fit], igp[fit], 1)
    dev = lambda v: at(igp, v) / float(np.polyval(line, v)) - 1
    return dict(igp_3v3_ua=i33 * 1e6, int_3v3_ua=at(col(dn, "i(v.xb.vib_nt)")[::-1], 3.3) * 1e6, ina1_3v3_ua=at(col(dn, "i(v.xb.vib_na1)")[::-1], 3.3) * 1e6,
                iq_3v3_ua=at(col(dn, "i(vmiq)")[::-1], 3.3) * 1e6, iavdd_3v3_ma=-at(col(dn, "i(vavdd)")[::-1], 3.3) * 1e3,
                avdd_half_v=float(dead_below.max()) + 0.025 if len(dead_below) else float(va.min()), alive_points=int(len(alive)),
                igp_3v0_ratio=at(igp, 3.0) / i33, igp_2v7_ratio=at(igp, 2.7) / i33, igp_3v6_ratio=at(igp, 3.6) / i33,
                updown_max_rel=float(np.max(np.abs(igp_up - igp)) / i33), updown_at_v=float(va[np.argmax(np.abs(igp_up - igp))]),
                sb_3v135_mv=at(sb, 3.135) * 1e3, sb_3v3_mv=at(sb, 3.3) * 1e3, sb_3v465_mv=at(sb, 3.465) * 1e3, sb_3v6_mv=at(sb, 3.6) * 1e3,
                sb_knee_v=float(knee.min()) if len(knee) else None,          # the lowest AVDD (2 V and up) at which SB is above SB_KNEE
                igp_dev_3v465=dev(3.465), igp_dev_3v6=dev(3.6))                # against the straight line through 2.0 to 3.3 V


def run_dc(corners, temps, force, variants=ALL3):
    sys.path.insert(0, HERE)
    import numpy as np
    out = []
    os.makedirs(os.path.join(OUT, "dc"), exist_ok=True)
    for corner in corners:
        for temp in temps:
            for bias in variants:
                d = os.path.join(OUT, "dc", f"{corner}_{temp:g}_{bias}")
                if force or not (os.path.exists(os.path.join(d, "down.csv")) and os.path.exists(os.path.join(d, "up.csv"))):
                    os.makedirs(d, exist_ok=True)
                    open(os.path.join(d, "tb.spice"), "w").write(dc_deck(corner, temp, bias))
                    for f in ("down.csv", "up.csv"):
                        if os.path.exists(os.path.join(d, f)):
                            os.replace(os.path.join(d, f), os.path.join(d, f + ".old"))
                    r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
                    open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
                row = dict(corner=corner, temp=temp, bias=bias)
                try:
                    row.update(dc_row(*(np.loadtxt(os.path.join(d, f)) for f in ("down.csv", "up.csv"))), ok=True)
                except Exception as e:                      # noqa: BLE001
                    row.update(ok=False, error=repr(e)[:200])
                out.append(row)
                print(row, flush=True)
    key = lambda r: (r["corner"], r["temp"])
    base = {key(r): r for r in out if r["bias"] == "none" and r["ok"]}
    for r in out:
        b = base.get(key(r))
        if b and r["ok"] and r["bias"] != "none":
            r["vs_none"] = {k: r[k] / b[k] for k in ("igp_3v3_ua", "int_3v3_ua", "ina1_3v3_ua", "iq_3v3_ua", "iavdd_3v3_ma")}
    json.dump(out, open(os.path.join(OUT, "dc_sweep.json"), "w"), indent=1)
    print(f"{len(out)} sweeps, failed: {[(r['corner'], r['temp'], r['bias']) for r in out if not r['ok']] or 'none'}")


def sb_probe(corner, temp, variants):
    """the start-up node's pull-down XSU2 (drain SB, gate G1) and the diode that makes G1 (XMN1): the levels of their
    source nodes in the rewritten netlist, AVDD from 3.6 V down to 3.0 V. The two sit on different ground groups of the
    block, so the drop of XSU2's group takes from its gate drive"""
    sys.path.insert(0, HERE)
    import numpy as np
    import supply_r_quant as Q
    out = []
    for bias in variants:
        deck = dc_deck(corner, temp, bias)
        net = open(re.search(r"^\.include (\S*eeg_bias\S*)$", deck, re.M).group(1)).read()
        su2, mn1 = set(), set()
        for ln in net.splitlines():
            t = ln.split()
            if t[:1] and t[0][:1] in "Xx" and len(t) > 5 and t[5] == "nfet_03v3":
                if t[2].upper() == "G1" and "SB" in (t[1].upper(), t[3].upper()):
                    su2 |= {x for x in (t[1], t[3]) if x.upper() != "SB"}
                if t[2].upper() == "G1" and "G1" in (t[1].upper(), t[3].upper()):
                    mn1 |= {x for x in (t[1], t[3]) if x.upper() != "G1"}
        assert len(su2) == 1 and mn1, (bias, su2, sorted(mn1)[:3])
        node = lambda n: "0" if n.upper() == "VSS" else f"v(xb.{n.lower()})"    # the block's VSS is the deck's node 0
        vec = ["v(xb.sb)", "v(xb.g1)", "i(v.xb.vib_gp)"] + [node(n) for n in (sorted(su2)[0], sorted(mn1)[0]) if n.upper() != "VSS"]
        d = os.path.join(OUT, "sbprobe", f"{corner}_{temp:g}_{bias}")
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "tb.spice"), "w").write(deck[:deck.index(".control")] + f".control\nset noaskquit\ndc vavdd 3.6 3.0 -0.045\nwrdata probe.csv {' '.join(vec)}\nquit\n.endc\n.end\n")
        r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
        open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
        x = np.loadtxt(os.path.join(d, "probe.csv"))
        col = lambda k: x[:, 2 * k + 1]
        lift = (col(3), col(4)) if len(vec) == 5 else (0 * x[:, 0], 0 * x[:, 0])
        for v in (3.6, 3.465, 3.3, 3.15):
            i = int(np.argmin(np.abs(x[:, 0] - v)))
            row = dict(corner=corner, temp=temp, bias=bias, avdd=float(x[i, 0]), sb_mv=float(col(0)[i]) * 1e3, g1_mv=float(col(1)[i]) * 1e3, igp_ua=float(col(2)[i]) * 1e6,
                       xsu2_source_mv=float(lift[0][i]) * 1e3, g1_diode_source_mv=float(lift[1][i]) * 1e3, xsu2_node=sorted(su2)[0], g1_diode_node=sorted(mn1)[0])
            row["xsu2_vgs_mv"] = row["g1_mv"] - row["xsu2_source_mv"]
            out.append(row)
            print(row, flush=True)
    json.dump(out, open(os.path.join(OUT, "sbprobe", f"sbprobe_{corner}_{temp:g}.json"), "w"), indent=1)


def sb_devices(corner, temp):
    """the two sides of the start-up node as single devices of the schematic (eeg_bias.spice: XSU1A / XSU1B, XSU2) on
    the PDK models: the pull-up's current against AVDD, and XSU2's current in saturation at the gate and source levels
    sb_probe read at 3.465 V. A diagnostic: it shows how much of XSU2's current the source's lift takes"""
    import afe_startup as A
    import numpy as np
    pr = json.load(open(os.path.join(OUT, "sbprobe", f"sbprobe_{corner}_{temp:g}.json")))
    lv = {r["bias"]: r for r in pr if abs(r["avdd"] - 3.465) < 1e-6}
    d = os.path.join(OUT, "sbprobe", f"devices_{corner}_{temp:g}")
    os.makedirs(d, exist_ok=True)
    deck = (f"* the start-up node's pull-up and pull-down alone ({corner}, {temp:g} C)\n" + A.head(corner, None, "lin", temp=temp) + f".temp {temp:g}\n"
            "VDD vdd 0 3.465\nVSB sb 0 0.3\nVIP sbx sb 0\nXSU1A sbm 0 vdd vdd pfet_03v3 W=1u L=50u nf=1 m=1\nXSU1B sbx 0 sbm vdd pfet_03v3 W=1u L=50u nf=1 m=1\n"
            "VG g1 0 0.8\nVS src 0 0\nVID sb idn 0\nXSU2 idn g1 src 0 nfet_03v3 W=10u L=1u nf=1 m=1\n"
            ".control\nset noaskquit\n"
            + "".join(f"alter vdd {v}\nop\nprint i(vip)\n" for v in (3.135, 3.3, 3.465, 3.6))
            + "alter vdd 3.465\n"
            + "".join(f"alter vg {r['g1_mv'] * 1e-3:.6f}\nalter vs {r['xsu2_source_mv'] * 1e-3:.6f}\nop\nprint i(vid)\n" for r in lv.values())
            + "quit\n.endc\n.end\n")
    open(os.path.join(d, "tb.spice"), "w").write(deck)
    r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
    open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
    up = [float(x) for x in re.findall(r"^i\(vip\) = (\S+)", r.stdout, re.M)]
    dn = [float(x) for x in re.findall(r"^i\(vid\) = (\S+)", r.stdout, re.M)]
    assert len(up) == 4 and len(dn) == len(lv), (len(up), len(dn), r.stdout[-400:])
    out = dict(corner=corner, temp=temp, pullup_ua={f"{v:g}": i * 1e6 for v, i in zip((3.135, 3.3, 3.465, 3.6), up)},
               xsu2_ua={b: i * 1e6 for b, i in zip(lv, dn)}, xsu2_vgs_mv={b: r_["xsu2_vgs_mv"] for b, r_ in lv.items()})
    json.dump(out, open(os.path.join(OUT, "sbprobe", f"sbdev_{corner}_{temp:g}.json"), "w"), indent=1)
    print(out, flush=True)
    return out


SBMC_V = (3.135, 3.3, 3.465, 3.6)


def sbmc_deck(seed, temp, bias, corner=None):
    """dc_deck with the model libraries of a Monte Carlo run, AVDD from 3.6 V down to 3.0 V. corner None: typical with
    afe_startup.head's seed (the PDK's statistical section, global process + per-device mismatch, resistors with
    mismatch). A corner: that corner's models with the per-device mismatch only (the PDK's MOSFET subcircuits carry
    it in every corner section: sw_stat_mismatch = 1, sw_stat_global stays 0)"""
    import afe_startup as A
    deck = dc_deck(corner or "typical", temp, bias)
    if corner is None:
        h0, h1 = A.head("typical", None, "lin", temp=27.0), A.head("typical", seed, "lin", temp=temp)
        assert deck.count(h0) == 1 and "sw_stat_mismatch=1" in h1 and f"seed={seed}\n" in h1
        deck = deck.replace(h0, h1)
    else:
        inc = f".include {A.P.PDK}/design.ngspice\n"
        assert deck.count(inc) == 1 and "sw_stat" not in deck
        deck = deck.replace(inc, inc + f".param sw_stat_mismatch=1\n.options seed={seed}\n")
    return deck[:deck.index(".control")] + f".control\nset noaskquit\ndc vavdd 3.6 3.0 -0.015\nwrdata sb.csv v(xb.sb) v(xb.g1) i(v.xb.vib_gp)\nquit\n.endc\n.end\n"


def sbmc_row(x):
    """x: the wrdata table of sbmc_deck (AVDD falling). SB and the reference current at SBMC_V, the lowest AVDD with SB
    above SB_KNEE"""
    import numpy as np
    assert x.shape[1] == 6 and len(x) == 41 and x[0, 0] > x[-1, 0], x.shape
    va, sb, igp = x[::-1, 0], x[::-1, 1], x[::-1, 5]
    knee = va[sb > SB_KNEE]
    at = lambda y, v: float(np.interp(v, va, y))
    r = {f"sb_{v:g}_mv": at(sb, v) * 1e3 for v in SBMC_V}
    r.update({f"igp_{v:g}_ua": at(igp, v) * 1e6 for v in SBMC_V})
    r.update(sb_knee_v=float(knee[0]) if len(knee) else None, igp_3v465_over_3v3=at(igp, 3.465) / at(igp, 3.3), igp_3v6_over_3v3=at(igp, 3.6) / at(igp, 3.3))
    return r


def run_sbmc(seeds, temps, variants, jobs, force, corner=None):
    """Monte Carlo of the start-up node while the block runs: one seed is one draw of the whole deck. The rewrite splits
    devices, so a seed is not the same die across the variants: the variants are compared as distributions"""
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor

    def one(job):
        seed, temp, bias = job
        d = os.path.join(OUT, "sbmc", f"mc{seed}_{temp:g}_{bias}" if corner is None else f"mm{corner}{seed}_{temp:g}_{bias}")
        if force or not os.path.exists(os.path.join(d, "sb.csv")):
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "tb.spice"), "w").write(decks[job])
            r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
            open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
        row = dict(seed=seed, temp=temp, bias=bias, corner=corner, ok=False)
        try:
            row.update(sbmc_row(np.loadtxt(os.path.join(d, "sb.csv"))), ok=True)
        except Exception as e:                                  # a run that did not converge leaves no table
            row["error"] = repr(e)[:200]
        print(time.strftime("%m/%d %H:%M:%S"), row, flush=True)
        return row

    for temp in temps:
        todo = [(s_, temp, b) for s_ in seeds for b in variants]
        decks = {j: sbmc_deck(*j, corner=corner) for j in todo}  # built one after another: the netlist rewrite is not thread-safe
        with ThreadPoolExecutor(jobs) as ex:
            rows = list(ex.map(one, todo))
        json.dump(rows, open(os.path.join(OUT, "sbmc", f"sbmc_{temp:g}.json" if corner is None else f"sbmm_{corner}_{temp:g}.json"), "w"), indent=1)
        print(f"{temp:g} C: {len(rows)} runs, failed: {[(r['seed'], r['bias']) for r in rows if not r['ok']] or 'none'}", flush=True)


# ----------------------------------------------------------------------------------
def selftest():
    import numpy as np
    import types
    A = patched("high")
    a = types.SimpleNamespace(variant="pex", chip="fill", vin=0.0, dac_mag=None, rafe=list(A.RAFE), sine=0.0, fsig=2000.0, t_afe=5e-3, t_reset=4.8e-3, t_write=20e-6,
                              ibias=3, ibias_reset=3, btrim_p=1, btrim_n=0, tstop=0.01, tmax=1e-7, corner="typical", moscap="lin", mim_a=1.41, res_a=3.0, temp=27.0,
                              cvcm=1e-8, vdd=3.3, tramp=1e-3, iadc=A.IADC, cm=None, fcm=50.0, t_cm=2.5e-3, cm_ramp=2e-3, zp="100", zn="100", rip=None, rip_mv=10.0,
                              rip_f=list(A.RIP_F), t_rip=2.5e-3, rip_ramp=2e-3, range=None)
    high = A.deck(a, "power", None)
    assert "LBA_" in high and "LSA_" in high and "LTD_" in high and "LTS_" in high, "networks missing"
    assert all(f"VIB_{n.upper()} " in high for n in PROBES), "probes missing"
    assert all(f"i(v.xb.vib_{n})" in high for n in PROBES) and "v(xb.sb)" in high, "saves missing"
    assert ".temp 27.0" in high and "VCIB" not in high
    # the reset codes on the block's pins: IB1 = IB0 = 1, BP = 01, BN = 00
    for pin, lvl in (("IB1", "ONE"), ("IB0", "ONE"), ("BP1", "ZERO"), ("BP0", "ONE"), ("BN1", "ZERO"), ("BN0", "ZERO")):
        assert f"B{pin} {pin} 0 V=v(DVSSC)+v(DVDDC,DVSSC)*v({lvl})\n" in high, (pin, lvl)
    n_r = len(re.findall(r"^R(LBA|LBB|LS[A-F]|LTD|LTS)_", high, re.M))
    print(f"deck (high): {len(high.splitlines())} lines, {n_r} network resistors")
    assert n_r > 50
    # report on synthetic curves: SB falls at 0.6 ms (AVDD 1.98 V), the reference current overshoots 1.2 x and settles
    t = np.linspace(0, 10e-3, 10001)
    avdd = np.clip(t / 1e-3, 0, 1) * 3.3
    x = np.clip(t - 0.6e-3, 0, None)
    ig = 10e-6 * (1 - np.exp(-x / 0.2e-3) * np.cos(2 * np.pi * x / 1e-3))            # a damped ring: the first peak near 1.08 x
    z = np.zeros_like(t)
    v = {"avdd_bias": avdd, "avss_bias": z, "vbn_afe": 0.8 * ig / 10e-6, "avss_afei": z, "sb": np.where(t < 0.6e-3, avdd, 0.01), "vbn_bias": 0.8 * ig / 10e-6, "g1": z + 0.7,
         "gp": avdd - 0.9, "iavdd": z - 0.02, "vcm_afe": z + 1.65, "vrefp_adc": z + 1.9, "vrefn_adc": z + 1.4, "bln_afe": z + 1.17, "avdd_afei": avdd, "blp_afe": avdd - 1.2,
         "opi": z, "oni": z}
    for n in PROBES:
        v[f"i.xb.vib_{n}"] = ig
    r = measures(t, v, 0.01, 1e-3)
    assert abs(r["t_sb_off_ms"] - 0.6) < 2e-3 and abs(r["avdd_at_sb_off"] - 1.98) < 0.01, r
    peak = float(ig.max() / 10e-6)
    assert abs(r["i_gp_overshoot"] - peak) < 1e-6 and 1.05 < peak < 1.4, (r["i_gp_overshoot"], peak)
    k = np.nonzero(np.abs(ig - 10e-6) >= 1e-7)[0][-1]
    assert abs(r["t_igp_1pct_ms"] - t[k + 1] * 1e3) < 1e-9 and abs(r["vbn_afe_mv"] - 800) < 0.01 and abs(r["i_gp_ua"] - 10) < 1e-4, r
    # a block that never starts: SB stays at AVDD, no current
    v2 = dict(v) | {"sb": avdd.copy()} | {f"i.xb.vib_{n}": z for n in PROBES} | {"vbn_afe": z, "vbn_bias": z}
    r2 = measures(t, v2, 0.01, 1e-3)
    assert not np.isfinite(r2["t_sb_off_ms"]) and r2["sb_end_mv"] > 3000 and r2["i_gp_ua"] == 0, r2
    # the sweep's numbers on synthetic tables: on above 1.5 V, flat above 2 V; a second state between 1.5 and 2.0 V on the way up
    va = np.round(3.6 - 0.025 * np.arange(121), 6)
    cur = lambda x: 10e-6 * np.clip((x - 1.5) / 0.5, 0, 1)
    tab = lambda x, y: np.column_stack([np.column_stack([x, y if k == 0 else np.zeros_like(x)]) for k in range(len(DC_VEC))])
    r3 = dc_row(tab(va, cur(va)), tab(va[::-1], cur(va[::-1])))
    assert abs(r3["igp_3v3_ua"] - 10) < 1e-9 and abs(r3["avdd_half_v"] - 1.75) < 1e-9 and r3["updown_max_rel"] == 0 and abs(r3["igp_2v7_ratio"] - 1) < 1e-12, r3
    stuck = np.where(va[::-1] < 2.0, 0.0, cur(va[::-1]))
    r4 = dc_row(tab(va, cur(va)), tab(va[::-1], stuck))
    assert abs(r4["updown_max_rel"] - cur(1.975) / 10e-6) < 1e-9 and abs(r4["updown_at_v"] - 1.975) < 1e-9, r4
    assert r3["sb_knee_v"] is None and abs(r3["igp_dev_3v6"]) < 1e-9, r3
    # the start-up node: low up to 3.5 V, then rising 4 mV per mV, with the current 2 % up at 3.6 V
    sbv = lambda x: 0.02 + 4.0 * np.clip(x - 3.5, 0, None)
    t5 = tab(va, cur(va) * (1 + 0.2 * np.clip(va - 3.5, 0, None)))
    t5[:, 2 * DC_VEC.index("v(xb.sb)") + 1] = sbv(va)
    r5 = dc_row(t5, t5[::-1])
    assert abs(r5["sb_knee_v"] - 3.575) < 1e-9 and abs(r5["sb_3v6_mv"] - 420) < 1e-6 and abs(r5["sb_3v465_mv"] - 20) < 1e-6, r5
    assert abs(r5["igp_dev_3v6"] - 0.02) < 1e-9 and abs(r5["igp_dev_3v465"]) < 1e-9, r5
    # the Monte Carlo row on a synthetic table: SB 20 mV up to 3.48 V and 500 mV from 3.495 V, the current 1 % per 0.3 V and 5 % more above the step
    vm = np.round(3.6 - 0.015 * np.arange(41), 6)
    sbm = np.where(vm > 3.49, 0.5, 0.02)
    im = 10e-6 * (1 + (vm - 3.3) / 30) * np.where(vm > 3.49, 1.05, 1.0)
    tm = np.column_stack([vm, sbm, vm, sbm * 0 + 0.8, vm, im])
    r6 = sbmc_row(tm)
    assert abs(r6["sb_knee_v"] - 3.495) < 1e-9 and abs(r6["sb_3.465_mv"] - 20) < 1e-9 and abs(r6["sb_3.6_mv"] - 500) < 1e-9, r6
    assert abs(r6["igp_3v465_over_3v3"] - (1 + 0.165 / 30)) < 1e-12 and abs(r6["igp_3v6_over_3v3"] - 1.01 * 1.05) < 1e-12 and abs(r6["igp_3.3_ua"] - 10) < 1e-9, r6
    assert sbmc_row(np.column_stack([vm, sbm * 0 + 0.02, vm, sbm, vm, im]))["sb_knee_v"] is None      # SB low everywhere: no knee
    try:
        sbmc_row(tm[::-1])                                                                              # AVDD rising: not this deck's table
        raise SystemExit("selftest: a rising table was read")
    except AssertionError:
        pass
    print("selftest passed: the high deck has the networks, the probes and the reset codes; the report reads a start at 0.6 ms with its overshoot and flags a block that stays off; "
          "the sweep's numbers match hand values, a second state on the way up shows as a difference, and a start-up node that leaves its low level is read with its AVDD; "
          "the Monte Carlo row reads the knee, SB and the current ratios of a synthetic table and refuses a rising one")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "dc", "sbprobe", "sbmc", "selftest"])
    ap.add_argument("set", nargs="?", choices=list(SETS))
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--temps", type=float, nargs="+", default=[-40.0, 27.0, 85.0, 125.0])
    ap.add_argument("--corners", nargs="+", default=list(CORNERS))
    ap.add_argument("--variants", nargs="+", default=list(ALL3), choices=["none", "nominal", "high", "hot", "cold"])
    ap.add_argument("--seeds", type=int, default=50, help="sbmc: Monte Carlo seeds 1 to this number")
    ap.add_argument("--mismatch-corner", choices=list(CORNERS), help="sbmc: this corner's models with per-device mismatch only")
    a = ap.parse_args()
    if a.cmd == "run":
        assert a.set, "run needs a set"
        run_set(a.set, a.jobs, a.force)
    elif a.cmd == "report":
        report()
    elif a.cmd == "dc":
        run_dc(a.corners, a.temps, a.force, tuple(a.variants))
    elif a.cmd == "sbmc":
        run_sbmc(range(1, a.seeds + 1), a.temps, tuple(a.variants), a.jobs, a.force, a.mismatch_corner)
    elif a.cmd == "sbprobe":
        for c in a.corners:
            for t in a.temps:
                sb_probe(c, t, tuple(a.variants))
                sb_devices(c, t)
    else:
        selftest()


if __name__ == "__main__":
    if sys.argv[1:2] == ["_one"]:
        one_run(sys.argv[2], sys.argv[3:])
    else:
        main()
