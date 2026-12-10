#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): how a current forced into an analog pad splits between the pad cell's ESD
diodes and the core junctions on the same net (B3; the point section 4.4.8 of the audit record left uncomputed).
The design is only read.

What is simulated (ngspice, DC, the PDK's own models, gmin = 1e-15):

  pad side   per bond pad the asig_5p0 cell's two ESD diodes: p+ / n-well to the pad ring's DVDD rail
             (diode_pd2nw_06v0) and n+ / p-substrate from DVSS (diode_nd2ps_06v0). The p+ diode is in the KLayout
             extraction (chip_top_dump.cir); the n+ diode is not extracted by the KLayout deck, so its count and
             size come from the Magic extraction of the same GDS (lvs_netgen/chip_top_magic.spice), and both are
             checked against the PDK cell's own netlist (4 x 150 um2 / 106 um each way per pad).
  core side  every MOS of the extracted netlist with a source or drain on the pad net, with the extracted
             L / W / AS / AD / PS / PD, as an instance of the PDK's nfet_03v3 / pfet_03v3 (BSIM4, its own bulk
             junction), bulk on AVSS / AVDD as extracted.
             ELP, ELN: these are the eight devices of the input chopper. Their far sides are the two inner nodes
             WP / WN, which hold nothing else but MIM capacitors (asserted), so the whole network is simulated as
             it is: the chopper in one phase (gates at the rails), the other electrode's pads open (1 Gohm to
             mid-rail, which defines the node; variants: 51 kohm to mid-rail, or tied to the driven electrode).
             ATP, VCM: the far side of each device is held at the device's own bulk rail and its gate at the off
             level, so that the bulk current is the junction on the pad net alone; what the channels carry is
             reported apart ("far": once the pad is beyond the rail the off switches conduct with the pad as their
             source, and that current goes on into core nodes this deck does not follow). Variant: the far sides
             left alone (1 Gohm), where the far junctions of the same devices conduct as well.
  metal      bond foot to the ESD devices and to the pad cell's core-side edge (pad_rc.json, FGS, typical), then
             the core's wiring to the chopper (pex_afe.RIN_EXTRACTED "E"; r15's core, identical in FGS). Two pads
             per electrode in parallel. ATP / VCM: pad cell only (no record of their core wiring).

The pad's bond is swept in voltage from mid-rail to 1.5 V beyond the rail (2 mV steps) and every branch is read
through its own 0 V source; the values at forced currents of 1 uA .. 20 mA (10 per decade) are interpolated on
that sweep (log I against V). Two canaries in every deck (a reverse-biased junction, a node on 1 Gohm) show at
every point that no convergence aid left gmin raised; sweeps that fell back to source stepping are rejected.
The forced current at which the core's junction current reaches 8.2 mA (the first-order n-well figure of 4.4.6,
given there for each of the two wells of the input switch) and twice that is read off the same sweep.
Supplies: AVDD = DVDD = 3.30 V; AVDD 3.40 / DVDD 3.30 (the board's operating values, PF-17 / PF-18);
AVDD 3.45 / DVDD 3.30; AVDD 3.30 / DVDD 2.97; both rails held at 0 V. 27, 37, 85 C.

Variants for ELP: no series resistance (a bound); the core junctions as the PDK's 3.3 V diode models
(diode_pd2nw_03v3 / diode_nd2ps_03v3: the same saturation currents and ideality as the MOS models' junction, plus
the series resistance, the high-injection knee and the reverse leakage the BSIM4 junction lacks); ELN tied to ELP
(common-mode drive) or on 51 kohm to mid-rail; the chip's own supply drops at the AFE (SP-02: AVDD - 44 mV,
AVSS + 60 mV at the core, the pad ring's rails unchanged); the diode corner (the MOS models' junction parameters
have no corner); the other chopper phase; one of the two pads bonded. Variant for ATP and VCM: far sides open.

The models hold no parasitic bipolar transistor or thyristor. The result is the split of the junction current
only; it is not a latch-up trigger current.

Self-tests (all must pass): (1) the branches sum to the forced current within 0.1 % in every case; (2) without
the core the pad diodes carry all of it; (3) doubling the core junctions' area and perimeter raises the core's
share; (4) the MOS model's bulk junction conducts what its model card says (one device, hand estimate at the
model's nominal temperature), agrees with the PDK's 3.3 V diode model, and is off in the diode-model variant;
(5) the on-conductance of a chopper switch is in the range our records give.

usage: gf180/tools/venv310/bin/python -I inj_split.py RUN_DIR [JOBS]
       RUN_DIR: gf180/tapeout/layout/runs/audit_fgs_20261209 (reads lvs_k309_chip_retry/chip_top_dump.cir,
       lvs_netgen/chip_top_magic.spice, io_diff.json, pad_rc/pad_rc.json and, if present,
       lvs_k309_chip_r15ctl/chip_top_dump.cir; writes RUN_DIR/inj_split/ and RUN_DIR/inj_split.json)
