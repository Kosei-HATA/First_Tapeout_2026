#!/usr/bin/env python3
"""The quantizer with its DVDD network as the layout has it (FGS audit item B6, 12/12, round 9).

Round 8 (supply_r_quant.py) put one resistor in series with the quantizer's whole DVDD pin (15 / 45 ohm: one / three
vias) and did not count the wires. The layout's network (chip/audit_fgs/supply_ladder_quant.py) is a tree: one Via3,
a Metal3 trunk 0.38 um wide and 392 um long, one Metal4 bus per row of comparators (1.0 um wide over the comparators,
0.38 um from there to the trunk), and per comparator one Via3 and a 0.38 um Metal3 wire with two taps (the latch
cell's PMOS, then the logic cell's). This script rewrites a copy of the extracted quantizer netlist:
  - every device with a terminal on DVDD goes to the node of its group: comparator e's latch group (the devices on
    C<e>.OA / OB / X / Y: the cross pair, the precharge devices, the two inverters), its logic group (the rest: the
    NOR gates and the output inverters), or the strobe driver's branch (the devices on CLKB / CLKQ). The devices per
    group and size must equal the layout's fingers per group and size (checked for every comparator);
  - the extracted capacitors on DVDD: the ones to a comparator's own nets go to that comparator's group; the one to
    CLKQ is split over the 31 latch groups; the rest (above all the 1.5 pF to the substrate: the n-wells) is split
    over all groups in proportion to their p+ contacts (--cap local) or left on the pin (--cap pin: no local
    capacitance but the devices' own, the unfavourable end);
  - the network's resistors, by the PDK's values as supply_r.py has them (nominal / high / hot; zero: x 1e-4, which
    must reproduce the run without the network).
The bench is adc_block_mc.py's static threshold bench as it is (see supply_r_quant.py), with the same --bias choices.
Added to the bench's results:
  - the time from the strobe to each comparator's own TH transition (the one strobe in the ramp at which its
    decision changes: the input is within one step, 0.2 mV, of its threshold there, so this is the decision delay at
    the smallest overdrive of the run; the digital side takes TH two MCLK periods, 61.0 ns, after the strobe);
  - the lowest level of DVDD at the nearest and the farthest comparators' groups and at the strobe driver.
--avss-r OHM puts one resistor between AVSS and the ground ends of the 62 preamp load resistors and the sources of the
quantizer's bias NMOS pair: the block's other single-via place (supply_cut_more.py: a Via3 and 7.6 um of 0.38 um
Metal4, 0.305 mA, 2.6 mV at the contacts by the nominal values and 7.8 mV by the high ones, i.e. 8.5 and 25.6 ohm).
--temp sets the deck's temperature (corner decks only: the PDK's resistor models follow it).
--ramp V0 V1 runs part of the ramp (a quick check: the zero network against none; 0.019 0.051: the comparators U22
to U30 alone with every time below 100 us, where ngspice's 6-digit times resolve 0.1 ns).
later: the measures of a run (the lowest DVDD, the current's peak) are minima over the whole run, and the run starts
from the DC operating point: its first strobe draws more than the later ones. `later --names JOB ...` runs a job's own
deck (the tb.spice in its folder) again for its first 33 strobes and reads the first strobe and the later ones apart
(runs/supply_r_qtree/later/JOB/res.json).

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_qtree.py run [--cases typical] [--tree none nominal high]
           [--bias bench] [--cap local] [--temp 27] [--ramp V0 V1] [--tmax 1.9n] [--sparse] [--pad-end] [--jobs 2]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_qtree.py report   (runs/supply_r_qtree/supply_r_qtree.json)
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_qtree.py later --names JOB [JOB ...] [--strobes 33] [--jobs 2]
           [--root gf180/tapeout/pex/runs/supply_r_quant]   (round 8's runs with one resistor in DVDD)
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_qtree.py selftest
"""
import argparse
import collections
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_r as S  # noqa: E402
import supply_r_bias as SB  # noqa: E402
import supply_r_quant as SQ  # noqa: E402

OUT = os.path.join(HERE, "runs", "supply_r_qtree")
LADDER = os.path.join(HERE, "..", "layout", "runs", "audit_fgs_20261209", "supply_ladder_quant.json")
PRE = "QD_"
LATCH_NETS = {"OA", "OB", "X", "Y"}                 # a device on one of these belongs to the latch cell (supply_ladder_quant: the group nearer to the bus)
LOGIC_NETS = {"Q", "QB", "QD", "Q1.M", "Q2.M"}      # a capacitor to one of these (or to TH<e>) goes to the logic group
STROBE_NETS = {"CLKB", "CLKQ", "CMP_STROBE"}
PROBE_UNITS = (0, 15, 16, 30)                       # the farthest and the nearest comparator of each row
T_CAPTURE = 2                                       # MCLK periods from the strobe to the digital side's capture of TH (e2)
TMAX = None
SPARSE = False                  # --sparse: ngspice's own sparse solver instead of KLU (the bench's decks ask for KLU)
PAD_END = False                 # --pad-end: the transient ends 1 ns after the bench's stop time (see _job)


def ladder():
    lad = json.load(open(LADDER))
    p = lad["places"]["DVDD quantizer"]
    assert len(p["units"]) == 31 and [u["unit"] for u in p["units"]] == list(range(31)) and len(p["other_groups"]) == 1 and not p["problems"]
    return lad


def size(tok):
    w = next(x.split("=")[1] for x in tok[6:] if x.lower().startswith("w="))
    ln = next(x.split("=")[1] for x in tok[6:] if x.lower().startswith("l="))
    assert w.endswith("u") and ln.endswith("u"), tok
    return f"W{float(w[:-1]):g}/L{float(ln[:-1]):g}"


