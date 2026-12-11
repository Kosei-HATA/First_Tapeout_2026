#!/usr/bin/env python3
"""Audit of an outside GDS (12/12, FGS): the remaining single supply vias inside the analog blocks (item B6).

supply_cut.py found the groups of devices that hang on one via and gave currents and voltage drops for the large ones
(OTA1, the AFE booster cells, the bias block's mirror). The other single vias carry small bias currents and were left
without values. This script gives each of them its design current (from the schematics: the bias block's unit of
31.25 uA and the mirror ratios), the current against the via's and the wire's DC values of the tech LEF, and the
voltage drop behind the via with supply_cut.py's own network solve (drop_behind: the via, the straight narrow wire
behind it cut at its vias, every other shape one node: a lower bound, as there). The design is only read.

One of them is above the via's value: the ground ends of the 62 load resistors of the quantizer's 31 preamplifiers
(and the two NMOS of the preamplifiers' bias) leave through one Via3.

Places (PLACES below): (net, x, y) of the via: (design current mA, the kind of contacts it leaves through, what, source).
Two entries on one via (different kinds of contacts) are given positions 1 nm apart; the solve takes one kind at a time,
so their drops are separate solutions (the drop over the shared via adds: printed as "with the other current").

Checks (exit 1 if one fails): the groups, their contacts and their minimum cuts are those of the stored supply_cut.json;
the two OTA1 drops solved here again are the stored ones; every place is a single via that the pads do not reach around
and has contacts of its kind behind it.

usage: gf180/tools/venv310/bin/python -I supply_cut_more.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json SUPPLY_CUT.json OUT.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_cut as SCUT  # noqa: E402
kdb = SCUT.kdb

UNIT = 31.25e-3                                  # mA: the bias block's unit current (eeg_bias.spice)
Q_TAIL = 31 * 2 * UNIT / 8                       # 31 comparators, two preamp tails W8/L2 x1 each on a diode W8/L2 x8 carrying one unit
PLACES = {
    ("AVSS", 2295.04, 1737.44): (Q_TAIL, "Poly2", "quantizer: ground ends of the 62 preamp load resistors",
                                 "eeg_quantizer.spice: XTA, XTB (W8/L2 x1) mirror XQP (W8/L2 x8, one unit); 31 x 2 x 31.25 / 8 uA"),
    ("AVSS", 2295.041, 1737.44): (2 * UNIT, "n+ diffusion", "quantizer: the preamp bias NMOS (diode and mirror)", "eeg_quantizer.spice: XQD, XQM, one unit each"),
    ("AVDD", 2795.04, 1773.48): (UNIT, "p+ diffusion", "quantizer: the preamp bias PMOS diode", "eeg_quantizer.spice: XQP, one unit"),
    ("AVDD", 2793.44, 1315.94): (2 * 26e-3 + 2 * UNIT / 3, "p+ diffusion", "ADC OTA2: PMOS loads and the CMFB mirror",
                                 "eeg_adc_otas.spice: tail W10/L1 x2 at 26 uA per finger; CMFB tails W10/L2 x1 each on a diode x3 carrying one unit"),
    ("AVSS", 1459.04, 1126.12): (2 * 21e-3, "n+ diffusion", "AFE CMFB: the two tails", "eeg_bias.spice: each CMFB tail W10/L2 x2 carries about 21 uA"),
    ("AVDD", 1479.04, 1096.2): (2 * 21e-3, "p+ diffusion", "AFE CMFB mirror (with the offset DAC's logic and the trim inverters, no DC current)",
                                "the CMFB's 42 uA, spread by the solve over all p+ contacts behind the via (a rough split: the logic takes no DC current)"),
    ("AVDD", 2355.1, 532.44): (0.010, "Poly2", "bias block: the supply end of the cascode bias divider", "eeg_bias.spice: about 10 uA"),
    ("AVDD", 2935.04, 979.92): (31 * 0.234e-3 / 10, "p+ diffusion", "DAC2: the PMOS current sources", "eeg_dac2.spice: 31 units W1/L20 x1 on a diode x10 carrying 234 nA"),
    ("AVSS", 2935.84, 970.4): (31 * 0.234e-3 / 10, "n+ diffusion", "DAC2: the NMOS current sources", "eeg_dac2.spice: 31 units W1/L20 x1 on a diode x10 carrying 234 nA"),
}
SHARED = {(("AVSS", 2295.04, 1737.44), ("AVSS", 2295.041, 1737.44))}
WIRE_LIMIT_MA_UM = SCUT.METAL_LIMIT_MA_UM


def main():
    path, boardpath, geompath, cutpath, outpath = sys.argv[1:6]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    pads_mm = json.load(open(geompath))["geometry"]["pads"]
    sig = {r[0]: r[5] for r in json.load(open(boardpath))}
    centre, dbu = top.bbox().center(), ly.dbu

    def sig_of_point(c):
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        return sig.get(f, "?") if d <= 0.01 else "?"

    drops = {k: (v[0], v[1]) for k, v in PLACES.items()} | dict(SCUT.DROPS)
    res = SCUT.measure(ly, top, sig_of_point, drops=drops)
    old = json.load(open(cutpath))["nets"]
    ok = True
    out = dict(input=path, via_limit_mA=SCUT.VIA_LIMIT_MA, metal_limit_mA_per_um=WIRE_LIMIT_MA_UM, places=[])
    for net in ("AVDD", "AVSS"):
        key = lambda r: (r["group"], r["device_contacts"], r["min_cut_vias"])  # noqa: E731
        same = sorted(map(key, res[net]["rows"])) == sorted(map(key, old[net]["rows"]))
        print(net, "groups, contacts and minimum cuts as in the stored run:", "same" if same else "DIFFERENT")
        ok &= same
        byxy = {(round(d["x_um"], 3), round(d["y_um"], 3)): d for d in res[net]["drops"]}
        for (pn, x, y), (cur, kind) in SCUT.DROPS.items():
            if pn != net:
                continue
            o = [d for d in old[net]["drops"] if abs(d["x_um"] - x) < 0.01 and abs(d["y_um"] - y) < 0.01]
            n = byxy[(round(x, 3), round(y, 3))]
            good = len(o) == 1 and o[0].get("corners") == n.get("corners")
            print(f"  {net} OTA1 drop at ({x}, {y}) solved again:", "same" if good else "DIFFERENT")
            ok &= good
        for (pn, x, y), (cur, kind, what, src) in PLACES.items():
            if pn != net:
                continue
            d = byxy[(round(x, 3), round(y, 3))]
            if "corners" not in d or not d.get("contacts"):
                print("  NOT A SINGLE VIA WITH CONTACTS BEHIND IT:", pn, x, y, d)
                ok = False
                continue
            w = d["wire"]
            row = dict(net=net, x_um=round(x, 2), y_um=y, what=what, source=src, current_mA=round(cur, 5), kind=kind, contacts=d["contacts"], over_via_limit=round(cur / SCUT.VIA_LIMIT_MA, 3),
                       wire=w, over_wire_limit=round(cur / (WIRE_LIMIT_MA_UM * w["width_um"]), 3) if w["straight"] else None, corners=d["corners"])
            out["places"].append(row)
    # the shared via: both currents pass it
    for a, b in SHARED:
        ra, rb = (next(r for r in out["places"] if (r["net"], r["x_um"]) == (k[0], round(k[1], 2)) and r["kind"] == PLACES[k][1]) for k in (a, b))
        tot = ra["current_mA"] + rb["current_mA"]
        for r, other in ((ra, rb), (rb, ra)):
            r["via_current_with_the_other_mA"] = round(tot, 5)
            r["over_via_limit_with_the_other"] = round(tot / SCUT.VIA_LIMIT_MA, 3)
            r["over_wire_limit_with_the_other"] = round(tot / (WIRE_LIMIT_MA_UM * r["wire"]["width_um"]), 3) if r["wire"]["straight"] else None
            r["via_drop_of_the_other_mV"] = {c: round(other["current_mA"] * v["via_ohm"], 3) for c, v in r["corners"].items()}
    for r in out["places"]:
        c = r["corners"]
        print(f"{r['net']} ({r['x_um']}, {r['y_um']}) {r['what']}: {r['current_mA'] * 1e3:.1f} uA through {r['contacts']} {r['kind']} contacts = {r['over_via_limit']} x the via value"
              + (f" ({r['over_via_limit_with_the_other']} x with the other current on this via, {r['via_current_with_the_other_mA'] * 1e3:.1f} uA)" if "over_via_limit_with_the_other" in r else "")
              + f"; wire {r['wire']['layer']} {r['wire']['width_um']} x {r['wire']['length_um']} um, {r['wire']['vias_on_it']} vias on it"
              + (f", {r['over_wire_limit']} x the metal value if one end carried all" if r["over_wire_limit"] is not None else "")
              + f"; drop nominal: via {c['nominal']['over_the_single_via_mV']} mV, wire {c['nominal']['along_the_wire_mV']} mV, at the contacts {c['nominal']['at_the_contacts_mV']}"
              + f"; high: via {c['high']['over_the_single_via_mV']} mV, wire {c['high']['along_the_wire_mV']} mV, at the contacts {c['high']['at_the_contacts_mV']}")
    out["ok"] = bool(ok)
    with open(outpath, "w") as f:
        json.dump(out, f, indent=1)
    print("SUPPLY_CUT_MORE", "ok" if ok else "FAILED", outpath)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