"""
import concurrent.futures as cf
import json
import math
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)
import netlist_same as ns  # noqa: E402

PDK = os.path.expanduser("~/.ciel/ciel/gf180mcu/versions/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7/gf180mcuD")
MODELS = os.path.join(PDK, "libs.tech", "ngspice")
IO_CDL = os.path.join(PDK, "libs.ref", "gf180mcu_fd_io", "cdl", "gf180mcu_fd_io.cdl")
PEX_AFE = os.path.join(REPO, "gf180", "tapeout", "pex", "pex_afe.py")

PADS = ("ELP", "ELN", "ATP", "VCM")
PAIR = {"ELP": "ELN", "ELN": "ELP"}
FINGER_W = 10e-6            # the chopper's fingers as drawn (afetg_lay.py: w=10.0); the extraction merges them
WELL_REF_A = 8.2e-3         # first-order n-well estimate of 4.4.6 for the input-switch wells (0.6 V at the far point)
WELLS_REF = 2               # 4.4.6 gives that figure for each of the two n-wells of the input switch's p-channel devices
#                             (8.2 and 8.25 mA; tap_dist.json "wells"). Which fingers lie in which well is not read here.
DROP_AVDD, DROP_AVSS = 0.044, 0.060   # the chip's own supply drops at the AFE (final spec SP-02)
SUPPLIES = (("equal_3v30", 3.30, 3.30), ("operating_3v40_3v30", 3.40, 3.30), ("avdd_3v45_dvdd_3v30", 3.45, 3.30),
            ("avdd_3v30_dvdd_2v97", 3.30, 2.97), ("unpowered_0v", 0.0, 0.0))
TEMPS = (27, 37, 85)
GRID = [1e-6 * 10 ** (k / 10) for k in range(43)] + [2e-2]
STEP = 0.002
# the MOS model's own junction switched off (the diode-model variant puts PDK diodes in its place). Areas of 0 do not do
# it: BSIM4 takes 0 as "not given" and falls back to its default geometry (self-test 4 gives the ratio to the extracted
# areas); a vanishing area with a perimeter of 0 leaves gmin only.
JUNCTION_OFF = "ad=1e-18 as=1e-18 pd=0 ps=0"
OTHER_R = {"open": 1e9, "51k": 51e3}   # the other electrode's termination to mid-rail: open = 1 Gohm (it defines the
#                                        node; at most 2 nA), or an electrode impedance (51 kohm, as our CMRR benches)
SUF = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3}


def si(s):
    m = re.fullmatch(r"([-+\d.eE]+)([a-zA-Z]?)", s)
    assert m, s
    return float(m.group(1)) * SUF.get(m.group(2).lower(), 1.0) if m.group(2) else float(m.group(1))


def par(p):
    return {k.upper(): si(v) for k, v in (x.split("=") for x in p.split() if "=" in x)}


# ------------------------------------------------------------------------------------------- the devices
def pad_cell_diodes():
    """The asig_5p0 cell's pad diodes in the PDK's netlist -> {model: (count, area m2, perimeter m)}"""
    out, on = {}, False
    for ln in open(IO_CDL):
        t = ln.split()
        if t[:2] == [".SUBCKT", "gf180mcu_fd_io__asig_5p0"]:
            on = True
        elif on and t[:1] == [".ENDS"]:
            break
        elif on and t and t[0][0] == "D" and "ASIG5V" in t[1:3]:
            p = par(" ".join(t[4:]))
            out[t[3]] = (int(round(p["M"])), p["AREA"], p["PJ"])
    assert set(out) == {"diode_nd2ps_06v0", "diode_pd2nw_06v0"}, out
    return out


def magic_diodes(path, nets):
    """Diodes of the Magic extraction on the named nets -> {net: {model: [(area m2, perimeter m)]}}.
    Magic writes the perimeter with the area's scale (106 um as 0.106n); it is read back as metres x 1e6."""
    out = {n: {} for n in nets}
    for ln in open(path):
        if ln[:1] != "D":
            continue
        t = ln.split()
        if len(t) < 6 or not t[3].startswith("diode_"):
            continue
        for n in nets:
            if n in t[1:3]:
                p = par(" ".join(t[4:]))
                out[n].setdefault(t[3], []).append((p["AREA"], p["PJ"] * 1e6, t[1], t[2]))
    return out


def gather(dump, magic, io_diff):
    pins, devs = ns.read(dump)
    net = dict(pins)
    name = {v: k for k, v in pins}
    cell = pad_cell_diodes()
    mg = magic_diodes(magic, PADS)
    io = json.load(open(io_diff))["pads"]
    res = {"pin_nets": {p: net[p] for p in PADS + ("AVDD", "AVSS", "DVDD")}, "pads": {}, "pad_cell_netlist": cell}
    on_net = {p: [] for p in PADS}
    for key, (kind, model, nets, prm) in devs.items():
        for p in PADS:
            if net[p] in nets:
                on_net[p].append((key, kind, model, nets, prm))
    for p in PADS:
        n_pads = sum(1 for k in io if k.split(" ")[0] == p)
        e = {"bond_pads": n_pads, "mos": [], "other": []}
        for key, kind, model, nets, prm in sorted(on_net[p]):
            q = par(prm) if kind in "MD" else {}
            if kind == "M":
                terms = [i for i in (0, 2) if nets[i] == net[p]]
                if not terms:                              # gates only
                    e["other"].append(f"{model} gate")
                    continue
                assert nets[3] == (net["AVSS"] if model.startswith("nfet") else net["AVDD"]), (key, nets)
                assert model in ("nfet_03v3", "pfet_03v3"), model
                e["mos"].append(dict(model=model, x=key[1], y=key[2], nets=list(nets), l=q["L"], w=q["W"], as_=q["AS"],
                                     ad=q["AD"], ps=q["PS"], pd=q["PD"], on_pad=["d" if i == 0 else "s" for i in terms]))
            elif kind == "D":
                assert model == "diode_pd2nw_06v0" and nets[0] == net[p] and nets[1] == net["DVDD"], (key, nets)
                e["klayout_p_diode"] = dict(area_m2=q["A"], perimeter_m=q["P"])
            else:
                e["other"].append(f"{model} ({kind})")
        # junction area on the pad net: the extracted netlist against io_diff.json (the polygons)
        tot = {"n": 0.0, "p": 0.0, "n_perim": 0.0, "p_perim": 0.0}
        for d in e["mos"]:
            k = "n" if d["model"].startswith("nfet") else "p"
            for t in d["on_pad"]:
                tot[k] += d["ad" if t == "d" else "as_"]
                tot[k + "_perim"] += d["pd" if t == "d" else "ps"]
        ion = next(v for k, v in io.items() if k.split(" ")[0] == p and "n_um2" in v)
        e["core_junction_um2"] = dict(n_netlist=round(tot["n"] * 1e12, 2), p_netlist=round(tot["p"] * 1e12, 2),
                                      n_io_diff=ion["n_um2"], p_io_diff=ion["p_um2"],
                                      n_perimeter_um=round(tot["n_perim"] * 1e6, 2), p_perimeter_um=round(tot["p_perim"] * 1e6, 2))
        # the pad diodes: three sources
        md = mg[p]
        chk = {}
        for model, (m, area, pj) in cell.items():
            got = md.get(model, [])
            chk[model] = dict(magic_count=len(got), expected_count=m * n_pads,
                              magic_each=sorted({(round(a * 1e12, 3), round(q * 1e6, 3)) for a, q, _, _ in got}),
                              cell_each=(round(area * 1e12, 3), round(pj * 1e6, 3)))
            assert len(got) == m * n_pads, (p, model, len(got), m, n_pads)
            assert all(abs(a - area) < 1e-15 and abs(q - pj) < 1e-9 for a, q, _, _ in got), (p, model, got[:2])
        kp = e["klayout_p_diode"]
        assert abs(kp["area_m2"] - cell["diode_pd2nw_06v0"][0] * cell["diode_pd2nw_06v0"][1] * n_pads) < 1e-15, kp
        e["pad_diode_check"] = chk
        e["pad_diode_per_pad"] = {m: dict(area_m2=c[0] * c[1], perimeter_m=c[0] * c[2]) for m, c in cell.items()}
        res["pads"][p] = e
    # the chopper: ELP / ELN devices, their inner nodes and gate nets
    ch = {tuple(d["nets"]) + (d["model"], d["x"], d["y"]): d for p in ("ELP", "ELN") for d in res["pads"][p]["mos"]}
    ch = list(ch.values())
    pad_nets = {net["ELP"], net["ELN"]}
    inner = sorted({n for d in ch for n in (d["nets"][0], d["nets"][2])} - pad_nets)
    assert len(ch) == 8 and len(inner) == 2, (len(ch), inner)
    for n in inner:                                  # nothing on the inner nodes but the chopper and capacitors
        for key, (kind, model, nets, prm) in devs.items():
            if n in nets:
                assert kind == "C" or (kind == "M" and n in (nets[0], nets[2]) and any(x in pad_nets for x in nets)), (n, key)
    gates = {}
    for d in ch:
        pads_ = [x for x in (d["nets"][0], d["nets"][2]) if x in pad_nets]
        inn = [x for x in (d["nets"][0], d["nets"][2]) if x in inner]
        assert len(pads_) == 1 and len(inn) == 1, d
        gates.setdefault(d["nets"][1], set()).add((d["model"][0], name[pads_[0]], inner.index(inn[0])))
    # phase A: ELP on inner[0] and ELN on inner[1]
    phase_a = {g for g, s in gates.items() if any(pp == "ELP" and i == 0 for _, pp, i in s)}
    for g, s in gates.items():
        want = {("ELP", 0), ("ELN", 1)} if g in phase_a else {("ELP", 1), ("ELN", 0)}
        assert {(pp, i) for _, pp, i in s} == want and len({k for k, _, _ in s}) == 1, (g, s)
    res["chopper"] = dict(devices=ch, inner=inner, gates={g: dict(kind=next(iter(s))[0], phase="A" if g in phase_a else "B")
                                                          for g, s in gates.items()})
    return res, devs, pins


