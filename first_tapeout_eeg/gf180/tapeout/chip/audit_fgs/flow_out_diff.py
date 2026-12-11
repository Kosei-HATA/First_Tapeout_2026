#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): what the organizers' flow does to the layout before it checks it.

The precheck does not check the submitted file itself. Its first step (read_layout.py) moves the dummy-fill
datatypes of Poly2 and Metal1..5 (30/4, 34/4, 36/4, 42/4, 46/4, 81/4) onto the drawing datatypes, and its fifth
step (generate_id.py) clears four cells of the template (QR code, shuttle ID, project ID, alignment marker) and
writes them anew on Metal1..5. Density, antenna, Magic DRC and KLayout DRC then read that layout.

This script takes the submitted GDS and the layout the flow wrote, and reports

  dummy      the shapes and area on each dummy datatype of the submitted file (what the first step moves)
  id_cells   the four cells: instances, boxes (against the boxes generate_id.py asserts), layers and area before
             and after
  xor        per layer of the flow's output: XOR against the submitted file with the same datatype move applied;
             the area of the difference and how much of it lies outside the four boxes (must be 0)
  near       per box and layer: shapes of the submitted file that do not belong to the four cells and lie inside
             the box or within MARGIN um of it, with the smallest distance to the box
  cells      cell names only in one of the two files

Self-test (synthetic layouts): a dummy shape moved by the mapping gives no difference; a drawing shape moved by
5 nm gives a difference outside the boxes; a foreign shape 1 um from a box is found with distance 1.0.

