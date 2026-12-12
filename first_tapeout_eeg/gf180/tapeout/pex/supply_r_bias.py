#!/usr/bin/env python3
"""The supply wire of the bias block's current mirror (FGS audit item B6) put into the benches of supply_r.py (12/12).

eeg_bias makes every bias current of the chip with one PMOS mirror (gate GP, W10 / L4 fingers in 15 strips). 14 strips
take AVDD through one Via3 and one 0.38 um Metal3 wire that runs past them (215 um, fed at one end); the mirror's
reference (the diode GP, in the strip next to the feed) and its outputs (the last ones, NA1 / NA2 for the ADC's OTAs,
at the far end) sit at different points of that wire, so the outputs' sources are lower than the reference's by the
drop along the wire, and their currents are smaller than the mirror ratio says. pex.py extracts capacitance only, so
no simulation had this. supply_ladder_bias.py writes the network and the fingers per node and output
(runs/audit_fgs_20261209/supply_ladder_bias.json); here the extracted eeg_bias gets it:
  - every mirror device (pfet W10 / L4, gate GP, one side on VDD) is split over the network's nodes with the fingers
    the layout has there (M = fingers), its source on the node; bulk on the node too (--bulk local: the strips' n-well
    taps hang on the same wire next to the sources) or on VDD (--bulk global: the other bound);
  - the two W1 / L6.2 devices of the DAC2 references and the W1 / L50 start-up device go on their nodes behind the
    second via (with the last strip: IQ, ITST);
  - a 0 V source in every output's drain (VIB_<net>) reads its current; with --bias-r none only these are added.
R models as supply_r.py: none, zero (x 1e-4: must reproduce none), nominal, high, hot (high x 1.2: the slow metal at 85 C).

The AVSS side (12/12, second pass; --sides ds, the default, puts both sides in, dd the AVDD side alone as the first
pass did, ss the AVSS side alone): every NMOS with one channel end on VSS whose drain is one of the block's outputs
behind the AVSS vias (NSIZE) is split over its via's nodes in the same way, and the ground ends of the reference
resistor R0 (behind bias_nl2a's via, with the ND diode and the BLP mirror) and of the cascode bias string (bias_rdiv)
move to their nodes; any other resistor with one end on VSS stops the rewriting. The beta multiplier's reference
current is set by R0, whose ground rises with the currents of ND and BLP, and the diodes NT / NA1 (VBN / VBN1 for the
AFE's and OTA1's tails) rise on their own via: the two sides act in opposite directions on the tail currents.
Folders: <state letter><side prefix><bias R>[_gbulk] with the prefix "" for dd, "s_" for ss, "ds_" for ds.

The state of the bias block (--state): the drop along the wire depends on every current the mirror carries, so the
block has to be in the chip's state. The AFE chip bench has it (AFE_IBIAS 3, the corner's booster trims, BLN, BLP and
IQ on their loads). The block benches of the ADC keep the block at its reset codes with BLN and IQ open (their legs
carry nothing). chip (default): in those decks the codes become the chip's (AFE_IBIAS 3 and the booster trims of
supply_r.TRIM_MAP for the corner; a Monte Carlo seed takes typical's), BLN goes to a 1.17 V source and BLP to a 1.84 V
source (their levels in the AFE chip bench, typical; without the BLP load the BLP mirror carries nothing and the rise
of R0's ground is understated) and IQ to the diode stand-in of that bench. bench: the decks as they are (kept as the
comparison; folders b<bias R>, chip: c<bias R>). chipmax: as chip with the largest booster trims (8 / 8 units), the
largest current in the wire (folders m<bias R>; the AFE bench takes --trims max for it).

Commands (each runs supply_r.py's job of that name with the bias block replaced; supply_r.py's own networks of OTA1 or
of the AFE's boosters are chosen with --r as there, so "--bias-r nominal --r none" is the bias wire alone and
"--bias-r nominal --r nominal" the two together):
  ota1    supply_r.ota1_job (the OTA1 bench: adc_block_mc.ota_deck)
  afe     supply_r.afe_job (the AFE chip bench: afe_chip_noise.deck)
  static  supply_r.static_job (ota_static.py's sweep of OTA1)
  loop    supply_r.loop_build (the extracted ADC loop, 20 kHz 0.28 V pk, 100 us) with the bias wire as well: --build
          writes the folders (the loop deck has BLN, BLP and IQ on loads; its codes become the chip's) and
          runs/supply_r_bias/run_loop.sh for a Terminal tab; --analyze runs supply_r.loop_analyze per folder
  report  collects runs/supply_r_bias/*/*/res.json into runs/supply_r_bias/supply_r_bias.json
  summary the report's numbers from that file (runs/supply_r_bias/supply_r_bias_summary.json)
  padcases  the blocks' current changes for chip/audit_fgs/supply_share.py (runs/supply_r_bias/pad_cases.json)
  padbench  the blocks' currents per corner, temperature and network straight from the benches (--from: the runs
            folders to read, --start-json: supply_r_start's report for the reset state), for supply_share.py
            (--out's folder, pad_cases_bench.json)
  selftest  the rewriting on a small netlist: the pieces, their nodes and multipliers, the probes; a netlist whose
          finger count differs from the layout's must be refused; the solved network (numpy) against a hand value.

--out NAME writes under runs/NAME instead of runs/supply_r_bias (the folder of rounds 7-8, archived on 12/12); --afe-temp T
runs the AFE chip bench at T (corner cases; one temperature per --out folder; the results get afe_temp).

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_bias.py ota1 [--bias-r none zero nominal high] [--r none nominal high]
           [--sides ds] [--state chip] [--cases ...] [--phase A B] [--temp 27 85] [--avdd 3.3] [--bulk local global] [--jobs 4] [--force]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_bias.py afe [--bias-r ...] [--r ...] [--cases ...] [--trims map] [--afe-avdd 3.40]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_bias.py static [--bias-r ...] [--r ...] [--bulk ...]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_bias.py report | selftest
Output: runs/supply_r_bias/<state letter><side prefix><bias R>[_gbulk]/<supply_r.py's job folder>/, runs/supply_r_bias/supply_r_bias.json,
        runs/supply_r_bias/supply_r_bias_summary.json
"""
import argparse
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_r as S  # noqa: E402

REPO = S.REPO
LADB = os.path.join(REPO, "gf180", "tapeout", "layout", "runs", "audit_fgs_20261209", "supply_ladder_bias.json")
OUT = os.path.join(HERE, "runs", "supply_r_bias")
PLACES = (("AVDD bias via A", "LBA_"), ("AVDD bias via B", "LBB_"))
# the AVSS side (12/12): every NMOS strip behind its own Via3, the reference resistor R0 behind bias_nl2a's
PLACES_SS = (("AVSS bias via nl1", "LSA_"), ("AVSS bias via nl2a", "LSB_"), ("AVSS bias via nl2b", "LSC_"), ("AVSS bias via mn1_0", "LSD_"),
             ("AVSS bias via mn1_1", "LSE_"), ("AVSS bias via rdiv", "LSF_"))
NSIZE = {"NT": ("10u", "1u"), "NA1": ("10u", "1u"), "SB": ("10u", "1u"), "ND": ("10u", "2u"), "BLP": ("10u", "2u"), "NC": ("10u", "2u"), "NA2": ("10u", "2u"),
         "G1": ("10u", "4u"), "GP": ("2u", "1u"), "ND2": ("1u", "20u"), "IDP": ("1u", "20u")}      # the NMOS behind those vias, by drain net: (W, L)
RES_SS = {("2u", "3.3u"): ("AVSS bias via nl2a", "r0", 4), ("1u", "74.53u"): ("AVSS bias via rdiv", "rdiv", 2)}   # (r_width, r_length): place, tag, Poly2 contacts
SIDES = "ds"                                     # which side's networks go in: dd (AVDD only), ss (AVSS only), ds (both)
SMALL = {("1u", "6.2u"): "W1/L6.2", ("1u", "50u"): "W1/L50"}


STATE = "chip"
AFE_TEMP = 27.0                                  # --afe-temp: the AFE chip bench's temperature (its folders do not carry it: use --out)
CODES = "VCIB1 IB1 0 3.3\nVCIB0 IB0 0 0\nVCBP1 BP1 0 0\nVCBP0 BP0 0 3.3\nVCBN1 BN1 0 0\nVCBN0 BN0 0 3.3\n"      # viz_data.BIAS_ADC
BLN_V = 1.17                                     # V(BLN) in the AFE chip bench (typical, 4 units: 1.173 V)
IQ_LOAD = "XDQ IQ IQ 0 0 nfet_03v3 W=4u L=2u nf=1 m=8\n"   # afe_chip_noise.deck's stand-in for the quantizer's diode
BLP_V = 1.84                                     # V(BLP) above the block's AVSS in the AFE chip bench (typical: 1.867 V - 0.030 V); added 12/12 with
#                                                  the AVSS side: the BLP mirror's current shares the reference resistor's ground via


def variant(brm, bulk):
    side = {"dd": "", "ss": "s_", "ds": "ds_"}[SIDES] if brm != "none" else ""
    return {"chip": "c", "bench": "b", "chipmax": "m"}[STATE] + side + brm + ("_gbulk" if bulk != "local" and brm != "none" else "")


def chip_state(deck, corner):
    """the block deck with eeg_bias in the chip's state (see the docstring)"""
    bln, blp = (8, 8) if STATE == "chipmax" else S.TRIM_MAP[corner]
    (p1, p0), (n1, n0) = S.UNITS[bln], S.UNITS[blp]
    assert deck.count(CODES) == 1 and "VBLNL" not in deck and "VBLPL" not in deck and "XDQ " not in deck
    return deck.replace(CODES, f"VCIB1 IB1 0 3.3\nVCIB0 IB0 0 3.3\nVCBP1 BP1 0 {p1}\nVCBP0 BP0 0 {p0}\nVCBN1 BN1 0 {n1}\nVCBN0 BN0 0 {n0}\n"
                        f"VBLNL BLN 0 {BLN_V}\nVBLPL BLP 0 {BLP_V}\n" + IQ_LOAD)


def par(tok, key):
    return next((t.split("=")[1] for t in tok[6:] if t.lower().startswith(key + "=")), None)


def rpar(tok, key):
    return next((t.split("=")[1] for t in tok[5:] if t.lower().startswith(key + "=")), None)