def same_in_r15(dump_r15, devs, pins):
    """The devices on the four pad nets, the chopper's inner nodes and its gate nets: the same in r15's extraction?
    A device is its model, position, parameters and which of its terminals sit on which of these nets."""
    pins2, devs2 = ns.read(dump_r15)

    def sig(devs_, pins_):
        net_ = dict(pins_)
        role = {net_[p]: p for p in PADS}
        ch = [v for v in devs_.values() if v[0] == "M" and {net_["ELP"], net_["ELN"]} & {v[2][0], v[2][2]}]
        for v in ch:
            role.setdefault(v[2][1], "chopper gate")
            for n in (v[2][0], v[2][2]):
                role.setdefault(n, "chopper inner")
        return {(k[0], k[1], k[2], prm, tuple((i, role[n]) for i, n in enumerate(nets) if n in role))
                for k, (kind, model, nets, prm) in devs_.items() if kind != "C" and any(n in role for n in nets)}
    a, b = sig(devs, pins), sig(devs2, pins2)
    return dict(devices_fgs=len(a), devices_r15=len(b), only_fgs=len(a - b), only_r15=len(b - a), same=a == b)


def series_r(run):
    c = json.load(open(os.path.join(run, "pad_rc", "pad_rc.json")))["cells"]["asig_5p0"]["fgs"]
    m = re.search(r'^RIN_EXTRACTED = \{"E": \(([\d.]+), ([\d.]+)\)', open(PEX_AFE).read(), re.M)
    assert m
    return dict(pad_to_esd_ohm=c["r_dev_foot_typ_ohm"], pad_to_core_edge_ohm=c["r_edge_foot_typ_ohm"],
                core_wire_ohm={"ELP": float(m.group(1)), "ELN": float(m.group(2)), "ATP": 0.0, "VCM": 0.0},
                sources=dict(pad="pad_rc/pad_rc.json cells.asig_5p0.fgs r_dev_foot_typ_ohm / r_edge_foot_typ_ohm (bond foot to "
                                 "the ESD devices / to the cell's core-side edge, typical)",
                             core='gf180/tapeout/pex/pex_afe.py RIN_EXTRACTED["E"] (pex_rin.py: the core\'s pad connections to the '
                                  "chopper's source/drain pillars, two pads tied, typical; r15's core, the same layout in FGS)",
                             atp_vcm="no record of the core wiring of ATP and VCM: 0 ohm used"))


# ------------------------------------------------------------------------------------------- the decks
def mos_inst(tag, d, node, opt):
    """One extracted MOS as a PDK instance; returns (lines, senses [(source name, category)])"""
    n = d["model"].startswith("nfet")
    nf = max(1, int(round(d["w"] / FINGER_W))) if d["w"] > 100e-6 else 1
    js = opt.get("jscale", 1.0)
    a = {"ad": d["ad"] * js, "as": d["as_"] * js, "pd": d["w"] + js * max(d["pd"] - d["w"], 0.0), "ps": d["w"] + js * max(d["ps"] - d["w"], 0.0)}
    rail, cat = ("avssc", "sub") if n else ("avddc", "well")
    lines, senses = [], []
    if opt.get("core_model", "mos") == "diode":
        geo = JUNCTION_OFF
        dm = "diode_nd2ps_03v3" if n else "diode_pd2nw_03v3"
        for t, i in (("d", 0), ("s", 2)):
            area, pj = a["a" + t], max(a["p" + t] - d["w"], 0.0)
            j = f"j{t}{tag}"
            lines.append(f"D{t}{tag} {j} {node[i]} {dm} area={area:.6e} pj={pj:.6e}" if n else
                         f"D{t}{tag} {node[i]} {j} {dm} area={area:.6e} pj={pj:.6e}")
            lines.append(f"Vj{t}{tag} {j} {rail} 0")
            senses.append((f"vj{t}{tag}", cat))
    else:
        geo = " ".join(f"{k}={v:.6e}" for k, v in a.items())
    lines.append(f"X{tag} {node[0]} {node[1]} {node[2]} b{tag} {d['model']} w={d['w']:.6e} l={d['l']:.6e} nf={nf} m=1 {geo}")
    lines.append(f"Vb{tag} b{tag} {rail} 0")
    senses.append((f"vb{tag}", cat))
    return lines, senses


