#!/usr/bin/env python3
"""Figures of the audit's fourth round of checks of FGS (12/11).

  08  the foundry manual against the checks that ran on FGS (drm_cover.py), the bond pad chapter measured on the
      layout (drm_uncoded.py) and the metal over the resistor strips (match_cover.py)
  09  the ESD discharge paths between the pads (esd_paths.py) and how a current forced into an electrode pad
      divides between the pad's diodes and the core's junctions (inj_split.py)

usage: gf180/tools/venv310/bin/python -I figs_more3.py DRM_COVER.json DRM_UNCODED.json DRM_UNCODED_R15.json
                                                       MATCH_COVER.json ESD_PATHS.json INJ_SPLIT.json OUTDIR
Writes OUTDIR/gf180_fgs_08_rulebook_pad_cover.png and OUTDIR/gf180_fgs_09_esd_injection.png."""
import json
import os
import re
import sys
from collections import Counter, OrderedDict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, INK, INK2, LIGHT, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

NEW, REF, ALT, AMB, PNK = "#4f46e5", "#94a3b8", "#0f766e", "#b45309", "#be185d"
CHAPTERS = OrderedDict([("07", "7  Layout rules"), ("08", "8  Antenna"), ("09", "9  Bond pad"), ("10", "10  Analog devices"),
                        ("11", "11  SRAM cells"), ("12", "12  Scribe line, seal ring"), ("13", "13  Dummy fill"), ("14", "14  Reliability")])
CELLS = [("rdac_r", "RIN and DAC1 units"), ("adc_r21", "R21"), ("q_loads", "quantizer preamp loads"), ("eeg_qladder", "quantizer ladder"),
         ("odp_r", "offset DAC, P half"), ("odn_r", "offset DAC, N half"), ("bias_rdiv", "bias: cascode divider"),
         ("bias_rvcm", "bias: VCM divider"), ("bias_riso", "bias: isolation"), ("bias_r0", "bias: R0"),
         ("afe_rck_p", "clock supply filter, AVDD"), ("afe_rck_n", "clock supply filter, AVSS"), ("ppolyf_u_resistor", "reference series R")]


def bare(ax, keep=("bottom",)):
    for k, sp in ax.spines.items():
        sp.set_visible(k in keep)


