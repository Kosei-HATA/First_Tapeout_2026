#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the whole chip, flat, layer by layer, against r15: XOR of every layer
(tiled), independent of the cell-by-cell comparison of geom.py, and the texts (layer, string, position). For each
layer with a difference: its area, the number of pieces, and whether every piece lies inside a pad cell (the
instances of the IO cells under `padring`).

usage: gf180/tools/venv310/bin/python -I xor_flat.py R15.gds FGS.gds OUT.json"""
import json
import sys
import time

import klayout.db as kdb


def texts(ly, top):
    out = set()
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        it = top.begin_shapes_rec(li)
        it.shape_flags = kdb.Shapes.STexts
        while not it.at_end():
            t = it.shape().text.transformed(it.trans())
            out.add((info.layer, info.datatype, t.string, t.x, t.y))
            it.next()
    return out


def main():
    a, b, outpath = sys.argv[1:4]
    la, lb = kdb.Layout(), kdb.Layout()
    la.read(a)
    lb.read(b)
    ta, tb = la.cell("chip_top"), lb.cell("chip_top")
    assert la.dbu == lb.dbu
    dbu = la.dbu
    pads = kdb.Region()
    # the 72 IO pad cells only, by name (the PDK's names, a prefixed copy of them, or FGS's renamed DVDD pad); the
    # seal ring's box is the whole die and must not be in this region (it was in the first version: the "outside"
    # area was then 0 by construction)
    npads = 0
    for inst in lb.cell("padring").each_inst():
        if any(k in inst.cell.name for k in ("__asig_5p0", "__bi_24t", "__dvss", "__dvdd", "FG2E_b5a0")):
            pads.insert(inst.bbox())
            npads += 1
    # padring's place in chip_top
    for inst in tb.each_inst():
        if inst.cell.name == "padring":
            pads = pads.transformed(inst.trans)
    pads = pads.merged()
    layers = sorted({(la.get_info(i).layer, la.get_info(i).datatype) for i in la.layer_indexes()} |
                    {(lb.get_info(i).layer, lb.get_info(i).datatype) for i in lb.layer_indexes()})
    res = {"dbu": dbu, "pad_cells": npads, "pad_region_um2": round(pads.area() * dbu * dbu, 1),
           "die_um2": round(tb.bbox().area() * dbu * dbu, 1), "layers": {}}
    print("pad cells:", npads, "| their boxes cover", res["pad_region_um2"], "um2 of the die's", res["die_um2"])
    for l, d in layers:
        t = time.time()
        ia, ib = la.find_layer(l, d), lb.find_layer(l, d)
        if ia is None or ib is None:
            res["layers"][f"{l}/{d}"] = "only in one file"
            continue
        tp = kdb.TilingProcessor()
        tp.input("a", la, ta.cell_index(), ia)
        tp.input("b", lb, tb.cell_index(), ib)
        out = kdb.Region()
        tp.output("o", out)
        tp.queue("_output(o, a ^ b)")
        tp.tile_size(400.0, 400.0)
        tp.threads = 8
        tp.dbu = dbu
        tp.execute(f"xor {l}/{d}")
        out = out.merged()
        r = dict(xor_um2=round(out.area() * dbu * dbu, 4), pieces=out.count())
        if not out.is_empty():
            outside = out - pads
            r["outside_pad_cells_um2"] = round(outside.area() * dbu * dbu, 4)
            r["bbox_um"] = str(out.bbox().to_dtype(dbu))
        res["layers"][f"{l}/{d}"] = r
        print(f"{l}/{d}: {r} ({time.time() - t:.0f} s)", flush=True)
    xa, xb = texts(la, ta), texts(lb, tb)
    res["texts"] = dict(r15=len(xa), fgs=len(xb), only_r15=len(xa - xb), only_fgs=len(xb - xa))
    print("texts:", res["texts"])
    json.dump(res, open(outpath, "w"), indent=1)
    print("XOR_FLAT_DONE", outpath)


if __name__ == "__main__":
    main()