usage: gf180/tools/venv310/bin/python -I flow_out_diff.py SUBMITTED.gds FLOW_OUT.gds OUT.json
"""
import json
import sys
import time

import klayout.db as kdb

MAP = {(30, 4): (30, 0), (34, 4): (34, 0), (36, 4): (36, 0), (42, 4): (42, 0), (46, 4): (46, 0), (81, 4): (81, 0)}
ID_CELLS = ["gf180mcu_ws_ip__qrcode_id", "gf180mcu_ws_ip__shuttle_id", "gf180mcu_ws_ip__project_id", "gf180mcu_ws_ip__marker"]
MARGIN = 10.0
TOP = "chip_top"


def expected_boxes(w, h):
    return {"gf180mcu_ws_ip__qrcode_id": (26, 26, 168.8, 168.8), "gf180mcu_ws_ip__shuttle_id": (26, 175.6, 85.5, 371.1),
            "gf180mcu_ws_ip__project_id": (175.6, 26, 371.1, 85.5), "gf180mcu_ws_ip__marker": (w - 36 - 245, h - 36 - 245, w - 36, h - 36)}


def layer_set(ly):
    return {(ly.get_info(i).layer, ly.get_info(i).datatype): i for i in ly.layer_indexes()}


def id_boxes(ly, top):
    """{cell name: (count, [DBox in top coordinates], parents)} for the four cells"""
    out = {}
    for name in ID_CELLS:
        c = ly.cell(name)
        if c is None:
            out[name] = (0, [], [])
            continue
        boxes, parents = [], []
        it = kdb.RecursiveInstanceIterator(ly, top)
        it.targets = [c.cell_index()]
        while not it.at_end():
            t = it.trans() * it.inst_trans()
            boxes.append(c.bbox().transformed(t).to_dtype(ly.dbu))
            parents.append(it.current_inst_element().inst().parent_cell.name)
            it.next()
        out[name] = (len(boxes), boxes, parents)
    return out


def cell_layers(ly, cell):
    out = {}
    if cell is None:
        return out
    for (l, d), li in sorted(layer_set(ly).items()):
        r = kdb.Region(cell.begin_shapes_rec(li))
        if not r.is_empty():
            out[f"{l}/{d}"] = round(r.merged().area() * ly.dbu * ly.dbu, 3)
    return out


def xor_layer(la, ta, lb, tb, ia_list, ib, dbu, threads=4):
    tp = kdb.TilingProcessor()
    names = []
    for k, ia in enumerate(ia_list):
        tp.input(f"a{k}", la, ta.cell_index(), ia)
        names.append(f"a{k}")
    out = kdb.Region()
    tp.output("o", out)
    a_expr = " + ".join(names) if names else None
    if ib is not None:
        tp.input("b", lb, tb.cell_index(), ib)
        tp.queue(f"_output(o, ({a_expr}) ^ b)" if a_expr else "_output(o, b)")
    else:
        tp.queue(f"_output(o, {a_expr})")
    tp.tile_size(400.0, 400.0)
    tp.threads = threads
    tp.dbu = dbu
    tp.execute("xor")
    return out.merged()


def near(ly, top, box_um, skip_cells):
    """shapes not in the skipped cells inside or within MARGIN of the box, per layer"""
    dbu = ly.dbu
    box = kdb.DBox(*box_um).to_itype(dbu)
    search = box.enlarged(int(round(MARGIN / dbu)), int(round(MARGIN / dbu)))
    breg = kdb.Region(box)
    rows = {}
    for (l, d), li in sorted(layer_set(ly).items()):
        it = kdb.RecursiveShapeIterator(ly, top, li, search)
        it.unselect_cells(skip_cells)
        it.shape_flags = kdb.Shapes.SRegions
        r = kdb.Region(it)
        r = r & kdb.Region(search)
        if r.is_empty():
            continue
        inside = r & breg
        row = dict(shapes=r.count(), inside_um2=round(inside.area() * dbu * dbu, 3))
        outside = r - breg
        if not outside.is_empty():
            ep = breg.separation_check(outside, int(round((MARGIN + 1) / dbu)), False, kdb.Region.Euclidian, None, None, None)
            ds = [e.distance() * dbu for e in ep.each()]
            row["min_distance_um"] = round(min(ds), 3) if ds else None
        if not inside.is_empty():
            row["min_distance_um"] = 0.0
        rows[f"{l}/{d}"] = row
    return rows


def measure(sub_path, out_path):
    la, lb = kdb.Layout(), kdb.Layout()
    la.read(sub_path)
    lb.read(out_path)
    ta, tb = la.cell(TOP), lb.cell(TOP)
    assert abs(la.dbu - lb.dbu) < 1e-12
    dbu = la.dbu
    LA, LB = layer_set(la), layer_set(lb)
    w, h = ta.dbbox().width(), ta.dbbox().height()
    res = dict(submitted=sub_path, flow_out=out_path, die_um=[w, h], top_origin_um=[ta.dbbox().left, ta.dbbox().bottom])

    res["dummy"] = {}
    for (l, d) in sorted(MAP):
        if (l, d) in LA:
            r = kdb.Region(ta.begin_shapes_rec(LA[(l, d)]))
            res["dummy"][f"{l}/{d}"] = dict(shapes=r.count(), area_um2=round(r.merged().area() * dbu * dbu, 1), still_in_flow_out=(l, d) in LB and not kdb.Region(tb.begin_shapes_rec(LB[(l, d)])).is_empty())
    print("dummy datatypes the first step moves:", res["dummy"], flush=True)

    exp = expected_boxes(w, h)
    ba, bb = id_boxes(la, ta), id_boxes(lb, tb)
    res["id_cells"] = {}
    boxes = kdb.Region()
    for name in ID_CELLS:
        n, bx, parents = ba[name]
        row = dict(instances=n, parents=parents, boxes_um=[[b.left, b.bottom, b.right, b.top] for b in bx], expected_um=list(exp[name]),
                   box_as_expected=n == 1 and all(abs(x - y) < 1e-6 for x, y in zip([bx[0].left, bx[0].bottom, bx[0].right, bx[0].top], exp[name])),
                   layers_submitted=cell_layers(la, la.cell(name)), layers_flow_out=cell_layers(lb, lb.cell(name)), instances_flow_out=bb[name][0])
        res["id_cells"][name] = row
        for b in bx:
            boxes.insert(b.to_itype(dbu))
        print(name, {k: row[k] for k in ("instances", "parents", "boxes_um", "box_as_expected")}, flush=True)
        print("    submitted:", row["layers_submitted"])
        print("    flow out :", row["layers_flow_out"], flush=True)
    boxes = boxes.merged()

    res["xor"] = {}
    targets = sorted(set(LB) | {k for k in LA if k not in MAP})
    for (l, d) in targets:
        t = time.time()
        ia = [LA[(l, d)]] if (l, d) in LA else []
        ia += [LA[src] for src, dst in MAP.items() if dst == (l, d) and src in LA]
        x = xor_layer(la, ta, lb, tb, ia, LB.get((l, d)), dbu)
        row = dict(xor_um2=round(x.area() * dbu * dbu, 4), pieces=x.count(), merged_from=[f"{s[0]}/{s[1]}" for s, dst in MAP.items() if dst == (l, d) and s in LA])
        if not x.is_empty():
            row["outside_id_boxes_um2"] = round((x - boxes).area() * dbu * dbu, 4)
            row["bbox_um"] = str(x.bbox().to_dtype(dbu))
        res["xor"][f"{l}/{d}"] = row
        print(f"xor {l}/{d}: {row} ({time.time() - t:.0f} s)", flush=True)
    res["xor_layers_with_difference"] = [k for k, v in res["xor"].items() if v["xor_um2"] > 0]
    res["xor_outside_id_boxes_um2"] = round(sum(v.get("outside_id_boxes_um2", 0) for v in res["xor"].values()), 4)

    skip = [la.cell(n).cell_index() for n in ID_CELLS if la.cell(n) is not None]
    res["near"] = {}
    for name in ID_CELLS:
        for b in res["id_cells"][name]["boxes_um"]:
            rows = near(la, ta, b, skip)
            res["near"][name] = rows
            print("near", name, rows, flush=True)

    ca, cb = {c.name for c in la.each_cell()}, {c.name for c in lb.each_cell()}
    res["cells"] = dict(submitted=len(ca), flow_out=len(cb), only_submitted=sorted(ca - cb), only_flow_out=sorted(cb - ca))
    print("cells:", res["cells"])
    return res


def selftest(tmp):
    um = 1000

    def make(path, move=0, mapped=False, foreign=False):
        ly = kdb.Layout()
        ly.dbu = 0.001
        top = ly.create_cell(TOP)
        top.shapes(ly.layer(0, 0)).insert(kdb.Box(0, 0, 1000 * um, 800 * um))
        for name, (x0, y0, x1, y1) in expected_boxes(1000, 800).items():
            c = ly.create_cell(name)
            c.shapes(ly.layer(0, 0)).insert(kdb.DBox(0, 0, x1 - x0, y1 - y0).to_itype(ly.dbu))
            c.shapes(ly.layer(81, 0)).insert(kdb.DBox(1, 1, 5, 5 if not mapped else 9).to_itype(ly.dbu))
            top.insert(kdb.DCellInstArray(c.cell_index(), kdb.DTrans(kdb.DVector(x0, y0))))
        top.shapes(ly.layer(34, 0)).insert(kdb.Box(500 * um + move, 500 * um, 510 * um + move, 510 * um))
        top.shapes(ly.layer(34, 0 if mapped else 4)).insert(kdb.Box(600 * um, 500 * um, 602 * um, 502 * um))
        if foreign:
            top.shapes(ly.layer(36, 0)).insert(kdb.DBox(169.8, 50, 172, 52).to_itype(ly.dbu))
        ly.write(path)

    make(tmp + "_a.gds", foreign=True)
    make(tmp + "_b.gds", mapped=True, foreign=True)
    make(tmp + "_c.gds", move=5, mapped=True, foreign=True)
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        r1 = measure(tmp + "_a.gds", tmp + "_b.gds")
        r2 = measure(tmp + "_a.gds", tmp + "_c.gds")
    t = dict(mapped_dummy_no_difference=r1["xor"]["34/0"]["xor_um2"] == 0,
             id_change_inside_boxes=r1["xor"]["81/0"]["xor_um2"] > 0 and r1["xor_outside_id_boxes_um2"] == 0,
             moved_5nm_found_outside=r2["xor_outside_id_boxes_um2"] > 0,
             foreign_shape_at_1um=r1["near"]["gf180mcu_ws_ip__qrcode_id"].get("36/0", {}).get("min_distance_um") == 1.0,
             boxes_as_expected=all(v["box_as_expected"] for v in r1["id_cells"].values()))
    t["ok"] = all(t.values())
    return t


def main():
    sub, out, outpath = sys.argv[1:4]
    res = measure(sub, out)
    res["selftest"] = selftest(outpath + ".selftest")
    json.dump(res, open(outpath, "w"), indent=1)
    print("layers with a difference:", res["xor_layers_with_difference"], "| outside the four boxes:", res["xor_outside_id_boxes_um2"], "um2")
    print("self-test:", res["selftest"])
    print("FLOW_OUT_DIFF_DONE", outpath)


if __name__ == "__main__":
    main()
