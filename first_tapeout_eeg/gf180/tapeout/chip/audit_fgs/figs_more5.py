#!/usr/bin/env python3
"""Figure 12 of the audit of FGS (12/11, fifth round): the layout the organizers' flow checks is not the submitted
file.

  left     the south-west corner on Metal5, submitted and as the precheck checks it (ID cells rewritten, dummy
           metal moved onto the drawing datatype)
  middle   the nearest shapes of FGS around the three ID boxes, against the largest spacing rules that could apply
  right    the deck's dummy-fill rules: what the precheck's DRC saw on the dummy datatypes and what the same deck
           reports on the submitted file (dummy_raw.py), and the PDK cell libraries of the two precheck versions
           (pdk_cells_diff.py)

usage: gf180/tools/venv310/bin/python -I figs_more5.py SUBMITTED.gds FLOW_OUT.gds FLOW_OUT_DIFF.json DUMMY_RAW.json
                                                       PDK_CELLS_DIFF.json CACHE.json OUTDIR
Writes OUTDIR/gf180_fgs_12_checked_layout.png. CACHE.json keeps the polygons of the corner window."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402,F401
from vizstyle import BAD, INK, INK2, LIGHT, MUTED  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

NEW, REF, ALT, AMB = "#4f46e5", "#94a3b8", "#0f766e", "#b45309"
WIN = (0.0, 0.0, 400.0, 400.0)
ID3 = ("gf180mcu_ws_ip__qrcode_id", "gf180mcu_ws_ip__shuttle_id", "gf180mcu_ws_ip__project_id")
SHORT = {"gf180mcu_ws_ip__qrcode_id": "QR code", "gf180mcu_ws_ip__shuttle_id": "shuttle ID", "gf180mcu_ws_ip__project_id": "project ID", "gf180mcu_ws_ip__marker": "marker"}


def polys(region, dbu):
    out = []
    for p in region.decompose_trapezoids_to_region().each():
        out.append([[pt.x * dbu, pt.y * dbu] for pt in p.each_point_hull()])
    return out


def window(path):
    import klayout.db as kdb
    ly = kdb.Layout()
    ly.read(path)
    top = ly.cell("chip_top")
    dbu = ly.dbu
    box = kdb.DBox(*WIN).to_itype(dbu)
    ids = [ly.cell(n).cell_index() for n in SHORT if ly.cell(n) is not None]
    out = {}
    for key, (l, d) in (("m5", (81, 0)), ("m5_dummy", (81, 4))):
        li = ly.find_layer(l, d)
        if li is None:
            out[key] = []
            continue
        it = kdb.RecursiveShapeIterator(ly, top, li, box)
        it.unselect_cells(ids)
        it.shape_flags = kdb.Shapes.SRegions
        out[key] = polys((kdb.Region(it) & kdb.Region(box)).merged(), dbu)
    li = ly.find_layer(81, 0)
    idr = kdb.Region()
    for n in ID3:
        c = ly.cell(n)
        it = kdb.RecursiveInstanceIterator(ly, top)
        it.targets = [c.cell_index()]
        t = it.trans() * it.inst_trans()
        idr += kdb.Region(c.begin_shapes_rec(li)).transformed(t)
    out["m5_id"] = polys(idr.merged(), dbu)
    return out


def corner(ax, w, boxes, title, dummy_label):
    ax.add_collection(PolyCollection(w["m5"], facecolors=LIGHT, edgecolors="none"))
    if w["m5_dummy"]:
        ax.add_collection(PolyCollection(w["m5_dummy"], facecolors=AMB, edgecolors="none", alpha=0.85))
    ax.add_collection(PolyCollection(w["m5_id"], facecolors=NEW, edgecolors="none"))
    for name in ID3:
        x0, y0, x1, y1 = boxes[name]
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=INK2, lw=0.8, ls=(0, (3, 2))))
    ax.set_xlim(WIN[0], WIN[2])
    ax.set_ylim(WIN[1], WIN[3])
    ax.set_aspect("equal")
    ax.set_title(title, loc="left", fontsize=10)
    ax.set_xlabel("x from the die's south-west corner (um)")
    ax.tick_params(labelsize=8)
    h = [Patch(fc=NEW, label="ID cells (Metal5)"), Patch(fc=LIGHT, label="other Metal5 on the drawing datatype")]
    if w["m5_dummy"]:
        h.append(Patch(fc=AMB, alpha=0.85, label=dummy_label))
    ax.legend(handles=h, loc="upper right", fontsize=7.5, frameon=True, framealpha=0.92, edgecolor="none")


def fig12(sub_w, out_w, fod, dr, pc, out):
    fig = plt.figure(figsize=(19.5, 7.4), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1.0, 1.0, 0.95, 1.35])
    nd = sum(v["shapes"] for v in fod["dummy"].values())
    viol = dr["with_violations"]
    nvac = len(dr["read_dummy_poly_or_metal"])
    vac_v = {k: v for k, v in viol.items() if k in dr["read_dummy_poly_or_metal"]}
    head = (f"The precheck checks a rewritten layout: {nd:,} dummy shapes are moved onto the drawing layers and three ID cells are redrawn.\n"
            f"Its {nvac} dummy-fill rules of Poly2 and metal therefore saw empty layers; on the submitted file the same deck reports "
            + ("no violation of them" if not vac_v else f"{sum(vac_v.values()):,} violations in {len(vac_v)} of them"))
    fig.suptitle(head, x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel("FGS.gds (a4ce95a3…) and the layout written by step 05 of the precheck (1.8.2 run of 12/10; the 1.8.3 run checks the same shapes, XOR 0 on 46 layers); "
                  "deck of precheck 1.8.3 run on the unmapped file inside its image", x=0.995, ha="right", fontsize=8, color=MUTED)
    boxes = {n: fod["id_cells"][n]["boxes_um"][0] for n in SHORT}

    ax = fig.add_subplot(gs[0])
    corner(ax, sub_w, boxes, "(a) submitted file, south-west corner, Metal5", "dummy Metal5 (81/4)")
    ax.set_ylabel("y (um)")
    ax = fig.add_subplot(gs[1])
    corner(ax, out_w, boxes, "(b) as checked: ID FFFFFFFF, dummy metal on 81/0", "")
    x = fod["xor"]["81/0"]
    ax.text(0.98, 0.03, f"difference to (a) on Metal5 after the datatype move:\n{x['xor_um2']:,.0f} um2 in {x['pieces']} pieces, "
            f"{x.get('outside_id_boxes_um2', 0):.0f} um2 outside the boxes\nall other layers: 0", transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color=INK2,
            bbox=dict(fc="white", ec="none", alpha=0.9, pad=2.0))

    # (c) nearest shapes around the boxes
    ax = fig.add_subplot(gs[2])
    groups = (("circuit metal\n(Metal1-5)", ("34/0", "36/0", "42/0", "46/0", "81/0"), NEW), ("dummy metal\n(datatype 4)", ("34/4", "36/4", "42/4", "46/4", "81/4"), AMB),
              ("COMP, implants,\ncontacts, vias", ("22/0", "31/0", "32/0", "33/0", "35/0", "38/0", "40/0", "41/0", "30/0"), REF))
    y, yt, yl = 0, [], []
    for name in ID3:
        rows = fod["near"][name]
        for label, keys, col in groups:
            ds = [rows[k]["min_distance_um"] for k in keys if k in rows and rows[k].get("min_distance_um") is not None and rows[k]["inside_um2"] == 0]
            ins = [k for k in keys if k in rows and rows[k]["inside_um2"] > 0]
            if ins:
                ax.text(0.15, y, "inside the box: " + ", ".join(ins), va="center", fontsize=8, color=BAD)
            elif ds:
                ax.barh(y, min(ds), height=0.62, color=col)
                ax.text(min(ds) + 0.15, y, f"{min(ds):.2f}", va="center", fontsize=8.5, color=INK)
            else:
                ax.text(0.15, y, "none within 10 um", va="center", fontsize=8, color=MUTED)
            yt.append(y)
            yl.append(label.replace("\n", " "))
            y += 1
        ax.text(-0.02, y - 2, SHORT[name], transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9, color=INK, rotation=90)
        y += 0.7
    ax.axvline(0.6, color=INK2, lw=0.9, ls=(0, (4, 2)))
    ax.axvline(2.0, color=INK2, lw=0.9, ls=(0, (1, 2)))
    ax.legend(handles=[Line2D([0], [0], color=INK2, lw=0.9, ls=(0, (4, 2)), label="widest metal spacing rule\nof the deck, 0.6 um (MT.2b)"),
                       Line2D([0], [0], color=INK2, lw=0.9, ls=(0, (1, 2)), label="dummy metal to circuit\nmetal, 2.0 um (DM.3)")],
              loc="upper right", fontsize=7.5, frameon=True, framealpha=0.92, edgecolor="none")
    ax.set_yticks(yt)
    ax.set_yticklabels(yl, fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 11)
    ax.set_xlabel("distance from the box to the nearest shape of FGS (um)")
    ax.set_title("(c) nothing of FGS lies in reach of any ID pattern", loc="left", fontsize=10)
    for k, sp in ax.spines.items():
        sp.set_visible(k == "bottom")
    ax.tick_params(axis="y", length=0, pad=16)
    com = fod["near"]["gf180mcu_ws_ip__qrcode_id"].get("22/4", {}).get("inside_um2", 0)
    ax.text(0.0, -0.105, f"Inside the QR box FGS has only dummy COMP ({com:,.0f} um2), under the metal.\nThe marker (north-east) is not changed by the flow.",
            transform=ax.transAxes, fontsize=8, color=INK2, va="top")

    # (d) the dummy rules
    ax = fig.add_subplot(gs[3])
    ax.set_axis_off()
    ax.set_title("(d) dummy-fill rules of the deck: precheck's view and the submitted file", loc="left", fontsize=10)
    rows = [("rules", "reads", "shapes in\nFGS", "shapes the\nprecheck saw", "rule\ncategories", "violations,\nsubmitted file")]
    shapes = {k: v["shapes"] for k, v in fod["dummy"].items()}
    order = (("DCF", "dummy COMP"), ("DPF", "dummy Poly2"), ("DM1", "dummy Metal1"), ("DM2", "dummy Metal2"), ("DM3", "dummy Metal3"), ("DM4", "dummy Metal4"), ("DM5", "dummy Metal5"),
             ("DE", "exclude layers"))
    lay = {"DCF": "22/4", "DPF": "30/4", "DM1": "34/4", "DM2": "36/4", "DM3": "42/4", "DM4": "46/4", "DM5": "81/4"}
    for g, label in order:
        cats = [k for k, v in dr["rules"].items() if v["group"] == g]
        nv = sum(dr["rules"][k]["violations"] for k in cats)
        n_fgs = f"{shapes[lay[g]]:,}" if lay.get(g) in shapes else ("65,300" if g == "DCF" else "")
        seen = "0" if lay.get(g) in shapes else ("same" if g in ("DCF", "DE") else "-")
        rows.append((f"{g}  ({label})", lay.get(g, "111/5, 152/5"), n_fgs, seen, str(len(cats)), f"{nv:,}"))
    xs = (0.0, 0.27, 0.40, 0.535, 0.715, 0.855)
    yy = 0.955
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            bad = i > 0 and ((j == 3 and cell == "0") or (j == 5 and cell != "0"))
            ax.text(xs[j], yy, cell, transform=ax.transAxes, fontsize=8.6 if i else 8.2, color=BAD if bad else (MUTED if i == 0 else INK), va="top",
                    fontweight="medium" if (i and j == 0) else "normal")
        yy -= 0.082 if i == 0 else 0.058
        if i == 0:
            ax.plot([0, 1], [yy + 0.012, yy + 0.012], transform=ax.transAxes, color=LIGHT, lw=1.0)
    yy -= 0.02
    lines = []
    for k, v in dr["rules"].items():
        if v["violations"]:
            d = ""
            if v.get("distance_min_um") is not None:
                d = f", {v['distance_min_um']:g} um" if v["distance_min_um"] == v["distance_max_um"] else f", {v['distance_min_um']:g}-{v['distance_max_um']:g} um"
            lines.append(f"{k}: {v['violations']:,}{d}  ({v['text'].split(':', 1)[-1].strip()[:74]})")
    if not lines:
        lines = ["No category of the run on the submitted file has a violation."]
    ax.text(0.0, yy, "\n".join(lines[:9]), transform=ax.transAxes, fontsize=7.9, color=INK2, va="top", linespacing=1.45)
    yy -= 0.047 * min(len(lines), 9) + 0.05
    nrows = len(dr["rulebook_rows_on_empty_layers_in_precheck"])
    libs = pc["libraries"]
    ncell = sum(v["cells_new"] for v in libs.values())
    ndiff = sum(len(v["differ"]) for v in libs.values())
    nchip = sum(v["chip_cells_of_this_library"] for v in libs.values())
    nboth = sum(v["chip"]["equal_both"] for v in libs.values())
    ax.text(0.0, yy, f"Rulebook rows whose only check ran on empty layers in the precheck: {nrows} (DPF {sum(1 for r in dr['rulebook_rows_on_empty_layers_in_precheck'] if r.startswith('DPF'))}, "
            f"DM {sum(1 for r in dr['rulebook_rows_on_empty_layers_in_precheck'] if r.startswith('DM'))}).\n"
            f"PDK cell libraries of precheck 1.8.2 and 1.8.3 (IO, 7-track, 9-track): {ncell:,} cells, {ndiff} differ in any layer.\n"
            f"FGS holds {nchip:,} of these cells; {nboth:,} equal both versions.",
            transform=ax.transAxes, fontsize=8.3, color=INK, va="top", linespacing=1.5)
    path = os.path.join(out, "gf180_fgs_12_checked_layout.png")
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def main():
    sub, flow, fod_p, dr_p, pc_p, cache, out = sys.argv[1:8]
    if os.path.exists(cache):
        c = json.load(open(cache))
    else:
        c = dict(submitted=window(sub), flow_out=window(flow))
        json.dump(c, open(cache, "w"))
    fig12(c["submitted"], c["flow_out"], json.load(open(fod_p)), json.load(open(dr_p)), json.load(open(pc_p)), out)


if __name__ == "__main__":
    main()