def wire(L, name, a, b, r):
    """A resistor from a to b; with r = 0 the two are one node. Returns the name of the far node."""
    if r <= 0:
        return a
    L.append(f"R{name} {a} {b} {r:.6e}")
    return b


def pad_cell(L, S, tag, G, bond, join, cat, rs):
    """One asig_5p0 pad: its two diodes behind the bond foot, and the metal to the cell's core-side edge.
    Returns the node of the core-side edge."""
    dio = G["pad_cell_netlist"]
    _, ap, pp = dio["diode_pd2nw_06v0"]
    m, an, pn = dio["diode_nd2ps_06v0"]
    R = G["series_r"]
    esd = wire(L, f"dev{tag}", bond, f"esd{tag}", R["pad_to_esd_ohm"] * rs)
    L += [f"Dp{tag} {esd} sp{tag} diode_pd2nw_06v0 area={ap:.6e} pj={pp:.6e} m={m}", f"Vsp{tag} sp{tag} dvdd 0",
          f"Dn{tag} sn{tag} {esd} diode_nd2ps_06v0 area={an:.6e} pj={pn:.6e} m={m}", f"Vsn{tag} sn{tag} dvss 0"]
    S += [(f"vsp{tag}", cat + "_p"), (f"vsn{tag}", cat + "_n")]
    return wire(L, f"edge{tag}", bond, join, R["pad_to_core_edge_ohm"] * rs)


def deck(G, c):
    """The deck of one case -> (text, senses [(source, category)], voltages [(label, node)])"""
    pad, pol, avdd, dvdd = c["pad"], c["pol"], c["avdd"], c["dvdd"]
    rs = c.get("r_scale", 1.0)
    powered = avdd > 0
    drop = c.get("drops", False) and powered
    avddc, avssc = (avdd - DROP_AVDD, DROP_AVSS) if drop else (avdd, 0.0)
    # the sweep starts at mid-rail, where every floating node sits at the forced voltage (.nodeset): the first point then
    # converges at once. A start elsewhere can fail, and ngspice's fallbacks (source stepping, pseudo-transient) leave
    # gmin raised for the whole sweep (seen here as 2e-8 S across every junction)
    v0 = avdd / 2
    v1 = max(avdd, dvdd) + 1.5 if pol > 0 else -1.5
    L = [f"* injection split: {c['id']}", f'.include "{MODELS}/design.ngspice"', f'.lib "{MODELS}/sm141064.ngspice" typical',
         f'.lib "{MODELS}/sm141064.ngspice" diode_{c.get("diode_corner", "typical")}', f".temp {c['temp']}",
         # abstol stays at 1 pA: the chopper's switches are siemens wide, and a tighter current tolerance sits inside the
         # rounding of their currents (the sweep then falls into gmin stepping and returns wrong points)
         ".options gmin=1e-15 abstol=1e-12 reltol=1e-6 vntol=1e-9 itl1=1000 itl2=500",
         f"VAVDDC avddc 0 {avddc}", f"VAVSSC avssc 0 {avssc}", f"VDVDD dvdd 0 {dvdd}", "VDVSS dvss 0 0", f"VPAD src 0 {v0}", f".nodeset all={v0}"]
    S, R = [], G["series_r"]
    side = {}                                # sense source of a core junction -> "driven" / "other" (the electrode it is on)
    volt = [("bond", "src")]
    if pad in PAIR:
        oth = PAIR[pad]
        term = c.get("other", "open")
        core = {}
        for el, key, cat in ((pad, "x", "pad"), (oth, "y", "oth")):
            n = G["pads"][el]["bond_pads"]
            nb = c.get("bonded", n) if key == "x" else n
            assert rs > 0 or nb == n
            for k in range(n):
                # bonded pads sit on one node: the forced one (the driven electrode; the other one too if tied to it), or
                # the other electrode's own board net "ely"
                bond = ("src" if k < nb else f"bond{key}{k}") if key == "x" else ("src" if term == "tied" else "ely")
                join = pad_cell(L, S, f"{key}{k}", G, bond, f"join{key}", cat, rs)
            core[el] = wire(L, f"E{key}", join, f"core{key}", R["core_wire_ohm"][el] * rs)
        if term != "tied":                    # the other electrode: open (1 Gohm) or an electrode impedance, to mid-rail
            L += [f"Roth ely voth {OTHER_R[term]:.6e}", f"Voth voth 0 {avdd / 2}"]
            S.append(("voth", "oth_src"))
        node_of = {G["pin_nets"][pad]: core[pad], G["pin_nets"][oth]: core[oth], G["chopper"]["inner"][0]: "w0",
                   G["chopper"]["inner"][1]: "w1"}
        for g, e in G["chopper"]["gates"].items():
            on = e["phase"] == c.get("phase", "A")
            v = (avddc if (e["kind"] == "n") == on else avssc) if powered else 0.0
            node_of[g] = f"g{g}"
            L.append(f"VG{g} g{g} 0 {v}")
            S.append((f"vg{g}", "gate"))
        if c.get("core", "on") == "on":
            for i, d in enumerate(G["chopper"]["devices"]):
                ls, ss = mos_inst(f"m{i}", d, [node_of[x] for x in d["nets"][:3]], c)
                L += ls
                S += ss
                side.update({s_: "driven" if G["pin_nets"][pad] in (d["nets"][0], d["nets"][2]) else "other" for s_, _ in ss})
            volt += [("core_driven", core[pad]), ("inner0", "w0"), ("inner1", "w1"), ("core_other", core[oth])]
    else:
        assert G["pads"][pad]["bond_pads"] == 1
        join = pad_cell(L, S, "x0", G, "src", "joinx", "pad", rs)
        corex = wire(L, "Ex", join, "corex", R["core_wire_ohm"][pad] * rs)
        if c.get("core", "on") == "on":
            pn = G["pin_nets"][pad]
            for i, d in enumerate(G["pads"][pad]["mos"]):
                nm = d["model"].startswith("nfet")
                rail = "avssc" if nm else "avddc"
                node = []
                for t in (0, 2):
                    if d["nets"][t] == pn:
                        node.append(corex)
                    elif c.get("far", "rail") == "rail":    # the far side: held at the bulk rail through its own source
                        node.append(f"far{i}")
                        L.append(f"Vfar{i} far{i} {rail} 0")
                        S.append((f"vfar{i}", "far"))
                    else:                                   # or left alone (1 Gohm defines the node): it follows the pad
                        node.append(f"far{i}")              # through the channel, and its own junction conducts as well
                        L += [f"Rfar{i} far{i} farx{i} 1e9", f"Vfar{i} farx{i} {rail} 0"]
                        S.append((f"vfar{i}", "far"))
                L.append(f"VGm{i} gm{i} 0 {(avssc if nm else avddc) if powered else 0.0}")
                S.append((f"vgm{i}", "gate"))
                ls, ss = mos_inst(f"m{i}", d, [node[0], f"gm{i}", node[1]], c)
                L += ls
                S += ss
                side.update({s_: "driven" for s_, _ in ss})
            volt += [("core_driven", corex)]
    # two canaries, read at every point: a reverse-biased junction (shows a raised device gmin) and a node on 1 Gohm
    # (shows a conductance to ground left on the nodes). Convergence aids that complete must leave both untouched.
    L += ["Vcan1 cana 0 0", "Vcan2 cank 0 1", "Dcan cana cank diode_pd2nw_03v3 area=1e-10 pj=4e-5", "Vcan3 cans 0 1", "Rcan cans cann 1e9"]
    vecs = ["i(vpad)"] + [f"i({s})" for s, _ in S] + [f"v({v})" for _, v in volt] + ["i(vcan1)", "v(cann)"]
    L += [".control", "set wr_singlescale", "set numdgt=10", f"dc VPAD {v0} {v1} {STEP if v1 > v0 else -STEP}",
          "wrdata sweep.txt " + " ".join(vecs), ".endc", ".end"]
    return "\n".join(L) + "\n", S, volt, side


