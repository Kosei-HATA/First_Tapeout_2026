#!/usr/bin/env python3
"""Figures 15 to 17 of the audit of FGS (12/11 night, seventh round): the supply wires of item B6 in the simulations
(gf180/tapeout/pex/supply_r.py; the networks from supply_ladder.py).

Figure 15 (the ADC's first OTA behind one via on each supply):
  (a) OTA1's supply current (the current through the one via), corner by corner at 27 and 85 C (AVDD 3.3 V at the OTA), without the networks, with nominal and
      with high resistance; the bar spans the two treatments of the bulks
  (b) the loop's unity-gain frequency, (c) the DC gain, same cases
  (d) the supply current of 50 Monte Carlo dies per case
Figure 16 (the AFE's cascode boosters on their 0.38 um trunks, chip bench of the documented noise table):
  (a) input noise over 0.5-100 Hz at the documented trim of each corner, board AVDD 3.40 and 3.45 V
  (b) the input pairs' VDS - VDSAT, (c) the booster currents against the case without the trunks
  (d) the level along the two trunks
Figure 17 (the extracted ADC loop with the networks, 20 kHz 0.28 V pk, 100 us): O1, the summing node, the DAC1 level
  against the run without the networks, and the sine-fit numbers.

usage: gf180/tools/venv310/bin/python figs_more7.py 15 SUPPLY_R.json OUTDIR
       gf180/tools/venv310/bin/python figs_more7.py 16 SUPPLY_R.json OUTDIR
       gf180/tools/venv310/bin/python figs_more7.py 17 SUPPLY_R_LOOP.json BASE_RUN_DIR SUPPLY_R_DIR OUTDIR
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
NAME = {"none": "no supply resistance (as simulated so far)", "nominal": "nominal: via 4.5 ohm, metal 0.090 ohm/sq", "high": "high: via 15 ohm, metal 0.104 ohm/sq"}
CORNERS = ("typical", "ss", "ff", "fs", "sf")
OFF = {"none": -0.24, "nominal": 0.0, "high": 0.24}


def legend(ax, extra=(), **kw):
    h = [Line2D([], [], marker=MARK[r], color=COL[r], ls="", ms=7, label=NAME[r]) for r in ("none", "nominal", "high")] + list(extra)
    ax.legend(handles=h, loc=kw.pop("loc", "upper left"), fontsize=8, handletextpad=0.4, borderaxespad=0.2, **kw)


def fig15(res, out):
    R = [x for x in res if x["job"].startswith("ota1_") and x["ok"]]

    def one(**kw):
        hit = [x for x in R if all(x.get(k) == v for k, v in kw.items())]
        assert len(hit) == 1, (kw, len(hit))
        return hit[0]
    groups = [(c, t) for c in CORNERS for t in (27.0, 85.0)]
    cn = [x for x in R if not x["case"].startswith("mc") and x["r"] in ("nominal", "high")]
    ratio = {}
    for x in cn:
        n = one(case=x["case"], temp=x["temp"], avdd=x["avdd"], r="none", phase=x["phase"])
        ratio.setdefault(x["r"], []).append((x["iss"] / n["iss"], x["T_ugf_hz"] / n["T_ugf_hz"], x["A_dc_db"] - n["A_dc_db"], x["PM_deg"]))
    q = {r: np.array(v) for r, v in ratio.items()}
    fig = plt.figure(figsize=(19.5, 6.9), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.25, 1.25, 1.25, 1.0])
    fig.suptitle(f"OTA1 takes its supplies through one via and a 0.38 um wire each: with their resistance in the simulation OTA1 draws "
                 f"{(1 - q['nominal'][:, 0].max()) * 100:.0f}-{(1 - q['nominal'][:, 0].min()) * 100:.0f} % less current at nominal resistance and "
                 f"{(1 - q['high'][:, 0].max()) * 100:.0f}-{(1 - q['high'][:, 0].min()) * 100:.0f} % less at high resistance.\n"
                 f"The amplifier stays in its operating range: loop unity-gain frequency x {q['nominal'][:, 1].min():.2f}-{q['nominal'][:, 1].max():.2f} "
                 f"(high: x {q['high'][:, 1].min():.2f}-{q['high'][:, 1].max():.2f}), DC gain {q['nominal'][:, 2].min():+.1f} to {q['nominal'][:, 2].max():+.1f} dB "
                 f"(high: {q['high'][:, 2].min():+.1f} to {q['high'][:, 2].max():+.1f} dB), phase margin {min(q['nominal'][:, 3].min(), q['high'][:, 3].min()):.0f} deg or more",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("extracted OTA1 with its stage loads, eeg_bias and eeg_ref extracted (adc_block_mc.ota_deck), networks from the FGS layout (supply_ladder.py); "
                  "5 corners x 27 / 85 C x AVDD 3.245 / 3.3 / 3.4 V x both chopper phases; panels (a)-(c): AVDD 3.3 V, phase A",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    panels = (("iss", 1e3, "(a) OTA1 supply current = current through the one Via3 (mA)", "{:.2f}"), ("T_ugf_hz", 1e-6, "(b) Unity-gain frequency of the integrator loop (MHz)", "{:.0f}"),
              ("A_dc_db", 1.0, "(c) DC gain of OTA1 with its loads (dB)", "{:.1f}"))
    for k, (key, sc, title, fmt) in enumerate(panels):
        ax = fig.add_subplot(gs[k])
        for i, (c, t) in enumerate(groups):
            if i % 2 == 0:
                ax.axvspan(i - 0.5, i + 1.5, color="#f8fafc" if (i // 2) % 2 == 0 else "white", zorder=0)
            y0 = one(case=c, temp=t, avdd=3.3, r="none", phase="A")[key] * sc
            ax.plot(i + OFF["none"], y0, MARK["none"], color=NONE, ms=6.5, zorder=3)
            for r in ("nominal", "high"):
                a = one(case=c, temp=t, avdd=3.3, r=r, bulk="local", phase="A")[key] * sc
                b = one(case=c, temp=t, avdd=3.3, r=r, bulk="global", phase="A")[key] * sc
                ax.plot([i + OFF[r]] * 2, [a, b], color=COL[r], lw=2, solid_capstyle="round", zorder=2)
                ax.plot(i + OFF[r], a, MARK[r], color=COL[r], ms=6.5, mec="white", mew=0.8, zorder=3)
                if i == 0:
                    ax.annotate(fmt.format(a), (i + OFF[r], max(a, b)), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, color=INK2)
            if i == 0:
                ax.annotate(fmt.format(y0), (i + OFF["none"], y0), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_xticks(range(len(groups)), [f"{c}\n{t:.0f} C" for c, t in groups])
        ax.set_xlim(-0.6, len(groups) - 0.4)
        ax.grid(axis="x", visible=False)
        ax.set_title(title)
        if key == "iss":
            ax.axhline(3.33, color=INK2, lw=0.8, ls=(0, (4, 3)), zorder=1)
            ax.set_ylim(0, 6.9)
            legend(ax, extra=[Line2D([], [], color=INK2, lw=2, label="bar: from bulks on the local taps (marker)\nto bulks at the pad's level (end of the bar)"),
                              Line2D([], [], color=INK2, lw=0.8, ls=(0, (4, 3)), label="design value of the tail: 3.33 mA (128 fingers x 26 uA)")])
        elif key == "A_dc_db":
            ax.set_ylim(63, 72)
        else:
            ax.set_ylim(0, 150)
    ax = fig.add_subplot(gs[3])
    mc = {r: np.array([x["iss"] for x in R if x["case"].startswith("mc") and x["r"] == r]) * 1e3 for r in ("none", "nominal", "high")}
    bins = np.arange(1.5, 4.01, 0.1)
    for r in ("none", "nominal", "high"):
        n, _, _ = ax.hist(mc[r], bins=bins, color=COL[r], alpha=0.85, ec="white", lw=1.0)
        ax.text(mc[r].mean(), n.max() + 0.6, f"{mc[r].mean():.2f} mA\nsigma {mc[r].std(ddof=1):.2f}", ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.axvline(3.33, color=INK2, lw=0.8, ls=(0, (4, 3)), zorder=0)
    ax.set_ylim(0, 26)
    ax.set_yticks(range(0, 26, 5))
    ax.set_xlabel("OTA1 supply current (mA)")
    ax.set_ylabel("dies")
    ax.set_title(f"(d) {len(mc['none'])} Monte Carlo dies per case (27 C, 3.3 V)")
    p = os.path.join(out, "gf180_fgs_15_ota1_supply_r.png")
    fig.savefig(p)
    print("wrote", p)


def fig16(res, out):
    R = [x for x in res if x["job"].startswith("afe_") and x["ok"] and not x["swap"]]

    def one(**kw):
        hit = [x for x in R if all(x.get(k) == v for k, v in kw.items())]
        assert len(hit) == 1, (kw, len(hit))
        return hit[0]
    groups = [(c, v) for c in CORNERS for v in (3.4, 3.45)]
    q = {}
    for x in R:
        if x["r"] in ("nominal", "high") and x["trims"] == "map" and not x["case"].startswith("mc"):
            n = one(case=x["case"], trims="map", avdd_board=x["avdd_board"], r="none", phase=x["phase"])
            q.setdefault(x["r"], []).append((x["noise_total_nv"] / n["noise_total_nv"], x["gain"] / n["gain"], abs(x["i_x421"] / n["i_x421"]), abs(x["i_x422"] / n["i_x422"]),
                                             (x["margin_p"] - n["margin_p"]) * 1e3, (x["margin_n"] - n["margin_n"]) * 1e3, abs(x["vos"]) * 1e6))
    q = {r: np.array(v) for r, v in q.items()}
    both = np.vstack([q["nominal"], q["high"]])
    fig = plt.figure(figsize=(19.5, 6.9), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.25, 1.25, 1.0, 1.1])
    fig.suptitle(f"AFE cascode boosters on one 0.38 um trunk per supply: at the documented trim of each corner the input noise changes by "
                 f"{(both[:, 0].min() - 1) * 100:+.1f} to {(both[:, 0].max() - 1) * 100:+.1f} % and the gain by {(both[:, 1].min() - 1) * 100:+.2f} to {(both[:, 1].max() - 1) * 100:+.2f} %.\n"
                 f"The NMOS boosters carry {(1 - both[:, 2:4].max()) * 100:.0f}-{(1 - both[:, 2:4].min()) * 100:.0f} % less current than without the trunks, the input pairs gain "
                 f"{min(both[:, 4].min(), both[:, 5].min()):.0f}-{max(both[:, 4].max(), both[:, 5].max()):.0f} mV of VDS, and the two halves' unequal rows add "
                 f"{both[:, 6].min() * 1e-3:.2f}-{both[:, 6].max() * 1e-3:.2f} mV of offset inside the choppers",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("chip bench of the documented noise table (afe_chip_noise.deck: afe_top, eeg_bias, eeg_ref extracted, chip wiring, one chopper phase frozen, 27 C, AFE_IBIAS 3); "
                  "trims in units of BLN / BLP: typical 4/2, ss 2/2, ff 8/2, fs 2/2, sf 8/2; trunks from the FGS layout (supply_ladder.py)",
                  x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) noise
    ax = fig.add_subplot(gs[0])
    for i, (c, v) in enumerate(groups):
        if i % 2 == 0:
            ax.axvspan(i - 0.5, i + 1.5, color="#f8fafc" if (i // 2) % 2 == 0 else "white", zorder=0)
        for r in ("none", "nominal", "high"):
            y = one(case=c, trims="map", avdd_board=v, r=r, phase="A")["noise_total_nv"]
            ax.plot(i + OFF[r], y, MARK[r], color=COL[r], ms=6.5, mec="white", mew=0.8, zorder=3)
            if i == 0:
                ax.annotate(f"{y:.3f}", (i + OFF[r], y), xytext=(0, 7 + 9 * ("none", "nominal", "high").index(r)), textcoords="offset points", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(range(len(groups)), [f"{c}\n{v:.2f} V" for c, v in groups])
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_ylim(4.9, 5.9)
    ax.grid(axis="x", visible=False)
    ax.set_title("(a) Input noise over 0.5-100 Hz (nVrms), by corner and board AVDD")
    legend(ax, loc="upper right")
    # (b) margins at the upper edge of the board AVDD window
    ax = fig.add_subplot(gs[1])
    for i, c in enumerate(CORNERS):
        ax.axvspan(i - 0.5, i + 0.5, color="#f8fafc" if i % 2 == 0 else "white", zorder=0)
        for r in ("none", "nominal", "high"):
            x = one(case=c, trims="map", avdd_board=3.45, r=r, phase="A")
            ax.plot(i + OFF[r] - 0.05, x["margin_p"] * 1e3, MARK[r], color=COL[r], ms=7, mec="white", mew=0.8, zorder=3)
            ax.plot(i + OFF[r] + 0.05, x["margin_n"] * 1e3, MARK[r], color="white", ms=7, mec=COL[r], mew=1.6, zorder=3)
    ax.axhline(50, color=INK2, lw=0.8, ls=(0, (4, 3)))
    ax.text(-0.45, 53, "guide of the trim table: 50 mV", fontsize=8, color=INK2, va="bottom", ha="left")
    ax.set_xticks(range(len(CORNERS)), CORNERS)
    ax.set_xlim(-0.5, len(CORNERS) - 0.5)
    ax.set_ylim(0, 430)
    ax.grid(axis="x", visible=False)
    ax.set_title("(b) Input pairs' VDS - VDSAT (mV) at board AVDD 3.45 V")
    ax.legend(handles=[Line2D([], [], marker="o", color=INK2, ls="", ms=7, label="PMOS input pair"),
                       Line2D([], [], marker="o", color="white", mec=INK2, mew=1.6, ls="", ms=7, label="NMOS input pair")], loc="upper center", fontsize=8,
              bbox_to_anchor=(0.6, 1.0))
    # (c) booster currents against none
    ax = fig.add_subplot(gs[2])
    for i, c in enumerate(CORNERS):
        ax.axvspan(i - 0.5, i + 0.5, color="#f8fafc" if i % 2 == 0 else "white", zorder=0)
        n = one(case=c, trims="map", avdd_board=3.4, r="none", phase="A")
        for r in ("nominal", "high"):
            x = one(case=c, trims="map", avdd_board=3.4, r=r, phase="A")
            pb = (abs(x["i_x429"] / n["i_x429"]) + abs(x["i_x430"] / n["i_x430"])) / 2
            nb = (abs(x["i_x421"] / n["i_x421"]) + abs(x["i_x422"] / n["i_x422"])) / 2
            ax.plot(i + OFF[r] / 1.6, (pb - 1) * 100, MARK[r], color=COL[r], ms=7, mec="white", mew=0.8, zorder=3)
            ax.plot(i + OFF[r] / 1.6, (nb - 1) * 100, MARK[r], color="white", ms=7, mec=COL[r], mew=1.6, zorder=3)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(len(CORNERS)), CORNERS)
    ax.set_xlim(-0.5, len(CORNERS) - 0.5)
    ax.set_ylim(-16, 6)
    ax.grid(axis="x", visible=False)
    ax.set_title("(c) Booster current against no resistance (%)")
    ax.legend(handles=[Line2D([], [], marker="o", color=INK2, ls="", ms=7, label="PMOS boosters (on the AVDD trunk)"),
                       Line2D([], [], marker="o", color="white", mec=INK2, mew=1.6, ls="", ms=7, label="NMOS boosters (on the AVSS trunk)")], loc="lower left", fontsize=8)
    # (d) the level along the trunks
    ax = fig.add_subplot(gs[3])
    fed = {"ltd": 1065.96, "lts": 1029.26}
    cases = ((dict(case="typical", trims="map", avdd_board=3.4, r="nominal", phase="A"), NOM, "-", "typical 4/2, nominal"),
             (dict(case="typical", trims="map", avdd_board=3.4, r="high", phase="A"), HIGH, "-", "typical 4/2, high"),
             (dict(case="ff", trims="max", avdd_board=3.45, r="high", phase="A"), HIGH, (0, (4, 2)), "ff 8/8 (largest trims), high"))
    for kw, col, ls, lab in cases:
        x = one(**kw)
        for pre, sign, ref in (("ltd", -1, x["avdd_afe"]), ("lts", 1, x["avss_afe"])):
            ys = sorted(float(k[8:].replace("p", ".")) for k in x if k.startswith(f"v_{pre}_t_"))
            ys = ys[::-1]                                   # from the fed end outwards
            d = [0.0] + [fed[pre] - y for y in ys]
            vt = [0.0] + [(x[f"v_{pre}_t_{str(y).replace('.', 'p')}"] - ref) * 1e3 for y in ys]
            vr = [(x[f"v_{pre}_r_{str(y).replace('.', 'p')}"] - ref) * 1e3 for y in ys]
            ax.plot(d, vt, color=col, ls=ls, lw=1.6)
            ax.plot(d[1:], vr, "o", color=col, ms=4.5, mec="white", mew=0.6)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xlim(0, 90)
    ax.set_ylim(-125, 150)
    ax.set_xlabel("distance along the trunk from its fed end (um)")
    ax.set_title("(d) Level along the trunks against the AFE's rail (mV)")
    ax.text(88, 100, "AVSS trunk\n(NMOS boosters at its far end)", ha="right", fontsize=8.5, color=INK2)
    ax.text(2, -118, "AVDD trunk\n(PMOS boosters in the middle)", ha="left", fontsize=8.5, color=INK2)
    ax.legend(handles=[Line2D([], [], color=c, ls=ls, lw=1.6, label=lab) for _, c, ls, lab in cases] +
              [Line2D([], [], marker="o", color=INK2, ls="", ms=4.5, label="behind the row's one via")], loc="upper left", fontsize=8)
    p = os.path.join(out, "gf180_fgs_16_afe_booster_supply_r.png")
    fig.savefig(p)
    print("wrote", p)


def fig17(loop, base, rdir, out):
    runs = {"none": base}
    for n in sorted(os.listdir(rdir), key=lambda n: n != "loop_nominal"):
        if n.startswith("loop_") and n[5:] in loop and n[5:] != "none":
            runs[n[5:]] = os.path.join(rdir, n)
    data = {}
    for tag, d in runs.items():
        a = np.loadtxt(os.path.join(d, "out.csv"))
        data[tag] = (a[:, 0], a[:, 1::2])
    t0, c0 = data["none"]
    lab = {"none": ("no supply resistance", NONE), "nominal": ("nominal, bulks on the local taps", NOM), "high_gbulk": ("high, bulks at the pad's level", HIGH)}
    fig = plt.figure(figsize=(19.5, 6.9), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.3, 1.3, 1.3, 0.9])
    head = []
    for tag in runs:
        if tag != "none":
            x = loop[tag]
            f, f0 = x["fit"], loop["none"]["fit"]
            head.append(f"{lab[tag][0]}: ADC supply current {f['iavdd_mean_ma']:.2f} mA (without {f0['iavdd_mean_ma']:.2f} mA), fitted DAC1 level {f['dac1_level']:.4f} "
                        f"(without {f0['dac1_level']:.4f}), residual {f['residual']:.4f} rms (without {f0['residual']:.4f})")
    sums = [f"{'equal' if round(loop[t]['mean_level'] * loop[t]['clocks']) == round(loop[t]['mean_level_none'] * loop[t]['clocks']) else 'different by ' + str(abs(round(loop[t]['mean_level'] * loop[t]['clocks']) - round(loop[t]['mean_level_none'] * loop[t]['clocks'])))} ({lab[t][0].split(',')[0]})"
            for t in runs if t != "none" and "mean_level" in loop[t]]
    fig.suptitle("The extracted ADC loop with OTA1's supply networks tracks the input as without them: the fitted DAC1 level moves by 0.3 % or less and the sum of the 82 DAC1 levels is "
                 + ", ".join(sums) + ".\n"
                 "The error at the summing node grows as OTA1's transconductance falls (20 kHz, 0.28 V pk at the ADC input, 100 us; one short run per case, not a measure of in-band noise).\n"
                 + "\n".join(head), x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("adc_loop_mc.py's typical run of r12 (eeg_adc, eeg_bias, eeg_ref extracted, the chip's reference path, AVDD 3.245 V at the ADC) with the networks on OTA1's devices; "
                  "window 20-100 us as tr_window.py", x=0.995, ha="right", fontsize=8, color=MUTED)
    sel = t0 >= 20e-6
    ax = fig.add_subplot(gs[0])
    for tag, (t, c) in data.items():
        ax.plot(t * 1e6, (c[:, 1] - c[:, 2]) * 1e3, color=lab[tag][1], lw=1.0 if tag != "none" else 2.0, label=lab[tag][0], zorder=2 if tag != "none" else 1)
    ax.set_xlim(20, 100)
    ax.set_xlabel("time (us)")
    ax.set_title("(a) First integrator output O1P - O1N (mV)")
    ax.legend(loc="upper right", fontsize=8)
    ax = fig.add_subplot(gs[1])
    for tag, (t, c) in data.items():
        ax.plot(t * 1e6, (c[:, 3] - c[:, 4]) * 1e3, color=lab[tag][1], lw=0.8, zorder=2 if tag != "none" else 1)
    ax.set_xlim(60, 66)
    yb = np.concatenate([((c[:, 3] - c[:, 4]) * 1e3)[(t >= 60e-6) & (t <= 66e-6)] for t, c in data.values()])
    ax.set_ylim(yb.min() - 0.05, yb.max() + 0.05)
    ax.set_xlabel("time (us)")
    ax.set_title("(b) Summing node I1P - I1N (mV), six clocks")
    ax = fig.add_subplot(gs[2])
    for tag, (t, c) in data.items():
        ax.step(t * 1e6, np.rint((c[:, 9] + 0.5) * 31), where="post", color=lab[tag][1], lw=1.0 if tag != "none" else 2.2, zorder=2 if tag != "none" else 1)
    ax.set_xlim(20, 100)
    ax.set_ylim(-0.5, 31.5)
    ax.set_xlabel("time (us)")
    ax.set_title("(c) DAC1 level (0-31)")
    ax = fig.add_subplot(gs[3])
    ax.axis("off")
    rows = [("", *[{"none": "without", "nominal": "nominal", "high_gbulk": "high"}.get(t, t) for t in runs])]
    keys = (("loop gain", "loop_gain", "{:.4f}"), ("DAC1 level (x full scale)", "dac1_level", "{:.4f}"), ("residual (rms)", "residual", "{:.4f}"),
            ("O1 swing (mV pk-pk)", "o1_pp_mv", "{:.1f}"), ("O2 swing (mV pk-pk)", "o2_pp_mv", "{:.1f}"), ("summing node (uV rms)", "i1_rms_uv", "{:.0f}"),
            ("summing node (mV peak)", "i1_pk_mv", "{:.3f}"), ("O1 common mode (V)", "o1_cm_v", "{:.4f}"), ("ADC supply current (mA)", "iavdd_mean_ma", "{:.3f}"),
            ("codes at ideal thresholds", "agree", "{:.3f}"))
    for name, k, f in keys:
        rows.append((name, *[f.format(loop[t]["fit"][k]) if t in loop and k in loop[t].get("fit", {}) else "-" for t in runs]))
    tb = ax.table(cellText=rows, loc="center", cellLoc="left", colWidths=[0.46] + [0.18] * len(runs))
    tb.auto_set_font_size(False)
    tb.set_fontsize(8.5)
    tb.scale(1, 1.6)
    for (r, c), cell in tb.get_celld().items():
        cell.set_edgecolor("#e2e8f0")
        if r == 0:
            cell.set_text_props(color=INK, fontweight="medium")
    for tag in runs:
        if tag != "none" and "clocks_with_a_different_dac1_level" in loop[tag]:
            x = loop[tag]
            rows_ = (f"{lab[tag][0].split(',')[0]}: {x['clocks_with_a_different_dac1_level']} of {x['clocks']} clocks with another DAC1 level than without (largest {x['largest_level_difference']}),\n"
                     f"   sum of the levels {round(x['mean_level'] * x['clocks'])} against {round(x['mean_level_none'] * x['clocks'])}")
            ax.text(0.0, 0.10 - 0.09 * (list(runs).index(tag) - 1), rows_, transform=ax.transAxes, fontsize=7.5, color=MUTED, va="top")
    ax.set_title("(d) Sine fit and levels over 20-100 us")
    p = os.path.join(out, "gf180_fgs_17_adc_loop_supply_r.png")
    fig.savefig(p)
    print("wrote", p)


def main():
    which = sys.argv[1]
    if which == "15":
        fig15(json.load(open(sys.argv[2])), sys.argv[3])
    elif which == "16":
        fig16(json.load(open(sys.argv[2])), sys.argv[3])
    else:
        fig17(json.load(open(sys.argv[2])), sys.argv[3], sys.argv[4], sys.argv[5])


if __name__ == "__main__":
    main()
