#!/usr/bin/env python3
"""The chip wires between eeg_digital_top and the digital pads, which the chip-level STA (digital/chip_sta) does not
cover: wire capacitance and resistance from the layout, and the edge time at the pad's input pins against the limit of
the IO library (gf180mcu_fd_io__bi_24t: max_transition 1.0 ns, 10-90 %, on A and OE; max_capacitance 0.5 pF on Y).

The net is traced in the GDS itself (no LVS database): from the macro's pin (the macro's LEF, placed with the instance's
transformation), through Metal1..Metal5 and Via1..Via4 (drawn shapes, datatype 0; contacts and poly are not followed, so
the trace ends at the standard cell's and at the pad cell's Metal1). The traced net is split into the part inside the
macro (the output buffer's own wire), the chip wire, and the part inside the pad cell (the pin's stripe, which the IO
library's pin capacitance stands for).

  C      area and fringe to substrate plus sidewall coupling to other nets within 0.6 um on the same layer (magic's
         nominal coefficients, as chip_sta/chip_nets.py); dummy fill is not counted
  R      from the macro's pin to the pad's pin (KLayout RNetExtractor, sheet values of pex/pex_rin.py)
  edge   ngspice: the macro's output buffer (clkbuf_2) driving the macro's part (lumped), the chip wire (RC ladder, 20
         sections) and the pad pin's capacitance (IO library); 10-90 % at the pad's pin, three corners, nominal
         (R typ, C_iso + C_cpl) and worst (R high, C_iso + 2 C_cpl)

Usage: gf180/tools/venv310/bin/python -I pad_nets.py CHIP.gds OUT
"""
import json
import os
import re
import subprocess
import sys
import time

import numpy as np
import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "gf180", "tapeout", "pex"))
import pex_rin as pr  # noqa: E402

MACRO = "eeg_digital_top"
MACRO_LEF = os.path.join(REPO, "gf180", "tapeout", "layout", "gds", "r15", "eeg_digital_top.lef")
PDK_IO = "/Users/noah/Codings/ws_gf180/gf180mcu-project-template/gf180mcu/gf180mcuD/libs.ref/gf180mcu_fd_io"
IO_LEF = os.path.join(PDK_IO, "lef", "gf180mcu_fd_io__bi_24t.lef")
PDK = os.path.expanduser("~/.ciel/ciel/gf180mcu/versions/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7/gf180mcuD")
MODELS = os.path.join(PDK, "libs.tech", "ngspice")
CELLS = os.path.join(PDK, "libs.ref", "gf180mcu_fd_sc_mcu9t5v0", "spice", "gf180mcu_fd_sc_mcu9t5v0.spice")
LAYERS = {"m1": (34, 0), "m2": (36, 0), "m3": (42, 0), "m4": (46, 0), "m5": (81, 0),
          "v1": (35, 0), "v2": (38, 0), "v3": (40, 0), "v4": (41, 0)}
LEFLAYER = {"Metal1": "m1", "Metal2": "m2", "Metal3": "m3", "Metal4": "m4", "Metal5": "m5"}
STACK = [("v1", "m1", "m2"), ("v2", "m2", "m3"), ("v3", "m3", "m4"), ("v4", "m4", "m5")]
# magic gf180mcuD.tech, nominal: area (aF/um^2), perimeter (aF/um), sidewall (aF/um, offset um) -- chip_sta/chip_nets.py
CAPS = {"m1": (29.304, 39.431, 40.512, -0.053), "m2": (15.016, 33.298, 46.736, 0.289),
        "m3": (10.094, 30.021, 70.675, 0.534), "m4": (7.602, 28.153, 77.388, 0.611), "m5": (5.798, 30.386, 114.86, 0.025)}
CPL_D = 0.6
# IO library (ss_125C_2v97), bi_24t: pin capacitance (pF), limits
PIN_C = {"A": 37.132, "OE": 88.338}            # fF
MAX_TRAN, Y_MAX_C = 1.0, 500.0                 # ns (10-90 %), fF
OUT_NETS = {"MISO": "A", "MISO_OE": "OE", "DRDY_N": "A", "RAW_DATA": "A", "RAW_CLK": "A"}   # macro output -> the pad pin
# it drives: all five nets from the macro to a pad cell in the chip netlist (the other pad pins are tied)
IN_NETS = ["CS_N", "SCLK", "MOSI", "RESET_N"]                # pad Y -> macro input
CORNERS = [("ss", 125, 2.97), ("typical", 27, 3.3), ("ff", -40, 3.63)]
NSEG = 20


