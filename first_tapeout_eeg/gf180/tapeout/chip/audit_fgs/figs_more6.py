#!/usr/bin/env python3
"""Figures 13 and 14 of the audit of FGS (12/11, sixth round).

Figure 13 (antenna margin and light):
  (a) antenna ratio of every net above 10 % of its limit, rule by rule, as the organizers' deck computes it
      (antenna_indep.py, checked against the deck itself by antenna_deck_scaled.py)
  (b) the ten nets closest to the limit
  (c) share of each 20 um tile that no metal covers (light_cover.py)
  (d) junction area on the nets of the electrode and reference pads, total and not under any metal, and the
      open share of each block

Figure 14 (single vias on the supply):
  (a) overlap areas that hold one cut, per level (dfm_cuts.py)
  (b) the single vias the analog pad nets depend on (cut_bridges.py), on the die
  (c) the supply of the ADC's first OTA: the metal of the AVDD and AVSS nets around it
  (d) minimum cut in vias from the pads to each group of devices, and the current per via for the groups with
      a design current (supply_cut.py)

usage: gf180/tools/venv310/bin/python -I figs_more6.py 13 ANTENNA_INDEP.json ANTENNA_DECK_SCALED.json LIGHT_COVER.json OUTDIR
       gf180/tools/venv310/bin/python -I figs_more6.py 14 CHIP.gds BOARD_MAP.json WIRE_GEOM.json DFM_CUTS.json CUT_BRIDGES.json SUPPLY_CUT.json CACHE.json OUTDIR
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402,F401
from vizstyle import BAD, INK, INK2, LIGHT, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

NEW, REF, ALT, AMB = "#4f46e5", "#94a3b8", "#0f766e", "#b45309"
BLOCKS = ("afe_top", "adc_top", "eeg_digital_top", "eeg_bias", "eeg_ref", "eeg_testmux")
SHORT = {"afe_top": "AFE", "adc_top": "ADC", "eeg_digital_top": "digital", "eeg_bias": "bias", "eeg_ref": "ref", "eeg_testmux": "test mux", "top level": "top level", "pad ring": "pad ring",
         "padring": "pad ring"}
RULE = {"ANT.16_ii_ANT.3": "Metal2, thick gate", "ANT.16_i_ANT.4": "Metal3, thin gate", "ANT.16_ii_ANT.4": "Metal3, thick gate", "ANT.16_i_ANT.5": "Metal4, thin gate"}


def outline(ax, boxes, color=INK2, lw=0.8, labels=True, size=7.5):
    for n in BLOCKS:
        if n in boxes:
            x1, y1, x2, y2 = boxes[n]
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, ec=color, lw=lw))
            if labels:
                ax.text(x1 + 12, y2 - 14, SHORT[n], fontsize=size, color=color, va="top")


def fig13(ant, deck, light, out):
    fig = plt.figure(figsize=(19.5, 7.4), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.0, 0.9, 1.75, 1.0])
    rd = ant["readings"]["deck"]
    st = ant["readings"]["stack"]
    worst = max(r["max_over_limit"] for r in rd.values())
    same = all(rd[k]["max_ratio"] == st[k]["max_ratio"] and rd[k]["nets_listed"] == st[k]["nets_listed"] for k in st)
    zw = light["zones"]["whole die"]
    el = [p for p in light["pads"] if p["signal"].startswith("EL")]
    eopen = max(p["n_open_um2"] + p["p_open_um2"] for p in el)
    head = (f"Antenna: no net is over a limit; the closest reaches {worst * 100:.0f} % (Metal4 step). The organizers' deck with its limits at one tenth lists the same nets"
            f"{' (values equal on all 24 rules)' if deck['compare']['all_same'] else ' (DIFFERENT)'}.\n"
            f"Light on the bare die: {zw['open_share'] * 100:.0f} % of the die has no metal over it; of the junctions on an electrode pad's net, {eopen:.0f} um2 are not under metal")
    fig.suptitle(head, x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("antenna: layout written by step 05 of the precheck (the one its antenna step reads), deck of precheck 1.8.3; light: FGS.gds (a4ce95a3…), Metal1-5 drawn and fill, 20 um tiles",
                  x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) every net above 10 % of its limit
    ax = fig.add_subplot(gs[0])
    rng = np.random.default_rng(7)
    rules = [r for r in RULE if r in rd]
    for i, rid in enumerate(rules):
        v = np.array([n[0] for n in rd[rid]["nets"]]) / rd[rid]["limit"] * 100
        ax.scatter(v, i + rng.uniform(-0.27, 0.27, len(v)), s=9, color=NEW, alpha=0.55, lw=0)
        ax.text(v.max() + 1.5, i, f"{v.max():.0f} %", va="center", fontsize=9, color=INK)
        ax.text(101.5, i + 0.34, f"{len(v)} nets above 10 %, {rd[rid]['over']['0.5']} above 50 %", fontsize=7.6, color=INK2, ha="left", va="center")
    ax.axvline(100, color=BAD, lw=1.2)
    ax.text(100, len(rules) - 0.45, " limit", color=BAD, fontsize=8.5, va="bottom")
    ax.axvline(10, color=REF, lw=0.8, ls=(0, (3, 3)))
    ax.set_yticks(range(len(rules)), [RULE[r] for r in rules])
    ax.set_ylim(-0.6, len(rules) - 0.1)
    ax.set_xlim(0, 150)
    ax.set_xticks([0, 10, 25, 50, 75, 100])
    ax.set_xlabel("antenna ratio / limit (%)")
    ax.set_title("(a) every net above 10 % of its limit", loc="left", fontsize=10)
    rest = [k for k in rd if k not in RULE]
    ax.text(0.02, 0.985, f"the other {len(rest)} rules (Poly2, Contact, Metal1, Metal5,\nall vias, the MIM rules): no net above 10 %",
            transform=ax.transAxes, fontsize=8, color=INK2, va="top", bbox=dict(fc="white", ec="none", alpha=0.9, pad=1.5))
    ax.text(0.02, 0.02, "deck's connections and the real stack (a Via4 on a MIM top\nplate joins Metal5 to that plate only): "
            + ("same nets and ratios" if same else "DIFFERENT"), transform=ax.transAxes, fontsize=8, color=INK2, va="bottom", bbox=dict(fc="white", ec="none", alpha=0.9, pad=1.5))

    # (b) the ten nets closest to the limit
    ax = fig.add_subplot(gs[1])
    rows = sorted(((n[0] / rd[rid]["limit"], rid, n) for rid in rules for n in rd[rid]["nets"]), reverse=True)[:10]
    boxes = ant["blocks"]

    def block_of(x, y):
        for b in BLOCKS:
            if b in boxes and boxes[b][0] <= x <= boxes[b][2] and boxes[b][1] <= y <= boxes[b][3]:
                return SHORT[b]
        return "top level"

    y = np.arange(len(rows))[::-1]
    ax.barh(y, [r[0] * 100 for r in rows], height=0.62, color=NEW)
    for yy, (f, rid, n) in zip(y, rows):
        ax.text(f * 100 + 1.5, yy, f"{f * 100:.0f} %", va="center", fontsize=8.5, color=INK)
    ax.axvline(100, color=BAD, lw=1.2)
    ax.text(100, len(rows) - 0.55, " limit", color=BAD, fontsize=8.5, va="bottom")
    ax.set_xlim(0, 112)
    ax.set_yticks(y, [f"{RULE[rid].split(',')[0]}, {RULE[rid].split(', ')[1].split(' ')[0]} · {block_of(n[4], n[5])}\ngate {n[1]:.2f}, diode {n[2]:.2f} um2" for f, rid, n in rows], fontsize=7.8)
    ax.set_xlabel("antenna ratio / limit (%)")
    ax.set_title("(b) the ten nets closest to the limit", loc="left", fontsize=10)

    # (c) open share per tile
    ax = fig.add_subplot(gs[2])
    m = light["open_share_map"]
    a = np.array([[np.nan if v is None else v for v in row] for row in m["rows"]], dtype=float)
    t = light["tile_um"]
    die_w, die_h = 3932.0, 2531.0
    x0 = (die_w - m["nx"] * t) / 2
    y0 = (die_h - m["ny"] * t) / 2
    cmap = LinearSegmentedColormap.from_list("open", ["#f1f5f9", "#c7d2fe", NEW, "#1e1b4b"])
    im = ax.imshow(a * 100, origin="lower", extent=(x0, x0 + m["nx"] * t, y0, y0 + m["ny"] * t), cmap=cmap, vmin=0, vmax=100, interpolation="nearest")
    outline(ax, boxes, color=INK, lw=0.9, labels=False)
    for n, lx, ly_, va in (("afe_top", 560, 2000, "bottom"), ("adc_top", 2337, 2000, "bottom"), ("eeg_digital_top", 3222, 1455, "bottom"), ("eeg_bias", 2291, 410, "top"), ("eeg_ref", 1300, 2066, "bottom")):
        ax.text(lx, ly_, SHORT[n], fontsize=8, color=INK, ha="center", va=va, bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.8))
    ax.set_xlim(0, die_w)
    ax.set_ylim(0, die_h)
    ax.set_aspect("equal")
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.05, pad=0.02, aspect=40)
    cb.set_label("share of the tile with no Metal1-5 over it (%)", fontsize=8.5)
    ax.set_title("(c) where light reaches silicon from straight above", loc="left", fontsize=10)

    # (d) junction area on the pad nets and open share per block
    ax = fig.add_subplot(gs[3])
    seen = {}
    for p in light["pads"]:
        key = p["signal"].split(" ")[0]
        if key in ("ELP", "ELN", "VCM", "ATP") and key not in seen:
            seen[key] = p
    names = [k for k in ("ELP", "ELN", "VCM", "ATP") if k in seen]
    lab = {"ELP": "ELP (2 pads)", "ELN": "ELN (2 pads)", "VCM": "VCM, VREFP, VREFN\n(joined by poly resistors)", "ATP": "ATP"}
    yy = np.arange(len(names))[::-1] * 1.0 + 8.6
    tot = [seen[k]["n_junction_um2"] + seen[k]["p_junction_um2"] for k in names]
    opn = [seen[k]["n_open_um2"] + seen[k]["p_open_um2"] for k in names]
    ax.barh(yy + 0.19, tot, height=0.34, color=REF)
    ax.barh(yy - 0.19, opn, height=0.34, color=NEW)
    for y1, a1, b1 in zip(yy, tot, opn):
        ax.text(a1 * 1.15, y1 + 0.19, f"{a1:,.0f} um2", va="center", fontsize=8, color=INK)
        ax.text(max(b1, 0.3) * 1.3, y1 - 0.19, f"{b1:.1f} um2 open", va="center", fontsize=8, color=INK)
    zs = [z for z in ("pad ring", "afe_top", "adc_top", "eeg_digital_top", "eeg_bias", "eeg_ref", "eeg_testmux", "top level") if z in light["zones"]]
    y2 = np.arange(len(zs))[::-1] * 0.82
    jt = [light["zones"][z]["n_diode_um2"] + light["zones"][z]["p_diode_um2"] for z in zs]
    jo = [light["zones"][z]["n_diode_open_um2"] + light["zones"][z]["p_diode_open_um2"] for z in zs]
    ax.barh(y2 + 0.17, jt, height=0.3, color=REF)
    ax.barh(y2 - 0.17, jo, height=0.3, color=NEW)
    for y1, z, a1, b1 in zip(y2, zs, jt, jo):
        ax.text(a1 * 1.15, y1 + 0.17, f"{a1:,.0f}", va="center", fontsize=7.6, color=INK)
        ax.text(max(b1, 0.3) * 1.3, y1 - 0.17, f"{b1:,.0f} open · no metal over {light['zones'][z]['open_share'] * 100:.0f} % of the area", va="center", fontsize=7.6, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(0.2, 3e8)
    ax.set_yticks(list(yy) + list(y2), [lab[k] for k in names] + [SHORT[z] for z in zs], fontsize=8.3)
    ax.axhline(7.6, color=LIGHT, lw=0.8)
    ax.text(0.99, 0.995, "nets of the pads", transform=ax.transAxes, ha="right", va="top", fontsize=8, color=MUTED)
    ax.text(0.99, 0.585, "areas of the die", transform=ax.transAxes, ha="right", va="center", fontsize=8, color=MUTED)
    ax.set_xlabel("n+ and p+ junction area (um2, log)")
    ax.legend(handles=[Patch(color=REF, label="all"), Patch(color=NEW, label="not under any metal")], loc="center right", bbox_to_anchor=(1.0, 0.70), fontsize=8, frameon=False)
    ax.set_ylim(-0.7, 12.3)
    ax.set_title("(d) junction area: total and open to light", loc="left", fontsize=10)
    path = os.path.join(out, "gf180_fgs_13_antenna_light.png")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def net_window(gds, board, geom, cache):
    """polygons of the AVDD and AVSS nets on Metal3 and Metal4 around the ADC's first OTA, and the block boxes"""
    if os.path.exists(cache):
        return json.load(open(cache))
    import klayout.db as kdb
    sys.path.insert(0, HERE)
    import cut_bridges as cb
    import soft_connect as sc
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    dbu = ly.dbu
    pads_mm = json.load(open(geom))["geometry"]["pads"]
    sig = {r[0]: r[5] for r in json.load(open(board))}
    centre = top.bbox().center()
    l2n, R = cb.extract(ly, top)
    nets = {}
    for b in sc.openings(ly, top):
        c = b.center()
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        s = sig.get(f, "?").split(" ")[0]
        if s in ("AVDD", "AVSS") and s not in nets:
            nets[s] = l2n.probe_net(R["m5"], kdb.DPoint(c.x * dbu, c.y * dbu))
    win = kdb.DBox(2170, 1020, 2640, 1510).to_itype(dbu)
    out = dict(window=[2170, 1020, 2640, 1510], blocks={}, polys={})
    for inst in top.each_inst():
        if inst.cell.name in BLOCKS:
            b = inst.bbox()
            out["blocks"][inst.cell.name] = [b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu]
    for s, net in nets.items():
        for m in ("m3", "m4"):
            r = l2n.shapes_of_net(net, R[m], True) & kdb.Region(win)
            out["polys"][f"{s}_{m}"] = [[[pt.x * dbu, pt.y * dbu] for pt in p.each_point_hull()] for p in r.merged().decompose_trapezoids_to_region().each()]
        r = l2n.shapes_of_net(net, R["via3"], True) & kdb.Region(win)
        out["polys"][f"{s}_via3"] = [[q.bbox().center().x * dbu, q.bbox().center().y * dbu] for q in r.each()]
    json.dump(out, open(cache, "w"))
    return out


