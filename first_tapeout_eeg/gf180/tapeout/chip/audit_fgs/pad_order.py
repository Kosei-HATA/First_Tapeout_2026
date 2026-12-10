#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the IO pads of a chip GDS in the order of the organizers' slot definition
(slot_1x0p5.yaml of the project template: sides S, E, N, W with their pad lists), and whether the power and
ground pad cells (dvdd, dvss) sit at the template's power positions. Writes the pads (side, centre, kind, cell).

usage: gf180/tools/venv310/bin/python -I pad_order.py CHIP.gds slot_1x0p5.yaml pad_coordinates.csv OUT_pads.json
"""
import sys, re, json, csv
import klayout.db as kdb
gds, slot, padcsv, outjson = sys.argv[1:5]
ly = kdb.Layout(); ly.read(gds)
pr = ly.cell("padring"); dbu = ly.dbu
top = ly.cell("chip_top")
tr = [i.trans for i in top.each_inst() if i.cell.name == "padring"][0]
die = top.dbbox()
pads = []
for inst in pr.each_inst():
    n = inst.cell.name
    if "__fill" in n or "cor" in n.lower(): continue
    b = inst.bbox().transformed(tr).to_dtype(dbu)
    if not any(k in n for k in ("asig", "bi_24t", "dvss", "dvdd", "FG2E_b5a0")): continue
    kind = "dvdd" if ("dvdd" in n or n.startswith("FG2E_b5a0")) else "dvss" if "dvss" in n else "asig" if "asig" in n else "bi" if "bi_" in n else n
    cx, cy = b.center().x, b.center().y
    side = min((cy - die.bottom, "S"), (die.right - cx, "E"), (die.top - cy, "N"), (cx - die.left, "W"))[1]
    pads.append((side, cx, cy, kind, n))
order = {"S": lambda p: p[1], "E": lambda p: p[2], "N": lambda p: p[1], "W": lambda p: p[2]}
txt = open(slot).read()
tmpl = {}
for side, key in (("S", "PAD_SOUTH"), ("E", "PAD_EAST"), ("N", "PAD_NORTH"), ("W", "PAD_WEST")):
    body = re.search(key + r":\s*\[(.*?)\]\s*(?:\n\n|\Z)", txt, re.S).group(1)
    names = [x.strip().strip('"').replace("\\\\", "") for x in body.split(",") if x.strip()]
    tmpl[side] = names
sig = {}
for row in csv.DictReader(open(padcsv)):
    sig[(round(float(row.get("x", row.get("x_um", 0))), 0), round(float(row.get("y", row.get("y_um", 0))), 0))] = row
print("csv columns:", list(row.keys()))
ok = True
for side in "SENW":
    ps = sorted([p for p in pads if p[0] == side], key=order[side])
    t = tmpl[side]
    print(f"{side}: FGS {len(ps)} pads, template {len(t)}")
    line = []
    for i, (p, name) in enumerate(zip(ps, t)):
        tk = "dvss" if "vss" in name else "dvdd" if "vdd" in name else "sig"
        fk = p[3] if p[3] in ("dvss", "dvdd") else "sig"
        if tk != fk: ok = False
        line.append(f"{i}:{name.split('.')[0]}={p[3]}" + ("" if tk == fk else " <<MISMATCH"))
    print("   " + "  ".join(line))
print("power and ground pads at the template's positions:", ok, "| total", len(pads), {k: sum(1 for p in pads if p[3] == k) for k in ("dvdd", "dvss", "asig", "bi")})
json.dump([dict(side=p[0], x=p[1], y=p[2], kind=p[3], cell=p[4]) for p in pads], open(outjson, "w"), indent=0)