def ss_tables(ladb):
    """({NMOS drain name: {prefixed node: fingers}}, {resistor size: prefixed node}) of the AVSS places"""
    nf, rn = {}, {}
    for k, pre in PLACES_SS:
        p = ladb["places"][k]
        assert not p["problems"] and not p["nodes_without_resistor"] and not p["poly_nodes_without_resistor"], p["title"]
        for node, f in p["fingers"].items():
            for name, n in f.items():
                nf.setdefault(name, {})[pre + node] = n
    for size, (k, _, cnt) in RES_SS.items():
        pre = dict(PLACES_SS)[k]
        (node, n), = ladb["places"][k]["poly_contacts"].items()
        assert n == cnt, (k, n, cnt)
        rn[size] = pre + node
    assert set(nf) == set(NSIZE), sorted(set(nf) ^ set(NSIZE))
    return nf, rn


def rewrite_bias(text, ladb, rmodel, bulk_mode="local", sides=None):
    """the text with the eeg_bias subcircuit's mirror on the supply networks (sides: dd the AVDD side only, ss the AVSS
    side only, ds both; default the module's SIDES); returns (text, {output: [nodes]})"""
    sides = sides or SIDES
    rs = rmodel if "s" in sides else "none"
    rmodel = rmodel if "d" in sides else "none"
    nf_ss, rn_ss = ss_tables(ladb) if rs != "none" else ({}, {})
    seen_ss, seen_r = set(), set()
    places = [(ladb["places"][k], pre) for k, pre in PLACES]
    where = {}
    for p, pre in places:
        assert not p["problems"] and not p["nodes_without_resistor"], p["title"]
        for name in p["drains"]:
            assert name not in where, name
            where[name] = (p, pre)
    small = {}
    for p, pre in places:
        for size, nodes in p["small_devices"].items():
            assert size not in small and len(nodes) == 1, size
            (node, n), = nodes.items()
            small[size] = [pre + node, n]
    assert "IBP_" not in text and "LBA_" not in text and "LBB_" not in text and not re.search(r"LS[A-F]_", text)
    out, seen, inside, n_small = [], {}, False, {k: 0 for k in small}
    for ln in text.splitlines():
        tok = ln.split()
        if tok[:2] == [".subckt", "eeg_bias"]:
            inside = True
            assert tok[-2:] == ["VDD", "VSS"], tok[-2:]
        if inside and tok and tok[0][:1] in "Xx" and len(tok) > 5 and tok[5] == "pfet_03v3":
            w, ln_ = par(tok, "w"), par(tok, "l")
            on_vdd = [i for i in (1, 3) if tok[i] == "VDD"]
            if (w, ln_) == ("10u", "4u") and tok[2] == "GP":
                assert len(on_vdd) == 1, ln
                di = 4 - on_vdd[0]
                name = tok[di]
                assert name in where and name not in seen, name
                p, pre = where[name]
                m = int(par(tok, "m") or 1)
                assert m == p["drains"][name], (name, m, p["drains"][name])
                t = list(tok)
                t[di] = "IBP_" + name
                if rmodel == "none":
                    seen[name] = ["VDD"]
                    out.append(" ".join(t))
                else:
                    nf = {n: f[name] for n, f in p["fingers"].items() if name in f}
                    new = S.split(t, "VDD", nf, pre, bulk_mode == "local")
                    seen[name] = [pre + n for n in sorted(nf)]
                    out += new
                continue
            if (w, ln_) in SMALL and len(on_vdd) == 1 and rmodel != "none":
                size = SMALL[(w, ln_)]
                assert int(par(tok, "m") or 1) == 1, ln
                n_small[size] += 1
                tok[on_vdd[0]] = small[size][0]
                if bulk_mode == "local":
                    assert tok[4] == "VDD", ln
                    tok[4] = small[size][0]
                ln = " ".join(tok)
        if inside and rs != "none" and tok and tok[0][:1] in "Xx" and len(tok) > 5 and tok[5] == "nfet_03v3":
            on_vss = [i for i in (1, 3) if tok[i] == "VSS"]
            if len(on_vss) == 1 and tok[4 - on_vss[0]] in nf_ss:
                name = tok[4 - on_vss[0]]
                assert (par(tok, "w"), par(tok, "l")) == NSIZE[name] and name not in seen_ss and tok[4] == "VSS", ln
                out += S.split(tok, "VSS", nf_ss[name], "", bulk_mode == "local")
                seen_ss.add(name)
                continue
        if inside and rs != "none" and tok and tok[0][:1] in "Xx" and len(tok) > 4 and tok[4] == "ppolyf_u_1k" and (tok[1] == "VSS") != (tok[2] == "VSS"):
            size = (rpar(tok, "r_width"), rpar(tok, "r_length"))
            assert size in rn_ss and size not in seen_r, ln              # every resistor with an end on VSS is behind one of the vias
            tok[1 if tok[1] == "VSS" else 2] = rn_ss[size]
            seen_r.add(size)
            ln = " ".join(tok)
        if inside and tok[:1] == [".ends"]:
            assert set(seen) == set(where), sorted(set(where) - set(seen))
            if rmodel != "none":
                assert all(n_small[k] == small[k][1] for k in small), (n_small, small)
                ci, scale = S.RMODEL[rmodel]
                for p, pre in places:
                    out += S.r_lines(ladb, p, pre, "VDD", ci, scale)
            if rs != "none":
                assert seen_ss == set(nf_ss) and seen_r == set(rn_ss), (sorted(set(nf_ss) - seen_ss), sorted(set(rn_ss) - seen_r))
                ci, scale = S.RMODEL[rs]
                for k, pre in PLACES_SS:
                    out += S.r_lines(ladb, ladb["places"][k], pre, "VSS", ci, scale)
            out += [f"VIB_{name} IBP_{name} {name} 0" for name in sorted(seen)]
            inside = False
        out.append(ln)
    assert set(seen) == set(where), sorted(set(where) - set(seen))
    assert rs == "none" or (seen_ss == set(nf_ss) and seen_r == set(rn_ss))
    return "\n".join(out) + "\n", seen


def bias_prints(ladb, rmodel, inst, vdd, vss="0", sides=None):
    """the control lines that print every output's current and, with the networks, its mean source level below the
    block's VDD pin (weighted by fingers); with the AVSS networks, the mean source level of each NMOS above the
    block's VSS pin (s_vsn_<drain>) and the level of the two resistor ends (s_vsn_r0, s_vsn_rdiv)"""
    sides = sides or SIDES
    rs = rmodel if "s" in sides else "none"
    rmodel = rmodel if "d" in sides else "none"
    names = sorted(n for k, _ in PLACES for n in ladb["places"][k]["drains"])
    out = "".join(f"let s_ib_{n.lower()} = i(v.{inst}.vib_{n.lower()})\n" for n in names) + "print " + " ".join(f"s_ib_{n.lower()}" for n in names) + "\n"
    out += f"let s_b_gp = v({inst}.gp)\nlet s_b_g1 = v({inst}.g1)\nlet s_b_s2 = v({inst}.s2)\nlet s_b_vdd = v({vdd})\nprint s_b_gp s_b_g1 s_b_s2 s_b_vdd\n"
    if rs != "none":
        nf, rn = ss_tables(ladb)
        sub = "" if vss == "0" else f" - v({vss})"
        for name, f in sorted(nf.items()):
            tot = sum(f.values())
            terms = [f"{n / tot:.9g} * v({inst}.{node.lower()})" for node, n in sorted(f.items())]
            tag = f"s_vsn_{name.lower()}"
            out += f"let {tag} = 0\n" + "".join(f"let {tag} = {tag} + {' + '.join(terms[i:i + 6])}\n" for i in range(0, len(terms), 6))
            out += f"let {tag} = {tag}{sub}\nprint {tag}\n"
        for size, (_, tag, _) in RES_SS.items():
            out += f"let s_vsn_{tag} = v({inst}.{rn[size].lower()}){sub}\nprint s_vsn_{tag}\n"
    if rmodel != "none":
        for k, pre in PLACES:
            p = ladb["places"][k]
            for name, tot in p["drains"].items():
                terms = [f"{f[name] / tot:.9g} * v({inst}.{(pre + n).lower()})" for n, f in sorted(p["fingers"].items()) if name in f]
                tag = f"s_vsb_{name.lower()}"
                out += f"let {tag} = 0\n" + "".join(f"let {tag} = {tag} + {' + '.join(terms[i:i + 6])}\n" for i in range(0, len(terms), 6))
                out += f"let {tag} = v({vdd}) - {tag}\nprint {tag}\n"
    return out


def bias_file(brm, bulk):
    """the par = M extraction of eeg_bias (adc_block_mc.net) with the networks, written once per variant"""
    M = S.bench()
    src = ORIG_NET("eeg_bias")
    dst = os.path.join(OUT, "nets", f"eeg_bias_{variant(brm, bulk)}.spice")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    text, _ = rewrite_bias(open(src).read(), json.load(open(LADB)), brm, bulk)
    text = f"* {os.path.relpath(src, REPO)} with the mirror's supply networks of supply_ladder_bias.json ({brm}, bulk {bulk}, sides {SIDES}; supply_r_bias.py)\n" + text
    if not os.path.exists(dst) or open(dst).read() != text:       # other drivers may be reading it: replace in one step, and only when it differs
        tmp = f"{dst}.{os.getpid()}.tmp"
        open(tmp, "w").write(text)
        os.replace(tmp, dst)
    del M
    return dst


ORIG_NET = None


def patch_block(brm, bulk):
    """adc_block_mc's decks take the rewritten eeg_bias and print its currents; supply_r.py writes under the variant"""
    global ORIG_NET
    M = S.bench()
    if ORIG_NET is None:
        ORIG_NET = M.net
        orig_run = M.run_deck
        M._orig_run_deck = orig_run
    path = bias_file(brm, bulk)
    ladb = json.load(open(LADB))
    M.net = lambda name: path if name == "eeg_bias" else ORIG_NET(name)

    def run_deck(d, deck, files, _run=M._orig_run_deck):
        if STATE != "bench":
            case = os.path.basename(d).split("_")[2]
            deck = chip_state(deck, case if case in S.TRIM_MAP else "typical")
        anchor = "print vos vod vocm"
        if deck.count(anchor) == 1:
            deck = deck.replace(anchor, bias_prints(ladb, brm, "xb", "avdd", "0") + ("let s_ib_blpsink = -i(vblpl)\nprint s_ib_blpsink\n" if STATE != "bench" else "") + anchor)
        return _run(d, deck, files)
    M.run_deck = run_deck
    S.OUT = os.path.join(OUT, variant(brm, bulk))
    os.makedirs(S.OUT, exist_ok=True)


