#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the pads and nets of the organizers' default chip-on-board breakout
(a .kicad_pcb of the wire-bonded-PCB repository): every footprint's pads with their nets, the nets that tie
several bond fingers together (ground), and the single-finger nets. The board file is outside data: read only
as text.

usage: gf180/tools/venv310/bin/python -I board_pads.py BOARD.kicad_pcb OUT_board.json
"""
import re, sys, collections
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
# split into footprints by scanning parentheses
def blocks(t, key):
    out, i = [], 0
    while True:
        i = t.find("(" + key + " ", i)
        if i < 0: break
        d, j = 0, i
        while True:
            c = t[j]
            if c == "(": d += 1
            elif c == ")":
                d -= 1
                if d == 0: break
            j += 1
        out.append(t[i:j + 1]); i = j + 1
    return out
fps = blocks(t, "footprint")
print("footprints:", len(fps))
for fp in fps:
    name = re.match(r'\(footprint "([^"]*)"', fp).group(1)
    ref = re.search(r'\(property "Reference" "([^"]*)"', fp)
    at = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', fp)
    pads = blocks(fp, "pad")
    nets = collections.Counter()
    for p in pads:
        m = re.search(r'\(net \d+ "([^"]*)"\)', p)
        nets[m.group(1) if m else "(none)"] += 1
    print(f"  {ref.group(1) if ref else '?':8s} {name[:50]:50s} at {at.groups() if at else None} pads {len(pads)} nets {len(nets)}: {dict(nets.most_common(6))}")
print("----")
u = [fp for fp in fps if "padring" in fp[:120]][0]
pads = blocks(u, "pad")
print(pads[0][:700].replace("\n", " ").replace("\t", ""))
import json
rows = []
for p in pads:
    num = re.match(r'\(pad "([^"]*)" (\S+) (\S+)', p)
    at = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', p)
    net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', p)
    pf = re.search(r'\(pinfunction "([^"]*)"\)', p)
    rows.append(dict(pad=num.group(1), kind=num.group(2), x=float(at.group(1)), y=float(at.group(2)), net=net.group(1) if net else None, fn=pf.group(1) if pf else None))
nets = collections.defaultdict(list)
for r in rows: nets[r["net"]].append(r["pad"])
print("pads", len(rows), "| nets:", len(nets))
for n, ps in sorted(nets.items(), key=lambda kv: -len(kv[1])):
    if len(ps) > 1 or n is None: print("  net", n, "pads", ps)
print("single-pad nets:", sum(1 for ps in nets.values() if len(ps) == 1))
print("sample rows:", rows[:4])
json.dump(rows, open(sys.argv[2], "w"))
