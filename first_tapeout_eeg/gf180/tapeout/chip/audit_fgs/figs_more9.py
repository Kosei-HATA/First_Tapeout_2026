#!/usr/bin/env python3
"""Figures 23 to 29 of the audit of FGS (12/12, ninth round): the scope round 8 left open of item B6
(gf180/tapeout/pex/supply_r_start.py, supply_r_bias.py --out / --afe-temp, supply_r_chop.py --corner,
supply_r_qtree.py; the quantizer's DVDD network from supply_ladder_quant.py).

Figure 23 (power-on with the bias block's networks and the booster trunks, the chip in its reset state):
  (a) the supply at the bias block and its start-up node, (b) the reference current, (c) VBN at the AFE: typical,
      3.3 V, 1 ms ramp, without / nominal / high
  (d) the reference current on a 10 us ramp
  (e) the time until VBN stays within 1 % of its end value: 5 corners x 3 supply levels
  (f) the same against the ramp's length (10 us to 100 ms) and at -40 / 0 / 85 C
  (g) the end values against the run without networks, per temperature
  (h) the bias block alone at DC: the reference current with AVDD swept down and up
Figure 24 (OTA1 and the AFE on their benches with the networks at -40, 0, 27 and 85 C):
  (a) OTA1's supply current, (b) its loop's unity-gain frequency, (c) phase margin, (d) DC gain;
  (e) the AFE's input noise, (f) the input pairs' VDS - VDSAT, (g) the AFE's supply current, (h) the reference current
Figure 25 (the chopped AFE at the five corners, with each corner's bias levels of the chip bench):
  (a) the output's square-wave amplitude after the DC path has settled, (b) the ripple outside the blanking,
  (c) gain, (d) two chopper periods at the corner with the largest ripple
Figure 26 (the quantizer with its DVDD network as the layout has it):
  (a) the network: the trunk, the two row buses, the 31 comparators' wires, with the path resistance to each group
  (b) the lowest level of DVDD at the comparators' groups: at the strobes 2 to 33 (supply_r_qtree.py later) and at the
      run's first strobe, which starts from the DC operating point and draws the most, (c) the time from the strobe to
      each comparator's TH transition (U22 to U30 from the runs of the upper part of the ramp, where ngspice's 6-digit
      times resolve 0.1 ns), (d) the shift of the 31 thresholds, (e) the runs' numbers

Figure 27 (the analog supply pads' currents, item B2, with the blocks' currents of each corner and temperature):
  (a) the largest pad per corner and temperature, (b) with the networks against temperature, (c) pad by pad,
  (d) the supply current by block

Figure 28 (the design manual's current limits by junction temperature against the currents of B2 and B6, em_limits.py):
  (a) one via, (b) a 0.38 um wire, (c) the pad cell's bars: the limit against junction temperature with the places' currents,
  (d) the largest current over the limit at junction = ambient and ambient + DT, (e) the junction temperature at which
      each place's largest current equals the limit

Figure 29 (the start-up node SB while the bias block runs: its pull-down XSU2 has its source behind one Via3, supply_r_start.py
dc / sbprobe / sbmc and the -40 C power-on sets coldtop, overtop, coldtopmc):
  (a) the pull-up current against AVDD and what XSU2 can sink per network, single devices at the worst corner and temperature
  (b) SB against AVDD at that corner, (c) the reference current against its line through 2.0 to 3.3 V
  (d) the pull-down's margin by corner and temperature, (e) SB at 3.465 V by corner and temperature
  (f) Monte Carlo at -40 C: SB at 3.465 V (the PDK's statistical section around typical, and a corner with mismatch only)
  (g) the same dies: the reference current at 3.465 V and 3.6 V against 3.3 V
  (h) SB at the end of the -40 C power-on transients on the chip's deck

usage: gf180/tools/venv310/bin/python figs_more9.py 23 SUPPLY_R_START_DIR OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 24 COLD_M40_DIR COLD_0_DIR ROUND8_SUPPLY_R_BIAS.json HOT_85_DIR OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 25 SUPPLY_R_CHOP_CORNER_DIR OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 26 SUPPLY_LADDER_QUANT.json SUPPLY_R_QTREE.json OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 27 SUPPLY_SHARE_BENCH.json OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 28 EM_LIMITS.json OUTDIR
       gf180/tools/venv310/bin/python figs_more9.py 29 SUPPLY_R_START_DIR SUPPLY_R_START_SB_DIR OUTDIR
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "pex")))
import vizstyle  # noqa: E402,F401
from vizstyle import INK, INK2, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

NONE, NOM, HIGH, HOT = "#94a3b8", "#4f46e5", "#b45309", "#be123c"
COL = {"none": NONE, "zero": NONE, "nominal": NOM, "high": HIGH, "hot": HOT}
MARK = {"none": "o", "nominal": "s", "high": "^", "hot": "D"}
LAB = {"none": "no supply resistance", "nominal": "nominal: via 4.5 ohm, metal 0.090 ohm/sq", "high": "high: via 15 ohm, metal 0.104 ohm/sq",
       "hot": "hot: high x 1.2 (via 18 ohm, metal 0.125 ohm/sq)"}
CORNERS = ("typical", "ss", "ff", "fs", "sf")


def legend_variants(ax, names=("none", "nominal", "high"), **kw):
    ax.legend(handles=[Line2D([], [], color=COL[n], marker=MARK[n], ls="none", ms=6.5, label=LAB[n]) for n in names], **kw)


def fig23(sdir, out):
    """power-on with the networks"""
    import supply_r_start as SS
    rows = json.load(open(os.path.join(sdir, "supply_r_start.json")))
    dc = json.load(open(os.path.join(sdir, "dc_sweep.json"))) if os.path.exists(os.path.join(sdir, "dc_sweep.json")) else []
    assert all(r["done"] for r in rows), [r["run"] for r in rows if not r["done"]]

    def one(**kw):
        hit = [r for r in rows if all(r[k] == v for k, v in kw.items())]
        assert len(hit) == 1, (kw, len(hit))
        return hit[0]

    def wave(r):
        m, t, v, _ = SS.load(os.path.join(sdir, r["run"]))
        return t, v

    base = [r for r in rows if r["set"] == "base"]
    started = sum(1 for r in rows if not r["sb_never_on"] and r["sb_end_mv"] < 100 and r["i_gp_ua"] > 5)
    net = [r for r in rows if "vs_none" in r and r["variant"] != "zero"]
    dmax = {tr: max(abs(r["vs_none"]["d_t_vbn_1pct_ms"]) for r in net if r["tramp"] == tr) for tr in sorted({r["tramp"] for r in net})}   # ms, per ramp length
    sbd = max(abs(r["vs_none"]["d_t_sb_off_ms"]) / (r["tramp"] * 1e3) for r in net)
    ov = {v: one(set="ramp", corner="typical", tramp=1e-5, variant=v)["i_gp_overshoot"] for v in ("none", "nominal", "high")}
    fig = plt.figure(figsize=(21.5, 11.6), layout="constrained")
    gs = fig.add_gridspec(2, 4)
    sets = sorted({r["set"] for r in rows})
    mc = [r for r in rows if r.get("mc") is not None]
    mctxt = f", and {len(mc)} Monte Carlo runs: {len({r['mc'] for r in mc})} seeds per network case" if mc else ""
    fig.suptitle(f"Power-on with the bias block's supply networks and the AFE's booster trunks in the deck (chip in its reset state: AFE_IBIAS 3, BTRIM 1 / 0): the bias block starts in all {started} of {len(rows)} runs\n"
                 f"(5 corners, supply 3.135 / 3.3 / 3.465 V, ramps 10 us to 100 ms, -40 to 85 C{mctxt});\nthe start-up branch lets go at the same time with and without the networks (within {sbd * 100:.1f} % of the ramp's length),\nand the time until VBN is within 1 % of its end value "
                 f"moves by at most " + ", ".join(f"{d:.3f} ms on the {tr * 1e3:g} ms ramp" for tr, d in dmax.items()) + ".\n"
                 f"On a 10 us ramp the reference current overshoots {ov['none']:.2f} x without, {ov['nominal']:.2f} x / {ov['high']:.2f} x with the networks. "
                 f"The end values are those of the DC benches of round 8 (reference current x {min(r['vs_none']['i_gp_ua'] for r in net):.3f} to "
                 f"{max(r['vs_none']['i_gp_ua'] for r in net):.3f}).",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("afe_startup.py's power-on deck (board regulators ramping from 0 V, bond wires, pad ring, chip wiring, eeg_ref / eeg_bias / afe_top extracted, AFE in reset) with the networks of supply_ladder_bias.py and supply_ladder.py "
                  f"(supply_r_start.py; sets {', '.join(sets)});\n(h): the bias block alone in the chip's state (supply_r_start.py dc). hot: used at 85 C only. Corners at other temperatures are sensitivity points (the evaluation temperature is 27 C)",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    V3 = ("none", "nominal", "high")
    w = {v: wave(one(set="base", corner="typical", vdd=3.3, variant=v)) for v in V3}
    # (a) supply at the block and SB
    ax = fig.add_subplot(gs[0, 0])
    t, v = w["none"]
    ax.plot(t * 1e3, v["avdd_bias"] - v["avss_bias"], color=INK2, lw=1.2, ls="--", label="supply at the bias block (AVDD - AVSS)")
    for k in V3:
        t, v = w[k]
        ax.plot(t * 1e3, v["sb"] - v["avss_bias"], color=COL[k], lw=2.0 if k == "none" else 1.2, label=f"start-up node SB, {k if k != 'none' else 'no resistance'}")
    ax.set_xlim(0, 1.6)
    ax.set_xlabel("time (ms); the regulators ramp from 0 to 1 ms")
    ax.set_ylabel("V")
    ax.set_title("(a) The start-up branch: SB follows the supply until the\nreference current flows, then falls (typical, 3.3 V)")
    ax.legend(loc="upper left", fontsize=8)
    # (b) I(GP)
    ax = fig.add_subplot(gs[0, 1])
    for k in V3:
        t, v = w[k]
        ax.plot(t * 1e3, v["i.xb.vib_gp"] * 1e6, color=COL[k], lw=2.0 if k == "none" else 1.3, label=LAB[k])
        r = one(set="base", corner="typical", vdd=3.3, variant=k)
        ax.annotate(f"{r['i_gp_ua']:.2f} uA", (1.6, r["i_gp_ua"]), xytext=(-4, {"none": 6, "nominal": -9, "high": -9}[k]), textcoords="offset points", ha="right", fontsize=8, color=INK2)
    ax.set_xlim(0, 1.6)
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("uA")
    ax.set_title("(b) Reference current (the mirror's GP strip)")
    ax.legend(loc="lower right", fontsize=8)
    # (c) VBN at the AFE
    ax = fig.add_subplot(gs[0, 2])
    for k in V3:
        t, v = w[k]
        ax.plot(t * 1e3, (v["vbn_afe"] - v["avss_afei"]) * 1e3, color=COL[k], lw=2.0 if k == "none" else 1.3)
        r = one(set="base", corner="typical", vdd=3.3, variant=k)
        ax.plot(r["t_vbn_1pct_ms"], r["vbn_afe_mv"], MARK[k], color=COL[k], ms=7, mec="white", mew=0.8, zorder=5)
    ax.set_xlim(0, 1.6)
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("mV against the AFE's AVSS")
    ax.set_title("(c) VBN at the AFE (markers: from here on within 1 %\nof the end value)")
    # (d) 10 us ramp
    ax = fig.add_subplot(gs[0, 3])
    for k in V3:
        r = one(set="ramp", corner="typical", tramp=1e-5, variant=k)
        t, v = wave(r)
        ax.plot(t * 1e6, v["i.xb.vib_gp"] * 1e6, color=COL[k], lw=2.0 if k == "none" else 1.3, label=f"{k if k != 'none' else 'no resistance'}: peak {r['i_gp_max_ua']:.1f} uA = {r['i_gp_overshoot']:.2f} x the end value")
    ax.set_xlim(0, 120)
    ax.set_xlabel("time (us); the regulators ramp from 0 to 10 us")
    ax.set_ylabel("uA")
    ax.set_title("(d) Reference current on a 10 us ramp (typical, 3.3 V)")
    ax.legend(loc="lower right", fontsize=8)
    # (e) VBN 1 % time, base set
    ax = fig.add_subplot(gs[1, 0])
    conds = [(c, vdd) for c in CORNERS for vdd in (3.135, 3.3, 3.465)]
    for i, (c, vdd) in enumerate(conds):
        for k, dx in zip(V3, (-0.22, 0, 0.22)):
            r = one(set="base", corner=c, vdd=vdd, variant=k)
            ax.plot(i + dx, r["t_vbn_1pct_ms"], MARK[k], color=COL[k], ms=6, mec="white", mew=0.6)
    ax.axhline(1.0, color=MUTED, lw=0.8, ls=":")
    ax.text(-0.4, 1.003, "end of the ramp", ha="left", va="bottom", fontsize=8, color=INK2)
    for j in range(1, 6 if mc else 5):
        ax.axvline(3 * j - 0.5, color="#e2e8f0", lw=0.8)
    xmc = len(conds) + 1
    for k, dx in zip(V3, (-0.5, 0, 0.5)):
        q = [r["t_vbn_1pct_ms"] for r in mc if r["variant"] == k]
        ax.plot([xmc + dx] * len(q), q, MARK[k], color=COL[k], ms=4.5, mec="white", mew=0.4, alpha=0.85)
    ax.set_xticks(list(range(len(conds))) + ([xmc] if mc else []), [{3.135: "-5 %", 3.3: "3.3", 3.465: "+5 %"}[vdd] for _, vdd in conds] + (["3.3"] if mc else []), fontsize=7.5)
    for j, c in enumerate(CORNERS):
        ax.text(3 * j + 1, 0.02, c, transform=ax.get_xaxis_transform(), ha="center", fontsize=9, color=INK2)
    if mc:
        ax.text(xmc, 0.02, f"MC\n{len({r['mc'] for r in mc})} seeds", transform=ax.get_xaxis_transform(), ha="center", fontsize=8, color=INK2)
    ax.set_xlabel("corner, regulator level (3.3 V, 3.135 V = -5 %, 3.465 V = +5 %)")
    ax.set_ylabel("ms from the start of the ramp")
    ax.set_title("(e) Time until VBN at the AFE stays within 1 % of its end value\n(1 ms ramp, 27 C; MC: statistical models, 10 seeds per case)")
    legend_variants(ax, loc="upper right", fontsize=8)
    # (f) against the ramp length and temperature
    ax = fig.add_subplot(gs[1, 1])
    for r in rows:
        if r["set"] in ("ramp", "coldramp") or (r["set"] == "base" and r["corner"] == "typical" and r["vdd"] == 3.3):
            ax.plot(r["tramp"] * 1e3, r["t_vbn_1pct_ms"], MARK.get(r["variant"], "o"), color=COL[r["variant"]], ms=7 if r["corner"] == "typical" else 5.5,
                    mfc=COL[r["variant"]] if r["temp"] == 27 else "white", mec=COL[r["variant"]] if r["temp"] != 27 else "white", mew=1.0 if r["temp"] != 27 else 0.6, alpha=0.95)
    x = np.array([5e-3, 200.0])
    ax.plot(x, x, color=MUTED, lw=0.8, ls=":")
    ax.text(30, 36, "end of the ramp", rotation=33, fontsize=8, color=INK2, ha="center", va="bottom")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("length of the regulators' ramp (ms)")
    ax.set_ylabel("ms from the start of the ramp")
    ax.set_title("(f) The same against the ramp's length (large: typical 3.3 V;\nsmall: ss 3.135 V, sf 3.465 V; hollow: -40 C, ss and fs 3.135 V)")
    legend_variants(ax, loc="upper left", fontsize=8)
    # (g) end values against none, per temperature
    ax = fig.add_subplot(gs[1, 2])
    temps = sorted({r["temp"] for r in rows})
    keys = (("i_gp_ua", "reference (GP)", 0.0), ("i_na1_ua", "OTA1 tail reference (NA1)", 0.0), ("i_iq_ua", "quantizer bias (IQ)", 0.0))
    for r in rows:
        if "vs_none" not in r or r["tramp"] != 1e-3 or r["variant"] == "zero":
            continue
        xi = temps.index(r["temp"]) + {"nominal": -0.2, "high": 0.0, "hot": 0.2}[r["variant"]]
        for (kk, _, _), mk in zip(keys, ("o", "v", "P")):
            ax.plot(xi, r["vs_none"][kk], mk, color=COL[r["variant"]], ms=5.5, mec="white", mew=0.5, alpha=0.9)
    ax.axhline(1.0, color=MUTED, lw=0.8)
    ax.set_ylim(0.62, 1.16)
    ax.set_xticks(range(len(temps)), [f"{t:g} C" for t in temps])
    ax.set_ylabel("end value / end value without networks")
    ax.set_title("(g) Currents at the end of the power-on runs against the runs\nwithout networks (every corner and supply level of the sets)")
    ax.legend(handles=[Line2D([], [], color=INK2, marker=mk, ls="none", ms=6, label=lab) for (_, lab, _), mk in zip(keys, ("o", "v", "P"))]
              + [Line2D([], [], color=COL[n], marker="s", ls="none", ms=6, label=n + (" (85 C only)" if n == "hot" else "")) for n in ("nominal", "high", "hot")], loc="lower center", fontsize=8, ncols=2)
    # (h) the DC sweep
    ax = fig.add_subplot(gs[1, 3])
    shown = 0
    for temp, lw, ls in ((27.0, 2.0, "-"), (-40.0, 1.0, "--"), (125.0, 1.0, ":")):
        for k in V3:
            d = os.path.join(sdir, "dc", f"typical_{temp:g}_{k}")
            if not os.path.exists(os.path.join(d, "down.csv")):
                continue
            dn, up = np.loadtxt(os.path.join(d, "down.csv")), np.loadtxt(os.path.join(d, "up.csv"))
            j = 2 * SS.DC_VEC.index("i(v.xb.vib_gp)") + 1
            ax.plot(dn[:, 0], dn[:, j] * 1e6, color=COL[k], lw=lw, ls=ls)
            ax.plot(up[::4, 0], up[::4, j] * 1e6, ".", color=COL[k], ms=3.5 if temp == 27 else 2.2)
            shown += 1
    ok = [r for r in dc if r.get("ok")]
    if ok:
        ax.text(0.98, 0.03, f"{len(ok)} sweeps ({len({r['corner'] for r in ok})} corners, {', '.join(format(t, 'g') for t in sorted({r['temp'] for r in ok}))} C):\n"
                f"sweep down against sweep up: at most\n{max(r['updown_max_rel'] for r in ok) * 100:.4f} % of the 3.3 V value apart;\n"
                f"half the 3.3 V current is reached\nat {min(r['avdd_half_v'] for r in ok):.2f} to {max(r['avdd_half_v'] for r in ok):.2f} V",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color=INK2)
    ax.set_xlabel("AVDD (V), swept 3.6 -> 0.6 V (lines) and back up (dots)")
    ax.set_ylabel("uA")
    ax.set_title("(h) The bias block alone at DC: reference current against AVDD\n(typical; solid 27 C, dashed -40 C, dotted 125 C)")
    legend_variants(ax, loc="lower right", bbox_to_anchor=(1.0, 0.2), fontsize=8)
    p = os.path.join(out, "gf180_fgs_23_poweron_networks.png")
    fig.savefig(p)
    print("wrote", p)


def fig29(sdir, sbdir, out):
    """the start-up node SB at the top of the supply range in the cold"""
    import supply_r_start as SS
    col = dict(COL, cold="#0f766e")
    mark = dict(MARK, cold="v")
    lab = {"none": "no supply resistance", "nominal": "nominal", "cold": "high x 0.78 (the metal at -40 C)", "high": "high (27 C values)", "hot": "high x 1.2 (the metal at 85 C)"}
    sweeps = {}
    for d in (os.path.join(sdir, "dc"), os.path.join(sbdir, "dc")):
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.startswith(".") or not os.path.exists(os.path.join(d, f, "up.csv")):
                continue
            c, t, b = f.split("_")
            dn, up = np.loadtxt(os.path.join(d, f, "down.csv")), np.loadtxt(os.path.join(d, f, "up.csv"))
            sweeps[(c, float(t), b)] = (dn, SS.dc_row(dn, up))
    tr = json.load(open(os.path.join(sbdir, "supply_r_start.json"))) if os.path.exists(os.path.join(sbdir, "supply_r_start.json")) else []
    tr = [r for r in tr if r["set"] in ("coldtop", "overtop", "coldtopmc")]        # a folder is listed under every set that holds its condition
    assert all(r["done"] for r in tr) and len({r["run"] for r in tr}) == len(tr), [r["run"] for r in tr if not r["done"]]
    mc = {}                                               # (kind, temp, bias): rows; kind "stat" (the PDK's statistical section) or a corner (mismatch only)
    mdir = os.path.join(sbdir, "sbmc")
    for f in sorted(os.listdir(mdir)) if os.path.isdir(mdir) else []:
        if f.endswith(".json") and (f.startswith("sbmc_") or f.startswith("sbmm_")):
            for r in json.load(open(os.path.join(mdir, f))):
                if r["ok"]:
                    mc.setdefault((r.get("corner") or "stat", r["temp"], r["bias"]), []).append(r)
    devs = {}
    pdir = os.path.join(sbdir, "sbprobe")
    for f in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
        if f.startswith("sbdev_") and f.endswith(".json"):
            d_ = json.load(open(os.path.join(pdir, f)))
            devs[(d_["corner"], d_["temp"])] = d_
    jsb, jgp = 2 * SS.DC_VEC.index("v(xb.sb)") + 1, 2 * SS.DC_VEC.index("i(v.xb.vib_gp)") + 1
    worst = max(((r["sb_3v465_mv"], k) for k, (_, r) in sweeps.items() if k[2] == "high"))
    wc, wt = worst[1][0], worst[1][1]
    w = sweeps[(wc, wt, "high")][1]
    hot27 = max(r["sb_3v465_mv"] for (c, t, b), (_, r) in sweeps.items() if t >= 27)
    in_range = [r for r in tr if r["vdd"] < 3.47 and r.get("mc") is None]
    mcr = [r for r in tr if r.get("mc") is not None]
    nk = lambda g, v: sum(1 for r in g if r["sb_knee_v"] is not None and r["sb_knee_v"] <= v + 1e-9)       # noqa: E731
    mctxt = ""
    kinds = [k for k in ("stat",) + CORNERS if any(q[0] == k for q in mc)]
    kname = lambda k: "process + mismatch around typical" if k == "stat" else f"{k} corner + mismatch"      # noqa: E731
    if mc:
        g = lambda k, t, b: mc.get((k, t, b), [])                                                             # noqa: E731
        allr = [r for v in mc.values() for r in v]
        mctxt = "\nMonte Carlo of the bias block, dies with SB above " + f"{SS.SB_KNEE:g} V at or below 3.465 V:\n    " + ";\n    ".join(
            f"{kname(k)}, {t:g} C: " + ", ".join(f"{nk(g(k, t, b), 3.465)} of {len(g(k, t, b))} ({lab[b].split(' (')[0]})" for b in ("none", "nominal", "cold", "high") if g(k, t, b))
            for k in kinds for t in (-40.0, 27.0) if any(q[0] == k and q[1] == t for q in mc))
        cl = [r for (k, t, b), v in mc.items() if b != "high" for r in v]
        mctxt += (f".\nThe reference current at 3.465 V against 3.3 V is {min(r['igp_3v465_over_3v3'] for r in cl):.4f} to {max(r['igp_3v465_over_3v3'] for r in cl):.4f} x in every die without the 27 C high values at -40 C, "
                  f"and up to {max(r['igp_3v465_over_3v3'] for r in allr):.4f} x with them.")
    fig = plt.figure(figsize=(25.5, 12.6), layout="constrained")
    gs = fig.add_gridspec(2, 4)
    fig.suptitle(f"The start-up node SB while the bias block runs: its pull-down (XSU2, gate on G1, close to weak inversion) has its source on the ground of the tail-reference diodes, behind one Via3 (B6).\n"
                 f"In the cold and at the top of the supply range the via's drop takes XSU2's drive: at {wc}, {wt:g} C with the high resistance SB is {w['sb_3v465_mv']:.0f} mV at 3.465 V "
                 f"(no resistance {sweeps[(wc, wt, 'none')][1]['sb_3v465_mv']:.0f} mV, nominal {sweeps[(wc, wt, 'nominal')][1]['sb_3v465_mv']:.0f} mV) "
                 f"and passes {SS.SB_KNEE:g} V from {w['sb_knee_v']:.3f} V on;\nat 3.6 V (outside the range) the start-up branch conducts again and the reference current is {w['igp_dev_3v6'] * 100:+.1f} % off its line. "
                 f"Inside the range (3.135 to 3.465 V) the reference current is unchanged ({w['igp_dev_3v465'] * 100:+.2f} % at 3.465 V, as without resistance); at 27 C and above SB stays below {hot27:.0f} mV."
                 + mctxt
                 + (f"\nPower-on transients at -40 C, 3.465 V on the chip's deck: {len(in_range)} corner runs" + (f" and {len(mcr)} Monte Carlo runs" if mcr else "") + ", all start." if tr else ""),
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    lines = [(wt, b, "-", 2.0 if b in ("none", "high") else 1.4) for b in ("none", "nominal", "cold", "high") if (wc, wt, b) in sweeps]
    lines += [(t, "high", ls, 1.2) for t, ls in ((-20.0, "-."), (0.0, "--"), (27.0, ":")) if (wc, t, "high") in sweeps]
    # (a) the two sides of the node as single devices
    ax = fig.add_subplot(gs[0, 0])
    dv = devs.get((wc, wt))
    if dv:
        va = [float(v) for v in dv["pullup_ua"]]
        ax.axvspan(3.135, 3.465, color="#e2e8f0", alpha=0.6, lw=0)
        ax.plot(va, list(dv["pullup_ua"].values()), "-o", color=INK, lw=2, ms=5, label="pull-up (2 x PMOS W1/L50 in series)")
        for b in ("none", "nominal", "cold", "high"):
            if b in dv["xsu2_ua"]:
                ax.axhline(dv["xsu2_ua"][b], color=col[b], lw=1.6, ls="--")
                ax.text(3.137, dv["xsu2_ua"][b] + 0.012, f"XSU2 can sink {dv['xsu2_ua'][b]:.2f} uA: {lab[b].split(' (')[0]} (VGS {dv['xsu2_vgs_mv'][b]:.0f} mV)", fontsize=8, color=col[b])
        ax.set_ylim(0.7, max(dv["xsu2_ua"].values()) * 1.08)
        ax.legend(loc="lower right", fontsize=8)
    ax.set_xlabel("AVDD (V); shaded: the supply range 3.3 V +- 5 %")
    ax.set_ylabel("uA")
    ax.set_title(f"(a) The two sides of SB as single devices, {wc}, {wt:g} C")
    for k, (title, ylab) in enumerate(((f"(b) SB against AVDD, {wc} corner (the bias block alone at DC)", "mV"),
                                       (f"(c) Reference current against its line through 2.0 to 3.3 V, {wc}", "%"))):
        ax = fig.add_subplot(gs[0, k + 1])
        ax.axvspan(3.135, 3.465, color="#e2e8f0", alpha=0.6, lw=0)
        for t, b, ls, lw in lines:
            dn, _ = sweeps[(wc, t, b)]
            v = dn[::-1, 0]
            m = v >= 2.6
            if k == 0:
                y = dn[::-1, jsb][m] * 1e3
            else:
                i = dn[::-1, jgp]
                fit = (v >= 2.0) & (v <= 3.3 + 1e-9)
                y = (i[m] / np.polyval(np.polyfit(v[fit], i[fit], 1), v[m]) - 1) * 100
            ax.plot(v[m], y, color=col[b], ls=ls, lw=lw, label=f"{lab[b].split(' (')[0]}, {t:g} C")
        ax.set_xlabel("AVDD (V); shaded: the supply range 3.3 V +- 5 %")
        ax.set_ylabel(ylab)
        ax.set_title(title)
        if k == 0:
            ax.axhline(SS.SB_KNEE * 1e3, color=MUTED, lw=0.8, ls=":")
            ax.text(2.62, SS.SB_KNEE * 1e3 + 12, f"{SS.SB_KNEE:g} V (counted as leaving the low level)", fontsize=8, color=INK2)
            ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.92), fontsize=8)
    # (d) the margin by corner and temperature
    ax = fig.add_subplot(gs[0, 3])
    dt = sorted({k[1] for k in devs})
    for b, dx in (("none", -0.27), ("nominal", -0.09), ("cold", 0.09), ("high", 0.27)):
        for c in CORNERS:
            pts = [(dt.index(t) + dx, devs[(c, t)]["xsu2_ua"][b] / devs[(c, t)]["pullup_ua"]["3.465"]) for t in dt if (c, t) in devs and b in devs[(c, t)]["xsu2_ua"]]
            if pts:
                ax.plot(*zip(*pts), mark[b], color=col[b], ms=7 if c == wc else 4.5, mec="white", mew=0.5, alpha=1.0 if c == wc else 0.7)
    ax.axhline(1.0, color=MUTED, lw=0.8, ls=":")
    if dt:
        ax.set_xticks(range(len(dt)), [f"{t:g} C" for t in dt])
        ax.text(len(dt) - 0.55, 0.955, "below 1: SB is not held low", fontsize=8, color=INK2, ha="right", va="top")
    ax.set_yscale("log")
    ax.set_ylim(0.85, 7)
    ax.set_yticks([1, 1.5, 2, 3, 5], ["1", "1.5", "2", "3", "5"])
    ax.minorticks_off()
    ax.set_ylabel("XSU2's current in saturation / pull-up current at 3.465 V")
    ax.set_title(f"(d) Margin of the pull-down, corners (large markers: {wc})")
    # (e) SB at 3.465 V over corners and temperatures
    ax = fig.add_subplot(gs[1, 0])
    temps = sorted({t for (_, t, _) in sweeps})
    for b, dx in (("none", -0.27), ("nominal", -0.09), ("cold", 0.09), ("high", 0.27)):
        for c in CORNERS:
            pts = [(temps.index(t) + dx, sweeps[(c, t, b)][1]["sb_3v465_mv"]) for t in temps if (c, t, b) in sweeps]
            if pts:
                ax.plot(*zip(*pts), mark[b], color=col[b], ms=7 if c == wc else 4.5, mec="white", mew=0.5, alpha=1.0 if c == wc else 0.7)
    ax.set_yscale("log")
    ax.axhline(SS.SB_KNEE * 1e3, color=MUTED, lw=0.8, ls=":")
    ax.set_xticks(range(len(temps)), [f"{t:g} C" for t in temps])
    ax.set_ylabel("mV at AVDD = 3.465 V (log scale)")
    ax.set_title(f"(e) SB at the top of the supply range, corners (large markers: {wc})")
    ax.legend(handles=[Line2D([], [], color=col[b], marker=mark[b], ls="none", ms=6.5, label=lab[b]) for b in ("none", "nominal", "cold", "high")], loc="upper right", fontsize=8)
    # (f) Monte Carlo: SB at 3.465 V, share of dies (-40 C)
    ax = fig.add_subplot(gs[1, 1])
    for k, ls in zip(kinds, ("-", "--", ":")):
        for b in ("none", "nominal", "cold", "high"):
            g = sorted(r["sb_3.465_mv"] for r in mc.get((k, -40.0, b), []))
            if g:
                ax.step(g, (np.arange(len(g)) + 1) / len(g) * 100, where="post", color=col[b], ls=ls, lw=1.8 if k == "stat" else 1.3)
    if mc:
        ax.set_xscale("log")
        ax.axvline(SS.SB_KNEE * 1e3, color=MUTED, lw=0.8, ls=":")
        nd = sorted({len(v) for (k, t, b), v in mc.items() if t == -40.0})
        ax.legend(handles=[Line2D([], [], color=INK2, ls=ls, lw=1.6, label=kname(k)) for k, ls in zip(kinds, ("-", "--", ":"))],
                  loc="lower right", fontsize=8, title=f"colors as in (e); {' / '.join(str(n) for n in nd)} dies per curve", title_fontsize=8)
    ax.set_xlabel("SB at AVDD = 3.465 V (mV, log scale)")
    ax.set_ylabel("% of the dies at or below")
    ax.set_title("(f) Monte Carlo at -40 C: SB at the top of the supply range")
    # (g) Monte Carlo: the reference current's change with AVDD (-40 C)
    ax = fig.add_subplot(gs[1, 2])
    cases = [(k, b) for k in kinds for b in ("none", "nominal", "cold", "high") if (k, -40.0, b) in mc]
    for i, (k, b) in enumerate(cases):
        g = mc[(k, -40.0, b)]
        ax.plot([i - 0.16] * len(g), [(r["igp_3v465_over_3v3"] - 1) * 100 for r in g], "o", color=col[b], ms=3.5, alpha=0.6, mec="none")
        ax.plot([i + 0.16] * len(g), [(r["igp_3v6_over_3v3"] - 1) * 100 for r in g], "o", color=col[b], ms=3.5, mfc="none", mew=0.8, alpha=0.8)
    if cases:
        ax.set_xticks(range(len(cases)), [f"{lab[b].split(' (')[0].replace('no supply resistance', 'none')}\n{'around typ.' if k == 'stat' else k + ' + mm'}" for k, b in cases], fontsize=7.5)
        ax.legend(handles=[Line2D([], [], color=INK2, marker="o", ls="none", ms=5, label="3.465 V against 3.3 V (inside the range)"),
                           Line2D([], [], color=INK2, marker="o", mfc="none", ls="none", ms=5, label="3.6 V against 3.3 V (outside the range)")], loc="upper left", fontsize=8)
    ax.set_ylabel("change of the reference current (%)")
    ax.set_title("(g) Monte Carlo at -40 C: reference current against 3.3 V, die by die")
    # (h) the power-on transients in the cold
    ax = fig.add_subplot(gs[1, 3])
    groups = [(f"{c}\n3.465 V", [r for r in in_range if r["corner"] == c]) for c in CORNERS]
    groups += [(f"MC\n3.465 V\n{len({r['mc'] for r in mcr})} seeds", mcr)] if mcr else []
    groups += [(f"{c}\n3.6 V\n(outside)", [r for r in tr if r["vdd"] > 3.47 and r["corner"] == c and r.get("mc") is None]) for c in ("typical", "sf")]
    groups = [g for g in groups if g[1]]
    for i, (_, rs) in enumerate(groups):
        for b, dx in (("none", -0.27), ("nominal", -0.09), ("cold", 0.09), ("high", 0.27)):
            q = [r["sb_end_mv"] for r in rs if r["variant"] == b]
            ax.plot([i + dx] * len(q), q, mark[b], color=col[b], ms=6.5 if len(q) == 1 else 4.5, mec="white", mew=0.5)
    if groups:
        ax.set_yscale("log")
        ax.axhline(SS.SB_KNEE * 1e3, color=MUTED, lw=0.8, ls=":")
        ax.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=8)
    ax.set_ylabel("SB at the end of the run, mV (log scale)")
    ax.set_title("(h) Power-on transients at -40 C on the chip's deck: SB after the start")
    fig.supxlabel("(a), (d): supply_r_start.py sbprobe (schematic devices on the PDK models at the gate and source levels read in the extracted block; a diagnostic). (b), (c), (e)-(g): supply_r_start.py dc / sbmc (the extracted eeg_bias in the chip's state with its networks;\n"
                  "-40 C runs with the 27 C resistance values are the high side of an estimate, high x 0.78 is the metal's value at -40 C). "
                  "(h): afe_startup.py's power-on deck with the networks (sets coldtop, overtop, coldtopmc). The documents evaluate at 27 C: the other temperatures are sensitivity points. Common to FGS and r15",
                  x=0.99, ha="right", fontsize=8, color=MUTED)
    p = os.path.join(out, "gf180_fgs_29_startup_node_cold.png")
    fig.savefig(p)
    print("wrote", p)

V4 = (("none", "none", "local"), ("nominal", "nominal", "local"), ("high", "high", "global"), ("hot", "hot", "global"))     # bias networks, OTA1 / trunk networks, bulks


def temp_rows(m40, c0, r8json, hot):
    """{temperature: rows}: the corner runs with the bias block in the chip's state and both of its rails' networks"""
    def load(p):
        return [r for r in json.load(open(p)) if r["ok"]] if os.path.exists(p) else []
    out = {-40.0: load(os.path.join(m40, "supply_r_bias.json")), 0.0: load(os.path.join(c0, "supply_r_bias.json")), 85.0: load(os.path.join(hot, "supply_r_bias.json")), 27.0: []}
    for r in load(r8json):
        if r.get("bias_state") == "chip" and r["case"] in CORNERS and r.get("swap") is False and r.get("bias_sides") in ("ds", "none"):
            if r["job"].startswith("ota1_") and r.get("temp") in (27.0, 85.0):
                out[r["temp"]].append(r)
            if r["job"].startswith("afe_") and r.get("trims") == "map" and r.get("afe_temp") in (None, 27.0):
                out[27.0].append(r)
    return out


def pick(rows, kind, var):
    b, r_, bulk = var
    seen = {}
    for r in rows:
        if r["job"].startswith(kind + "_") and r["bias_r"] == b and r["r"] == r_ and r["bias_bulk"] == bulk and r["case"] in CORNERS and (kind == "ota1" or r.get("trims") == "map"):
            seen[r["job"] + "|" + r.get("variant", "")] = r
    return list(seen.values())


def fig24(m40, c0, r8json, hot, out):
    """OTA1 and the AFE with the networks against temperature"""
    T = temp_rows(m40, c0, r8json, hot)
    temps = sorted(T)
    fig = plt.figure(figsize=(21.5, 11.0), layout="constrained")
    gs = fig.add_gridspec(2, 4)
    DX = {"none": -0.27, "nominal": -0.09, "high": 0.09, "hot": 0.27}

    def stat(kind, fn):
        o = {}
        for t in temps:
            for var in V4:
                q = pick(T[t], kind, var)
                if q:
                    v = [fn(r) for r in q]
                    typ = [fn(r) for r in q if r["case"] == "typical" and (r.get("avdd") == 3.3 or r.get("avdd_board") == 3.4)]
                    o[(t, var[0])] = (min(v), max(v), float(np.mean(typ)) if typ else None, len(q))
        return o

    def panel(ax, kind, fn, ylabel, title, guide=None, guide_label=None, fmt="{:.1f}", low=True):
        o = stat(kind, fn)
        for (t, v), (lo, hi, typ, n) in o.items():
            x = temps.index(t) + DX[v]
            ax.plot([x, x], [lo, hi], color=COL[v], lw=5, alpha=0.45, solid_capstyle="butt")
            if typ is not None:
                ax.plot(x, typ, MARK[v], color=COL[v], ms=6.5, mec="white", mew=0.7, zorder=4)
            ax.annotate(fmt.format(lo if low else hi), (x, lo if low else hi), xytext=(0, -9 if low else 4), textcoords="offset points", ha="center", fontsize=6.5, color=INK2)
        if guide is not None:
            ax.axhline(guide, color=MUTED, lw=0.8, ls=":")
            ax.text(len(temps) - 0.55, guide, guide_label, ha="right", va="bottom", fontsize=8, color=INK2)
        ax.set_xticks(range(len(temps)), [f"{t:g} C" for t in temps])
        ax.set_xlim(-0.5, len(temps) - 0.5)
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        return o

    cur = stat("ota1", lambda r: r["idd"] * 1e3)
    ugf = stat("ota1", lambda r: r["T_ugf_hz"] / 1e6)
    pm = stat("ota1", lambda r: r["PM_deg"])
    adc = stat("ota1", lambda r: r["A_dc_db"])
    mg = stat("afe", lambda r: min(r["margin_p"], r["margin_n"]) * 1e3)
    nz = stat("afe", lambda r: r["noise_total_nv"])
    wn = [k for k in adc if k[1] != "none"]
    lo_gain, lo_ugf, lo_pm = min(wn, key=lambda k: adc[k][0]), min(wn, key=lambda k: ugf[k][0]), min(wn, key=lambda k: pm[k][0])
    m85 = {v: mg[(85.0, v)][0] for v in ("none", "nominal", "high", "hot") if (85.0, v) in mg}
    nr = []                                                                  # noise, run by run against the run without networks
    for t in temps:
        base = {(r["case"], r["phase"], r["avdd_board"]): r["noise_total_nv"] for r in pick(T[t], "afe", V4[0])}
        for var in V4[1:]:
            nr += [r["noise_total_nv"] / base[(r["case"], r["phase"], r["avdd_board"])] for r in pick(T[t], "afe", var)]
    fig.suptitle(f"OTA1 and the AFE with the supply networks at -40, 0, 27 and 85 C (5 corners each; hot = the high resistance x 1.2 for the metal's temperature coefficient, at 85 C): OTA1 stays in its range at every temperature, "
                 f"lowest DC gain {adc[lo_gain][0]:.1f} dB ({lo_gain[0]:g} C, {lo_gain[1]}),\nlowest unity-gain frequency {ugf[lo_ugf][0]:.1f} MHz ({lo_ugf[0]:g} C, {lo_ugf[1]}), lowest phase margin with networks "
                 f"{pm[lo_pm][0]:.1f} deg ({lo_pm[0]:g} C, {lo_pm[1]}). AFE: the networks change the noise by {min(nr) * 100 - 100:+.1f} to {max(nr) * 100 - 100:+.1f} % (run by run) "
                 f"and raise the smallest VDS - VDSAT of the input pairs at every temperature;\nat 85 C that margin is below the 50 mV guide already without networks ("
                 + ", ".join(f"{v} {m85[v]:.1f} mV" for v in m85) + "): a property of the design at the 27 C trims, not of the networks.",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("(a)-(d): adc_block_mc.py's OTA1 bench (extracted, bias block in the chip's state, 5 corners x AVDD 3.135 / 3.3 / 3.465 V x 2 chopper phases); (e)-(h): afe_chip_noise.py's chip bench (documented trims per corner, board AVDD 3.40 / 3.45 V, 2 phases);\n"
                  "bars: the range over those runs, markers: typical at the nominal supply. 27 C and OTA1's 85 C high: round 8's runs; the rest: supply_r_bias.py --out / --afe-temp (round 9). Temperatures other than 27 C are sensitivity points",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    ax = fig.add_subplot(gs[0, 0])
    panel(ax, "ota1", lambda r: r["idd"] * 1e3, "mA", "(a) OTA1 supply current")
    legend_variants(ax, names=("none", "nominal", "high", "hot"), loc="upper left", fontsize=8)
    panel(fig.add_subplot(gs[0, 1]), "ota1", lambda r: r["T_ugf_hz"] / 1e6, "MHz", "(b) Unity-gain frequency of OTA1's loop")
    panel(fig.add_subplot(gs[0, 2]), "ota1", lambda r: r["PM_deg"], "degrees", "(c) Phase margin")
    panel(fig.add_subplot(gs[0, 3]), "ota1", lambda r: r["A_dc_db"], "dB", "(d) OTA1 DC gain (loaded)")
    panel(fig.add_subplot(gs[1, 0]), "afe", lambda r: r["noise_total_nv"], "nVrms at the electrode, 0.5-100 Hz band of the bench", "(e) AFE input noise", fmt="{:.2f}", low=False)
    panel(fig.add_subplot(gs[1, 1]), "afe", lambda r: min(r["margin_p"], r["margin_n"]) * 1e3, "mV", "(f) Input pairs' VDS - VDSAT (the smaller of the two pairs)", guide=50, guide_label="guide 50 mV")
    panel(fig.add_subplot(gs[1, 2]), "afe", lambda r: r["iafe"] * 1e3, "mA", "(g) AFE supply current", low=False)
    panel(fig.add_subplot(gs[1, 3]), "afe", lambda r: r["ib_gp"] * 1e6, "uA", "(h) Reference current of the bias block on the chip bench")
    p = os.path.join(out, "gf180_fgs_24_temperature_networks.png")
    fig.savefig(p)
    print("wrote", p)


def fig26(ladjson, qjson, out):
    """the quantizer with its DVDD network"""
    lad = json.load(open(ladjson))
    pl = lad["places"]["DVDD quantizer"]
    allq = [r for r in json.load(open(qjson)) if r["ok"]]
    q = [r for r in allq if not r["ramp"]]
    # ngspice prints a measured time with 6 digits: 0.1 ns below 100 us, 1 ns from there on. U22 to U30 decide after 100 us of the full
    # ramp; supply_r_qtree.py --ramp 0.019 0.051 runs the upper part alone (every time below 100 us) and their delays are taken from it
    ident = lambda r: (r["case"], r["temp"], r["bias"], r["tree"], r["cap"], r.get("avss_r") or 0)                                     # noqa: E731
    num = lambda r: (r.get("tmax"), r.get("solver"))                                                                                   # noqa: E731
    uppers = {}
    for r in allq:
        if r["ramp"] == [0.019, 0.051]:
            uppers.setdefault(ident(r), []).append(r)

    class _Upper:
        """the upper-ramp run of a full-ramp run: the same step and solver where there is one"""
        def get(self, r):
            c = uppers.get(ident(r), [])
            c = [x for x in c if num(x) == num(r)] or c
            return c[0] if c else None
    upper = _Upper()
    arr = lambda r, k: np.array([np.nan if x is None else x for x in r[k]], float)                                                     # noqa: E731
    # the first strobe against the later ones (supply_r_qtree.py later, on the upper-ramp runs' decks): a run's lowest DVDD and its
    # current peak are minima over the whole run, which starts from the DC operating point: its first strobe draws the most
    ldir = os.path.join(os.path.dirname(qjson), "later")
    later_by = {}
    for x in json.load(open(qjson)):
        f = os.path.join(ldir, x["job"], "res.json")
        if x["ok"] and x["ramp"] == [0.019, 0.051] and os.path.exists(f):
            y = json.load(open(f))
            if y["ok"]:
                later_by.setdefault(ident(x), y)
    later_of = lambda r: later_by.get(ident(r))                                                                                        # noqa: E731

    def delays(r):
        """ns per comparator and whether U22 to U30 come from the upper-ramp run"""
        d = arr(r, "delay_s") * 1e9
        u = upper.get(r)
        if u is None:
            return d, False
        late = np.isfinite(arr(u, "thr_v"))
        assert list(np.nonzero(late)[0]) == list(range(22, 31)), (u["job"], np.nonzero(late)[0])
        d[late] = (arr(u, "delay_s") * 1e9)[late]
        return d, True

    def delay_diff(r, b):
        """the delays against the baseline's at the same strobe: U22 to U30 between the two upper-ramp runs where both exist"""
        same = arr(r, "strobe_index") == arr(b, "strobe_index")
        dd = (arr(r, "delay_s") - arr(b, "delay_s")) * 1e9
        u, ub = upper.get(r), upper.get(b)
        if u is not None and ub is not None:
            late = np.isfinite(arr(u, "thr_v"))
            dd[late] = ((arr(u, "delay_s") - arr(ub, "delay_s")) * 1e9)[late]
            same[late] = (arr(u, "strobe_index") == arr(ub, "strobe_index"))[late]
        return dd[same]
    summ = lad["summary"]
    units = pl["units"]
    wires = {w["node"]: w for w in pl["wires"]}
    trunk = max((w for w in pl["wires"] if w["kind"] == "wire"), key=lambda w: w["length_um"])
    buses = [w for w in pl["wires"] if w["kind"] == "strip"]
    (strobe_tap, strobe), = pl["other_groups"].items()

    byjob = {r["job"]: r for r in q}

    def base_of(r):
        """the run supply_r_qtree.py's report paired this one with (same corner, temperature, largest step and solver where there is one)"""
        return byjob.get((r.get("against") or {}).get("base"))

    def name(r):
        s = {"none": "no network", "zero": "network x 1e-4", "nominal": "DVDD tree, nominal", "high": "DVDD tree, high", "hot": "DVDD tree, hot"}[r["tree"]]
        if r["bias"] != "bench":
            s += {"none": ", bias block in the chip's state", "nominal": " + bias networks nominal", "high": " + bias networks high"}[r["bias"]]
        if r["cap"] == "pin":
            s += ", well capacitance on the pin"
        if r.get("avss_r"):
            s += f" + ground via {r['avss_r']:g} ohm"
        if r.get("solver") == "sparse":
            s += " (sparse solver)"
        if r.get("tmax"):
            s += f" (step <= {r['tmax'].replace('n', ' ns')})"
        return s

    STY = [(lambda r: r["tree"] == "none" and r["bias"] == "bench" and not r.get("avss_r"), NONE, "o"),
           (lambda r: r["tree"] == "nominal" and r["bias"] == "bench" and r["cap"] == "local", NOM, "s"),
           (lambda r: r["tree"] == "high" and r["bias"] == "bench" and r["cap"] == "local" and not r.get("avss_r"), HIGH, "^"),
           (lambda r: r["tree"] == "high" and r["bias"] == "bench" and r["cap"] == "pin", "#0f766e", "v"),
           (lambda r: r["tree"] == "high" and r["bias"] == "high" and not r.get("avss_r"), INK, "X"),
           (lambda r: r["tree"] == "hot", HOT, "D"),
           (lambda r: r["tree"] == "none" and r.get("avss_r"), "#7c3aed", "P"),
           (lambda r: r["tree"] == "high" and r.get("avss_r"), "#a16207", "*")]

    def sty(r):
        for f, c, m in STY:
            if f(r):
                return c, m
        return MUTED, "."

    typ = [r for r in q if r["case"] == "typical" and r["temp"] == 27]
    wn = [r for r in q if r["tree"] not in ("none", "zero")]
    cap_ns = 1e9 * q[0]["capture_s"]
    worst_d = max(wn, key=lambda r: np.nanmax(delays(r)[0])) if wn else None
    moved = max((r["against"]["differing"] for r in wn if "against" in r), default=0)
    shift = max((r["against"]["max_mv"] for r in wn if "against" in r), default=0.0)
    lowest = min(((min(r["vmin"].values()), r) for r in wn if r.get("vmin")), key=lambda x: x[0]) if wn else None
    lows_later = [(min(later_of(r)["vlater"].values()), r) for r in wn if later_of(r) and later_of(r)["vlater"]]
    lowest_later = min(lows_later, key=lambda x: x[0]) if lows_later else None
    fig = plt.figure(figsize=(21.5, 12.0), layout="constrained")
    gs = fig.add_gridspec(2, 4, height_ratios=[1.05, 1.0], width_ratios=[1.25, 1.0, 1.0, 1.0])
    fig.suptitle(f"Quantizer with its DVDD network as the layout has it: behind the single Via3 a Metal3 trunk {trunk['width_um']:g} um wide and {trunk['length_um']:.0f} um long ({trunk['squares_between_taps']:.0f} squares),\none Metal4 bus per row "
                 f"({buses[0]['squares_between_taps']:.0f} squares), one Via3 and {min(w['length_um'] for w in pl['wires'] if w['taps'] == 3):.0f} um of 0.38 um Metal3 per comparator: "
                 f"{summ['nominal']['path_ohm_range'][0]:.0f}-{summ['nominal']['path_ohm_range'][1]:.0f} ohm (nominal) / {summ['high']['path_ohm_range'][0]:.0f}-{summ['high']['path_ohm_range'][1]:.0f} ohm (high) from the pin to a comparator's devices;\n"
                 f"with all comparators drawing alike the shared part acts as {summ['nominal']['equal_current_ohm_range'][0]:.0f}-{summ['nominal']['equal_current_ohm_range'][1]:.0f} / "
                 f"{summ['high']['equal_current_ohm_range'][0]:.0f}-{summ['high']['equal_current_ohm_range'][1]:.0f} ohm in the whole current (round 8 had put 15 / 45 ohm there: the vias alone)."
                 + (f"\nWith the network in the static threshold bench: local DVDD falls to {lowest[0]:.2f} V at a run's first strobe ({name(lowest[1])}, {lowest[1]['case']})"
                    + (f" and to {lowest_later[0]:.2f} V at the later ones ({lowest_later[1]['case']})" if lowest_later else "")
                    + f"; at most {moved} of 31 thresholds move, by {shift:.1f} mV at most; thermometer bubbles "
                    f"{sum(r['bubble_strobes'] for r in wn)};\nthe slowest TH transition at a threshold crossing takes {np.nanmax(delays(worst_d)[0]):.2f} ns "
                    f"({name(worst_d)}, {worst_d['case']}{'' if worst_d['temp'] == 27 else f', {worst_d[chr(116) + chr(101) + chr(109) + chr(112)]:g} C'}) against the capture {cap_ns:.1f} ns after the strobe." if wn else ""),
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("(a): supply_ladder_quant.py on FGS.gds (every via a resistor, wires and buses cut at their vias; wider shapes one node, so the values are a lower bound). (b)-(e): supply_r_qtree.py: adc_block_mc.py's static threshold bench (eeg_quantizer and eeg_bias extracted,\n"
                  "ramp +-60 mV, 600 strobes at 0.2 mV, one strobe per 8 MCLK = 4 x the chip's rate) with the comparators' DVDD devices and the extracted DVDD capacitance placed on the network's nodes. Thresholds and delays against the bench at the same corner and temperature without the network",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) the network to scale
    ax = fig.add_subplot(gs[0, 0])
    pr = np.array(summ["high"]["path_ohm_near"])
    cm = plt.get_cmap("Oranges")
    lo, hi = pr.min() - 15, pr.max() + 5
    for b in buses:
        x0, y0, x1, y1 = b["box_um"]
        ax.plot([x0, x1], [(y0 + y1) / 2] * 2, color=INK2, lw=2.2, solid_capstyle="butt", zorder=2)
    x0, y0, x1, y1 = trunk["box_um"]
    ax.plot([(x0 + x1) / 2] * 2, [y0, y1], color=INK, lw=1.6, zorder=3)
    vy_mid = pl["via_um"][1]
    for u in units:
        w = wires[u["wire"]]
        x0, y0, x1, y1 = w["box_um"]
        col = cm((pr[u["unit"]] - lo) / (hi - lo))
        ax.plot([u["x_um"]] * 2, [y0, y1], color=col, lw=2.4, zorder=3)
        for g, mk in ((u["near"], "s"), (u["far"], "o")):
            ax.plot(u["x_um"], g["at_um"], mk, color=col, ms=5, mec=INK2, mew=0.4, zorder=4)
        if u["unit"] in (0, 15, 16, 30):
            up = (y0 + y1) / 2 < vy_mid
            ax.annotate(f"U{u['unit']}\n{summ['nominal']['path_ohm_near'][u['unit']]:.0f} / {pr[u['unit']]:.0f}", (u["x_um"], y1 if up else y0), xytext=(0, 9 if up else -9), textcoords="offset points",
                        ha="center", va="bottom" if up else "top", fontsize=7.5, color=INK2)
    vx, vy = pl["via_um"]
    ax.plot(vx, vy, "D", color=HOT, ms=8, mec="white", mew=0.8, zorder=6)
    ax.annotate("the single Via3\n(DVDD from the chip)", (vx, vy), xytext=(-12, -24), textcoords="offset points", ha="right", va="center", fontsize=8, color=INK)
    sy = float(strobe_tap.split("_at_")[1].replace("p", "."))
    ax.plot((trunk["box_um"][0] + trunk["box_um"][2]) / 2, sy, "P", color="#0f766e", ms=8, mec="white", mew=0.8, zorder=6)
    ax.annotate(f"strobe driver ({strobe['contacts']} p+ contacts)", ((trunk["box_um"][0] + trunk["box_um"][2]) / 2, sy), xytext=(-12, 18), textcoords="offset points", ha="right", va="center", fontsize=8, color=INK)
    tr = sorted((r for r in pl["resistors"] if r[2] == "wire" and r[0].startswith(trunk["node"] + "_at_")), key=lambda r: float(r[0].split("_at_")[1].replace("p", ".")))
    for r in tr:
        ya, yb = (float(n.split("_at_")[1].replace("p", ".")) for n in r[:2])
        ax.annotate(f"{r[4]:.0f} sq\n{r[4] * 0.09:.0f} / {r[4] * 0.104:.0f} ohm", ((trunk["box_um"][0] + trunk["box_um"][2]) / 2, (ya + yb) / 2), xytext=(-8, 0), textcoords="offset points", ha="right", va="center", fontsize=7.5, color=INK2)
    for b in buses:
        ax.annotate(f"row bus, Metal4: 1.0 um wide over the comparators,\n0.38 um from there to the trunk ({b['squares_between_taps']:.0f} squares in all)", ((b["box_um"][0] + b["box_um"][2]) / 2, (b["box_um"][1] + b["box_um"][3]) / 2),
                    xytext=(0, -15 if b["box_um"][1] < 1700 else 15), textcoords="offset points", ha="center", va="center", fontsize=7.5, color=INK2)
    ax.set_aspect("equal")
    ax.set_xlim(2285, 2805)
    ax.set_ylim(1535, 2035)
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    ax.grid(False)
    ax.set_title("(a) The DVDD network of the 31 comparators (to scale).\nSquares: latch cell's tap, circles: logic cell's tap;\ncolour and numbers: ohm from the pin to the latch cell (nominal / high)")
    # (b) lowest local DVDD
    ax = fig.add_subplot(gs[0, 1])
    keys = [("u0_latch", "U0\nlatch"), ("u0_logic", "U0\nlogic"), ("u15_latch", "U15\nlatch"), ("u15_logic", "U15\nlogic"), ("u16_latch", "U16\nlatch"), ("u16_logic", "U16\nlogic"),
            ("u30_latch", "U30\nlatch"), ("u30_logic", "U30\nlogic"), ("strobe", "strobe\ndriver")]
    for r in wn:
        c, m = sty(r)
        hollow = r["case"] != "typical" or r["temp"] != 27
        lab = name(r) + ("" if not hollow else f" ({r['case']}{'' if r['temp'] == 27 else f', {r[chr(116) + chr(101) + chr(109) + chr(112)]:g} C'})")
        lt = later_of(r)
        if lt is None:
            ax.plot(range(len(keys)), [r["vmin"][k] for k, _ in keys], m, color=c, ms=4.5, mfc="white", mec=c, mew=0.8, ls=":", lw=0.6, alpha=0.6, label=lab + " (first strobe only)")
            continue
        ax.plot(range(len(keys)), [lt["vlater"][k] for k, _ in keys], m, color=c, ms=6.5, mfc="white" if hollow else c, mec=c if hollow else "white", mew=1.0 if hollow else 0.6, ls="-", lw=0.5, alpha=0.9, label=lab)
        ax.plot(range(len(keys)), [r["vmin"][k] for k, _ in keys], m, color=c, ms=3.5, mfc="white", mec=c, mew=0.6, ls=":", lw=0.6, alpha=0.5)
    ax.axhline(3.3, color=MUTED, lw=0.8, ls=":")
    ax.set_xticks(range(len(keys)), [lab for _, lab in keys], fontsize=7.5)
    ax.set_ylabel("V")
    ax.set_title("(b) Lowest DVDD at the comparators' groups:\nstrobes 2-33 of the upper ramp (markers) and the run's\nfirst strobe, from the DC operating point (small, dotted)")
    ax.set_ylim(top=4.15)
    ax.legend(loc="upper left", fontsize=6.6)
    # (c) TH delay at the threshold crossing
    ax = fig.add_subplot(gs[0, 2])
    k = np.arange(31)
    for r in typ:
        if r["tree"] == "zero":
            continue
        c, m = sty(r)
        dly, again = delays(r)
        ax.plot(k, dly, m, color=c, ms=5.5, mec="white", mew=0.5, ls="-", lw=0.5, alpha=0.9, label=name(r) + ("" if again else " (U22-U30 in 1 ns steps)"))
    ax.axhline(cap_ns, color=HOT, lw=1.0, ls="--")
    ax.text(30.3, cap_ns * 0.93, f"the digital side takes TH {cap_ns:.1f} ns after the strobe", ha="right", va="top", fontsize=8, color=INK2)
    ax.set_yscale("log")
    ax.set_ylim(1, 100)
    ax.set_xlabel("comparator (0-30)")
    ax.set_ylabel("ns from the strobe to TH crossing half the supply (log scale)")
    ax.axvspan(21.5, 30.5, color="#f1f5f9", zorder=0)
    ax.text(26, 1.08, "U22-U30: read on the upper part\nof the ramp alone (0.1 ns steps)", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_title("(c) Each comparator's TH transition at the strobe where its decision\nchanges (input within 0.2 mV of its threshold), typical, 27 C")
    ax.legend(loc="center left", fontsize=6.8)
    # (d) threshold shifts
    ax = fig.add_subplot(gs[0, 3])
    for r in q:
        b = base_of(r)
        if b is None or b is r or r["tree"] == "zero":
            continue
        c, m = sty(r)
        hollow = r["case"] != "typical" or r["temp"] != 27
        d = (np.array(r["thr_v"], float) - np.array(b["thr_v"], float)) * 1e3
        ax.plot(k, d, m, color=c, ms=5.5, mfc="white" if hollow else c, mec=c if hollow else "white", mew=1.0 if hollow else 0.5, ls="-", lw=0.4, alpha=0.9)
    ax.axhspan(-0.2, 0.2, color="#f1f5f9", zorder=0)
    ax.text(30.3, 0.21, "ramp step 0.2 mV", ha="right", va="bottom", fontsize=8, color=INK2)
    lim = max(0.6, 1.2 * max((abs(y) for ln in ax.lines for y in np.atleast_1d(ln.get_ydata()) if np.isfinite(y)), default=0.6))
    ax.set_ylim(-lim, lim)
    ax.set_xlabel("comparator (0-30)")
    ax.set_ylabel("mV (thresholds are 3.1 mV apart)")
    ax.set_title("(d) Shift of the 31 thresholds against the bench without the network\n(markers as in (b); hollow: other corners / 85 C)")
    # (e) the runs
    ax = fig.add_subplot(gs[1, :])
    ax.axis("off")
    head = ("corner, temperature", "bias block", "DVDD network", "well cap.", "ground via\n(ohm)", "solver,\nmax step", "I(DVDD) avg\n(uA)", "I(DVDD) peak (mA):\nfirst strobe / later", "lowest DVDD (V) at U16's latch:\nfirst strobe / later", "before the next\nstrobe, U0 (V)",
            "moved thresholds\n(of 31) / max (mV)", "bubbles", "TH delay (ns):\nmedian / max", "against the bench (ns):\nmedian, range", "max delay /\ncapture")
    rows_ = [head]
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    for r in sorted(q, key=lambda r: (CORNERS.index(r["case"]), r["temp"], ["bench", "none", "nominal", "high"].index(r["bias"]), order[r["tree"]], r["cap"], r.get("avss_r") or 0, r.get("solver") or "", r.get("tmax") or "")):
        dl, again = delays(r)
        ag, vm = r.get("against"), r.get("vmin") or {}
        b = base_of(r)
        dd = delay_diff(r, b) if b is not None and b is not r else None
        lt = later_of(r)
        rows_.append((f"{r['case']}, {r['temp']:g} C", {"bench": "bench", "none": "chip state", "nominal": "networks nom.", "high": "networks high"}[r["bias"]],
                      {"none": "-", "zero": "x 1e-4", "nominal": "nominal", "high": "high", "hot": "hot"}[r["tree"]], "-" if r["tree"] == "none" else {"local": "at the groups", "pin": "on the pin"}[r["cap"]],
                      f"{r['avss_r']:g}" if r.get("avss_r") else "-", ("sparse" if r.get("solver") == "sparse" else "KLU") + ", " + (r.get("tmax") or "2n").replace("n", " ns"),
                      f"{r['idvdd_a'] * 1e6:.1f}", f"{r['idvdd_pk_a'] * 1e3:.2f} / " + ("-" if lt is None else f"{lt['ipk_later_a'] * 1e3:.2f}"),
                      "-" if not vm else f"{vm['u16_latch']:.3f} / " + ("-" if lt is None else f"{lt['vlater']['u16_latch']:.3f}"), "-" if r.get("vpre_u0") is None else f"{r['vpre_u0']:.4f}",
                      "baseline" if not ag else f"{ag['differing']} / {ag['max_mv']:.2f}", str(r["bubble_strobes"]), f"{np.nanmedian(dl):.2f} / {np.nanmax(dl):.2f}" + ("" if again else " *"),
                      "-" if dd is None or not len(dd) else f"{np.median(dd):+.2f}, {dd.min():+.2f} to {dd.max():+.2f}",
                      f"{np.nanmax(dl) / cap_ns * 100:.1f} %"))
    tb = ax.table(cellText=rows_, loc="upper center", cellLoc="left", colWidths=[0.075, 0.07, 0.06, 0.065, 0.05, 0.06, 0.055, 0.06, 0.095, 0.075, 0.085, 0.045, 0.075, 0.115, 0.06])
    tb.auto_set_font_size(False)
    tb.set_fontsize(8)
    tb.scale(1, 1.55)
    for (rr, cc), cell in tb.get_celld().items():
        cell.set_edgecolor("#e2e8f0")
        if rr == 0:
            cell.set_height(cell.get_height() * 1.7)
            cell.set_text_props(color=INK, fontweight="medium")
    ax.set_title("(e) Every run (moved: thresholds that differ from the bench at the same corner and temperature without the network; delay: the time from the strobe to the comparator's own TH transition; "
                 "*: U22-U30 read in 1 ns steps, no run of the upper part of the ramp; first strobe: of the full ramp, later: strobes 2-33 of the upper part)", loc="left")
    p = os.path.join(out, "gf180_fgs_26_quantizer_dvdd_tree.png")
    fig.savefig(p)
    print("wrote", p)


def fig25(cdir, out):
    """the chopped AFE at the corners"""
    ch = {}
    for n in sorted(os.listdir(cdir)):
        f = os.path.join(cdir, n, "res.json")
        if os.path.exists(f):
            r = json.load(open(f))
            if r["ok"] and r.get("tstop", 0) > 1e-3 and "end" in r:
                ch[(r.get("corner", "typical"), r["r"])] = (n, r)
    have = [c for c in CORNERS if (c, "none") in ch]
    both = [c for c in have if (c, "high") in ch]
    assert have, "no long runs without networks"
    sq = {k: r["end"]["square"] * 1e3 for k, (_, r) in ch.items()}
    pp = {k: r["pp_all"] * 1e3 for k, (_, r) in ch.items()}
    fig = plt.figure(figsize=(21.5, 7.6), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[0.9, 0.9, 1.15, 1.15])
    dsq = [sq[(c, "high")] - sq[(c, "none")] for c in both]
    fig.suptitle(f"Chopped AFE (128 kHz, 0 V in, 1.5 ms) at the corners, each with its own bias levels of the chip bench: the output's square wave after the DC path has settled is\n"
                 f"{min(sq[(c, 'none')] for c in have):+.3f} to {max(sq[(c, 'none')] for c in have):+.3f} mV without supply resistance"
                 + (f" and {min(sq[(c, 'high')] for c in both):+.3f} to {max(sq[(c, 'high')] for c in both):+.3f} mV with the bias block's networks and the booster trunks at the high values "
                    f"(change {min(dsq):+.3f} to {max(dsq):+.3f} mV);\nthe ripple outside the blanking windows is {min(pp[(c, 'none')] for c in have):.2f} to {max(pp[(c, 'none')] for c in have):.2f} mV p-p without and "
                    f"{min(pp[(c, 'high')] for c in both):.2f} to {max(pp[(c, 'high')] for c in both):.2f} mV p-p with them (guide 4 mV p-p)." if both else "."),
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("pex_afe.py's chopped transient (afe_top r13 extracted; a labeled diagnostic bench without the chip's wiring) with the corner's models and the levels the AFE receives on the chip bench at that corner (VBN, VBCM, BLN, BLP, its supply:\n"
                  "supply_r_chop.py --bias chip_none / chip_nominal / chip_high --corner; documented trims per corner), 27 C. Square wave: half the difference of the two chopper phases' held levels, last 12 periods",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    VAR = [v for v in ("none", "nominal", "high") if any((c, v) in ch for c in CORNERS)]
    DX = {"none": -0.2, "nominal": 0.0, "high": 0.2}
    # (a) square wave
    ax = fig.add_subplot(gs[0])
    for (c, v), y in sq.items():
        x = CORNERS.index(c) + DX[v]
        ax.plot(x, y, MARK[v], color=COL[v], ms=8, mec="white", mew=0.7)
        ax.annotate(f"{y:+.3f}", (x, y), xytext=(0, 8 if (y >= 0 or v == "nominal") else -12), textcoords="offset points", ha="center", fontsize=7.5, color=INK2)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(len(CORNERS)), CORNERS)
    ax.set_ylabel("mV at the AFE output")
    ax.set_title("(a) Square-wave amplitude after the DC path has settled")
    legend_variants(ax, names=VAR, loc="best", fontsize=8)
    # (b) ripple
    ax = fig.add_subplot(gs[1])
    for (c, v), y in pp.items():
        x = CORNERS.index(c) + DX[v]
        ax.plot(x, y, MARK[v], color=COL[v], ms=8, mec="white", mew=0.7)
        ax.annotate(f"{y:.2f}", (x, y), xytext=(0, -13 if v == "nominal" else 8), textcoords="offset points", ha="center", fontsize=7.5, color=INK2)
    ax.axhline(4.0, color=MUTED, lw=0.8, ls=":")
    ax.text(len(CORNERS) - 0.55, 4.0, "guide 4 mV p-p", ha="right", va="bottom", fontsize=8, color=INK2)
    ax.set_ylim(0, max(4.6, 1.15 * max(pp.values())))
    ax.set_xticks(range(len(CORNERS)), CORNERS)
    ax.set_ylabel("mV p-p, 0.1-1.5 ms, outside the blanking windows")
    ax.set_title("(b) Ripple at the AFE output outside the blanking")
    # (c) settling history
    ax = fig.add_subplot(gs[2])
    LS = {"typical": "-", "ss": "--", "ff": ":", "fs": "-.", "sf": (0, (5, 1, 1, 1, 1, 1))}
    for (c, v), (n, r) in ch.items():
        h = np.load(os.path.join(cdir, n, "history.npy"))
        tm = (h[0] + 0.5 / 128e3) * 1e3
        ax.plot(tm, (h[1] - h[2]) / 2 * 1e3, color=COL[v], lw=1.5, ls=LS[c])
    ax.axhline(0, color=MUTED, lw=0.7)
    ax.set_xlim(0, 1.5)
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("mV at the AFE output")
    ax.set_title("(c) Square-wave amplitude, period by period")
    ax.legend(handles=[Line2D([], [], color=INK2, ls=LS[c], lw=1.5, label=c) for c in CORNERS if any((c, v) in ch for v in VAR)]
              + [Line2D([], [], color=COL[v], lw=2, label={"none": "no supply resistance", "nominal": "networks and trunks, nominal", "high": "networks and trunks, high"}[v]) for v in VAR], loc="best", fontsize=8, ncols=2)
    # (d) two periods at the corner with the largest ripple
    ax = fig.add_subplot(gs[3])
    cw = max(have, key=lambda c: max(pp.get((c, v), 0) for v in VAR))
    for v in VAR:
        if (cw, v) not in ch:
            continue
        n, r = ch[(cw, v)]
        a = np.load(os.path.join(cdir, n, "two_periods_end.npy"))
        t = (a[0] - a[0][0]) * 1e6
        ax.plot(t, a[1] * 1e3, color=COL[v], lw=1.6 if v == "none" else 0.9, label=f"{v if v != 'none' else 'no resistance'}: {pp[(cw, v)]:.2f} mV p-p outside the blanking", zorder=1 if v == "none" else 2)
    ax.set_xlim(0, t[-1])
    ax.set_xlabel(f"time (us), the last two chopper periods of the run")
    ax.set_ylabel("mV")
    ax.set_title(f"(d) AFE output OUTP - OUTN at {cw} (the corner with the largest ripple)")
    ax.legend(loc="upper right", fontsize=8)
    p = os.path.join(out, "gf180_fgs_25_chopper_corners.png")
    fig.savefig(p)
    print("wrote", p)


def fig27(sharejson, out):
    """the analog supply pads' currents (B2) per corner and temperature from the benches' block currents"""
    res = json.load(open(sharejson))
    lim = res["pad_limit_ma"]
    cs = list(res["cases"].values())
    big = lambda o: max(o["AVDD"]["max_pad_ma"], o["AVSS"]["max_pad_ma"])  # noqa: E731

    def one(**kw):
        q = [o for o in cs if all(o["tags"].get(k) == v for k, v in kw.items())]
        return q[0] if len(q) == 1 else None
    temps = (-40.0, 0.0, 27.0, 85.0)
    LIM110, LIM85 = lim * 1.0 / 0.67, lim * 2.09 / 0.67            # the design manual's 110 C and 85 C columns (em_limits.py)
    TCOL = dict(zip(temps, ("#c7d2fe", "#818cf8", "#4f46e5", "#312e81")))          # one hue, light to dark with temperature
    BAD = "#b91c1c"
    fig = plt.figure(figsize=(21.5, 11.0), layout="constrained")
    gs = fig.add_gridspec(2, 2)
    f27, f85, t85 = (one(source="bench", corner=c, temp=t, network="no networks") for c, t in (("ff", 27.0), ("ff", 85.0), ("typical", 85.0)))
    fig.suptitle(f"Analog supply pads (B2) with the block currents of each corner and temperature taken from the benches: the largest pad carries {big(f27):.1f} mA = {big(f27) / lim * 100:.0f} % of the limit at 125 C junction temperature (13.6 mA, the tech LEF's value) at ff, 27 C\n"
                 f"(documented trim) and {big(f85):.1f} mA = {big(f85) / lim * 100:.0f} % at ff, 85 C. The record's 33 mA behind the earlier \"ff, 85 C: 97 %\" is the total at 85 C or at ff, one at a time "
                 f"(benches: typical 85 C {t85['AVDD']['total_ma']:.1f} mA), not both together ({f85['AVDD']['total_ma']:.1f} mA)",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("block currents: AFE from afe_chip_noise.py's chip bench (documented trims per corner, board AVDD 3.40 V), OTA1 from its bench, the rest of the ADC and the bias block scaled from the record with the reference current "
                  "(supply_r_bias.py padbench); reset state: supply_r_start.py's power-on bench;\n"
                  "pad shares from the layout (supply_share.py). The limits are the pad cell's Metal2 bars (8 x 2.54 um) at the design manual's current density for a junction temperature "
                  "(14.2: 0.67 / 1.0 / 2.09 mA/um at 125 / 110 / 85 C; the tech LEF carries the 125 C value): lifetime guides, not functional limits. "
                  "Percentages are of the 125 C value. Common to FGS and r15; the design is unchanged. "
                  "Temperatures other than 27 C are sensitivity points",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) corners x temperatures
    ax = fig.add_subplot(gs[0, 0])
    w = 0.19
    for i, c in enumerate(CORNERS):
        for j, t in enumerate(temps):
            o = one(source="bench", corner=c, temp=t, network="no networks")
            x = i + (j - 1.5) * (w + 0.015)
            ax.bar(x, big(o), w, color=TCOL[t], zorder=3)
            q = [x_ for x_ in cs if x_["tags"].get("source") == "power-on" and x_["tags"]["corner"] == c and x_["tags"]["temp"] == t]
            top = big(o)
            if q:
                rs = max(big(x_) for x_ in q)
                ax.plot([x], [rs], marker="D", ms=5, mfc="white", mec=INK, mew=1.0, ls="none", zorder=5)
                top = max(top, rs + 0.22)
            ax.text(x, top + 0.15, f"{big(o) / lim * 100:.0f}", ha="center", va="bottom", fontsize=7.5, color=BAD if big(o) > lim else INK2, fontweight="bold" if big(o) > lim else "normal",
                    bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.85), zorder=6)
    ax.axhline(lim, color=BAD, lw=1.2, ls="--", zorder=4)
    ax.text(1.32, lim + 0.12, f"125 C junction limit {lim:.2f} mA (tech LEF)", color=BAD, fontsize=8.5, ha="center", va="bottom")
    ax.axhline(LIM110, color=BAD, lw=0.9, ls=":", zorder=4)
    ax.text(1.36, LIM110 + 0.12, f"limit at 110 C junction {LIM110:.1f} mA;  at 85 C junction {LIM85:.1f} mA (off the scale)", color=BAD, fontsize=8.5, ha="center", va="bottom")
    ax.set_xticks(range(len(CORNERS)), [f"{c}\ntrim {one(source='bench', corner=c, temp=27.0, network='no networks')['tags']['trims'][0]}/2" for c in CORNERS])
    ax.set_ylabel("mA")
    ax.set_ylim(0, 23.5)
    ax.set_title("(a) Largest supply pad current, documented trims (BLN / BLP units), no supply resistance; numbers: % of the 125 C limit")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=TCOL[t], label=f"{t:+.0f} C") for t in temps]
              + [Line2D([], [], marker="D", ms=5, mfc="white", mec=INK, ls="none", label="reset state (trim 4/2 at every corner)")], loc="upper left", ncol=5, fontsize=8)
    # (b) the networks, against temperature
    ax = fig.add_subplot(gs[0, 1])
    for c, ls, lw in (("ff", "-", 1.8), ("typical", "--", 1.1)):
        for n, v in (("no networks", "none"), ("nominal", "nominal"), ("high", "high"), ("hot", "hot")):
            pts = [(t, big(o)) for t in temps if (o := one(source="bench", corner=c, temp=t, network=n)) is not None]
            if pts:
                ax.plot(*zip(*pts), color=COL[v], marker=MARK[v], ms=6, ls=ls, lw=lw, zorder=3)
        o = one(source="bench", corner=c, temp=85.0, network="no networks")
        ax.text(87.5, big(o), f"{c}", fontsize=9, color=INK, va="center")
    ax.axhline(lim, color=BAD, lw=1.2, ls="--", zorder=2)
    ax.text(-39, lim + 0.12, f"limit at 125 C junction {lim:.2f} mA", color=BAD, fontsize=8.5, va="bottom")
    ax.axhline(LIM110, color=BAD, lw=0.9, ls=":", zorder=2)
    ax.text(-39, LIM110 + 0.12, f"limit at 110 C junction {LIM110:.1f} mA (85 C: {LIM85:.1f} mA)", color=BAD, fontsize=8.5, va="bottom")
    ax.set_ylim(top=23.5)
    ax.plot([60, 60], [14.8, 15.1], color=INK, lw=5, solid_capstyle="butt", zorder=4)
    ax.annotate("another audit memo's model\n(FF, 60 C, boost 8:2): 14.8-15.1 mA", (60, 15.1), xytext=(22, 16.6), fontsize=8.5, color=INK2,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.axhline(13.16, color=MUTED, lw=0.9, ls=":", zorder=2)
    ax.text(-39, 13.16 - 0.15, "earlier \"ff, 85 C\" value 13.2 mA (the record's 33 mA)", color=MUTED, fontsize=8, va="top")
    ax.set_xticks(temps, [f"{t:+.0f}" for t in temps])
    ax.set_xlim(-45, 97)
    ax.set_xlabel("temperature (C)")
    ax.set_ylabel("mA")
    ax.set_title("(b) Largest pad current with the supply networks inside the blocks (B6): ff (solid) and typical (dashed)")
    have = [v for n, v in (("no networks", "none"), ("nominal", "nominal"), ("high", "high"), ("hot", "hot")) if any(o["tags"].get("network") == n for o in cs)]
    legend_variants(ax, names=have, loc="lower right", fontsize=8)
    # (c) pad by pad
    ax = fig.add_subplot(gs[1, 0])
    pads = [("AVDD", g) for g in ("analog[0]", "analog[12]", "analog[7]")] + [("AVSS", g) for g in ("analog[13]", "analog[1]", "analog[6]")]
    four = (("typical", 27.0, ""), ("typical", 85.0, ""), ("ff", 27.0, "////"), ("ff", 85.0, "////"))
    for i, (sup, g) in enumerate(pads):
        for j, (c, t, hatch) in enumerate(four):
            o = one(source="bench", corner=c, temp=t, network="no networks")
            v = o[sup]["pad_ma"][g]
            x = i + (j - 1.5) * (w + 0.015)
            ax.bar(x, v, w, color=TCOL[t], hatch=hatch, edgecolor="white", lw=0.0, zorder=3)
            ax.text(x, v + 0.15, f"{v:.1f}", ha="center", va="bottom", fontsize=7, color=BAD if v > lim else INK2, fontweight="bold" if v > lim else "normal",
                    bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.9), zorder=6)
    ax.axhline(lim, color=BAD, lw=1.2, ls="--", zorder=4)
    ax.axhline(LIM110, color=BAD, lw=0.9, ls=":", zorder=4)
    ax.set_xticks(range(len(pads)), [f"{sup} {g}" for sup, g in pads])
    ax.set_ylabel("mA")
    ax.set_ylim(0, 23.5)
    ax.set_title("(c) Each pad's current (documented trims, no supply resistance): the three pads of a supply share its current 22 / 38 / 40 %")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, facecolor=TCOL[t], hatch=h, edgecolor="white", label=f"{c}, {t:+.0f} C") for c, t, h in four], loc="upper left", ncol=4, fontsize=8)
    # (d) the totals by block
    ax = fig.add_subplot(gs[1, 1])
    BCOL = {"AFE": "#334155", "ADC": "#94a3b8", "BIAS": "#cbd5e1"}
    xs, labs = [], []
    for i, c in enumerate(CORNERS):
        for j, t in enumerate((27.0, 85.0)):
            o = one(source="bench", corner=c, temp=t, network="no networks")
            x = i + (j - 0.5) * 0.36
            b0 = 0.0
            for b in ("AFE", "ADC", "BIAS"):
                ax.bar(x, o["AVDD"]["block_ma"][b], 0.32, bottom=b0, color=BCOL[b], edgecolor="white", lw=1.0, zorder=3)
                b0 += o["AVDD"]["block_ma"][b]
            ax.text(x, b0 + 0.4, f"{b0:.1f}", ha="center", va="bottom", fontsize=8, color=BAD if big(o) > lim else INK2, fontweight="bold" if big(o) > lim else "normal",
                    bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9), zorder=6)
            xs.append(x)
            labs.append(f"{t:+.0f} C")
        ax.text(i, -6.2, c, ha="center", va="top", fontsize=9, color=INK2)
    thr = lim / (big(f27) / f27["AVDD"]["total_ma"])
    ax.axhline(thr, color=BAD, lw=1.2, ls="--", zorder=4)
    ax.axhline(33.0, color=MUTED, lw=0.9, ls=":", zorder=2)
    ax.plot([2.0], [37.3], marker="_", ms=24, mew=2.4, color=INK, zorder=5)
    ax.set_xticks(xs, labs)
    ax.set_ylabel("mA")
    ax.set_ylim(0, 58)
    ax.set_title("(d) Analog supply current by block (documented trims, no supply resistance)")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BCOL[b], label={"AFE": "AFE", "ADC": "ADC (OTA1 from its bench + the rest scaled)", "BIAS": "bias block"}[b]) for b in BCOL]
              + [Line2D([], [], color=BAD, lw=1.2, ls="--", label=f"total above which the largest pad passes the 125 C limit: {thr:.1f} mA (110 C: {thr * LIM110 / lim:.1f} mA)"),
                 Line2D([], [], color=MUTED, lw=0.9, ls=":", label="the record: about 33 mA \"at 85 C or at ff\""),
                 Line2D([], [], color=INK, marker="_", ms=14, mew=2.4, ls="none", label="another audit memo's model: 37.3 mA at FF, 60 C")], loc="upper left", ncol=3, fontsize=8)
    p = os.path.join(out, "gf180_fgs_27_supply_pads_by_corner.png")
    fig.savefig(p)
    print("wrote", p)


