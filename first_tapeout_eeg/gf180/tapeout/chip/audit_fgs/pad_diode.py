#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the forward current of the analog supply pads' upper ESD diodes.

In the extracted netlist every analog pad cell (asig_5p0) has a p+/n-well diode from its pad to DVDD (the pad
ring's n-well rail): the three AVDD pads together A = 1800 um2, P = 1272 um (erc_netlist.py, item 5). With AVDD
above DVDD these diodes are forward biased. This script gives their current against AVDD - DVDD with the PDK's
model (diode_pd2nw_06v0, typical), at three temperatures.

usage: gf180/tools/venv310/bin/python -I pad_diode.py OUTDIR      (writes OUTDIR/pad_diode.json)
"""
import json
import os
import subprocess
import sys

PDK = os.path.expanduser("~/.ciel/ciel/gf180mcu/versions/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7/gf180mcuD")
MODELS = os.path.join(PDK, "libs.tech", "ngspice")
AREA, PERIM, PADS = 600e-12, 424e-6, 3          # one pad's diode, as extracted; three AVDD pads
TEMPS = (27, 60, 85)
V = [round(0.01 * i, 2) for i in range(0, 81)]


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    res = {"area_m2": AREA, "perimeter_m": PERIM, "pads": PADS, "v": V, "i_a": {}}
    for tc in TEMPS:
        deck = ["* forward current of the AVDD pads' p+/n-well diodes into DVDD", f".include {MODELS}/design.ngspice",
                f".lib {MODELS}/sm141064.ngspice typical", f".lib {MODELS}/sm141064.ngspice diode_typical", f".temp {tc}",
                "VA a 0 0", f"D1 a 0 diode_pd2nw_06v0 area={AREA} pj={PERIM} m={PADS}", ".control", "dc VA 0 0.8 0.01",
                "wrdata iv.txt -i(VA)", ".endc", ".end"]
        open(os.path.join(out, "d.spice"), "w").write("\n".join(deck) + "\n")
        run = subprocess.run(["ngspice", "-b", "d.spice"], cwd=out, capture_output=True, text=True)
        rows = [ln.split() for ln in open(os.path.join(out, "iv.txt")) if ln.strip()]
        if len(rows) != len(V):
            sys.exit(f"ngspice gave {len(rows)} points at {tc} C\n{run.stdout[-800:]}{run.stderr[-800:]}")
        res["i_a"][str(tc)] = [float(r[1]) for r in rows]
    json.dump(res, open(os.path.join(out, "pad_diode.json"), "w"))
    for tc in TEMPS:
        print(f"{tc} C: " + ", ".join(f"{v:.2f} V {res['i_a'][str(tc)][V.index(v)]:.3g} A" for v in (0.10, 0.13, 0.15, 0.33, 0.43, 0.48, 0.60, 0.70)))


if __name__ == "__main__":
    main()
