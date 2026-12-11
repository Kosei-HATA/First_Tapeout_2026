#!/usr/bin/env python3
"""Figures of the audit's fifth round of checks of FGS (12/11).

  10  what the Magic decks of precheck 1.8.2 and 1.8.3 flag, cell by cell (magic_drc_time.py) and on the whole
      chip (precheck_cmp.py), and the metal slot rule in three readings (new_rules_183.py, slot_nets.py)
  11  the bond wires on the default board: supply pad currents with one wire open (bond_n1.py), the coupling
      of every wire into the reference and electrode loops (wire_couple.py), and the nets of the wells and
      substrate taps in metal alone (soft_connect.py)

usage: gf180/tools/venv310/bin/python -I figs_more4.py PRECHECK_CMP.json NEW_RULES.json BOND_N1.json
                                                       WIRE_COUPLE.json SOFT_CONNECT.json OUTDIR [AUDIT_DIR]
Writes OUTDIR/gf180_fgs_11_wires_metal_nets.png and, with AUDIT_DIR (the folder holding magic_drc_time_*.json of
magic_drc_time.py and wire_geom.json), OUTDIR/gf180_fgs_10_precheck183_slot.png. Figure 10 is drawn without
PRECHECK_CMP.json too (a missing file); its whole-chip rows are then left out."""
import glob
import json
import os
import re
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


def short(rules):
    """Rule numbers out of Magic's rule texts, e.g. 'Metal5 maximum width ... (MSLOTMT.1)' -> 'MSLOTMT.1'."""
    names = sorted({re.findall(r"\(([A-Za-z0-9_.]+)\)\s*$", r)[-1] if re.findall(r"\(([A-Za-z0-9_.]+)\)\s*$", r) else r for r in rules})
    return ", ".join(names) if names else "0"


