#!/usr/bin/env python3
"""The MISO pad itself with the edges that pad_nets.py finds at its input pins: the PDK's bi_24t (the IO library's SPICE
netlist, slew-limited as on the chip: SL = 1) driving a board load, its input A (or OE) driven by the macro's output
buffer (clkbuf_2) through the chip wire of pad_nets.json, against the same pad with an ideal fast edge (0.08 ns, the
first index of the IO library's tables). Delay from the buffer's input (50 %) to PAD at 0.7 / 0.3 VDD (data), and for OE
the time until the pad stops driving (current into a VDD/2 source below 1 % of the driving current; the time to
1 uA is printed too, but the off-state current of the pad at VDD/2 can stay near that value) and starts driving.

Usage: gf180/tools/venv310/bin/python -I pad_delay.py PAD_NETS.json OUT [CLOAD_pF ...]
"""
import json
import os
import subprocess
import sys

import numpy as np

PDK = os.path.expanduser("~/.ciel/ciel/gf180mcu/versions/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7/gf180mcuD")
MODELS = os.path.join(PDK, "libs.tech", "ngspice")
CELLS = os.path.join(PDK, "libs.ref", "gf180mcu_fd_sc_mcu9t5v0", "spice", "gf180mcu_fd_sc_mcu9t5v0.spice")
IO = os.path.join(PDK, "libs.ref", "gf180mcu_fd_io", "spice", "gf180mcu_fd_io.spice")
CORNERS = [("ss", 125, 2.97), ("typical", 27, 3.3), ("ff", -40, 3.63)]
NSEG = 20


def cross(t, v, level, rising, after):
    m = t > after
    tt, vv = t[m], v[m]
    s = (vv[:-1] < level) & (vv[1:] >= level) if rising else (vv[:-1] > level) & (vv[1:] <= level)
    i = np.flatnonzero(s)
    if not i.size:
        return float("nan")
    i = i[0]
    return tt[i] + (level - vv[i]) * (tt[i + 1] - tt[i]) / (vv[i + 1] - vv[i])


def head(corner, temp):
    res = {"ss": "res_ss", "ff": "res_ff"}.get(corner, "res_typical")
    dio = {"ss": "diode_ss", "ff": "diode_ff"}.get(corner, "diode_typical")
    mos = {"ss": "moscap_ss", "ff": "moscap_ff"}.get(corner, "moscap_typical")
    return [f".include {MODELS}/design.ngspice", f".lib {MODELS}/sm141064.ngspice {corner}",
            f".lib {MODELS}/sm141064.ngspice {res}", f".lib {MODELS}/sm141064.ngspice {dio}",
            f".lib {MODELS}/sm141064.ngspice {mos}", f".include {CELLS}", f".include {IO}", f".temp {temp}",
            ".options sparse reltol=1e-4 gmin=1e-15"]


def wire(d, case):
    r = d["r_typ_ohm"] if case == "nominal" else d["r_high_ohm"]
    c = d["wire_c_iso_fF"] + (1 if case == "nominal" else 2) * d["wire_c_cpl_fF"]
    lad, prev = [f"Cdrv Z 0 {d['macro_part_c_fF'] * 1e-15:.4e}"], "Z"
    for k in range(NSEG):
        nxt = "RX" if k == NSEG - 1 else f"w{k}"
        lad += [f"Rw{k} {prev} {nxt} {r / NSEG:.4f}", f"Cw{k} {nxt} 0 {c / NSEG * 1e-15:.4e}"]
        prev = nxt
    return lad


def run(d, deck, cols):
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "tb.spice"), "w").write("\n".join(deck) + "\n")
    r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
    open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
    x = np.loadtxt(os.path.join(d, "out.csv"))
    return x[:, 0], {n: x[:, 2 * i + 1] for i, n in enumerate(cols)}


def data(nets, out, corner, temp, vdd, cl, mode, case="nominal"):
    """A -> PAD with OE = 1. mode: 'wire' (clkbuf_2 and the chip wire) or 'ideal' (0.08 ns edge at the pin)."""
    deck = head(corner, temp) + [f"VDD VDD 0 {vdd}", f"VIN IN 0 PULSE(0 {vdd} 20n 0.3n 0.3n 400n 800n)"]
    if mode == "wire":
        deck += [f"X1 IN Z VDD VDD 0 0 gf180mcu_fd_sc_mcu9t5v0__clkbuf_2"] + wire(nets["MISO"], case)
    else:
        deck += [f"VA RX 0 PULSE(0 {vdd} 20n 0.1n 0.1n 400n 800n)"]
    deck += [f"XP RX 0 VDD 0 0 VDD PAD 0 0 VDD VDD 0 Y gf180mcu_fd_io__bi_24t", f"CL PAD 0 {cl}p",
             ".control", "set noaskquit", "tran 0.05n 820n 0 0.1n", "wrdata out.csv v(in) v(rx) v(pad)", "quit", ".endc",
             ".end"]
    t, v = run(os.path.join(out, f"data_{mode}_{case}_{corner}_{cl}p"), deck, ["in", "rx", "pad"])
    if t[-1] < 800e-9:
        raise SystemExit("the run stopped early")
    t_in_r, t_in_f = cross(t, v["in"], vdd / 2, True, 10e-9), cross(t, v["in"], vdd / 2, False, 410e-9)
    return dict(rise=(cross(t, v["pad"], 0.7 * vdd, True, 10e-9) - t_in_r) * 1e9,
                fall=(cross(t, v["pad"], 0.3 * vdd, False, 410e-9) - t_in_f) * 1e9,
                a_1090=(cross(t, v["rx"], 0.9 * vdd, True, 10e-9) - cross(t, v["rx"], 0.1 * vdd, True, 10e-9)) * 1e9)


