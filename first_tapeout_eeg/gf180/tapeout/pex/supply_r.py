#!/usr/bin/env python3
"""The supply wires inside the blocks (FGS audit item B6) put into the block benches (12/11 night).

supply_cut.py found that whole circuits take their supply through one via and 0.38 um wires, and estimated the
voltage drops for fixed design currents. pex.py extracts capacitance only, so no simulation had these resistances.
Here the wires go into the benches as resistor networks read from the layout
(gf180/tapeout/chip/audit_fgs/supply_ladder.py -> runs/audit_fgs_20261209/supply_ladder.json): the transistors
whose sources sit on the wire are split over the network's nodes, finger by finger as the layout has them.

ota1   the ADC's first OTA (gf180_inside_cascode_ota): adc_block_mc.ota_deck (the extracted OTA with its stage loads,
       eeg_bias and eeg_ref extracted, one chopper phase, the Monte Carlo / corner head; not edited) with the OTA's
       netlist replaced by a copy in which
         - the tail X10 (128 fingers), the loads X35 / X36 (512 fingers each), the CMFB mirror X27 / X28 (4 + 4) and the
           CMFB tails X31 / X34 have their source (and bulk) on the nodes of the two networks, each piece with the
           number of fingers the layout has on that node (M = fingers, par = fingers);
         - every other bulk on VDD / VSS goes to a local bulk node: the n-well and substrate taps of the OTA hang on
           the same networks, so its wells and its local substrate follow them (RB per tap contact from each
           network node to the bulk node; the substrate's own path to the rest of the chip is left out);
         - the extracted capacitances to VSS stay on the global VSS.
       R models: none (the netlist as it is), zero (the networks with every resistance x 1e-4: must reproduce none,
       a check of the rewriting), nominal and high (supply_cut's values from the PDK's Magic tech file: via 4.5 / 15
       ohm, Metal1-4 0.090 / 0.104 ohm per square).
       Measured: the OTA's supply currents (0 V sources in its supply pins), the input pair's gm, the node voltages
       that set the headroom, the local supply levels, and adc_block_mc.ota_job's quantities (offset, DC gain,
       unity-gain frequency of the amplifier and of the loop, phase margin), and the bench's noise at the ADC input
       (ngspice noise analysis from VSIG to O1P - O1N; the density at 3.98 kHz, next to CHOP1's 4 kHz, where the
       chopped OTA's noise is taken from, and at 100 kHz).
       --bulk global keeps every bulk on the global supplies (the other bound for the wells and the substrate: the
       taps hold them at the pad's level, the sources alone move).
       The two 512-finger loads are told apart only by the layout's net numbers; --swap exchanges them (the sign of
       a systematic offset may flip, nothing else).

loop   the extracted ADC loop with the same networks: the run folder of adc_loop_mc.py --typical for r12
       (runs/adc_mc_loop_r12/typical_f20k_a0.28_t100u: eeg_adc, eeg_bias and eeg_ref extracted, the chip's reference
       path and AVDD 3.245 V, a 20 kHz 0.28 V pk sine, 100 us) is copied, and its flat eeg_adc netlist gets the
       networks on the OTA1 devices (the same rewriting; the nets AVDD / AVSS). The deck itself is not changed, so
       out.csv has the same columns and tr_window.py and pex_adc.codes apply; `loop --build` writes the folders and
       runs/supply_r/run_loop.sh (to be started in a Terminal tab), `loop --analyze` reads the finished runs and
       compares them with the run without the networks (the 11/13 run of the same files).

afe    the AFE's cascode boosters (afec_pboost on AVDD, afec_nboost on AVSS: one 0.38 um Metal3 trunk each, fed at
       one end, one Via2 per row): afe_chip_noise.deck (the chip bench of the documented noise and trim table: the
       extracted afe_top of r13, the latest AFE extraction, whose booster, load and diode fingers equal FGS's, with
       the signal path's wiring resistance; eeg_bias and eeg_ref extracted; the chip wiring chipnets with the pad
       cells, the AVDD / AVSS grid and afe_top's lumped rails; the board AVDD through the bond wires; one chopper
       phase frozen; not edited) with the two trunks as resistor ladders and the boosters (X429 / X430,
       X421 / X422), their mirror loads (X431 / X433, X419 / X420) and the two mirror diodes (X432, X423) on the
       ladder's row nodes, fingers as in the layout. The trunks carry no well or substrate tap, so the bulks stay on
       AVDD / AVSS. Settings (--trims): reset (the power-on state of r15: BLN 4 units, BLP 2 units, AFE_IBIAS 2),
       map (the BOOST_TRIM table of gf180_realistic_eval_20261028.md for the corner: typical 4/2, ss 2/2, ff 8/2,
       sf 8/2, fs 2/2 units of BLN / BLP, with AFE_IBIAS 3: the setting the chip is meant to run at; a Monte Carlo
       seed takes typical's), max (8 / 8 units, AFE_IBIAS 3: the largest trunk currents).
       The layout tells the two halves of a pair apart only by net numbers: the numbers pair the PMOS boosters with
       their NMOS loads (same net), and --swap exchanges the halves of the NMOS-booster group against the other.
       Measured: the supply current, the row currents (from the ladder's node voltages; without the ladder from the
       devices), the booster and cascode-gate nodes, the input pairs' Vds and Vds - Vdsat (the "input pair margin" of
       the trim table), and pex_afe.noise_one's quantities (the chopped gain and the input noise over 0.5-100 Hz).

enob   the sine test of enob_sine.py (a full-scale sine at the electrodes through the chain to DATA, the SINAD over
       0.5-100 Hz; its --quick columns: typical with 8 more noise records) with the typical die's OTA1 changed as the
       ota1 bench found: its DC gain with the loads times the bench's ratio (typical, 27 C, 3.3 V, the mean of the two
       chopper phases) and the ADC's noise entries times the bench's noise ratio at 3.98 kHz. Three cases with the
       same noise records: none, nominal (bulks on the local taps), high (bulks at the pad's level). The loop model
       has the OTAs as DC gains, so this covers the gain and the noise, not the bandwidth (the loop run covers it).
       enob_sine.py is not edited: its typical die and noise table are replaced in memory.

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py ota1 [--cases typical ss ff fs sf mc1-10]
           [--r none zero nominal high] [--phase A B] [--temp 27 85] [--avdd 3.3 3.0] [--bulk local global]
           [--swap] [--jobs 2] [--force]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py loop --build [--r nominal high] [--bulk local global]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py loop --analyze
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py afe [--cases typical ss ff fs sf] [--r none zero nominal high]
           [--phase A B] [--trims reset map max] [--afe-avdd 3.40 3.45] [--swap] [--jobs 2] [--force]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py enob
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py report
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r.py selftest
Output: runs/supply_r/<job>/ (tb.spice, the rewritten netlist, run.log, res.json), runs/supply_r/supply_r.json
"""
import argparse
import json
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
LADDER = os.path.join(REPO, "gf180", "tapeout", "layout", "runs", "audit_fgs_20261209", "supply_ladder.json")
OUT = os.path.join(HERE, "runs", "supply_r")
RB = 1e5                 # ohm per tap contact between a network node and the local bulk node
# corner index of the ladder's values, scale. zero: x 1e-4 (with x 1e-6 the 1e-8 ohm resistors cost the solver its
# accuracy: the supply current through the 0 V source came out 1.5 uA off at unchanged node voltages)
RMODEL = {"zero": (0, 1e-4), "nominal": (0, 1.0), "high": (1, 1.0),
          # hot (12/12, round 9): the high values x 1.2, for 85 C. The PDK's metal resistor models (rm1-rm4 in sm141064.spice) have
          # tc1 = 3.33e-3 / K from 25 C (x 1.20 at 85 C) and 0.090 +- 0.012 ohm/sq over the corners, so the slow corner at 85 C is
          # 0.122 ohm/sq; high x 1.2 is 0.125 ohm/sq and 18 ohm per via (the PDK gives no temperature model for vias: taken as the metal's)
          "hot": (1, 1.2),
          # cold (12/12, round 9): the high values x 0.78, for -40 C (the same tc1: 1 + 3.33e-3 x (-65 K); vias taken as the metal's)
          "cold": (1, 0.78)}
FETS = {"nfet_03v3", "pfet_03v3", "nfet_06v0", "pfet_06v0"}
# device of the OTA: (place, fingers, rank among the layout's drains with that many fingers)
OTA1_DEV = {"X10": ("AVSS via", 128, 0), "X31": ("AVSS via", 1, 0), "X34": ("AVSS via", 1, 1),
            "X35": ("AVDD via", 512, 0), "X36": ("AVDD via", 512, 1), "X27": ("AVDD via", 4, 0), "X28": ("AVDD via", 4, 1)}
_M = None


def bench():
    """adc_block_mc with the block benches of r11 (the OTA cells and their loads are the same from r11 on; the
    schematic of the OTAs has not changed since 10/23), as ota_static.py takes it"""
    global _M
    if _M is None:
        os.environ["EEG_PEX_REV"] = "r11"
        import adc_block_mc
        _M = adc_block_mc
    return _M


def place_of(lad, prefix):
    hits = [v for k, v in lad["places"].items() if k.startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]


