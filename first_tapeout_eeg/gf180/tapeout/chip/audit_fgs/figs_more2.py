#!/usr/bin/env python3
"""Figures of the audit's third round of checks of FGS (12/10 night).

  06  the bond pad's metal against the two pad libraries the organizers list (pad_stack.py), the bond wires on
      the default breakout board (wire_geom.py, board_map.py) and the whole-die layer ratios (density_margin.py)
  07  the distance of the active areas to their taps against the foundry manual's latch-up limits (tap_dist.py)
      and the core diffusion on the electrode pads (io_diff.py)

usage: gf180/tools/venv310/bin/python -I figs_more2.py PAD_STACK.json WIRE_GEOM.json BOARD_MAP.json DENSITY.json
                                                       TAP_DIST.json TAP_DIST_MAP.npz IO_DIFF.json OUTDIR
Writes OUTDIR/gf180_fgs_06_pad_wire_density.png and OUTDIR/gf180_fgs_07_tap_distance.png."""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, HAIR, INK, INK2, LIGHT, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Polygon, Rectangle  # noqa: E402

NEW, REF, ALT = "#4f46e5", "#94a3b8", "#0f766e"        # FGS, the foundry library (r15), the community library
PADS3 = [("fd_io (r15)", "foundry library (r15)", REF), ("fgs", "FGS", NEW), ("ocd_io", "community library", ALT)]
ESD_PAD_UM2 = 600.0     # one analog pad's diode to each rail (gf180mcu_fd_io__asig_5p0: m = 4, 150 um2 each)