def rewrite_quant(text, lad, rmodel, cap="local", move=None):
    """the eeg_quantizer netlist with the DVDD network in; returns (text, info). move: a device to put into the other
    group of its comparator (the self-test's fault)."""
    p = lad["places"]["DVDD quantizer"]
    ci, scale = S.RMODEL[rmodel]
    rvia = lad["rvia_ohm"][ci] * scale
    rsqs = {lad["rsq_ohm"][m][ci] for m in ("m2", "m3", "m4")}
    assert len(rsqs) == 1
    rsq = rsqs.pop() * scale
    units = {u["unit"]: u for u in p["units"]}
    (strobe,) = p["other_groups"].values()
    node = lambda n: "DVDD" if n == "IN" else PRE + n  # noqa: E731
    weight = {node(u[k]["node"]): u[k]["contacts"] for u in units.values() for k in ("near", "far")} | {node(strobe["node"]): strobe["contacts"]}
    assert len(weight) == 63 and sum(weight.values()) == p["source_contacts_total"], (len(weight), sum(weight.values()))
    wsum = sum(weight.values())
    assert PRE not in text and text.count(".subckt ") == 1
    out, ndev, ncap, ctot_in, ctot_out = [], 0, 0, 0.0, 0.0
    per = {e: {"near": collections.Counter(), "far": collections.Counter()} for e in units}
    others = []
    for ln in text.splitlines():
        tok = ln.split()
        if tok and tok[0][:1] in "Xx" and len(tok) > 5 and tok[5] in S.FETS and "DVDD" in tok[1:5]:
            es = {int(m.group(1) or m.group(2)) for t in tok[1:4] for m in [re.fullmatch(r"C(\d+)\..+|TH(\d+)", t)] if m}
            if es:
                assert len(es) == 1, ln
                e = es.pop()
                names = {t.split(".", 1)[1] for t in tok[1:4] if t.startswith(f"C{e}.")}
                grp = "near" if names & LATCH_NETS else "far"
                if move == tok[0]:
                    grp = "far" if grp == "near" else "near"
                n = node(units[e][grp]["node"])
                # the latch group's count: the devices with a source or drain on the supply; the logic group's: every device
                # (the layout's finger search counts both gates of a NOR gate's two-PMOS stack)
                if grp == "far" or "DVDD" in (tok[1], tok[3]):
                    per[e][grp][size(tok)] += 1
            else:
                assert set(tok[1:4]) - {"DVDD"} <= STROBE_NETS, ln
                n = node(strobe["node"])
                others.append(tok[0])
            tok[1:5] = [n if t == "DVDD" else t for t in tok[1:5]]
            out.append(" ".join(tok))
            ndev += 1
        elif tok and tok[0][:1] in "Cc" and len(tok) == 4 and "DVDD" in tok[1:3]:
            o = tok[1] if tok[2] == "DVDD" else tok[2]
            assert o != "DVDD", ln
            val = float(tok[3])
            ctot_in += val
            m = re.fullmatch(r"C(\d+)\.(.+)", o)
            m2 = re.fullmatch(r"TH(\d+)", o)
            if m:
                to = [(node(units[int(m.group(1))]["far" if m.group(2) in LOGIC_NETS else "near"]["node"]), 1.0)]
            elif m2:
                to = [(node(units[int(m2.group(1))]["far"]["node"]), 1.0)]
            elif o == "CLKQ":
                to = [(node(units[e]["near"]["node"]), 1 / 31) for e in sorted(units)]
            elif o in STROBE_NETS:
                to = [(node(strobe["node"]), 1.0)]
            elif cap == "local":
                to = [(n, w / wsum) for n, w in weight.items()]
            else:
                assert cap == "pin", cap
                to = [("DVDD", 1.0)]
            for i, (n, share) in enumerate(to):
                out.append(f"{tok[0]}{'' if len(to) == 1 else f'_{i}'} {o} {n} {val * share:.6e}")
                ctot_out += val * share
            ncap += 1
        elif tok[:1] == [".ends"]:
            for i, r in enumerate(p["resistors"]):
                ohm = rvia / r[3] if r[2] == "via" else rsq * r[4]
                assert r[2] in ("via", "wire") and ohm > 0, r
                out.append(f"RQT{i} {node(r[0])} {node(r[1])} {ohm:.6e}")
            out.append(ln)
        else:
            assert "DVDD" not in tok[1:] or tok[0] == ".subckt", ln
            out.append(ln)
    want = p["group_fingers_max"]
    bad = [e for e in per if dict(per[e]["near"]) != want["near"] or dict(per[e]["far"]) != want["far"]]
    info = dict(devices=ndev, capacitors=ncap, resistors=len(p["resistors"]), cap_in_f=ctot_in, cap_out_f=ctot_out, strobe_devices=others, units_not_matching_layout=bad,
                rvia_ohm=rvia, rsq_ohm=rsq, unit0=dict(near=dict(per[0]["near"]), far=dict(per[0]["far"])), layout=want)
    return "\n".join(out) + "\n", info


def ground_r(text, ohm):
    """the ground ends of the 62 preamp load resistors and the source side of the two bias NMOS (gate on IQ) behind one
    resistor to AVSS; their substrate terminals stay on AVSS"""
    assert "QS_G" not in text and ohm > 0
    out, nres, nfet = [], 0, 0
    for ln in text.splitlines():
        tok = ln.split()
        if tok and tok[0][:1] in "Xx" and len(tok) > 4 and tok[4] == "ppolyf_u_1k" and "AVSS" in tok[1:3] and re.fullmatch(r"C\d+\.VO[PN]", tok[2] if tok[1] == "AVSS" else tok[1]):
            tok[1:3] = ["QS_G" if t == "AVSS" else t for t in tok[1:3]]
            nres += 1
            out.append(" ".join(tok))
        elif tok and tok[0][:1] in "Xx" and len(tok) > 5 and tok[5] == "nfet_03v3" and tok[2] == "IQ" and "AVSS" in (tok[1], tok[3]):
            tok[1], tok[3] = ("QS_G" if tok[1] == "AVSS" else tok[1]), ("QS_G" if tok[3] == "AVSS" else tok[3])
            nfet += 1
            out.append(" ".join(tok))
        elif tok[:1] == [".ends"]:
            out += [f"RQG AVSS QS_G {ohm:.6e}", ln]
        else:
            out.append(ln)
    assert nres == 62 and nfet == 2, (nres, nfet)
    return "\n".join(out) + "\n"