def um(v):
    return int(round(v * 1000))


def lef_pins(path):
    """{pin: [(layer key, (x1, y1, x2, y2))]} of a LEF macro (the first macro of the file)."""
    pins, cur, lay = {}, None, None
    for ln in open(path):
        w = ln.split()
        if len(w) >= 2 and w[0] == "PIN":
            cur = w[1]
            pins[cur] = []
        elif len(w) >= 2 and w[0] == "END" and cur and w[1] == cur:
            cur = None
        elif cur and w and w[0] == "LAYER":
            lay = LEFLAYER.get(w[1])
        elif cur and w and w[0] == "RECT" and lay:
            pins[cur].append((lay, tuple(float(x) for x in w[1:5])))
    return pins


def instances(cell, pred, trans=kdb.ICplxTrans(), out=None):
    """[(cell name, transformation into the top cell)] of all placed cells whose name satisfies pred (not descending
    into them)."""
    out = [] if out is None else out
    for inst in cell.each_inst():
        c = inst.cell
        for ia in range(max(1, inst.na)):
            for ib in range(max(1, inst.nb)):
                t = trans * kdb.ICplxTrans(kdb.Vector(inst.a.x * ia + inst.b.x * ib, inst.a.y * ia + inst.b.y * ib)) * \
                    inst.cplx_trans
                if pred(c.name):
                    out.append((c.name, t, c.bbox()))
                elif c.child_cells():
                    instances(c, pred, t, out)
    return out


def rect_region(t, r):
    b = kdb.Box(um(r[0]), um(r[1]), um(r[2]), um(r[3]))
    return kdb.Region(t * kdb.Polygon(b))


def trace(L, seed_key, seed):
    net = {k: kdb.Region() for k in L}
    net[seed_key] = L[seed_key].interacting(seed)
    changed = True
    while changed:
        changed = False
        for v, lo, hi in STACK:
            for a, b in ((lo, hi), (hi, lo)):
                cut = L[v].interacting(net[a])
                add = L[b].interacting(cut) - net[b]
                if not add.is_empty():
                    net[b] = L[b].interacting((net[b] + add).merged())
                    changed = True
                net[v] = (net[v] + L[v].interacting(net[lo]).interacting(net[hi])).merged()
    return net


def wire_caps(L, part, whole):
    """C_iso, C_cpl (fF) of the regions `part` of a net (`whole`: the net, so that its own shapes are no neighbours)."""
    c_iso = c_cpl = 0.0
    per = {}
    for k, (ca, cf, sw, off) in CAPS.items():
        r = part[k]
        if r.is_empty():
            continue
        a, p = r.area() * 1e-6, r.perimeter() * 1e-3
        ci = (a * ca + p * cf) * 1e-3
        others = (L[k] & r.sized(um(CPL_D))).merged() - whole[k]
        cc = 0.0
        for e in r.separation_check(others, um(CPL_D), False, kdb.Region.Projection).each():
            s = max(e.distance() * 1e-3, 0.28)
            cc += e.first.length() * 1e-3 * sw / (s + off) * 1e-3
        per[k] = dict(area_um2=round(a, 2), perim_um=round(p, 1), c_iso_fF=round(ci, 2), c_cpl_fF=round(cc, 2))
        c_iso += ci
        c_cpl += cc
    return c_iso, c_cpl, per


def r_between(net, pa, pb):
    """Effective resistance (ohm; typ, high) between the port polygons pa and pb ([(key, Polygon)])."""
    geo = {k: kdb.Region() for k in list(pr.COND) + list(pr.VIAS)}
    for k in LAYERS:
        geo[k] = net[k]
    ports = pa + pb
    out = []
    for corner in ("typ", "high"):
        n, els, pn, _ = pr.network(geo, ports, corner)
        extra = []
        for grp in (range(len(pa)), range(len(pa), len(ports))):
            nodes = [pn[j] for j in grp]
            extra += [(nodes[0], x, 1e-6, "tie") for x in nodes[1:]]
        a, b = pn[0], pn[len(pa)]
        p, _ = pr.solve(n, els + extra, {a: 1.0, b: -1.0})
        out.append(p)
    return out


def cross(t, v, level, rising, after):
    m = t > after
    tt, vv = t[m], v[m]
    s = (vv[:-1] < level) & (vv[1:] >= level) if rising else (vv[:-1] > level) & (vv[1:] <= level)
    i = np.flatnonzero(s)
    if not i.size:
        return float("nan")
    i = i[0]
    return tt[i] + (level - vv[i]) * (tt[i + 1] - tt[i]) / (vv[i + 1] - vv[i])