def run_deck(out, cid, text, ncol):
    d = os.path.join(out, cid)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "deck.spice"), "w").write(text)
    if os.path.exists(os.path.join(d, "sweep.txt")):
        os.remove(os.path.join(d, "sweep.txt"))
    r = subprocess.run(["nice", "-n", "10", "ngspice", "-b", "deck.spice"], cwd=d, capture_output=True, text=True)
    log = r.stdout + r.stderr
    open(os.path.join(d, "ngspice.log"), "w").write(log)
    # a point may use gmin stepping if it completes (the all-zero start of the unpowered sweeps does; the canaries in
    # the deck show that gmin is back afterwards); source stepping and the pseudo-transient are not accepted
    if any(k in log for k in ("aborted", "Timestep too small", "source stepping", "Transient op")):
        raise SystemExit(f"{cid}: the sweep did not finish\n{log[-1200:]}")
    try:
        rows = np.array([[float(x) for x in ln.split()] for ln in open(os.path.join(d, "sweep.txt")) if ln.strip()])
    except OSError:
        raise SystemExit(f"{cid}: ngspice wrote no data\n{(r.stdout + r.stderr)[-1500:]}")
    assert rows.ndim == 2 and rows.shape[1] == ncol + 3, (cid, rows.shape, ncol)
    can_i, can_v = float(np.max(np.abs(rows[:, -2]))), float(np.max(np.abs(rows[:, -1] - 1.0)))
    assert can_i < 1e-12 and can_v < 1e-6, (cid, "gmin not at its set value", can_i, can_v)
    return rows[:, :-2], dict(gmin_stepping_points=log.count("gmin stepping completed"), canary_junction_a=can_i, canary_node_v=can_v)


