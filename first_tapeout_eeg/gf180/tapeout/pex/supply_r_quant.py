#!/usr/bin/env python3
"""The quantizer's thresholds with resistance in its DVDD and with the bias block's supply wire (FGS audit item B6,
12/12, round 8).

Two things reach the quantizer from item B6:
  - the DVDD of its 31 comparators comes through one Via3, then one Via3 per half and one per comparator column
    (cut_bridges.py; a tree). The network itself is not extracted here. The bench puts one resistor between DVDD and the
    whole DVDD pin of the extracted quantizer: 15 ohm (the first via at the high value), 45 ohm (three vias in series at
    the high value, as if every comparator's current went through one half and one column: more than the tree's vias
    can give; the wires between them are not counted) and 200 ohm (far above, to show where the bench starts to respond);
  - its bias current IQ comes from the bias block's mirror, whose supply networks (supply_ladder_bias.py; both rails,
    supply_r_bias.py --sides ds) change IQ by a few to about 15 %.
The bench is adc_block_mc.py's static threshold bench as it is (eeg_quantizer and eeg_bias extracted, a ramp of
+-60 mV, 600 strobes at 0.2 mV, frame 8 MCLK, typical or a corner, 27 C): each comparator's threshold, the strobes with
a thermometer bubble, the supply currents; added here: the lowest level of the quantizer's DVDD and the peak of its
current.

--bias  bench      eeg_bias as the bench has it (reset codes): with --rq 0 the deck is the bench's own and must
                   reproduce its record (runs/adc_mc_r11/quant/static_f8_s200u_<corner>)
        none       eeg_bias in the chip's state (AFE_IBIAS 3, the corner's booster trims, BLN and BLP loaded), no networks
        nominal    the same with the block's supply networks on both rails, nominal resistance, local bulks
        high       the same, high resistance, global bulks

dc: the bias block's outputs to the quantizer and to DAC2 at DC (the same decks, an operating point only): IQ and
the DAC2 references IDN (a PMOS source, held at 0.8 V) and IDP (an NMOS sink, held at 2.4 V; --hold for other levels),
per corner and temperature, without and with the block's networks. --open leaves BLN and BLP open, as the loop deck
(adc_loop_mc.py) has them.

Usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_quant.py run [--cases typical] [--rq 0 15 45 200]
           [--bias bench] [--jobs 2]
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_quant.py dc [--cases typical ff ss fs sf] [--temps 27 85]
           (runs/supply_r_quant/dac2_dc.json)
       gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_quant.py report   (runs/supply_r_quant/supply_r_quant.json)
"""
import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import supply_r as S  # noqa: E402
import supply_r_bias as SB  # noqa: E402

OUT = os.path.join(HERE, "runs", "supply_r_quant")
WIRE = {"nominal": ("nominal", "local"), "high": ("high", "global")}


def record(corner):
    M = S.bench()
    f = os.path.join(M.RUNS, "quant", f"static_f8_s200u_{corner}", "res.json")
    return json.load(open(f)) if os.path.exists(f) else None


TMAX = None        # --tmax: another largest time step than the bench's 2n (a rerun after a numerical stop)


def folder(corner, rq, bias):
    return os.path.join(OUT, f"quant_{corner}_{bias}_rq{rq:g}" + (f"_tmax{TMAX}" if TMAX else ""))


def job(corner, rq, bias, force=False):
    """one bench run, unless its result exists or another driver is running it (the folder's RUNNING file)"""
    d = folder(corner, rq, bias)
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
            return dict(job=os.path.basename(d), case=corner, rq=rq, bias=bias, ok=True, skipped="another driver is running it")
        os.remove(lock)          # the driver that wrote it is gone
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        return _job(corner, rq, bias, True)
    finally:
        os.remove(lock)