def edge(d, corner, temp, vdd, cell, c_drv, r, c, c_end):
    """10-90 % (ns) of rise and fall at the far end, and the delay from the buffer's input (50 %)."""
    os.makedirs(d, exist_ok=True)
    lad, prev = [], "Z"
    for k in range(NSEG):
        nxt = "RX" if k == NSEG - 1 else f"w{k}"
        lad += [f"Rw{k} {prev} {nxt} {r / NSEG:.4f}", f"Cw{k} {nxt} 0 {c / NSEG * 1e-15:.4e}"]
        prev = nxt
    deck = [f".include {MODELS}/design.ngspice", f".lib {MODELS}/sm141064.ngspice {corner}", f".include {CELLS}",
            f".temp {temp}", ".options sparse reltol=1e-4", f"VDD VDD 0 {vdd}",
            f"VIN IN 0 PULSE(0 {vdd} 5n 0.3n 0.3n 300n 600n)",
            f"X1 IN Z VDD VDD 0 0 gf180mcu_fd_sc_mcu9t5v0__{cell}", f"Cdrv Z 0 {c_drv * 1e-15:.4e}"] + lad + [
            f"Cend RX 0 {c_end * 1e-15:.4e}",
            ".control", "set noaskquit", "tran 0.02n 610n 0 0.05n", "wrdata out.csv v(in) v(z) v(rx)", "quit", ".endc", ".end"]
    open(os.path.join(d, "tb.spice"), "w").write("\n".join(deck) + "\n")
    run = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
    open(os.path.join(d, "run.log"), "w").write(run.stdout + run.stderr)
    x = np.loadtxt(os.path.join(d, "out.csv"))
    t, vin, vrx = x[:, 0], x[:, 1], x[:, 5]
    if t[-1] < 600e-9:
        raise SystemExit(f"{d}: the run stopped at {t[-1]:.3e} s")
    res = {}
    for name, rising, t0 in (("rise", True, 4e-9), ("fall", False, 304e-9)):
        lo, hi = (0.1, 0.9) if rising else (0.9, 0.1)
        res[name] = dict(t1090=(cross(t, vrx, hi * vdd, rising, t0) - cross(t, vrx, lo * vdd, rising, t0)) * 1e9,
                         delay=(cross(t, vrx, vdd / 2, rising, t0) - cross(t, vin, vdd / 2, rising, t0)) * 1e9)
    return res


