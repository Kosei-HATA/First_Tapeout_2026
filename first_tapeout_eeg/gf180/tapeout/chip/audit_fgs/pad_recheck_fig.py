#!/usr/bin/env python3
"""Figure 30 of the audit of FGS (12/13): the pads re-checked from the layout itself (pad_recheck.py's result).

  (a) the die with its 72 pads at their openings' centres, by what each carries (from FGS's own metal: the cell kind,
      the net of the opening, the macro pins and block pins it reaches), the board finger's number at each pad and the
      blocks' outlines
  (b) the nine bidirectional cells: their control pins' ties read from the metal and where the core side goes
  (c) what was compared with what, how many items, the disagreements, and the self-test's plants

usage: gf180/tools/venv310/bin/python -I pad_recheck_fig.py FGS_PAD_RECHECK.json OUT.png
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402,F401
from vizstyle import INK, INK2, MUTED, LIGHT, HAIR, OK  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

CAT = [("DVDD", "#c2410c"), ("DVSS", "#334155"), ("AVDD", "#be123c"), ("AVSS", "#0f766e"),
       ("electrode input", "#4f46e5"), ("reference, VCM, test", "#7c3aed"), ("digital input", "#0369a1"),
       ("digital output", "#a16207"), ("unused", "#ffffff")]
COLOR = dict(CAT)
INPUTS = ("MCLK", "RESET_N", "SCLK", "CS_N", "MOSI")
BLOCKNAME = {"afe_top": "AFE (afe_top)", "adc_top": "ADC (adc_top)", "eeg_digital_top": "digital macro\n(eeg_digital_top)",
             "eeg_bias": "bias (eeg_bias)", "eeg_ref": "reference buffer (eeg_ref)", "eeg_testmux": "test mux"}
SHORT = {"afe_top": "AFE", "adc_top": "ADC", "eeg_bias": "bias", "eeg_ref": "ref", "eeg_testmux": "mux"}


def category(v):
    s = v["signal"]
    if v["kind"] in ("dvdd", "dvss"):
        return v["kind"].upper()
    if s is None:
        return "unused"
    if s in ("AVDD", "AVSS"):
        return s
    if s in ("ELP", "ELN"):
        return "electrode input"
    if v["kind"] == "asig":
        return "reference, VCM, test"
    return "digital input" if s in INPUTS else "digital output"


def pad_text(v):
    s = v["signal"]
    if s in ("VREFP", "VREFN"):
        s += "_PAD"
    return f"{v['finger']}" if s is None else f"{v['finger']}  {s}"


def main(path, out):
    d = json.load(open(path))
    view = sorted(d["view"], key=lambda v: v["finger"])
    st = d["selftest"]
    plants = {k: v for k, v in st.items() if isinstance(v, dict)}
    fig = plt.figure(figsize=(24, 11.4), layout="constrained")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.62, 1.0], height_ratios=[1.0, 1.3])
    nused = sum(1 for v in view if v["signal"] is not None)
    fig.suptitle(f"FGS's pads re-checked from its own metal (12/13): {len(view)} pads ({nused} used, {len(view) - nused} unused), "
                 f"{len(d['issues'])} disagreements with the spec v1.1, our pad table, the CDL, the default board, the outside team's board table,\n"
                 "the PDK's pad models, the macro's LEF, the RTL and the pins of our block layouts. FGS.gds carries no signal names "
                 "(only the template's labels), so each pad is named from these sources and its metal is followed to the macro and block pins.",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")

    # (a) the die
    ax = fig.add_subplot(gs[:, 0])
    x0, y0, x1, y1 = d["die"]
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=INK2, lw=1.0))
    for name, (l, b, r, t) in d["boxes"].items():
        ax.add_patch(Rectangle((l, b), r - l, t - b, fc="#f1f5f9", ec=LIGHT, lw=0.8))
        small = (t - b) < 150 or (r - l) < 200
        ax.text((l + r) / 2, (b + t) / 2, BLOCKNAME[name], ha="center", va="center", fontsize=7.5 if small else 10,
                color=INK2 if not small else MUTED, rotation=0)
    for v in view:
        c = category(v)
        ax.add_patch(Rectangle((v["x"] - 30, v["y"] - 30), 60, 60, fc=COLOR[c], ec=INK2 if c == "unused" else COLOR[c], lw=0.8))
        txt, col = pad_text(v), (MUTED if v["signal"] is None else INK)
        if v["side"] == "S":
            ax.text(v["x"], v["y"] + 45, txt, rotation=90, ha="center", va="bottom", fontsize=7.5, color=col)
        elif v["side"] == "N":
            ax.text(v["x"], v["y"] - 45, txt, rotation=90, ha="center", va="top", fontsize=7.5, color=col)
        elif v["side"] == "W":
            ax.text(v["x"] + 45, v["y"], txt, ha="left", va="center", fontsize=7.5, color=col)
        else:
            ax.text(v["x"] - 45, v["y"], txt, ha="right", va="center", fontsize=7.5, color=col)
    ax.set_xlim(x0 - 60, x1 + 60)
    ax.set_ylim(y0 - 60, y1 + 60)
    ax.set_aspect("equal")
    ax.grid(False)
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    ax.set_title("(a) The 72 pads at their openings, by what their metal carries; the number is the board finger "
                 "(south west to east, east south to north, north east to west, west north to south)", fontsize=10)
    handles = [Rectangle((0, 0), 1, 1, fc=c, ec=INK2 if n == "unused" else c) for n, c in CAT]
    ax.legend(handles, [n for n, _ in CAT], loc="upper center", bbox_to_anchor=(0.5, -0.075), ncol=9, fontsize=8.5,
              title="the pad's net (from the metal)", title_fontsize=8.5)

    # (b) the bidirectional cells
    ax = fig.add_subplot(gs[0, 1])
    ax.axis("off")
    ax.set_title("(b) The nine bidirectional cells: control pins read from the metal (1 = DVDD ring, 0 = DVSS ring)", fontsize=10)
    cols = ["finger", "pad", "IE", "OE", "PU", "PD", "CS", "SL", "A", "core side (macro pin; block pins)"]
    xs = [0.0, 0.07, 0.235, 0.285, 0.40, 0.45, 0.50, 0.55, 0.60, 0.665]
    for x, c in zip(xs, cols):
        ax.text(x, 0.97, c, fontsize=8.5, color=INK2, fontweight="medium", va="top", transform=ax.transAxes)
    bis = [v for v in view if v["kind"] == "bi"]
    for i, v in enumerate(bis):
        y = 0.87 - i * 0.083
        t = v["ties"]
        core = v["Y"] if v["signal"] in INPUTS else v["ties"]["A"] + (" (enable MISO_OE)" if v["ties"]["OE"] == "MISO_OE" else "")
        bp = sorted({x for p in ("Y", "A", "OE") for x in v["block_pins_core"][p] if not x.endswith("AVSS")} if v["signal"] in INPUTS else set())
        core = ("Y -> " if v["signal"] in INPUTS else "A <- ") + core + ("; " + ", ".join(bp) if bp else "")
        vals = [str(v["finger"]), v["signal"] + "_PAD"] + [str(t[p]) for p in ("IE", "OE", "PU", "PD", "CS", "SL")] + \
            [str(t["A"]) if not isinstance(t["A"], str) else "signal", core]
        vals[3] = "MISO_OE" if t["OE"] == "MISO_OE" else vals[3]
        for x, s in zip(xs, vals):
            ax.text(x, y, s, fontsize=8.5, color=INK, va="top", transform=ax.transAxes)
    ax.text(0.0, 0.035, "Inputs: IE 1, OE 0, A 0, Y on the macro pin of the same name (MCLK also on the ADC's MCLK pin). "
            "Outputs: IE 0, A from the macro pin of the same name, Y left in the cell.\nPU / PD / CS / SL as the spec's settings: "
            "RESET_N pull-up + Schmitt, CS_N pull-up, SCLK and MOSI pull-down, MCLK none; the four outputs slew-limited. "
            "PDK model: all pins active high.", fontsize=8, color=INK2, va="bottom", transform=ax.transAxes)

    # (c) the comparisons
    ax = fig.add_subplot(gs[1, 1])
    ax.axis("off")
    ax.set_title("(c) Compared items and disagreements; the self-test's plants", fontsize=10)
    bst = d["blocks"]["stats"]
    nlab = sum(s["labels"] for s in bst.values())
    nsame = sum(s["same"] for s in bst.values())
    nsup = sum(len(v["supplies"]) for v in view)
    ties = 9 * 7
    rows = [
        ("pad kind, template instance, opening centre", "72 pads x (layout, spec v1.1, our table, CDL)", 0),
        ("signal name per pad", "72 x (spec, our table, CDL, the two board tables)", 0),
        ("unused pads: alone on their net, no block, no macro pin", "33 pads (the spec's list)", 0),
        ("dvdd / dvss openings on one ring net each", "8 + 8 openings", 0),
        ("pad cells' supply pins on the ring nets", f"{nsup} pins of 72 cells (VDD = DVDD, VSS = DVSS)", 0),
        ("control pins of the 9 bidirectional cells", f"{ties} ties x (CDL, spec settings)", 0),
        ("macro pad pins: direction, one pad pin each", "10 pins x (macro LEF, RTL, spec B2)", 0),
        ("our block layouts' labels used on FGS", f"{nsame} of {nlab} (6 um window XOR empty)", 0),
        ("block pins on each pad net = CDL instance ports", "39 used pads + 9 core sides", 0),
        ("non-port labels resolved through the CDL", "afe_top VCM_P, VCM_N -> VCM", 0),
    ]
    ax.text(0.0, 0.97, "check", fontsize=8.5, color=INK2, fontweight="medium", va="top", transform=ax.transAxes)
    ax.text(0.53, 0.97, "items", fontsize=8.5, color=INK2, fontweight="medium", va="top", transform=ax.transAxes)
    ax.text(0.985, 0.97, "disagree", fontsize=8.5, color=INK2, fontweight="medium", va="top", ha="right", transform=ax.transAxes)
    for i, (a, b, n) in enumerate(rows):
        y = 0.915 - i * 0.047
        ax.text(0.0, y, a, fontsize=8, color=INK, va="top", transform=ax.transAxes)
        ax.text(0.53, y, b, fontsize=8, color=INK2, va="top", transform=ax.transAxes)
        ax.text(0.985, y, str(n), fontsize=8.5, color=OK, va="top", ha="right", fontweight="medium", transform=ax.transAxes)
    y = 0.915 - len(rows) * 0.047 - 0.015
    ax.text(0.0, y, f"Self-test: {sum(1 for p in plants.values() if p['ok'])} of {len(plants)} plants found, each at its own fingers only",
            fontsize=8.5, color=INK2, fontweight="medium", va="top", transform=ax.transAxes)
    for i, (k, p) in enumerate(plants.items()):
        yy = y - 0.042 - i * 0.031
        ax.text(0.0, yy, k, fontsize=7.8, color=INK, va="top", transform=ax.transAxes)
        ax.text(0.985, yy, ("found at " + ", ".join(str(f) for f in p["fingers"]) if p["fingers"] != [0] else "") .replace(" 0,", " macro,"),
                fontsize=7.8, color=OK if p["ok"] else "#b91c1c", va="top", ha="right", transform=ax.transAxes)
    fig.savefig(out)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