def _job(corner, rq, bias, force=False):
    M = S.bench()
    case = ("corner", corner)
    d = folder(corner, rq, bias)
    rj = os.path.join(d, "res.json")
    if not force and os.path.exists(rj):
        return json.load(open(rj))
    q = M.quant_cfg(case)
    assert q["nm"] == 8 and abs(q["step"] - 0.2e-3) < 1e-12, q
    deck = M.quant_deck(case, q["nm"], q["v0"], q["v1"], q["step"])
    if bias != "bench":
        bln, blp = S.TRIM_MAP[corner]
        (p1, p0), (n1, n0) = S.UNITS[bln], S.UNITS[blp]
        assert deck.count(SB.CODES) == 1
        deck = deck.replace(SB.CODES, f"VCIB1 IB1 0 3.3\nVCIB0 IB0 0 3.3\nVCBP1 BP1 0 {p1}\nVCBP0 BP0 0 {p0}\nVCBN1 BN1 0 {n1}\nVCBN0 BN0 0 {n0}\nVBLNL BLN 0 {SB.BLN_V}\nVBLPL BLP 0 {SB.BLP_V}\n")
        if bias != "none":
            if SB.ORIG_NET is None:
                SB.ORIG_NET = M.net
            inc = f".include {M.net('eeg_bias')}\n"
            assert deck.count(inc) == 1
            SB.STATE, SB.SIDES = "chip", "ds"
            deck = deck.replace(inc, f".include {SB.bias_file(*WIRE[bias])}\n")
    node = "dvdd"
    if rq:
        x = " IQ AVDD 0 DVDD 0 eeg_quantizer\n"
        assert deck.count(x) == 1
        deck = deck.replace(x, f" IQ AVDD 0 DVDDQ 0 eeg_quantizer\nRQD DVDD DVDDQ {rq:g}\n")
        node = "dvddq"
    # the measured node must be among the saved vectors (also without the resistor: 12/12, the baseline lost its result
    # to "no such vector as v(dvdd)")
    assert deck.count(" i(vdvdd) i(vmiq)") == 1
    deck = deck.replace(" i(vdvdd) i(vmiq)", f" i(vdvdd) v({node}) i(vmiq)")
    assert re.search(rf"^save .*\bv\({node}\)", deck, re.M), "the measured node is not saved"
    if TMAX:
        assert len(re.findall(r"^tran \S+ \S+ 0 2n$", deck, re.M)) == 1
        deck = re.sub(r"^(tran \S+ \S+ 0) 2n$", rf"\g<1> {TMAX}", deck, flags=re.M)
    a = re.search(r"meas tran idvdd avg i\(vdvdd\) (from=\S+ to=\S+)\n", deck)
    assert a
    deck = deck.replace(a.group(0), a.group(0) + f"meas tran idq_pk min i(vdvdd) {a.group(1)}\nmeas tran vdq_min min v({node}) {a.group(1)}\n")
    log, err, dt = M.run_deck(d, deck, ["out.csv"])
    res = dict(job=os.path.basename(d), case=corner, rq=rq, bias=bias, ok=err is None, error=err, seconds=round(dt))
    if TMAX:
        res["tmax"] = TMAX
    if err is None:
        try:
            v = M.read_vals(log)
            # the measured values first: quant_parse removes out.csv, so nothing may fail after it
            meas = dict(iavdd_a=-v["iavdd"], idvdd_a=-v["idvdd"], iq_a=v["iq"], irefp_a=-v["irefp"], idvdd_pk_a=-v["idq_pk"], vdq_min=v["vdq_min"])
            thr, width, nbub, vbub = M.quant_parse(d, q["nm"], q["v0"], q["v1"], q["step"])
            res |= dict(thr_v=[float(x) for x in thr], nonmono_width_v=[float(x) for x in width], bubble_strobes=nbub, bubble_inputs_v=vbub) | meas
        except Exception as e:
            res.update(ok=False, error=f"parse: {type(e).__name__}: {e}")
    json.dump(res, open(rj, "w"), indent=1)
    return res