def patch_afe(brm, bulk):
    os.environ["EEG_PEX_REV"] = "r13"
    import afe_chip_noise as C
    P = C.P
    if not hasattr(P, "_orig_run"):
        P._orig_run = P.run
    ladb = json.load(open(LADB))

    def run(d, deck, _run=P._orig_run):
        i0, i1 = deck.index(".subckt eeg_bias "), deck.index(".ends eeg_bias") + len(".ends eeg_bias\n")
        new, _ = rewrite_bias(deck[i0:i1], ladb, brm, bulk)
        deck = deck[:i0] + new + deck[i1:]
        if AFE_TEMP != 27.0:                          # corner runs only: a Monte Carlo deck's resistors take res_mm_temp, not .temp (afe_startup.head)
            assert deck.count(".temp 27\n") == 1 and "res_mm_temp" not in deck
            deck = deck.replace(".temp 27\n", f".temp {AFE_TEMP:g}\n")
        anchor = "ac dec 20 0.1 1e7\n"
        assert deck.count(anchor) == 1
        deck = deck.replace(anchor, bias_prints(ladb, brm, "xb", "avdd_bias", "avss_bias") + "let s_vbn = v(vbn_bias)\nlet s_vbcm = v(vbcm_bias)\nprint s_vbn s_vbcm\n" + anchor)
        return _run(d, deck)
    P.run = run
    S.OUT = os.path.join(OUT, variant(brm, bulk))
    os.makedirs(S.OUT, exist_ok=True)


def loop_build(brm, r, bulk):
    """supply_r.loop_build's folder with the bias wire in its eeg_bias and the chip's codes in its deck"""
    assert STATE == "chip"
    S.OUT = os.path.join(OUT, variant(brm, bulk))
    os.makedirs(S.OUT, exist_ok=True)
    d, n = S.loop_build(r, bulk)
    bp = os.path.join(d, "eeg_bias_pex.spice")
    text, seen = rewrite_bias(open(bp).read(), json.load(open(LADB)), brm, bulk)
    open(bp, "w").write(f"* with the mirror's supply networks of supply_ladder_bias.json ({brm}, bulk {bulk}; supply_r_bias.py)\n" + text)
    cp = os.path.join(d, "circuit.spice")
    deck = open(cp).read()
    bln, blp = S.TRIM_MAP["typical"]
    (p1, p0), (n1, n0) = S.UNITS[bln], S.UNITS[blp]
    assert deck.count(CODES) == 1 and "XLN BLN BLN 0 0 nfet_03v3" in deck
    open(cp, "w").write(deck.replace(CODES, f"VCIB1 IB1 0 3.3\nVCIB0 IB0 0 3.3\nVCBP1 BP1 0 {p1}\nVCBP0 BP0 0 {p0}\nVCBN1 BN1 0 {n1}\nVCBN0 BN0 0 {n0}\n"))
    meta = json.load(open(os.path.join(d, "meta.json"))) | {"bias_r": brm, "bias_bulk": bulk, "bias_sides": SIDES, "bias_codes": "AFE_IBIAS 3, BLN 4 units, BLP 2 units"}
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1)
    return d, n, len(seen)


def run_loop(a):
    pairs = [(b, r, k) for b in a.bias_r if b not in ("none", "zero") for r in a.r for k in a.bulk]
    if a.analyze:
        for b, r, k in pairs:
            S.OUT = os.path.join(OUT, variant(b, k))
            print(f"== {variant(b, k)}")
            S.loop_analyze()
        return 0
    cmds = []
    for b, r, k in pairs:
        d, n, m = loop_build(b, r, k)
        print(f"{os.path.relpath(d, REPO)}: {n} device lines of OTA1, {m} mirror outputs of eeg_bias")
        cmds.append(f"(cd {d} && nice -n 5 ngspice -b circuit.spice > run.log 2>&1; echo LOOP_RUN_ENDED >> run.log) &")
    sh = os.path.join(OUT, "run_loop.sh")
    open(sh, "w").write("#!/bin/bash\n# the loop runs with the bias wire and OTA1's networks (supply_r_bias.py loop --build); start in a Terminal tab\n" + "\n".join(cmds)
                        + "\nwait\necho ALL_LOOP_RUNS_ENDED\n")
    os.chmod(sh, 0o755)
    print("start:", sh)
    return 0


def tag_results(brm, bulk):
    d = os.path.join(OUT, variant(brm, bulk))
    for n in sorted(os.listdir(d)):
        rj = os.path.join(d, n, "res.json")
        if os.path.exists(rj):
            r = json.load(open(rj))
            if r.get("bias_r") != brm or "bias_state" not in r:
                r |= dict(bias_r=brm, bias_bulk=bulk if brm != "none" else "local", variant=variant(brm, bulk), bias_state=STATE, bias_sides=SIDES if brm != "none" else "none")
                json.dump(r, open(rj, "w"), indent=1)
            if n.startswith("afe_") and AFE_TEMP != 27.0 and r.get("afe_temp") != AFE_TEMP:
                assert "afe_temp" not in r, (rj, r["afe_temp"], AFE_TEMP)      # one temperature per --out folder
                r["afe_temp"] = AFE_TEMP
                json.dump(r, open(rj, "w"), indent=1)


def parse_variant(name):
    """the tags a variant folder's name stands for (variant()'s inverse); None for a name that is not a variant"""
    m = re.fullmatch(r"([cbm])(ds_|s_|)(none|zero|nominal|high|hot)(_gbulk)?", name)
    if not m or (m.group(3) == "none" and (m.group(2) or m.group(4))):
        return None
    brm = m.group(3)
    return dict(bias_r=brm, bias_bulk="global" if m.group(4) else "local", variant=name, bias_state={"c": "chip", "b": "bench", "m": "chipmax"}[m.group(1)],
                bias_sides={"": "dd", "s_": "ss", "ds_": "ds"}[m.group(2)] if brm != "none" else "none")


def report():
    """every result under the variant folders; a result a stopped or still running command left without its tags
    (tag_results runs when a command ends) gets them here from its folder's name (in this list, not in its file)"""
    res, late = [], 0
    for v in sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []:
        if not os.path.isdir(os.path.join(OUT, v)) or v == "nets":
            continue
        tags = parse_variant(v)
        if tags is None:
            raise SystemExit(f"{v}: not a variant folder")
        for n in sorted(os.listdir(os.path.join(OUT, v))):
            rj = os.path.join(OUT, v, n, "res.json")
            if os.path.exists(rj):
                r = json.load(open(rj))
                bad = {k: (r[k], tags[k]) for k in tags if k in r and r[k] != tags[k]}
                assert not bad, (rj, bad)
                late += any(k not in r for k in tags)
                res.append(r | tags)
    print(late, "results tagged from their folder's name")
    json.dump(res, open(os.path.join(OUT, "supply_r_bias.json"), "w"), indent=1)
    print("wrote", os.path.join(OUT, "supply_r_bias.json"), len(res), "jobs,", sum(1 for r in res if not r["ok"]), "failed")
    return res


def show_bias(brm, bulk, kind):
    d = os.path.join(OUT, variant(brm, bulk))
    for n in sorted(os.listdir(d)):
        rj = os.path.join(d, n, "res.json")
        if not n.startswith(kind) or not os.path.exists(rj):
            continue
        r = json.load(open(rj))
        if not r["ok"] or "ib_gp" not in r:
            continue
        print(f"   {variant(brm, bulk)}/{n}: GP {r['ib_gp'] * 1e6:.3f} uA; per finger relative to GP's: "
              + " ".join(f"{k[3:].upper()} {r[k] / r['ib_gp']:.4f}" for k in sorted(r) if k.startswith("ib_") and k not in ("ib_gp",) and abs(r[k]) > 1e-9))


NAMES = ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2", "iq", "itst")
VIA_A = NAMES[:17]


SIDE_PRE = {"dd": "", "ss": "s_", "ds": "ds_"}          # the variants' folder prefixes after the state's letter
VS = ("nt", "na1", "sb", "nd", "blp", "nc", "na2", "g1", "r0", "rdiv")


def avss_first_order(r, ladb, ci):
    """the AVSS nodes' levels of a block-bench result by hand: the networks of supply_ladder_bias.json solved (numpy)
    for the run's own currents, against the levels ngspice printed. NT's diode takes the NT output and the three
    AFE_IBIAS legs (all on at code 3), R0 the reference leg's current (GP's), the cascode string V(VDD) / 328.36 kohm
    is left out (its own via). Returns {name: (hand mV, ngspice mV)}"""
    cur = dict(NT=r["ib_nt"] + r["ib_ta"] + r["ib_tb"] + r["ib_tc"], NA1=r["ib_na1"], ND=r["ib_nd"] + r["ib_nda"] + r["ib_ndb"] + r["ib_ndc"], BLP=r.get("ib_blpsink", 0.0),
               NC=r["ib_nc"], NA2=r["ib_na2"], G1=r["ib_g1"])
    out = {}
    for k, pre in PLACES_SS:
        p = ladb["places"][k]
        tot = {}
        for f in p["fingers"].values():
            for name, n in f.items():
                tot[name] = tot.get(name, 0) + n
        tot_all = {name: sum(f.get(name, 0) for kk, _ in PLACES_SS for f in ladb["places"][kk]["fingers"].values()) for name in tot}
        inj = {}
        for node, f in p["fingers"].items():
            for name, n in f.items():
                inj[node] = inj.get(node, 0.0) + cur.get(name, 0.0) * n / tot_all[name]
        for node in p["poly_contacts"]:
            if k.endswith("nl2a"):
                inj[node] = inj.get(node, 0.0) + r["ib_gp"]
        v = solve(p, ladb, ci, inj)
        for name in tot:
            if name in cur:
                lvl = -sum(v[node] * f[name] for node, f in p["fingers"].items() if name in f) / tot[name]
                out.setdefault(name.lower(), []).append((lvl, tot[name]))
        if k.endswith("nl2a"):
            (node, _), = p["poly_contacts"].items()
            out["r0"] = [(-v[node], 1)]
    return {n: (sum(a * w for a, w in x) / sum(w for _, w in x) * 1e3, r["vsn_" + n] * 1e3) for n, x in out.items()}