def main():
    gds, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    mi = instances(top, lambda n: n == MACRO)
    assert len(mi) == 1, [m[0] for m in mi]
    _, mt, mb = mi[0]
    mbox = mb.transformed(mt)
    ios = instances(top, lambda n: n.endswith("gf180mcu_fd_io__bi_24t"))
    print(f"{MACRO} at {mbox.to_s()} (dbu), {len(ios)} bi_24t pads; read in {time.time() - t0:.0f} s", flush=True)
    mp, ip = lef_pins(MACRO_LEF), lef_pins(IO_LEF)
    # the drawn metal of the region between the macro and the pads (east of the macro's middle), flat
    box = kdb.Box(mbox.center().x, top.bbox().bottom, top.bbox().right, top.bbox().top)
    L = {}
    for k, (l, d) in LAYERS.items():
        L[k] = kdb.Region(top.begin_shapes_rec_touching(ly.layer(l, d), box)).merged()
    print(f"flat layers in {box.to_s()}: " + ", ".join(f"{k} {L[k].count()}" for k in L) +
          f" ({time.time() - t0:.0f} s)", flush=True)
    io_reg = kdb.Region()
    for _, t, b in ios:
        io_reg.insert(b.transformed(t))
    m_reg = kdb.Region(mbox)
    res = {}
    for name in list(OUT_NETS) + IN_NETS:
        k0, r0 = mp[name][0]
        seed = rect_region(mt, r0)
        net = trace(L, k0, seed)
        hit = None
        for cname, t, b in ios:
            for pin in ("A", "OE", "Y"):
                pk, prect = ip[pin][0]
                pr_reg = rect_region(t, prect)
                if not (net[pk] & pr_reg).is_empty():
                    hit = (cname, t, b, pin, pk, pr_reg) if hit is None else hit
                    if hit[3] != pin or hit[1] != t:
                        raise SystemExit(f"{name}: reaches more than one pad pin")
        if hit is None:
            raise SystemExit(f"{name}: the trace reaches no pad pin")
        cname, t, b, pin, pk, pin_reg = hit
        want = OUT_NETS.get(name, "Y")
        if pin != want:
            raise SystemExit(f"{name}: reaches pin {pin}, expected {want}")
        inside_m = {k: net[k] & m_reg for k in net}
        inside_io = {k: net[k] & io_reg for k in net}
        wire = {k: net[k] - m_reg - io_reg for k in net}
        ci_w, cc_w, per = wire_caps(L, wire, net)
        ci_m, cc_m, _ = wire_caps(L, inside_m, net)
        ci_p, cc_p, _ = wire_caps(L, inside_io, net)
        pa = [(k0, p) for p in (net[k0] & seed).each()]
        pb = [(pk, p) for p in (net[pk] & pin_reg & kdb.Region(kdb.Box(b.transformed(t)).enlarged(0, 0))).each()]
        # the pad end of the wire: the pin's stripe where it meets the pad cell's edge (the wire lands there)
        edge_band = (net[pk] & pin_reg & (wire[pk].sized(um(1.0)))).merged()
        if not edge_band.is_empty():
            pb = [(pk, p) for p in edge_band.each()]
        r_typ, r_high = r_between(net, pa, pb)
        pc = (kdb.Box(b.transformed(t)).center().x / 1000, kdb.Box(b.transformed(t)).center().y / 1000)
        length = sum(per[k]["perim_um"] for k in per) / 2
        res[name] = dict(pad_cell=cname, pad_center_um=pc, pad_pin=pin, wire_c_iso_fF=round(ci_w, 2),
                         wire_c_cpl_fF=round(cc_w, 2), wire_layers=per, wire_half_perimeter_um=round(length, 1),
                         macro_part_c_fF=round(ci_m + cc_m, 2), pad_part_c_fF=round(ci_p + cc_p, 2),
                         r_typ_ohm=round(r_typ, 1), r_high_ohm=round(r_high, 1))
        print(f"{name}: pad {cname.split('__')[-1]} at ({pc[0]:.0f}, {pc[1]:.0f}) pin {pin}; chip wire C_iso {ci_w:.1f} fF, "
              f"C_cpl {cc_w:.1f} fF, about {length:.0f} um; R macro pin -> pad pin {r_typ:.0f} / {r_high:.0f} ohm; "
              f"inside the macro {ci_m + cc_m:.1f} fF, inside the pad cell {ci_p + cc_p:.1f} fF "
              f"({time.time() - t0:.0f} s)", flush=True)
    # edge times at the pad's input pins (macro outputs)
    for name, pin in OUT_NETS.items():
        d = res[name]
        d["edges"] = {}
        for case, r, c in (("nominal", d["r_typ_ohm"], d["wire_c_iso_fF"] + d["wire_c_cpl_fF"]),
                           ("worst", d["r_high_ohm"], d["wire_c_iso_fF"] + 2 * d["wire_c_cpl_fF"])):
            for corner, temp, vdd in CORNERS:
                e = edge(os.path.join(out, "spice", f"{name}_{case}_{corner}"), corner, temp, vdd, "clkbuf_2",
                         d["macro_part_c_fF"], r, c, PIN_C[pin])
                d["edges"][f"{case}_{corner}"] = {k: {a: round(b, 3) for a, b in v.items()} for k, v in e.items()}
                print(f"{name} -> pad pin {pin} ({PIN_C[pin]:.0f} fF), {case}, {corner} {temp} C {vdd} V: 10-90 % rise "
                      f"{e['rise']['t1090']:.2f} ns, fall {e['fall']['t1090']:.2f} ns (limit {MAX_TRAN} ns); delay "
                      f"{e['rise']['delay']:.2f} / {e['fall']['delay']:.2f} ns", flush=True)
    for name in IN_NETS:
        d = res[name]
        c = d["wire_c_iso_fF"] + 2 * d["wire_c_cpl_fF"] + d["macro_part_c_fF"]
        d["y_load_max_fF"] = round(c, 1)
        print(f"{name}: load of the pad's Y (wire, worst coupling, and the macro's part; without the macro's input gates) "
              f"{c:.0f} fF (limit {Y_MAX_C:.0f} fF)")
    json.dump(res, open(os.path.join(out, "pad_nets.json"), "w"), indent=1)
    print(f"PAD_NETS_DONE {os.path.join(out, 'pad_nets.json')} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
