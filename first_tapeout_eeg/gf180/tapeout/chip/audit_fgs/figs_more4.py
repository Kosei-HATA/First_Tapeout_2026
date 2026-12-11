#!/usr/bin/env python3
"""Figures of the audit's fifth round of checks of FGS (12/11).

  10  precheck 1.8.3 on FGS against the 1.8.2 run (precheck_cmp.py) and the metal slot rule that the new Magic
      deck carries, in three readings (new_rules_183.py, slot_nets.py)
  11  the bond wires on the default board: supply pad currents with one wire open (bond_n1.py), the coupling
      of every wire into the reference and electrode loops (wire_couple.py), and the nets of the wells and
      substrate taps in metal alone (soft_connect.py)

usage: gf180/tools/venv310/bin/python -I figs_more4.py PRECHECK_CMP.json NEW_RULES.json BOND_N1.json
                                                       WIRE_COUPLE.json SOFT_CONNECT.json OUTDIR
Writes OUTDIR/gf180_fgs_10_precheck183_slot.png and OUTDIR/gf180_fgs_11_wires_metal_nets.png."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import BAD, INK, INK2, LIGHT, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

NEW, REF, ALT, AMB, PNK = "#4f46e5", "#94a3b8", "#0f766e", "#b45309", "#be185d"
DIE = (3932.0, 2531.0)
DIGITAL = ("MCLK", "RESET_N", "SCLK", "CS_N", "MOSI", "MISO", "DRDY_N", "RAW_DATA", "RAW_CLK")


def bare(ax, keep=("bottom",)):
    for k, sp in ax.spines.items():
        sp.set_visible(k in keep)


def fig10(cmp_, rules, out):
    fig = plt.figure(figsize=(19.0, 6.9), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 0.95, 1.35])
    new, old = cmp_["new"], cmp_["old"]
    mag = new["magic"]["total"]
    fig.suptitle(f"precheck 1.8.3 passes FGS; its Magic deck now carries a slot rule with no exemptions and reports {mag:,} places, "
                 "all of them wide metal that the KLayout deck (0 violations) and the rulebook's exemptions treat differently",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…); precheck 1.8.2 run of 12/10 and 1.8.3 run of 12/11, both --slot 1x0p5 --cob; "
                  "slot rule MSLOT.1: metal wider than 30 um needs slots; measured on the GDS by new_rules_183.py", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) the two precheck runs
    ax = fig.add_subplot(gs[0])
    ax.set_axis_off()
    rows = [("check", "1.8.2 (12/10)", "1.8.3 (12/11)")]
    for key, label in (("klayout__density_error__count", "density"), ("klayout__zero_area_polygons__count", "zero-area polygons"),
                       ("klayout__antenna_error__count", "antenna"), ("klayout__drc_error__count", "KLayout DRC"), ("magic__drc_error__count", "Magic DRC")):
        rows.append((label, f"{old['metrics'].get(key, '-'):,}" if isinstance(old["metrics"].get(key), int) else str(old["metrics"].get(key, "-")),
                     f"{new['metrics'].get(key, '-'):,}" if isinstance(new["metrics"].get(key), int) else str(new["metrics"].get(key, "-"))))
    rows.append(("steps run", str(len(old["steps"])), str(len(new["steps"]))))
    rows.append(("flow result", old["result"], new["result"]))
    rows.append(("warnings in the flow log", str(len(old["warnings"])), str(len(new["warnings"]))))
    rows.append(("PDK (open_pdks)", old["versions"].get("pdk", "")[:8], new["versions"].get("pdk", "")[:8]))
    rows.append(("KLayout", old["versions"].get("klayout", ""), new["versions"].get("klayout", "")))
    rows.append(("Magic", old["versions"].get("magic", ""), new["versions"].get("magic", "")))
    y0, dy = 0.93, 0.066
    for i, (a, b, c) in enumerate(rows):
        y = y0 - i * dy
        w = "medium" if i == 0 else "normal"
        col = MUTED if i == 0 else INK
        ax.text(0.02, y, a, transform=ax.transAxes, fontsize=10, color=col, fontweight=w, va="center")
        ax.text(0.60, y, b, transform=ax.transAxes, fontsize=10, color=col, fontweight=w, va="center", ha="right")
        hot = i > 0 and b != c and a in ("Magic DRC",)
        ax.text(0.97, y, c, transform=ax.transAxes, fontsize=10, color=NEW if hot else col, fontweight="bold" if hot else w, va="center", ha="right")
        ax.plot([0.02, 0.97], [y - dy / 2, y - dy / 2], transform=ax.transAxes, color="#e2e8f0", lw=0.6)
    yb = y0 - len(rows) * dy - 0.02
    lines = ["Magic DRC by rule in 1.8.3:"] + [f"   {n:>4,}   {r}" for r, n in new["magic"]["by_rule"][:8]]
    ax.text(0.02, yb, "\n".join(lines), transform=ax.transAxes, fontsize=8.6, color=INK2, va="top", linespacing=1.45)
    ax.set_title("The two precheck runs on FGS\n(the flow does not stop on Magic DRC; every other count is 0)")

    # (b) the three readings per level
    ax = fig.add_subplot(gs[1])
    levels = ["Metal1", "Metal2", "Metal3", "Metal4", "Metal5"]
    kinds = [("under a pad opening", REF), ("over or under a MIM capacitor", "#a5b4fc"), ("other", NEW)]
    width = 0.26
    for j, (reading, label) in enumerate((("magic", "Magic's rule\n(no exemption)"), ("manual", "rulebook\n(its exemptions)"), ("deck", "KLayout deck"))):
        for i, n in enumerate(levels):
            row = rules["layers"][n]
            x = i + (j - 1) * width
            if reading == "deck":
                tot = row["deck_places"]
                ax.bar(x, tot, width * 0.9, color=ALT, zorder=3)
            else:
                by = row[f"{reading}_by_kind"]
                bot = 0
                for k, c in kinds:
                    v = by.get(k, 0)
                    ax.bar(x, v, width * 0.9, bottom=bot, color=c, zorder=3, edgecolor="white", linewidth=0.5)
                    bot += v
                tot = bot
            ax.text(x, tot + 3, f"{tot}", ha="center", fontsize=8.5, color=INK2)
    ax.set_xticks(range(len(levels)), levels)
    ax.set_ylabel("places where a 30 x 30 um square fits")
    ax.set_ylim(0, 200)
    ax.grid(axis="x", visible=False)
    bare(ax)
    ax.legend(handles=[Patch(color=c, label=k) for k, c in kinds] + [Patch(color=ALT, label="KLayout deck's reading (all 0)")],
              loc="upper left", fontsize=8.5, title="per level, left to right: Magic's rule, the rulebook, the KLayout deck", title_fontsize=8.5, alignment="left")
    ax.set_title("Wide metal by reading of the slot rule\n(the deck also takes out metal broken up by via rows)")

    # (c) where they are
    ax = fig.add_subplot(gs[2])
    ax.add_patch(Rectangle((0, 0), *DIE, fill=False, ec="#cbd5e1", lw=1.0))
    col = {"Metal3": ALT, "Metal4": AMB, "Metal5": NEW}
    for n in ("Metal5", "Metal4", "Metal3"):
        for x in rules["layers"][n].get("manual_list", []):
            b = x["bbox_um"]
            other = x["kind"] == "other"
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc=col[n] if other else "#c7d2fe", ec=col[n] if other else "#a5b4fc",
                                   alpha=0.85 if other else 0.55, lw=0.6, zorder=4 if other else 2))
    for p in cmp_.get("pads_um", []):
        ax.add_patch(Rectangle((p[0] - 34, p[1] - 32.7), 68, 65.3, fc=REF, ec="none", alpha=0.9, zorder=3))
    notes = {}
    for r in rules.get("manual_by_net", []):
        if r["kind"] == "other":
            notes.setdefault(r["net"], []).append(f"{r['layer']} x{r['places']}")
    txt = ["wide metal outside pads and capacitors (rulebook's reading), by net:"]
    name = {"no pad (cell afe_top)": "input plates and shields between the switches and the AFE (internal nets)"}
    for net, v in notes.items():
        txt.append(f"   {name.get(net, net)}: {', '.join(v)}")
    ax.text(0.0, -0.13, "\n".join(txt), transform=ax.transAxes, fontsize=8.5, color=INK2, va="top", linespacing=1.4)
    ax.set_xlim(-60, DIE[0] + 60)
    ax.set_ylim(-60, DIE[1] + 60)
    ax.set_aspect("equal")
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    ax.grid(visible=False)
    ax.legend(handles=[Patch(color=REF, label="Metal5 under the 72 bond openings (PDK pad, exempt in the rulebook)"),
                       Patch(color="#c7d2fe", label="Metal5 plates over MIM capacitors"),
                       Patch(color=NEW, label="Metal5, other"), Patch(color=AMB, label="Metal4, other"), Patch(color=ALT, label="Metal3, other")],
              loc="upper center", bbox_to_anchor=(0.5, 1.0), ncols=2, fontsize=8.2)
    ax.set_title("Where the wide metal is\n(the 146 Metal4 bottom plates of the capacitors, exempt in the rulebook, are not drawn)")
    path = os.path.join(out, "gf180_fgs_10_precheck183_slot.png")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def klass(sig):
    if sig.startswith("DVDD"):
        return "DVDD"
    if sig.startswith("DVSS"):
        return "DVSS"
    if sig in DIGITAL:
        return "digital signal"
    if sig == "unused":
        return "unused"
    return "analog"


def fig11(n1, wc, sc, out):
    fig = plt.figure(figsize=(19.0, 6.9), layout="constrained")
    gs = fig.add_gridspec(2, 3, width_ratios=[1.05, 1.25, 0.95])
    worst = max(v["max_pad_share_of_limit"] for s in n1["analog"].values() for v in s["one_open"].values())
    fig.suptitle(f"With one analog supply wire open the remaining pads carry up to {worst * 100:.0f} % of the pad limit; the reference wires sit beside a digital "
                 "supply pair; in metal alone no well joins two nets and every supply is one net",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…) on the organizers' default board (wire geometry of wire_geom.py); DC currents of supply_em.py, typical; "
                  "wires taken as straight 25 um conductors, die top 0.3 mm above the board (assumed)", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) one bond open
    lim = n1["pad_limit_ma"]
    for r, s in enumerate(("AVDD", "AVSS")):
        ax = fig.add_subplot(gs[r, 0])
        d = n1["analog"][s]
        pads = d["pads"]
        cases = [("all bonded", d["all_bonded"]["pad_ma"])] + [(f"{p}\nopen", d["one_open"][p]["pad_ma"]) for p in pads]
        cols = [REF, NEW, ALT]
        w = 0.25
        for i, (lab, cur) in enumerate(cases):
            for j, p in enumerate(pads):
                if p in cur:
                    v = cur[p]
                    ax.bar(i + (j - 1) * w, v, w * 0.9, color=cols[j], zorder=3)
                    ax.text(i + (j - 1) * w, v + 0.3, f"{v:.1f}", ha="center", fontsize=8, color=BAD if v > lim else INK2, fontweight="bold" if v > lim else "normal")
                else:
                    ax.text(i + (j - 1) * w, 0.4, "open", ha="center", fontsize=8, color=MUTED, rotation=90, va="bottom")
        ax.axhline(lim, color=BAD, lw=1.0, ls=(0, (4, 3)), zorder=2)
        ax.text(3.52, lim + 0.25, f"pad cell limit {lim:.1f} mA", ha="left", va="bottom", fontsize=8, color=BAD)
        ax.axhline(lim / n1["scale_ff85"], color=AMB, lw=0.8, ls=(0, (2, 3)), zorder=2)
        ax.text(3.52, lim / n1["scale_ff85"] - 0.2, f"limit / {n1['scale_ff85']:.2f}\n(ff, 85 C draws\n{n1['scale_ff85']:.2f} x typical)", ha="left", va="top", fontsize=7.6, color=AMB)
        ax.set_xticks(range(len(cases)), [c[0] for c in cases], fontsize=8.5)
        ax.set_ylim(0, 21)
        ax.set_xlim(-0.5, 4.45)
        ax.set_ylabel(f"{s} pad current (mA)")
        ax.grid(axis="x", visible=False)
        bare(ax)
        if r == 0:
            ax.set_title("Supply pad currents with one bond wire open\n(three pads each for AVDD and AVSS; total 27.2 mA)")
        ax.legend(handles=[Patch(color=cols[j], label=p) for j, p in enumerate(pads)], loc="upper left", ncols=3, fontsize=8, handlelength=1.2, columnspacing=1.0)

    # (b) coupling of every wire into two loops
    ccol = {"DVDD": BAD, "DVSS": INK, "digital signal": AMB, "analog": ALT, "unused": "#cbd5e1"}
    sig = {int(f): w["signal"] for f, w in wc["wires"].items()}
    for r, (loop, title) in enumerate((("reference", "reference loop (VREFP wire against VREFN wire)"),
                                       ("electrodes, differential", "electrode loop (ELP wires against ELN wires)"))):
        ax = fig.add_subplot(gs[r, 1])
        per = {int(f): v for f, v in wc["loops"][loop]["uv_per_ma_per_ns_by_wire"].items()}
        fs = sorted(per)
        ax.vlines(fs, 0.05, [max(abs(per[f]), 0.05) for f in fs], color=[ccol[klass(sig[f])] for f in fs], lw=1.6, zorder=3)
        ax.scatter(fs, [max(abs(per[f]), 0.05) for f in fs], s=14, color=[ccol[klass(sig[f])] for f in fs], zorder=4)
        for f in wc["loops"][loop]["wires"]:
            ax.axvspan(int(f) - 0.5, int(f) + 0.5, color="#e0e7ff", zorder=1)
        big = wc["loops"][loop]["largest"][:6]
        ax.text(0.015, 0.80 if r == 0 else 0.955, "largest:  " + ",  ".join(f"{d['finger']} {d['signal'].replace(' (ring)', '')} {abs(d['m_ph']):.0f} pH" for d in big[:3]) + "\n               " +
                ",  ".join(f"{d['finger']} {d['signal'].replace(' (ring)', '')} {abs(d['m_ph']):.0f} pH" for d in big[3:]), transform=ax.transAxes, fontsize=8, color=INK2, va="top",
                bbox=dict(fc="white", ec="none", pad=1.5), zorder=6)
        ax.set_yscale("log")
        ax.set_ylim(0.05, 20000)
        ax.set_xlim(0, 73)
        for x0, lab in ((12.5, "south"), (30.5, "east"), (48.5, "north"), (66.5, "west")):
            ax.text(x0, 0.075, lab, ha="center", fontsize=8, color=MUTED, bbox=dict(fc="white", ec="none", pad=1.0), zorder=6)
        for x0 in (24.5, 36.5, 60.5):
            ax.axvline(x0, color="#e2e8f0", lw=0.8, zorder=1)
        ax.set_ylabel("|M| into the loop (pH = uV per mA/ns)")
        ax.grid(axis="x", visible=False)
        if r == 1:
            ax.set_xlabel("bond finger of the aggressor wire (the loop's own wires shaded)")
        ax.set_title(("Voltage induced in a loop by a current change in each wire\n" if r == 0 else "") + title, fontsize=10.5 if r == 0 else 9.5)
        if r == 0:
            ax.legend(handles=[Line2D([], [], color=c, marker="o", ms=4, lw=1.6, label=k) for k, c in ccol.items()], loc="upper left", ncols=5, fontsize=7.8,
                      handlelength=1.0, columnspacing=0.9)

    # (c) wells and substrate taps by their net in metal
    ax = fig.add_subplot(gs[:, 2])
    wk = sc["wells"]["by_kind"]
    sk = sc["substrate"]["by_kind"]
    name = {"pad net DVDD (ring)": "DVDD", "pad net AVDD": "AVDD", "pad net DVSS (ring)": "DVSS (pad cells' pin diodes)", "pad net AVSS": "AVSS",
            "no pad (cell eeg_qcmp)": "comparator input pairs (well on the source)", "no pad (cell afe_top)": "AVDD_CLK (clock driver, 100 ohm from AVDD)",
            "no pad (cell GF_NI_BI_24T_BASE)": "pad cells' pin diodes (internal)", "no pad (cell chip_top)": "pad cells' pin diodes (chip nets)"}
    sname = {"pad net DVSS (ring)": "DVSS", "pad net AVSS": "AVSS", "no pad (cell afe_top)": "AVSS_CLK (clock driver, 100 ohm from AVSS)",
             "no pad (cell cap_nmos)": "guard rings of the clock supply capacitors", "no pad (cell sealring$1)": "seal ring"}
    rows = [("n-wells by the net of their taps", None, None)]
    rows += [(name.get(k, k), v["wells"], k.startswith("pad net")) for k, v in sorted(wk.items(), key=lambda kv: -kv[1]["wells"])]
    rows += [("", None, None), ("p+ substrate taps by net", None, None)]
    rows += [(sname.get(k, k), v["taps"], k.startswith("pad net")) for k, v in sorted(sk.items(), key=lambda kv: -kv[1]["taps"])]
    y = np.arange(len(rows))[::-1]
    for yi, (lab, n, pad) in zip(y, rows):
        if n is None:
            ax.text(1, yi - 0.1, lab, fontsize=9, color=INK, fontweight="medium", va="center")
            continue
        ax.barh(yi, n, height=0.62, color=REF if pad else NEW, zorder=3)
        ax.text(n * 1.25, yi, f"{n:,}", va="center", fontsize=8.8, color=INK2)
    ax.set_yticks([yi for yi, r in zip(y, rows) if r[1] is not None], [r[0] for r in rows if r[1] is not None], fontsize=8.6)
    ax.set_xscale("log")
    ax.set_xlim(1, 60000)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlabel("wells / tap polygons")
    ax.grid(axis="y", visible=False)
    bare(ax)
    ax.legend(handles=[Patch(color=REF, label="net reaches a pad in metal"), Patch(color=NEW, label="net reaches no pad in metal")], loc="lower right", fontsize=8.5)
    nb, nf = len(sc["wells"]["more_than_one_net"]), sc["wells"]["no_tap"]
    ax.set_title(f"Nets in metal alone (wells and substrate join nothing)\n{sc['wells']['count']} wells: {nb} join two nets, {nf} without a tap; "
                 f"{sc['pads']['openings']} pads on {sc['pads']['nets']} nets, one per signal")
    path = os.path.join(out, "gf180_fgs_11_wires_metal_nets.png")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def main():
    a = sys.argv[1:]
    cmp_, rules, n1, wc, sc = (json.load(open(p)) if os.path.exists(p) else None for p in a[:5])
    out = a[5]
    vizstyle.apply()
    if cmp_ is not None:
        fig10(cmp_, rules, out)
    fig11(n1, wc, sc, out)
    print("FIGS_MORE4_DONE", out)


if __name__ == "__main__":
    main()