def summary():
    """the report's numbers from supply_r_bias.json (and round 7's supply_r.json for the cases without the bias
    block's networks), per side: dd (the AVDD wire alone, the first pass), ss (the AVSS vias alone), ds (both)"""
    res = [r for r in report() if r["ok"]]
    old = [r for r in json.load(open(os.path.join(HERE, "runs", "supply_r", "supply_r.json"))) if r["ok"]]
    ladb = json.load(open(LADB))
    out = {}

    def sel(rows, **kw):
        return [r for r in rows if all(r.get(k) == v for k, v in kw.items())]

    def rng(v):
        return [float(min(v)), float(max(v))]

    def lev(r):
        return {n: r["vsn_" + n] * 1e3 for n in VS if "vsn_" + n in r}
    key = lambda r: (r["case"], r["phase"], r["temp"], r["avdd"])  # noqa: E731
    akey = lambda r: (r["case"], r["phase"], r["trims"], r["avdd_board"])  # noqa: E731
    # the currents through the two loaded AVSS vias on the chip bench: the NT and NA1 diodes (bias_nl1); the ND diode, the BLP mirror (the AFE's
    # BLP diode current) and the reference resistor (bias_nl2a)
    nl1 = lambda r: r["ib_nt"] + r["ib_ta"] + r["ib_tb"] + r["ib_tc"] + r["ib_na1"]  # noqa: E731
    nl2a = lambda r: r["ib_nd"] + r["ib_nda"] + r["ib_ndb"] + r["ib_ndc"] + r["i_x432"] + r["ib_gp"]  # noqa: E731
    pairs = (("nominal", "none"), ("nominal_gbulk", "none"), ("high", "none"), ("high_gbulk", "none"), ("nominal", "nominal"), ("nominal_gbulk", "nominal"),
             ("high", "high"), ("high_gbulk", "high"))
    for side, sp in SIDE_PRE.items():
        so = {}
        # 1. the block alone (typical, 27 C): currents, source levels, the vias' currents, per state
        for st, pre in (("chip", "c"), ("bench", "b"), ("chipmax", "m")):
            b0 = sel(res, variant=pre + "none", job="ota1_A_typical_none")
            if not b0:
                continue
            base = b0[0]
            on = [n for n in NAMES if abs(base["ib_" + n]) > 1e-9]
            o = {"without": dict(current_ua={n: base["ib_" + n] * 1e6 for n in on}, via_a_ma=sum(base["ib_" + n] for n in VIA_A) * 1e3, ota1_iss_ma=base["iss"] * 1e3,
                                 blp_sink_ua=base.get("ib_blpsink", 0.0) * 1e6)}
            for v in ("zero", "zero_gbulk", "nominal", "nominal_gbulk", "high", "high_gbulk"):
                rr = sel(res, variant=pre + sp + v, job="ota1_A_typical_none")
                if not rr:
                    continue
                r = rr[0]
                o[v] = dict(ratio={n: r["ib_" + n] / base["ib_" + n] for n in on}, source_below_vdd_mv={n: r["vsb_" + n] * 1e3 for n in NAMES if "vsb_" + n in r},
                            source_above_vss_mv=lev(r), via_a_ma=sum(r["ib_" + n] for n in VIA_A) * 1e3, via_b_ma=(r["ib_iq"] + r["ib_itst"]) * 1e3, ota1_iss_ma=r["iss"] * 1e3,
                            ota1_iss_ratio=r["iss"] / base["iss"], blp_sink_ua=r.get("ib_blpsink", 0.0) * 1e6, s2_mv=r.get("b_s2", 0.0) * 1e3)
                if "s" in side and v in ("nominal", "high_gbulk", "nominal_gbulk", "high") and "vsn_r0" in r:
                    o[v]["avss_first_order_mv_hand_ngspice"] = avss_first_order(r, ladb, S.RMODEL[v.split("_")[0]][0])
            if len(o) > 1:
                so["mirror_typical_" + st] = o
        # 2. OTA1 over corners, temperatures and supplies: the bias block's networks alone and with OTA1's networks
        for st, pre in (("chip", "c"), ("chipmax", "m")):
            b = {key(r): r for r in sel(res, variant=pre + "none") if r["job"].startswith("ota1_") and not r["case"].startswith("mc")}
            o = {}
            for v, rr in pairs:
                rows = [r for r in sel(res, variant=pre + sp + v, r=rr) if r["job"].startswith("ota1_") and not r["case"].startswith("mc") and key(r) in b]
                if not rows:
                    continue
                q = lambda f: [f(r, b[key(r)]) for r in rows]  # noqa: E731
                lo = lambda k: min(rows, key=lambda r: r[k])  # noqa: E731
                typ = [r for r in rows if key(r) == ("typical", "A", 27.0, 3.3)]
                o[f"bias_{v}__ota1_{rr}"] = dict(
                    points=len(rows), gp_ratio=rng(q(lambda r, n: r["ib_gp"] / n["ib_gp"])), nt_ratio=rng(q(lambda r, n: r["ib_nt"] / n["ib_nt"])),
                    na1_ratio=rng(q(lambda r, n: r["ib_na1"] / n["ib_na1"])), na2_ratio=rng(q(lambda r, n: r["ib_na2"] / n["ib_na2"])),
                    iq_ratio=rng(q(lambda r, n: r["ib_iq"] / n["ib_iq"])), iss_ratio=rng(q(lambda r, n: r["iss"] / n["iss"])), iss_ma=rng([r["iss"] * 1e3 for r in rows]),
                    a0_change_db=rng(q(lambda r, n: r["A_dc_db"] - n["A_dc_db"])), a0_min=[lo("A_dc_db")["A_dc_db"], lo("A_dc_db")["job"]],
                    t_ugf_ratio=rng(q(lambda r, n: r["T_ugf_hz"] / n["T_ugf_hz"])), t_ugf_min_mhz=[lo("T_ugf_hz")["T_ugf_hz"] / 1e6, lo("T_ugf_hz")["job"]],
                    pm_deg=rng([r["PM_deg"] for r in rows]), gm_db=rng([r["GM_db"] for r in rows]), gm_ms_ratio=rng(q(lambda r, n: (r["gmp"] + r["gmn"]) / (n["gmp"] + n["gmn"]))),
                    noise_ratio=rng(q(lambda r, n: r["nin4k"] / n["nin4k"])), tail_v_min=float(min(r["tail"] - r.get("vs_tail", 0.0) for r in rows)),
                    r0_ground_mv=rng([r["vsn_r0"] * 1e3 for r in rows]) if "vsn_r0" in rows[0] else None,
                    na1_ground_mv=rng([r["vsn_na1"] * 1e3 for r in rows]) if "vsn_na1" in rows[0] else None,
                    typical=dict(iss_ma=typ[0]["iss"] * 1e3, iss_ratio=typ[0]["iss"] / b[key(typ[0])]["iss"], gm_ms=(typ[0]["gmp"] + typ[0]["gmn"]) / 2 * 1e3, a0_db=typ[0]["A_dc_db"],
                                 t_ugf_mhz=typ[0]["T_ugf_hz"] / 1e6, a_ugf_mhz=typ[0]["A_ugf_hz"] / 1e6, pm=typ[0]["PM_deg"], gm_db=typ[0]["GM_db"]) if typ else None,
                    by_case={c: dict(iss_ratio=rng([r["iss"] / b[key(r)]["iss"] for r in rows if r["case"] == c]), gp_ratio=rng([r["ib_gp"] / b[key(r)]["ib_gp"] for r in rows if r["case"] == c]))
                             for c in sorted({r["case"] for r in rows})})
            if o:
                so["ota1_corners_" + st] = o
        # 3. OTA1 Monte Carlo (50 dies, phase A)
        o = {}
        bm = {r["case"]: r for r in sel(res, variant="cnone") if r["job"].startswith("ota1_") and r["case"].startswith("mc")}
        for v, rr in (("none", "none"), ("nominal", "none"), ("nominal", "nominal"), ("high_gbulk", "none"), ("high_gbulk", "high")):
            rows = [r for r in sel(res, variant="c" + (sp if v != "none" else "") + v, r=rr) if r["job"].startswith("ota1_") and r["case"].startswith("mc") and r["case"] in bm]
            if rows:
                o[f"bias_{v}__ota1_{rr}"] = dict(dies=len(rows), iss_ma=[float(np.mean([r["iss"] for r in rows]) * 1e3), float(np.std([r["iss"] for r in rows], ddof=1) * 1e3)],
                                                  iss_ratio=rng([r["iss"] / bm[r["case"]]["iss"] for r in rows]), na1_ratio=rng([r["ib_na1"] / bm[r["case"]]["ib_na1"] for r in rows]),
                                                  gp_ratio=rng([r["ib_gp"] / bm[r["case"]]["ib_gp"] for r in rows]),
                                                  vos_uv_sigma=float(np.std([r["vos_v"] for r in rows], ddof=1) * 1e6), a0_db=rng([r["A_dc_db"] for r in rows]),
                                                  t_ugf_mhz=rng([r["T_ugf_hz"] / 1e6 for r in rows]), pm_deg=rng([r["PM_deg"] for r in rows]))
        if len(o) > 1:
            so["ota1_mc"] = o
        # 4. the AFE chip bench: the bias block's networks alone and with the booster trunks
        for st, pre in (("chip", "c"), ("chipmax", "m")):
            ab = {akey(r): r for r in sel(res, variant=pre + "none") if r["job"].startswith("afe_")}
            o = {}
            for v, rr in pairs:
                for grp, test in (("corners", lambda r: not r["case"].startswith("mc")), ("mc", lambda r: r["case"].startswith("mc"))):
                    rows = [r for r in sel(res, variant=pre + sp + v, r=rr) if r["job"].startswith("afe_") and test(r) and akey(r) in ab]
                    if not rows:
                        continue
                    q = lambda f: [f(r, ab[akey(r)]) for r in rows]  # noqa: E731
                    typ = [r for r in rows if akey(r) == ("typical", "A", r["trims"], 3.4)]
                    o[f"{grp}__bias_{v}__afe_{rr}"] = dict(
                        points=len(rows), noise_change_pct=rng(q(lambda r, n: (r["noise_total_nv"] / n["noise_total_nv"] - 1) * 100)), noise_nv=rng([r["noise_total_nv"] for r in rows]),
                        gain_change_pct=rng(q(lambda r, n: (r["gain"] / n["gain"] - 1) * 100)), idd_ratio=rng(q(lambda r, n: r["idd"] / n["idd"])),
                        margin_p_change_mv=rng(q(lambda r, n: (r["margin_p"] - n["margin_p"]) * 1e3)), margin_n_change_mv=rng(q(lambda r, n: (r["margin_n"] - n["margin_n"]) * 1e3)),
                        margin_p_mv=rng([r["margin_p"] * 1e3 for r in rows]), margin_n_mv=rng([r["margin_n"] * 1e3 for r in rows]),
                        bln_diode_ratio=rng(q(lambda r, n: r["i_x423"] / n["i_x423"])), blp_diode_ratio=rng(q(lambda r, n: r["i_x432"] / n["i_x432"])),
                        gp_ratio=rng(q(lambda r, n: r["ib_gp"] / n["ib_gp"])),
                        nt_ratio=rng(q(lambda r, n: (r["ib_nt"] + r["ib_ta"] + r["ib_tb"] + r["ib_tc"]) / (n["ib_nt"] + n["ib_ta"] + n["ib_tb"] + n["ib_tc"]))),
                        na1_ratio=rng(q(lambda r, n: r["ib_na1"] / n["ib_na1"])), iq_ratio=rng(q(lambda r, n: r["ib_iq"] / n["ib_iq"])),
                        vbn_change_mv=rng(q(lambda r, n: (r["vbn"] - n["vbn"]) * 1e3)) if "vbn" in rows[0] else None,
                        r0_ground_mv=rng([r["vsn_r0"] * 1e3 for r in rows]) if "vsn_r0" in rows[0] else None,
                        nt_ground_mv=rng([r["vsn_nt"] * 1e3 for r in rows]) if "vsn_nt" in rows[0] else None,
                        via_a_ma=rng([sum(r["ib_" + n] for n in VIA_A) * 1e3 for r in rows]), via_b_ma=rng([(r["ib_iq"] + r["ib_itst"]) * 1e3 for r in rows]),
                        via_nl1_ma=rng([nl1(r) * 1e3 for r in rows]), via_nl2a_ma=rng([nl2a(r) * 1e3 for r in rows]), vos_mv=rng([r["vos"] * 1e3 for r in rows]),
                        vos_change_mv=rng(q(lambda r, n: (r["vos"] - n["vos"]) * 1e3)), vos_mv_sigma=float(np.std([r["vos"] for r in rows], ddof=1) * 1e3) if grp == "mc" else None,
                        typical=dict(idd_ma=typ[0]["idd"] * 1e3, noise_nv=typ[0]["noise_total_nv"], gain=typ[0]["gain"], margin_p_mv=typ[0]["margin_p"] * 1e3, margin_n_mv=typ[0]["margin_n"] * 1e3,
                                     bln_ua=typ[0]["i_x423"] * 1e6, blp_ua=typ[0]["i_x432"] * 1e6, gp_ua=typ[0]["ib_gp"] * 1e6, levels_mv=lev(typ[0])) if typ else None,
                        by_case={c: dict(noise_change_pct=rng([(r["noise_total_nv"] / ab[akey(r)]["noise_total_nv"] - 1) * 100 for r in rows if r["case"] == c]),
                                         gp_ratio=rng([r["ib_gp"] / ab[akey(r)]["ib_gp"] for r in rows if r["case"] == c]),
                                         bln_ratio=rng([r["i_x423"] / ab[akey(r)]["i_x423"] for r in rows if r["case"] == c]),
                                         blp_ratio=rng([r["i_x432"] / ab[akey(r)]["i_x432"] for r in rows if r["case"] == c]))
                                 for c in sorted({r["case"] for r in rows})} if grp == "corners" else None)
            if o:
                typ0 = [r for k, r in ab.items() if k[:2] == ("typical", "A") and k[3] == 3.4]
                o["without"] = dict(points=len(ab), via_a_ma=rng([sum(r["ib_" + n] for n in VIA_A) * 1e3 for r in ab.values()]),
                                    via_b_ma=rng([(r["ib_iq"] + r["ib_itst"]) * 1e3 for r in ab.values()]), via_nl1_ma=rng([nl1(r) * 1e3 for r in ab.values()]),
                                    via_nl2a_ma=rng([nl2a(r) * 1e3 for r in ab.values()]),
                                    noise_nv={f"{k[0]}_{k[1]}_{k[3]:g}": r["noise_total_nv"] for k, r in ab.items() if not k[0].startswith("mc")},
                                    typical=dict(idd_ma=typ0[0]["idd"] * 1e3, noise_nv=typ0[0]["noise_total_nv"], gain=typ0[0]["gain"], margin_p_mv=typ0[0]["margin_p"] * 1e3,
                                                 margin_n_mv=typ0[0]["margin_n"] * 1e3, bln_ua=typ0[0]["i_x423"] * 1e6, blp_ua=typ0[0]["i_x432"] * 1e6, gp_ua=typ0[0]["ib_gp"] * 1e6) if typ0 else None)
                so["afe_" + st] = o
        out[side] = so
    # the cases of round 7 (OTA1's networks without the bias block's) from the same 60 points, for the comparison
    b7 = {key(r): r for r in old if r["job"].startswith("ota1_") and r["r"] == "none" and not r["case"].startswith("mc") and not r["swap"]}
    o = {}
    for rr, bulk in (("nominal", "local"), ("nominal", "global"), ("high", "local"), ("high", "global")):
        rows = [r for r in old if r["job"].startswith("ota1_") and r["r"] == rr and r["bulk"] == bulk and not r["case"].startswith("mc") and not r["swap"] and key(r) in b7]
        o[f"ota1_{rr}_{bulk}"] = dict(points=len(rows), iss_ratio=rng([r["iss"] / b7[key(r)]["iss"] for r in rows]), t_ugf_ratio=rng([r["T_ugf_hz"] / b7[key(r)]["T_ugf_hz"] for r in rows]),
                                      a0_change_db=rng([r["A_dc_db"] - b7[key(r)]["A_dc_db"] for r in rows]), iss_ma=rng([r["iss"] * 1e3 for r in rows]),
                                      t_ugf_min_mhz=float(min(r["T_ugf_hz"] for r in rows) / 1e6), a0_min_db=float(min(r["A_dc_db"] for r in rows)))
    out["ota1_corners_round7"] = o
    json.dump(out, open(os.path.join(OUT, "supply_r_bias_summary.json"), "w"), indent=1)

    def show(d, ind=0):
        for k, v in d.items():
            if isinstance(v, dict) and any(isinstance(x, dict) for x in v.values()):
                print(" " * ind + f"[{k}]")
                show(v, ind + 2)
            else:
                txt = json.dumps(v, default=float)
                txt = re.sub(r"(\d+\.\d{4})\d+", r"\1", txt)
                print(" " * ind + f"{k}: {txt}")
    show(out)
    return 0