def check(info):
    assert info["devices"] == 31 * 14 + 2 and len(info["strobe_devices"]) == 2, info["devices"]
    assert not info["units_not_matching_layout"], (info["units_not_matching_layout"][:5], info["unit0"], info["layout"])
    assert abs(info["cap_out_f"] - info["cap_in_f"]) < 1e-18 * max(1.0, info["cap_in_f"] / 1e-15), (info["cap_in_f"], info["cap_out_f"])


def path_ohm(text, to):
    """the resistance from the DVDD pin to a node, from the written RQT lines alone (numpy)"""
    rs = [ln.split() for ln in text.splitlines() if ln.startswith("RQT")]
    names = sorted({a for r in rs for a in r[1:3]})
    ix = {n: i for i, n in enumerate(names)}
    g = np.zeros((len(names), len(names)))
    for r in rs:
        i, j, y = ix[r[1]], ix[r[2]], 1 / float(r[3])
        g[i, i] += y
        g[j, j] += y
        g[i, j] -= y
        g[j, i] -= y
    keep = [i for n, i in ix.items() if n != "DVDD"]
    cur = np.zeros(len(names))
    cur[ix[to]] = 1.0
    v = np.linalg.solve(g[np.ix_(keep, keep)], cur[keep])
    return float(v[keep.index(ix[to])])


def tree_file(tree, cap, avss_r=0.0):
    M = S.bench()
    d = os.path.join(OUT, "nets")
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, f"eeg_quantizer_tree_{tree}_cap{cap}" + (f"_g{avss_r:g}" if avss_r else "") + ".spice")
    text, info = open(M.net("eeg_quantizer")).read(), None
    if tree != "none":
        text, info = rewrite_quant(text, ladder(), tree, cap)
        check(info)
    if avss_r:
        text = ground_r(text, avss_r)
    if not os.path.exists(f) or open(f).read() != text:          # other drivers may be reading it: replace in one step, and only when it differs
        tmp = f"{f}.{os.getpid()}.{threading.get_ident()}.tmp"
        open(tmp, "w").write(text)
        os.replace(tmp, f)
    return f, info


def probes(lad):
    p = lad["places"]["DVDD quantizer"]
    out = {}
    for e in PROBE_UNITS:
        out[f"u{e}_latch"] = p["units"][e]["near"]["node"]
        out[f"u{e}_logic"] = p["units"][e]["far"]["node"]
    (strobe,) = p["other_groups"].values()
    out["strobe"] = strobe["node"]
    return {k: f"xq.{PRE}{n}".lower() for k, n in out.items()}


def folder(corner, bias, tree, cap, temp, ramp, avss_r=0.0):
    return os.path.join(OUT, f"q_{corner}_{bias}_{tree}" + ("" if cap == "local" else f"_cap{cap}") + (f"_g{avss_r:g}" if avss_r else "") + ("" if temp == 27 else f"_t{temp:g}")
                        + (f"_ramp{ramp[0] * 1e3:g}_{ramp[1] * 1e3:g}" if ramp else "") + (f"_tmax{TMAX}" if TMAX else "") + ("_sparse" if SPARSE else "") + ("_pad" if PAD_END else ""))


def delays(tc, t0, tf):
    """the time from the frame's strobe to a crossing at tc (s)"""
    return [None if t is None else float((t - t0) % tf) for t in tc]


def job(corner, bias, tree, cap="local", temp=27.0, ramp=None, force=False, avss_r=0.0):
    d = folder(corner, bias, tree, cap, temp, ramp, avss_r)
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    os.makedirs(d, exist_ok=True)
    lock = os.path.join(d, "RUNNING")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        owner = open(lock).read().strip()
        alive = True
        if owner.isdigit():
            try:
                os.kill(int(owner), 0)
            except ProcessLookupError:
                alive = False
            except PermissionError:
                pass
        if alive:
            return dict(job=os.path.basename(d), ok=True, skipped="another driver is running it")
        os.remove(lock)
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        return _job(corner, bias, tree, cap, temp, ramp, avss_r)
    finally:
        os.remove(lock)


def pad_end(deck, pad=1e-9):
    """The bench's stop time is a whole number of frames, written with 11 digits: it lies some 1e-17 s off the clock edge
    at the same instant, and a run can stop there at its very last point ("Timestep too small; time = tstop, timestep =
    2.5e-21": three of the four upper-ramp runs with both networks, 12/12). One nanosecond more puts the stop time clear
    of the edge; the measures' windows and the points written on the MCLK grid stay as they are."""
    tr = re.findall(r"^tran (\S+) (\S+) 0 (\S+)$", deck, re.M)
    assert len(tr) == 1 and len(re.findall(r"^tran ", deck, re.M)) == 1, "one tran line expected"
    step, tstop, tmax = tr[0]
    assert pad < float(step), "the pad must stay below one output step"
    return deck.replace(f"tran {step} {tstop} 0 {tmax}", f"tran {step} {float(tstop) + pad:.10e} 0 {tmax}")