def evaluate(G, c, rows, S, volt, side):
    """The sweep of one case -> shares on the grid of forced currents, thresholds, the KCL residual."""
    pol = c["pol"]
    v = rows[:, 0]
    i_inj = -rows[:, 1]
    cats = sorted({k for _, k in S})
    cur = {k: np.zeros(len(v)) for k in cats}
    for j, (_, k) in enumerate(S):
        cur[k] += rows[:, 2 + j]
    tot = sum(cur.values())
    sel = pol * i_inj >= 1e-6
    kcl = float(np.max(np.abs(tot[sel] - i_inj[sel]) / np.abs(i_inj[sel]))) if sel.any() else None
    # the monotonic part of the sweep on the driven polarity
    # the part of the sweep used: from the last point where the forced current is not yet rising (inside the rails it is
    # leakage of either sign) to the end; it must begin below the grid
    y = pol * i_inj
    bad = np.where(~((y[1:] > y[:-1]) & (y[:-1] > 0)))[0]
    use = np.arange(bad[-1] + 1 if len(bad) else 0, len(v))
    assert len(use) > 50 and y[use[0]] < 0.8 * GRID[0], (c["id"], len(use), float(y[use[0]]))
    x = np.log(pol * i_inj[use])
    hi_ = y[use] >= 1e-7                             # no jumps where the junctions conduct: at most 15 % per 2 mV step
    assert np.all(np.diff(x) > 0) and np.max(np.diff(x[hi_])) < 0.15, (c["id"], float(np.min(np.diff(x))), float(np.max(np.diff(x[hi_]))))
    imax = float(pol * i_inj[use][-1])
    assert imax >= GRID[-1], (c["id"], imax)
    g = np.log(np.array(GRID))
    vb = np.interp(g, x, v[use])
    res = dict(i_inj_a=[float(f"{a:.5g}") for a in GRID], v_bond_v=[round(float(a), 5) for a in vb], share={},
               kcl_max_rel_error=kcl, i_inj_max_a=imax)
    hi = max(c["avdd"], c["dvdd"])
    if pol > 0:
        res["v_over_dvdd_v"] = [round(float(a) - c["dvdd"], 5) for a in vb]
        res["v_over_avdd_v"] = [round(float(a) - c["avdd"], 5) for a in vb]
    else:
        res["v_below_ground_v"] = [round(-float(a), 5) for a in vb]
    for k in cats:
        res["share"][k] = [float(f"{a:.5g}") for a in np.interp(g, x, cur[k][use] / i_inj[use])]
    for (nm, _), i_n in zip(volt[1:], range(2 + len(S) + 1, rows.shape[1])):
        res.setdefault("node_v", {})[nm] = [round(float(a), 5) for a in np.interp(g, x, rows[use, i_n])]
    # the core's junction current by the electrode its devices sit on (each chopper device joins one electrode's net
    # and one inner node; its bulk current holds both junctions)
    res["share_by_side"] = {}
    for k in ("well", "sub"):
        for sd in ("driven", "other"):
            js = [j for j, (s_, kk) in enumerate(S) if kk == k and side.get(s_) == sd]
            if js:
                tot_ = sum(rows[:, 2 + j] for j in js)
                res["share_by_side"][f"{k}_{sd}"] = [float(f"{a:.5g}") for a in np.interp(g, x, tot_[use] / i_inj[use])]
    res["share"]["pad_diodes_all"] = [float(f"{a:.5g}") for a in sum(np.array(res["share"].get(k, [0.0] * len(GRID)))
                                                                      for k in ("pad_p", "pad_n", "oth_p", "oth_n"))]
    res["share"]["core_junctions"] = [float(f"{a:.5g}") for a in sum(np.array(res["share"].get(k, [0.0] * len(GRID)))
                                                                      for k in ("well", "sub"))]
    # the forced current at which the core's junction current (well for +, substrate for -) reaches the reference
    # (i_inj_at_core_ref_a), and twice the reference (i_inj_at_core_2ref_a: the chopper's p-channel devices lie in two
    # n-wells, each with that figure, see WELLS_REF)
    key = "well" if pol > 0 else "sub"
    if key in cur:
        y = pol * cur[key][use]
        for nm, ref in (("ref", WELL_REF_A), ("2ref", WELLS_REF * WELL_REF_A)):
            if y[-1] >= ref:
                j = int(np.argmax(y >= ref))
                f = (math.log(ref) - math.log(y[j - 1])) / (math.log(y[j]) - math.log(y[j - 1]))
                res[f"i_inj_at_core_{nm}_a"] = float(f"{math.exp(x[j - 1] + f * (x[j] - x[j - 1])):.5g}")
                res[f"v_bond_at_core_{nm}_v"] = round(float(v[use][j - 1] + f * (v[use][j] - v[use][j - 1])), 4)
            else:
                res[f"i_inj_at_core_{nm}_a"] = None
                res["core_current_at_sweep_end_a"] = float(f"{y[-1]:.5g}")
    res["core_ref_a"], res["core_ref_branch"] = WELL_REF_A, key
    return res


def case(pad, pol, sup, temp, **kw):
    name, avdd, dvdd = sup
    var = "_".join(f"{k}-{v}" for k, v in sorted(kw.items())) or "main"
    return dict(id=f"{pad}_{'pos' if pol > 0 else 'neg'}_{name}_{temp}C_{var}".replace(".", "p"), pad=pad, pol=pol, supply=name,
                avdd=avdd, dvdd=dvdd, temp=temp, variant=var, **kw)


def run_cases(G, out, cases, jobs):
    def one(c):
        text, S, volt, side = deck(G, c)
        rows, conv = run_deck(out, c["id"], text, 1 + len(S) + len(volt))
        return dict({k: v for k, v in c.items()}, convergence=conv, **evaluate(G, c, rows, S, volt, side))
    with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(one, cases))


# ------------------------------------------------------------------------------------------- the self-tests
def model_card(model):
    """jss, jsws, jswgs, njs, tnom of a 3.3 V MOS model (the same in every bin and corner: asserted)"""
    txt = open(os.path.join(MODELS, "sm141064.ngspice")).read()
    vals = {}
    for blk in re.split(r"(?im)^\.model\s+", txt)[1:]:
        if not blk.lower().startswith(model + "."):
            continue
        for k in ("jss", "jsws", "jswgs", "njs", "tnom"):
            m = re.search(rf"(?im)^\+\s*{k}\s*=\s*(\S+)", blk)
            vals.setdefault(k, set()).add(m.group(1) if m else None)
    assert vals and all(len(v) == 1 for v in vals.values()), (model, vals)
    return {k: float(next(iter(v))) for k, v in vals.items()}, len(re.findall(rf"(?im)^\.model\s+{model}\.", txt))


def single(out, tag, lines, vec):
    d = os.path.join(out, "selftest_" + tag)
    os.makedirs(d, exist_ok=True)
    L = [f"* self-test {tag}", f'.include "{MODELS}/design.ngspice"', f'.lib "{MODELS}/sm141064.ngspice" typical',
         f'.lib "{MODELS}/sm141064.ngspice" diode_typical', ".options gmin=1e-15 abstol=1e-13 reltol=1e-7"] + lines + \
        [".control", "op", "set numdgt=10", "print " + " ".join(vec), ".endc", ".end"]
    open(os.path.join(d, "deck.spice"), "w").write("\n".join(L) + "\n")
    r = subprocess.run(["ngspice", "-b", "deck.spice"], cwd=d, capture_output=True, text=True)
    open(os.path.join(d, "ngspice.log"), "w").write(r.stdout + r.stderr)
    got = {}
    for v in vec:
        m = re.search(rf"(?im)^{re.escape(v)}\s*=\s*(\S+)", r.stdout)
        assert m, (tag, v, r.stdout[-800:], r.stderr[-800:])
        got[v] = float(m.group(1))
    return got


