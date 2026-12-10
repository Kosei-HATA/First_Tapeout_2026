#!/usr/bin/env python3
"""Figure of the audit's electrical check of the replaced bond pad (pad_rc.py): where the pad current runs layer by
layer in the PDK's bond pad and in FGS's, the worst cross-sections against the tech LEF's DC limits at the pad cell's
own limit current, and the resistance the replacement adds.

usage: gf180/tools/venv310/bin/python -I figs_padrc.py PAD_RC.json OUTDIR
Writes OUTDIR/gf180_fgs_04_pad_current.png."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, INK, INK2, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

LAYERS = [("m2", "Metal2", "#312e81"), ("m3", "Metal3", "#4f46e5"), ("m4", "Metal4", "#818cf8"), ("m5", "Metal5", "#c7d2fe")]  # one hue, bottom to top
REF, NEW = "#94a3b8", "#4f46e5"
I_PAD = 13.6          # mA: the pad cell's limit (its 8 Metal2 bars at 0.67 mA/um)
BP_TOP = 65.325
LABEL = "Analog pad cell (asig_5p0), typical sheet and via resistances; 1 unit of current from a 30 × 30 µm bond footprint to the core edge"


def main():
    d, out = json.load(open(sys.argv[1])), sys.argv[2]
    os.makedirs(out, exist_ok=True)
    vizstyle.apply()
    cell = d["cells"]["asig_5p0"]
    fig, axs = plt.subplots(1, 4, figsize=(16.5, 4.9), layout="constrained", gridspec_kw=dict(width_ratios=[1, 1, 1.55, 1.05]))
    fig.suptitle("FGS bond pad: its 1.0 µm lines carry 1.5× the current density of the PDK's 1.7 µm lines, still half the limit; "
                 "the cell's 8 Metal2 bars stay the bottleneck; +3 mΩ per pad", x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel(LABEL, x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) share of the current per layer along the way out of the bond pad
    for ax, tag, name in ((axs[0], "r15", "PDK bond pad (r15)"), (axs[1], "fgs", "FGS bond pad")):
        p = cell[tag]["sections"]["profile"]
        y = np.array(p["y_um"])
        m = (y > 47.6) & (y < 76)
        v = np.array([np.clip(np.array(p[k])[m], 0, None) for k, _, _ in LAYERS])
        v = 100 * v / v.sum(axis=0)
        ax.stackplot(y[m], v, colors=[c for _, _, c in LAYERS], edgecolor="white", linewidth=0.8, zorder=3)
        ax.axvline(BP_TOP, color=INK2, lw=1.0, ls=(0, (4, 2)), zorder=5)
        ax.set_xlim(47.6, 76)
        ax.set_ylim(0, 100)
        ax.set_xlabel("y in the pad cell (µm); the core is to the right")
        ax.set_title(name)
        ax.grid(visible=False)
        i = int(np.argmin(np.abs(y[m] - 48.6)))            # labels at the left edge: the shares just past the footprint
        acc = 0.0
        for (k, lab, col), val in zip(LAYERS, v[:, i]):
            ax.text(48.3, acc + val / 2, f"{lab} {val:.0f} %", ha="left", va="center", fontsize=8.5,
                    color="white" if k in ("m2", "m3") else INK, zorder=6)
            acc += val
        ax.text(BP_TOP + 0.4, 6, "end of the bond pad:\nonly Metal2 goes on", fontsize=8, color="white", va="bottom", zorder=6)
    axs[0].set_ylabel("% of the pad current, by layer")
    # (b) worst cross-sections at the pad cell's limit current
    a = axs[2]
    rows = [("Metal2\nlines", "bondpad", "m2"), ("Metal3\nlines", "bondpad", "m3"), ("Metal4\nlines", "bondpad", "m4"),
            ("Metal5\nplate", "bondpad", "m5"), ("Via2\ncuts", "via", "m2-m3"), ("Via3\ncuts", "via", "m3-m4"), ("Via4\ncuts", "via", "m4-m5"),
            ("the cell's\n8 Metal2 bars\n(after the pad)", "bars", "m2")]
    w = 0.38
    for i, (lab, zone, k) in enumerate(rows):
        vals = []
        for tag in ("r15", "fgs"):
            s = cell[tag]["sections"]
            if zone == "via":
                vals.append(100 * s["vias"][k]["max_a_per_cut_per_a"] * I_PAD / d["via_limit"])
            elif zone == "bars":                            # the bars' own shares (through y = 250 um)
                vals.append(100 * max(sh / wd for sh, wd in zip(s["bars"]["share"], s["bars"]["widths_um"])) * I_PAD / d["limits_ma_per_um"][k])
            else:
                vals.append(100 * s["worst"][zone][k]["a_per_um_per_a"] * I_PAD / d["limits_ma_per_um"][k])
        a.bar(i - w / 2, vals[0], width=w * 0.92, color=REF, zorder=3)
        a.bar(i + w / 2, vals[1], width=w * 0.92, color=NEW, zorder=3)
        for x, v in ((i - w / 2, vals[0]), (i + w / 2, vals[1])):
            a.text(x, v + 1.5, f"{v:.0f}", ha="center", va="bottom", fontsize=8.5, color=INK)
    a.axhline(100, color=BAD, lw=1.0, ls=(0, (4, 2)), zorder=4)
    a.text(0.01, 100 / 118 - 0.02, "dashed: tech LEF DC limit\n(Metal1–4 0.67 mA/µm, Metal5 1.5 mA/µm, vias 0.18 mA per cut)", transform=a.transAxes,
           fontsize=8, color=BAD, va="top", ha="left")
    a.set_xticks(range(len(rows)), [r[0] for r in rows], fontsize=8)
    a.set_ylim(0, 118)
    a.set_ylabel("% of the limit")
    a.set_title(f"Worst cross-section inside the bond pad at {I_PAD} mA per pad (the cell's own limit)")
    a.grid(axis="x", visible=False)
    a.legend(handles=[Patch(fc=REF, label="PDK bond pad (r15)"), Patch(fc=NEW, label="FGS bond pad")], loc="upper left",
             bbox_to_anchor=(0.0, 0.72), fontsize=8.5)
    # (c) resistance added by the replacement
    b = axs[3]
    items = [("asig_5p0\nto the core edge", "asig_5p0", "edge"), ("asig_5p0\nto the ESD devices", "asig_5p0", "dev"),
             ("bi_24t\nto the drivers", "bi_24t", "dev"), ("dvdd\nto the core edge", "dvdd", "edge"), ("dvss\nto the core edge", "dvss", "edge")]
    for i, (lab, c, far) in enumerate(items):
        typ = 1e3 * (d["cells"][c]["fgs"][f"r_{far}_foot_typ_ohm"] - d["cells"][c]["r15"][f"r_{far}_foot_typ_ohm"])
        high = 1e3 * (d["cells"][c]["fgs"][f"r_{far}_foot_high_ohm"] - d["cells"][c]["r15"][f"r_{far}_foot_high_ohm"])
        base = 1e3 * d["cells"][c]["r15"][f"r_{far}_foot_typ_ohm"]
        b.barh(i, typ, height=0.55, color=NEW, zorder=3)
        b.plot([high], [i], marker="|", ms=13, mew=1.6, color=INK, zorder=5, ls="none")
        b.text(high + 0.25, i, f"+{typ:.1f} mΩ on {base:.0f} mΩ", va="center", fontsize=8.5, color=INK)
    b.set_yticks(range(len(items)), [x[0] for x in items], fontsize=8)
    b.invert_yaxis()
    b.set_xlim(0, 13)
    b.set_xlabel("mΩ added (FGS − PDK); bar: typical, tick: high corner")
    b.set_title("Resistance from the bond added per pad")
    b.grid(axis="y", visible=False)
    path = os.path.join(out, "gf180_fgs_04_pad_current.png")
    fig.savefig(path)
    print("wrote", path)


if __name__ == "__main__":
    main()