def fig06(ps, wg, bmap, dens, out):
    fig = plt.figure(figsize=(18.5, 6.3), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.05, 1.25, 1.0, 1.0])
    fig.suptitle("FGS's bond pad has the slot width of the community library but narrower lines and less metal around its vias; "
                 "the wires follow from the slot's pad positions, and every layer ratio stays inside the density rules",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…), r15 (816484ef…), gf180mcu_ocd_io from the organizers' template; board: the organizers' Run 2 breakout for the 1x0p5 slot; "
                  "densities from the precheck 1.8.2 runs of 12/10", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) the bond pad, five quantities
    sub = gs[0].subgridspec(5, 1, hspace=0.05)
    pc = ps["pad_cell"]
    rows = [("Metal2–4 under the opening", "%", [100 * pc[k]["metal"]["m3"]["coverage"] for k, _, _ in PADS3], None),
            ("line width", "µm", [pc[k]["metal"]["m3"]["line_width"]["min_um"] for k, _, _ in PADS3], None),
            ("slot width", "µm", [pc[k]["metal"]["m3"]["slot_width"]["min_um"] for k, _, _ in PADS3], None),
            ("via cuts per layer under the opening", "", [pc[k]["via"]["v3"]["cuts_under_opening"] for k, _, _ in PADS3], None),
            ("via enclosure, smallest (red: rule 0.01 µm)", "µm", [pc[k]["via"]["v3"]["enclosure_by_m3"]["min_um"] for k, _, _ in PADS3], 0.01)]
    for r, (name, unit, vals, rule) in enumerate(rows):
        ax = fig.add_subplot(sub[r])
        y = np.arange(3)[::-1]
        ax.barh(y, vals, height=0.62, color=[c for _, _, c in PADS3], zorder=3)
        for yi, v in zip(y, vals):
            txt = f"{v:,.0f}" if v >= 100 else f"{v:.0f}" if unit == "%" else f"{v:.3g}" if rule is not None else f"{v:.1f}"
            ax.text(v + max(vals) * 0.02, yi, txt + (f" {unit}" if unit else ""), va="center", fontsize=8.5, color=INK2)
        if rule is not None:
            ax.axvline(rule, color=BAD, lw=1.0, zorder=4)
        ax.set_xlim(0, max(vals) * 1.3)
        ax.set_yticks(y, [lab for _, lab, _ in PADS3] if r == 0 else ["", "", ""], fontsize=8)
        ax.set_xticks([])
        ax.grid(False)
        ax.spines["bottom"].set_visible(False)
        ax.set_title(("The bond pad's Metal2–4 and vias\n\n" if r == 0 else "") + name, fontsize=9 if r else None, loc="left", pad=3, color=INK if r == 0 else INK2)

    # (b) plan view of the wires
    ax = fig.add_subplot(gs[1])
    g = wg["geometry"]
    sig = {row[0]: row[5] for row in bmap}
    used = {f for f, s in sig.items() if s != "unused"}
    dw, dh = wg["die_mm"]
    ax.add_patch(Rectangle((-dw / 2, -dh / 2), dw, dh, fc="#f1f5f9", ec=LIGHT, lw=0.8, zorder=1))
    for i in range(72):
        fx, fy, rot, w, h = g["fingers"][i]
        a = math.radians(g["rotation_sign"] * rot)
        c, s = math.cos(a), math.sin(a)
        pts = [(fx + c * u - s * v, fy + s * u + c * v) for u, v in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        ax.add_patch(Polygon(pts, closed=True, fc="#cbd5e1" if (i + 1) not in used else "#a5b4fc", ec="none", zorder=2))
        (px, py, _), (lx, ly) = g["pads"][i], g["land_inner"][i]
        ax.plot([px, lx], [py, ly], color=NEW if (i + 1) in used else "#cbd5e1", lw=0.9 if (i + 1) in used else 0.6, zorder=3 if (i + 1) in used else 2.5)
    for f, dx, dy, ha in ((57, -0.3, 0.95, "center"), (37, 0.75, 0.55, "left"), (60, -0.75, 0.55, "right"), (30, 0.65, 0, "left"), (66, -0.65, 0, "right")):
        fx, fy = g["fingers"][f - 1][:2]
        w_ = wg["cases"]["to 0.15 mm inside the finger's near end"]["wires"][f - 1]
        ax.plot([fx, fx + dx * 0.8], [fy, fy + dy * 0.75], color=LIGHT, lw=0.6, zorder=1.5)
        ax.text(fx + dx, fy + dy, f"{sig[f]}\n{w_['length_mm']:.2f} mm, {w_['angle_deg']:.0f}°", fontsize=7.5, color=INK2, ha=ha, va="center", linespacing=1.3)
    ax.text(0, 0, f"die {dw:.3f} × {dh:.3f} mm", ha="center", va="center", fontsize=8.5, color=MUTED)
    ax.set_xlim(-6.6, 6.6)
    ax.set_ylim(-5.4, 5.9)
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(False)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("The 72 wires on the default board (plan view)")
    ax.legend(handles=[Line2D([], [], color=NEW, lw=1.2, label=f"used pad ({len(used)})"), Line2D([], [], color="#cbd5e1", lw=1.0, label=f"unused pad ({72 - len(used)})")],
              loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))

    # (c) length against angle
    ax = fig.add_subplot(gs[2])
    near = wg["cases"]["to 0.15 mm inside the finger's near end"]["wires"]
    cen = wg["cases"]["to the finger's centre"]["wires"]
    ax.scatter([w_["angle_deg"] for w_ in cen], [w_["length_mm"] for w_ in cen], s=14, color="#e2e8f0", zorder=2, label="to the finger's centre")
    ax.scatter([w_["angle_deg"] for w_ in near if w_["finger"] not in used], [w_["length_mm"] for w_ in near if w_["finger"] not in used], s=16, color=REF, zorder=3,
               label="to the finger's near end, unused pad")
    ax.scatter([w_["angle_deg"] for w_ in near if w_["finger"] in used], [w_["length_mm"] for w_ in near if w_["finger"] in used], s=22, color=NEW, zorder=4,
               label="to the finger's near end, used pad")
    ax.axhline(3.0, color=BAD, lw=1.0, zorder=1)
    ax.axvline(45.0, color=BAD, lw=1.0, zorder=1)
    ax.text(1, 3.03, "organizers' rule: below 3 mm", fontsize=8, color=BAD, va="bottom")
    ax.text(44.3, 1.72, "at most 45°", fontsize=8, color=BAD, ha="right", va="bottom", rotation=90)
    ax.set_xlim(0, 50)
    ax.set_ylim(1.6, 3.85)
    ax.set_xlabel("wire angle to the normal of the die edge (degrees)")
    ax.set_ylabel("wire length in plan view (mm)")
    ax.set_title("Length and angle of the 72 wires; none cross")
    ax.legend(loc="upper left", fontsize=8, handletextpad=0.3)

    # (d) densities
    ax = fig.add_subplot(gs[3])
    lays = list(dens.keys())
    y = np.arange(len(lays))[::-1]
    ax.barh(y + 0.19, [dens[k]["fgs"] for k in lays], height=0.34, color=NEW, zorder=3, label="FGS")
    ax.barh(y - 0.19, [dens[k]["r15"] for k in lays], height=0.34, color=REF, zorder=3, label="r15")
    for yi, k in zip(y, lays):
        ax.plot([dens[k]["min"]] * 2, [yi - 0.42, yi + 0.42], color=BAD, lw=1.4, zorder=5)
        if dens[k]["max"]:
            ax.plot([dens[k]["max"]] * 2, [yi - 0.42, yi + 0.42], color=BAD, lw=1.4, zorder=5)
        ax.text(max(dens[k]["fgs"], dens[k]["r15"]) + 1.2, yi, f"{dens[k]['fgs']:.1f} / {dens[k]['r15']:.1f} %", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, lays)
    ax.set_xlim(0, 104)
    ax.set_xlabel("share of the die area (%)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Whole-die layer ratios against the density rules")
    ax.legend(handles=[Patch(color=NEW, label="FGS"), Patch(color=REF, label="r15"), Line2D([], [], color=BAD, lw=1.4, label="rule limit")], loc="center right", fontsize=8)
    fig.savefig(os.path.join(out, "gf180_fgs_06_pad_wire_density.png"))
    plt.close(fig)


