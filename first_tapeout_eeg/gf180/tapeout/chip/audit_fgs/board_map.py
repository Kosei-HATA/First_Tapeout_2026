#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the default breakout board's bond fingers (board_pads.py) against the
chip's pads (pad_order.py) and our pad table: finger number (S west to east, E south to north, N east to west,
W north to south), the board's net and pin function, the pad cell's kind, our signal. Counts the fingers whose
ground tie or VDD naming does not match the pad cell there.

usage: gf180/tools/venv310/bin/python -I board_map.py OUT_board.json OUT_pads.json pad_coordinates.csv OUT_map.json
"""
import json, csv, re, sys, collections
board = [r for r in json.load(open(sys.argv[1])) if r["pad"].isdigit() and int(r["pad"]) <= 72]
board = {int(r["pad"]): r for r in board}
pads = json.load(open(sys.argv[2]))
sig = {}
for row in csv.DictReader(open(sys.argv[3])):
    sig[(round(float(row["bond_x_um"])), round(float(row["bond_y_um"])))] = row
def near(p):
    best = min(sig, key=lambda k: (k[0] - p["x"]) ** 2 + (k[1] - p["y"]) ** 2)
    return sig[best], ((best[0] - p["x"]) ** 2 + (best[1] - p["y"]) ** 2) ** 0.5
order = sorted([p for p in pads if p["side"] == "S"], key=lambda p: p["x"]) + sorted([p for p in pads if p["side"] == "E"], key=lambda p: p["y"]) + \
        sorted([p for p in pads if p["side"] == "N"], key=lambda p: -p["x"]) + sorted([p for p in pads if p["side"] == "W"], key=lambda p: -p["y"])
bad = 0
rows = []
for i, p in enumerate(order, 1):
    b = board[i]; row, dist = near(p)
    gnd = b["net"] == "GND"
    flag = ""
    if gnd != (p["kind"] == "dvss"): flag = "<< GND tie mismatch"; bad += 1
    if ("vdd" in (b["fn"] or "").lower()) != (p["kind"] == "dvdd"): flag += "<< VDD mismatch"; bad += 1
    rows.append((i, p["side"], b["net"], b["fn"], p["kind"], row["signal"], row["inst"], round(dist, 1), flag))
for r in rows: print(r)
print("mismatches:", bad, "| board nets with 'vdd':", sorted({r[2] for r in rows if 'vdd' in (r[3] or '').lower()}))
json.dump(rows, open(sys.argv[4], "w"))