def _job(corner, bias, tree, cap, temp, ramp, avss_r=0.0):
    M = S.bench()
    case = ("corner", corner)
    d = folder(corner, bias, tree, cap, temp, ramp, avss_r)
    q = M.quant_cfg(case)
    assert q["nm"] == 8 and abs(q["step"] - 0.2e-3) < 1e-12, q
    v0, v1 = ramp or (q["v0"], q["v1"])
    if bias == "bench":
        deck = M.quant_deck(case, q["nm"], v0, v1, q["step"])
    else:
        SB.OUT = OUT                                    # the rewritten bias netlists go under this script's folder
        deck = SQ.bias_deck(corner, bias, ramp)
    info = None
    if tree != "none" or avss_r:
        inc = f".include {M.net('eeg_quantizer')}\n"
        assert deck.count(inc) == 1
        f, info = tree_file(tree, cap, avss_r)
        deck = deck.replace(inc, f".include {f}\n")
    if temp != 27:
        assert deck.count(".temp 27\n") == 1 and "res_mm_temp" not in deck
        deck = deck.replace(".temp 27\n", f".temp {temp:g}\n")
    pr = probes(ladder()) if tree != "none" else {}
    gnd = {"gnd": "xq.qs_g"} if avss_r else {}
    assert deck.count(" i(vdvdd) i(vmiq)") == 1
    deck = deck.replace(" i(vdvdd) i(vmiq)", " i(vdvdd) " + "".join(f"v({n}) " for n in (pr | gnd).values()) + "i(vmiq)")
    if SPARSE:
        # bias high + tree high stops at the transient's first point with KLU ("Timestep too small; initial timepoint",
        # typical and ff, also with --tmax 1.9n, 1.7n and with gear); the same deck without "klu" goes on (12/12)
        assert deck.count(".options klu ") == 1
        deck = deck.replace(".options klu ", ".options ")
    if TMAX:
        assert len(re.findall(r"^tran \S+ \S+ 0 2n$", deck, re.M)) == 1
        deck = re.sub(r"^(tran \S+ \S+ 0) 2n$", rf"\g<1> {TMAX}", deck, flags=re.M)
    if PAD_END:
        deck = pad_end(deck)
    a = re.search(r"meas tran idvdd avg i\(vdvdd\) (from=\S+ to=\S+)\n", deck)
    assert a
    n = int(round((v1 - v0) / q["step"]))
    tf, t0 = q["nm"] * M.TM, 4 * M.TM
    add = f"meas tran idq_pk min i(vdvdd) {a.group(1)}\n" + "".join(f"meas tran vmin_{k} min v({nd}) {a.group(1)}\n" for k, nd in pr.items())
    # the level just before the last strobe (the precharge back after a strobe): the farthest comparator's latch group
    if pr:
        add += f"meas tran vpre_u0 find v({pr['u0_latch']}) at={t0 + (n - 1) * tf - 0.5e-9:.10e}\n"
    if gnd:
        add += f"meas tran vgnd_avg avg v({gnd['gnd']}) {a.group(1)}\nmeas tran vgnd_max max v({gnd['gnd']}) {a.group(1)}\n"
    add += "".join(f"meas tran tca{k} when v(th{k})=1.65 cross=1\nmeas tran tcb{k} when v(th{k})=1.65 cross=last\n" for k in range(31))
    deck = deck.replace(a.group(0), a.group(0) + add)
    assert deck.index(add) < deck.index("linearize ")      # on the raw time points, before the bench puts the vectors on the MCLK grid
    log, err, dt = M.run_deck(d, deck, ["out.csv"])          # log: ngspice's whole output (run.log on disk keeps its first and last 150 lines)
    res = dict(job=os.path.basename(d), case=corner, bias=bias, tree=tree, cap=cap, temp=temp, ramp=list(ramp) if ramp else None, avss_r=avss_r, ok=err is None, error=err, seconds=round(dt))
    if TMAX:
        res["tmax"] = TMAX
    if SPARSE:
        res["solver"] = "sparse"
    if PAD_END:
        res["pad_end"] = True
    if info:
        res["network"] = {k: info[k] for k in ("devices", "capacitors", "resistors", "rvia_ohm", "rsq_ohm")}
    if err is None:
        try:
            res |= parse(d, log, list(pr), bool(gnd), q, v0, v1)
        except Exception as e:
            res.update(ok=False, error=f"parse: {type(e).__name__}: {str(e)[:300]}")
    json.dump(res, open(os.path.join(d, "res.json"), "w"), indent=1)
    return res


