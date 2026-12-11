#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): the PDK deck's dummy-fill rules on the submitted file itself.

The precheck moves the dummy datatypes of Poly2 and Metal1..5 onto the drawing datatypes before any check
(flow_out_diff.py), so the deck's rules that read the dummy datatypes saw empty layers there. This script reads the
report of the same deck run on the unmapped GDS (run inside the precheck image:
  klayout -b -zz -r .../drc/gf180mcu.drc -rd input=FGS.gds -rd topcell=chip_top -rd report=dummy_raw.lyrdb
          -rd decks=dummy,dummy_exclude -rd variant=gf180mcuD -rd workers=1 -rd threads=2)
and writes, per rule: the text, the number of violations, and for the rules with violations the cells and the
places (boxes in um, a sample), plus the list of rules that the run executed (from its log).

PRECHECK.json (drc.klayout.json of a precheck run) gives the same categories as the precheck recorded them;
RULES.json (drm_cover.json) gives the rulebook rows these categories were counted for.

usage: gf180/tools/venv310/bin/python -I dummy_raw.py DUMMY_RAW.lyrdb DUMMY_RAW.log PRECHECK_DRC.json DRM_COVER.json OUT.json
"""
import collections
import json
import re
import sys

import klayout.db as kdb  # noqa: F401  (binds the geometry classes the report values use)
import klayout.rdb as rdb

DUMMY_LAYER = {"DPF": "30/4", "DM1": "34/4", "DM2": "36/4", "DM3": "42/4", "DM4": "46/4", "DM5": "81/4", "DM6": "53/4", "DCF": "22/4", "DE": "111/5, 152/5"}


def group(name):
    m = re.match(r"(DPF|DCF|DE|DM\d)", name)
    return m.group(1) if m else "other"


def main():
    lyrdb, log, pre_json, cover_json, outpath = sys.argv[1:6]
    r = rdb.ReportDatabase("x")
    r.load(lyrdb)
    executed = re.findall(r"Executing rule (\S+)", open(log, errors="replace").read())
    pre = json.load(open(pre_json))
    cover = json.load(open(cover_json))["rules"]
    counted = {}
    for row in cover:
        for cat in row["evaluated_by"]:
            counted.setdefault(cat, []).append(row["id"])
    rules = {}
    for cat in r.each_category():
        name = cat.name()
        row = dict(text=cat.description, violations=cat.num_items(), group=group(name), reads=DUMMY_LAYER.get(group(name), ""),
                   in_precheck_record=name in pre, precheck_count=pre.get(name), rulebook_rows=counted.get(name, []))
        if cat.num_items():
            cells, boxes = collections.Counter(), []
            for item in r.each_item_per_category(cat.rdb_id()):
                cells[r.cell_by_id(item.cell_id()).name()] += 1
                if len(boxes) < 400:
                    for v in item.each_value():
                        b = None
                        if v.is_edge_pair():
                            b = v.edge_pair().bbox()
                        elif v.is_polygon():
                            b = v.polygon().bbox()
                        elif v.is_box():
                            b = v.box()
                        elif v.is_edge():
                            b = v.edge().bbox()
                        if b is not None:
                            row.setdefault("distances_um", [])
                            if v.is_edge_pair():
                                row["distances_um"].append(round(v.edge_pair().distance(), 4))
                            boxes.append([round(b.left, 3), round(b.bottom, 3), round(b.right, 3), round(b.top, 3)])
            row["cells"] = dict(cells)
            row["boxes_um"] = boxes
            if row.get("distances_um"):
                d = row["distances_um"]
                row["distance_min_um"], row["distance_max_um"] = min(d), max(d)
                row["distances_um"] = sorted(collections.Counter(d).items())[:12]
        rules[name] = row
    vac = [k for k, v in rules.items() if v["group"] in ("DPF", "DM1", "DM2", "DM3", "DM4", "DM5", "DM6")]
    res = dict(lyrdb=lyrdb, executed=executed, rules=rules,
               categories=len(rules), with_violations={k: v["violations"] for k, v in rules.items() if v["violations"]},
               read_dummy_poly_or_metal=sorted(vac),
               rulebook_rows_on_empty_layers_in_precheck=sorted({rid for k in vac for rid in rules[k]["rulebook_rows"]}),
               not_in_precheck_record=sorted(k for k, v in rules.items() if not v["in_precheck_record"]))
    json.dump(res, open(outpath, "w"), indent=1)
    print("rules executed:", len(executed), "| categories in the report:", len(rules))
    print("categories reading dummy Poly2 or dummy metal (empty layers in the precheck):", len(vac))
    print("rulebook rows counted for them:", len(res["rulebook_rows_on_empty_layers_in_precheck"]), res["rulebook_rows_on_empty_layers_in_precheck"])
    print("categories not in the precheck's record:", res["not_in_precheck_record"])
    print("with violations on the unmapped file:", res["with_violations"])
    for k, v in rules.items():
        if v["violations"]:
            print("  ", k, "|", v["text"][:110], "|", v["violations"], "| cells", dict(list(v["cells"].items())[:5]), "| distances", v.get("distance_min_um"), "..", v.get("distance_max_um"))


if __name__ == "__main__":
    main()
