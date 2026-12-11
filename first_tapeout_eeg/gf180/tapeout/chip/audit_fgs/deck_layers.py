#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): layers of the GDS that the PDK's KLayout DRC deck never reads,
and the surroundings of the alignment marker that the organizers' flow leaves untouched.

1. The deck declares every layer it reads in generic_layers.rb (extract_single_layer_from_design.call(:name, L, D)).
   Every layer/datatype pair of the GDS that is not in that table is listed with its number of polygons, paths,
   boxes and texts, its area, and the cells that hold most of it. A mask layer among them would be geometry no
   rule of the deck can see.
2. The marker cell (gf180mcu_ws_ip__marker, Metal1..5): per level its pieces, area, overlap with any other metal of
   the same level, and the distance to the nearest circuit metal and dummy metal outside the cell.

Self-test: a polygon planted on an undeclared pair must be listed; a declared pair must not be.

usage: gf180/tools/venv310/bin/python -I deck_layers.py GDS GENERIC_LAYERS.rb OUT.json
"""
import collections
import json
import re
import sys

import klayout.db as kdb

METALS = (("Metal1", 34), ("Metal2", 36), ("Metal3", 42), ("Metal4", 46), ("Metal5", 81))
MARKER = "gf180mcu_ws_ip__marker"
REACH_UM = 20.0


def declared(path):
    out = {}
    for m in re.finditer(r"extract_single_layer_from_design\.call\(:(\w+),\s*(\d+),\s*(\d+)\)", open(path).read()):
        out[(int(m.group(2)), int(m.group(3)))] = m.group(1)
    return out


def unread(ly, top, table):
    rows = []
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        key = (info.layer, info.datatype)
        if key in table:
            continue
        kinds = collections.Counter()
        cells = collections.Counter()
        it = top.begin_shapes_rec(li)
        while not it.at_end():
            s = it.shape()
            kinds["text" if s.is_text() else "polygon"] += 1
            cells[ly.cell(it.cell_index()).name] += 1
            it.next()
        if not kinds:
            continue
        area = kdb.Region(top.begin_shapes_rec(li)).merged().area() * ly.dbu * ly.dbu if kinds["polygon"] else 0.0
        rows.append(dict(layer=f"{key[0]}/{key[1]}", polygons=kinds["polygon"], texts=kinds["text"], area_um2=round(area, 1), cells=cells.most_common(4)))
    return sorted(rows, key=lambda r: [int(v) for v in r["layer"].split("/")])


def marker(ly, top):
    dbu = ly.dbu
    cell = ly.cell(MARKER)
    if cell is None:
        return None
    out = {}
    for name, layer in METALS:
        own = kdb.Region()
        for dt in (0, 4):
            li = ly.find_layer(layer, dt)
            if li is None:
                continue
            it = top.begin_shapes_rec(li)
            it.unselect_all_cells()
            it.select_cells([cell.cell_index()])
            own += kdb.Region(it)
        own.merge()
        rest = {}
        for tag, dt in (("circuit", 0), ("dummy", 4)):
            li = ly.find_layer(layer, dt)
            r = kdb.Region()
            if li is not None:
                it = top.begin_shapes_rec(li)
                it.unselect_cells([cell.cell_index()])
                r = kdb.Region(it)
                r = r & kdb.Region(own.bbox().enlarged(int(REACH_UM / dbu) + 1000, int(REACH_UM / dbu) + 1000))
                r.merge()
            rest[tag] = r
        row = dict(pieces=own.count(), area_um2=round(own.area() * dbu * dbu, 1),
                   bbox_um=[own.bbox().left * dbu, own.bbox().bottom * dbu, own.bbox().right * dbu, own.bbox().top * dbu])
        for tag, r in rest.items():
            row[f"overlap_with_{tag}_um2"] = round((own & r).area() * dbu * dbu, 3)
            ep = own.separation_check(r, int(REACH_UM / dbu), False, kdb.Region.Euclidian, None, None, None)
            d = [e.distance() * dbu for e in ep.each()]
            row[f"nearest_{tag}_um"] = round(min(d), 3) if d else None
        out[name] = row
    return out


def selftest(table):
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("t")
    free = next(k for k in ((250, 9), (251, 9), (252, 9)) if k not in table)
    top.shapes(ly.layer(*free)).insert(kdb.Box(0, 0, 1000, 1000))
    top.shapes(ly.layer(22, 0)).insert(kdb.Box(0, 0, 1000, 1000))
    rows = unread(ly, top, table)
    return dict(planted=f"{free[0]}/{free[1]}", listed=[r["layer"] for r in rows], ok=[r["layer"] for r in rows] == [f"{free[0]}/{free[1]}"])


def main():
    gds, table_path, out = sys.argv[1:4]
    table = declared(table_path)
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.cell("chip_top")
    present = sorted((ly.get_info(li).layer, ly.get_info(li).datatype) for li in ly.layer_indexes())
    rep = dict(gds=gds, deck_pairs=len(table), gds_pairs=len(present), read_and_present=sum(1 for k in present if k in table),
               unread=unread(ly, top, table), marker=marker(ly, top), reach_um=REACH_UM, selftest=selftest(table))
    json.dump(rep, open(out, "w"), indent=1)
    print(f"deck declares {rep['deck_pairs']} layer/datatype pairs; the GDS holds {rep['gds_pairs']}, of which {rep['read_and_present']} are read")
    for r in rep["unread"]:
        print(f"   not read: {r['layer']:>7}  polygons {r['polygons']:>6}  texts {r['texts']:>6}  area {r['area_um2']:>12,.1f} um2  {r['cells'][:3]}")
    if rep["marker"]:
        for n, r in rep["marker"].items():
            print(f"   marker {n}: {r}")
    print("SELFTEST", "ok" if rep["selftest"]["ok"] else "FAILED", rep["selftest"])


if __name__ == "__main__":
    main()