def parse(d, txt, pr, gnd, q, v0, v1):
    """the run's numbers from ngspice's output (txt) and out.csv (removed by the bench's parser)"""
    M = S.bench()
    tf, t0 = q["nm"] * M.TM, 4 * M.TM
    v = M.read_vals(txt)
    # the measured values first: quant_parse removes out.csv, so nothing may fail after it
    meas = dict(iavdd_a=-v["iavdd"], idvdd_a=-v["idvdd"], iq_a=v["iq"], irefp_a=-v["irefp"], idvdd_pk_a=-v["idq_pk"],
                vmin={k: v[f"vmin_{k}"] for k in pr}, vpre_u0=v["vpre_u0"] if pr else None,
                vgnd_avg=v["vgnd_avg"] if gnd else None, vgnd_max=v["vgnd_max"] if gnd else None)
    first = [v.get(f"tca{k}") for k in range(31)]
    last = [v.get(f"tcb{k}") for k in range(31)]
    meas |= dict(t_first_s=first, t_last_s=last, delay_s=delays(last, t0, tf), delay_first_s=delays(first, t0, tf),
                 strobe_index=[None if t is None else int((t - t0) // tf) for t in last],
                 crossings_differ=[k for k in range(31) if first[k] is not None and last[k] is not None and abs(first[k] - last[k]) > 1e-12])
    thr, width, nbub, vbub = M.quant_parse(d, q["nm"], v0, v1, q["step"])
    return dict(thr_v=[float(x) for x in thr], nonmono_width_v=[float(x) for x in width], bubble_strobes=nbub, bubble_inputs_v=vbub) | meas


def reparse():
    """runs whose simulation ended but whose numbers were not read (12/12: the first version read the log as a file):
    read them from the folder's run.log (its last 150 lines hold the measured values of a full ramp) and out.csv"""
    M = S.bench()
    n = 0
    for name in sorted(os.listdir(OUT)):
        d = os.path.join(OUT, name)
        rj = os.path.join(d, "res.json")
        if not os.path.exists(rj):
            continue
        r = json.load(open(rj))
        if r["ok"] or not str(r.get("error", "")).startswith("parse:") or not os.path.exists(os.path.join(d, "out.csv")):
            continue
        q = M.quant_cfg(("corner", r["case"]))
        v0, v1 = r["ramp"] or (q["v0"], q["v1"])
        try:
            got = parse(d, open(os.path.join(d, "run.log")).read(), list(probes(ladder())) if r["tree"] != "none" else [], bool(r.get("avss_r")), q, v0, v1)
            r.update(ok=True, error=None, reparsed_from="run.log")
            r |= got
            n += 1
        except Exception as e:
            r.update(ok=False, error=f"parse: {type(e).__name__}: {str(e)[:300]}")
        r.setdefault("avss_r", 0.0)
        json.dump(r, open(rj, "w"), indent=1)
        print(show(r))
    print(f"{n} runs read again")


LATER_N = 33                    # strobes of the `later` diagnostic: the first one and 32 after it
LATER_LEAD = 20e-9              # s: a frame's window starts this long before its strobe


def later_deck(deck, n, tm):
    """A job's deck cut to its first n strobes, with the minima read per window: the first frame (the strobe at 4 MCLK,
    from the DC operating point) and the frames after it. Returns (deck, probe names, window of the first frame,
    window of the later frames). The job's own measures and its output file are dropped."""
    tf, t0 = 8 * tm, 4 * tm
    tr = re.findall(r"^tran (\S+) (\S+) 0 (\S+)$", deck, re.M)
    assert len(tr) == 1 and len(re.findall(r"^tran ", deck, re.M)) == 1, "one tran line expected"
    step, tstop, tmax = tr[0]
    a0, a1 = max(t0 - LATER_LEAD, 0.0), t0 + tf - LATER_LEAD
    tend = t0 + n * tf - LATER_LEAD - 1.3e-9          # off the clock's edges (half an MCLK period is 15.3 ns)
    assert tend < float(tstop), "the job's run is shorter than the diagnostic"
    pr = re.findall(r"^meas tran vmin_(\w+) min v\((\S+)\) ", deck, re.M)
    pr += [("dq", nd) for nd in re.findall(r"^meas tran vdq_min min v\((\S+)\) ", deck, re.M)]     # supply_r_quant.py's decks (round 8): the quantizer's DVDD pin behind one resistor
    head = deck[:deck.index("tran " + step)]
    assert ".control" in head and "meas " not in head
    add = f"tran {step} {tend:.10e} 0 {tmax}\n"
    add += f"meas tran ipk_first min i(vdvdd) from={a0:.10e} to={a1:.10e}\nmeas tran ipk_later min i(vdvdd) from={a1:.10e} to={tend:.10e}\n"
    for k, nd in pr:
        add += f"meas tran vfirst_{k} min v({nd}) from={a0:.10e} to={a1:.10e}\nmeas tran vlater_{k} min v({nd}) from={a1:.10e} to={tend:.10e}\n"
    # frame by frame at the deepest probe (the far end of the upper row), to see the spread over the later strobes
    for k, nd in pr:
        if k == "u16_latch":
            for i in range(1, n):
                f0 = t0 + i * tf - LATER_LEAD
                add += f"meas tran vfr{i} min v({nd}) from={f0:.10e} to={min(f0 + tf, tend):.10e}\n"
    add += "".join(f"meas tran tcb{k} when v(th{k})=1.65 cross=last\n" for k in range(31))
    return head + add + "quit\n.endc\n.end\n", [k for k, _ in pr], (a0, a1), (a1, tend)


def later_job(name, n=LATER_N, force=False, root=None):
    M = S.bench()
    src = os.path.join(root or OUT, name, "tb.spice")
    d = os.path.join(OUT, "later", name)
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    deck, pr, w0, w1 = later_deck(open(src).read(), n, M.TM)
    log, err, dt = M.run_deck(d, deck)
    res = dict(job=name, strobes=n, first_window_s=list(w0), later_window_s=list(w1), ok=err is None, error=err, seconds=round(dt))
    if root:
        res["root"] = os.path.relpath(os.path.realpath(root), HERE)
    if err is None:
        v = M.read_vals(log)
        res |= dict(ipk_first_a=-v["ipk_first"], ipk_later_a=-v["ipk_later"], vfirst={k: v[f"vfirst_{k}"] for k in pr}, vlater={k: v[f"vlater_{k}"] for k in pr})
        fr = [v[f"vfr{i}"] for i in range(1, n) if f"vfr{i}" in v]
        if fr:
            assert len(fr) == n - 1, (name, len(fr))
            res["u16_latch_frames_v"] = [min(fr), max(fr)]
        # the strobes after the first at which a comparator's decision changes (its TH's last crossing)
        res["changes_later"] = sum(1 for k in range(31) if v.get(f"tcb{k}", 0.0) > w1[0])
        # against the job's own result: its minima over the whole run
        jr = os.path.join(root or OUT, name, "res.json")
        if os.path.exists(jr):
            j = json.load(open(jr))
            if j.get("ok") and "idvdd_pk_a" in j:
                res["job_ipk_a"] = j["idvdd_pk_a"]
                res["job_vmin"] = j.get("vmin") or {}
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(rj, "w"), indent=1)
    return res


def show_later(r):
    if not r["ok"]:
        return f"{r['job']:42s} FAILED {r['error']}"
    s = f"{r['job']:42s} I(DVDD) peak: first strobe {r['ipk_first_a'] * 1e3:6.2f} mA, later {r['ipk_later_a'] * 1e3:6.2f} mA ({r['strobes'] - 1} strobes, {r['changes_later']} with a decision change)"
    if r["vfirst"]:
        s += "\n" + " " * 43 + "lowest DVDD first / later: " + ", ".join(f"{k} {r['vfirst'][k]:.3f} / {r['vlater'][k]:.3f}" for k in r["vfirst"])
        if "u16_latch_frames_v" in r:
            s += f"\n" + " " * 43 + f"u16_latch, frame by frame after the first: {r['u16_latch_frames_v'][0]:.4f} to {r['u16_latch_frames_v'][1]:.4f} V"
    if "job_ipk_a" in r:
        s += "\n" + " " * 43 + f"the job's whole run: peak {r['job_ipk_a'] * 1e3:.2f} mA" + ("" if not r.get("job_vmin") else ", lowest DVDD " + ", ".join(f"{k} {x:.3f}" for k, x in r["job_vmin"].items()))
    return s


def stats(x):
    x = np.array([np.nan if q is None else q for q in x], float)
    return dict(n=int(np.sum(~np.isnan(x))), median=float(np.nanmedian(x)), max=float(np.nanmax(x)), min=float(np.nanmin(x)))


def show(r):
    if not r["ok"]:
        return f"{r['job']:36s} FAILED {r['error']}"
    dl = stats(r["delay_s"])
    s = (f"{r['job']:36s} I(DVDD) avg {r['idvdd_a'] * 1e6:6.2f} uA, peak {r['idvdd_pk_a'] * 1e3:6.3f} mA  bubbles {r['bubble_strobes']}  non-monotonic {sum(1 for x in r['nonmono_width_v'] if x)}  "
         f"TH delay ns: median {dl['median'] * 1e9:.3f}, max {dl['max'] * 1e9:.3f} ({dl['n']} comparators)  ({r['seconds']} s)")
    if r.get("vgnd_avg") is not None:
        s += f"\n{'':36s} ground of the preamp loads: {r['vgnd_avg'] * 1e3:.2f} mV on average, {r['vgnd_max'] * 1e3:.2f} mV at most"
    if r.get("vmin"):
        s += f"\n{'':36s} lowest DVDD: " + ", ".join(f"{k} {x:.3f}" for k, x in r["vmin"].items()) + (f"; before the last strobe at U0 {r['vpre_u0']:.4f} V" if r.get("vpre_u0") is not None else "")
    return s


def baseline_of(r, res):
    """The run a result is compared with: the same corner, temperature and ramp with the bench's bias, no tree, no
    resistance in the ground and the capacitance at the groups; of those the one with the same largest time step
    (--tmax) and solver (--sparse), else the one with the defaults. A baseline run with its own --tmax or --sparse is
    compared with the default baseline (what the step or the solver alone changes); the default baseline has none."""
    num = lambda x: (x.get("tmax"), x.get("solver"))  # noqa: E731
    cands = [x for x in res if x["ok"] and x["case"] == r["case"] and x["bias"] == "bench" and x["tree"] == "none" and x["temp"] == r["temp"] and x["ramp"] == r["ramp"]
             and not x.get("avss_r") and x.get("cap", "local") == "local"]
    if any(x is r for x in cands):
        return next((x for x in cands if x is not r and num(x) == (None, None)), None) if num(r) != (None, None) else None
    return next((x for x in cands if num(x) == num(r)), next((x for x in cands if num(x) == (None, None)), cands[0] if cands else None))


def report():
    res = []
    for n in sorted(os.listdir(OUT)):
        f = os.path.join(OUT, n, "res.json")
        if os.path.exists(f):
            res.append(json.load(open(f)))
    out = []
    for r in res:
        base = baseline_of(r, res)
        print(show(r))
        if r["ok"] and base is not None and base is not r:
            d = np.array(r["thr_v"]) - np.array(base["thr_v"])
            a, b = np.array([np.nan if q is None else q for q in r["delay_s"]], float), np.array([np.nan if q is None else q for q in base["delay_s"]], float)
            same = np.array(r["strobe_index"], float) == np.array(base["strobe_index"], float)        # the decision changes at the same strobe: the same overdrive
            dd = (a - b)[same]
            r["against"] = dict(base=base["job"], differing=int(np.sum(np.abs(d) > 1e-9)), max_mv=float(np.nanmax(np.abs(d)) * 1e3), rms_mv=float(np.sqrt(np.nanmean(d ** 2)) * 1e3),
                                same_strobe=int(same.sum()), delay_diff_ns=dict(median=float(np.nanmedian(dd) * 1e9), max=float(np.nanmax(dd) * 1e9), min=float(np.nanmin(dd) * 1e9)) if same.any() else None,
                                delay_ratio_median=float(np.nanmedian(a[same] / b[same])) if same.any() else None,
                                iq_ratio=r["iq_a"] / base["iq_a"], idvdd_ratio=r["idvdd_a"] / base["idvdd_a"])
            x = r["against"]
            print(f"{'':36s} against {x['base']}: thresholds differing {x['differing']} of 31 (max {x['max_mv']:.2f} mV); TH delay at the same strobe ({x['same_strobe']} comparators): "
                  + (f"median {x['delay_diff_ns']['median']:+.3f} ns, range {x['delay_diff_ns']['min']:+.3f} to {x['delay_diff_ns']['max']:+.3f} ns, ratio {x['delay_ratio_median']:.3f}" if x["delay_diff_ns"] else "-"))
        if r["ok"]:
            M = S.bench()
            r["capture_s"] = T_CAPTURE * M.TM
            r["delay_max_over_capture"] = stats(r["delay_s"])["max"] / r["capture_s"]
        out.append(r)
    json.dump(out, open(os.path.join(OUT, "supply_r_qtree.json"), "w"), indent=1)
    return out


def selftest():
    M = S.bench()
    lad = ladder()
    src = open(M.net("eeg_quantizer")).read()
    ok = True
    for tree, cap in (("nominal", "local"), ("high", "local"), ("hot", "pin"), ("zero", "local")):
        text, info = rewrite_quant(src, lad, tree, cap)
        check(info)
        body = [ln for ln in text.splitlines() if not ln.startswith(".subckt")]
        left = [ln for ln in body if "DVDD" in ln.split()]
        # the pin stays on: the first via's resistor, and with --cap pin the capacitors that are not a comparator's own
        want_left = 1 + (0 if cap == "local" else sum(1 for ln in src.splitlines() if ln.startswith("CP") and "DVDD" in ln.split()[1:3]
                                                      and not re.search(r" (C\d+\.\S+|TH\d+|CLKQ|CLKB|CMP_STROBE) ", ln + " ")))
        ok &= len(left) == want_left
        ok &= info["resistors"] == len(lad["places"]["DVDD quantizer"]["resistors"]) and sum(1 for ln in body if ln.startswith("RQT")) == info["resistors"]
        ok &= len(text.splitlines()) > len(src.splitlines()) + info["resistors"] - 1
        if tree in ("nominal", "high"):
            u = lad["places"]["DVDD quantizer"]["units"]
            for e, k, key in ((0, "far", "path_ohm_far"), (15, "near", "path_ohm_near"), (30, "far", "path_ohm_far")):
                got, want = path_ohm(text, PRE + u[e][k]["node"]), lad["summary"][tree][key][e]
                ok &= abs(got - want) < 2e-3
                print(f"   {tree}: U{e} {k}: {got:.3f} ohm from the written netlist, {want:.3f} ohm in the ladder's summary")
        print(f"   {tree}/{cap}: devices {info['devices']}, capacitors {info['capacitors']} ({info['cap_in_f'] * 1e12:.4f} pF in, {info['cap_out_f'] * 1e12:.4f} pF out), resistors {info['resistors']}, "
              f"on the pin {len(left)}; unit 0 {info['unit0']} | layout {info['layout']}")
    # faults: a latch device in the logic group must fail the count; a missing resistor must leave a node unreachable
    dev = next(ln.split()[0] for ln in src.splitlines() if re.search(r" C7\.OA .*pfet_03v3", ln) and ln.split()[3] == "DVDD")
    _, info = rewrite_quant(src, lad, "nominal", "local", move=dev)
    ok &= info["units_not_matching_layout"] == [7]
    text, _ = rewrite_quant(src, lad, "nominal", "local")
    feed = [ln for ln in text.splitlines() if ln.startswith("RQT") and "DVDD" in ln.split()[1:3]]
    ok &= len(feed) == 1                                 # the first via: the only resistor on the pin
    cut = "\n".join(ln for ln in text.splitlines() if ln not in feed)
    try:
        r = path_ohm(cut, PRE + lad["places"]["DVDD quantizer"]["units"][0]["far"]["node"])
        ok &= not np.isfinite(r) or abs(r) > 1e9
    except (np.linalg.LinAlgError, KeyError):
        pass
    d = delays([4 * 30.5e-9 + 17 * 244e-9 + 3.2e-9, None], 4 * 30.5e-9, 244e-9)
    ok &= abs(d[0] - 3.2e-9) < 1e-15 and d[1] is None
    g = ground_r(src, 25.6)
    ok &= g.count(" QS_G") == 62 + 2 + 1 and g.count("RQG AVSS QS_G 2.560000e+01") == 1 and len(g.splitlines()) == len(src.splitlines()) + 1
    ok &= sum(1 for a, b in zip(src.splitlines(), g.splitlines()) if a.split() != b.split()) == 64 + 1      # 64 devices, then .ends moved down by the resistor
    pr = probes(lad)
    ok &= len(pr) == 9 and all(n.startswith("xq.qd_") and n == n.lower() for n in pr.values())
    # the baseline a result is compared with
    mk = lambda case="typical", bias="bench", tree="none", tmax=None, **kw: dict(dict(ok=True, case=case, bias=bias, tree=tree, temp=27.0, ramp=None, tmax=tmax, cap="local", avss_r=0.0), **kw)  # noqa: E731
    b0, b1, g, h, n, pin = mk(), mk(tmax="1.9n"), mk(avss_r=31.0), mk(bias="high", tree="high", tmax="1.9n"), mk(tree="nominal"), mk(tree="high", cap="pin")
    sb, sh, sn = mk("ss", tmax="1.9n"), mk("ss", "high", "high", "1.9n"), mk("ss", tree="nominal")
    hot0, hot1, bad = mk(temp=85.0), mk(tree="hot", temp=85.0), mk("ff", ok=False)
    allr = [g, b1, b0, h, n, pin, sb, sh, sn, hot0, hot1, bad]
    okb = baseline_of(h, allr) is b1 and baseline_of(n, allr) is b0 and baseline_of(g, allr) is b0 and baseline_of(pin, allr) is b0
    okb &= baseline_of(b0, allr) is None and baseline_of(b1, allr) is b0 and baseline_of(sb, allr) is None
    okb &= baseline_of(sh, allr) is sb and baseline_of(sn, allr) is sb and baseline_of(hot1, allr) is hot0 and baseline_of(mk("ff", tree="high"), allr) is None
    sp0, sp1 = mk("ff", solver="sparse"), mk("ff", "high", "high", solver="sparse")
    f0 = mk("ff")
    okb &= baseline_of(sp1, allr + [f0, sp0]) is sp0 and baseline_of(sp1, allr + [f0]) is f0 and baseline_of(sp0, allr + [f0, sp0]) is f0 and baseline_of(f0, allr + [f0, sp0]) is None
    print("   baselines:", "ok" if okb else "FAILED")
    ok &= okb
    # the `later` deck: windows, measures, what is dropped; a deck with two tran lines and a run that is too short are refused
    tm = 1 / 32.768e6
    toy = (".control\nset noaskquit\ntran 3e-08 3.9e-05 0 2n\nmeas tran idvdd avg i(vdvdd) from=1e-07 to=3.9e-05\nmeas tran idq_pk min i(vdvdd) from=1e-07 to=3.9e-05\n"
           "meas tran vmin_u0_latch min v(xq.a) from=1e-07 to=3.9e-05\nmeas tran vmin_u16_latch min v(xq.b) from=1e-07 to=3.9e-05\nlinearize v(vd)\nwrdata out.csv v(vd)\nquit\n.endc\n.end\n")
    dk, pr, w0, w1 = later_deck(toy, 5, tm)
    okl = pr == ["u0_latch", "u16_latch"] and "wrdata" not in dk and "linearize" not in dk and "vmin_" not in dk and "idq_pk" not in dk and dk.count("tran 3e-08") == 1
    okl &= abs(w0[1] - (12 * tm - 20e-9)) < 1e-15 and w1[0] == w0[1] and abs(w1[1] - (44 * tm - 21.3e-9)) < 1e-15 and w0[0] > 0
    okl &= dk.count("meas tran vfr") == 4 and dk.count("meas tran vfirst_") == 2 and dk.count("meas tran vlater_") == 2 and dk.count("meas tran tcb") == 31
    okl &= f"from={w1[0]:.10e} to={w1[1]:.10e}" in dk and dk.rstrip().endswith(".end")
    for bad in (toy.replace("linearize", "tran 3e-08 1e-05 0 2n\nlinearize"), toy.replace("3.9e-05 0 2n", "1e-06 0 2n")):
        try:
            later_deck(bad, 5, tm)
            okl = False
        except AssertionError:
            pass
    pd = pad_end(toy)
    okl &= "tran 3e-08 3.9001000000e-05 0 2n\n" in pd and pd.count("tran ") == toy.count("tran ") and pd.replace("3.9001000000e-05 0 2n", "3.9e-05 0 2n") == toy
    try:
        pad_end(toy, 4e-8)
        okl = False
    except AssertionError:
        pass
    print("   later deck:", "ok" if okl else "FAILED")
    ok &= okl
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "reparse", "later", "selftest"])
    ap.add_argument("--names", nargs="+", default=[], help="later: the jobs (folders under runs/supply_r_qtree)")
    ap.add_argument("--strobes", type=int, default=LATER_N)
    ap.add_argument("--root", help="later: the folder that holds the jobs' folders (default runs/supply_r_qtree; runs/supply_r_quant for round 8's runs)")
    ap.add_argument("--cases", nargs="+", default=["typical"])
    ap.add_argument("--tree", nargs="+", default=["none", "nominal", "high"], choices=("none",) + tuple(S.RMODEL))
    ap.add_argument("--bias", nargs="+", default=["bench"], choices=["bench", "none", "nominal", "high"])
    ap.add_argument("--cap", default="local", choices=["local", "pin"])
    ap.add_argument("--temp", type=float, default=27.0)
    ap.add_argument("--avss-r", type=float, default=0.0, help="ohm between AVSS and the ground of the preamp loads and the bias NMOS pair")
    ap.add_argument("--ramp", nargs=2, type=float)
    ap.add_argument("--tmax")
    ap.add_argument("--sparse", action="store_true", help="ngspice's sparse solver instead of KLU")
    ap.add_argument("--pad-end", action="store_true", help="end the transient 1 ns after the bench's stop time (a run that stops at its last point)")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    global TMAX, SPARSE, PAD_END
    TMAX, SPARSE, PAD_END = a.tmax, a.sparse, a.pad_end
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "reparse":
        reparse()
        return 0
    if a.cmd == "report":
        report()
        return 0
    if a.cmd == "later":
        assert a.names, "later: --names JOB [JOB ...]"
        bad = 0
        with ThreadPoolExecutor(a.jobs) as ex:
            for r in ex.map(lambda nm: later_job(nm, a.strobes, a.force, a.root), a.names):
                print(show_later(r), flush=True)
                bad += not r["ok"]
        return 1 if bad else 0
    jobs = [(c, b, t) for c in a.cases for b in a.bias for t in a.tree]
    # the rewritten netlists are written here, one after the other, before the runs start side by side
    for t in a.tree:
        if t != "none" or a.avss_r:
            tree_file(t, a.cap, a.avss_r)
    for b in a.bias:
        if b not in ("bench", "none"):
            M = S.bench()
            if SB.ORIG_NET is None:
                SB.ORIG_NET = M.net
            SB.OUT, SB.STATE, SB.SIDES = OUT, "chip", "ds"
            SB.bias_file(*SQ.WIRE[b])
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda j: job(*j, cap=a.cap, temp=a.temp, ramp=tuple(a.ramp) if a.ramp else None, force=a.force, avss_r=a.avss_r), jobs):
            print(show(r) if "skipped" not in r else f"{r['job']}: skipped, {r['skipped']}", flush=True)
            bad += not r["ok"]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