def show(r, base=None):
    if not r["ok"]:
        return f"{r['job']:28s} FAILED {r['error']}"
    s = (f"{r['job']:28s} IQ {r['iq_a'] * 1e6:6.2f} uA  I(AVDD) {r['iavdd_a'] * 1e3:.4f} mA  I(DVDD) avg {r['idvdd_a'] * 1e6:6.2f} uA, peak {r['idvdd_pk_a'] * 1e3:6.3f} mA  "
         f"lowest DVDD at the quantizer {r['vdq_min']:.4f} V  bubbles {r['bubble_strobes']}  non-monotonic {sum(1 for x in r['nonmono_width_v'] if x)}  ({r['seconds']} s)")
    if base is not None:
        d = np.array(r["thr_v"]) - np.array(base["thr_v"])
        s += f"\n{'':28s} thresholds against {base.get('job', 'the record')}: differing {int(np.sum(np.abs(d) > 1e-9))} of 31, max {np.nanmax(np.abs(d)) * 1e3:.2f} mV, rms {np.sqrt(np.nanmean(d ** 2)) * 1e3:.3f} mV"
    return s


def report():
    res = []
    for n in sorted(os.listdir(OUT)):
        f = os.path.join(OUT, n, "res.json")
        if os.path.exists(f):
            res.append(json.load(open(f)))
    out = []
    for r in res:
        rec = record(r["case"])
        own = next((x for x in res if x["ok"] and x["case"] == r["case"] and x["bias"] == "bench" and x["rq"] == 0), None)
        base = own or rec
        if r["ok"] and base is not None:
            d = np.array(r["thr_v"]) - np.array(base["thr_v"])
            r["against"] = dict(base=base.get("job", "record"), differing=int(np.sum(np.abs(d) > 1e-9)), max_mv=float(np.nanmax(np.abs(d)) * 1e3),
                                rms_mv=float(np.sqrt(np.nanmean(d ** 2)) * 1e3), iq_ratio=r["iq_a"] / base["iq_a"], iavdd_ratio=r["iavdd_a"] / base["iavdd_a"])
        if r["ok"] and r["bias"] == "bench" and r["rq"] == 0 and rec is not None:
            r["record_reproduced"] = bool(np.allclose(r["thr_v"], rec["thr_v"], atol=1e-12, equal_nan=True) and r["bubble_strobes"] == rec["bubble_strobes"])
        print(show(r, base if r is not base else rec))
        if "record_reproduced" in r:
            print(f"{'':28s} the bench's record reproduced: {r['record_reproduced']}")
        out.append(r)
    json.dump(out, open(os.path.join(OUT, "supply_r_quant.json"), "w"), indent=1)
    return out


def bias_deck(corner, bias, ramp=None):
    """the bench's deck with eeg_bias in the chip's state and, for nominal / high, its supply networks (as _job).
    ramp: (v0, v1) for a part of the bench's ramp, at the bench's step"""
    M = S.bench()
    case = ("corner", corner)
    q = M.quant_cfg(case)
    v0, v1 = ramp or (q["v0"], q["v1"])
    deck = M.quant_deck(case, q["nm"], v0, v1, q["step"])
    bln, blp = S.TRIM_MAP[corner]
    (p1, p0), (n1, n0) = S.UNITS[bln], S.UNITS[blp]
    assert deck.count(SB.CODES) == 1
    deck = deck.replace(SB.CODES, f"VCIB1 IB1 0 3.3\nVCIB0 IB0 0 3.3\nVCBP1 BP1 0 {p1}\nVCBP0 BP0 0 {p0}\nVCBN1 BN1 0 {n1}\nVCBN0 BN0 0 {n0}\nVBLNL BLN 0 {SB.BLN_V}\nVBLPL BLP 0 {SB.BLP_V}\n")
    if bias != "none":
        if SB.ORIG_NET is None:
            SB.ORIG_NET = M.net
        inc = f".include {M.net('eeg_bias')}\n"
        assert deck.count(inc) == 1
        SB.STATE, SB.SIDES = "chip", "ds"
        deck = deck.replace(inc, f".include {SB.bias_file(*WIRE[bias])}\n")
    return deck