def r_lines(lad, p, pre, top, ci, scale):
    out = []
    for k, r in enumerate(p["resistors"]):
        a, b = (top if n == "IN" else pre + n for n in r[:2])
        ohm = lad["rvia_ohm"][ci] / r[3] if r[2] == "via" else lad["rsq_ohm"][r[3]][ci] * r[4]
        out.append(f"R{pre}{k} {a} {b} {ohm * scale:.6g}")
    return out


def bulk_lines(p, pre, node):
    return [f"R{pre}B{k} {pre}{n} {node} {RB / c:.6g}" for k, (n, c) in enumerate(sorted(p["tap_contacts"].items()))]


def node_fingers(p, fingers, rank, swap=False):
    """{node: fingers} of the drain that has `fingers` fingers in the place (the rank-th of them by name)"""
    names = sorted(k for k, n in p["drains"].items() if n == fingers)
    assert len(names) > rank, (p["title"], fingers, names)
    if swap and len(names) == 2:
        names = names[::-1]
    return {n: f[names[rank]] for n, f in p["fingers"].items() if names[rank] in f}


def split(tok, sup, nf, pre, local_bulk=True):
    """one device line -> one line per network node"""
    rest = [t for t in tok[6:] if not re.match(r"(?i)(m|par)=", t)]
    had_par = any(t.lower().startswith("par=") for t in tok[6:])
    m = int(next((t.split("=")[1] for t in tok[6:] if t.lower().startswith("m=")), "1"))
    assert sum(nf.values()) == m, (tok[0], m, sum(nf.values()))
    idx = [i for i in (1, 3) if tok[i] == sup]
    assert len(idx) == 1, tok[:6]
    out = []
    for k, (node, n) in enumerate(sorted(nf.items())):
        t = list(tok[:6])
        t[0] = f"{tok[0]}_{k}"
        t[idx[0]] = pre + node
        if t[4] == sup and local_bulk:
            t[4] = pre + node
        out.append(" ".join(t + rest + [f"M={n}"] + ([f"par={n}"] if had_par else [])))
    return out


def rewrite(text, lad, rmodel, sup=("VDD", "VSS"), is_ota1=lambda tok: True, swap=False, subckt=None, bulk_mode="local"):
    """the netlist with the OTA's supply networks in (see the docstring). sup: the names of the two supplies in the
    netlist; is_ota1(tokens): whether a device line belongs to the OTA (a flat netlist of the whole ADC)"""
    ci, scale = RMODEL[rmodel]
    places = {"AVDD via": (place_of(lad, "AVDD via"), "LVD_", sup[0], "LVDB"), "AVSS via": (place_of(lad, "AVSS via"), "LVS_", sup[1], "LVSB")}
    bulk = {sup[0]: "LVDB", sup[1]: "LVSB"} if bulk_mode == "local" else {}
    out, seen, inside = [], set(), subckt is None
    for ln in text.splitlines():
        tok = ln.split()
        if subckt is not None and tok[:1] == [".subckt"]:
            inside = tok[1] == subckt
        if inside and tok and tok[0][:1] in "Xx" and len(tok) > 5 and tok[5] in FETS and is_ota1(tok):
            if tok[0] in OTA1_DEV:
                key, fingers, rank = OTA1_DEV[tok[0]]
                p, pre, s, _ = places[key]
                out += split(tok, s, node_fingers(p, fingers, rank, swap), pre, bulk_mode == "local")
                seen.add(tok[0])
                continue
            assert tok[1] not in sup and tok[3] not in sup, f"a device of the OTA on a supply that the table does not name: {ln}"
            if tok[4] in bulk:
                tok[4] = bulk[tok[4]]
                ln = " ".join(tok)
        if inside and tok[:1] == [".ends"]:
            assert seen == set(OTA1_DEV), sorted(set(OTA1_DEV) - seen)
            for p, pre, s, b in places.values():
                out += r_lines(lad, p, pre, s, ci, scale) + (bulk_lines(p, pre, b) if bulk_mode == "local" else [])
            inside = subckt is None
        out.append(ln)
    assert seen == set(OTA1_DEV), sorted(set(OTA1_DEV) - seen)
    return "\n".join(out) + "\n"


def job_name(case, phase, rmodel, temp, swap, avdd=3.3, bulk="local"):
    M = bench()
    return (f"ota1_{phase}_{M.case_name(case)}_{rmodel}" + (f"_t{temp:g}" if temp != 27 else "") + (f"_v{avdd:g}" if avdd != 3.3 else "")
            + ("_gbulk" if bulk != "local" else "") + ("_swap" if swap else ""))


def ota1_job(case, phase, rmodel, temp=27.0, swap=False, force=False, avdd=3.3, bulk="local"):
    M = bench()
    V = M.V
    d = os.path.join(OUT, job_name(case, phase, rmodel, temp, swap, avdd, bulk))
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    os.makedirs(d, exist_ok=True)
    deck = M.ota_deck(case, "ota1", phase)
    src = M.net("ota1")
    inc = f".include {src}\n"
    assert deck.count(inc) == 1
    if rmodel != "none":
        mine = os.path.join(d, "ota1_supply_r.spice")
        open(mine, "w").write(f"* {os.path.relpath(src, REPO)} with the supply networks of supply_ladder.json ({rmodel}; supply_r.py)\n"
                              + rewrite(open(src).read(), json.load(open(LADDER)), rmodel, swap=swap, bulk_mode=bulk))
        deck = deck.replace(inc, f".include {mine}\n")
    pins = " AVDD 0 gf180_inside_cascode_ota\n"
    assert deck.count(pins) == 1
    deck = deck.replace(pins, " AVDD_O1 VSS_O1 gf180_inside_cascode_ota\nVIDD1 AVDD AVDD_O1 0\nVISS1 VSS_O1 0 0\n")
    assert deck.count(".temp 27\n") == 1
    deck = deck.replace(".temp 27\n", f".temp {temp:g}\n")
    assert deck.count("VAVDD AVDD 0 3.3\n") == 1
    deck = deck.replace("VAVDD AVDD 0 3.3\n", f"VAVDD AVDD 0 {avdd:g}\n")
    # the noise analysis right after the operating point (its plots are then noise1 / noise2), before the AC runs
    first_ac = "alter @vzp[acmag]=0.5\n"
    assert deck.count(first_ac) == 1
    deck = deck.replace(first_ac, "noise v(o1p,o1n) vsig dec 10 100 1e6\nsetplot noise1\nlet s_nin4k = inoise_spectrum[16]\nlet s_nin100k = inoise_spectrum[30]\n"
                                  "let s_fn4k = frequency[16]\nprint s_nin4k s_nin100k s_fn4k\n" + first_ac)
    # the mean level of the source / bulk nodes of the tail (128 fingers) and of the loads, weighted by fingers
    loc = ""
    if rmodel != "none" and bulk == "local":
        loc = "let s_vddb = v(xota1.lvdb)\nlet s_vssb = v(xota1.lvsb)\nprint s_vddb s_vssb\n"
    if rmodel != "none":
        lad = json.load(open(LADDER))
        for tag, key, fingers in (("vs_tail", "AVSS via", 128), ("vs_load", "AVDD via", 512)):
            nf = node_fingers(place_of(lad, key), fingers, 0, swap)
            pre = "lvs_" if key == "AVSS via" else "lvd_"
            tot = sum(nf.values())
            terms = [f"{n / tot:.9g} * v(xota1.{pre}{node.lower()})" for node, n in sorted(nf.items())]
            loc += f"let s_{tag} = 0\n" + "".join(f"let s_{tag} = s_{tag} + {' + '.join(terms[k:k + 8])}\n" for k in range(0, len(terms), 8))
            loc += f"print s_{tag}\n"
    extra = ("let s_idd = i(vidd1)\nlet s_iss = i(viss1)\nlet s_avdd = v(avdd)\nlet s_tail = v(xota1.ota.core.tail)\nlet s_vbp = v(xota1.ota.vbp)\n"
             "let s_d1p = v(xota1.ota.core.d1p)\nlet s_p1p = v(xota1.ota.core.p1p)\nlet s_p1n = v(xota1.ota.core.p1n)\nlet s_o1p = v(o1p)\nlet s_o1n = v(o1n)\n"
             "let s_gmp = @m.xota1.x11.m0[gm]\nlet s_gmn = @m.xota1.x12.m0[gm]\nlet s_idp = @m.xota1.x11.m0[id]\nlet s_idn = @m.xota1.x12.m0[id]\n"
             "print s_idd s_iss s_avdd s_tail s_vbp s_d1p s_p1p s_p1n s_o1p s_o1n s_gmp s_gmn s_idp s_idn\n" + loc)
    assert deck.count("print vos vod vocm") == 1
    deck = deck.replace("print vos vod vocm", extra + "print vos vod vocm")
    log, err, dt = M.run_deck(d, deck, ["ac_vz.csv", "ac_iz.csv", "ac_inj.csv"])
    res = dict(job=os.path.basename(d), case=M.case_name(case), phase=phase, r=rmodel, temp=temp, avdd=avdd, bulk=bulk, swap=swap, ok=err is None, error=err,
               seconds=round(dt))
    if err is None:
        try:
            v = M.read_vals(log)
            f, c = V.read_pairs(os.path.join(d, "ac_vz.csv"), 6)
            v1 = c[2] + 1j * c[3]
            _, c = V.read_pairs(os.path.join(d, "ac_iz.csv"), 6)
            i2 = c[4] + 1j * c[5]
            _, c = V.read_pairs(os.path.join(d, "ac_inj.csv"), 6)
            beta = (c[2] + 1j * c[3]) / (c[0] + 1j * c[1])
            t = V.middlebrook(v1, i2)
            a = -t / beta
            fu, pm = V.margins(f, t)
            f180, gm = V.gain_margin(f, t)
            for tag in ("vz", "iz", "inj"):
                os.remove(os.path.join(d, f"ac_{tag}.csv"))
            res |= {k[2:]: v.get(k) for k in v if k.startswith("s_")}
            res |= dict(vos_v=v.get("vos"), vocm_v=v.get("vocm"), vcm_v=v.get("b_vcm"), vbn1_v=v.get("b_vbn1"), vnc1_v=v.get("b_vnc1"), vpc1_v=v.get("b_vpc1"),
                        iavdd_a=-v.get("b_iavdd", np.nan), A_dc_db=float(V.db(a[0])), A_ugf_hz=V.unity(f, a), T_max_db=float(V.db(t).max()),
                        T_ugf_hz=fu, PM_deg=pm, GM_db=gm)
        except Exception as e:
            res.update(ok=False, error=f"parse: {type(e).__name__}: {e}")
    json.dump(res, open(rj, "w"), indent=1)
    return res


