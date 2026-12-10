#!/usr/bin/env python3
"""Figure of the audit's further checks of FGS (12/10 night): where FGS differs from r15 (the flat XOR of every
layer, xor_flat.py), the DC current density in the chip-level supply wiring and in the analog supply pads' bars
(supply_em.py), and the forward current of the AVDD pads' ESD diodes into DVDD (pad_diode.py).

usage: gf180/tools/venv310/bin/python -I figs_more.py XOR.json SUPPLY_EM.json PAD_DIODE.json OUTDIR
Writes OUTDIR/gf180_fgs_05_more_checks.png."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, INK, INK2, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

XLAYERS = [("36/0", "Metal2"), ("42/0", "Metal3"), ("46/0", "Metal4"), ("38/0", "Via2"), ("40/0", "Via3"), ("41/0", "Via4")]
WIRE = [("m2", "Metal2", "#312e81"), ("m3", "Metal3", "#4f46e5"), ("m4", "Metal4", "#818cf8"), ("m5", "Metal5", "#c7d2fe"),
        ("via", "via cut", "#94a3b8")]                                    # one hue bottom to top, the cuts neutral
TEMP = [("27", "27 °C", "#a5b4fc"), ("60", "60 °C", "#6366f1"), ("85", "85 °C", "#312e81")]   # one hue, light to dark
NEW, REF = "#4f46e5", "#94a3b8"


def worst(sup, key):
    """The largest share of the limit over the assumptions about the blocks' insides (the realistic pad model)."""
    out = 0.0
    for mode, d in sup.items():
        if "all" in mode or ("bars" not in mode and any("bars" in m for m in sup)):
            continue
        out = max(out, d["via"]["share_of_limit"] if key == "via" else d["worst"].get(key, {}).get("share_of_limit", 0.0))
    return 100 * out


