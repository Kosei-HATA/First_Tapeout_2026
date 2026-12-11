#!/usr/bin/env python3
"""Figures 18 to 21 of the audit of FGS (12/12, eighth round): what round 7 left open of item B6
(gf180/tapeout/pex/supply_r_bias.py, ota1_bw.py, supply_r_chop.py, supply_r_quant.py; the mirror's network from
supply_ladder_bias.py).

Figure 18 (the bias block's supplies: the PMOS mirror on one 0.38 um wire, every NMOS strip and the reference resistor
behind single Via3s):
  (a) the level of each output's sources below the pad's AVDD, in the order of the strips along the wire
  (b) the level of each NMOS group's sources (and of the reference resistor's ground end) above AVSS
  (c) each output's current against the block without networks: the AVDD side alone, the AVSS side alone, both
  (d) OTA1's supply current corner by corner: without any network, with the bias block's networks alone, with OTA1's
      own networks alone (figure 15), with both
  (e) the loop's unity-gain frequency, same cases
  (f) the reference current on the chip bench, documented trims and largest trims
Figure 19 (the AFE on the chip bench with the bias block's networks, alone and with the booster trunks):
  (a) input noise, (b) the input pairs' VDS - VDSAT, (c) the bias currents the AFE receives, (d) supply current
Figure 20 (OTA1's bandwidth in the loop):
  (a) the integrator loop's gain and phase: bench against the fitted stage model, per case
  (b) the virtual ground in the loop: the model against the transistor runs
  (c) the sine test (ENOB from DATA SINAD) per case, and the sweep of OTA1's gm that shows where the test responds
Figure 21 (the chopped AFE and the quantizer):
  (a) the AFE's output over two chopper periods with the booster trunks, (b) the mean of each chopper phase per case,
  (c) the quantizer's thresholds with resistance in its DVDD and with the bias block's networks, (d) the runs' numbers
Figure 22 (the extracted ADC loop with the bias block's and OTA1's networks): as figure 17, with the runs of round 7

usage: gf180/tools/venv310/bin/python figs_more8.py 18 SUPPLY_R_BIAS.json SUPPLY_R.json OUTDIR
       gf180/tools/venv310/bin/python figs_more8.py 19 SUPPLY_R_BIAS.json SUPPLY_R.json OUTDIR
       gf180/tools/venv310/bin/python figs_more8.py 20 OTA1_BW_DIR OUTDIR
       gf180/tools/venv310/bin/python figs_more8.py 21 SUPPLY_R_CHOP_DIR SUPPLY_R_QUANT.json OUTDIR
       gf180/tools/venv310/bin/python figs_more8.py 22 SUPPLY_R_DIR SUPPLY_R_BIAS_DIR OUTDIR
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402,F401
from vizstyle import INK, INK2, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

NONE, NOM, HIGH = "#94a3b8", "#4f46e5", "#b45309"
COL = {"none": NONE, "nominal": NOM, "high": HIGH}
MARK = {"none": "o", "nominal": "s", "high": "^"}
RNAME = {"nominal": "nominal: via 4.5 ohm, metal 0.090 ohm/sq", "high": "high: via 15 ohm, metal 0.104 ohm/sq"}
CORNERS = ("typical", "ss", "ff", "fs", "sf")
ORDER = ("gp", "nt", "tb", "ta", "tc", "nc", "bln", "bna", "nd", "na1", "na2", "iq", "itst")     # along the wire from via A; iq, itst behind via B
LABEL = {"gp": "GP\n(reference)", "nt": "NT\nAFE tails", "tb": "TB", "ta": "TA", "tc": "TC", "nc": "NC", "bln": "BLN\nAFE boost", "bna": "BNA\n(BLP)", "nd": "ND",
         "na1": "NA1\nOTA1 tail", "na2": "NA2\nOTA2", "iq": "IQ\nquantizer", "itst": "ITST"}


def rows(res, **kw):
    return [x for x in res if x["ok"] and all(x.get(k) == v for k, v in kw.items())]


def one(res, **kw):
    hit = rows(res, **kw)
    assert len(hit) == 1, (kw, len(hit))
    return hit[0]


def bar(ax, x, a, b, r, filled=True):
    """a marker at a (bulks on the local taps) and a bar to b (bulks at the pad's level)"""
    ax.plot([x, x], [a, b], color=COL[r], lw=2, solid_capstyle="round", zorder=2)
    ax.plot(x, a, MARK[r], color=COL[r], ms=6.5, mec="white" if filled else COL[r], mfc=COL[r] if filled else "white", mew=0.8 if filled else 1.4, zorder=3)


VAR = {("nominal", "local"): "nominal", ("nominal", "global"): "nominal_gbulk", ("high", "local"): "high", ("high", "global"): "high_gbulk"}
SIDE = {"dd": "", "ss": "s_", "ds": "ds_"}
NGRP = ("g1", "r0", "nd", "blp", "nc", "na2", "nt", "na1", "rdiv")
NLABEL = {"g1": "MN1\n(reference\ndiode)", "r0": "R0\n(reference\nresistor)", "nd": "ND\ndiode", "blp": "BLP\nmirror", "nc": "NC", "na2": "NA2", "nt": "NT\nAFE tail\nreference",
          "na1": "NA1\nOTA1 tail\nreference", "rdiv": "cascode\nstring"}


def fig18(res, old, out):
    R = [x for x in res if x["job"].startswith("ota1_") and x["ok"]]
    A = [x for x in res if x["job"].startswith("afe_") and x["ok"] and not x["case"].startswith("mc") and x["r"] == "none"]
    base = one(R, variant="cnone", job="ota1_A_typical_none")
    typ = {(sd, r, bk): one(R, variant="c" + SIDE[sd] + VAR[(r, bk)], job="ota1_A_typical_none") for sd in SIDE for (r, bk) in VAR
           if rows(R, variant="c" + SIDE[sd] + VAR[(r, bk)], job="ota1_A_typical_none")}
    key = lambda x: (x["case"], x["phase"], x["temp"], x["avdd"])  # noqa: E731
    b0 = {key(x): x for x in rows(R, variant="cnone") if not x["case"].startswith("mc")}
    rat = {}
    for (r, bulk), v in VAR.items():
        for rr in ("none", r):
            q = [(x["iss"] / b0[key(x)]["iss"], x["T_ugf_hz"] / b0[key(x)]["T_ugf_hz"], x["A_dc_db"] - b0[key(x)]["A_dc_db"], x["PM_deg"], x["ib_na1"] / b0[key(x)]["ib_na1"],
                  x["ib_iq"] / b0[key(x)]["ib_iq"], x["ib_gp"] / b0[key(x)]["ib_gp"]) for x in rows(R, variant="cds_" + v, r=rr) if not x["case"].startswith("mc") and key(x) in b0]
            assert len(q) == 60, (v, rr, len(q))
            rat[(r, bulk, rr != "none")] = np.array(q)
    alone = np.vstack([rat[(r, b, False)] for r in ("nominal", "high") for b in ("local", "global")])
    both = {r: np.vstack([rat[(r, b, True)] for b in ("local", "global")]) for r in ("nominal", "high")}
    fig = plt.figure(figsize=(19.5, 13.2), layout="constrained")
    gs = fig.add_gridspec(2, 3, width_ratios=[1.25, 1.0, 1.25])
    pct = lambda a: f"{(a.min() - 1) * 100:+.0f} to {(a.max() - 1) * 100:+.0f} %"  # noqa: E731
    fig.suptitle(f"The bias block's supplies in the FGS layout: the PMOS mirror hangs on one 0.38 um wire fed at one end, and every NMOS strip, with the reference resistor's ground end, on its own single Via3.\n"
                 f"With both in the netlist the reference current moves by {pct(alone[:, 6])}, OTA1's tail reference (NA1) by {pct(alone[:, 4])}, the quantizer's IQ by {pct(alone[:, 5])}; the raised grounds of the "
                 f"NMOS diodes partly undo the loss downstream.\nOTA1 with these and its own networks draws {pct(both['nominal'][:, 0])} (high resistance: {pct(both['high'][:, 0])}); "
                 f"loop unity-gain frequency x {both['nominal'][:, 1].min():.2f}-{both['nominal'][:, 1].max():.2f} (high: x {both['high'][:, 1].min():.2f}-{both['high'][:, 1].max():.2f}), "
                 f"phase margin {min(both['nominal'][:, 3].min(), both['high'][:, 3].min()):.1f} deg or more",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("extracted eeg_bias with its supply networks from the FGS layout (supply_ladder_bias.py) in the chip's state (AFE_IBIAS 3, booster trims of each corner, BLN, BLP and IQ loaded); "
                  "(a)-(e): OTA1 bench of adc_block_mc.py, (a)-(c) typical, 27 C, 3.3 V; (d), (e): AVDD 3.3 V, phase A; 5 corners x 27 / 85 C x 3 supplies x 2 phases behind the title's ranges; "
                  "(f): chip bench of the AFE (afe_chip_noise.py), board AVDD 3.40 V", x=0.995, ha="right", fontsize=8, color=MUTED)
    leg_r = [Line2D([], [], marker=MARK[r], color=COL[r], ls="", ms=7, label=RNAME[r]) for r in ("nominal", "high")]
    leg_bar = Line2D([], [], color=INK2, lw=2, label="bar: bulks on the local taps (marker)\nto bulks at the pad's level (end)")
    # (a) the AVDD side
    xs = np.arange(len(ORDER))
    ax = fig.add_subplot(gs[0, 0])
    top = max(typ[("ds", "high", bk)]["vsb_" + n] for bk in ("local", "global") for n in ORDER) * 1e3
    for r, off in (("nominal", -0.15), ("high", 0.15)):
        for i, n in enumerate(ORDER):
            bar(ax, i + off, typ[("ds", r, "local")]["vsb_" + n] * 1e3, typ[("ds", r, "global")]["vsb_" + n] * 1e3, r)
    ax.axvspan(len(ORDER) - 2.5, len(ORDER) - 0.5, color="#f1f5f9", zorder=0)
    ax.text(len(ORDER) - 1.5, top * 1.12, "behind\nthe other Via3", ha="center", va="top", fontsize=8, color=INK2)
    ax.annotate("Via3, then 0.38 um wire\n(566 squares) along the strips", (0, typ[("ds", "high", "local")]["vsb_gp"] * 1e3), xytext=(0.3, top * 0.08), fontsize=8, color=INK2,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.7))
    ax.set_xticks(xs, [LABEL[n] for n in ORDER], fontsize=7.5)
    ax.set_ylim(0, top * 1.18)
    ax.set_ylabel("mV below the pad-side AVDD")
    ax.set_title("(a) AVDD side: level of each mirror output's sources (strips in wire order)")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=leg_r + [leg_bar], loc="upper left", fontsize=8, bbox_to_anchor=(0.0, 0.9))
    # (b) the AVSS side
    ax = fig.add_subplot(gs[0, 1])
    topn = max(typ[("ds", "high", bk)]["vsn_" + n] for bk in ("local", "global") for n in NGRP) * 1e3
    for r, off in (("nominal", -0.15), ("high", 0.15)):
        for i, n in enumerate(NGRP):
            bar(ax, i + off, typ[("ds", r, "local")]["vsn_" + n] * 1e3, typ[("ds", r, "global")]["vsn_" + n] * 1e3, r)
    for x0, x1, t in ((-0.5, 0.5, "two\nVia3s"), (0.5, 3.5, "one Via3 and 0.38 um wires"), (3.5, 5.5, "one Via3"), (5.5, 7.5, "one Via3"), (7.5, 8.5, "one\nVia3")):
        ax.axvspan(x0, x1, color="#f1f5f9" if int(x0 + 0.5) in (0, 4, 8) else "white", zorder=0)
        ax.text((x0 + x1) / 2, topn * 1.16, t, ha="center", va="top", fontsize=8, color=INK2)
    ax.set_xticks(range(len(NGRP)), [NLABEL[n] for n in NGRP], fontsize=7.5)
    ax.set_ylim(0, topn * 1.2)
    ax.set_ylabel("mV above the pad-side AVSS")
    ax.set_title("(b) AVSS side: level of each NMOS group's sources")
    ax.grid(axis="x", visible=False)
    # (c) the outputs' currents: one side at a time and both
    ax = fig.add_subplot(gs[0, 2])
    ax.axhline(100, color=NONE, lw=1.2, zorder=1)
    ax.axvspan(len(ORDER) - 2.5, len(ORDER) - 0.5, color="#f1f5f9", zorder=0)
    for r, bk in (("nominal", "local"), ("high", "global")):
        for sd, ls, filled, lw in (("dd", (0, (4, 2)), False, 1.0), ("ss", (0, (1, 2)), False, 1.0), ("ds", "-", True, 1.8)):
            if (sd, r, bk) not in typ:
                continue
            y = [typ[(sd, r, bk)]["ib_" + n] / base["ib_" + n] * 100 for n in ORDER]
            ax.plot(xs[:-2], y[:-2], color=COL[r], lw=lw, ls=ls, zorder=2)
            ax.plot(xs[-2:], y[-2:], color=COL[r], lw=lw, ls=ls, zorder=2)
            ax.plot(xs, y, MARK[r], color=COL[r], ms=6.5 if filled else 5, mec="white" if filled else COL[r], mfc=COL[r] if filled else "white", mew=0.8 if filled else 1.2, ls="", zorder=3)
            if sd == "ds":
                for n in ("gp", "na1", "iq"):
                    i = ORDER.index(n)
                    ax.annotate(f"{y[i] - 100:+.0f} %", (i, y[i]), xytext=(0, -12 if r == "high" and n != "iq" else 7), textcoords="offset points", ha="center", fontsize=8, color=COL[r])
    ax.set_xticks(xs, [LABEL[n] for n in ORDER], fontsize=7.5)
    ax.set_ylabel("% of the current without the networks")
    ax.set_title("(c) Current of each mirror output: one side at a time, and both")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Line2D([], [], color=INK2, lw=1.0, ls=(0, (4, 2)), marker="s", mfc="white", ms=5, label="AVDD wire alone"),
                       Line2D([], [], color=INK2, lw=1.0, ls=(0, (1, 2)), marker="s", mfc="white", ms=5, label="AVSS vias alone"),
                       Line2D([], [], color=INK2, lw=1.8, marker="s", mec="white", ms=6.5, label="both"),
                       Line2D([], [], marker="s", color=NOM, ls="", ms=7, label="nominal, bulks on local taps"),
                       Line2D([], [], marker="^", color=HIGH, ls="", ms=7, label="high, bulks at pad level")], loc="lower left", fontsize=8, ncols=2)
    # (d), (e) OTA1 by corner
    groups = [(c, t) for c in CORNERS for t in (27.0, 85.0)]
    O = [x for x in old if x["job"].startswith("ota1_") and x["ok"] and not x["swap"] and not x["case"].startswith("mc")]
    for k, (kk, sc, title, ylim) in enumerate((("iss", 1e3, "(d) OTA1 supply current = current through its one Via3 (mA)", (0, 6.9)),
                                               ("T_ugf_hz", 1e-6, "(e) Unity-gain frequency of the integrator loop (MHz)", (0, 150)))):
        ax = fig.add_subplot(gs[1, 0] if k == 0 else gs[1, 1])
        gg = groups if k == 0 else [(c, 27.0) for c in CORNERS]
        for i, (c, t) in enumerate(gg):
            if k == 0 and i % 2 == 0:
                ax.axvspan(i - 0.5, i + 1.5, color="#f8fafc" if (i // 2) % 2 == 0 else "white", zorder=0)
            y0 = one(R, variant="cnone", case=c, temp=t, avdd=3.3, phase="A", r="none")[kk] * sc
            ax.plot(i - 0.32, y0, MARK["none"], color=NONE, ms=6.5, zorder=3)
            for r, off in (("nominal", -0.16), ("high", 0.16)):
                a, b = (one(R, variant="cds_" + VAR[(r, bk)], case=c, temp=t, avdd=3.3, phase="A", r="none")[kk] * sc for bk in ("local", "global"))
                bar(ax, i + off, a, b, r, filled=False)
                a2, b2 = (one(R, variant="cds_" + VAR[(r, bk)], case=c, temp=t, avdd=3.3, phase="A", r=r)[kk] * sc for bk in ("local", "global"))
                bar(ax, i + off + 0.14, a2, b2, r)
                a7, b7 = (one(O, case=c, temp=t, avdd=3.3, phase="A", r=r, bulk=bk)[kk] * sc for bk in ("local", "global"))
                ax.plot([i + off + 0.07] * 2, [a7, b7], color=COL[r], lw=1.0, alpha=0.45, zorder=1)
                ax.plot(i + off + 0.07, a7, "_", color=COL[r], ms=7, alpha=0.7, zorder=2)
            if i == 0:
                ax.annotate(f"{y0:.2f}" if kk == "iss" else f"{y0:.0f}", (i - 0.32, y0), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_xticks(range(len(gg)), [f"{c}\n{t:.0f} C" for c, t in gg])
        ax.set_xlim(-0.6, len(gg) - 0.3)
        ax.set_ylim(*ylim)
        ax.grid(axis="x", visible=False)
        ax.set_title(title)
        if kk == "iss":
            ax.axhline(3.33, color=INK2, lw=0.8, ls=(0, (4, 3)), zorder=1)
            ax.legend(handles=[Line2D([], [], marker="o", color=NONE, ls="", ms=7, label="no supply resistance anywhere"),
                               Line2D([], [], marker="s", color=NOM, mfc="white", mew=1.4, ls="", ms=7, label="bias block's networks alone (hollow)"),
                               Line2D([], [], marker="_", color=NOM, ls="", ms=9, alpha=0.7, label="OTA1's networks alone (figure 15)"),
                               Line2D([], [], marker="s", color=NOM, mec="white", ls="", ms=7, label="bias block's and OTA1's networks (filled)"),
                               Line2D([], [], marker="^", color=HIGH, mec="white", ls="", ms=7, label="the same at high resistance"),
                               Line2D([], [], color=INK2, lw=0.8, ls=(0, (4, 3)), label="design value of the tail: 3.33 mA")], loc="upper left", fontsize=8, ncols=2)
    # (f) the reference current on the chip bench: documented trims and the largest trims
    ax = fig.add_subplot(gs[1, 2])
    ax.axhline(100, color=NONE, lw=1.2, zorder=1)
    lo = 100.0
    for i, c in enumerate(CORNERS):
        if i % 2 == 0:
            ax.axvspan(i - 0.5, i + 0.5, color="#f8fafc", zorder=0)
        for st, pre, x0, filled in (("map", "c", -0.28, True), ("max", "m", 0.12, False)):
            n0 = rows(A, variant=pre + "none", case=c, phase="A", trims=st, avdd_board=3.4)
            for r, off in (("nominal", 0.0), ("high", 0.14)):
                v = [rows(A, variant=pre + "ds_" + VAR[(r, bk)], case=c, phase="A", trims=st, avdd_board=3.4) for bk in ("local", "global")]
                if not n0 or not v[0] or not v[1]:
                    continue
                a, b = (q[0]["ib_gp"] / n0[0]["ib_gp"] * 100 for q in v)
                bar(ax, i + x0 + off, a, b, r, filled=filled)
                lo = min(lo, a, b)
                if i == 0 and filled:
                    ax.annotate(f"{a - 100:+.1f} %", (i + x0 + off, min(a, b)), xytext=(-4 if r == "nominal" else 6, -11), textcoords="offset points", ha="center", fontsize=7.5, color=COL[r])
    ax.set_xticks(range(len(CORNERS)), CORNERS)
    ax.set_xlim(-0.6, len(CORNERS) - 0.4)
    ax.set_ylim(min(84.0, lo - 3), 102)
    ax.set_ylabel("% of the reference current without the networks")
    ax.set_title("(f) Reference current of the block on the chip bench (the AFE as load)")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Line2D([], [], marker="s", color=NOM, mec="white", ls="", ms=7, label="documented trims of the corner (filled)"),
                       Line2D([], [], marker="s", color=NOM, mfc="white", mew=1.4, ls="", ms=7, label="largest trims, BLN and BLP 8 units (hollow):\nmore current through the resistor's ground via")] + leg_r,
              loc="lower left", fontsize=8)
    p = os.path.join(out, "gf180_fgs_18_bias_supply_networks.png")
    fig.savefig(p)
    print("wrote", p)


def fig19(res, old, out):
    R = [x for x in res if x["job"].startswith("afe_") and x["ok"] and x["trims"] == "map" and not x["case"].startswith("mc")]
    var = {k: "cds_" + v for k, v in VAR.items()}
    key = lambda x: (x["case"], x["phase"], x["avdd_board"])  # noqa: E731
    b0 = {key(x): x for x in rows(R, variant="cnone")}
    assert len(b0) == 20, len(b0)
    q = {}
    for (r, bulk), v in var.items():
        for rr in ("none", r):
            hit = rows(R, variant=v, r=rr)
            assert len(hit) == 20, (v, rr, len(hit))
            for x in hit:
                n = b0[key(x)]
                q.setdefault((r, rr != "none"), []).append(((x["noise_total_nv"] / n["noise_total_nv"] - 1) * 100, (x["gain"] / n["gain"] - 1) * 100, (x["margin_p"] - n["margin_p"]) * 1e3,
                                                             (x["margin_n"] - n["margin_n"]) * 1e3, x["i_x423"] / n["i_x423"], x["i_x432"] / n["i_x432"], x["idd"] / n["idd"],
                                                             min(x["margin_p"], x["margin_n"]) * 1e3, x["noise_total_nv"]))
    q = {k: np.array(v) for k, v in q.items()}
    al = np.vstack([q[("nominal", False)], q[("high", False)]])
    bo = np.vstack([q[("nominal", True)], q[("high", True)]])
    fig = plt.figure(figsize=(19.5, 7.1), layout="constrained")
    gs = fig.add_gridspec(1, 4)
    fig.suptitle(f"The AFE with the bias block's supply networks, both rails (documented trim of each corner): alone they move the input noise by {al[:, 0].min():+.1f} to {al[:, 0].max():+.1f} %, "
                 f"the gain by {al[:, 1].min():+.2f} to {al[:, 1].max():+.2f} %, the input pairs' VDS - VDSAT by {al[:, 2].min():+.0f} to {al[:, 2].max():+.0f} mV (PMOS pair) and "
                 f"{al[:, 3].min():+.0f} to {al[:, 3].max():+.0f} mV (NMOS pair).\nWith the booster trunks as well: noise {bo[:, 0].min():+.1f} to {bo[:, 0].max():+.1f} %, gain {bo[:, 1].min():+.2f} to {bo[:, 1].max():+.2f} %, "
                 f"smallest VDS - VDSAT {bo[:, 7].min():.0f} mV (without any network: {min(min(x['margin_p'], x['margin_n']) for x in b0.values()) * 1e3:.0f} mV); "
                 f"highest noise {bo[:, 8].max():.3f} nVrms (without: {max(x['noise_total_nv'] for x in b0.values()):.3f})",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("chip bench of the documented noise table (afe_chip_noise.py: afe_top, eeg_bias, eeg_ref extracted on the chip wiring, pads, bond wires; one chopper phase), AFE_IBIAS 3, "
                  "0.5-100 Hz; bias networks from supply_ladder_bias.py (AVDD wire and AVSS vias), trunks from supply_ladder.py; phase A shown, both phases behind the title's ranges",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    groups = [(c, v) for c in CORNERS for v in (3.4, 3.45)]
    panels = ((lambda x: x["noise_total_nv"], "(a) Input-referred noise, 0.5-100 Hz (nVrms)", (4.6, 6.75)),
              (lambda x: min(x["margin_p"], x["margin_n"]) * 1e3, "(b) Smaller VDS - VDSAT of the two input pairs (mV)", (0, 330)),
              (lambda x: x["i_x423"] * 1e6, "(c) Booster bias BLN at the AFE (uA)", (0, 360)),
              (lambda x: x["idd"] * 1e3, "(d) Chip AVDD current (mA)", (0, 42)))
    for k, (f, title, ylim) in enumerate(panels):
        ax = fig.add_subplot(gs[k])
        for i, (c, v) in enumerate(groups):
            if i % 2 == 0:
                ax.axvspan(i - 0.5, i + 1.5, color="#f8fafc" if (i // 2) % 2 == 0 else "white", zorder=0)
            y0 = f(b0[(c, "A", v)])
            ax.plot(i - 0.32, y0, MARK["none"], color=NONE, ms=6.5, zorder=3)
            for r, off in (("nominal", -0.16), ("high", 0.16)):
                a, b = (f(one(R, variant=var[(r, bk)], case=c, avdd_board=v, phase="A", r="none")) for bk in ("local", "global"))
                bar(ax, i + off, a, b, r, filled=False)
                a2, b2 = (f(one(R, variant=var[(r, bk)], case=c, avdd_board=v, phase="A", r=r)) for bk in ("local", "global"))
                bar(ax, i + off + 0.14, a2, b2, r)
            if i == 0:
                ax.annotate(f"{y0:.3f}" if k == 0 else f"{y0:.0f}" if k < 3 else f"{y0:.1f}", (i - 0.32, y0), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_xticks(range(len(groups)), [f"{c}\n{v:g} V" for c, v in groups])
        ax.set_xlim(-0.6, len(groups) - 0.3)
        ax.set_ylim(*ylim)
        ax.grid(axis="x", visible=False)
        ax.set_title(title)
        if k == 1:
            ax.axhline(50, color=INK2, lw=0.8, ls=(0, (4, 3)), zorder=1)
            ax.text(-0.5, 8, "dashed: documented guide 50 mV", ha="left", fontsize=8, color=INK2)
        if k == 0:
            ax.legend(handles=[Line2D([], [], marker="o", color=NONE, ls="", ms=7, label="no supply resistance anywhere"),
                               Line2D([], [], marker="s", color=NOM, mfc="white", mew=1.4, ls="", ms=7, label="bias networks alone, nominal (hollow)"),
                               Line2D([], [], marker="s", color=NOM, mec="white", ls="", ms=7, label="bias networks and booster trunks, nominal"),
                               Line2D([], [], marker="^", color=HIGH, mfc="white", mew=1.4, ls="", ms=7, label="bias networks alone, high"),
                               Line2D([], [], marker="^", color=HIGH, mec="white", ls="", ms=7, label="bias networks and booster trunks, high"),
                               Line2D([], [], color=INK2, lw=2, label="bar: bulks on local taps to bulks at pad level")], loc="upper left", fontsize=8, ncols=2)
    p = os.path.join(out, "gf180_fgs_19_afe_bias_networks.png")
    fig.savefig(p)
    print("wrote", p)


def stage_t(p, f):
    """the fitted stage model's loop gain (ota1_bw.stage)"""
    s = 2j * np.pi * f
    gt = p["gin"] + p["gd"]
    gmf = p["gm"] / ((1 + s / p["wp"]) * (1 + s / p["wp2"]))
    yx = s * (p["cx"] + p["c1"]) + gt
    yo = s * (p["cl"] + p["c1"]) + p["gl"]
    return gmf / (yo - (s * p["c1"]) ** 2 / yx) * s * p["c1"] / yx


BW_SHORT = {"ideal": "fast OTA\n(two-state\nresult)", "none": "no\nresistance", "ota_nominal": "OTA1's\nnetworks,\nnominal", "ota_high_gbulk": "OTA1's\nnetworks,\nhigh",
            "full_nominal": "bias + OTA1\nnetworks,\nnominal", "full_high_gbulk": "bias + OTA1\nnetworks,\nhigh"}
BW_CASES = (("none", "no supply resistance", NONE, "o"), ("ota_nominal", "OTA1's networks, nominal", NOM, "s"), ("ota_high_gbulk", "OTA1's networks, high", HIGH, "^"),
            ("full_nominal", "bias block's and OTA1's\nnetworks, nominal", "#0f766e", "D"), ("full_high_gbulk", "bias block's and OTA1's\nnetworks, high", "#be185d", "v"))


def fig20(bw, out):
    import glob
    fit = json.load(open(os.path.join(bw, "ota1_bw_fit.json")))
    loop = json.load(open(os.path.join(bw, "ota1_bw_loop.json")))
    enob = json.load(open(os.path.join(bw, "ota1_bw_enob.json")))
    cases = [c for c in BW_CASES if c[0] in fit]
    # the complete cases with DAC2's current as the bias block's networks make it (ota1_bw.py --dac2), when they are there
    k2 = {}
    for tag in ("full_nominal", "full_high_gbulk"):
        ks = sorted(float(k[len(tag) + 6:]) for k in enob if k.startswith(tag + "_dac2x") and k in loop)
        ks = [k for k in ks if 1.0 < k < 1.2]
        if ks:
            k2[tag] = ks[0]
    lk = lambda tag: f"{tag}_dac2x{k2[tag]:g}" if tag in k2 else tag  # noqa: E731
    short = dict(BW_SHORT) | {t: BW_SHORT[t] + f",\nDAC2 x {k:g}" for t, k in k2.items()}
    fu = {c[0]: np.mean([fit[c[0]][ph]["bench"]["T_ugf_hz"] for ph in "AB"]) / 1e6 for c in cases}
    have = [c for c in cases if c[0] in enob]
    em = {c[0]: enob[lk(c[0])]["enob_mean"] for c in have}
    sweep = sorted(((float(k[6:]), v) for k, v in enob.items() if k.startswith("gm_div") and k != "gm_div1"), key=lambda t: t[0])
    ref = enob["gm_div1"]                                   # the sweep's own record at the fitted gm
    rec0 = ref["enob"][0]
    resp = next((int(d) for d, v in sweep if v["runaway"] or rec0 - v["enob"][0] > 0.05), None)
    fig = plt.figure(figsize=(19.5, 7.6), layout="constrained")
    gs = fig.add_gridspec(2, 4, width_ratios=[1.25, 0.95, 1.1, 1.1])
    fig.suptitle(f"OTA1's bandwidth in the loop: with the supply networks the integrator loop's unity-gain frequency falls from {fu['none']:.0f} MHz to {min(fu.values()):.0f}-{sorted(fu.values())[-2]:.0f} MHz. "
                 f"A loop model with OTA1's transconductance, node capacitances and poles fitted to the bench reproduces the virtual ground of the transistor runs,\n"
                 f"and the sine test with it (ENOB from DATA SINAD, 9 records) gives {min(em.values()):.4f} to {max(em.values()):.4f} bit over the cases (two-state model: {enob['ideal']['enob_mean']:.4f}). "
                 f"One record with OTA1's gm scaled down: within {max(abs(v['enob'][0] - rec0) for d, v in sweep if not v['runaway'] and (resp is None or d < resp)):.4f} bit down to gm / "
                 f"{max(int(d) for d, v in sweep if not v['runaway'] and (resp is None or d < resp))}" + (f"; at gm / {resp} the loop runs away" if resp else ""),
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("OTA1 bench of adc_block_mc.py (typical, 27 C, 3.3 V) with the networks of supply_ladder.py and supply_ladder_bias.py; loop model: adc_beh_mc's two-state loop with three more states "
                  "(ota1_bw.py); sine test: enob_sine.py --quick --ota-nl with OTA1's DC gain, noise and static nonlinearity of each case"
                  + (";\n(b), (c): the cases with the bias block's networks take DAC2's current as those networks make it (DC run of eeg_bias)" if k2 else ""), x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) the loop gain: bench and model
    axm, axp = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    for tag, lab, col, mk in cases:
        if tag in ("ota_nominal", "ota_high_gbulk") and "full_nominal" in fit:
            continue
        d = glob.glob(os.path.join(bw, tag, "ota1_A_typical_*", "AT.npz"))
        assert len(d) == 1, (tag, d)
        at = np.load(d[0])
        f, t = at["f"], at["t"]
        tm = stage_t(fit[tag]["A"], f)
        axm.semilogx(f, 20 * np.log10(np.abs(t)), color=col, lw=1.8, label=lab.replace("\n", " "))
        axm.semilogx(f, 20 * np.log10(np.abs(tm)), color=INK, lw=0.8, ls=(0, (3, 2)))
        axp.semilogx(f, np.unwrap(np.angle(t)) * 180 / np.pi, color=col, lw=1.8)
        axp.semilogx(f, np.unwrap(np.angle(tm)) * 180 / np.pi, color=INK, lw=0.8, ls=(0, (3, 2)))
        axm.plot(fit[tag]["A"]["bench"]["T_ugf_hz"], 0, mk, color=col, ms=6, mec="white", zorder=4)
    axm.axhline(0, color=MUTED, lw=0.7)
    axm.set_xlim(1e5, 1e9)
    axp.set_xlim(1e5, 1e9)
    axm.set_ylim(-30, 70)
    axp.set_ylim(-270, -60)
    axp.axhline(-180, color=MUTED, lw=0.7)
    axm.set_ylabel("dB")
    axp.set_ylabel("deg")
    axp.set_xlabel("Hz")
    axm.set_title("(a) Loop gain of the first integrator\n(colour: bench, dashed: fitted model)")
    axm.legend(loc="lower left", fontsize=8)
    axm.tick_params(labelbottom=False)
    # (b) the virtual ground in the loop
    ax = fig.add_subplot(gs[:, 1])
    for i, (tag, lab, col, mk) in enumerate(cases):
        if lk(tag) not in loop:
            continue
        w = loop[lk(tag)]["vx_rms_uv_windows"]
        ax.plot([i - 0.12] * 2, [w[0], w[2]], color=col, lw=2, solid_capstyle="round")
        ax.plot(i - 0.12, w[1], mk, color=col, ms=7, mec="white", mew=0.8, zorder=3)
        tr = loop[lk(tag)].get("transistor")
        if tr:
            ax.plot(i + 0.12, tr["vx_rms_uv"], mk, color=col, ms=7, mfc="white", mew=1.5, zorder=3)
            ax.annotate(f"{w[1]:.0f} / {tr['vx_rms_uv']:.0f}", (i, max(w[2], tr["vx_rms_uv"])), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        else:
            ax.annotate(f"{w[1]:.0f} / -", (i, w[2]), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(range(len(cases)), [short[c[0]] for c in cases], fontsize=7.5)
    ax.set_xlim(-0.5, len(cases) - 0.5)
    ax.set_ylim(0, 260)
    ax.set_ylabel("uV rms, differential, 20 kHz 0.28 V pk input")
    ax.set_title("(b) Virtual ground of the loop")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Line2D([], [], marker="o", color=INK2, ls="", ms=7, mec="white", label="loop model (bar: 82-clock windows)"),
                       Line2D([], [], marker="o", color=INK2, ls="", ms=7, mfc="white", mew=1.5, label="extracted transistor run (82 clocks)")], loc="upper left", fontsize=8)
    # (c) the sine test per case
    ax = fig.add_subplot(gs[:, 2])
    xl = [("ideal", "fast OTA\n(two-state\nresult)", MUTED, "o")] + have
    for i, (tag, lab, col, mk) in enumerate(xl):
        e = enob[lk(tag)]["enob"]
        ax.plot([i] * len(e), e, ".", color=col, ms=5, alpha=0.55, zorder=2)
        ax.plot(i, enob[lk(tag)]["enob_mean"], mk, color=col, ms=8, mec="white", mew=0.8, zorder=3)
        ax.annotate(f"{enob[lk(tag)]['enob_mean']:.4f}", (i, enob[lk(tag)]["enob_mean"]), xytext=(9, -3), textcoords="offset points", fontsize=8, color=INK2)
    ax.axhline(16.5, color=INK2, lw=0.8, ls=(0, (4, 3)))
    ax.text(len(xl) - 0.55, 16.503, "target 16.5 bit", ha="right", fontsize=8, color=INK2)
    ax.set_xticks(range(len(xl)), [short[c[0]] for c in xl], fontsize=7.5)
    ax.set_xlim(-0.5, len(xl) - 0.1)
    ax.set_ylim(16.48, 16.66)
    ax.set_ylabel("bit (ENOB from the SINAD of DATA; dots: records, marker: mean)")
    ax.set_title("(c) Sine test with OTA1's dynamics in the loop")
    ax.grid(axis="x", visible=False)
    # (d) where the test responds: the sweep of gm
    ax = fig.add_subplot(gs[:, 3])
    xs = [fu["none"]] + [fu["none"] / d for d, _ in sweep]
    ys = [rec0] + [v["enob"][0] if not v["runaway"] else np.nan for _, v in sweep]
    ok = [y for y in ys if np.isfinite(y)]
    lo, hi = min(min(ok) - 0.03, 16.48), max(ok) + 0.05
    ax.semilogx(xs, ys, "o-", color=INK, ms=6, mec="white", lw=1.4, zorder=3)
    ax.annotate(f"fitted gm\n{rec0:.4f}", (xs[0], ys[0]), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=8, color=INK2)
    for x, y, (d, v) in zip(xs[1:], ys[1:], sweep):
        if np.isfinite(y):
            ax.annotate(f"gm / {d:g}\n{y:.4f}", (x, y), xytext=(0, 9 if int(np.log10(d) * 2) % 2 == 0 else -22), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        else:
            ax.plot(x, 16.55, "x", color="#be185d", ms=9, mew=2, zorder=4)
    away = [(x, d) for x, y, (d, v) in zip(xs[1:], ys[1:], sweep) if not np.isfinite(y)]
    if away:
        ax.annotate(", ".join(f"gm / {d:g}" for _, d in away) + ":\nthe loop runs away (no ENOB)", (max(x for x, _ in away), 16.55), xytext=(-20, 14), textcoords="offset points",
                    ha="left", va="bottom", fontsize=8, color="#be185d")
    ax.axvspan(min(fu.values()), max(fu.values()), color="#e0e7ff", zorder=0)
    ax.text(np.sqrt(min(fu.values()) * max(fu.values())), 0.30, "all cases\nwith networks", ha="center", va="top", fontsize=8, color=NOM, transform=ax.get_xaxis_transform())
    ax.axvline(1.024, color=MUTED, lw=0.8, ls=(0, (4, 3)))
    ax.text(1.024 * 1.1, 0.97, "modulator clock\n1.024 MHz", fontsize=8, color=INK2, va="top", transform=ax.get_xaxis_transform())
    ax.axhline(16.5, color=INK2, lw=0.8, ls=(0, (4, 3)))
    ax.set_ylim(lo, hi)
    ax.set_xlabel("unity-gain frequency of the integrator loop (MHz)")
    ax.set_ylabel("bit (one record, the same noise in every run)")
    ax.set_title("(d) Where the sine test responds: OTA1's gm scaled down")
    p = os.path.join(out, "gf180_fgs_20_ota1_bandwidth_enob.png")
    fig.savefig(p)
    print("wrote", p)


def fig21(cdir, qjson, out):
    """the chopped AFE with the booster trunks; the quantizer with resistance in its DVDD and the bias block's networks"""
    ch = {}
    for n in sorted(os.listdir(cdir)):
        f = os.path.join(cdir, n, "res.json")
        if os.path.exists(f):
            r = json.load(open(f))
            if r["ok"]:
                ch[n] = r
    q = [r for r in json.load(open(qjson)) if r["ok"]]
    c0 = ch["chop_none_map_+0mV"]
    LONG = [("chop_none_map_+0mV_t1.5ms", "no supply resistance", NONE), ("chop_nominal_net_nominal_+0mV_t1.5ms", "bias networks and trunks, nominal", NOM),
            ("chop_high_net_high_+0mV_t1.5ms", "bias networks and trunks, high", HIGH)]
    lng = [(n, lab, col) for n, lab, col in LONG if n in ch and "end" in ch[n]]
    assert lng and lng[0][0] == LONG[0][0], "the long runs are missing"
    e0 = ch[LONG[0][0]]["end"]
    oth = [ch[n]["end"]["square"] * 1e3 for n, _, _ in lng[1:]]
    pps = [ch[n]["pp_all"] * 1e3 for n, _, _ in lng]
    qb = next(r for r in q if r["case"] == "typical" and r["bias"] == "bench" and r["rq"] == 0)
    real = [r for r in q if r["rq"] <= 45 and r is not qb and "against" in r]
    sens = sorted((r for r in q if r["rq"] > 45 and "against" in r), key=lambda r: r["rq"])
    fig = plt.figure(figsize=(21.5, 8.0), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.15, 1.0, 1.15, 1.45])
    shift = max(r["against"]["max_mv"] for r in real)
    fig.suptitle(f"Chopped AFE (128 kHz, 0 V in) run until its DC path has settled: the square wave at the output ends at {e0['square'] * 1e3:+.3f} mV amplitude without supply resistance and at "
                 f"{' / '.join(format(v, '+.3f') for v in oth)} mV with the bias block's networks and the booster trunks;\n"
                 f"the mean stays at {e0['mean'] * 1e3:+.4f} mV; the ripple outside the blanking windows (0.1-1.5 ms) is {pps[0]:.2f} mV p-p without and "
                 f"{' / '.join(format(v, '.2f') for v in pps[1:])} mV p-p with them (guide 4 mV p-p; it is set by the spikes after the output chopper closes).\n"
                 f"Quantizer with a resistor in its whole DVDD (15 / 45 ohm: one / three vias at the high value) and with the bias block's networks: "
                 f"{'no threshold moves by more than the ramp step (0.2 mV)' if shift <= 0.2001 else 'largest threshold shift ' + format(shift, '.2f') + ' mV'}"
                 f" up to 45 ohm, thermometer bubbles: {sum(r['bubble_strobes'] for r in real)}"
                 + (f";\nsensitivity points {sens[0]['rq']:g} to {sens[-1]['rq']:g} ohm: at most {max(r['against']['differing'] for r in sens)} of 31 thresholds moved, by at most "
                    f"{max(r['against']['max_mv'] for r in sens):.1f} mV, {sum(r['bubble_strobes'] for r in sens)} bubbles (no point found where the thresholds respond)" if sens else ""),
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("(a), (b): pex_afe.py's chopped transient (afe_top r13 extracted, ideal bias sources set to the bias block's currents of each case, typical, 27 C; a labeled diagnostic) with the trunks of supply_ladder.py\n"
                  "(c), (d): adc_block_mc.py's static threshold bench (eeg_quantizer and eeg_bias extracted, ramp +-60 mV, 600 strobes at 0.2 mV, 27 C); shifts against the bench at the same corner without resistance",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) two chopper periods at the end of the long runs
    ax = fig.add_subplot(gs[0])
    for n, lab, col in lng:
        a = np.load(os.path.join(cdir, n, "two_periods_end.npy"))
        t, vo, cda, cdb = (a[0] - a[0][0]) * 1e6, a[1] * 1e3, a[3], a[4]
        ax.plot(t, vo, color=col, lw=0.9 if col != NONE else 1.6, label=lab, zorder=2 if col != NONE else 1)
        for sel, lvl in ((cda > 1.65, ch[n]["end"]["phase_a"]), (cdb > 1.65, ch[n]["end"]["phase_b"])):
            e = np.flatnonzero(np.diff(sel.astype(int)))
            edges = np.concatenate([[0], e + 1, [len(sel)]])
            for i0, i1_ in zip(edges[:-1], edges[1:]):
                if sel[i0] and i1_ - i0 > 3:
                    ax.plot([t[i0], t[i1_ - 1]], [lvl * 1e3] * 2, color=col, lw=2.6, alpha=0.55, solid_capstyle="butt", zorder=3)
    ax.set_xlim(0, t[-1])
    lim = max(1.6, 1.25 * max(abs(ch[n]["end"][k]) * 1e3 for n, _, _ in lng for k in ("phase_a", "phase_b")))
    ax.set_ylim(-lim, lim)
    ax.set_xlabel(f"time (us) from {ch[lng[0][0]]['end']['t0'] * 1e3:.3f} ms, two chopper periods")
    ax.set_ylabel("mV")
    ax.set_title("(a) AFE output OUTP - OUTN after the DC path has settled\n(thick: mean of each phase outside the blanking, last 12 periods)")
    ax.legend(loc="upper right", fontsize=8)
    # (b) the settling: the held level of each phase, period by period
    ax = fig.add_subplot(gs[1])
    for n, lab, col in lng:
        h = np.load(os.path.join(cdir, n, "history.npy"))
        tm = (h[0] + 0.5 / 128e3) * 1e3
        ax.plot(tm, (h[1] - h[2]) / 2 * 1e3, color=col, lw=1.8 if col != NONE else 2.2, label=lab, zorder=3)
        ax.annotate(f"{ch[n]['end']['square'] * 1e3:+.3f}", (tm[-1], (h[1][-1] - h[2][-1]) / 2 * 1e3), xytext=(4, {NONE: 0, NOM: 6, HIGH: -6}[col]), textcoords="offset points", va="center", fontsize=8, color=INK2)
    for n, mk in (("chop_none_map_+0mV", "o"), ("chop_nominal_map_+0mV", "s"), ("chop_high_map_+0mV", "^"), ("chop_nominal_net_nominal_+0mV", "s"), ("chop_high_net_high_+0mV", "^")):
        if n in ch:
            r = ch[n]
            col = NONE if r["r"] == "none" else COL[r["r"]]
            ax.plot(0.1 + 6 / 128, r["square"] * 1e3, mk, color=col, ms=6.5, mfc="white" if "_map_" in n and r["r"] != "none" else col, mec=col, mew=1.2, zorder=4)
    ax.axvspan(0.1, 0.1 + 12 / 128, color="#f1f5f9", zorder=0)
    ax.axhline(0, color=MUTED, lw=0.7)
    ax.set_xlim(0, 1.72)
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("mV at the AFE output")
    ax.set_title("(b) Square-wave amplitude, period by period: half the difference\nof the two phases' held levels (markers: the 0.1-0.19 ms window;\nhollow: trunks alone)")
    ax.legend(loc="upper right", fontsize=8)
    # (c) the quantizer's thresholds against the bench without resistance
    ax = fig.add_subplot(gs[2])
    base = {r["case"]: r for r in q if r["bias"] == "bench" and r["rq"] == 0}
    sty = {("bench", 15.0): ("DVDD 15 ohm", NOM, "s"), ("bench", 45.0): ("DVDD 45 ohm", HIGH, "^"), ("bench", 200.0): ("DVDD 200 ohm (sensitivity)", "#be185d", "v"),
           ("none", 0.0): ("bias block in the chip's state, no networks", NONE, "o"), ("nominal", 0.0): ("bias networks, nominal", "#0f766e", "D"),
           ("high", 0.0): ("bias networks, high", "#7c3aed", "P"), ("high", 45.0): ("bias networks high and DVDD 45 ohm", INK, "X"),
           ("bench", 1000.0): ("DVDD 1 kohm (sensitivity)", "#a16207", "<"), ("bench", 3000.0): ("DVDD 3 kohm (sensitivity)", "#525252", ">")}
    CLIP = 2.0
    k = np.arange(31)
    for r in q:
        if r["case"] != "typical" or (r["bias"], r["rq"]) not in sty:
            continue
        lab, col, mk = sty[(r["bias"], r["rq"])]
        d = (np.array(r["thr_v"], float) - np.array(qb["thr_v"], float)) * 1e3
        far = ~np.isfinite(d) | (np.abs(d) > CLIP)
        if far.any():
            lab += f" ({int(far.sum())} beyond +-{CLIP:g} mV or lost)"
        ax.plot(k, np.where(far, np.nan, d), mk, color=col, ms=6, mec="white", mew=0.6, ls="-", lw=0.6, label=lab, alpha=0.9)
        ax.plot(k[far], np.where(np.nan_to_num(d[far], nan=CLIP) > 0, CLIP, -CLIP), mk, color=col, ms=6, mfc="none", mew=1.0, ls="none")
    ax.axhspan(-0.2, 0.2, color="#f1f5f9", zorder=0)
    ax.text(30.3, 0.21, "ramp step 0.2 mV", ha="right", va="bottom", fontsize=8, color=INK2)
    ax.set_xlabel("comparator (0-30)")
    ax.set_ylabel("mV against the bench without resistance (thresholds are 3.1 mV apart)")
    ax.set_title("(c) Shift of the 31 thresholds, typical")
    ax.legend(loc="upper left", fontsize=7.5, ncols=1)
    lim = max(1.0, max(abs(y) for ln in ax.lines for y in ln.get_ydata() if np.isfinite(y)) * 1.15)
    ax.set_ylim(-lim, lim * 2.3)
    # (d) the numbers per run
    ax = fig.add_subplot(gs[3])
    ax.axis("off")
    rows_ = [("corner, bias, R (ohm)", "IQ\n(uA)", "I(AVDD)\n(mA)", "I(DVDD)\navg (uA)", "I(DVDD)\npeak (mA)", "lowest\nDVDD (V)", "moved\n(of 31)", "max shift\n(mV)", "bubbles")]
    name = {"bench": "bench", "none": "chip state", "nominal": "networks nom.", "high": "networks high"}
    for r in sorted(q, key=lambda r: (r["case"] != "typical", r["case"], ["bench", "none", "nominal", "high"].index(r["bias"]), r["rq"])):
        ag = r.get("against")
        own = not ag or ag["base"] == r["job"]
        rows_.append((f"{r['case']}, {name[r['bias']]}, {r['rq']:g}", f"{r['iq_a'] * 1e6:.2f}", f"{r['iavdd_a'] * 1e3:.3f}", f"{r['idvdd_a'] * 1e6:.1f}", f"{r['idvdd_pk_a'] * 1e3:.1f}", f"{r['vdq_min']:.3f}",
                      "record" if own and r.get("record_reproduced") else "-" if own else str(ag["differing"]), "-" if own else f"{ag['max_mv']:.2f}", str(r["bubble_strobes"])))
    tb = ax.table(cellText=rows_, loc="upper center", cellLoc="left", colWidths=[0.30, 0.08, 0.095, 0.095, 0.095, 0.09, 0.085, 0.09, 0.08])
    tb.auto_set_font_size(False)
    tb.set_fontsize(8)
    tb.scale(1, 1.7)
    for (rr, cc), cell in tb.get_celld().items():
        cell.set_edgecolor("#e2e8f0")
        if rr == 0:
            cell.set_height(cell.get_height() * 1.6)
            cell.set_text_props(color=INK, fontweight="medium")
    ax.set_title("(d) Quantizer bench, every run ('record': the bench's own record reproduced;\nmoved: thresholds that differ from the bench at the same corner without resistance)")
    p = os.path.join(out, "gf180_fgs_21_chopper_ripple_quantizer.png")
    fig.savefig(p)
    print("wrote", p)


def fig22(r7dir, bdir, out):
    """the extracted loop: without networks, with OTA1's networks (round 7), with the bias block's networks as well"""
    repo = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
    l7 = json.load(open(os.path.join(r7dir, "supply_r_loop.json")))
    runs, loop, lab = {}, {}, {}
    for tag, lj, d, name, col in (("ota_nominal", l7.get("nominal"), os.path.join(r7dir, "loop_nominal"), "OTA1's networks, nominal", NOM),
                                  ("full_nominal", None, os.path.join(bdir, "cds_nominal", "loop_nominal"), "bias block's and OTA1's networks, nominal", "#0f766e"),
                                  ("ota_high", l7.get("high_gbulk"), os.path.join(r7dir, "loop_high_gbulk"), "OTA1's networks, high", HIGH),
                                  ("full_high", None, os.path.join(bdir, "cds_high_gbulk", "loop_high_gbulk"), "bias block's and OTA1's networks, high", "#be185d")):
        if lj is None:
            f = os.path.join(os.path.dirname(d), "supply_r_loop.json")
            if not os.path.exists(f):
                continue
            lj = json.load(open(f)).get(os.path.basename(d)[5:])
        if lj is None or not os.path.exists(os.path.join(d, "out.csv")):
            continue
        runs[tag], loop[tag], lab[tag] = d, lj, (name, col)
    meta = json.load(open(os.path.join(next(iter(runs.values())), "meta.json")))
    runs = {"none": os.path.join(repo, meta["base"]) if not os.path.isabs(meta["base"]) else meta["base"]} | runs
    loop["none"], lab["none"] = l7["none"], ("no supply resistance", NONE)
    data = {}
    for tag, d in runs.items():
        a = np.loadtxt(os.path.join(d, "out.csv"))
        data[tag] = (a[:, 0], a[:, 1::2])
    full = [t for t in runs if t.startswith("full")]
    f0 = loop["none"]["fit"]
    tot = {t: round(loop[t]["mean_level"] * loop[t]["clocks"]) for t in full if "mean_level" in loop[t]}
    tot0 = round(loop[full[0]]["mean_level_none"] * loop[full[0]]["clocks"]) if full and "mean_level_none" in loop[full[0]] else None
    # the loop model (ota1_bw.py loop) and the DAC2 references at DC (supply_r_quant.py dc), when they are there
    pex = os.path.dirname(os.path.abspath(r7dir))
    mj = os.path.join(pex, "ota1_bw", "ota1_bw_loop.json")
    dj = os.path.join(pex, "supply_r_quant", "dac2_dc.json")
    model = json.load(open(mj)) if os.path.exists(mj) else {}
    dc = [x for x in (json.load(open(dj)) if os.path.exists(dj) else []) if x["corner"] == "typical" and x["temp"] == 27 and x["bln_blp"] == "held" and x["hold"] == [0.8, 2.4]]
    k2 = {"full_nominal": dc[0]["nominal_ratio"]["idn"], "full_high": dc[0]["high_ratio"]["idn"]} if dc else {}
    mtag = {"none": "none", "ota_nominal": "ota_nominal", "ota_high": "ota_high_gbulk"}
    for t, base in (("full_nominal", "full_nominal"), ("full_high", "full_high_gbulk")):
        if t in k2:
            mtag[t] = f"{base}_dac2x{round(k2[t], 3):g}"
    mod = {t: model[m] for t, m in mtag.items() if m in model}
    fig = plt.figure(figsize=(20.5, 7.6), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.15, 1.15, 1.15, 1.6])
    cur = ", ".join(f"{loop[t]['fit']['iavdd_mean_ma']:.2f} mA ({lab[t][0].split(', ')[-1]})" for t in full)
    vx = ", ".join(f"{loop[t]['fit']['i1_rms_uv']:.0f}" for t in full)
    line3 = ""
    if "full_high" in loop and "full_high" in k2:
        o = loop["full_high"]["fit"]["o1_pp_mv"] / f0["o1_pp_mv"]
        line3 = (f"\nWith the high networks O1 swings x {o:.3f}: the bias block's networks raise DAC2's reference currents (DC run: x {k2['full_nominal']:.3f} nominal, x {k2['full_high']:.3f} high)"
                 + (f"; the loop model with that DAC2 current gives x {(mod['full_high']['o1_mv'][1] - mod['full_high']['o1_mv'][0]) / (mod['none']['o1_mv'][1] - mod['none']['o1_mv'][0]):.3f}." if "full_high" in mod and "none" in mod else "."))
    fig.suptitle("The extracted ADC loop with the bias block's supply networks (both rails) and OTA1's networks: both runs reach 100 us and track the input as without the networks.\n"
                 f"ADC supply current {f0['iavdd_mean_ma']:.2f} mA without, {cur}; summing node {f0['i1_rms_uv']:.0f} uV rms without, {vx} uV rms"
                 + (f"; sum of the 82 DAC1 levels {tot0} without, " + ", ".join(str(tot[t]) for t in full if t in tot) if tot0 is not None else "") + "." + line3,
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("adc_loop_mc.py's typical run of r12 (eeg_adc, eeg_bias, eeg_ref extracted, the chip's reference path, AVDD 3.245 V at the ADC; 20 kHz, 0.28 V pk, 100 us) with the networks on OTA1's "
                  "devices and in eeg_bias (the chip's codes);\nwindow 20-100 us as tr_window.py; one short run per case, not a measure of in-band noise; model rows: ota1_bw.py loop (five states, the same stimulus)",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    lw = lambda t: 2.0 if t == "none" else 1.2 if t.startswith("full") else 0.7  # noqa: E731
    ax = fig.add_subplot(gs[0])
    for tag, (t, c) in data.items():
        ax.plot(t * 1e6, (c[:, 1] - c[:, 2]) * 1e3, color=lab[tag][1], lw=lw(tag), label=lab[tag][0], zorder=1 if tag == "none" else 3 if tag.startswith("full") else 2)
    ax.set_xlim(20, 100)
    ax.set_xlabel("time (us)")
    ax.set_title("(a) First integrator output O1P - O1N (mV)")
    ax = fig.add_subplot(gs[1])
    for tag, (t, c) in data.items():
        ax.plot(t * 1e6, (c[:, 3] - c[:, 4]) * 1e3, color=lab[tag][1], lw=0.8 if tag != "none" else 1.4, zorder=1 if tag == "none" else 3 if tag.startswith("full") else 2)
    ax.set_xlim(60, 66)
    yb = np.concatenate([((c[:, 3] - c[:, 4]) * 1e3)[(t >= 60e-6) & (t <= 66e-6)] for t, c in data.values()])
    ax.set_ylim(yb.min() - 0.05, yb.max() + 0.05)
    ax.set_xlabel("time (us)")
    ax.set_title("(b) Summing node I1P - I1N (mV), six clocks")
    ax = fig.add_subplot(gs[2])
    for tag, (t, c) in data.items():
        ax.step(t * 1e6, np.rint((c[:, 9] + 0.5) * 31), where="post", color=lab[tag][1], lw=lw(tag), label=lab[tag][0], zorder=1 if tag == "none" else 3 if tag.startswith("full") else 2)
    ax.set_xlim(20, 100)
    ax.set_ylim(-8.5, 31.5)
    ax.set_yticks(range(0, 31, 5))
    ax.set_xlabel("time (us)")
    ax.set_title("(c) DAC1 level (0-31)")
    ax.legend(loc="lower center", fontsize=7.5, ncols=1)
    ax = fig.add_subplot(gs[3])
    ax.axis("off")
    short = {"none": "without", "ota_nominal": "OTA1,\nnominal", "full_nominal": "bias and\nOTA1,\nnominal", "ota_high": "OTA1,\nhigh", "full_high": "bias and\nOTA1,\nhigh"}
    rows_ = [("", *[short[t] for t in runs])]
    keys = (("loop gain", "loop_gain", "{:.4f}"), ("DAC1 level (x full scale)", "dac1_level", "{:.4f}"), ("residual (rms)", "residual", "{:.4f}"),
            ("O1 swing (mV pk-pk)", "o1_pp_mv", "{:.1f}"), ("O2 swing (mV pk-pk)", "o2_pp_mv", "{:.1f}"), ("summing node (uV rms)", "i1_rms_uv", "{:.0f}"),
            ("summing node (mV peak)", "i1_pk_mv", "{:.3f}"), ("O1 common mode (V)", "o1_cm_v", "{:.4f}"), ("ADC supply current (mA)", "iavdd_mean_ma", "{:.3f}"),
            ("codes at ideal thresholds", "agree", "{:.3f}"))
    for name, k, f in keys:
        rows_.append((name, *[f.format(loop[t]["fit"][k]) if k in loop[t].get("fit", {}) else "-" for t in runs]))
    rows_.append(("clocks, different DAC1 level", *["-" if t == "none" else f"{loop[t]['clocks_with_a_different_dac1_level']} of {loop[t]['clocks']}" for t in runs]))
    rows_.append(("sum of the 82 levels", *[str(round(loop[t]["mean_level_none" if t == "none" else "mean_level"] * loop[t]["clocks"])) if "mean_level" in loop[t] or t == "none" and "mean_level_none" in loop[t]
                                            else str(round(loop[full[0]]["mean_level_none"] * loop[full[0]]["clocks"])) if t == "none" and full else "-" for t in runs]))
    if k2:
        rows_.append(("DAC2 reference current (DC, x without)", *[f"{k2[t]:.3f}" if t in k2 else "1" for t in runs]))
    if mod:
        rows_.append(("model: summing node (uV rms)", *[f"{mod[t]['vx_rms_uv']:.0f}" if t in mod else "-" for t in runs]))
        rows_.append(("model: O1 swing (mV pk-pk)", *[f"{mod[t]['o1_mv'][1] - mod[t]['o1_mv'][0]:.1f}" if t in mod else "-" for t in runs]))
    tb = ax.table(cellText=rows_, loc="center", cellLoc="left", colWidths=[0.40] + [0.60 / len(runs)] * len(runs))
    tb.auto_set_font_size(False)
    tb.set_fontsize(8)
    tb.scale(1, 1.7)
    for (r, c), cell in tb.get_celld().items():
        cell.set_edgecolor("#e2e8f0")
        if r == 0:
            cell.set_height(cell.get_height() * 2.1)
            cell.set_text_props(color=INK, fontweight="medium")
    ax.set_title("(d) Sine fit and levels over 20-100 us")
    p = os.path.join(out, "gf180_fgs_22_adc_loop_bias_networks.png")
    fig.savefig(p)
    print("wrote", p)


def main():
    which = sys.argv[1]
    if which == "18":
        fig18(json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4])
    elif which == "19":
        fig19(json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4])
    elif which == "20":
        fig20(sys.argv[2], sys.argv[3])
    elif which == "21":
        fig21(sys.argv[2], sys.argv[3], sys.argv[4])
    elif which == "22":
        fig22(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