def selftest(G, out, main, jobs):
    st = {}
    # 1. accounting: the branches sum to the forced current
    worst = max(c["kcl_max_rel_error"] for c in main)
    st["kcl"] = dict(cases=len(main), max_rel_error=worst, ok=worst < 1e-3)
    sup = SUPPLIES[0]
    base = {(c["pad"], c["pol"]): c for c in main if c["supply"] == sup[0] and c["temp"] == 27 and c["variant"] == "main"}
    # 2. without the core, the pad diodes carry everything
    no = run_cases(G, out, [case("ELP", pol, sup, 27, core="off") for pol in (1, -1)], jobs)
    st["no_core"] = dict(pad_diode_share=[[c["share"]["pad_diodes_all"][0], c["share"]["pad_diodes_all"][-1]] for c in no],
                         ok=all(abs(s - 1) < 1e-6 for c in no for s in c["share"]["pad_diodes_all"]))
    # 3. twice the core junctions: the core's share rises at every forced current
    x2 = run_cases(G, out, [case("ELP", pol, sup, 27, jscale=2.0) for pol in (1, -1)], jobs)
    st["core_x2"] = dict(share_1x_2x=[[base[("ELP", c["pol"])]["share"]["core_junctions"][i], c["share"]["core_junctions"][i]]
                                      for c in x2 for i in (0, 20, 40)],
                         ok=all(b > a for c in x2 for a, b in zip(base[("ELP", c["pol"])]["share"]["core_junctions"],
                                                                  c["share"]["core_junctions"])))
    # 4. the MOS model's bulk junction: one chopper device, all of its terminals VF beyond the bulk, at tnom
    VF, KQ = 0.6, 8.617333262e-5
    st["junction"] = {}
    ok = True
    for mdl, dm, sgn in (("pfet_03v3", "diode_pd2nw_03v3", 1), ("nfet_03v3", "diode_nd2ps_03v3", -1)):
        d = next(x for x in G["chopper"]["devices"] if x["model"] == mdl)
        card, bins = model_card(mdl)
        nf = int(round(d["w"] / FINGER_W))
        geo = f"ad={d['ad']:.6e} as={d['as_']:.6e} pd={d['pd']:.6e} ps={d['ps']:.6e}"
        tn = card["tnom"]
        com = [f".temp {tn}", f"VA a 0 {sgn * VF}", "VB b 0 0"]
        sim = single(out, mdl, com + [f"X1 a a a b {mdl} w={d['w']:.6e} l={d['l']:.6e} nf={nf} m=1 {geo}"], ["i(vb)"])["i(vb)"]
        off = single(out, mdl + "_off", com + [f"X1 a a a b {mdl} w={d['w']:.6e} l={d['l']:.6e} nf={nf} m=1 {JUNCTION_OFF}"],
                     ["i(vb)"])["i(vb)"]
        dflt = single(out, mdl + "_default", com + [f"X1 a a a b {mdl} w={d['w']:.6e} l={d['l']:.6e} nf={nf} m=1"], ["i(vb)"])["i(vb)"]
        area, per = d["ad"] + d["as_"], max(d["pd"] - d["w"], 0) + max(d["ps"] - d["w"], 0)
        dl = f"D1 a b {dm} area={area:.6e} pj={per:.6e}" if sgn > 0 else f"D1 b a {dm} area={area:.6e} pj={per:.6e}"
        dio = single(out, mdl + "_diode", com + [dl], ["i(vb)"])["i(vb)"]
        hand = (card["jss"] * area + card["jsws"] * per + card["jswgs"] * d["w"]) * (math.exp(VF / (card["njs"] * KQ * (tn + 273.15))) - 1)
        e = dict(device=f"{mdl} W {d['w'] * 1e6:g} um ({nf} fingers), AS+AD {area * 1e12:.1f} um2, non-gate perimeter {per * 1e6:.1f} um",
                 forward_v=VF, temp_c=tn, model_bins_checked=bins, card=card, bulk_current_sim_a=abs(sim), hand_estimate_a=hand,
                 sim_over_hand=abs(sim) / hand, pdk_3v3_diode_a=abs(dio), sim_over_pdk_diode=abs(sim) / abs(dio),
                 bulk_current_junction_off_a=abs(off), bulk_current_without_areas_a=abs(dflt),
                 without_areas_over_extracted=abs(dflt) / abs(sim))
        e["ok"] = 0.97 < e["sim_over_hand"] < 1.03 and 0.9 < e["sim_over_pdk_diode"] < 1.1 and abs(off) < 1e-12 and sim * sgn > 0
        ok &= e["ok"]
        st["junction"][mdl] = e
    st["junction"]["ok"] = bool(ok)
    # 5. the channel: one n and one p chopper switch on, at mid-rail, 1 mV across (our records: 3.06 mS and 0.657 mS
    #    per 10 um finger, pex_rin.py)
    st["channel"] = {}
    ok = True
    for mdl, per_finger, vg in (("nfet_03v3", 3.06e-3, 3.3), ("pfet_03v3", 0.657e-3, 0.0)):
        d = next(x for x in G["chopper"]["devices"] if x["model"] == mdl)
        nf = int(round(d["w"] / FINGER_W))
        g = single(out, mdl + "_ron", [".temp 27", "VD d 0 1.6505", "VS s 0 1.6495", f"VG g 0 {vg}", f"VB b 0 {0 if mdl[0] == 'n' else 3.3}",
                                       f"X1 d g s b {mdl} w={d['w']:.6e} l={d['l']:.6e} nf={nf} m=1 ad={d['ad']:.6e} as={d['as_']:.6e} "
                                       f"pd={d['pd']:.6e} ps={d['ps']:.6e}"], ["i(vs)"])["i(vs)"] / 1e-3
        e = dict(fingers=nf, on_conductance_s=abs(g), record_s=per_finger * nf, ratio=abs(g) / (per_finger * nf))
        e["ok"] = 0.7 < e["ratio"] < 1.3
        ok &= e["ok"]
        st["channel"][mdl] = e
    st["channel"]["ok"] = bool(ok)
    st["all_ok"] = bool(st["kcl"]["ok"] and st["no_core"]["ok"] and st["core_x2"]["ok"] and st["junction"]["ok"] and st["channel"]["ok"])
    return st


# ------------------------------------------------------------------------------------------- main
def at(c, key, i_a):
    j = min(range(len(GRID)), key=lambda k: abs(math.log(GRID[k] / i_a)))
    return c["share"][key][j] if key in c["share"] else 0.0


def ngspice_version():
    r = subprocess.run(["ngspice", "--version"], capture_output=True, text=True)
    m = re.search(r"ngspice-\S+", r.stdout + r.stderr)
    return m.group(0) if m else None