def fig14(win, cuts, br, sup, out):
    fig = plt.figure(figsize=(19.5, 7.4), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[0.8, 1.3, 1.1, 1.15])
    nets = br["nets"]
    avdd = next(v for k, v in nets.items() if k.startswith("AVDD"))
    avss = next(v for k, v in nets.items() if k.startswith("AVSS"))
    rows = [dict(r, net=n) for n in ("AVDD", "AVSS") for r in sup["nets"][n]["rows"] if "design_current_mA" in r]
    wv = max(rows, key=lambda r: r["over_via_limit"])
    drops = {n: sup["nets"][n]["drops"][0] for n in ("AVDD", "AVSS")}
    head = (f"On the analog supply nets {avdd['bridges_cutting_off_device_terminals']:,} (AVDD) and {avss['bridges_cutting_off_device_terminals']:,} (AVSS) single vias each carry "
            f"the whole supply of the device contacts behind them.\nThe largest: the whole supply of the ADC's first OTA passes one Via3 and a 0.38 um wire on each rail; "
            f"with its design current {wv['design_current_mA']} mA that is {wv['over_via_limit']:.0f} x the tech LEF's DC value read per via")
    fig.suptitle(head, x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…); nets in metal (Metal1-5, vias, MIM top plates); these blocks are the same in r15; currents are design values from the schematics, not extracted",
                  x=0.995, ha="right", fontsize=8, color=MUTED)

    # (a) overlap areas with one cut, per level
    ax = fig.add_subplot(gs[0])
    lv = ["contact on diffusion", "contact on Poly2", "Via1", "Via2", "Via3", "Via4", "Via4 on MIM top plate"]
    lab = ["Contact\n(diffusion)", "Contact\n(Poly2)", "Via1", "Via2", "Via3", "Via4", "Via4 on\nMIM plate"]
    y = np.arange(len(lv))[::-1]
    one = [cuts["levels"][k]["overlap_areas_with_one_cut"] for k in lv]
    allo = [cuts["levels"][k]["overlap_areas_with_cuts"] for k in lv]
    ax.barh(y + 0.19, allo, height=0.34, color=REF)
    ax.barh(y - 0.19, one, height=0.34, color=NEW)
    for yy, a1, b1 in zip(y, allo, one):
        ax.text(a1 * 1.12, yy + 0.19, f"{a1:,}", va="center", fontsize=8, color=INK)
        ax.text(max(b1, 1) * 1.12, yy - 0.19, f"{b1:,}" if b1 else "0: none", va="center", fontsize=8, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(0.8, 6e6)
    ax.set_yticks(y, lab, fontsize=8.5)
    ax.set_xlabel("overlap areas of the two conductors (log)")
    ax.legend(handles=[Patch(color=REF, label="with cuts"), Patch(color=NEW, label="with exactly one cut")], loc="lower right", fontsize=8, frameon=False)
    ax.set_title("(a) places joined by one cut (upper bound)", loc="left", fontsize=10)

    # (b) bridges on the die
    ax = fig.add_subplot(gs[1])
    boxes = win["blocks"]
    outline(ax, boxes, color=INK2, lw=0.9, labels=False)
    for n, lx, ly_, va in (("afe_top", 1032, 560, "bottom"), ("adc_top", 2337, 1975, "top"), ("eeg_digital_top", 3222, 1455, "bottom"), ("eeg_bias", 1700, 480, "center"), ("eeg_ref", 1125, 2075, "bottom")):
        ax.text(lx, ly_, SHORT[n], fontsize=8, color=INK2, ha="center" if n != "eeg_bias" else "right", va=va)
    for key, col in (("AVDD", NEW), ("AVSS", ALT)):
        net = next(v for k, v in nets.items() if k.startswith(key))
        pts = [(w["vias"][0][1], w["vias"][0][2], w["device_terminals_cut_off"]) for w in net["worst"] if w["device_terminals_cut_off"] > 0]
        ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=[10 + 0.045 * p[2] for p in pts], color=col, alpha=0.6, lw=0.4, ec="white")
    for key in nets:
        if key.split(" ")[0] in ("VCM", "VREFP", "VREFN", "ATP"):
            pts = [(v[1], v[2]) for w in nets[key]["worst"][:1] for v in w["vias"]]
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=22, color=AMB, marker="D", lw=0.4, ec="white")
    notes = [("AVDD", 0, 1180), ("AVSS", 0, 1700), ("AVDD", 1, 760)]
    for key, k, ty in notes:
        w = next(v for kk, v in nets.items() if kk.startswith(key))["worst"][k]
        x, yv = w["vias"][0][1], w["vias"][0][2]
        ax.annotate(f"{key}: {w['device_terminals_cut_off']:,} device\ncontacts behind\none {w['vias'][0][0]}", (x, yv), xytext=(3040, ty), fontsize=7.8, color=INK, ha="left", va="center",
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=0.7), bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0))
    ax.set_xlim(380, 3650)
    ax.set_ylim(250, 2230)
    ax.set_aspect("equal")
    ax.set_xlabel("x (um)")
    ax.set_ylabel("y (um)")
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=NEW, label="AVDD"), Line2D([], [], marker="o", ls="", color=ALT, label="AVSS"),
                       Line2D([], [], marker="D", ls="", color=AMB, label="VCM, VREFP, VREFN, ATP: pad to core")], loc="lower left", fontsize=8, frameon=False, ncols=3)
    ax.set_title("(b) single vias the pad nets depend on", loc="left", fontsize=10, pad=14)
    ax.text(0.0, 1.0, f"size: device contacts behind the via; the {len(avdd['worst'])} largest per net", transform=ax.transAxes, fontsize=7.8, color=MUTED, va="bottom")

    # (c) the ADC's first OTA
    ax = fig.add_subplot(gs[2])
    for key, col in (("AVDD", NEW), ("AVSS", ALT)):
        ax.add_collection(PolyCollection(win["polys"][f"{key}_m3"], fc=col, ec="none", alpha=0.28))
        ax.add_collection(PolyCollection(win["polys"][f"{key}_m4"], fc=col, ec="none", alpha=0.95))
    for (key, yb, x1, x2, vx, side) in (("AVDD", 1078.9, 2434.05, 2619.23, 2619.04, 1), ("AVSS", 1151.66, 2186.85, 2410.43, 2187.04, -1)):
        col = NEW if key == "AVDD" else ALT
        ax.plot([x1, x2], [yb, yb], color=col, lw=2.2, solid_capstyle="butt")
        ax.scatter([vx], [yb], s=70, color=BAD, zorder=5, ec="white", lw=0.8)
        r = next(q for q in rows if q["group"].endswith("ota1_pload" if key == "AVDD" else "ota1_nin"))
        dn, dh = (drops[key]["corners"][c]["at_the_contacts_mV"]["mean"] for c in ("nominal", "high"))
        ax.annotate(f"{key}: one Via3 from the rail, then a Metal4 wire 0.38 um wide\nto the straps: {r['design_current_mA']} mA (design); drop at least {dn:.0f} mV ({dh:.0f} mV, high R)",
                    (vx, yb), xytext=(2405, yb - 36 if key == "AVDD" else yb + 250), fontsize=8, color=INK, ha="center",
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=0.7), bbox=dict(fc="white", ec="none", alpha=0.9, pad=1.2))
    x1, y1, x2, y2 = win["window"]
    ax.set_xlim(x1, x2)
    ax.set_ylim(y1, y2)
    ax.set_aspect("equal")
    ax.set_xlabel("x (um)")
    ax.legend(handles=[Patch(color=NEW, alpha=0.28, label="AVDD Metal3"), Patch(color=NEW, label="AVDD Metal4"), Patch(color=ALT, alpha=0.28, label="AVSS Metal3"), Patch(color=ALT, label="AVSS Metal4"),
                       Line2D([], [], marker="o", ls="", color=BAD, label="the single Via3")], loc="upper left", fontsize=7.6, frameon=False, ncols=2)
    ax.set_title("(c) supply of the ADC's first OTA", loc="left", fontsize=10, pad=14)
    ax.text(0.0, 1.0, "Metal3 and Metal4 of the two nets", transform=ax.transAxes, fontsize=7.8, color=MUTED, va="bottom")

    # (d) current per via
    ax = fig.add_subplot(gs[3])
    items = []
    for r in rows:
        items.append((NAMES.get(r["group"].split("/")[-1], r["group"]), r["net"], r["mA_per_via_at_least"], None,
                      f"{r['design_current_mA']} mA / {r['min_cut_vias']}{' or more' if r['capped'] else ''} via{'s' if r['min_cut_vias'] > 1 else ''}"))
    for n in ("AVDD", "AVSS"):
        for pl in sup["nets"][n]["places"]:
            if "design_current_mA" in pl:
                items.append((pl["name"], n, pl["design_current_mA"] / pl["vias"], pl["largest_trim_current_mA"],
                              f"{'at most ' if pl['largest_trim_current_mA'] is None and 'bias' in pl['name'] else ''}{pl['design_current_mA']} mA / 1 {pl['level']}"))
    items.sort(key=lambda t: -t[2])
    y = np.arange(len(items))[::-1]
    lim = sup["via_limit_mA"]
    ax.barh(y, [t[2] for t in items], height=0.6, color=[NEW if t[1] == "AVDD" else ALT for t in items])
    for yy, t in zip(y, items):
        if t[3]:
            ax.plot([t[2], t[3]], [yy, yy], color=INK2, lw=1.0)
            ax.plot([t[3]], [yy], marker="|", color=INK2, ms=9)
        ax.text(max(t[2], t[3] or 0) * 1.18, yy, f"{t[4]} = {t[2] / lim:.1f} x" + (f" (largest trim {t[3] / lim:.0f} x)" if t[3] else ""), va="center", fontsize=8, color=INK)
    ax.axvline(lim, color=BAD, lw=1.2)
    ax.text(lim, len(items) - 0.45, f" {lim} mA per via (tech LEF, DC)", color=BAD, fontsize=8.5, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 3000)
    ax.set_ylim(-3.3, len(items) - 0.1)
    ax.set_yticks(y, [f"{t[0]}\n{t[1]}" if t[1] not in t[0] else t[0] for t in items], fontsize=8)
    ax.set_xlabel("design current / vias it must pass (mA per via, log)")
    ax.set_title("(d) share of one via in the supply of the large-current groups", loc="left", fontsize=10)
    h = {n: sup["nets"][n]["by_min_cut"] for n in ("AVDD", "AVSS")}
    order = ["1", "2", "3", "4-7"]
    txt = "groups of device contacts by the fewest vias from the pads:\n" + "\n".join(
        f"{n}: " + ", ".join(f"{k}: {h[n][k]['groups']}" for k in order if k in h[n]) + ", 8 or more: " + str(sum(v["groups"] for k, v in h[n].items() if k not in order)) for n in h)
    tr = [t for n in ("AVDD", "AVSS") for t in sup["nets"][n].get("trunks", ()) if t.get("fed_ends") == 1]
    if tr:
        txt += ("\nnarrow wires fed by several vias (not in the bars): one Metal3 wire " + f"{tr[0]['width_um']} um wide feeds a whole\nbooster cell of the AFE: "
                + ", ".join(f"{t['total_mA']['design']:.2f} mA ({t['net']})" for t in tr) + " = " + ", ".join(f"{t['over_metal_limit']['design']:.1f} x" for t in tr)
                + f" the metal value\n({sup['metal_limit_mA_per_um']} mA/um; largest trim {max(t['over_metal_limit']['largest_trim'] for t in tr):.1f} x)")
    ax.text(0.99, 0.015, txt, transform=ax.transAxes, ha="right", va="bottom", fontsize=7.8, color=INK2, bbox=dict(fc="white", ec="none", alpha=0.9, pad=1.5))
    path = os.path.join(out, "gf180_fgs_14_single_vias_supply.png")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


NAMES = {"afec_ptail": "AFE tail, PMOS side", "afec_ntail": "AFE tail, NMOS side", "ota1_pload": "ADC OTA1, PMOS loads", "ota1_nin": "ADC OTA1, NMOS tail"}


def main():
    which = sys.argv[1]
    if which == "13":
        ant, deck, light, out = sys.argv[2:6]
        fig13(json.load(open(ant)), json.load(open(deck)), json.load(open(light)), out)
    else:
        gds, board, geom, cuts, br, sup, cache, out = sys.argv[2:10]
        fig14(net_window(gds, board, geom, cache), json.load(open(cuts)), json.load(open(br)), json.load(open(sup)), out)


if __name__ == "__main__":
    main()