LOOP_BASE = os.path.join(HERE, "runs", "adc_mc_loop_r12", "typical_f20k_a0.28_t100u")


def loop_dir(rmodel, bulk):
    return os.path.join(OUT, f"loop_{rmodel}" + ("_gbulk" if bulk != "local" else ""))


def loop_build(rmodel, bulk):
    """the run folder of the loop with the networks on OTA1 (the deck and the other netlists as in LOOP_BASE)"""
    d = loop_dir(rmodel, bulk)
    os.makedirs(d, exist_ok=True)
    for f in ("eeg_bias_pex.spice", "eeg_ref_pex.spice", "quantizer.spice", "events.txt", "meta.json"):
        shutil.copy(os.path.join(LOOP_BASE, f), d)
    adc = open(os.path.join(LOOP_BASE, "eeg_adc_pex.spice")).read()
    assert "LVS_" not in adc and "LVD_" not in adc and "LVSB" not in adc and "LVDB" not in adc
    seen = []

    def is_ota1(tok):
        hit = any(t.startswith("OTA1.") for t in tok[1:5])
        if hit:
            seen.append(tok[0])
        return hit
    new = rewrite(adc, json.load(open(LADDER)), rmodel, sup=("AVDD", "AVSS"), is_ota1=is_ota1, subckt="eeg_adc", bulk_mode=bulk)
    open(os.path.join(d, "eeg_adc_pex.spice"), "w").write(new)
    deck = open(os.path.join(LOOP_BASE, "circuit.spice")).read()
    assert deck.count(LOOP_BASE + "/") == 3, deck.count(LOOP_BASE + "/")
    open(os.path.join(d, "circuit.spice"), "w").write(deck.replace(LOOP_BASE + "/", d + "/"))
    meta = json.load(open(os.path.join(d, "meta.json"))) | {"supply_r": rmodel, "bulk": bulk, "base": os.path.relpath(LOOP_BASE, REPO)}
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1)
    return d, len(seen)


T_CLK = 1 / 1.024e6
T_WIN = 20e-6                                    # tr_window.py's window starts here


def loop_levels(t, norm1):
    """DAC1's level (0-31) of every clock in the window: the level changes once a clock at one phase of the clock (found
    from the changes themselves); it is read half a clock after that phase, so a change that lands one grid point
    earlier or later in another run does not count as another level."""
    k = np.rint((norm1 + 0.5) * 31).astype(int)
    ch = t[1:][np.diff(k) != 0]
    ch = ch[ch >= T_WIN]
    ph = np.angle(np.mean(np.exp(2j * np.pi * ch / T_CLK))) / (2 * np.pi) * T_CLK
    ts = np.arange(np.ceil((T_WIN - ph) / T_CLK - 0.5), np.floor((t[-1] - ph) / T_CLK - 0.5) + 1) * T_CLK + ph + T_CLK / 2
    return ph, k[np.searchsorted(t, ts)]


def loop_compare(t0, c0, t, c):
    """one loop run against the run without the networks (wrdata columns: sig, o1p, o1n, i1p, i1n, o2p, o2n, i2p, i2n, norm1, i(vavdd))"""
    ph0, k0 = loop_levels(t0, c0[:, 9])
    ph, k1 = loop_levels(t, c[:, 9])
    n = min(len(k0), len(k1))
    diff = np.flatnonzero(k0[:n] != k1[:n])
    sel = t0 >= T_WIN
    o1 = (c[sel, 1] - c[sel, 2]) - (c0[sel, 1] - c0[sel, 2])
    o2 = (c[sel, 5] - c[sel, 6]) - (c0[sel, 5] - c0[sel, 6])
    return dict(clocks=int(n), clocks_with_a_different_dac1_level=int(len(diff)), first_different_clock=int(diff[0]) if len(diff) else None,
                largest_level_difference=int(np.abs(k0[:n] - k1[:n]).max()), mean_level=float(k1[:n].mean()), mean_level_none=float(k0[:n].mean()),
                clock_phase_shift_ns=float((ph - ph0) * 1e9), o1_diff_rms_v=float(np.sqrt(np.mean(o1 ** 2))), o2_diff_rms_v=float(np.sqrt(np.mean(o2 ** 2))))