def solve(p, ladb, ci, currents):
    """node voltages below IN for the currents {node: A} drawn from the nodes"""
    nodes = sorted({a for r in p["resistors"] for a in r[:2]})
    ix = {n: i for i, n in enumerate(nodes)}
    G = np.zeros((len(nodes), len(nodes)))
    for r in p["resistors"]:
        ohm = ladb["rvia_ohm"][ci] / r[3] if r[2] == "via" else ladb["rsq_ohm"][r[3]][ci] * r[4]
        a, b = ix[r[0]], ix[r[1]]
        G[a, a] += 1 / ohm
        G[b, b] += 1 / ohm
        G[a, b] -= 1 / ohm
        G[b, a] -= 1 / ohm
    cur = np.zeros(len(nodes))
    for n, i in currents.items():
        cur[ix[n]] -= i
    keep = [i for i, n in enumerate(nodes) if n != "IN"]
    v = np.zeros(len(nodes))
    v[keep] = np.linalg.solve(G[np.ix_(keep, keep)], cur[keep])
    return {n: float(v[ix[n]]) for n in nodes}


PAD_LOADS_MA = dict(AFE=21.53, ADC=4.7, BIAS=0.95)      # supply_check.LOADS (the record behind item B2), mA
PAD_SCALE_FF85 = 33.0 / 27.18                            # bond_n1.SCALE: the recorded ff, 85 C total over the typical total