def table(cases, title):
    print(f"\n{title}")
    print(f"{'case':66s} {'core junction share at 10u / 100u / 1m / 10m / 20m A':52s} {'V beyond DVDD (+) / ground (-) at 1m / 20m':44s} "
          f"I_inj for {WELL_REF_A * 1e3:g} mA in core")
    for c in cases:
        sh = " ".join(f"{100 * at(c, 'core_junctions', i):6.1f}%" for i in (1e-5, 1e-4, 1e-3, 1e-2, 2e-2))
        vk = "v_over_dvdd_v" if c["pol"] > 0 else "v_below_ground_v"
        vb = f"{c[vk][30]:.3f} / {c[vk][-1]:.3f} V"
        th = c.get("i_inj_at_core_ref_a")
        th2 = c.get("i_inj_at_core_2ref_a")
        ths = (f"{th * 1e3:.1f} mA" if th else f"> {c['i_inj_max_a'] * 1e3:.0f} mA") + (f" ({th2 * 1e3:.1f} mA for twice that)" if th2 else "")
        print(f"{c['id']:66s} {sh:52s} {vb:44s} {ths}")


def main():
    run = sys.argv[1]
    jobs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    out = os.path.join(run, "inj_split")
    os.makedirs(out, exist_ok=True)
    dump = os.path.join(run, "lvs_k309_chip_retry", "chip_top_dump.cir")
    G, devs, pins = gather(dump, os.path.join(run, "lvs_netgen", "chip_top_magic.spice"), os.path.join(run, "io_diff.json"))
    G["series_r"] = series_r(run)
    r15 = os.path.join(run, "lvs_k309_chip_r15ctl", "chip_top_dump.cir")
    G["same_in_r15"] = same_in_r15(r15, devs, pins) if os.path.exists(r15) else None
    print("devices on the pad nets (FGS, extracted):")
    for p in PADS:
        e = G["pads"][p]
        print(f"  {p}: {e['bond_pads']} bond pad(s); MOS with S/D on the net {len(e['mos'])}; core junction {e['core_junction_um2']}; "
              f"other {sorted(set(e['other']))}; pad diodes {e['pad_diode_check']}")
    print("  chopper:", G["chopper"]["gates"], "inner nodes", G["chopper"]["inner"])
    print("  same devices in r15's extraction:", G["same_in_r15"])
    print("series resistances:", {k: v for k, v in G["series_r"].items() if k != "sources"})

    main_cases = [case(p, pol, s, t) for p in PADS for pol in (1, -1) for s in SUPPLIES for t in TEMPS]
    var = []
    for pol in (1, -1):
        for s in SUPPLIES:
            for t in TEMPS:
                var += [case("ELP", pol, s, t, r_scale=0.0), case("ELP", pol, s, t, core_model="diode"),
                        case("ELP", pol, s, t, other="tied"), case("ELP", pol, s, t, diode_corner="ss"),
                        case("ELP", pol, s, t, diode_corner="ff")]
                if s[1] > 0:
                    var.append(case("ELP", pol, s, t, drops=True))
            var += [case("ELP", pol, s, 27, phase="B"), case("ELP", pol, s, 27, bonded=1), case("ELP", pol, s, 27, other="51k"),
                    case("ELP", pol, s, 27, core_model="diode", r_scale=0.0), case("ATP", pol, s, 27, far="open"),
                    case("VCM", pol, s, 27, far="open")]
    res = run_cases(G, out, main_cases + var, jobs)
    main_res, var_res = res[:len(main_cases)], res[len(main_cases):]
    st = selftest(G, out, res, jobs)

    for p in PADS:
        table([c for c in main_res if c["pad"] == p and c["temp"] == 27], f"{p}, 27 C, the network as extracted (MOS models, series resistances in)")
    table([c for c in main_res if c["pad"] == "ELP" and c["temp"] != 27], "ELP, 37 and 85 C")
    for v in sorted({c["variant"] for c in var_res}):
        for p in PADS:
            sel = [c for c in var_res if c["variant"] == v and c["temp"] == 27 and c["pad"] == p]
            if sel:
                table(sel, f"{p}, 27 C, variant {v}")
    print("\nself-tests:")
    for k, v in st.items():
        print(f"  {k}: {json.dumps(v)[:900]}")
    json.dump(dict(script="gf180/tapeout/chip/audit_fgs/inj_split.py", inputs=dict(klayout_extraction=dump, magic_extraction=os.path.join(run, "lvs_netgen", "chip_top_magic.spice"),
                               io_diff=os.path.join(run, "io_diff.json"), pad_rc=os.path.join(run, "pad_rc", "pad_rc.json"),
                               r15_klayout_extraction=r15 if os.path.exists(r15) else None, pdk_models=MODELS, pdk_io_cdl=IO_CDL,
                               ngspice=ngspice_version(), same_in_r15=G["same_in_r15"]),
                   note="DC, PDK models, gmin 1e-15. No parasitic bipolar or thyristor in the models: the split of the junction "
                        "current only, not a trigger current. share[x] = current leaving the pad net through x / forced current; "
                        "pad_p / pad_n: the driven electrode's pad diodes (to DVDD / from DVSS); oth_p / oth_n: the other "
                        "electrode's pad diodes (reached through the chopper); well / sub: the core's MOS bulk currents into the "
                        "AVDD n-wells / the AVSS substrate (share_by_side: the same by the electrode whose net the device is on); "
                        "oth_src: out through the other electrode's termination; far: channels to the far nodes of ATP / VCM "
                        "(held at the rails; variant far-open: on 1 Gohm); gate: gate sources. Every list runs along grid_a "
                        "(forced current, A). Positive forced current flows into the pad; v_over_dvdd_v / v_over_avdd_v / "
                        "v_below_ground_v: the bond's voltage beyond the rail. i_inj_at_core_ref_a: the forced current at which "
                        "the core's junction current (well for +, sub for -) is core_ref_a; i_inj_at_core_2ref_a: the same for twice "
                        "core_ref_a.",
                   grid_a=GRID, core_ref_a=WELL_REF_A, supplies=[dict(name=n, avdd=a, dvdd=d) for n, a, d in SUPPLIES], temps_c=TEMPS,
                   drops=dict(avdd_v=DROP_AVDD, avss_v=DROP_AVSS), devices=G["pads"], chopper=G["chopper"],
                   pad_cell_netlist=G["pad_cell_netlist"], pin_nets=G["pin_nets"], series_r=G["series_r"], cases=main_res,
                   variants=var_res, selftest=st), open(os.path.join(run, "inj_split.json"), "w"))
    print("\nINJ_SPLIT_DONE", os.path.join(run, "inj_split.json"), "self-tests", "PASS" if st["all_ok"] else "FAIL")
    if not st["all_ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