def main():
    xor, em, dio, out = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4]
    os.makedirs(out, exist_ok=True)
    vizstyle.apply()
    scale = em["scale"]
    fig, axs = plt.subplots(1, 4, figsize=(17.5, 5.0), layout="constrained", gridspec_kw=dict(width_ratios=[1.0, 1.45, 1.25, 1.1]))
    fig.suptitle("FGS differs from r15 only in the pad cells' Metal2–4 and Via2–4; the supply wiring stays below the DC limits, "
                 "and the analog supply pads' bars remain the tightest point (80 %)", x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…) against r15 (816484ef…); currents at the recorded operating point (typical, analog 27.2 mA, digital 7.55 mA); "
                  "limits of the tech LEF (Metal1–4 0.67 mA/µm, Metal5 1.5 mA/µm, 0.18 mA per cut)", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) flat XOR by layer
    ax = axs[0]
    lay = xor["layers"]
    vals = [lay[k]["xor_um2"] for k, _ in XLAYERS]
    y = np.arange(len(XLAYERS))[::-1]
    ax.barh(y, vals, height=0.55, color=NEW, zorder=3)
    for yi, v in zip(y, vals):
        ax.text(v + max(vals) * 0.02, yi, f"{v:,.0f} µm²", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(y, [n for _, n in XLAYERS])
    ax.set_xlim(0, max(vals) * 1.42)
    ax.set_xlabel("XOR area, FGS against r15 (all inside the 72 pad cells)")
    ax.grid(axis="y", visible=False)
    zero = sum(1 for k, v in lay.items() if v["xor_um2"] == 0)
    ax.set_title("Flat XOR of all 52 layers")
    ax.text(0.98, 0.04, f"the other {zero} layers: 0\n(Metal5 and the pad opening included)\noutside the pad cells: 0 on every layer\n"
            f"texts: {xor['texts']['fgs']:,} in both, none differs", transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5, color=INK2, linespacing=1.5)

    # (b) supply wiring: worst cross-section per layer
    ax = axs[1]
    sups = ["AVDD", "AVSS", "DVDD", "DVSS"]
    w = 0.16
    for j, (key, name, col) in enumerate(WIRE):
        x = np.arange(len(sups)) + (j - 2) * (w + 0.012)
        v = np.array([worst(em["supplies"][s], key) for s in sups])
        ax.bar(x, v, width=w, color=col, zorder=3)
        m = np.array([s in ("AVDD", "AVSS") for s in sups])
        m &= v >= 10
        ax.scatter(x[m], v[m] * scale, s=26, facecolor="white", edgecolor=INK2, linewidth=1.0, zorder=5)
        for xi, vi in zip(x, v):
            if vi >= 3:
                ax.text(xi, vi + 1.5, f"{vi:.0f}", ha="center", va="bottom", fontsize=7.5, color=INK2, zorder=6,
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.4, alpha=0.85))
    ax.axhline(100, color=BAD, lw=1.1, ls=(0, (4, 2)), zorder=4)
    ax.text(3.48, 101.5, "DC limit", ha="right", va="bottom", fontsize=8.5, color=BAD)
    ax.set_xticks(np.arange(len(sups)), sups)
    ax.set_ylim(0, 112)
    ax.set_xlim(-0.55, 3.55)
    ax.set_ylabel("worst cross-section, % of the layer's DC limit")
    ax.grid(axis="x", visible=False)
    ax.set_title("Chip-level supply wiring, worst place per layer")
    hs = [Patch(color=c, label=n) for _, n, c in WIRE] + [Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=INK2, markersize=5.5,
                                                                 label=f"analog at ff, 85 °C (× {scale:.2f})")]
    ax.legend(handles=hs, loc="upper right", ncol=2, bbox_to_anchor=(1.0, 0.9), columnspacing=1.0, handlelength=1.2)

    # (c) the analog supply pads' bars
    ax = axs[2]
    lim = em["bar_limit_ma"]
    pads = [(s, p) for s in ("AVDD", "AVSS") for p in sorted(em["supplies"][s]["loaded, pads bars"]["bars_ma"])]
    for i, (s, p) in enumerate(pads):
        b = np.array([abs(c) for _, c in em["supplies"][s]["loaded, pads bars"]["bars_ma"][p]])
        xs = i + np.linspace(-0.24, 0.24, len(b))
        ax.scatter(xs, b * scale, s=20, facecolor="white", edgecolor=REF, linewidth=1.0, zorder=4)
        ax.scatter(xs, b, s=24, color=NEW, edgecolor="white", linewidth=0.6, zorder=5)
        ax.text(i, b.min() - 0.06, f"{b.max() / lim:.0%}\n({b.max() * scale / lim:.0%})", ha="center", va="top", fontsize=8, color=INK2, linespacing=1.3)
    ax.axhline(lim, color=BAD, lw=1.1, ls=(0, (4, 2)), zorder=3)
    ax.text(-0.5, lim + 0.03, f"limit of one 2.54 µm bar: {lim:.2f} mA", ha="left", va="bottom", fontsize=8.5, color=BAD)
    ax.set_xticks(range(len(pads)), [f"{s}\n{p}" for s, p in pads], fontsize=8)
    ax.set_ylim(0, lim * 1.3)
    ax.set_xlim(-0.55, len(pads) - 0.45)
    ax.set_ylabel("current of each Metal2 bar, mA")
    ax.grid(axis="x", visible=False)
    ax.set_title("Analog supply pads: each pad's eight bars (% of the limit)")
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=NEW, markersize=5.5, label="typical"),
                       Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=REF, markersize=5.5, label=f"ff, 85 °C (× {scale:.2f})")],
              loc="lower right", handletextpad=0.3)

    # (d) the AVDD pads' diodes into DVDD
    ax = axs[3]
    v = np.array(dio["v"])
    ax.axvspan(0.10, 0.15, color="#e0e7ff", zorder=1, lw=0)
    ax.text(0.16, 1.5e-2, "AVDD 3.40–3.45 V\non DVDD 3.30 V", ha="left", va="top", fontsize=8, color=INK2, linespacing=1.3)
    ax.axvline(0.48, color=MUTED, lw=0.9, ls=(0, (4, 2)), zorder=2)
    ax.text(0.47, 1.5e-4, "AVDD 3.45 V on\nDVDD 2.97 V (−10 %)", ha="right", va="top", fontsize=8, color=INK2, linespacing=1.3)
    for key, name, col in TEMP:
        i = np.array(dio["i_a"][key])
        m = v >= 0.02
        ax.plot(v[m], i[m], color=col, lw=2.0, zorder=4, label=name)
    ax.set_yscale("log")
    ax.set_ylim(1e-14, 3e-2)
    ax.set_xlim(0, 0.72)
    ax.set_xlabel("AVDD − DVDD, V")
    ax.set_ylabel("current from AVDD into DVDD, A (three pads)")
    ax.set_title("AVDD pads' ESD diodes to the DVDD well")
    ax.legend(loc="lower right", handlelength=1.4)
    path = os.path.join(out, "gf180_fgs_05_more_checks.png")
    fig.savefig(path)
    print(path)


if __name__ == "__main__":
    main()
