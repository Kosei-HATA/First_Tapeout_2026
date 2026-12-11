#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): the PDK cells inside the chip against two versions of the PDK's cell
libraries (the ones in the precheck 1.8.2 and 1.8.3 images, copied out of the local images).

  libraries   for every cell name present in both versions of a library: XOR of the cell, flattened, layer by
              layer. Reported: the cells that differ, with the layers and the area of the difference.
  chip        for every cell of the chip whose name is a cell of the new library: XOR of the chip's cell
              against the new library's cell (and against the old one). Reported: how many of the chip's
              library cells equal the new version, the old version, both or neither, with the layers.

GDS files are outside data and are only read. Self-test: a cell with one rectangle moved by 5 nm must be
reported as different on that layer, and an untouched cell as equal.

usage: gf180/tools/venv310/bin/python -I pdk_cells_diff.py CHIP.gds OUT.json NAME=OLD.gds,NEW.gds [NAME=OLD.gds,NEW.gds ...]
"""
import json
import sys

import klayout.db as kdb


def load(path):
    ly = kdb.Layout()
    ly.read(path)
    return ly


def layers(ly):
    return {(ly.get_info(li).layer, ly.get_info(li).datatype): li for li in ly.layer_indexes()}


def flat(ly, cell, li):
    r = kdb.Region()
    if li is not None:
        r.insert(cell.begin_shapes_rec(li))
    r.merge()
    return r


def xor_cells(la, ca, lb, cb):
    """{layer: area in um2} of the XOR of two cells (flattened), empty if equal"""
    A, B = layers(la), layers(lb)
    out = {}
    for ld in sorted(set(A) | set(B)):
        ra, rb = flat(la, ca, A.get(ld)), flat(lb, cb, B.get(ld))
        if ra.is_empty() and rb.is_empty():
            continue
        if abs(la.dbu - lb.dbu) > 1e-12:
            raise SystemExit("different database units")
        x = ra ^ rb
        if not x.is_empty():
            out[f"{ld[0]}/{ld[1]}"] = round(x.area() * la.dbu * la.dbu, 4)
    return out


def texts(ly, cell):
    out = set()
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        it = cell.begin_shapes_rec(li)
        it.shape_flags = kdb.Shapes.STexts
        while not it.at_end():
            t = it.shape().text.transformed(it.trans())
            out.add((info.layer, info.datatype, t.string, t.x, t.y))
            it.next()
    return out


def selftest():
    ly1, ly2 = kdb.Layout(), kdb.Layout()
    for ly, dx in ((ly1, 0), (ly2, 5)):
        ly.dbu = 0.001
        c = ly.create_cell("A")
        c.shapes(ly.layer(34, 0)).insert(kdb.Box(0, 0, 1000, 1000))
        c.shapes(ly.layer(36, 0)).insert(kdb.Box(dx, 0, 1000 + dx, 1000))
        d = ly.create_cell("B")
        d.shapes(ly.layer(34, 0)).insert(kdb.Box(0, 0, 500, 500))
    xa = xor_cells(ly1, ly1.cell("A"), ly2, ly2.cell("A"))
    xb = xor_cells(ly1, ly1.cell("B"), ly2, ly2.cell("B"))
    return dict(moved_5nm_found=list(xa) == ["36/0"], untouched_equal=xb == {}, ok=list(xa) == ["36/0"] and xb == {})


def main():
    chip_path, outpath = sys.argv[1:3]
    chip = load(chip_path)
    chip_cells = {c.name: c for c in chip.each_cell()}
    res = dict(chip=chip_path, libraries={}, selftest=selftest())
    for spec in sys.argv[3:]:
        name, paths = spec.split("=")
        old_p, new_p = paths.split(",")
        old, new = load(old_p), load(new_p)
        oc = {c.name: c for c in old.each_cell()}
        nc = {c.name: c for c in new.each_cell()}
        lib = dict(cells_old=len(oc), cells_new=len(nc), only_old=sorted(set(oc) - set(nc)), only_new=sorted(set(nc) - set(oc)), differ={}, texts_differ=[])
        for n in sorted(set(oc) & set(nc)):
            x = xor_cells(old, oc[n], new, nc[n])
            if x:
                lib["differ"][n] = x
            if texts(old, oc[n]) != texts(new, nc[n]):
                lib["texts_differ"].append(n)
        used = sorted(n for n in chip_cells if n in nc)
        rows = dict(equal_both=0, equal_new_only=[], equal_old_only=[], equal_neither={})
        for n in used:
            xn = xor_cells(chip, chip_cells[n], new, nc[n])
            xo = xor_cells(chip, chip_cells[n], old, oc[n]) if n in oc else {"-": 0}
            if not xn and not xo:
                rows["equal_both"] += 1
            elif not xn:
                rows["equal_new_only"].append(n)
            elif not xo:
                rows["equal_old_only"].append(dict(cell=n, against_new=xn))
            else:
                rows["equal_neither"][n] = dict(against_new=xn, against_old=xo)
        lib["chip_cells_of_this_library"] = len(used)
        lib["chip"] = rows
        res["libraries"][name] = lib
        print(f"{name}: {len(oc)} cells old, {len(nc)} new; only old {len(lib['only_old'])}, only new {len(lib['only_new'])}; differ {len(lib['differ'])}; texts differ {len(lib['texts_differ'])}")
        for n, x in list(lib["differ"].items())[:40]:
            print("   differs:", n, x)
        print(f"   chip: {len(used)} cells of this library; equal to both {rows['equal_both']}, to the new only {len(rows['equal_new_only'])}, "
              f"to the old only {len(rows['equal_old_only'])}, to neither {len(rows['equal_neither'])}")
        for r in rows["equal_old_only"][:30]:
            print("   chip equals the old version only:", r["cell"], r["against_new"])
        for n, r in list(rows["equal_neither"].items())[:30]:
            print("   chip equals neither:", n, "against new", r["against_new"], "| against old", r["against_old"])
    json.dump(res, open(outpath, "w"), indent=1)
    print("self-test:", res["selftest"])


if __name__ == "__main__":
    main()
