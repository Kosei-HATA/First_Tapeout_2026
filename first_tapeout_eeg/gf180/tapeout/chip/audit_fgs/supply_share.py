#!/usr/bin/env python3
"""Audit of an outside GDS (12/12, FGS): each analog supply pad's share of each block's current, and the pad
currents for changed block currents. The design is only read.

Item B2 (the analog supply pads' current against the pad cell's limit, 13.6 mA) was computed for one set of block
currents (supply_check.LOADS: AFE 21.53 mA, ADC 4.7 mA, bias 0.95 mA) and scaled as a whole to the recorded
ff / 85 C total. The simulations with the supply wires' resistance inside the blocks (item B6: supply_r.py,
supply_r_bias.py) change the blocks' currents in different directions (the AFE's tail current rises with the bias
block's raised NMOS grounds at high resistance, OTA1's current falls), so the pad currents have to be solved per
block. The network is bond_n1.py's (supply_em.py's "loaded, pads bars" form: the chip-level wiring from the GDS, each
pad's eight Metal2 bars); it is linear in the block currents, so one solve per block with 1 A gives the shares:

    pad current = sum over the blocks of share[pad][block] * block current

Written: the shares per supply, and for every case of CASES.json ({case: {"note": ..., "scale": s, "delta_ma":
{"AFE": .., "ADC": .., "BIAS": ..}}}: the recorded block currents times s, plus the changes) each pad's current and
the largest one against the limit.

Checks (exit 1 if one fails): the shares of every block add up to 1 on every supply; the recorded block currents
with the shares give bond_n1.py's pad currents (all pads bonded) within 0.002 mA; a case with scale 1 and no change
gives them too; doubling one block's change doubles its part of the pad currents.

usage: gf180/tools/venv310/bin/python -I supply_share.py CHIP_pdknames.gds BOND_N1.json OUT.json [CASES.json]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bond_n1 as BN  # noqa: E402
SC = BN.SC


def shares(path):
    ly, top, l2n, R = SC.extract(path)
    pads = SC.supply_pads()
    out = {}
    for s in ("AVDD", "AVSS"):
        loads = SC.LOADS[s]
        x, y = pads[s][0][1]
        name = SC.top_net(l2n, R, "m5", x, y).expanded_name()
        net = next(nn for nn in l2n.netlist().circuit_by_name(top.name).each_net() if nn.expanded_name() == name)
        geo, ports = SC.net_ports(ly, top, l2n, R, net, pads[s])
        srcs = sorted({g for g, _, _ in ports if g in {p[0] for p in pads[s]}})
        sh = {g: {} for g in srcs}
        for b in loads:
            # the other blocks stay in the load list with no current: their entries stay tied, as in the record
            pad_i, _, _ = BN.solve(geo, ports, srcs, {k: (1.0 if k == b else 0.0) for k in loads})
            for g in srcs:
                sh[g][b] = pad_i[g]
        out[s] = dict(pads=srcs, share=sh, loads_ma={b: a * 1e3 for b, a in loads.items()})
    return out


def pad_currents(sh, loads_ma):
    return {g: sum(sh[g][b] * loads_ma[b] for b in loads_ma) for g in sh}


def evaluate(res, cases):
    lim = SC.PAD_LIMIT * 1e3
    out = {}
    for name, c in cases.items():
        o = dict(note=c.get("note", ""), scale=c.get("scale", 1.0), delta_ma=c.get("delta_ma", {}))
        o["tags"] = {k: v for k, v in c.items() if k not in o}           # what the case's writer attached (corner, temperature, ...)
        for s in ("AVDD", "AVSS"):
            base = res[s]["loads_ma"]
            loads = {b: base[b] * o["scale"] + o["delta_ma"].get(b, 0.0) for b in base}
            pc = pad_currents(res[s]["share"], loads)
            mx = max(pc, key=pc.get)
            o[s] = dict(block_ma={b: round(v, 4) for b, v in loads.items()}, total_ma=round(sum(loads.values()), 4), pad_ma={g: round(v, 4) for g, v in pc.items()},
                        max_pad=mx, max_pad_ma=round(pc[mx], 4), share_of_limit=round(pc[mx] / lim, 4))
        out[name] = o
    return out


def main():
    path, n1path, outpath = sys.argv[1:4]
    res = shares(path)
    n1 = json.load(open(n1path))
    ok = True
    for s in ("AVDD", "AVSS"):
        sh = res[s]["share"]
        sums = {b: sum(sh[g][b] for g in sh) for b in res[s]["loads_ma"]}
        pc = pad_currents(sh, res[s]["loads_ma"])
        ref = n1["analog"][s]["all_bonded"]["pad_ma"]
        same = all(abs(pc[g] - ref[g]) < 0.002 for g in sh)
        ok &= all(abs(v - 1) < 1e-9 for v in sums.values()) and same
        res[s]["check"] = dict(share_sums=sums, pad_ma_from_shares={g: round(v, 4) for g, v in pc.items()}, pad_ma_bond_n1=ref, same=same)
        print(s, "shares (pad: block share):", {g: {b: round(v, 4) for b, v in sh[g].items()} for g in sh})
        print(s, "shares add up to 1:", {b: round(v, 9) for b, v in sums.items()}, "| pad currents from the shares", {g: round(v, 3) for g, v in pc.items()},
              "| bond_n1.py", ref, "|", "same" if same else "DIFFERENT")
    # the evaluation's own checks
    t = evaluate(res, {"record": {}, "one": {"delta_ma": {"AFE": 1.0}}, "two": {"delta_ma": {"AFE": 2.0}}})
    lin = True
    for s in ("AVDD", "AVSS"):
        ref = n1["analog"][s]["all_bonded"]["pad_ma"]
        lin &= all(abs(t["record"][s]["pad_ma"][g] - ref[g]) < 0.002 for g in ref)
        lin &= all(abs((t["two"][s]["pad_ma"][g] - t["record"][s]["pad_ma"][g]) - 2 * (t["one"][s]["pad_ma"][g] - t["record"][s]["pad_ma"][g])) < 2e-4 for g in ref)
    print("the evaluation reproduces the record and is linear:", "ok" if lin else "FAILED")
    ok &= lin
    res["pad_limit_ma"] = round(SC.PAD_LIMIT * 1e3, 3)
    res["scale_ff85"] = round(BN.SCALE, 4)
    if len(sys.argv) > 4:
        cases = json.load(open(sys.argv[4]))
        res["cases"] = evaluate(res, cases)
        for name, o in res["cases"].items():
            print(f"{name}: " + " | ".join(f"{s} total {o[s]['total_ma']:.2f} mA, pads {o[s]['pad_ma']}, largest {o[s]['max_pad_ma']:.2f} mA = {o[s]['share_of_limit'] * 100:.1f} % of the limit"
                                         for s in ("AVDD", "AVSS")) + (f"  [{o['note']}]" if o["note"] else ""))
    res["ok"] = bool(ok)
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print("SUPPLY_SHARE", "ok" if ok else "FAILED", outpath)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