def run_dc(corners, temps, hold=(0.8, 2.4), open_bl=False):
    import subprocess
    out = []
    for corner in corners:
        for temp in temps:
            row = {}
            for bias in ("none", "nominal", "high"):
                deck = bias_deck(corner, bias)
                assert deck.count(".temp 27\n") == 1 and deck.count("+ AVDD 0 eeg_bias\n") == 1
                deck = deck.replace(".temp 27\n", f".temp {temp:g}\n").replace("+ AVDD 0 eeg_bias\n", f"+ AVDD 0 eeg_bias\nVIDN IDN 0 {hold[0]}\nVIDP IDP 0 {hold[1]}\n")
                if open_bl:
                    n = len(re.findall(r"^VBL[NP]L .*\n", deck, re.M))
                    assert n == 2, n
                    deck = re.sub(r"^VBL[NP]L .*\n", "", deck, flags=re.M)
                deck = deck[:deck.index(".control")] + ".control\nset noaskquit\nop\nprint i(vidn) i(vidp) i(vmiq) i(vavdd)\nquit\n.endc\n.end\n"
                d = os.path.join(OUT, "dc", f"{corner}_{temp:g}_{bias}" + ("_open" if open_bl else "") + ("" if hold == (0.8, 2.4) else f"_h{hold[0]:g}_{hold[1]:g}"))
                os.makedirs(d, exist_ok=True)
                open(os.path.join(d, "tb.spice"), "w").write(deck)
                r = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=d, capture_output=True, text=True)
                open(os.path.join(d, "run.log"), "w").write(r.stdout + r.stderr)
                v = {k: float(x) for k, x in re.findall(r"^i\((\w+)\) = ([-+0-9.eE]+)", r.stdout, re.M)}
                assert set(v) == {"vidn", "vidp", "vmiq", "vavdd"}, (d, r.stdout[-400:])
                row[bias] = dict(idn_a=v["vidn"], idp_a=-v["vidp"], iq_a=v["vmiq"], iavdd_a=-v["vavdd"])
            x = dict(corner=corner, temp=temp, hold=list(hold), bln_blp="open" if open_bl else "held", **row)
            for bias in ("nominal", "high"):
                x[bias + "_ratio"] = {k[:-2]: row[bias][k] / row["none"][k] for k in ("idn_a", "idp_a", "iq_a")}
            out.append(x)
            print(f"{corner:8s} {temp:3g} C  BLN/BLP {x['bln_blp']:5s} without: IDN {row['none']['idn_a'] * 1e9:6.1f} nA, IDP {row['none']['idp_a'] * 1e9:6.1f} nA, IQ {row['none']['iq_a'] * 1e6:6.2f} uA | "
                  + " | ".join(f"{b}: IDN x {x[b + '_ratio']['idn']:.4f}, IDP x {x[b + '_ratio']['idp']:.4f}, IQ x {x[b + '_ratio']['iq']:.4f}" for b in ("nominal", "high")), flush=True)
    path = os.path.join(OUT, "dac2_dc.json")
    old = json.load(open(path)) if os.path.exists(path) else []
    key = lambda x: (x["corner"], x["temp"], tuple(x["hold"]), x["bln_blp"])  # noqa: E731
    new = {key(x): x for x in old} | {key(x): x for x in out}
    json.dump(list(new.values()), open(path, "w"), indent=1)
    print("wrote", path)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "dc"])
    ap.add_argument("--temps", nargs="+", type=float, default=[27.0, 85.0], help="dc: the temperatures")
    ap.add_argument("--hold", nargs=2, type=float, default=[0.8, 2.4], help="dc: the levels IDN and IDP are held at")
    ap.add_argument("--open", action="store_true", help="dc: BLN and BLP open, as the loop deck has them")
    ap.add_argument("--cases", nargs="+", default=["typical"])
    ap.add_argument("--rq", nargs="+", type=float, default=[0.0, 15.0, 45.0, 200.0])
    ap.add_argument("--bias", nargs="+", default=["bench"], choices=["bench", "none", "nominal", "high"])
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--tmax", help="largest time step instead of the bench's 2n, e.g. 1.9n (the folder gets the suffix _tmax<value>)")
    a = ap.parse_args()
    global TMAX
    TMAX = a.tmax
    if a.cmd == "report":
        report()
        return 0
    if a.cmd == "dc":
        return run_dc(a.cases, a.temps, tuple(a.hold), a.open)
    jobs = [(c, r, b) for c in a.cases for b in a.bias for r in a.rq]
    bad = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda j: job(*j, force=a.force), jobs):
            print(show(r) if "skipped" not in r else f"{r['job']}: skipped, {r['skipped']}", flush=True)
            bad += not r["ok"]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