def loop_analyze():
    """tr_window.py and pex_adc.codes on the finished loop runs, and the comparison with the run without the networks"""
    import re
    import subprocess
    os.environ["EEG_PEX_REV"] = "r12"
    import adc_loop_mc as L
    import pex_adc
    out = {}
    runs = [("none", LOOP_BASE)] + [(os.path.basename(x)[5:], os.path.join(OUT, x)) for x in sorted(os.listdir(OUT)) if x.startswith("loop_")]
    data = {}
    for tag, d in runs:
        log = open(os.path.join(d, "run.log"), errors="replace").read() if os.path.exists(os.path.join(d, "run.log")) else ""
        if not os.path.exists(os.path.join(d, "out.csv")) or "timestep too small" in log.lower() or "ngspice-46 done" not in log:
            print(tag, "not finished or failed")
            continue
        a = np.loadtxt(os.path.join(d, "out.csv"))
        t = a[:, 0]
        if t[-1] < 0.0001 * 0.999:
            print(tag, f"stopped at {t[-1]:.4g} s")
            continue
        w = subprocess.run([sys.executable, L.TRW, d, "--kind", "adc", "--fsig", "20000"], capture_output=True, text=True).stdout.strip()
        c = {k: float(v) for k, v in pex_adc.codes(d).items()}
        cols = a[:, 1::2]                      # wrdata: time, value pairs
        data[tag] = (t, cols)
        sel = t >= T_WIN
        num = lambda pat: [float(v) for v in re.search(pat, w).groups()]  # noqa: E731
        fit = dict(dac1_level=num(r"DAC1 level ([-0-9.]+)")[0], phase_deg=num(r"phase ([-+0-9.]+) deg")[0], residual=num(r"residual ([-0-9.]+) rms")[0],
                   loop_gain=num(r"loop gain ([-0-9.]+)")[0], o1_mv=num(r"O1 ([-0-9.]+)\.\.([-0-9.]+) mV"), o2_mv=num(r"O2 ([-0-9.]+)\.\.([-0-9.]+) mV"),
                   iavdd_ma=num(r"AVDD ([-0-9.]+) mA")[0], agree=c["agree"], best_agree=c["best_agree"])
        fit |= dict(o1_pp_mv=fit["o1_mv"][1] - fit["o1_mv"][0], o2_pp_mv=fit["o2_mv"][1] - fit["o2_mv"][0],
                    i1_rms_uv=float(np.sqrt(np.mean((cols[sel, 3] - cols[sel, 4]) ** 2)) * 1e6), i1_pk_mv=float(np.abs(cols[sel, 3] - cols[sel, 4]).max() * 1e3),
                    i2_rms_uv=float(np.sqrt(np.mean((cols[sel, 7] - cols[sel, 8]) ** 2)) * 1e6), iavdd_mean_ma=float(abs(np.mean(cols[sel, 10])) * 1e3),
                    o1_cm_v=float(np.mean(cols[sel, 1] + cols[sel, 2]) / 2), o2_cm_v=float(np.mean(cols[sel, 5] + cols[sel, 6]) / 2))
        out[tag] = dict(tr_window=w, codes=c, fit=fit, t_end_s=float(t[-1]))
        print(f"== {tag}\n   {w}\n   codes vs the ideal thresholds: {c}\n   summing node I1P - I1N {fit['i1_rms_uv']:.1f} uV rms / {fit['i1_pk_mv']:.3f} mV pk; AVDD {fit['iavdd_mean_ma']:.3f} mA")
    if "none" in data:
        t0, c0 = data["none"]
        for tag, (t, c) in data.items():
            if tag == "none" or len(t) != len(t0):
                continue
            out[tag] |= loop_compare(t0, c0, t, c)
            x = out[tag]
            print(f"== {tag} against none: clocks with a different DAC1 level {x['clocks_with_a_different_dac1_level']} of {x['clocks']} (largest difference {x['largest_level_difference']} level, "
                  f"first at clock {x['first_different_clock']}); O1 difference {x['o1_diff_rms_v'] * 1e3:.3f} mV rms, O2 difference {x['o2_diff_rms_v'] * 1e3:.3f} mV rms")
    json.dump(out, open(os.path.join(OUT, "supply_r_loop.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "supply_r_loop.json"))


def run_loop(a):
    if a.analyze:
        return loop_analyze()
    cmds = []
    for r in a.r:
        if r == "none":
            continue
        for b in a.bulk:
            d, n = loop_build(r, b)
            print(f"{os.path.relpath(d, REPO)}: {n} device lines of OTA1 seen")
            cmds.append(f"(cd {d} && nice -n 5 ngspice -b circuit.spice > run.log 2>&1; echo LOOP_RUN_ENDED >> run.log) &")
    sh = os.path.join(OUT, "run_loop.sh")
    open(sh, "w").write("#!/bin/bash\n# the loop runs with the supply networks (supply_r.py loop --build); start in a Terminal tab\n" + "\n".join(cmds)
                        + "\nwait\necho ALL_LOOP_RUNS_ENDED\n")
    os.chmod(sh, 0o755)
    print("start:", sh)


# ----------------------------------------------------------------------------------
# AFE boosters
# ----------------------------------------------------------------------------------
# device of the extracted afe_top: (place, fingers, rank among the layout's drains with that many fingers by name).
# The net numbers are the same in both places: rank 0 of the 128-finger PMOS boosters and of the 40-finger NMOS loads
# is one net (GPCP here), rank 0 of the 64-finger PMOS loads and of the 32-finger NMOS boosters another (GNCP here).
AFE_DEV = {"X429": ("AVDD trunk", 128, 0), "X430": ("AVDD trunk", 128, 1), "X431": ("AVDD trunk", 64, 0), "X433": ("AVDD trunk", 64, 1),
           "X432": ("AVDD trunk", 8, 0),
           "X419": ("AVSS trunk", 40, 0), "X420": ("AVSS trunk", 40, 1), "X421": ("AVSS trunk", 32, 0), "X422": ("AVSS trunk", 32, 1),
           "X423": ("AVSS trunk", 8, 0)}
AFE_SWAP = {"X431", "X433", "X421", "X422"}      # --swap: the NMOS-booster group's halves exchanged
UNITS = {2: ("0", "0"), 4: ("0", "3.3"), 6: ("3.3", "0"), 8: ("3.3", "3.3")}         # eeg_bias: units -> (bit 1, bit 0)
TRIM_MAP = {"typical": (4, 2), "ss": (2, 2), "ff": (8, 2), "sf": (8, 2), "fs": (2, 2)}  # BLN / BLP units (realistic_eval, 11/16)
TRIMS = ("reset", "map", "max")


def trim_of(trims, corner):
    """(BLN units, BLP units, AFE_IBIAS code)"""
    if trims == "reset":
        return 4, 2, 2
    if trims == "max":
        return 8, 8, 3
    return TRIM_MAP[corner] + (3,)


def rewrite_afe(text, lad, rmodel, swap=False):
    """the afe_top subcircuit with the two booster trunks in; returns (text, {device: [(piece name, row node)]})"""
    ci, scale = RMODEL[rmodel]
    places = {"AVDD trunk": (place_of(lad, "AVDD trunk"), "LTD_", "AVDD"), "AVSS trunk": (place_of(lad, "AVSS trunk"), "LTS_", "AVSS")}
    for p, _, _ in places.values():
        assert not p["tap_contacts"] and not p["nodes_without_resistor"], p["title"]
    assert "LTD_" not in text and "LTS_" not in text
    out, pieces, inside = [], {}, False
    for ln in text.splitlines():
        tok = ln.split()
        if tok[:2] == [".subckt", "afe_top"]:
            inside = True
        if inside and tok and tok[0] in AFE_DEV and len(tok) > 5 and tok[5] in FETS:
            key, fingers, rank = AFE_DEV[tok[0]]
            p, pre, sup = places[key]
            nf = node_fingers(p, fingers, rank, swap and tok[0] in AFE_SWAP)
            new = split(tok, sup, nf, pre, local_bulk=False)
            pieces[tok[0]] = [(x.split()[0], pre + n) for x, n in zip(new, sorted(nf))]
            out += new
            continue
        if inside and tok[:1] == [".ends"]:
            assert set(pieces) == set(AFE_DEV), sorted(set(AFE_DEV) - set(pieces))
            for p, pre, sup in places.values():
                out += r_lines(lad, p, pre, sup, ci, scale)
            inside = False
        out.append(ln)
    assert set(pieces) == set(AFE_DEV), sorted(set(AFE_DEV) - set(pieces))
    return "\n".join(out) + "\n", pieces


def afe_job(case, phase, rmodel, trims="map", avdd=3.40, swap=False, force=False):
    os.environ["EEG_PEX_REV"] = "r13"
    import afe_chip_noise as C
    P = C.P
    assert P.PEXDIR.endswith("afe_top_c_r13"), P.PEXDIR
    kind, corner = case
    name = f"mc{corner}" if kind == "mc" else corner
    d = os.path.join(OUT, f"afe_{phase}_{name}_{rmodel}_{trims}_v{avdd:g}" + ("_swap" if swap else ""))
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    bln, blp, ib = trim_of(trims, "typical" if kind == "mc" else corner)
    boost = (C.UNITS.index(bln), C.UNITS.index(blp))
    deck = C.deck("chip", phase, ib, corner if kind == "mc" else None, "fill", avdd, boost, "typical" if kind == "mc" else corner)
    lad = json.load(open(LADDER))
    i0, i1 = deck.index(".subckt afe_top "), deck.index(".ends afe_top") + len(".ends afe_top\n")
    dev = {}
    for ln in deck[i0:i1].splitlines():
        t = ln.split()
        if t and t[0] in AFE_DEV:
            dev[t[0]] = t
    assert set(dev) == set(AFE_DEV)
    for x, t in dev.items():                      # the netlist's devices against the layout's finger counts
        m = int(next((v.split("=")[1] for v in t[6:] if v.lower().startswith("m=")), "1"))
        assert m == AFE_DEV[x][1], (x, m)
    prints = []
    if rmodel == "none":
        for x in AFE_DEV:
            prints.append(f"let s_i_{x.lower()} = @m.xdut.{x.lower()}.m0[id]\nprint s_i_{x.lower()}\n")
    else:
        new, pieces = rewrite_afe(deck[i0:i1], lad, rmodel, swap)
        deck = deck[:i0] + new + deck[i1:]
        for x, pc in pieces.items():
            prints.append(f"let s_i_{x.lower()} = " + " + ".join(f"@m.xdut.{n.lower()}.m0[id]" for n, _ in pc) + f"\nprint s_i_{x.lower()}\n")
        for key, pre in (("AVDD trunk", "ltd_"), ("AVSS trunk", "lts_")):
            p = place_of(lad, key)
            for n in sorted({r[k] for r in p["resistors"] for k in (0, 1)} - {"IN"}):
                tag = (pre + n).replace(".", "p")
                prints.append(f"let s_v_{tag} = v(xdut.{pre}{n})\nprint s_v_{tag}\n")
    nodes = ("core.gpcp", "core.gpcn", "core.gncp", "core.gncn", "core.dpp", "core.dpn", "core.dnp", "core.dnn", "core.sp", "core.sn", "opi", "oni")
    for n in nodes:
        prints.append(f"let s_n_{n.replace('.', '_')} = v(xdut.{n})\nprint s_n_{n.replace('.', '_')}\n")
    prints.append("let s_bln = v(bln_bias)\nlet s_blp = v(blp_bias)\nlet s_vos = v(outp_adc) - v(outn_adc)\nlet s_avdd_afe = v(avdd_afei)\nlet s_avss_afe = v(avss_afei)\n"
                  "print s_bln s_blp s_vos s_avdd_afe s_avss_afe\n")
    for x, tag in (("x424", "pp"), ("x425", "pn"), ("x428", "np"), ("x427", "nn")):       # the input pairs (PMOS on INP / INN, NMOS on INP / INN)
        prints.append(f"let s_vds_{tag} = abs(@m.xdut.{x}.m0[vds])\nlet s_vdsat_{tag} = abs(@m.xdut.{x}.m0[vdsat])\nlet s_gm_{tag} = @m.xdut.{x}.m0[gm]\n"
                      f"print s_vds_{tag} s_vdsat_{tag} s_gm_{tag}\n")
    for x, tag in (("x417", "cpp"), ("x418", "cpn"), ("x416", "cnp"), ("x415", "cnn")):       # the cascodes
        prints.append(f"let s_vds_{tag} = abs(@m.xdut.{x}.m0[vds])\nlet s_vdsat_{tag} = abs(@m.xdut.{x}.m0[vdsat])\nprint s_vds_{tag} s_vdsat_{tag}\n")
    anchor = "ac dec 20 0.1 1e7\n"
    assert deck.count(anchor) == 1
    deck = deck.replace(anchor, "".join(prints) + anchor)
    os.makedirs(d, exist_ok=True)
    log, dt = P.run(d, deck)
    res = dict(job=os.path.basename(d), case=name, phase=phase, r=rmodel, trims=trims, bln_units=bln, blp_units=blp, afe_ibias=ib, avdd_board=avdd, swap=swap,
               seconds=round(dt), ok=False, error=None)
    try:
        assert not re.search(r"timestep too small|singular matrix|no convergence|aborted|error on line|unknown subckt", log, re.I), "solver"
        v = {k.lower(): float(x) for k, x in re.findall(r"^(s_\S+) = ([-0-9.e+]+)", log, re.M)}
        an = {k: float(x) for k, x in C.analyze(d).items()}
        os.remove(os.path.join(d, "noise.raw"))
        os.remove(os.path.join(d, "ac.csv"))
        res |= {k[2:]: x for k, x in v.items()}
        res |= dict(ok=True, gain=an["gain"], idd=an["idd"] * 1e-3, iafe=an["iafe"] * 1e-3, vafe=an["vafe"], noise_total_nv=an["total"], noise_flicker_nv=an["flicker"],
                    noise_thermal_nv=an["thermal"],
                    margin_p=min(v["s_vds_pp"], v["s_vds_pn"]) - max(v["s_vdsat_pp"], v["s_vdsat_pn"]),
                    margin_n=min(v["s_vds_np"], v["s_vds_nn"]) - max(v["s_vdsat_np"], v["s_vdsat_nn"]))
    except Exception as e:
        res.update(error=f"{type(e).__name__}: {e}")
    json.dump(res, open(rj, "w"), indent=1)
    return res


def run_afe(a):
    jobs = [(c, ph, r, t, v) for c in parse_cases(a.cases) for ph in a.phase for r in a.r for t in a.trims for v in a.afe_avdd]
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: afe_job(j[0], j[1], j[2], j[3], j[4], a.swap, a.force), jobs))
    for r in res:
        if not r["ok"]:
            print("FAILED", r["job"], r["error"])
            continue
        print(f"{r['job']:40s} {r['bln_units']}/{r['blp_units']} IB{r['afe_ibias']} Idd {r['idd'] * 1e3:7.3f} mA  AFE {r['vafe']:.4f} V  gain {r['gain']:8.3f}  noise {r['noise_total_nv']:6.3f} nVrms  "
              f"margin P {r['margin_p'] * 1e3:6.1f} mV N {r['margin_n'] * 1e3:6.1f} mV  "
              f"PMOS boosters {abs(r['i_x429']) * 1e3:6.4f} / {abs(r['i_x430']) * 1e3:6.4f} mA  NMOS boosters {abs(r['i_x421']) * 1e3:6.4f} / {abs(r['i_x422']) * 1e3:6.4f} mA  "
              f"BLN diode {abs(r['i_x423']) * 1e6:6.2f} uA  BLP diode {abs(r['i_x432']) * 1e6:6.2f} uA  ({r['seconds']} s)")
    report()


STATIC_CASES = {"none": ("none", "local"), "nominal": ("nominal", "local"), "nominal_gbulk": ("nominal", "global"), "high": ("high", "local"),
                "high_gbulk": ("high", "global")}


def static_dir(tag, phase):
    return os.path.join(OUT, f"static_{phase}_typical_{tag}")


def static_job(tag, phase, force=False):
    """ota_static.py's sweep (the differential virtual-ground voltage against the differential output, with the stage
    loads; the typical die) on OTA1 with the supply networks; ota_static.py is not edited"""
    import ota_static as OS
    M = bench()
    rmodel, bulk = STATIC_CASES[tag]
    d = static_dir(tag, phase)
    if not force and os.path.exists(os.path.join(d, "dc.csv")):
        return tag, phase, None
    os.makedirs(d, exist_ok=True)
    deck = OS.static_deck(("corner", "typical"), "ota1", phase, 0.6, 0.002)
    src = M.net("ota1")
    inc = f".include {src}\n"
    assert deck.count(inc) == 1
    if rmodel != "none":
        mine = os.path.join(d, "ota1_supply_r.spice")
        open(mine, "w").write(f"* {os.path.relpath(src, REPO)} with the supply networks of supply_ladder.json ({rmodel}; supply_r.py)\n"
                              + rewrite(open(src).read(), json.load(open(LADDER)), rmodel, bulk_mode=bulk))
        deck = deck.replace(inc, f".include {mine}\n")
    log, err, dt = M.run_deck(d, deck, ["dc.csv"])
    print(f"static {tag} {phase}: {'ok' if err is None else err} ({dt:.0f} s)", flush=True)
    return tag, phase, err


def static_fit(tag):
    """as ota_static.fit / nl_poly: vx(vo) over |vo| <= 0.3 V as a polynomial of degree 7, per chopper phase; the
    nonlinear part is the mean of the two phases without its constant and its slope"""
    import ota_static as OS
    cs = []
    for phase in ("A", "B"):
        a = np.loadtxt(os.path.join(static_dir(tag, phase), "dc.csv"))
        vo, vx = a[:, 1], a[:, 3]
        sel = np.abs(vo) <= OS.SPAN["ota1"]
        cs.append(OS.P.polyfit(vo[sel], vx[sel], OS.DEG))
    nl = np.mean(cs, axis=0)
    nl[:2] = 0.0
    return cs, nl


def run_static(a):
    import ota_static as OS
    tags = [t for t in STATIC_CASES if STATIC_CASES[t][0] in a.r and (STATIC_CASES[t][0] == "none" or STATIC_CASES[t][1] in a.bulk)]
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: static_job(j[0], j[1], a.force), [(t, ph) for t in tags for ph in ("A", "B")]))
    bad = [r for r in res if r[2]]
    for r in bad:
        print("FAILED", r)
    out = {}
    doc = json.load(open(os.path.join(OS.OUT, "ota_static.json")))
    vs = (-0.2, -0.1, -0.05, 0.05, 0.1, 0.2)
    for t in tags:
        if any(r[0] == t and r[2] for r in res):
            continue
        cs, nl = static_fit(t)
        a_ = np.loadtxt(os.path.join(static_dir(t, "A"), "dc.csv"))
        vo, vx = a_[:, 1], a_[:, 3]
        out[t] = dict(a0_db=[float(20 * np.log10(abs(1 / c[1]))) for c in cs], offset_uv=[float(c[0] * 1e6) for c in cs], nl_poly=nl.tolist(),
                      nl_nv={f"{v:+.2f}": float(OS.P.polyval(v, nl) * 1e9) for v in vs}, vo_range_v=[float(vo.min()), float(vo.max())],
                      vx_at_vo_uv={f"{v:+.2f}": float(np.interp(v, vo, vx) * 1e6) for v in (0.1, 0.2, 0.3)})
        print(f"{t:14s} A0 {out[t]['a0_db'][0]:7.3f} / {out[t]['a0_db'][1]:7.3f} dB  nonlinear part at {'/'.join(f'{v:+.2f}' for v in vs)} V: "
              + " ".join(f"{v:+.3f}" for v in out[t]["nl_nv"].values()) + f" nV  output reached {out[t]['vo_range_v'][0]:+.3f}..{out[t]['vo_range_v'][1]:+.3f} V")
    if "none" in out:                            # the sweep without the networks must be ota_static.py's own (11/15)
        d, e = doc["ota1_A_typical"], doc["ota1_B_typical"]
        same = abs(out["none"]["a0_db"][0] - d["a0_db"]) < 1e-3 and all(abs(out["none"]["nl_nv"][k] - 0.5 * (d["nl_nv"][k] + e["nl_nv"][k])) < 2e-3 for k in d["nl_nv"])
        out["none"]["same_as_ota_static_r12"] = bool(same)
        print("without the networks:", "the same as runs/ota_static_r12 (A0 and the nonlinear part)" if same else "DIFFERS from runs/ota_static_r12")
    json.dump(out, open(os.path.join(OUT, "supply_r_static.json"), "w"), indent=1)
    return 1 if bad else 0