def limit_of(cls):
    """The limit in um of one of tap_dist.py's classes ("LV, 50 um", "LV, 30 um", "15 um (...)")."""
    return 50.0 if cls.startswith("LV, 50") else 30.0 if cls.startswith("LV, 30") else 15.0


def fig07(td, mp, io, out):
    fig = plt.figure(figsize=(18.5, 6.6), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.55, 1.0, 0.95])
    fig.suptitle("The large analog transistors lie up to 147 µm from a substrate or well tap, beyond the foundry manual's 50 µm (LU.3, LU.4), "
                 "which the public DRC does not check; the same in r15", x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…); r15 gives the same values. Limits: GF180MCU design manual 14.3.1 (50 µm for 3.3 V devices, 30 or 15 µm near an n-well, 15 µm for 5/6 V devices). "
                  "Well estimate: n-well sheet 1 kΩ per square, current spread evenly, first order", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) map
    ax = fig.add_subplot(gs[0])
    r = np.maximum(mp["n"], mp["p"])
    dw, dh = [float(v) for v in mp["die_um"]]
    cls = np.zeros(r.shape, dtype=np.uint8)
    cls[r > 0] = 1
    cls[r > 0.5] = 2
    cls[r > 1.0] = 3
    ax.imshow(cls, origin="lower", extent=(0, r.shape[1] * float(mp["step_um"]), 0, r.shape[0] * float(mp["step_um"])), cmap=ListedColormap(["white", "#dbe1ea", "#8b93c9", BAD]),
              vmin=0, vmax=3, interpolation="nearest", zorder=1)
    short = {"afe_top": "afe_top (AFE)", "adc_top": "adc_top (ADC)", "eeg_digital_top": "eeg_digital_top", "eeg_bias": "eeg_bias", "eeg_ref": "eeg_ref", "eeg_testmux": "testmux"}
    for nm, b in zip(mp["box_names"], mp["boxes"]):
        ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="none", ec=INK2, lw=0.7, zorder=3))
        if str(nm) in ("afe_top", "adc_top"):
            ax.text(b[0] + 14, b[3] - 16, short[str(nm)], fontsize=8.5, color=INK2, va="top")
        elif str(nm) == "eeg_digital_top":
            ax.text(b[0], b[1] - 14, short[str(nm)], fontsize=8.5, color=INK2, va="top")
        elif str(nm) == "eeg_bias":
            ax.text(b[0] - 14, (b[1] + b[3]) / 2, short[str(nm)], fontsize=8, color=INK2, va="center", ha="right")
    ax.add_patch(Rectangle((0, 0), dw, dh, fc="none", ec=LIGHT, lw=0.8, zorder=2))
    ax.annotate("input switches on the\nELP / ELN pads (afe_tgin):\nup to 70 µm from a tap", xy=(585, 1460), xytext=(520, 1760), fontsize=8, color=INK, ha="left", va="center",
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.7), zorder=6)
    ax.set_xlim(-20, dw + 20)
    ax.set_ylim(-20, dh + 20)
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(False)
    ax.set_xlabel("x (µm)")
    ax.set_ylabel("y (µm)")
    ax.set_title("Active-area boundaries by their distance to the nearest tap, as a share of the limit that applies there")
    ax.legend(handles=[Patch(color="#dbe1ea", label="up to half the limit"), Patch(color="#8b93c9", label="half the limit to the limit"), Patch(color=BAD, label="beyond the limit")],
              loc="upper left", ncol=3, fontsize=8, bbox_to_anchor=(0.0, -0.09))

    # (b) per block: the largest distance on the boundary against the limit
    ax = fig.add_subplot(gs[1])
    order = ["afe_top", "adc_top", "pad ring and chip level", "eeg_digital_top", "eeg_testmux", "eeg_bias", "chip_decap", "eeg_ref"]
    label = {"pad ring and chip level": "pad ring (foundry cells)", "eeg_digital_top": "digital macro", "eeg_testmux": "testmux", "chip_decap": "decoupling"}
    rows = []
    for blk in order:
        for typ in "np":
            e = td["active"].get(blk, {}).get(typ)
            if not e:
                continue
            worst = max(e["by_limit"].items(), key=lambda kv: kv[1]["max_um"] / limit_of(kv[0]))
            lim = limit_of(worst[0])
            rows.append((f"{label.get(blk, blk)}  {typ}+", worst[1]["max_um"], lim, sum(b["share_beyond"] * b["boundary_points"] for b in e["by_limit"].values()) / sum(b["boundary_points"] for b in e["by_limit"].values())))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, [r_[1] for r_ in rows], height=0.6, color=[BAD if r_[1] > r_[2] else NEW for r_ in rows], zorder=3)
    for yi, (_, v, lim, share) in zip(y, rows):
        ax.plot([lim, lim], [yi - 0.42, yi + 0.42], color=INK, lw=1.3, zorder=5)
        ax.text(max(v, lim) + 3, yi, f"{v:g} µm" + (f"  ({100 * share:.0f} % of the boundary beyond)" if v > lim else ""), va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, [r_[0] for r_ in rows])
    ax.set_xlim(0, 235)
    ax.set_xlabel("largest distance from the active area's boundary to its tap (µm)")
    ax.grid(axis="y", visible=False)
    ax.set_title("By block: largest distance against the limit")
    ax.legend(handles=[Line2D([], [], color=INK, lw=1.3, label="limit that applies (15 or 50 µm)"), Patch(color=NEW, label="within"), Patch(color=BAD, label="beyond")],
              loc="lower right", fontsize=8)

    # (c) the electrode pads' junctions and the wells' sheet estimate
    sub = gs[2].subgridspec(2, 1, height_ratios=[0.8, 1.2], hspace=0.12)
    ax = fig.add_subplot(sub[0])
    e = next(v for k, v in io["pads"].items() if k.startswith("ELP (1)"))
    npads = 2
    groups = [("p+ in an n-well (conducts when the pad is above the supply)", e["p_um2"]), ("n+ in the substrate (conducts when the pad is below ground)", e["n_um2"])]
    yy, lab, val, col = [], [], [], []
    for gi, (cap, core) in enumerate(groups):
        y0 = 3.0 - 2.6 * gi
        ax.text(0, y0 + 0.62, cap, fontsize=8, color=INK2, va="bottom")
        yy += [y0, y0 - 0.75]
        lab += ["the two pads' ESD diodes", "core: the input switches"]
        val += [ESD_PAD_UM2 * npads, core]
        col += [REF, NEW]
    ax.barh(yy, val, height=0.6, color=col, zorder=3)
    for yi, v in zip(yy, val):
        ax.text(v + 120, yi, f"{v:,.0f} µm²", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(yy, lab, fontsize=8)
    ax.set_xlim(0, max(val) * 1.3)
    ax.set_ylim(-1.0, 4.3)
    ax.set_xlabel("junction area on the net (µm²)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Junctions on one electrode input (ELP; ELN alike)")
    ax = fig.add_subplot(sub[1])
    wells = td["wells"]
    wl = []
    for w in wells:
        c = w["cell"] or ""
        nm = (f"input switches, PMOS well {sum(1 for t in wl if t[0].startswith('input')) + 1}" if c == "" else "AFE tail PMOS" if "ptail" in c else "ADC OTA1 load PMOS" if "pload" in c else "AFE input PMOS pair" if "ppair" in c
              else "digital macro, one cell row (within)" if "eeg_digital_top" in c else "foundry pad driver PMOS (within)")
        wl.append((nm, w["ma_for_one_diode_drop"], w["well_um2"], w["within_limit"]))
    wl.sort(key=lambda t: (t[3], t[1]))
    y = np.arange(len(wl))[::-1]
    ax.barh(y, [t[1] for t in wl], height=0.6, color=[REF if t[3] else NEW for t in wl], zorder=3)
    for yi, t in zip(y, wl):
        ax.text(t[1] + 0.4, yi, f"{t[1]:.1f} mA  (well {t[2] / 1000:.0f}k µm²)", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, [t[0] for t in wl], fontsize=8)
    ax.set_xlim(0, 40)
    ax.set_xlabel("evenly spread well current that lifts the worst point by 0.6 V (mA)")
    ax.grid(axis="y", visible=False)
    ax.set_title("n-wells as resistive sheets, first order\n(grey: wells within the limit, to compare)")
    fig.savefig(os.path.join(out, "gf180_fgs_07_tap_distance.png"))
    plt.close(fig)


def main():
    a = sys.argv[1:]
    ps, wg, bmap, dens, td = (json.load(open(p)) for p in a[:5])
    mp, io, out = np.load(a[5]), json.load(open(a[6])), a[7]
    os.makedirs(out, exist_ok=True)
    vizstyle.apply()
    fig06(ps, wg, bmap, dens, out)
    fig07(td, mp, io, out)
    print("wrote", out)


if __name__ == "__main__":
    main()