def oe(nets, out, corner, temp, vdd, mode, a_level, case="nominal"):
    """OE falling then rising, PAD on a VDD/2 source: time from the buffer's input (50 %) until |I(PAD)| < 1 uA
    (release) and until it is back above half its driving value (enable)."""
    deck = head(corner, temp) + [f"VDD VDD 0 {vdd}", f"VIN IN 0 PULSE({vdd} 0 20n 0.3n 0.3n 400n 800n)",
                                 f"VA A 0 {vdd * a_level}"]
    if mode == "wire":
        deck += [f"X1 IN Z VDD VDD 0 0 gf180mcu_fd_sc_mcu9t5v0__clkbuf_2"] + wire(nets["MISO_OE"], case)
    else:
        deck += [f"VOE RX 0 PULSE({vdd} 0 20n 0.1n 0.1n 400n 800n)"]
    deck += [f"XP A 0 VDD 0 0 RX PAD 0 0 VDD VDD 0 Y gf180mcu_fd_io__bi_24t", f"VP PAD 0 {vdd / 2}",
             ".control", "set noaskquit", "tran 0.05n 820n 0 0.1n", "wrdata out.csv v(in) v(rx) i(VP)", "quit", ".endc",
             ".end"]
    t, v = run(os.path.join(out, f"oe_{mode}_{case}_{corner}_a{a_level}"), deck, ["in", "rx", "ip"])
    if t[-1] < 800e-9:
        raise SystemExit("the run stopped early")
    i = np.abs(v["ip"])
    i_on = float(np.median(i[(t > 5e-9) & (t < 18e-9)]))
    t_off, t_on = cross(t, v["in"], vdd / 2, False, 10e-9), cross(t, v["in"], vdd / 2, True, 410e-9)
    m = (t > t_off) & (t < 400e-9)
    rel = {}
    for key, lim in (("release_1pct", 0.01 * i_on), ("release_1uA", 1e-6)):
        above = np.flatnonzero(i[m] >= lim)
        rel[key] = (t[m][above[-1] + 1] - t_off) * 1e9 if above.size and above[-1] + 1 < m.sum() else float("nan")
    i_off = float(np.median(i[(t > 300e-9) & (t < 400e-9)]))
    en = (cross(t, i, i_on / 2, True, 410e-9) - t_on) * 1e9
    return dict(enable=en, i_on_mA=i_on * 1e3, i_off_uA=i_off * 1e6, **rel)


def main():
    nets = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    loads = [float(x) for x in sys.argv[3:]] or [50.0]
    res = {"data": {}, "oe": {}}
    for corner, temp, vdd in CORNERS:
        for cl in loads:
            for mode, case in (("ideal", "nominal"), ("wire", "nominal"), ("wire", "worst")):
                r = data(nets, out, corner, temp, vdd, cl, mode, case)
                res["data"][f"{corner}_{cl:g}pF_{mode}_{case}"] = r
                print(f"data {corner} {temp} C {vdd} V, {cl:g} pF, {mode} {case}: A 10-90 % {r['a_1090']:.2f} ns; buffer "
                      f"input -> PAD 0.7 VDD {r['rise']:.2f} ns, 0.3 VDD {r['fall']:.2f} ns", flush=True)
        for mode, case in (("ideal", "nominal"), ("wire", "nominal"), ("wire", "worst")):
            for a_level in (0, 1):
                r = oe(nets, out, corner, temp, vdd, mode, a_level, case)
                res["oe"][f"{corner}_{mode}_{case}_a{a_level}"] = r
                print(f"OE {corner} {temp} C {vdd} V, {mode} {case}, PAD driven {'high' if a_level else 'low'} "
                      f"({r['i_on_mA']:.1f} mA into VDD/2): release to 1 % of that {r['release_1pct']:.2f} ns (to 1 uA "
                      f"{r['release_1uA']:.2f} ns; current when off {r['i_off_uA']:.3f} uA), enable (half current) "
                      f"{r['enable']:.2f} ns", flush=True)
    json.dump(res, open(os.path.join(out, "pad_delay.json"), "w"), indent=1)
    print("PAD_DELAY_DONE")


if __name__ == "__main__":
    main()