def fig08(cov, unc, unc15, mc, out):
    fig = plt.figure(figsize=(19.0, 6.9), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1.25, 1.05])
    n_all = len(cov["rules"])
    n_ev = sum(1 for r in cov["rules"] if r["evaluated_by"])
    fig.suptitle(f"Of the foundry manual's {n_all} numbered rows the checks that ran on FGS evaluate {n_ev}; the bond pad chapter, measured directly, "
                 "differs from r15 only under the opening; the RIN and DAC1 resistors have no metal over them",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…), r15 (816484ef…); manual: GF180MCU design manual (public PDK documentation); checks: precheck 1.8.2 run of 12/10 "
                  "(DRC, antenna, density) and the CUP deck; measurements of 12/11", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) the manual by chapter
    ax = fig.add_subplot(gs[0])
    kinds = [("evaluated on FGS", REF, lambda r: bool(r["evaluated_by"])),
             ("rule, its subject is in FGS", NEW, lambda r: not r["evaluated_by"] and r["kind"] != "guideline" and r["applies"]),
             ("rule, subject absent", "#c7d2fe", lambda r: not r["evaluated_by"] and r["kind"] != "guideline" and not r["applies"]),
             ("guideline, its subject is in FGS", ALT, lambda r: not r["evaluated_by"] and r["kind"] == "guideline" and r["applies"]),
             ("guideline, subject absent", "#99e6dc", lambda r: not r["evaluated_by"] and r["kind"] == "guideline" and not r["applies"])]
    per = {c: Counter() for c in CHAPTERS}
    for r in cov["rules"]:
        c = re.match(r"drm_(\d+)", r["page"]).group(1)
        for name, _, f in kinds:
            if f(r):
                per[c][name] += 1
    y = np.arange(len(CHAPTERS))[::-1]
    left = np.zeros(len(CHAPTERS))
    for name, col, _ in kinds:
        v = np.array([per[c][name] for c in CHAPTERS], float)
        ax.barh(y, v, left=left, height=0.62, color=col, edgecolor="white", linewidth=1.2, zorder=3, label=f"{name} ({int(v.sum())})")
        for yi, vi, li in zip(y, v, left):
            if vi >= 9:
                ax.text(li + vi / 2, yi, f"{int(vi)}", ha="center", va="center", fontsize=8, color="white" if col in (NEW, ALT) else INK)
        left += v
    for yi, c in zip(y, CHAPTERS):
        ax.text(left[list(CHAPTERS).index(c)] + 4, yi, f"{int(left[list(CHAPTERS).index(c)])}", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, list(CHAPTERS.values()), fontsize=9)
    ax.set_xlim(0, max(left) * 1.12)
    ax.set_xlabel("numbered rows of the manual")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.set_title("The manual's rows by chapter, and whether a check that ran on FGS evaluates them")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=2, fontsize=8.5, columnspacing=1.2)

    # (b) the bond pad chapter
    ax = fig.add_subplot(gs[1])
    w, w15 = unc["pad"]["worst_over_pads"], unc15["pad"]["worst_over_pads"]
    rows = [("Opening, size (PAD.1)", 40, [(unc["pad"]["PAD.1_opening_um"][0][0], "")], "≥"),
            ("Opening to opening (PAD.2)", 9, [(unc["pad"]["PAD.2_opening_space_min_um"], "")], "≥"),
            ("Top metal past the opening's edge (PAD.4, rule)", 2, [(w["PAD.4_top_metal_overlap_of_opening_um"], "")], "="),
            ("Metal past the vias, ring round the opening (PAD.7–12)", 0.5, [(w["ring:v3_in_m3_min_overlap_um [PAD.10]"], "")], "≥"),
            ("Metal past the vias under the opening (outside the guideline's check)", None,
             [(w["under:v3_in_m3_min_overlap_um [PAD.10]"], "FGS"), (w15["under:v3_in_m3_min_overlap_um [PAD.10]"], "r15")], ""),
            ("Opening to the seal ring (PAD.15)", 30, [(unc["pad"]["PAD.15_16_opening_to_seal_ring_marker_um"]["min"], "organizers' template")], "≥"),
            ("Opening to COMP (PAD.17, wedge bond)", 15, [(w["PAD.17_opening_to_comp_um"], "substrate tap of the PDK's pad cell")], "≥"),
            ("Opening to Poly2 (PAD.18, wedge bond)", 15, [(w["PAD.18_opening_to_poly_um"], "PDK's pad cell")], "≥"),
            ("Opening to other Metal1 (PAD.19a, wedge bond)", 6, [(w["PAD.19a_opening_to_other_m1_um"], "PDK's pad cell")], "≥"),
            ("Opening to other Metal2 (PAD.19a, wedge bond)", 6, [(w["PAD.19a_opening_to_other_m2_um"], "PDK's pad cell")], "≥"),
            ("Opening to other Metal3–5 (PAD.19a, b)", 6, [(w["PAD.19a_opening_to_other_m3_um"], "")], "≥"),
            ("Pad metal to pad metal (PAD.20)", 5, [(20.0, "none within 20 µm")], "≥")]
    y = np.arange(len(rows))[::-1]
    for yi, (name, lim, vals, rel) in zip(y, rows):
        ax.axhline(yi, color=LIGHT, lw=0.5, zorder=1)
        if lim is not None:
            ax.plot([lim, lim], [yi - 0.3, yi + 0.3], color=INK, lw=1.6, zorder=3, solid_capstyle="butt")
        for v, note in vals:
            ok = lim is None or v >= lim * 0.999
            col = REF if note == "r15" else (NEW if ok else BAD)
            ax.plot([v], [yi], "o", ms=7.5, color=col, mec="white", mew=1.2, zorder=4)
            lab = f"> {v:g}  ({note})" if note.startswith("none") else f"{v:g}" + (f"  {note}" if note else "")
            right = lim is None or v >= lim * 0.999
            ax.text(v * (1.25 if right else 0.8), yi + (0.0 if len(vals) == 1 else (0.26 if note == "FGS" else -0.26)), lab,
                    ha="left" if right else "right", va="center", fontsize=8, color=INK2 if ok else BAD,
                    bbox=dict(fc="white", ec="none", pad=1.2), zorder=2)
    ax.set_xscale("log")
    ax.set_xlim(0.035, 400)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=8.5)
    ax.set_xlabel("µm (log scale)")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.set_title("The bond pad chapter measured on FGS (all 72 pads, smallest value)")
    ax.legend(handles=[Line2D([], [], color=INK, lw=1.6, label="the manual's number"),
                       Line2D([], [], marker="o", ls="", ms=7, color=NEW, mec="white", label="FGS, meets it (same in r15)"),
                       Line2D([], [], marker="o", ls="", ms=7, color=BAD, mec="white", label="FGS, below it (same in r15)"),
                       Line2D([], [], marker="o", ls="", ms=7, color=REF, mec="white", label="r15 where it differs")],
              loc="upper center", bbox_to_anchor=(0.35, -0.1), ncol=2, fontsize=8.5, columnspacing=1.2)

    # (c) metal over the resistor strips
    ax = fig.add_subplot(gs[2])
    rng = {}
    for g in mc["groups"]:
        d = rng.setdefault(g["cell"], {k: [1.0, 0.0] for k in ("m3", "m4", "m5")})
        for k in d:
            d[k][0] = min(d[k][0], g["cover"][k]["min"])
            d[k][1] = max(d[k][1], g["cover"][k]["max"])
    cells = {c["cell"]: c for c in mc["cells"]}
    lay = [("m3", "Metal3", ALT, 0.24), ("m4", "Metal4", NEW, 0.0), ("m5", "Metal5", AMB, -0.24)]
    y = np.arange(len(CELLS))[::-1]
    labels = []
    for yi, (cell, name) in zip(y, CELLS):
        c = cells[cell]
        labels.append(f"{name} ({c['strips']})")
        ax.axhspan(yi - 0.46, yi + 0.46, color="#f8fafc" if (yi % 2) else "white", zorder=0)
        for k, _, col, dy in lay:
            lo, hi = rng[cell][k]
            if hi > 0:
                ax.plot([100 * lo, 100 * hi], [yi + dy, yi + dy], color=col, lw=2.0, solid_capstyle="round", zorder=3, alpha=0.55)
                ax.plot([100 * c["cover"][k]], [yi + dy], "o", ms=5.5, color=col, mec="white", mew=1.0, zorder=4)
        if c["strips_with_any_metal"] == 0:
            ax.text(2, yi, "no metal on any layer", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, labels, fontsize=8.5)
    ax.set_xlim(-2, 104)
    ax.set_ylim(-0.6, len(CELLS) - 0.4)
    ax.set_xlabel("share of a strip's body under the layer (%)")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.set_title("Metal over the poly resistor strips, by cell (strips in brackets)")
    ax.legend(handles=[Line2D([], [], color=col, lw=2.0, marker="o", ms=5.5, mec="white", label=f"{nm}: range over the strips, dot = area-weighted mean")
                       for _, nm, col, _ in lay], loc="upper center", bbox_to_anchor=(0.4, -0.1), ncol=1, fontsize=8.5)
    fig.savefig(os.path.join(out, "gf180_fgs_08_rulebook_pad_cover.png"))
    plt.close(fig)