def run_enob(mutate=False, ota_nl=False):
    """The sine test with the typical die's OTA1 as the benches found it with the networks. Plain: the DC gain and the
    ADC's noise entries. ota_nl: enob_sine.py --ota-nl as well (the OTAs' static nonlinearity in the loop), with OTA1's
    nonlinear part from this script's static sweeps (run_static). mutate: the check of the check (plain: OTA1's gain
    x 0.003; ota_nl: OTA1's nonlinear part x 1e5, i.e. 0.07 mV at the 0.1 V of O1's swing, a third harmonic near
    -85 dBc that the SINAD of about 102 dB must show), one record."""
    res = json.load(open(os.path.join(OUT, "supply_r.json")))

    def mean(r, bulk, key):
        v = [x[key] for x in res if x["job"].startswith("ota1_") and x["ok"] and x["case"] == "typical" and x["temp"] == 27.0 and x["avdd"] == 3.3 and x["r"] == r
             and x["bulk"] == bulk and not x["swap"]]
        assert len(v) == 2, (r, bulk, len(v))
        return float(np.mean(v))
    cases = {"none": ("none", "local"), "nominal": ("nominal", "local"), "high_gbulk": ("high", "global")}
    mut = ("mutation_nl_x1e5" if ota_nl else "mutation_a1_x0.003") if mutate else None
    if mutate:
        cases = {mut: ("none", "local")}
    sfx, pre = ("_otanl", "enob_nl_") if ota_nl else ("", "enob_")
    os.environ["EEG_PEX_REV"] = "r12"
    import enob_sine as E
    orig_dies, orig_noise, orig_nl = E.B.corner_dies, dict(E.N_ADC), E.O.loop_nl
    # the AFE's noise table of the chain (runs/chip_noise_r12/typical_ib3.log) is on the external archive that is
    # missing since 12/5: its typical entry is taken from the chain's own record of 11/14 (enob_sine.json, meta)
    if not os.path.exists(os.path.join(E.NOISE, "typical_ib3.log")):
        typ_afe = json.load(open(os.path.join(HERE, "runs", "enob_sine_r12", "enob_sine.json")))["meta"]["afe_typical"]
        E.afe_noise = lambda: (typ_afe, {})
    out = {}
    for tag, (r, bulk) in cases.items():
        k_a = 0.003 if (mutate and not ota_nl) else 10 ** ((mean(r, bulk, "A_dc_db") - mean("none", "local", "A_dc_db")) / 20)
        k_n = mean(r, bulk, "nin4k") / mean("none", "local", "nin4k")

        def dies(j, k=k_a):
            d = orig_dies(j)
            d[0].a1 *= k
            return d
        E.B.corner_dies = dies
        E.N_ADC = {k: v * k_n for k, v in orig_noise.items()}
        E.OUT = os.path.join(OUT, pre + tag)
        if ota_nl:
            c1 = static_fit("none" if mutate else tag)[1] * (1e5 if mutate else 1.0)

            def loop_nl(dies_, m_, c1=c1):           # every column of --quick is the typical die
                nl1, nl2, used = orig_nl(dies_, m_)
                for i, dd in enumerate(dies_):
                    assert dd.label == "MOS typical", dd.label
                    nl1[i] = c1 * (1.0 + dd.vfs / m_.VREF)
                return nl1, nl2, [u + " (OTA1: supply_r.py static)" for u in used]
            E.O.loop_nl = loop_nl
        argv, sys.argv = sys.argv, ["enob_sine.py", "--quick", "--repeat", "0" if mutate else "8"] + (["--ota-nl"] if ota_nl else [])
        try:
            E.main()
        finally:
            sys.argv = argv
        rows = json.load(open(os.path.join(E.OUT, f"enob_sine{sfx}.json")))["rows"]
        rec = [x for x in rows if x["group"] in ("typical", "repeat")]
        nl = [x for x in rows if x["label"] == "typical, no noise"]
        out[tag] = dict(a1_ratio=k_a, adc_noise_ratio=k_n, records=len(rec), enob=[x["enob"] for x in rec], sinad=[x["sinad"] for x in rec],
                        thd=[x["thd"] for x in rec], hd=[x["hd"][:2] for x in rec], nad_nv=[x["nad_nv"] for x in rec], enob_mean=float(np.mean([x["enob"] for x in rec])),
                        enob_sigma=float(np.std([x["enob"] for x in rec], ddof=1)) if len(rec) > 1 else 0.0, enob_worst=float(min(x["enob"] for x in rec)),
                        thd_mean=float(np.mean([x["thd"] for x in rec])), noiseless_enob=nl[0]["enob"] if nl else None, noiseless_thd=nl[0]["thd"] if nl else None,
                        noiseless_hd=nl[0]["hd"][:2] if nl else None, x1max_mv=[x["x1max"] * 1e3 for x in rec])
    E.B.corner_dies, E.N_ADC, E.O.loop_nl = orig_dies, orig_noise, orig_nl
    name = "supply_r_enob_nl" if ota_nl else "supply_r_enob"
    if mutate:
        x = out[mut]
        ref = json.load(open(os.path.join(OUT, name + ".json")))["none"]
        seen = ref["enob"][0] - x["enob"][0] > 0.5 and ref["noiseless_enob"] - x["noiseless_enob"] > 1.0
        x |= dict(enob_none_first_record=ref["enob"][0], noiseless_enob_none=ref["noiseless_enob"], seen=bool(seen))
        json.dump(out, open(os.path.join(OUT, name + "_mutation.json"), "w"), indent=1)
        print(f"{mut}: ENOB (sine test) {x['enob'][0]:.3f} bit against {ref['enob'][0]:.3f}; without noise {x['noiseless_enob']:.3f} against {ref['noiseless_enob']:.3f}:",
              "seen" if seen else "NOT SEEN (the loop model does not respond to this change)")
        return 0 if seen else 1
    json.dump(out, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    for tag, x in out.items():
        print(f"{tag:11s} A1 x {x['a1_ratio']:.4f}  ADC noise x {x['adc_noise_ratio']:.5f}  ENOB (sine test, DATA SINAD{', OTA static nonlinearity' if ota_nl else ''}) mean {x['enob_mean']:.4f} "
              f"sigma {x['enob_sigma']:.4f} worst {x['enob_worst']:.4f} bit over {x['records']} records, THD mean {x['thd_mean']:.1f} dBc; without noise {x['noiseless_enob']:.3f} bit, "
              f"THD {x['noiseless_thd']:.1f} dBc")


def parse_cases(spec):
    out = []
    for s in spec:
        m = re.fullmatch(r"mc(\d+)(?:-(\d+))?", s)
        if m:
            out += [("mc", k) for k in range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1)]
        else:
            out.append(("corner", s))
    return out


