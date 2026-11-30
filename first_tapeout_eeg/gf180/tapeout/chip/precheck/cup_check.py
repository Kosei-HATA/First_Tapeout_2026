#!/usr/bin/env python3
"""Where the chip meets the circuit-under-pad rules (CUP), which the precheck leaves out.

The wafer.space template and precheck run the PDK DRC with decks "all,-antenna,-density,-cup"
(template librelane/config.yaml: "disable CUP for now"; precheck v1.8.1's resolved.json), and so
does gf180lay.drc(). This script runs the CUP deck alone on a chip GDS and shows:

1. every CUP violation, mapped to chip coordinates, and whether it lies inside a Bondpad_5LM
   instance (the PDK's bond pad, inside the IO cells), with the spacings found;
2. which layers lie under each pad opening (PAD 37/0): CUP rules are for pads with circuits under
   them (GF180MCU DRM 9.3: ball bonding or bumps); a pad with no COMP / Poly2 / Nwell / Metal1 under
   its opening is a plain pad (DRM 9.2), for which the manual gives no slot rule;
3. the chip's Bondpad_5LM against the same cell in other IO libraries (XOR per layer), e.g. the
   template's PDK and the one inside the precheck image.

usage: venv310/bin/python cup_check.py CHIP.gds OUTDIR [IO_LIB.gds ...]
(gf180lay.drc runs KLayout in the template's nix shell; the rest uses the klayout module)
"""
import collections
import os
import re
import sys
import xml.etree.ElementTree as ET

import klayout.db as db

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "layout"))
import gf180lay as g  # noqa: E402

PAD_CELL = "Bondpad_5LM"
UNDER = {"COMP": (22, 0), "Poly2": (30, 0), "Nwell": (21, 0), "Metal1": (34, 0), "Metal2": (36, 0),
         "Metal3": (42, 0), "Metal4": (46, 0), "Metal5": (81, 0), "COMP_dummy": (22, 4), "Poly2_dummy": (30, 4)}


def placements(top, cell):
    """chip-coordinate transformations of every instance of cell under top"""
    if cell.cell_index() == top.cell_index():
        return [db.DCplxTrans()]
    out, it = [], top.begin_instances_rec()
    while not it.at_end():
        if it.inst_cell().cell_index() == cell.cell_index():
            out.append(it.dtrans() * it.inst_dtrans())
        it.next()
    return out


def cup_violations(ly, top, rep):
    """{rule: n} as reported (per cell), the violations placed in the chip, inside / outside a pad,
    and the edge-pair spacings"""
    pad = ly.cell(PAD_CELL)
    pads = [t * pad.dbbox() for t in placements(top, pad)]
    reported, inside, outside, dist, cache = collections.Counter(), 0, [], collections.Counter(), {}
    for item in ET.parse(rep).getroot().iter("item"):
        rule, cell = item.find("category").text.strip("'"), item.find("cell").text
        reported[rule] += 1
        if cell not in cache:
            cache[cell] = placements(top, ly.cell(cell))
        for v in item.iter("value"):
            x = list(map(float, re.findall(r"-?\d+(?:\.\d+)?", v.text.split(":", 1)[1])))
            e1, e2 = db.DEdge(x[0], x[1], x[2], x[3]), db.DEdge(x[4], x[5], x[6], x[7])
            bb = db.DBox(min(x[0::2]), min(x[1::2]), max(x[0::2]), max(x[1::2]))
            for t in cache[cell]:
                dist[(rule, round(e1.distance_abs(e2.p1), 3))] += 1
                if any(p.contains((t * bb).center()) for p in pads):
                    inside += 1
                else:
                    outside.append((rule, cell, str(t * bb)))
    return reported, len(pads), inside, outside, dist


def under_pads(ly, top):
    """{layer: number of pads with that layer under the pad opening}"""
    pad, li_pad = ly.cell(PAD_CELL), ly.find_layer(37, 0)
    seen = collections.Counter()
    for t in placements(top, pad):
        b = t * pad.dbbox()
        ib = b.to_itype(ly.dbu)
        opening = db.Region(top.begin_shapes_rec_overlapping(li_pad, ib)) & db.Region(ib)
        for name, (ln, dt) in UNDER.items():
            li = ly.find_layer(ln, dt)
            if li is not None and not (db.Region(top.begin_shapes_rec_overlapping(li, ib)) & opening).is_empty():
                seen[name] += 1
    return seen


def cell_layers(path, name):
    ly = db.Layout()
    ly.read(path)
    c = ly.cell(name)
    return {(ly.get_info(li).layer, ly.get_info(li).datatype): db.Region(c.begin_shapes_rec(li)).merged()
            for li in ly.layer_indexes() if not c.bbox_per_layer(li).empty()}


def main():
    gds, outdir, libs = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3:]
    counts = g.drc(gds, "chip_top", outdir, decks="cup")
    print("CUP deck alone:", counts or "clean")
    ly = db.Layout()
    ly.read(gds)
    top = ly.cell("chip_top")
    rep = os.path.join(outdir, "chip_top.lyrdb")
    reported, npads, inside, outside, dist = cup_violations(ly, top, rep)
    print(f"reported (per cell): {dict(reported)}; {PAD_CELL} instances: {npads}")
    print(f"placed in the chip: {inside} inside a {PAD_CELL}, {len(outside)} outside {outside[:5]}")
    print("spacings (rule, um): count:", dict(sorted(dist.items())))
    print("layers under the pad openings (pads with it):", dict(under_pads(ly, top)) or "none")
    chip_pad = cell_layers(gds, PAD_CELL)
    for lib in libs:
        other = cell_layers(lib, PAD_CELL)
        xor = {k: (chip_pad.get(k, db.Region()) ^ other.get(k, db.Region())).area() for k in set(chip_pad) | set(other)}
        print(f"{PAD_CELL} chip vs {lib}: {len(xor)} layers, XOR area {sum(xor.values())}")


if __name__ == "__main__":
    main()