def fig09(esd, inj, out):
    fig = plt.figure(figsize=(19.0, 6.6), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.15, 1.0])
    fig.suptitle("Every pad pair has a discharge path through the ring's diodes and clamps, but an electrode pad reaches AVDD and AVSS sooner through the core's "
                 "input switches; with equal supplies about 90 % of a forced current enters those junctions",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS's extracted netlists (KLayout dump and Magic), identical for r15; DC only, PDK models, typical unless marked; "
                  "the split is a junction current, not a latch-up trigger current", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) ESD paths
    ax = fig.add_subplot(gs[0])
    comp = Counter()
    for v in esd["by_class"].values():
        for k, n in v["ring"].items():
            comp[k] += n
    names = [("0 clamp, 1 diode", "1 diode"), ("1 clamp, 0 diode", "1 clamp"), ("1 clamp, 1 diode", "1 clamp + 1 diode"), ("1 clamp, 2 diode", "1 clamp + 2 diodes")]
    core = [(c["classes"].replace("->", "to"), c["pad_pairs"], c["relation"].startswith("shorter")) for c in esd["core_junction_summary"]]
    core.sort(key=lambda t: (not t[2], -t[1]))
    labels = [n for _, n in names] + [""] + [c[0] for c in core]
    y = np.arange(len(labels))[::-1]
    for yi, (k, _) in zip(y, names):
        ax.barh(yi, comp[k], height=0.6, color=REF, zorder=3)
        ax.text(comp[k] + 40, yi, f"{comp[k]:,}", va="center", fontsize=9, color=INK2)
    for yi, (_, n, shorter) in zip(y[len(names) + 1:], core):
        ax.barh(yi, n, height=0.6, color=NEW if shorter else "#a5b4fc", zorder=3)
        ax.text(n + 40, yi, f"{n}   " + ("core path shorter" if shorter else "core path as short"), va="center", fontsize=9, color=INK2)
    ax.text(0, y[len(names)] - 0.05, "pairs where a junction of the core gives a path as short or shorter (115 of them):", fontsize=8.5, color=INK, va="center")
    ax.text(0, y[0] + 0.62, f"shortest path through the pad ring's own devices, all {sum(comp.values()):,} pairs between different nets:", fontsize=8.5, color=INK, va="center")
    ax.set_yticks(y, labels, fontsize=9)
    ax.set_xlim(0, 3900)
    ax.set_ylim(-0.6, len(labels) - 0.1)
    ax.set_xlabel("ordered pad pairs (zap from the first to the second)")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.set_title("ESD: elements in the shortest discharge path\n(no pair is without a path; no clamp sits between AVDD and AVSS)")

    # (b) the split against the forced current
    ax = fig.add_subplot(gs[1])
    g = np.array(inj["grid_a"])
    series = [("pos", "equal_3v30", "pushed above the rails, AVDD = DVDD = 3.30 V", NEW),
              ("pos", "operating_3v40_3v30", "above, AVDD 3.40 V, DVDD 3.30 V", ALT),
              ("pos", "avdd_3v45_dvdd_3v30", "above, AVDD 3.45 V, DVDD 3.30 V", AMB),
              ("neg", "equal_3v30", "pulled below ground (any supplies)", PNK)]
    cases = {(c["pad"], "pos" if c["pol"] > 0 else "neg", c["supply"], c["temp"], c["variant"]): c for c in inj["cases"]}
    for pol, sup, name, col in series:
        top = 0.0
        for temp, ls in ((27, "-"), (85, (0, (4, 2)))):
            c = cases[("ELP", pol, sup, temp, "main")]
            sh = np.array(c["share"]["well" if pol == "pos" else "sub"])
            m = g >= 1e-5
            ax.plot(1e3 * g[m], 100 * sh[m], color=col, lw=2.0, ls=ls, zorder=3)
            top = max(top, 100 * sh[m][:12].max())
        ax.plot([0.0125, 0.019], [top + 3.4, top + 3.4], color=col, lw=2.0, zorder=4, solid_capstyle="butt")
        ax.text(0.0215, top + 3.4, name, color=INK2, fontsize=8.5, va="center", bbox=dict(fc="white", ec="none", pad=1.0), zorder=4)
    ax.set_xscale("log")
    ax.set_xlim(0.01, 20)
    ax.set_ylim(0, 100)
    ax.set_xlabel("current forced into ELP (mA, log scale)")
    ax.set_ylabel("share that enters the core's junctions (%)")
    bare(ax, keep=("bottom", "left"))
    ax.set_title("Electrode pad ELP: how a forced current divides\n(the rest goes through the pad ring's ESD diodes)")
    ax.legend(handles=[Line2D([], [], color=INK2, lw=2.0, label="27 °C"), Line2D([], [], color=INK2, lw=2.0, ls=(0, (4, 2)), label="85 °C")],
              loc="center right", bbox_to_anchor=(1.0, 0.56), fontsize=8.5)

    # (c) forced current at which the core carries the reference current
    ax = fig.add_subplot(gs[2])
    ref = 1e3 * inj["core_ref_a"]
    rows = [("above, AVDD = DVDD = 3.30 V", "pos", "equal_3v30", NEW), ("above, chip unpowered (0 V)", "pos", "unpowered_0v", NEW),
            ("above, AVDD 3.40 / DVDD 3.30 V", "pos", "operating_3v40_3v30", ALT), ("above, AVDD 3.45 / DVDD 3.30 V", "pos", "avdd_3v45_dvdd_3v30", AMB),
            ("above, AVDD 3.30 / DVDD 2.97 V", "pos", "avdd_3v30_dvdd_2v97", REF), ("below ground", "neg", "equal_3v30", PNK)]
    y = np.arange(len(rows))[::-1]
    for yi, (name, pol, sup, col) in zip(y, rows):
        vals = [1e3 * cases[("ELP", pol, sup, t, "main")]["i_inj_at_core_ref_a"] for t in (27, 37, 85)]
        ax.plot([min(vals), max(vals)], [yi, yi], color=col, lw=2.0, alpha=0.55, zorder=3, solid_capstyle="round")
        for v, mk in zip(vals, ("o", "s", "D")):
            ax.plot([v], [yi], mk, ms=6.5, color=col, mec="white", mew=1.0, zorder=4)
        ax.text(max(vals) * 1.25, yi, f"{min(vals):,.1f}–{max(vals):,.1f} mA" if max(vals) < 100 else f"{min(vals):,.0f}–{max(vals):,.0f} mA",
                va="center", fontsize=8.5, color=INK2)
    ax.axvline(ref, color=INK, lw=1.0, zorder=2)
    ax.text(ref * 0.9, len(rows) - 0.45, f"{ref:.1f} mA", ha="right", va="center", fontsize=8.5, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(4, 6000)
    ax.set_ylim(-0.6, len(rows) - 0.2)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=9)
    ax.set_xlabel("current forced into ELP (mA, log scale)")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.set_title(f"Forced current at which the core's junctions carry {ref:.1f} mA\n(the first-order well estimate of section 4.4.6)")
    ax.legend(handles=[Line2D([], [], marker=mk, ls="", ms=6.5, color=INK2, mec="white", label=lab) for mk, lab in (("o", "27 °C"), ("s", "37 °C"), ("D", "85 °C"))],
              loc="lower right", fontsize=8.5, ncol=3)
    fig.savefig(os.path.join(out, "gf180_fgs_09_esd_injection.png"))
    plt.close(fig)


def main():
    a = sys.argv[1:]
    cov, unc, unc15, mc, esd, inj = (json.load(open(p)) for p in a[:6])
    out = a[6]
    vizstyle.apply()
    fig08(cov, unc, unc15, mc, out)
    fig09(esd, inj, out)
    print("FIGS_MORE3_DONE", out)


if __name__ == "__main__":
    main()