def run_ota1(a):
    jobs = [(c, ph, r, t, v, b) for c in parse_cases(a.cases) for ph in a.phase for r in a.r for t in a.temp for v in a.avdd
            for b in (a.bulk if r != "none" else ["local"])]
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: ota1_job(j[0], j[1], j[2], j[3], a.swap, a.force, j[4], j[5]), jobs))
    for r in res:
        if not r["ok"]:
            print("FAILED", r["job"], r["error"])
            continue
        print(f"{r['job']:38s} Iss {r['iss'] * 1e3:6.3f} mA  Idd {r['idd'] * 1e3:6.3f} mA  gm {(r['gmp'] + r['gmn']) / 2 * 1e3:6.2f} mS  "
              f"A0 {r['A_dc_db']:6.2f} dB  fu(A) {r['A_ugf_hz'] / 1e6:7.2f} MHz  fu(T) {r['T_ugf_hz'] / 1e6:6.2f} MHz  PM {r['PM_deg']:5.1f}  "
              f"vos {r['vos_v'] * 1e6:8.1f} uV  nin {r['nin4k'] * 1e9:6.3f} nV/rtHz" + (f"  tail src {r['vs_tail'] * 1e3:6.1f} mV  load src -{(r['avdd'] - r['vs_load']) * 1e3:6.1f} mV" if "vs_tail" in r else ""))
    report()


