#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): which net each wide metal place of new_rules_183.py is on.

new_rules_183.py lists the places where a 30 x 30 um square fits into a metal level (the rulebook's reading of
MSLOT.1). Its own net names come from a metal-only extraction that joins Metal4 and Metal5 through the Via4 on
FuseTop, i.e. through the MIM capacitors, so they are not used. Here the extraction of soft_connect.py is used
(Via4 on FuseTop joins Metal5 to the MIM top plate only), and a net is named by the pads it reaches.

For every listed place: the point at the centre of the largest part into which the square fits is probed on
the place's metal level; the result is "pad net <signals>" or "no pad (cell ...)". The JSON is updated in
place (key pad_net) and a summary by net is printed.

usage: gf180/tools/venv310/bin/python -I slot_nets.py CHIP.gds NEW_RULES.json BOARD_MAP.json WIRE_GEOM.json
"""
import json
import os
import re
import sys

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soft_connect as S  # noqa: E402

LAYER = dict(Metal1="m1", Metal2="m2", Metal3="m3", Metal4="m4", Metal5="m5")
LIMIT = 30.0


def main():
    gds, rulespath, mappath, geompath = sys.argv[1:5]
    sig = {int(r[0]): re.sub(r" \(\d\)$", "", str(r[5])) for r in json.load(open(mappath))}
    pads_mm = dict(json.load(open(geompath))["geometry"])["pads"]
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    dbu = ly.dbu
    centre = top.bbox().center()
    x1, R = S.extract(ly, top)
    padkey = {}
    for b in S.openings(ly, top):
        c = b.center()
        key, _, _ = S.ident(x1, R["m5"], c, dbu)
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        padkey.setdefault(key, set()).add(sig[f] if d < 0.01 else "?")
    res = json.load(open(rulespath))
    d = int(round(LIMIT / 2 / dbu))
    summary = {}
    for n, row in res["layers"].items():
        li = ly.find_layer(*S.L[LAYER[n]])
        for x in row.get("manual_list", []):
            b = kdb.Box(*[int(round(v / dbu)) for v in x["bbox_um"]])
            r = kdb.Region(top.begin_shapes_rec_touching(li, b))
            r.merge()
            core = (r & kdb.Region(b)).sized(0, -(d - 1), 2).sized(-(d - 1), 0, 2)
            p = max(core.each(), key=lambda q: q.area())
            c = S.inner_point(p)
            key, name, cell = S.ident(x1, R[LAYER[n]], c, dbu)
            x["pad_net"] = ("pad net " + " + ".join(sorted(padkey[key]))) if key in padkey else f"no pad (cell {cell})"
            x["probe_um"] = [round(c.x * dbu, 2), round(c.y * dbu, 2)]
            k = (n, x["kind"], x["pad_net"])
            s = summary.setdefault(k, dict(places=0, area_um2=0.0, largest_via_free_square_um=0.0))
            s["places"] += 1
            s["area_um2"] = round(s["area_um2"] + x["area_um2"], 1)
            s["largest_via_free_square_um"] = max(s["largest_via_free_square_um"], x["largest_via_free_square_um"])
    res["manual_by_net"] = [dict(layer=k[0], kind=k[1], net=k[2], **v) for k, v in sorted(summary.items())]
    json.dump(res, open(rulespath, "w"), indent=1)
    for r in res["manual_by_net"]:
        print(f"{r['layer']}  {r['kind']:32s} {r['net']:34s} places {r['places']:3d}  area {r['area_um2']:10.1f} um2  largest via-free square {r['largest_via_free_square_um']} um")


if __name__ == "__main__":
    main()