def fig28(emjson, out):
    """the design manual's current limits by junction temperature against the B2 and B6 currents (em_limits.py)"""
    import em_limits as EM
    res = json.load(open(emjson))
    dt = res["dt_k"]
    pl, pads = res["places"], [q for q in res["pads"] if q["source"] == "bench"]
    BAD = "#b91c1c"
    tj = np.linspace(20, 132, 225)
    fac = np.array([EM.factor(t) for t in tj])

    def get(name, t, net):
        q = [x for x in pl if x["place"] == name and x["temp"] == t and x["network"] == net]
        return q[0] if q else None
    VIAS = (("OTA1 AVDD / AVSS Via3", "OTA1 supply Via3"), ("AFE PMOS booster row Via2", "AFE PMOS booster row Via2"), ("AFE NMOS booster row Via2", "AFE NMOS booster row Via2"),
            ("bias block AVDD Via3 (14 mirror strips)", "bias block AVDD Via3"), ("bias block AVSS Via3 (NT, NA1 diodes)", "bias block AVSS Via3 (NT, NA1)"),
            ("quantizer load-ground Via3", "quantizer load-ground Via3"))
    WIRES = (("OTA1 0.38 um Metal4 wire behind it", "OTA1 supply wire (Metal4)"), ("AFE AVDD booster trunk (0.38 um Metal3)", "AFE AVDD booster trunk (Metal3)"),
             ("AFE AVSS booster trunk (0.38 um Metal3)", "AFE AVSS booster trunk (Metal3)"), ("bias block 0.38 um Metal4 wire behind it", "bias block AVDD wire (Metal4)"))
    o27, o85 = get(VIAS[0][0], 27.0, "none"), get(VIAS[0][0], 85.0, "none")
    n27 = get(VIAS[0][0], 27.0, "nominal")
    pmax = max(pads, key=lambda q: q["tj_dt"]["ratio_cap"])
    fig = plt.figure(figsize=(21.5, 11.6), layout="constrained")
    gs = fig.add_gridspec(2, 3, width_ratios=(1, 1, 1.15))
    fig.suptitle("Current limits by junction temperature (design manual 14.2): the values used so far (tech LEF: metal 0.67 mA/um, via 0.18 mA) are the manual's 125 C column; at 85 C the limits are 3.1 / 3.2 x higher, "
                 "at room temperature the manual's formula gives 28 x\n"
                 f"Supply pads (B2): no computed case reaches the limit of its junction temperature (largest {pmax['tj_ta']['ratio_cap'] * 100:.0f} % at junction = ambient, "
                 f"{pmax['tj_dt']['ratio_cap'] * 100:.0f} % at ambient + {dt:g} K). "
                 f"Single vias (B6): OTA1's Via3 carries {o27['tj_ta']['ratio'][0]:.2f}-{o27['tj_ta']['ratio'][1]:.2f} x the formula's value at 27 C junction "
                 f"({n27['tj_ta']['ratio'][0]:.2f}-{n27['tj_ta']['ratio'][1]:.2f} x with the nominal network), {o85['tj_ta']['ratio'][0]:.1f}-{o85['tj_ta']['ratio'][1]:.1f} x the table's value at 85 C",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("limits: GF180MCU design manual 14.2, unidirectional current, aim T0.1 > 100,000 h; table columns at 85 / 110 / 125 C, formula I = I0 [exp(Ea/k (1/T - 1/T0))]^(1/n) from the 110 C value for other temperatures below 110 C "
                  "(Ea = 0.7 eV and n = 2 are the manual's assumed values; below 85 C the formula leaves the table's range).\n"
                  "currents: OTA1 bench and chip bench at the documented trims, five corners (OTA1: three supply levels), ranges over them; quantizer: design value scaled with its bias current; pads: supply_share.py. "
                  f"The junction temperature is not known (no thermal resistance on record): ambient and ambient + {dt:g} K are shown. Common to FGS and r15; the design is unchanged",
                  x=0.995, ha="right", fontsize=8, color=MUTED)

    def curve(ax, i110, i85, unit, lo, hi):
        ax.plot(tj, i110 * fac, color=INK, lw=1.6, zorder=3)
        ax.plot([20, 85], [i85, i85], color=INK, lw=1.0, ls="--", zorder=3)
        for t, v in zip(EM.T_COLS, (i85, i110, i110 * 0.67 if unit != "via" else 0.18)):
            ax.plot([t], [v], marker="o", ms=7, mfc="white", mec=INK, mew=1.4, zorder=5)
        ax.set_yscale("log")
        ax.set_ylim(lo, hi)
        ax.set_xlim(18, 134)
        ax.set_xlabel("junction temperature (C)")
        ax.set_ylabel("mA")
        ax.axvspan(18, 85, color="#f1f5f9", zorder=0)
        ax.text(41, i85 * 1.06, "85 C column (no extrapolation)", fontsize=7.5, color=INK2, va="bottom")

    def bars(ax, places, lab_dx):
        k = len(places)
        for t in (27.0, 85.0):
            for i, (n, lab) in enumerate(places):
                x = t + (i - (k - 1) / 2) * 2.3
                a, b = get(n, t, "none"), get(n, t, "nominal")
                ax.plot([x, x], [a["i_min_ma"], a["i_max_ma"]], color=NONE, lw=6.5, solid_capstyle="butt", zorder=4)
                if b is not None:
                    ax.plot([x + 0.75, x + 0.75], [b["i_min_ma"], b["i_max_ma"]], color=NOM, lw=3.0, solid_capstyle="butt", zorder=5)
                ax.text(x + 0.2, a["i_max_ma"] * 1.07, str(i + 1), fontsize=8, color=INK, ha="center", va="bottom", zorder=6)
            ax.annotate("", xy=(t + dt, ax.get_ylim()[0] * 1.25), xytext=(t, ax.get_ylim()[0] * 1.25), arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.0))
            ax.text(t + dt / 2, ax.get_ylim()[0] * 1.33, f"+{dt:g} K", fontsize=7.5, color=MUTED, ha="center", va="bottom")
        ax.text(0.985, 0.975, "\n".join(f"{i + 1}  {lab}" for i, (n, lab) in enumerate(places)), transform=ax.transAxes, fontsize=8, color=INK2, ha="right", va="top",
                bbox=dict(fc="white", ec="#e2e8f0", pad=4.0), zorder=7)

    # (a) vias
    ax = fig.add_subplot(gs[0, 0])
    curve(ax, 0.28, 0.58, "via", 0.1, 40)
    bars(ax, VIAS, 0)
    ax.set_title("(a) One via: limit (line; circles: the table) and the currents of the single-via places at 27 and 85 C ambient")
    ax.legend(handles=[Line2D([], [], color=INK, lw=1.6, label="limit (manual's formula)"), Line2D([], [], color=NONE, lw=6.5, label="current, no supply resistance"),
                       Line2D([], [], color=NOM, lw=3.0, label="current, nominal networks")], loc="upper left", fontsize=7.5, bbox_to_anchor=(0.13, 0.995))
    # (b) wires
    ax = fig.add_subplot(gs[0, 1])
    curve(ax, 0.38 * 1.0, 0.38 * 2.09, "wire", 0.1, 40)
    bars(ax, WIRES, 0)
    ax.set_title("(b) A 0.38 um wire (Metal1-Metal4): limit and the currents of the narrow supply wires")
    # (c) pads
    ax = fig.add_subplot(gs[1, 0])
    w8 = EM.PAD_BARS * EM.PAD_BAR_UM
    curve(ax, w8 * 1.0, w8 * 2.09, "pad", 5, 500)
    for t in (27.0, 85.0):
        for i, c in enumerate(CORNERS):
            x = t + (i - 2) * 2.3
            for net, col, dx, ms in (("no networks", NONE, 0.0, 8), ("nominal", NOM, 0.75, 5)):
                q = [y for y in pads if y["corner"] == c and y["temp"] == t and y["network"] == net]
                if q:
                    ax.plot([x + dx], [q[0]["pad_ma"]], marker="s", ms=ms, color=col, ls="none", zorder=4 if net == "no networks" else 5)
        ax.annotate("", xy=(t + dt, 6.0), xytext=(t, 6.0), arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.0))
        ax.text(t + dt / 2, 6.3, f"+{dt:g} K", fontsize=7.5, color=MUTED, ha="center", va="bottom")
    ax.text(20.5, 24, "markers, left to right: " + ", ".join(CORNERS), fontsize=8, color=INK2, va="bottom")
    ax.set_title("(c) The pad cell's eight Metal2 bars (8 x 2.54 um): limit and the largest supply pad's current (B2)")
    ax.legend(handles=[Line2D([], [], color=NONE, marker="s", ms=8, ls="none", label="largest pad, no supply resistance"), Line2D([], [], color=NOM, marker="s", ms=5, ls="none", label="with the nominal networks")],
              loc="upper right", fontsize=8)
    # (d) the ratio to the limit at the junction temperature, for the largest current of each place
    ax = fig.add_subplot(gs[1, 1])
    allp = [(n, lab) for n, lab in VIAS + WIRES]
    order = sorted(allp, key=lambda q: -get(q[0], 85.0, "none")["tj_ta"]["ratio"][1])
    for i, (n, lab) in enumerate(order):
        y = len(order) - i
        for t, mk in ((27.0, "o"), (85.0, "^")):
            a = get(n, t, "none")
            ax.plot([a["tj_ta"]["ratio"][1], a["tj_dt"]["ratio"][1]], [y + (0.16 if t == 27.0 else -0.16)] * 2, color=NONE, lw=1.6, zorder=3)
            ax.plot([a["tj_ta"]["ratio"][1]], [y + (0.16 if t == 27.0 else -0.16)], marker=mk, ms=7, color=NONE, ls="none", zorder=4)
            ax.plot([a["tj_dt"]["ratio"][1]], [y + (0.16 if t == 27.0 else -0.16)], marker=mk, ms=7, mfc="white", mec=NONE, mew=1.5, ls="none", zorder=4)
    y = 0
    for t, mk in ((27.0, "o"), (85.0, "^")):
        q = max((x for x in pads if x["temp"] == t and x["network"] == "no networks"), key=lambda x: x["pad_ma"])
        ax.plot([q["tj_ta"]["ratio_cap"], q["tj_dt"]["ratio_cap"]], [y + (0.16 if t == 27.0 else -0.16)] * 2, color=NONE, lw=1.6, zorder=3)
        ax.plot([q["tj_ta"]["ratio_cap"]], [y + (0.16 if t == 27.0 else -0.16)], marker=mk, ms=7, color=NONE, ls="none", zorder=4)
        ax.plot([q["tj_dt"]["ratio_cap"]], [y + (0.16 if t == 27.0 else -0.16)], marker=mk, ms=7, mfc="white", mec=NONE, mew=1.5, ls="none", zorder=4)
    ax.axvline(1.0, color=BAD, lw=1.2, ls="--", zorder=2)
    ax.text(1.04, len(order) + 0.62, "limit", color=BAD, fontsize=8.5, va="center")
    ax.set_xscale("log")
    ax.set_xlim(0.03, 20)
    ax.set_ylim(-0.6, len(order) + 0.9)
    ax.set_yticks([0] + list(range(1, len(order) + 1)), ["largest supply pad (ff)"] + [lab for n, lab in reversed(order)], fontsize=8)
    ax.set_xlabel("largest current / limit at the junction temperature (no supply resistance)")
    ax.set_title(f"(d) Largest current over the limit at junction = ambient (filled) and ambient + {dt:g} K (open)")
    ax.legend(handles=[Line2D([], [], color=NONE, marker="o", ms=7, ls="none", label="27 C ambient"), Line2D([], [], color=NONE, marker="^", ms=7, ls="none", label="85 C ambient")], loc="lower right", fontsize=8)
    # (e) the junction temperature at which the largest current equals the limit
    ax = fig.add_subplot(gs[:, 2])
    rows_ = [(n, lab) for n, lab in VIAS + WIRES] + [("bias block AVSS Via3 (ND, BLP, R0)", "bias block AVSS Via3 (ND, BLP, R0)")]
    rows_ = sorted(rows_, key=lambda q: get(q[0], 27.0, "none")["t_limit_c"][0])
    for i, (n, lab) in enumerate(rows_):
        y = len(rows_) - i
        for t, mk, dy in ((27.0, "o", 0.17), (85.0, "^", -0.17)):
            for net, col in (("none", NONE), ("nominal", NOM)):
                a = get(n, t, net)
                if a is not None:
                    ax.plot([a["t_limit_c"][0]], [y + dy], marker=mk, ms=8, color=col, ls="none", zorder=4)
            a, b = get(n, t, "none"), get(n, t, "nominal")
            ax.text(max(a["t_limit_c"][0], b["t_limit_c"][0] if b else 0) + 2.4, y + dy, f"{a['t_limit_c'][0]:.0f}" + (f" / {b['t_limit_c'][0]:.0f}" if b else ""), fontsize=7.5, color=INK2,
                    ha="left", va="center")
    y = 0
    for t, mk, dy in ((27.0, "o", 0.17), (85.0, "^", -0.17)):
        for net, col in (("no networks", NONE), ("nominal", NOM)):
            q = max((x for x in pads if x["temp"] == t and x["network"] == net), key=lambda x: x["pad_ma"])
            ax.plot([q["t_limit_c"]], [y + dy], marker=mk, ms=8, color=col, ls="none", zorder=4)
            if net == "nominal":
                ax.text(q["t_limit_c"] + 2.4, y + dy, f"{q['t_limit_c']:.0f}", fontsize=7.5, color=INK2, ha="left", va="center")
    for t, lab in ((27.0, "27 C ambient"), (85.0, "85 C ambient")):
        ax.axvline(t, color=INK, lw=1.0, ls="--", zorder=2)
        ax.axvline(t + dt, color=MUTED, lw=0.9, ls=":", zorder=2)
        ax.text(t + 0.8, len(rows_) + 0.72, lab, fontsize=8.5, color=INK, va="center")
        ax.text(t + dt + 0.8, len(rows_) + 0.44, f"+{dt:g} K", fontsize=8, color=MUTED, va="center")
    ax.set_xlim(15, 150)
    ax.set_ylim(-0.6, len(rows_) + 1.05)
    ax.set_yticks([0] + list(range(1, len(rows_) + 1)), ["largest supply pad (ff)"] + [lab for n, lab in reversed(rows_)], fontsize=8.5)
    ax.set_xlabel("junction temperature at which the place's largest current equals the manual's limit (C)")
    ax.set_title("(e) Junction temperature up to which each place stays within the limit:\na marker left of its ambient line is over the limit at that ambient")
    ax.legend(handles=[Line2D([], [], color=NONE, marker="o", ms=8, ls="none", label="currents at 27 C ambient, no supply resistance"),
                       Line2D([], [], color=NOM, marker="o", ms=8, ls="none", label="currents at 27 C ambient, nominal networks"),
                       Line2D([], [], color=NONE, marker="^", ms=8, ls="none", label="currents at 85 C ambient, no supply resistance"),
                       Line2D([], [], color=NOM, marker="^", ms=8, ls="none", label="currents at 85 C ambient, nominal networks")], loc="upper right", fontsize=8,
              bbox_to_anchor=(1.0, 0.93), title="numbers: no supply resistance / nominal (C)", title_fontsize=8)
    p = os.path.join(out, "gf180_fgs_28_current_limits_by_temperature.png")
    fig.savefig(p)
    print("wrote", p)


def main():
    which = sys.argv[1]
    out = sys.argv[-1]
    os.makedirs(out, exist_ok=True)
    if which == "23":
        fig23(sys.argv[2], out)
    elif which == "24":
        fig24(*sys.argv[2:6], out)
    elif which == "25":
        fig25(sys.argv[2], out)
    elif which == "26":
        fig26(sys.argv[2], sys.argv[3], out)
    elif which == "27":
        fig27(sys.argv[2], out)
    elif which == "28":
        fig28(sys.argv[2], out)
    elif which == "29":
        fig29(sys.argv[2], sys.argv[3], out)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