def fig10(cmp_, rules, extra, out):
    fig = plt.figure(figsize=(19.5, 7.4), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 0.85, 1.25])
    done = cmp_ is not None and cmp_["new"]["magic"]["exists"] and cmp_["new"]["magic"]["count_line"] is not None
    if done:
        tail = f"; the whole-chip run of precheck 1.8.3 reports {cmp_['new']['magic']['total']:,} boxes"
        if cmp_.get("match_ok"):
            tail += f", all of them on the {sum(v['measured_places'] for v in cmp_['match'].values())} measured places"
    else:
        tail = "; the whole-chip run of precheck 1.8.3 was still in its Magic step when this was drawn"
    fig.suptitle("The Magic deck of precheck 1.8.3 has a slot rule without the rulebook's exemptions: it flags the PDK's own bond pad, the capacitor plates "
                 "and 11 wide plates of FGS,\nwhile the KLayout deck, the one check that stops the flow, reads 0 places" + tail,
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…); Magic 8.3.706 with the PDK decks inside the two precheck images (1.8.2: PDK 90e033ba, 1.8.3: PDK 18519922), drc style drc(full) as in the flow; "
                  "slot rule MSLOT.1: metal wider than 30 um needs slots; places measured on the GDS by new_rules_183.py", x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) what each Magic deck flags, cell by cell
    ax = fig.add_subplot(gs[0])
    ax.set_axis_off()
    t = extra["times"]

    def both(names):
        a = set()
        b = set()
        for n in names:
            d = t.get(n)
            if d is None or "b" not in d["images"]:
                return None
            if not (d["images"]["a"]["check"]["finished"] and d["images"]["b"]["check"]["finished"]):
                return None
            a |= set(d["images"]["a"]["check"]["rules"])
            b |= set(d["images"]["b"]["check"]["rules"])
        return short(a), short(b)

    rows = [("cell or block, run alone", "Magic deck of 1.8.2", "Magic deck of 1.8.3")]
    groups = [("PDK library pad cells (asig_5p0, bi_24t, dvdd, dvss)", [f"pdk_gf180mcu_fd_io__{k}" for k in ("asig_5p0", "bi_24t", "dvdd", "dvss")]),
              ("FGS pad cells, Metal2-4 replaced (4 kinds, 72 placed)", ["T62P_gf180mcu_fd_io__asig_5p0", "T62P_gf180mcu_fd_io__bi_24t", "FG2E_b5a05466db29", "T62P_gf180mcu_fd_io__dvss"]),
              ("pad ring (padring)", ["padring"]),
              ("MIM capacitor cell (eeg_c1a)", ["eeg_c1a"]),
              ("AFE (afe_top)", ["afe_top"]), ("ADC (adc_top)", ["adc_top"]),
              ("digital macro (eeg_digital_top)", ["eeg_digital_top"]), ("bias (eeg_bias)", ["eeg_bias"]),
              ("reference buffers (eeg_ref)", ["eeg_ref"]), ("test multiplexer (eeg_testmux)", ["eeg_testmux"]),
              ("Metal5 fill cell (21,283 squares)", ["METAL5_FILL"])]
    for label, names in groups:
        r = both(names)
        if r is not None:
            rows.append((label, r[0], r[1]))
    if cmp_ is not None:
        old, new = cmp_["old"], cmp_["new"]
        o = f"{old['magic']['total']:,}" if old["magic"]["count_line"] is not None else "-"
        if done:
            n = f"{new['magic']['total']:,} boxes: " + short([r for r, _ in new["magic"]["by_rule"]])
        else:
            n = "running"
        rows.append(("whole chip, precheck step 13 (boxes)", o, n))
        rows.append(("   run time of step 13", old["runtime"].get("13-magic-drc", "-")[:8], new["runtime"].get("13-magic-drc", "running")[:8]))
        rows.append(("KLayout DRC, precheck step 15 (stops the flow)", str(old["metrics"].get("klayout__drc_error__count", "-")),
                     str(new["metrics"].get("klayout__drc_error__count", "not reached yet"))))
    y0, dy = 0.965, 0.056
    for i, (a, b, c) in enumerate(rows):
        y = y0 - i * dy
        w = "medium" if i == 0 else "normal"
        col = MUTED if i == 0 else INK
        ax.text(0.0, y, a, transform=ax.transAxes, fontsize=9.2, color=col, fontweight=w, va="center")
        ax.text(0.615, y, b, transform=ax.transAxes, fontsize=9.2, color=col, fontweight=w, va="center", ha="center")
        hot = i > 0 and "MSLOT" in c
        ax.text(1.0, y, c, transform=ax.transAxes, fontsize=9.2 if len(c) < 34 else 8.0, color=NEW if hot else col, fontweight="bold" if hot else w, va="center", ha="right")
        ax.plot([0.0, 1.0], [y - dy / 2, y - dy / 2], transform=ax.transAxes, color="#e2e8f0", lw=0.6)
    yb = y0 - len(rows) * dy - 0.005
    note = ("MSLOT3.1 / MSLOT4.1 / MSLOTMT.1: Metal3 / Metal4 / Metal5 wider than 30 um without slots.\n"
            "No other rule is flagged in any cell, and nothing on the Metal2-4 that FGS replaced in its pads.\n"
            "The flow does not stop on Magic DRC (precheck.py sets ERROR_ON_MAGIC_DRC to False).")
    ax.text(0.0, yb, note, transform=ax.transAxes, fontsize=8.6, color=INK2, va="top", linespacing=1.45)
    ax.set_title("What each Magic deck flags, cell by cell\n(the same shapes through the Magic of both precheck images)")

    # (b) the three readings per level
    ax = fig.add_subplot(gs[1])
    levels = ["Metal1", "Metal2", "Metal3", "Metal4", "Metal5"]
    kinds = [("under a pad opening", REF), ("over or under a MIM capacitor", "#a5b4fc"), ("other", NEW)]
    width = 0.26
    for j, reading in enumerate(("magic", "manual", "deck")):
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
    ax.set_ylim(0, 215)
    ax.grid(axis="x", visible=False)
    bare(ax)
    ax.legend(handles=[Patch(color=c, label=k) for k, c in kinds] + [Patch(color=ALT, label="KLayout deck's reading (all 0)")],
              loc="upper left", fontsize=8.5, title="per level, left to right:\nMagic's rule, the rulebook, the KLayout deck", title_fontsize=8.5, alignment="left")
    ax.set_title("Wide metal in FGS by reading of the slot rule\n(329 / 111 / 0 places; the deck also takes out metal broken up by via rows)")

    # (c) where they are
    gc = gs[2].subgridspec(2, 1, height_ratios=[3.1, 1.0])
    ax = fig.add_subplot(gc[0])
    axn = fig.add_subplot(gc[1])
    axn.set_axis_off()
    ax.add_patch(Rectangle((0, 0), *DIE, fill=False, ec="#cbd5e1", lw=1.0))
    col = {"Metal3": ALT, "Metal4": AMB, "Metal5": NEW}
    for n in ("Metal5", "Metal4", "Metal3"):
        for x in rules["layers"][n].get("manual_list", []):
            b = x["bbox_um"]
            other = x["kind"] == "other"
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc=col[n] if other else "#c7d2fe", ec=col[n] if other else "#a5b4fc",
                                   alpha=0.85 if other else 0.55, lw=0.6, zorder=4 if other else 2))
    for p in extra.get("pads_um", []):
        ax.add_patch(Rectangle((p[0] - 34, p[1] - 32.7), 68, 65.3, fc=REF, ec="none", alpha=0.9, zorder=3))
    notes = {}
    for r in rules.get("manual_by_net", []):
        if r["kind"] == "other":
            notes.setdefault(r["net"], []).append(f"{r['layer']} x{r['places']}")
    txt = ["the 11 places outside pads and capacitors, by net:"]
    name = {"no pad (cell afe_top)": "plates inside the AFE (internal nets)"}
    for net, v in notes.items():
        txt.append(f"   {name.get(net, net)}: {', '.join(v)}")
    axn.text(0.52, 0.98, "\n".join(txt), transform=axn.transAxes, fontsize=8.5, color=INK2, va="top", linespacing=1.4)
    ax.set_xlim(-60, DIE[0] + 60)
    ax.set_ylim(-60, DIE[1] + 60)
    ax.set_aspect("equal")
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    ax.grid(visible=False)
    axn.legend(handles=[Patch(color=REF, label="Metal5 under the 72 bond openings\n(PDK pad, exempt in the rulebook)"),
                        Patch(color="#c7d2fe", label="Metal5 plates over MIM capacitors"),
                        Patch(color=NEW, label="Metal5, other"), Patch(color=AMB, label="Metal4, other"), Patch(color=ALT, label="Metal3, other")],
               loc="upper left", bbox_to_anchor=(0.0, 1.02), ncols=1, fontsize=8.4)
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
    if len(a) > 6:
        geom = dict(json.load(open(os.path.join(a[6], "wire_geom.json")))["geometry"])
        extra = {"times": {}, "pads_um": [[DIE[0] / 2 + x * 1e3, DIE[1] / 2 + y * 1e3] for x, y, _ in geom["pads"]]}
        for p in sorted(glob.glob(os.path.join(a[6], "magic_drc_time_*.json"))):
            extra["times"][os.path.basename(p)[len("magic_drc_time_"):-len(".json")]] = json.load(open(p))
        fig10(cmp_, rules, extra, out)
    fig11(n1, wc, sc, out)
    print("FIGS_MORE4_DONE", out)


if __name__ == "__main__":
    main()
