#!/usr/bin/env python3
"""Figures of the audit of the outside GDS (FGS, 12/10): what differs from our r15 and how the changed pads stand
against the rules they were changed for. Drawn from the two GDS files and geom.py's geom.json.

usage: gf180/tools/venv310/bin/python -I figs.py OUTSIDE.gds R15.gds GEOM.json OUTDIR
       (-I: the GDS files are outside data; only our viz/vizstyle.py is imported, by its absolute path)
Writes OUTDIR/gf180_fgs_01_changes.png and gf180_fgs_02_pad_rules.png."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "viz")))
import vizstyle  # noqa: E402
from vizstyle import ACCENT, BAD, HAIR, INK, INK2, LIGHT, MUTED, WARN  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

import klayout.db as pya  # noqa: E402

M2, M3, V3, PAD = 36, 42, 40, 37
REF, NEW = "#94a3b8", ACCENT          # our r15 (the PDK pad) / the outside file
LABEL = "FGS (github.com/ymoriw/FT2026-EEG, 9 Dec 2026) against chip r15 (28 Nov 2026)"


def load(path):
    ly = pya.Layout()
    ly.read(path)
    return ly


def flat(ly, cell, layer):
    r = pya.Region()
    li = ly.find_layer(layer, 0)
    if li is not None:
        r.insert(cell.begin_shapes_rec(li))
    return r


def polys(region, u, clip=None):
    """Hole-free polygons (um) of a region, optionally clipped to a box (um)."""
    r = region.merged()
    if clip is not None:
        r = r & pya.Region(pya.Box(*[int(round(v / u)) for v in clip]))
    return [[(p.x * u, p.y * u) for p in t.each_point_hull()] for t in r.decompose_trapezoids_to_region().each()]


def draw(ax, region, u, clip, color, alpha=1.0, z=2):
    ax.add_collection(PolyCollection(polys(region, u, clip), facecolors=color, edgecolors="none", alpha=alpha, zorder=z))


def frame(ax, box, title):
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.grid(False)
    ax.set_title(title, fontsize=9.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(True)
    ax.tick_params(labelsize=7.5)


def fig_changes(A, B, G, out):
    u = A.dbu
    top = A.top_cells()[0]
    bb = top.dbbox()
    cmp15 = G["compare"]["r15"]
    bpa, bpb = G["bondpad"]["outside"]["cell"], G["bondpad"]["r15"]["cell"]
    trim_pair = next(k for k in cmp15["shape_differences"] if not k.startswith(bpa))
    ta, tb = trim_pair.split(" = ")
    dvdd_a = next(k for k, v in cmp15["name_map"].items() if v.endswith("__dvdd"))
    fig = plt.figure(figsize=(12.6, 8.6), layout="constrained")
    gs = fig.add_gridspec(2, 3, height_ratios=[1.0, 1.0], width_ratios=[1.0, 1.0, 1.0])
    fig.suptitle("What FGS changes in chip r15: the bond pad of all 72 pads, and five Metal2 ends in the 8 DVDD pads", x=0.01, ha="left",
                 fontsize=13, fontweight="medium")
    fig.supxlabel(LABEL, x=0.995, ha="right", fontsize=8, color=MUTED)
    # (a) the chip: pad openings by kind of change
    ax = fig.add_subplot(gs[0, 0:2])
    ax.add_patch(Rectangle((bb.left, bb.bottom), bb.width(), bb.height(), fc="#f8fafc", ec="#cbd5e1", lw=0.8, zorder=1))
    li = A.find_layer(PAD, 0)
    it = top.begin_shapes_rec(li)
    n_all = n_dvdd = 0
    while not it.at_end():
        box = it.shape().bbox().transformed(it.trans())
        names = [e.inst().cell.name for e in it.path()]
        if not any("fd_io__" in n or n.startswith("FG2E_") for n in names):     # the seal ring's own opening
            it.next()
            continue
        is_dvdd = dvdd_a in names
        n_all += 1
        n_dvdd += is_dvdd
        ax.add_patch(Rectangle((box.left * u, box.bottom * u), box.width() * u, box.height() * u, fc=WARN if is_dvdd else NEW, ec="none", zorder=3))
        it.next()
    same = cmp15["identical_pairs"]
    ax.text((bb.left + bb.right) / 2, (bb.bottom + bb.top) / 2,
            f"core, macros, routing, fill, seal ring and pad ring placement:\nidentical to r15\n\n{same} of {cmp15['pairs']} cell pairs identical\n(own shapes and placements of children compared exactly)",
            ha="center", va="center", fontsize=9, color=INK2, linespacing=1.5)
    frame(ax, (bb.left - 60, bb.bottom - 60, bb.right + 60, bb.top + 60), f"Chip {bb.width():g} × {bb.height():g} µm: the {n_all} pad openings (drawn 60 × 60 µm)")
    ax.set_xlabel("x (µm)")
    ax.set_ylabel("y (µm)")
    ax.legend(handles=[Patch(fc=NEW, label=f"bond pad replaced by {bpa} ({n_all - n_dvdd} pads)"),
                       Patch(fc=WARN, label=f"the same, and the clamp's Metal2 ends cut by 50 nm ({n_dvdd} DVDD pads)")],
              loc="upper center", bbox_to_anchor=(0.5, -0.13), ncols=2, fontsize=8.5)
    # (b) (c) Metal3 and Via3 of the bond pad, lower left corner
    clip = (0.0, 0.0, 15.0, 15.0)
    for col, (ly, name, tag, c) in enumerate(((B, bpb, "r15: the PDK's bond pad", REF), (A, bpa, "FGS: the replaced bond pad", NEW))):
        ax = fig.add_subplot(gs[1, col])
        cell = ly.cell(name)
        draw(ax, flat(ly, cell, M3), u, clip, c, alpha=0.55)
        draw(ax, flat(ly, cell, V3), u, clip, INK, z=3)
        o = flat(ly, cell, PAD).bbox()
        ax.add_patch(Rectangle((o.left * u, o.bottom * u), o.width() * u, o.height() * u, fc="none", ec=BAD, lw=1.2, ls=(0, (4, 2)), zorder=4))
        m = G["bondpad"]["outside" if ly is A else "r15"]
        slot = min(float(k) for k in m["metal"]["Metal3"]["slot_widths"])
        line = min(float(k) for k in m["metal"]["Metal3"]["line_widths"])
        frame(ax, clip, f"{tag}, lower left corner\nMetal3 lines {line:g} µm, slots {slot:g} µm: {m['metal']['Metal3']['coverage_pct']} % of the opening covered")
        ax.set_xlabel("x in the pad cell (µm)")
        if col == 0:
            ax.set_ylabel("y in the pad cell (µm)")
        ax.legend(handles=[Patch(fc=c, alpha=0.55, label="Metal3"), Patch(fc=INK, label="Via3 (0.26 µm)"),
                           Line2D([], [], color=BAD, lw=1.2, ls=(0, (4, 2)), label="pad opening")], loc="upper center", bbox_to_anchor=(0.5, -0.16),
                  ncols=3, fontsize=8)
    # (d) the Metal2 ends of the DVDD pad's clamp (in the clamp cell's own coordinates)
    ax = fig.add_subplot(gs[1, 2])
    ra, rb = flat(A, A.cell(ta), M2), flat(B, B.cell(tb), M2)
    gone = (rb - ra).merged()
    first = min((p.bbox() for p in gone.each()), key=lambda b: b.left)
    clip = (first.left * u - 0.45, first.bottom * u - 0.3, first.right * u + 0.45, first.bottom * u + 0.75)
    draw(ax, ra, u, clip, NEW, alpha=0.55)
    draw(ax, gone, u, clip, BAD, alpha=0.9, z=3)
    frame(ax, clip, f"DVDD pad, NMOS clamp: Metal2 strip ends cut back in FGS\n{gone.count()} ends per pad, each by {first.height() * u * 1e3:.0f} nm "
                    f"({gone.area() * u * u:.3f} µm² per pad); no via within 0.3 µm")
    ax.set_aspect("auto")
    ax.set_xlabel("x in the clamp cell (µm)")
    ax.set_ylabel("y in the clamp cell (µm)")
    d19 = G["pad19"]
    key = next(k for k in d19 if k.endswith("__dvdd"))
    ax.text(0.03, 0.97, f"pad opening to this Metal2 (another net than the pad's):\n{d19[key]['r15']['Metal2']:.3f} µm in r15, {d19[key]['outside']['Metal2']:.3f} µm in FGS",
            transform=ax.transAxes, fontsize=8.5, color=INK2, va="top", linespacing=1.5)
    ax.legend(handles=[Patch(fc=NEW, alpha=0.55, label="Metal2 in FGS"), Patch(fc=BAD, alpha=0.9, label="Metal2 of r15 removed in FGS")],
              loc="upper center", bbox_to_anchor=(0.5, -0.16), ncols=2, fontsize=8)
    # top right: the list of what differs
    ax = fig.add_subplot(gs[0, 2])
    ax.axis("off")
    lines = [("Cells of FGS under another name", INK, "medium")]
    for a, b in cmp15["name_map"].items():
        lines.append((f"{a}\n   = {b}  (× {G['placements'].get(a, '?')})", INK2, "normal"))
    lines.append(("", INK, "normal"))
    lines.append(("Cell pairs whose shapes differ (per placement)", INK, "medium"))
    both = dict(cmp15["shape_differences"])
    both.update({k: v["layers_differ"] for k, v in cmp15["flattened_pairs"].items()})
    for k, d in both.items():
        lines.append((k.replace(" = ", "\n   = "), INK2, "normal"))
        for lay, v in d.items():
            lines.append((f"   {lay.split(' ')[-1]}: −{v['removed_um2']:g} +{v['added_um2']:g} µm²", MUTED, "normal"))
    y = 1.0
    for text, color, weight in lines:
        ax.text(0.0, y, text, transform=ax.transAxes, fontsize=7.6, color=color, fontweight=weight, va="top", family="Menlo" if weight == "normal" and text else None)
        y -= 0.036 * (1 + text.count("\n")) + 0.008
    path = os.path.join(out, "gf180_fgs_01_changes.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_rules(G, out):
    bp, d19 = G["bondpad"], G["pad19"]
    fig, axes = plt.subplots(1, 4, figsize=(12.6, 4.5), layout="constrained", gridspec_kw=dict(width_ratios=[1, 1, 1, 1.9]))
    fig.suptitle("The changed pads against the rules they were changed for: the slot rule is met, the via rules of the same section are not, PAD.19a is still unmet",
                 x=0.01, ha="left", fontsize=12, fontweight="medium")
    fig.supxlabel(LABEL, x=0.995, ha="right", fontsize=8, color=MUTED)

    def bars(ax, vals, title, limit, limit_text, fmt="{:g}", log=False, ok_above=True):
        x = [0, 1]
        ax.bar(x, vals, width=0.55, color=[REF, NEW], zorder=3)
        for xi, v in zip(x, vals):
            ax.text(xi, v * (1.06 if log else 1) + (0 if log else 0.012), fmt.format(v), ha="center", va="bottom", fontsize=9, color=INK)
        ax.axhline(limit, color=BAD, lw=1.0, ls=(0, (4, 2)), zorder=4)
        ax.text(0.02, 0.985, "dashed: " + limit_text, transform=ax.transAxes, fontsize=8, color=BAD, va="top", ha="left")
        ax.set_xticks(x, ["r15\n(PDK pad)", "FGS"])
        ax.set_title(title, fontsize=9.5)
        ax.set_xlim(-0.5, 1.5)
        if log:
            ax.set_yscale("log")
        ax.grid(axis="x", visible=False)

    slot = [min(float(k) for k in bp[t]["metal"]["Metal3"]["slot_widths"]) for t in ("r15", "outside")]
    bars(axes[0], slot, "Narrowest Metal3 slot (µm)", 1.0, "CUP.3, slot ≥ 1 µm", fmt="{:.1f}")
    axes[0].set_ylim(0, 1.45)
    under = [bp[t]["via"]["Via4"]["touch_opening"] for t in ("r15", "outside")]
    bars(axes[1], under, "Via4 under the pad opening (per pad)", 1.0, "CUP.5, no top via under the opening", fmt="{:,}", log=True)
    axes[1].set_ylim(0.5, 60000)
    arr = [bp[t]["via"]["Via4"]["largest_array"] for t in ("r15", "outside")]
    bars(axes[2], arr, "Largest Via4 array (vias)", 9, "CUP.7c, arrays ≤ 3 × 3 vias", fmt="{:,}", log=True)
    axes[2].set_ylim(0.5, 6000)
    ax = axes[3]
    kinds = sorted(d19, key=lambda k: ("asig" not in k, "bi_" not in k, "dvss" not in k))
    xs, labels = [], []
    w = 0.19
    for i, k in enumerate(kinds):
        for j, (m, t) in enumerate((("Metal1", "r15"), ("Metal1", "outside"), ("Metal2", "r15"), ("Metal2", "outside"))):
            v = d19[k][t][m]
            x = i + (j - 1.5) * w + (0.03 if j >= 2 else -0.03)
            ax.bar(x, v, width=w * 0.92, color=REF if t == "r15" else NEW, zorder=3)
            ax.text(x, v + 0.15, f"{v:.3f}", ha="center", va="bottom", fontsize=7.5, color=INK, rotation=90, zorder=5)
        xs += [i - 0.22, i + 0.22]
        labels += ["Metal1", "Metal2"]
    ax.axhline(6.0, color=BAD, lw=1.0, ls=(0, (4, 2)), zorder=4)
    ax.text(0.01, 0.985, "dashed: PAD.19a, ≥ 6 µm (wedge bonding, pad without CUP)", transform=ax.transAxes, fontsize=8, color=BAD, va="top", ha="left")
    ax.set_xticks(xs, labels, fontsize=7.5)
    ax.set_ylim(0, 13.5)
    ax.set_title("Pad opening to metal of another net, by pad cell (µm)", fontsize=9.5)
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Patch(fc=REF, label="r15 (PDK pad cells)"), Patch(fc=NEW, label="FGS")], loc="upper right", bbox_to_anchor=(1.0, 0.94),
              fontsize=8.5, ncols=2)
    sec = ax.secondary_xaxis(location=-0.085)
    sec.set_xticks(range(len(kinds)), [k.split("__")[-1] for k in kinds], fontsize=9, color=INK2)
    sec.tick_params(length=0)
    sec.spines["bottom"].set_visible(False)
    path = os.path.join(out, "gf180_fgs_02_pad_rules.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def main():
    p_a, p_b, p_g, out = sys.argv[1:5]
    os.makedirs(out, exist_ok=True)
    vizstyle.apply()
    G = json.load(open(p_g))
    A, B = load(p_a), load(p_b)
    print(fig_changes(A, B, G, out))
    print(fig_rules(G, out))


if __name__ == "__main__":
    main()
