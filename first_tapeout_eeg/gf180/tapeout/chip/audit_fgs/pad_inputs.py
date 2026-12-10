#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the input side of the digital pads from the IO library's Liberty file:
gf180mcu_fd_io__bi_24t PAD -> Y (with and without the Schmitt input, CS), delay and Y's edge time (10-90 %)
interpolated in the tables at the loads pad_nets.py found on Y (chip wire + the macro's pin, worst coupling),
and the library's limits on the pins (max_transition, max_capacitance).

usage: gf180/tools/venv310/bin/python -I pad_inputs.py IO.lib PAD_NETS.json
"""
import json, re, sys
import numpy as np
lib, pn = sys.argv[1], json.load(open(sys.argv[2]))
t = open(lib).read()
def block(text, start):
    i = text.index("{", start); d = 1; j = i + 1
    while d:
        c = text[j]
        d += (c == "{") - (c == "}")
        j += 1
    return text[i + 1:j - 1], j
u = re.search(r"time_unit\s*:\s*\"?(\w+)", t).group(1), re.findall(r"capacitive_load_unit\s*\(([^)]*)", t)
print("units", u, "| slew thresholds", re.findall(r"slew_(?:lower|upper)_threshold_pct_(?:rise|fall)\s*:\s*([\d.]+)", t), "| derate", re.findall(r"slew_derate_from_library\s*:\s*([\d.]+)", t))
cell, _ = block(t, t.index("cell (gf180mcu_fd_io__bi_24t)") if "cell (gf180mcu_fd_io__bi_24t)" in t else t.index('cell ("gf180mcu_fd_io__bi_24t")'))
m = re.search(r"pin\s*\(\s*\"?Y\"?\s*\)", cell)
pin, _ = block(cell, m.start())
print("Y attrs:", re.findall(r"^\s*(max_capacitance|max_transition|min_capacitance|function|direction)\s*:\s*([^;]+);", pin, re.M))
for name in ("A", "OE", "PAD", "IE", "CS", "SL", "PU", "PD", "PDRV0", "PDRV1"):
    mm = re.search(r"pin\s*\(\s*\"?%s\"?\s*\)" % name, cell)
    if mm:
        b, _ = block(cell, mm.start())
        print(" pin", name, re.findall(r"^\s*(capacitance|max_transition|max_capacitance|direction)\s*:\s*([^;]+);", b.split("timing")[0], re.M))
pos = 0
arcs = []
while True:
    mm = re.search(r"timing\s*\(\s*\)", pin[pos:])
    if not mm:
        break
    b, end = block(pin, pos + mm.start())
    pos = end
    rel = re.search(r"related_pin\s*:\s*\"?([^\";]+)", b).group(1)
    when = (re.search(r"when\s*:\s*\"([^\"]+)", b) or [None, ""])[1]
    tabs = {}
    for kind in ("cell_rise", "cell_fall", "rise_transition", "fall_transition"):
        k = re.search(kind + r"\s*\(", b)
        if not k:
            continue
        tb, _ = block(b, k.start())
        i1 = np.array([float(x) for x in re.search(r"index_1\s*\(\s*\"([^\"]+)", tb).group(1).split(",")])
        i2 = np.array([float(x) for x in re.search(r"index_2\s*\(\s*\"([^\"]+)", tb).group(1).split(",")])
        vals = np.array([[float(x) for x in row.split(",")] for row in re.findall(r"\"([^\"]+)\"", tb[tb.index("values"):])])
        tabs[kind] = (i1, i2, vals)
    arcs.append((rel, when, tabs))
print("arcs:", [(r, w) for r, w, _ in arcs])
def interp(tab, slew, load):
    i1, i2, v = tab
    col = np.array([np.interp(load, i2, v[i]) for i in range(len(i1))])
    return float(np.interp(slew, i1, col))
for rel, when, tabs in arcs:
    if rel != "PAD" or not tabs:
        continue
    i1, i2, _ = tabs["cell_rise"]
    print(f"-- PAD->Y when '{when}': index_1 (input slew) {i1.tolist()} index_2 (load pF) {i2.tolist()}")
    for net in ("CS_N", "SCLK", "MOSI", "RESET_N"):
        load = pn[net]["y_load_max_fF"] / 1000.0
        row = []
        for slew in (i1[0], 1.0, i1[-1]):
            row.append(f"in {slew:g} ns: delay {interp(tabs['cell_rise'], slew, load):.3f}/{interp(tabs['cell_fall'], slew, load):.3f}, Y slew {interp(tabs['rise_transition'], slew, load):.3f}/{interp(tabs['fall_transition'], slew, load):.3f}")
        print(f"   {net} {load * 1000:.1f} fF: " + " | ".join(row))
