#!/usr/bin/env python3
"""Figure of the audit's check of the wires between eeg_digital_top and the digital pads (pad_nets.py, pad_delay.py):
the edge time at the pad's input pins against the IO library's limit, and the delay to the pad with those edges.

usage: gf180/tools/venv310/bin/python -I figs_pad.py PAD_NETS.json PAD_DELAY.json OUTDIR
Writes OUTDIR/gf180_fgs_03_pad_inputs.png."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, INK, INK2, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CORNERS = [("ss", "ss, 125 °C, 2.97 V", "#312e81"), ("typical", "typical, 27 °C, 3.3 V", "#4f46e5"),
           ("ff", "ff, −40 °C, 3.63 V", "#a5b4fc")]            # one hue, slow to fast
REF, NEW = "#94a3b8", "#4f46e5"
LABEL = "Chip r15 (28 Nov 2026); the same wires in FGS"


def main():
    nets, dly, out = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
    os.makedirs(out, exist_ok=True)
    vizstyle.apply()
    fig, (a, b) = plt.subplots(1, 2, figsize=(14.5, 4.8), layout="constrained", gridspec_kw=dict(width_ratios=[1.9, 1]))
    fig.suptitle("Macro outputs to the pads: edges at the pad inputs are slower than the IO library allows; MISO still reaches "
                 "the pad inside the assumed 15 ns", x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel(LABEL, x=0.995, ha="right", fontsize=8, color=MUTED)
    names = ["MISO", "MISO_OE", "DRDY_N", "RAW_DATA", "RAW_CLK"]
    w = 0.25
    for i, n in enumerate(names):
        for j, (c, _, col) in enumerate(CORNERS):
            e = nets[n]["edges"]
            v = max(e[f"nominal_{c}"]["rise"]["t1090"], e[f"nominal_{c}"]["fall"]["t1090"])
            vw = max(e[f"worst_{c}"]["rise"]["t1090"], e[f"worst_{c}"]["fall"]["t1090"])
            x = i + (j - 1) * w
            a.bar(x, v, width=w * 0.9, color=col, zorder=3)
            a.plot([x], [vw], marker="_", ms=13, mew=1.6, color=INK, zorder=5, ls="none")
            a.text(x, v - 0.09 if not 1.02 < v < 1.45 else 0.9, f"{v:.2f}", ha="center", va="top", fontsize=8,   # clear of the limit line
                   color=INK if c == "ff" else "white", zorder=6)
            a.text(x, vw + 0.1, f"{vw:.2f}", ha="center", va="bottom", fontsize=8, color=INK2)
    a.axhline(1.0, color=BAD, lw=1.0, ls=(0, (4, 2)), zorder=4)
    a.text(0.995, 0.985, "dashed: IO library, max_transition 1.0 ns on A and OE", transform=a.transAxes, fontsize=8,
           color=BAD, va="top", ha="right")
    a.set_xticks(range(len(names)), [f"{n}\npin {nets[n]['pad_pin']}, wire {nets[n]['wire_half_perimeter_um']:.0f} µm"
                            for n in names])
    a.set_ylim(0, 6.6)
    a.set_ylabel("ns")
    a.set_title("Edge time at the pad's input pin, 10–90 % (the slower of rise and fall)")
    a.grid(axis="x", visible=False)
    a.legend(handles=[Patch(fc=col, label=lab) for _, lab, col in CORNERS] +
             [Line2D([], [], marker="_", ms=12, mew=1.6, color=INK, ls="none", label="neighbours switching the other way")],
             loc="upper left", bbox_to_anchor=(0.0, 0.95), fontsize=8.5)
    # delay to the pad, ss, 50 pF and 10 pF
    groups = [("ss, 50 pF", "ss_50pF"), ("ss, 10 pF", "ss_10pF"), ("typical, 50 pF", "typical_50pF"), ("ff, 50 pF", "ff_50pF")]
    w = 0.36
    for i, (_, key) in enumerate(groups):
        d = dly["data"]
        v0 = max(d[f"{key}_ideal_nominal"]["rise"], d[f"{key}_ideal_nominal"]["fall"])
        v1 = max(d[f"{key}_wire_nominal"]["rise"], d[f"{key}_wire_nominal"]["fall"])
        v2 = max(d[f"{key}_wire_worst"]["rise"], d[f"{key}_wire_worst"]["fall"])
        b.bar(i - w / 2, v0, width=w * 0.92, color=REF, zorder=3)
        b.bar(i + w / 2, v1, width=w * 0.92, color=NEW, zorder=3)
        b.plot([i + w / 2], [v2], marker="_", ms=16, mew=1.6, color=INK, zorder=5, ls="none")
        b.text(i - w / 2, v0 - 0.25, f"{v0:.1f}", ha="center", va="top", fontsize=8.5, color=INK, zorder=6)
        b.text(i + w / 2, v1 - 0.25, f"{v1:.1f}", ha="center", va="top", fontsize=8.5, color="white", zorder=6)
        b.text(i + w / 2, v2 + 0.25, f"{v2:.1f}", ha="center", va="bottom", fontsize=8, color=INK2)
    b.axhline(15.0, color=INK2, lw=1.0, ls=(0, (4, 2)), zorder=4)
    b.text(0.995, 15.0 / 17.5 + 0.012, "dashed: pad delay assumed in the digital specification, 15 ns", transform=b.transAxes,
           fontsize=8, color=INK2, va="bottom", ha="right")
    b.set_xticks(range(len(groups)), [g for g, _ in groups])
    b.set_ylim(0, 17.5)
    b.set_ylabel("ns")
    b.set_title("MISO: output buffer's input to PAD at 0.7 / 0.3 VDD (the slower edge)")
    b.grid(axis="x", visible=False)
    b.legend(handles=[Patch(fc=REF, label="ideal edge at the pad pin (0.08 ns)"), Patch(fc=NEW, label="clkbuf_2 and the chip wire"),
                      Line2D([], [], marker="_", ms=12, mew=1.6, color=INK, ls="none", label="neighbours switching the other way")],
             loc="upper right", bbox_to_anchor=(1.0, 0.80), fontsize=8.5)
    path = os.path.join(out, "gf180_fgs_03_pad_inputs.png")
    fig.savefig(path)
    plt.close(fig)
    print(path)


if __name__ == "__main__":
    main()