def pad_cases():
    """The block currents' changes with the supply networks, for chip/audit_fgs/supply_share.py (item B2's pad currents).

    AFE: the record's AFE current times the ratio of the AFE's supply current on the chip bench (iafe, board AVDD
    3.40 V, phase A, 27 C: the only temperature of that bench) with the bias block's networks and the booster trunks
    to without. ADC: the change of OTA1's supply current on its bench (OTA AVDD 3.3 V, phase A; 27 C for typical,
    85 C for ff) with the bias block's and OTA1's networks. BIAS: the record's bias current times the ratio of the
    mirror's current (both AVDD vias) on the AFE chip bench. typical: scale 1; ff: the record scaled to its ff / 85 C
    total, the changes of the ff corner on top (the AFE's and the bias block's ratios are 27 C values).

    Besides the four complete combinations, for the high resistance two cases in which OTA1's own networks are not at
    the same end as the others (the AFE's current rises with the bias block's raised NMOS grounds, OTA1's falls with
    its own networks, so the pad current is largest where OTA1's own networks have the least resistance): OTA1's own
    networks at the nominal resistance (a run of its own: ota1 --bias-r high --r nominal), and without any resistance
    (the variant's rows without OTA1's networks: not a physical combination, the upper bound of this model)."""
    res = [r for r in report() if r["ok"]]

    def one(pred):
        q = [r for r in res if pred(r)]
        assert len(q) == 1, len(q)
        return q[0]

    def afe(v, r, c):
        return one(lambda x: x["job"].startswith("afe_") and x["variant"] == v and x["r"] == r and x["case"] == c and x["phase"] == "A" and x["trims"] == "map"
                   and x["afe_ibias"] == 3 and abs(x["avdd_board"] - 3.4) < 1e-9 and not x.get("swap"))

    def ota(v, r, c, t):
        return one(lambda x: x["job"].startswith("ota1_") and x["variant"] == v and x["r"] == r and x["case"] == c and x["phase"] == "A" and x["temp"] == t
                   and abs(x["avdd"] - 3.3) < 1e-9)

    mir = lambda x: sum(x["ib_" + n] for n in VIA_A) + x["ib_iq"] + x["ib_itst"]  # noqa: E731
    cases = {"typical, record": dict(note="the record's block currents", scale=1.0, delta_ma={}),
             "ff 85 C, record scaled": dict(note="the record's block currents scaled to the recorded ff / 85 C total", scale=PAD_SCALE_FF85, delta_ma={})}
    for c, t, sc, lab in (("typical", 27.0, 1.0, "typical"), ("ff", 85.0, PAD_SCALE_FF85, "ff 85 C")):
        a0, o0 = afe("cnone", "none", c), ota("cnone", "none", c, t)
        for v, r, name in (("cds_nominal", "nominal", "nominal resistance, bulks on the local taps"), ("cds_nominal_gbulk", "nominal", "nominal resistance, bulks at the pads' level"),
                           ("cds_high", "high", "high resistance, bulks on the local taps"), ("cds_high_gbulk", "high", "high resistance, bulks at the pads' level")):
            a1, o1 = afe(v, r, c), ota(v, r, c, t)
            d = dict(AFE=PAD_LOADS_MA["AFE"] * sc * (a1["iafe"] / a0["iafe"] - 1), ADC=(o1["idd"] - o0["idd"]) * 1e3, BIAS=PAD_LOADS_MA["BIAS"] * sc * (mir(a1) / mir(a0) - 1))
            cases[f"{lab}, {name}"] = dict(note=f"AFE x {a1['iafe'] / a0['iafe']:.4f}, OTA1 {o0['idd'] * 1e3:.3f} -> {o1['idd'] * 1e3:.3f} mA, bias mirror x {mir(a1) / mir(a0):.4f}",
                                            scale=sc, delta_ma={k: round(x, 5) for k, x in d.items()})
            if r == "high":
                for ro, what in (("nominal", "OTA1's own networks at the nominal resistance"), ("none", "OTA1's own networks without resistance (upper bound, not a physical combination)")):
                    q = [x for x in res if x["job"].startswith("ota1_") and x["variant"] == v and x["r"] == ro and x["case"] == c and x["phase"] == "A" and x["temp"] == t and abs(x["avdd"] - 3.3) < 1e-9]
                    if not q:
                        print("   no run yet:", v, ro, c, t)
                        continue
                    assert len(q) == 1
                    cases[f"{lab}, {name}, {what}"] = dict(note=f"AFE x {a1['iafe'] / a0['iafe']:.4f}, OTA1 {o0['idd'] * 1e3:.3f} -> {q[0]['idd'] * 1e3:.3f} mA, bias mirror x {mir(a1) / mir(a0):.4f}", scale=sc,
                                                           delta_ma={k: (round((q[0]["idd"] - o0["idd"]) * 1e3, 5) if k == "ADC" else round(x, 5)) for k, x in d.items()})
    f = os.path.join(OUT, "pad_cases.json")
    json.dump(cases, open(f, "w"), indent=1)
    for k, v in cases.items():
        print(f"{k}: scale {v['scale']:.4f}, changes (mA) {v['delta_ma']}  [{v['note']}]")
    print("wrote", f)
    return 0


def afe_temp_of(r):
    """the chip bench's temperature of a result row; rows from before --afe-temp have none and ran at 27 C. 0 C is a
    temperature, not "none" (`r.get("afe_temp") or 27.0` filed the 0 C runs as 27 C; the self-test holds this)."""
    return 27.0 if r.get("afe_temp") is None else float(r["afe_temp"])


def bench_blocks(afe_row, ota_row, afe0, ota0):
    """The three blocks' supply currents (mA) from the benches, for chip/audit_fgs/supply_share.py's shares.

    AFE: the AFE's supply current on the chip bench (iafe). BIAS: the record's bias current (0.95 mA at typical, 27 C)
    times the ratio of the mirror's output currents (the strips of both AVDD vias) to typical, 27 C, without networks.
    ADC: OTA1's supply current on its bench plus the rest of the record's ADC current (4.70 mA less OTA1's 3.358 mA at
    typical, 27 C) times the ratio of the reference current (GP) to typical, 27 C."""
    mir = lambda x: sum(x["ib_" + n] for n in VIA_A) + x["ib_iq"] + x["ib_itst"]  # noqa: E731
    rest = PAD_LOADS_MA["ADC"] - ota0["idd"] * 1e3
    return dict(AFE=afe_row["iafe"] * 1e3, ADC=ota_row["idd"] * 1e3 + rest * afe_row["ib_gp"] / afe0["ib_gp"], BIAS=PAD_LOADS_MA["BIAS"] * mir(afe_row) / mir(afe0))


def pad_cases_bench(folders, start_json=None):
    """The block currents per corner, temperature and network straight from the benches (12/12, round 9), as cases for
    chip/audit_fgs/supply_share.py (scale 1 and the difference to the record's block currents).

    pad_cases (round 8) scaled the record's typical block currents (27.18 mA) as a whole by 33 / 27.18 and called the
    result "ff, 85 C". The 33 mA is the floorplan document's "about 11 mA per pad at 85 C or at ff": either one, not
    both. The chip bench at 85 C (afe --afe-temp 85, round 9) and the OTA1 bench give the blocks' currents for each
    corner and temperature directly, at the documented trims of the corner (supply_r.TRIM_MAP: ff and sf 8 units of
    BLN). folders: runs/<name>/supply_r_bias.json files to read (the rows are merged). With start_json (supply_r_start's
    report) the chip in its reset state (AFE_IBIAS 3, 4 / 2 units at every corner) is added from the power-on bench:
    its AVDD current holds the ADC as a fixed 4.7 mA, which is replaced by the corner's ADC current as above; the bias
    block's part is the record times the reference current's ratio. Writes pad_cases_bench.json into --out's folder."""
    rows = {}
    for f in folders:
        for r in json.load(open(os.path.join(HERE, "runs", f, "supply_r_bias.json"))):
            if r["ok"] and r.get("bias_state", "chip") == "chip" and r["case"] in S.TRIM_MAP and not r.get("swap") and r.get("bias_sides") in ("ds", "none") and r["r"] == r["bias_r"]:
                if r["job"].startswith("afe_") and r["trims"] == "map" and r["afe_ibias"] == 3 and r["phase"] == "A" and abs(r["avdd_board"] - 3.4) < 1e-9:
                    rows[("afe", r["case"], afe_temp_of(r), r["variant"])] = r
                if r["job"].startswith("ota1_") and r["phase"] == "A" and abs(r["avdd"] - 3.3) < 1e-9:
                    rows[("ota1", r["case"], r["temp"], r["variant"])] = r
    a0, o0 = rows[("afe", "typical", 27.0, "cnone")], rows[("ota1", "typical", 27.0, "cnone")]
    cases, missing = {}, []
    for temp in (-40.0, 0.0, 27.0, 85.0):
        for c in ("typical", "ss", "ff", "fs", "sf"):
            for v, name in (("cnone", "no networks"), ("cds_nominal", "nominal"), ("cds_high_gbulk", "high"), ("cds_hot_gbulk", "hot")):
                a, o = rows.get(("afe", c, temp, v)), rows.get(("ota1", c, temp, v))
                if a is None or o is None:
                    if v != "cds_hot_gbulk" or temp == 85.0:
                        missing.append((c, temp, v, "afe" if a is None else "ota1"))
                    continue
                blk = bench_blocks(a, o, a0, o0)
                cases[f"bench, {c}, {temp:g} C, trims {a['bln_units']}/{a['blp_units']}, {name}"] = dict(
                    note=f"chip bench (documented trims, board AVDD 3.40 V) and OTA1 bench: AFE {blk['AFE']:.3f}, ADC {blk['ADC']:.3f} (OTA1 {o['idd'] * 1e3:.3f}), bias {blk['BIAS']:.3f} mA; reference {a['ib_gp'] * 1e6:.2f} uA",
                    scale=1.0, delta_ma={k: round(blk[k] - PAD_LOADS_MA[k], 5) for k in blk}, corner=c, temp=temp, network=name, trims=[a["bln_units"], a["blp_units"]], source="bench")
    if start_json:
        st = [r for r in json.load(open(start_json)) if r["done"] and r["variant"] == "none" and abs(r["tramp"] - 1e-3) < 1e-12]
        gp0 = next(r for r in st if r["corner"] == "typical" and r["vdd"] == 3.3 and r["temp"] == 27.0)["i_gp_ua"]
        for r in sorted(st, key=lambda r: (r["temp"], r["corner"], r["vdd"])):
            o = rows.get(("ota1", r["corner"], r["temp"], "cnone"))
            if o is None:
                missing.append((r["corner"], r["temp"], "cnone", "ota1 (reset state)"))
                continue
            k = r["i_gp_ua"] / gp0
            bias = PAD_LOADS_MA["BIAS"] * k
            adc = o["idd"] * 1e3 + (PAD_LOADS_MA["ADC"] - o0["idd"] * 1e3) * k
            blk = dict(AFE=r["iavdd_ma"] - 4.7 - bias, ADC=adc, BIAS=bias)
            cases[f"reset state, {r['corner']}, {r['temp']:g} C, regulators {r['vdd']:g} V"] = dict(
                note=f"power-on bench (AFE_IBIAS 3, trims 4/2): AVDD current {r['iavdd_ma']:.3f} mA with the ADC as 4.7 mA; ADC here {adc:.3f} (OTA1 bench {o['idd'] * 1e3:.3f}), bias {bias:.3f} mA; reference {r['i_gp_ua']:.2f} uA",
                scale=1.0, delta_ma={k_: round(blk[k_] - PAD_LOADS_MA[k_], 5) for k_ in blk}, corner=r["corner"], temp=r["temp"], network="no networks", trims=[4, 2], vdd=r["vdd"], source="power-on")
    f = os.path.join(OUT, "pad_cases_bench.json")
    json.dump(cases, open(f, "w"), indent=1)
    for k, v in cases.items():
        print(f"{k}: changes (mA) {v['delta_ma']}  [{v['note']}]")
    for m in missing:
        print("   no run:", m)
    print("wrote", f, len(cases), "cases")
    return 0