def report():
    res = []
    for n in sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []:
        rj = os.path.join(OUT, n, "res.json")
        if os.path.exists(rj):
            res.append(json.load(open(rj)))
    json.dump(res, open(os.path.join(OUT, "supply_r.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "supply_r.json"), len(res), "jobs,", sum(1 for r in res if not r["ok"]), "failed")


LEF_VIA_MA, LEF_M_MA_UM, W_THIN = 0.18, 0.67, 0.38      # the tech LEF's DC values (supply_cut.py) and the thin wires' width


def summary():
    """the numbers of the report from supply_r.json (and the loop's and the sine test's files where they exist)"""
    res = [x for x in json.load(open(os.path.join(OUT, "supply_r.json"))) if x["ok"]]
    S = {}
    rng = lambda v: [float(np.min(v)), float(np.max(v))]  # noqa: E731
    stat = lambda v: dict(mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)), min=float(np.min(v)), max=float(np.max(v)), n=len(v))  # noqa: E731
    # ---- OTA1
    O = [x for x in res if x["job"].startswith("ota1_") and not x["swap"]]
    key = lambda x: (x["case"], x["temp"], x["avdd"], x["phase"])  # noqa: E731
    none = {key(x): x for x in O if x["r"] == "none"}
    typ = {}
    for r, bulk in (("none", "local"), ("zero", "local"), ("nominal", "local"), ("nominal", "global"), ("high", "local"), ("high", "global")):
        hit = [x for x in O if x["case"] == "typical" and x["temp"] == 27.0 and x["avdd"] == 3.3 and x["phase"] == "A" and x["r"] == r and x["bulk"] == bulk]
        if len(hit) != 1:
            continue
        x = hit[0]
        typ[f"{r}_{bulk}"] = dict(idd_ma=x["idd"] * 1e3, iss_ma=x["iss"] * 1e3, gm_ms=x["gmn"] * 1e3, a_dc_db=x["A_dc_db"], t_ugf_mhz=x["T_ugf_hz"] / 1e6,
                                  pm_deg=x["PM_deg"], gm_db=x["GM_db"], nin4k_nv=x["nin4k"] * 1e9, vs_tail_mv=x.get("vs_tail", 0.0) * 1e3, vs_load_mv=(x["avdd"] - x.get("vs_load", x["avdd"])) * 1e3,
                                  via_avdd_x_lef=x["idd"] * 1e3 / LEF_VIA_MA, via_avss_x_lef=x["iss"] * 1e3 / LEF_VIA_MA, wire_avdd_x_lef=x["idd"] * 1e3 / (LEF_M_MA_UM * W_THIN),
                                  wire_avss_x_lef=x["iss"] * 1e3 / (LEF_M_MA_UM * W_THIN))
    S["ota1_typical"] = typ
    cor = {}
    for r in ("none", "nominal", "high"):
        for bulk in ("local", "global"):
            X = [x for x in O if not x["case"].startswith("mc") and x["r"] == r and x["bulk"] == bulk and key(x) in none]
            if not X or (r == "none" and bulk == "global"):
                continue
            N = [none[key(x)] for x in X]
            g = lambda k: np.array([x.get(k, {"vs_tail": 0.0, "vs_load": x["avdd"]}.get(k)) for x in X])  # noqa: E731
            n = lambda k: np.array([x[k] for x in N])  # noqa: E731
            cor[f"{r}_{bulk}"] = dict(cases=len(X), iss_ma=rng(g("iss") * 1e3), idd_ma=rng(g("idd") * 1e3), gm_ms=rng(g("gmn") * 1e3), a_dc_db=rng(g("A_dc_db")), t_ugf_mhz=rng(g("T_ugf_hz") / 1e6),
                                      pm_deg=rng(g("PM_deg")), gm_db=rng(g("GM_db")), iss_ratio=rng(g("iss") / n("iss")), idd_ratio=rng(g("idd") / n("idd")), gm_ratio=rng(g("gmn") / n("gmn")),
                                      t_ugf_ratio=rng(g("T_ugf_hz") / n("T_ugf_hz")), a_dc_delta_db=rng(g("A_dc_db") - n("A_dc_db")), pm_delta_deg=rng(g("PM_deg") - n("PM_deg")),
                                      gm_delta_db=rng(g("GM_db") - n("GM_db")), noise_ratio=rng(g("nin4k") / n("nin4k")), vs_tail_mv=rng(g("vs_tail") * 1e3),
                                      vs_load_mv=rng((g("avdd") - g("vs_load")) * 1e3), via_x_lef=rng(np.maximum(g("iss"), g("idd")) * 1e3 / LEF_VIA_MA),
                                      phase_ab_max_rel=float(max(abs(a["iss"] / b["iss"] - 1) for a in X for b in X if key(a)[:3] == key(b)[:3] and a["phase"] != b["phase"])) if r != "none" else None)
    S["ota1_corners"] = cor
    mc = {}
    for r in ("none", "nominal", "high"):
        X = sorted((x for x in O if x["case"].startswith("mc") and x["r"] == r), key=lambda x: int(x["case"][2:]))
        if X:
            mc[r] = dict(iss_ma=stat([x["iss"] * 1e3 for x in X]), a_dc_db=stat([x["A_dc_db"] for x in X]), t_ugf_mhz=stat([x["T_ugf_hz"] / 1e6 for x in X]), pm_deg=stat([x["PM_deg"] for x in X]),
                         gm_db=stat([x["GM_db"] for x in X]), vos_uv=stat([x["vos_v"] * 1e6 for x in X]), nin4k_nv=stat([x["nin4k"] * 1e9 for x in X]))
            if r != "none":
                base = {x["case"]: x for x in O if x["case"].startswith("mc") and x["r"] == "none"}
                mc[r]["iss_ratio"] = stat([x["iss"] / base[x["case"]]["iss"] for x in X if x["case"] in base])
    S["ota1_mc"] = mc
    # ---- AFE
    A = [x for x in res if x["job"].startswith("afe_")]
    akey = lambda x: (x["case"], x["trims"], x["avdd_board"], x["phase"])  # noqa: E731
    anone = {akey(x): x for x in A if x["r"] == "none" and not x["swap"]}
    TD, TS = ("i_x429", "i_x430", "i_x431", "i_x433", "i_x432"), ("i_x419", "i_x420", "i_x421", "i_x422", "i_x423")

    def arow(x):
        vt = lambda pre, sign, ref: max(sign * (x[k] - ref) for k in x if k.startswith(f"v_{pre}_")) * 1e3 if any(k.startswith(f"v_{pre}_") for k in x) else 0.0  # noqa: E731
        td, ts = sum(abs(x[k]) for k in TD) * 1e3, sum(abs(x[k]) for k in TS) * 1e3
        return dict(noise_nv=x["noise_total_nv"], gain=x["gain"], margin_p_mv=x["margin_p"] * 1e3, margin_n_mv=x["margin_n"] * 1e3, vos_uv=x["vos"] * 1e6, idd_ma=x["idd"] * 1e3,
                    pboost_ma=[abs(x["i_x429"]) * 1e3, abs(x["i_x430"]) * 1e3], nboost_ma=[abs(x["i_x421"]) * 1e3, abs(x["i_x422"]) * 1e3], trunk_avdd_ma=td, trunk_avss_ma=ts,
                    trunk_avdd_x_lef=td / (LEF_M_MA_UM * W_THIN), trunk_avss_x_lef=ts / (LEF_M_MA_UM * W_THIN), nboost_via_x_lef=(abs(x["i_x421"]) + abs(x["i_x422"])) * 1e3 / LEF_VIA_MA,
                    pboost_via_x_lef=max(abs(x["i_x429"]), abs(x["i_x430"])) * 1e3 / LEF_VIA_MA, drop_avdd_mv=vt("ltd", -1, x["avdd_afe"]), drop_avss_mv=vt("lts", 1, x["avss_afe"]),
                    bln_units=x["bln_units"], blp_units=x["blp_units"], afe_ibias=x["afe_ibias"])
    tab = {}
    for x in A:
        if x["case"].startswith("mc") or x["swap"]:
            continue
        tab[f"{x['trims']}_{x['case']}_{x['avdd_board']:.2f}_{x['phase']}_{x['r']}"] = arow(x)
    S["afe_table"] = tab
    ar = {}
    for trims in TRIMS:
        for r in ("zero", "nominal", "high"):
            X = [x for x in A if x["trims"] == trims and x["r"] == r and not x["swap"] and not x["case"].startswith("mc") and akey(x) in anone]
            if not X:
                continue
            N = [anone[akey(x)] for x in X]
            g = lambda k: np.array([x[k] for x in X])  # noqa: E731
            n = lambda k: np.array([x[k] for x in N])  # noqa: E731
            ar[f"{trims}_{r}"] = dict(cases=len(X), noise_ratio=rng(g("noise_total_nv") / n("noise_total_nv")), gain_ratio=rng(g("gain") / n("gain")),
                                      margin_p_delta_mv=rng((g("margin_p") - n("margin_p")) * 1e3), margin_n_delta_mv=rng((g("margin_n") - n("margin_n")) * 1e3),
                                      margin_p_mv=rng(g("margin_p") * 1e3), margin_n_mv=rng(g("margin_n") * 1e3), margin_p_none_mv=rng(n("margin_p") * 1e3), margin_n_none_mv=rng(n("margin_n") * 1e3),
                                      nboost_ratio=rng(np.abs(np.concatenate([g("i_x421") / n("i_x421"), g("i_x422") / n("i_x422")]))),
                                      pboost_ratio=rng(np.abs(np.concatenate([g("i_x429") / n("i_x429"), g("i_x430") / n("i_x430")]))), idd_ratio=rng(g("idd") / n("idd")),
                                      vos_abs_uv=rng(np.abs(g("vos")) * 1e6), vos_none_abs_uv=rng(np.abs(n("vos")) * 1e6), noise_nv=rng(g("noise_total_nv")), noise_none_nv=rng(n("noise_total_nv")),
                                      trunk_avdd_ma=rng([arow(x)["trunk_avdd_ma"] for x in X]), trunk_avss_ma=rng([arow(x)["trunk_avss_ma"] for x in X]),
                                      trunk_avdd_none_ma=rng([arow(x)["trunk_avdd_ma"] for x in N]), trunk_avss_none_ma=rng([arow(x)["trunk_avss_ma"] for x in N]),
                                      drop_avdd_mv=rng([arow(x)["drop_avdd_mv"] for x in X]), drop_avss_mv=rng([arow(x)["drop_avss_mv"] for x in X]))
    S["afe_ranges"] = ar
    sw = []
    for x in A:
        if x["swap"]:
            y = [z for z in A if not z["swap"] and z["r"] == x["r"] and akey(z) == akey(x)]
            if y:
                sw.append((abs(x["noise_total_nv"] / y[0]["noise_total_nv"] - 1), abs(x["gain"] / y[0]["gain"] - 1), abs(abs(x["vos"]) - abs(y[0]["vos"])) * 1e6))
    S["afe_swap"] = dict(cases=len(sw), noise_rel_max=float(max(v[0] for v in sw)), gain_rel_max=float(max(v[1] for v in sw)), vos_abs_change_uv_max=float(max(v[2] for v in sw))) if sw else None
    ab = []
    for x in A:
        if x["phase"] == "B" and not x["swap"] and not x["case"].startswith("mc"):
            y = [z for z in A if not z["swap"] and z["r"] == x["r"] and z["phase"] == "A" and akey(z)[:3] == akey(x)[:3]]
            if y:
                ab.append((abs(x["noise_total_nv"] - y[0]["noise_total_nv"]), abs(x["gain"] - y[0]["gain"]), x["vos"] * 1e6, y[0]["vos"] * 1e6, x["r"]))
    S["afe_phase_ab"] = dict(cases=len(ab), noise_abs_nv_max=float(max(v[0] for v in ab)), gain_abs_max=float(max(v[1] for v in ab)),
                             vos_sum_uv_max=float(max(abs(v[2] + v[3]) for v in ab if v[4] != "none"))) if ab else None
    amc = {}
    for r in ("none", "nominal", "high"):
        X = [x for x in A if x["case"].startswith("mc") and x["r"] == r and not x["swap"]]
        if X:
            amc[r] = dict(noise_nv=stat([x["noise_total_nv"] for x in X]), gain=stat([x["gain"] for x in X]), margin_p_mv=stat([x["margin_p"] * 1e3 for x in X]),
                          margin_n_mv=stat([x["margin_n"] * 1e3 for x in X]), vos_uv=stat([x["vos"] * 1e6 for x in X]), idd_ma=stat([x["idd"] * 1e3 for x in X]))
    S["afe_mc"] = amc
    for name in ("supply_r_loop.json", "supply_r_enob.json", "supply_r_enob_mutation.json", "supply_r_static.json", "supply_r_enob_nl.json", "supply_r_enob_nl_mutation.json"):
        f = os.path.join(OUT, name)
        if os.path.exists(f):
            S[name[9:-5]] = json.load(open(f))
    json.dump(S, open(os.path.join(OUT, "supply_r_summary.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "supply_r_summary.json"))
    f3 = lambda v: "-" if v is None else (" to ".join(f"{u:.4g}" for u in v) if isinstance(v, list) else f"{v:.4g}")  # noqa: E731
    for sec in ("ota1_typical", "ota1_corners", "afe_ranges"):
        print(f"\n== {sec}")
        for k, d in S[sec].items():
            print(f"{k}: " + "; ".join(f"{kk} {f3(vv)}" for kk, vv in d.items()))
    for sec in ("ota1_mc", "afe_mc"):
        print(f"\n== {sec}")
        for k, d in S[sec].items():
            print(f"{k}: " + "; ".join(f"{kk} {vv['mean']:.4g} sd {vv['sd']:.3g} [{vv['min']:.4g}, {vv['max']:.4g}] n {vv['n']}" for kk, vv in d.items()))
    print("\n== afe_swap", S["afe_swap"], "\n== afe_phase_ab", S["afe_phase_ab"])
    return 0


def selftest():
    """the rewriting on a small netlist and a small ladder: device pieces, bulks, resistors; and mutations must fail"""
    lad = dict(rvia_ohm=[4.5, 15.0], rsq_ohm={"m4": [0.09, 0.104]}, places={
        "AVDD via x": dict(title="p", resistors=[["IN", "w_1", "via", 1], ["w_1", "w_2", "wire", "m4", 100.0], ["w_2", "m1_7", "via", 2]],
                           tap_contacts={"m1_7": 10}, drains={"a:1": 512, "a:2": 512, "a:3": 4, "a:4": 4},
                           fingers={"m1_7": {"a:1": 500, "a:2": 512, "a:3": 4, "a:4": 4}, "w_2": {"a:1": 12}}),
        "AVSS via x": dict(title="n", resistors=[["IN", "m1_1", "via", 1]], tap_contacts={"m1_1": 5}, drains={"b:1": 128, "b:2": 1, "b:3": 1},
                           fingers={"m1_1": {"b:1": 128, "b:2": 1, "b:3": 1}})})
    net = """.subckt o A VDD VSS
X10 T G VSS VSS nfet_03v3 w=10u l=1u M=128 par=128
X11 T A D VSS nfet_03v3 w=10u l=1u M=1024 par=1024
X27 N N VDD VDD pfet_03v3 w=10u l=2u M=4 par=4
X28 VDD N B VDD pfet_03v3 w=10u l=2u M=4 par=4
X31 NB C VSS VSS nfet_03v3 w=10u l=2u
X34 VSS C NA VSS nfet_03v3 w=10u l=2u
X35 P1N B VDD VDD pfet_03v3 w=10u l=4u M=512 par=512
X36 P1P B VDD VDD pfet_03v3 w=10u l=4u M=512 par=512
C1 T VSS 1f
.ends o
"""
    out = rewrite(net, lad, "nominal").splitlines()
    exp = ["X10_0 T G LVS_m1_1 LVS_m1_1 nfet_03v3 w=10u l=1u M=128 par=128", "X11 T A D LVSB nfet_03v3 w=10u l=1u M=1024 par=1024",
           "X27_0 N N LVD_m1_7 LVD_m1_7 pfet_03v3 w=10u l=2u M=4 par=4", "X28_0 LVD_m1_7 N B LVD_m1_7 pfet_03v3 w=10u l=2u M=4 par=4",
           "X31_0 NB C LVS_m1_1 LVS_m1_1 nfet_03v3 w=10u l=2u M=1", "X34_0 LVS_m1_1 C NA LVS_m1_1 nfet_03v3 w=10u l=2u M=1",
           "X35_0 P1N B LVD_m1_7 LVD_m1_7 pfet_03v3 w=10u l=4u M=500 par=500", "X35_1 P1N B LVD_w_2 LVD_w_2 pfet_03v3 w=10u l=4u M=12 par=12",
           "X36_0 P1P B LVD_m1_7 LVD_m1_7 pfet_03v3 w=10u l=4u M=512 par=512", "C1 T VSS 1f",
           "RLVD_0 VDD LVD_w_1 4.5", "RLVD_1 LVD_w_1 LVD_w_2 9", "RLVD_2 LVD_w_2 LVD_m1_7 2.25", "RLVD_B0 LVD_m1_7 LVDB 10000",
           "RLVS_0 VSS LVS_m1_1 4.5", "RLVS_B0 LVS_m1_1 LVSB 20000"]
    ok = all(e in out for e in exp) and len(out) == len(exp) + 2
    high = rewrite(net, lad, "high")
    ok = ok and "RLVD_1 LVD_w_1 LVD_w_2 10.4" in high and "RLVD_0 VDD LVD_w_1 15" in high
    swapped = rewrite(net, lad, "nominal", swap=True)
    ok = ok and "X36_1 P1P B LVD_w_2 LVD_w_2 pfet_03v3 w=10u l=4u M=12 par=12" in swapped
    glob = rewrite(net, lad, "nominal", bulk_mode="global").splitlines()
    ok = ok and "X10_0 T G LVS_m1_1 VSS nfet_03v3 w=10u l=1u M=128 par=128" in glob and "X11 T A D VSS nfet_03v3 w=10u l=1u M=1024 par=1024" in glob \
        and not any("LVDB" in x or "LVSB" in x for x in glob)
    bad = 0
    for mut in (net.replace("M=128 par=128", "M=127 par=127"), net.replace("X11 T A D VSS", "X11 T A VSS VSS"), net.replace("X34 VSS C NA VSS nfet_03v3 w=10u l=2u\n", "")):
        try:
            rewrite(mut, lad, "nominal")
        except AssertionError:
            bad += 1
    print("pieces and resistors as expected:", ok, "| mutations refused:", bad, "of 3")
    # the comparison of the loop runs' DAC1 levels: the same run, one clock changed, and every change one grid point late
    rng = np.random.default_rng(1)
    t = np.arange(5001) * 20e-9
    lev = rng.integers(8, 24, 200)

    def run(levels, late=0.0):
        k = levels[np.clip(np.floor((t - 0.31e-6 - late) / T_CLK).astype(int), 0, len(levels) - 1)]
        c = np.zeros((len(t), 11))
        c[:, 9] = (k - 15.5) / 31
        c[:, 1] = 0.01 * k
        return c
    other = lev.copy()
    other[60] += 1
    same, one, late = (loop_compare(t, run(lev), t, run(x, d)) for x, d in ((lev, 0.0), (other, 0.0), (lev, 20e-9)))
    lok = (same["clocks_with_a_different_dac1_level"] == 0 and one["clocks_with_a_different_dac1_level"] == 1 and one["largest_level_difference"] == 1
           and late["clocks_with_a_different_dac1_level"] == 0 and 70 <= same["clocks"] <= 82 and abs(late["clock_phase_shift_ns"] - 20) < 1)
    print("loop comparison: same run", same["clocks_with_a_different_dac1_level"], "| one clock changed", one["clocks_with_a_different_dac1_level"],
          "| changes one grid point late", late["clocks_with_a_different_dac1_level"], f"(phase shift {late['clock_phase_shift_ns']:.1f} ns) | clocks", same["clocks"])
    ok = ok and lok
    print("SELFTEST", "ok" if ok and bad == 3 else "FAILED")
    return 0 if ok and bad == 3 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("ota1", "afe", "loop", "static", "enob", "report", "summary", "selftest"))
    ap.add_argument("--ota-nl", action="store_true", help="enob: with the OTAs' static nonlinearity in the loop (OTA1's from the static sweeps with the networks)")
    ap.add_argument("--mutate", action="store_true", help="enob: only the check of the check (OTA1's gain x 0.003 must lower the SINAD)")
    ap.add_argument("--trims", nargs="+", default=["map"], choices=TRIMS)
    ap.add_argument("--afe-avdd", nargs="+", type=float, default=[3.40], help="board AVDD of the AFE's chip bench (V)")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--cases", nargs="+", default=["typical"])
    ap.add_argument("--r", nargs="+", default=["none", "zero", "nominal", "high"], choices=("none",) + tuple(RMODEL))
    ap.add_argument("--phase", nargs="+", default=["A"], choices=("A", "B"))
    ap.add_argument("--temp", nargs="+", type=float, default=[27.0])
    ap.add_argument("--avdd", nargs="+", type=float, default=[3.3])
    ap.add_argument("--bulk", nargs="+", default=["local"], choices=("local", "global"))
    ap.add_argument("--swap", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.what == "selftest":
        return selftest()
    if a.what == "report":
        return report()
    if a.what == "loop":
        return run_loop(a)
    if a.what == "afe":
        return run_afe(a)
    if a.what == "enob":
        return run_enob(a.mutate, a.ota_nl)
    if a.what == "static":
        return run_static(a)
    if a.what == "summary":
        return summary()
    return run_ota1(a)


if __name__ == "__main__":
    sys.exit(main())