def selftest():
    lad = dict(rvia_ohm=[4.5, 15.0], rsq_ohm={"m3": [0.09, 0.104]}, places={
        "AVDD bias via A": dict(title="A", problems=[], nodes_without_resistor=[], tap_contacts={}, small_devices={},
                                resistors=[["IN", "w1", "via", 1], ["w1", "w2", "wire", "m3", 100.0], ["w1", "s1", "via", 2], ["w2", "s2", "via", 1]],
                                drains={"GP": 2, "NA1": 4}, fingers={"s1": {"GP": 2, "NA1": 1}, "s2": {"NA1": 3}}),
        "AVDD bias via B": dict(title="B", problems=[], nodes_without_resistor=[], tap_contacts={}, drains={"IQ": 2}, fingers={"t1": {"IQ": 2}},
                                small_devices={"W1/L6.2": {"t2": 2}, "W1/L50": {"t2": 1}},
                                resistors=[["IN", "t1", "via", 1], ["t1", "t2", "via", 1]])})
    net = """.subckt eeg_bias A B VDD VSS
X1 GP GP VDD VDD pfet_03v3 ad=1p w=10u l=4u M=2 par=2
X2 VDD GP NA1 VDD pfet_03v3 ad=1p w=10u l=4u M=4 par=4
X3 IQ GP VDD VDD pfet_03v3 ad=1p w=10u l=4u M=2 par=2
X4 ND2 GP VDD VDD pfet_03v3 w=1u l=6.2u
X5 VDD GP IDN VDD pfet_03v3 w=1u l=6.2u
X6 SBM VSS VDD VDD pfet_03v3 w=1u l=50u
X7 Q BN1 VDD VDD pfet_03v3 w=2u l=0.28u
X8 NA1 NA1 VSS VSS nfet_03v3 w=10u l=1u M=6 par=6
.ends eeg_bias
"""
    new, seen = rewrite_bias(net, lad, "nominal", "local", "dd")
    lines = new.splitlines()
    want = ["X1_0 IBP_GP GP LBA_s1 LBA_s1 pfet_03v3 ad=1p w=10u l=4u M=2 par=2",
            "X2_0 LBA_s1 GP IBP_NA1 LBA_s1 pfet_03v3 ad=1p w=10u l=4u M=1 par=1",
            "X2_1 LBA_s2 GP IBP_NA1 LBA_s2 pfet_03v3 ad=1p w=10u l=4u M=3 par=3",
            "X3_0 IBP_IQ GP LBB_t1 LBB_t1 pfet_03v3 ad=1p w=10u l=4u M=2 par=2",
            "X4 ND2 GP LBB_t2 LBB_t2 pfet_03v3 w=1u l=6.2u", "X5 LBB_t2 GP IDN LBB_t2 pfet_03v3 w=1u l=6.2u", "X6 SBM VSS LBB_t2 LBB_t2 pfet_03v3 w=1u l=50u",
            "X7 Q BN1 VDD VDD pfet_03v3 w=2u l=0.28u", "X8 NA1 NA1 VSS VSS nfet_03v3 w=10u l=1u M=6 par=6",
            "RLBA_0 VDD LBA_w1 4.5", "RLBA_1 LBA_w1 LBA_w2 9", "RLBA_2 LBA_w1 LBA_s1 2.25", "RLBA_3 LBA_w2 LBA_s2 4.5", "RLBB_0 VDD LBB_t1 4.5", "RLBB_1 LBB_t1 LBB_t2 4.5",
            "VIB_GP IBP_GP GP 0", "VIB_IQ IBP_IQ IQ 0", "VIB_NA1 IBP_NA1 NA1 0"]
    ok = all(w in lines for w in want) and len(lines) == len(net.splitlines()) + 1 + 6 + 3
    for w in want:
        if w not in lines:
            print("missing:", w)
    gb, _ = rewrite_bias(net, lad, "high", "global", "dd")
    ok_g = "X2_1 LBA_s2 GP IBP_NA1 VDD pfet_03v3 ad=1p w=10u l=4u M=3 par=3" in gb and "RLBA_1 LBA_w1 LBA_w2 10.4" in gb and "X6 SBM VSS LBB_t2 VDD pfet_03v3 w=1u l=50u" in gb
    none, _ = rewrite_bias(net, lad, "none", "local", "dd")
    ok_n = "X2 VDD GP IBP_NA1 VDD pfet_03v3 ad=1p w=10u l=4u M=4 par=4" in none and "LBA_" not in none and none.count("VIB_") == 3
    bad = net.replace("M=4 par=4", "M=5 par=5")
    try:
        rewrite_bias(bad, lad, "nominal", "local", "dd")
        refused = False
    except AssertionError:
        refused = True
    try:
        rewrite_bias(net.replace("X3 IQ GP VDD VDD pfet_03v3 ad=1p w=10u l=4u M=2 par=2\n", ""), lad, "nominal", "local", "dd")
        refused2 = False
    except AssertionError:
        refused2 = True
    # the network by hand: 1 uA per finger. s1 carries 3 uA, s2 3 uA: w1 = -(6 uA x 4.5) = -27 uV, s1 = w1 - 3 uA x 2.25 = -33.75 uV,
    # w2 = w1 - 3 uA x 9 = -54 uV, s2 = w2 - 3 uA x 4.5 = -67.5 uV
    v = solve(lad["places"]["AVDD bias via A"], lad, 0, {"s1": 3e-6, "s2": 3e-6})
    ok_s = all(abs(v[k] - x) < 1e-12 for k, x in (("w1", -27e-6), ("s1", -33.75e-6), ("w2", -54e-6), ("s2", -67.5e-6)))
    pr = bias_prints(lad, "nominal", "xb", "avdd", "0", "dd")
    ok_p = "let s_ib_na1 = i(v.xb.vib_na1)" in pr and "0.25 * v(xb.lba_s1) + 0.75 * v(xb.lba_s2)" in pr
    cs = chip_state("a\n" + CODES + "b\n", "ff")           # ff: BLN 8 units, BLP 2 units
    ok_c = cs == ("a\nVCIB1 IB1 0 3.3\nVCIB0 IB0 0 3.3\nVCBP1 BP1 0 3.3\nVCBP0 BP0 0 3.3\nVCBN1 BN1 0 0\nVCBN0 BN0 0 0\nVBLNL BLN 0 1.17\nVBLPL BLP 0 1.84\n" + IQ_LOAD + "b\n")
    print(f"pieces, nodes, multipliers, resistors, probes: {'ok' if ok else 'FAILED'} | global bulk and high values: {'ok' if ok_g else 'FAILED'} | none (probes only): "
          f"{'ok' if ok_n else 'FAILED'} | other finger count: {'refused' if refused else 'NOT refused'} | an output missing: {'refused' if refused2 else 'NOT refused'} | "
          f"solved network: {'ok' if ok_s else 'FAILED'} | prints: {'ok' if ok_p else 'FAILED'} | chip state: {'ok' if ok_c else 'FAILED'}")
    # the AVSS side: every NMOS of NSIZE on its nodes (the mirror diode G1 over two vias), the two resistor ends, the
    # resistors to VSS; a netlist without one of the devices, or with another resistor end on VSS, must be refused
    def pl(fingers, res, poly=None):
        return dict(title="s", problems=[], nodes_without_resistor=[], poly_nodes_without_resistor=[], fingers=fingers, poly_contacts=poly or {}, resistors=res)
    lad2 = dict(lad, places=dict(lad["places"]) | {
        "AVSS bias via nl1": pl({"a1": {"SB": 1, "NT": 2}, "a2": {"NT": 1, "NA1": 2}}, [["IN", "a1", "via", 1], ["a1", "a2", "wire", "m3", 50.0]]),
        "AVSS bias via nl2a": pl({"b1": {"ND": 1, "BLP": 1, "GP": 1, "ND2": 1, "IDP": 1}}, [["IN", "bw", "via", 1], ["bw", "b1", "via", 1], ["bw", "br", "via", 2]], {"br": 4}),
        "AVSS bias via nl2b": pl({"c1": {"NC": 1, "NA2": 1}}, [["IN", "c1", "via", 1]]),
        "AVSS bias via mn1_0": pl({"d1": {"G1": 2}}, [["IN", "d1", "via", 1]]), "AVSS bias via mn1_1": pl({"e1": {"G1": 1}, "e2": {"G1": 1}}, [["IN", "e1", "via", 1], ["e1", "e2", "via", 1]]),
        "AVSS bias via rdiv": pl({}, [["IN", "f1", "via", 1]], {"f1": 2})})
    net2 = net.replace("X8 NA1 NA1 VSS VSS nfet_03v3 w=10u l=1u M=6 par=6\n", """X8 NA1 NA1 VSS VSS nfet_03v3 w=10u l=1u M=2 par=2
X9 VSS NT NT VSS nfet_03v3 w=10u l=1u M=3 par=3
X10 VSS G1 SB VSS nfet_03v3 w=10u l=1u
X11 ND ND VSS VSS nfet_03v3 w=10u l=2u
X12 VSS ND BLP VSS nfet_03v3 w=10u l=2u
X13 VSS SB GP VSS nfet_03v3 w=2u l=1u
X14 IDP ND2 VSS VSS nfet_03v3 w=1u l=20u
X15 VSS ND2 ND2 VSS nfet_03v3 w=1u l=20u
X16 VSS NC NC VSS nfet_03v3 w=10u l=2u
X17 VSS NA2 NA2 VSS nfet_03v3 w=10u l=2u
X18 VSS G1 G1 VSS nfet_03v3 w=10u l=4u M=4 par=4
X19 S2 G1 GP VSS nfet_03v3 w=10u l=4u M=16 par=16
X20 S2 VSS VSS ppolyf_u_1k r_width=2u r_length=3.3u
X21 RM2 VSS VSS ppolyf_u_1k r_width=1u r_length=74.53u
X22 NT VBN VSS ppolyf_u_1k r_width=2u r_length=1.8u
X23 Y A VSS VSS nfet_03v3 w=1u l=0.28u
""")
    both, _ = rewrite_bias(net2, lad2, "nominal", "local", "ds")
    bl_ = both.splitlines()
    want2 = ["X8_0 NA1 NA1 LSA_a2 LSA_a2 nfet_03v3 w=10u l=1u M=2 par=2", "X9_0 LSA_a1 NT NT LSA_a1 nfet_03v3 w=10u l=1u M=2 par=2", "X9_1 LSA_a2 NT NT LSA_a2 nfet_03v3 w=10u l=1u M=1 par=1",
             "X10_0 LSA_a1 G1 SB LSA_a1 nfet_03v3 w=10u l=1u M=1", "X11_0 ND ND LSB_b1 LSB_b1 nfet_03v3 w=10u l=2u M=1", "X12_0 LSB_b1 ND BLP LSB_b1 nfet_03v3 w=10u l=2u M=1",
             "X13_0 LSB_b1 SB GP LSB_b1 nfet_03v3 w=2u l=1u M=1", "X14_0 IDP ND2 LSB_b1 LSB_b1 nfet_03v3 w=1u l=20u M=1", "X16_0 LSC_c1 NC NC LSC_c1 nfet_03v3 w=10u l=2u M=1",
             "X18_0 LSD_d1 G1 G1 LSD_d1 nfet_03v3 w=10u l=4u M=2 par=2", "X18_1 LSE_e1 G1 G1 LSE_e1 nfet_03v3 w=10u l=4u M=1 par=1", "X18_2 LSE_e2 G1 G1 LSE_e2 nfet_03v3 w=10u l=4u M=1 par=1",
             "X19 S2 G1 GP VSS nfet_03v3 w=10u l=4u M=16 par=16", "X20 S2 LSB_br VSS ppolyf_u_1k r_width=2u r_length=3.3u", "X21 RM2 LSF_f1 VSS ppolyf_u_1k r_width=1u r_length=74.53u",
             "X22 NT VBN VSS ppolyf_u_1k r_width=2u r_length=1.8u", "X23 Y A VSS VSS nfet_03v3 w=1u l=0.28u", "RLSA_0 VSS LSA_a1 4.5", "RLSA_1 LSA_a1 LSA_a2 4.5", "RLSB_2 LSB_bw LSB_br 2.25",
             "RLSF_0 VSS LSF_f1 4.5", "X2_1 LBA_s2 GP IBP_NA1 LBA_s2 pfet_03v3 ad=1p w=10u l=4u M=3 par=3"]
    ok_ss = all(w in bl_ for w in want2)
    for w in want2:
        if w not in bl_:
            print("missing:", w)
    only_s, _ = rewrite_bias(net2, lad2, "high", "global", "ss")
    ok_ss &= ("X2 VDD GP IBP_NA1 VDD pfet_03v3 ad=1p w=10u l=4u M=4 par=4" in only_s and "LBA_" not in only_s and "X9_0 LSA_a1 NT NT VSS nfet_03v3 w=10u l=1u M=2 par=2" in only_s
              and "RLSA_0 VSS LSA_a1 15" in only_s and "RLSA_1 LSA_a1 LSA_a2 5.2" in only_s)
    only_d, _ = rewrite_bias(net2, lad2, "nominal", "local", "dd")
    ok_ss &= "LSA_" not in only_d and "X20 S2 VSS VSS ppolyf_u_1k r_width=2u r_length=3.3u" in only_d and "X2_1 LBA_s2 GP IBP_NA1 LBA_s2 pfet_03v3 ad=1p w=10u l=4u M=3 par=3" in only_d
    ref = []
    for badnet in (net2.replace("X16 VSS NC NC VSS nfet_03v3 w=10u l=2u\n", ""), net2.replace("M=3 par=3\nX10", "M=4 par=4\nX10"),
                   net2 + "", net2.replace("X22 NT VBN VSS", "X22 NT VSS VSS")):
        try:
            rewrite_bias(badnet, lad2, "nominal", "local", "ds")
            ref.append(False)
        except AssertionError:
            ref.append(True)
    ok_ref = ref == [True, True, False, True]
    pr2 = bias_prints(lad2, "nominal", "xb", "avdd_bias", "avss_bias", "ds")
    ok_p2 = ("0.666666667 * v(xb.lsa_a1) + 0.333333333 * v(xb.lsa_a2)" in pr2 and "let s_vsn_nt = s_vsn_nt - v(avss_bias)" in pr2 and "let s_vsn_r0 = v(xb.lsb_br) - v(avss_bias)" in pr2
             and "let s_vsn_g1 = 0" in pr2 and "0.5 * v(xb.lsd_d1) + 0.25 * v(xb.lse_e1) + 0.25 * v(xb.lse_e2)" in pr2 and "s_vsn_" not in bias_prints(lad2, "nominal", "xb", "avdd", "0", "dd"))
    print(f"AVSS side: pieces, nodes, resistor ends: {'ok' if ok_ss else 'FAILED'} | a device missing, another finger count, another resistor end on VSS: "
          f"{'refused' if ok_ref else f'NOT as expected {ref}'} | prints: {'ok' if ok_p2 else 'FAILED'}")
    good = ok and ok_g and ok_n and refused and refused2 and ok_s and ok_p and ok_c and ok_ss and ok_ref and ok_p2
    global STATE, SIDES
    keep, okv = (STATE, SIDES), True
    for STATE in ("chip", "bench", "chipmax"):
        for SIDES in ("dd", "ss", "ds"):
            for brm in ("none", "zero", "nominal", "high"):
                for bulk in ("local", "global"):
                    t = parse_variant(variant(brm, bulk))
                    okv &= t == dict(bias_r=brm, bias_bulk=bulk if brm != "none" else "local", variant=variant(brm, bulk), bias_state=STATE,
                                     bias_sides=SIDES if brm != "none" else "none")
    STATE, SIDES = keep
    okv &= all(parse_variant(x) is None for x in ("nets", "cds_none", "cnone_gbulk", "xnominal", "cds_nominalx", "loop_nominal"))
    print("variant names read back:", "ok" if okv else "FAILED")
    good = good and okv
    # padbench: the reference case gives the record's ADC and bias currents back; a block's current follows its
    # bench's row; a run at 0 C keeps its temperature
    mk = lambda k, gp=30e-6: dict({"ib_" + n: k * 1e-5 for n in VIA_A}, ib_iq=k * 3e-5, ib_itst=0.0, ib_gp=gp * k, iafe=k * 0.021)  # noqa: E731
    a0, o0 = mk(1.0), dict(idd=3.358e-3)
    b0 = bench_blocks(a0, o0, a0, o0)
    b1 = bench_blocks(mk(1.5), dict(idd=5.0e-3), a0, o0)
    okp = abs(b0["ADC"] - PAD_LOADS_MA["ADC"]) < 1e-9 and abs(b0["BIAS"] - PAD_LOADS_MA["BIAS"]) < 1e-9 and abs(b0["AFE"] - 21.0) < 1e-9
    okp &= abs(b1["AFE"] - 31.5) < 1e-9 and abs(b1["BIAS"] - 1.5 * PAD_LOADS_MA["BIAS"]) < 1e-9 and abs(b1["ADC"] - (5.0 + 1.5 * (PAD_LOADS_MA["ADC"] - 3.358))) < 1e-9
    okp &= afe_temp_of(dict(afe_temp=0.0)) == 0.0 and afe_temp_of(dict()) == 27.0 and afe_temp_of(dict(afe_temp=None)) == 27.0 and afe_temp_of(dict(afe_temp=-40)) == -40.0
    print("padbench: reference case, scaling and the 0 C key:", "ok" if okp else "FAILED")
    good = good and okp
    print("SELFTEST", "ok" if good else "FAILED")
    return 0 if good else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ota1", "afe", "static", "loop", "report", "summary", "padcases", "padbench", "selftest"])
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--bias-r", nargs="+", default=["none", "zero", "nominal", "high"], choices=["none", "zero", "nominal", "high", "hot"])
    ap.add_argument("--cases", nargs="+", default=["typical"])
    ap.add_argument("--r", nargs="+", default=["none"], choices=["none", "zero", "nominal", "high", "hot"])
    ap.add_argument("--phase", nargs="+", default=["A", "B"])
    ap.add_argument("--temp", nargs="+", type=float, default=[27.0])
    ap.add_argument("--avdd", nargs="+", type=float, default=[3.3])
    ap.add_argument("--bulk", nargs="+", default=["local"], choices=["local", "global"])
    ap.add_argument("--from", dest="frm", nargs="+", default=["supply_r_bias"], help="padbench: runs folders whose supply_r_bias.json are read")
    ap.add_argument("--start-json", default=None, help="padbench: supply_r_start.json (the power-on bench, for the reset state)")
    ap.add_argument("--trims", nargs="+", default=["map"], choices=list(S.TRIMS))
    ap.add_argument("--afe-avdd", nargs="+", type=float, default=[3.40])
    ap.add_argument("--state", default="chip", choices=["chip", "bench", "chipmax"])
    ap.add_argument("--sides", default="ds", choices=["dd", "ss", "ds"], help="the bias block's networks: AVDD side only, AVSS side only, both (default)")
    ap.add_argument("--swap", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", help="folder under runs/ instead of supply_r_bias (12/12: that one is archived; later rounds write elsewhere)")
    ap.add_argument("--afe-temp", type=float, default=27.0, help="afe: the bench's temperature (corner cases only; needs --out, one temperature per folder)")
    a = ap.parse_args()
    global STATE, SIDES, OUT, AFE_TEMP
    STATE, SIDES = a.state, a.sides
    if a.out:
        assert re.fullmatch(r"[A-Za-z0-9_.-]+", a.out), a.out
        OUT = os.path.join(HERE, "runs", a.out)
    AFE_TEMP = a.afe_temp
    assert AFE_TEMP == 27.0 or (a.out and a.cmd == "afe" and not any(c.startswith("mc") for c in a.cases)), "--afe-temp: afe with --out, corner cases"
    if a.cmd == "afe":
        assert STATE != "bench", "the AFE chip bench has the bias block in the chip's state"
        assert (a.trims == ["max"]) == (STATE == "chipmax"), "afe: --state chipmax goes with --trims max"
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "report":
        report()
        return 0
    if a.cmd == "padbench":
        return pad_cases_bench(a.frm, a.start_json)
    if a.cmd == "padcases":
        return pad_cases()
    if a.cmd == "summary":
        return summary()
    if a.cmd == "loop":
        assert a.build != a.analyze
        return run_loop(a)
    os.makedirs(OUT, exist_ok=True)
    rc = 0
    for brm in a.bias_r:
        for bulk in (a.bulk if brm != "none" else ["local"]):
            b = argparse.Namespace(**vars(a))
            b.bulk = [bulk]
            print(f"== bias wire {brm}, bulk {bulk} ({variant(brm, bulk)})", flush=True)
            if a.cmd == "ota1":
                patch_block(brm, bulk)
                S.run_ota1(b)
            elif a.cmd == "static":
                patch_block(brm, bulk)
                rc |= S.run_static(b) or 0
            else:
                patch_afe(brm, bulk)
                S.run_afe(b)
            tag_results(brm, bulk)
            show_bias(brm, bulk, "ota1" if a.cmd == "ota1" else "afe" if a.cmd == "afe" else "static")
    report()
    return rc


if __name__ == "__main__":
    sys.exit(main())
