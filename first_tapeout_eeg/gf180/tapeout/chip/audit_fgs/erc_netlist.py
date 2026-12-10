#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): electrical rule checks on the netlist extracted from the layout (the flat
netlist KLayout's LVS deck writes before its compare, with a position per device: run_lvs_k309_retry.sh). The LVS
says the layout is the schematic; these checks ask whether that circuit has nodes or devices that cannot work,
without using the schematic or any name below the top level.

  1. gates with no DC connection: a net that holds MOS gates and nothing else but gates and capacitor plates
  2. nets with no DC path to a pin: conduction through MOS channels, resistors and diodes (not through gates or
     capacitors); every such island is listed with what it holds
  3. bulk and well terminals: every NMOS bulk and PMOS well net, how it is tied; wells that hold nothing but bulks
  4. MOS that conduct between two supplies with the gate tied to a supply (a static path)
  5. diodes by the kind of net on each side (a diode forward from a positive supply to ground would conduct)
  6. devices with terminals on one net (shorted), by model
  7. what reaches the pad nets directly (model and terminal), and the 3.3 V devices among them

Self-test: one faulty device is added per check (selftest()), and each check must count it.

usage: gf180/tools/venv310/bin/python -I erc_netlist.py LAYOUT.cir OUT.json
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist_same as ns  # noqa: E402

POS = ("AVDD", "DVDD")
GND = ("AVSS",)


def check(pins, devs):
    """The checks on (pins, devices) as netlist_same.read() gives them; returns the results."""
    pin_of = {}
    for name, net in pins:
        pin_of.setdefault(net, name)
    name = lambda n: pin_of.get(n, n)                                        # noqa: E731
    sup_pos = {net for nm, net in pins if nm in POS}
    sup_gnd = {net for nm, net in pins if nm in GND}
    supplies = sup_pos | sup_gnd
    pads = {net for nm, net in pins if nm.endswith("_PAD") or nm in ("ELP", "ELN", "VCM", "ATP") or nm.startswith("NC_")}
    conn = defaultdict(list)            # net -> [(device key, kind, model, terminal)]
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M":
            terms = ("D", "G", "S", "B")
        elif kind == "R":
            terms = ("1", "2", "W")[:len(nets)]
        elif kind == "D":
            terms = ("A", "K")
        else:
            terms = tuple("12W"[:len(nets)])
        for t, n in zip(terms, nets):
            conn[n].append((key, kind, model, t))
    res = {"devices": len(devs), "nets": len(conn), "by_kind": dict(Counter(v[0] for v in devs.values())),
           "by_model": dict(Counter(v[1] for v in devs.values()))}
    where = lambda key: [float(key[1]), float(key[2])]                       # noqa: E731

    # 1. gates with no DC connection
    dc = lambda kind, t: (kind == "M" and t in ("D", "S")) or (kind == "R" and t in ("1", "2")) or kind == "D"   # noqa: E731
    floating = []
    for n, lst in conn.items():
        if n in pin_of:
            continue
        if any(k == "M" and t == "G" for _, k, _, t in lst) and not any(dc(k, t) for _, k, _, t in lst):
            g = [x for x in lst if x[1] == "M" and x[3] == "G"]
            floating.append(dict(net=n, gates=len(g), models=dict(Counter(x[2] for x in g)),
                                 others=dict(Counter(f"{x[1]}:{x[2]}:{x[3]}" for x in lst if not (x[1] == "M" and x[3] == "G"))),
                                 at=where(g[0][0])))
    res["gates_without_dc_connection"] = floating

    # 2. islands: union-find over channels, resistors, diodes
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M":
            union(nets[0], nets[2])
        elif kind == "R":
            union(nets[0], nets[1])
        elif kind == "D":
            union(nets[0], nets[1])
    for n in conn:
        find(n)
    roots_with_pin = {find(net) for _, net in pins}
    comp = defaultdict(list)
    for n in conn:
        r = find(n)
        if r not in roots_with_pin:
            comp[r].append(n)
    islands = []
    for r, ns_ in comp.items():
        holds = Counter()
        first = None
        for n in ns_:
            for key, k, model, t in conn[n]:
                holds[f"{k}:{model}:{t}"] += 1
                first = first or key
        islands.append(dict(nets=len(ns_), holds=dict(holds), at=where(first)))
    islands.sort(key=lambda d: -d["nets"])
    res["islands_without_dc_path_to_a_pin"] = dict(count=len(islands), nets=sum(d["nets"] for d in islands),
                                                   by_content=dict(Counter(json.dumps(d["holds"], sort_keys=True) for d in islands).most_common(40)),
                                                   examples=islands[:15])

    # 3. bulks and wells
    bulks = {"n": Counter(), "p": Counter()}
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M":
            bulks["n" if model.startswith("nfet") else "p"][nets[3]] += 1
    res["nmos_bulk_nets"] = {name(n): c for n, c in bulks["n"].most_common(12)}
    res["nmos_bulk_net_count"] = len(bulks["n"])
    wells = []
    for n, c in bulks["p"].items():
        other = Counter(f"{k}:{t}" for _, k, _, t in conn[n] if not (k == "M" and t == "B"))
        tie = "pin " + pin_of[n] if n in pin_of else ("source-tied" if other.get("M:S") or other.get("M:D") else "resistor or diode" if other else "only bulks")
        wells.append((n, c, tie, dict(other)))
    res["pmos_well_net_count"] = len(wells)
    res["pmos_wells_by_tie"] = dict(Counter(w[2] for w in wells))
    res["pmos_devices_by_well_tie"] = {k: sum(w[1] for w in wells if w[2] == k) for k in {w[2] for w in wells}}
    res["pmos_wells_only_bulks"] = [dict(net=w[0], devices=w[1]) for w in wells if w[2] == "only bulks"]
    nb_only = []
    for n, c in bulks["n"].items():
        if n in pin_of:
            continue
        other = Counter(f"{k}:{t}" for _, k, _, t in conn[n] if not (k == "M" and t == "B"))
        if not other:
            nb_only.append(dict(net=n, devices=c))
    res["nmos_bulks_only_bulks"] = nb_only
    # PMOS with a source or drain on one positive supply and the well on another
    cross = Counter()
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M" and model.startswith("pfet") and nets[3] in sup_pos:
            for t in (nets[0], nets[2]):
                if t in sup_pos and t != nets[3]:
                    cross[(name(t), name(nets[3]), model)] += 1
    res["pmos_sd_on_one_supply_well_on_another"] = {" / ".join(k): v for k, v in cross.items()}

    # 4. static paths
    static = []
    for key, (kind, model, nets, par) in devs.items():
        if kind != "M":
            continue
        d, g, s, b = nets
        if {d, s} & sup_pos and {d, s} & sup_gnd:
            on = (model.startswith("nfet") and g in sup_pos) or (model.startswith("pfet") and g in sup_gnd)
            if on:
                static.append(dict(model=model, d=name(d), g=name(g), s=name(s), par=par, at=where(key)))
    res["mos_conducting_between_supplies"] = static
    between = Counter()
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M" and {nets[0], nets[2]} & sup_pos and {nets[0], nets[2]} & sup_gnd:
            between[(model, "gate " + (name(nets[1]) if nets[1] in pin_of else "internal"))] += 1
    res["mos_between_supplies_by_gate"] = {" / ".join(k): v for k, v in between.items()}

    # 5. diodes
    cls = lambda n: name(n) if n in supplies else ("pad " + name(n) if n in pads else "internal")   # noqa: E731
    dio = Counter()
    for key, (kind, model, nets, par) in devs.items():
        if kind == "D":
            dio[(model, "anode " + cls(nets[0]), "cathode " + cls(nets[1]))] += 1
    res["diodes"] = {" | ".join(k): v for k, v in sorted(dio.items())}
    res["diodes_forward_from_supply"] = sum(v for (m, a, k), v in dio.items() if a.split()[-1] in POS and k.split()[-1] in GND)

    # 6. shorted devices
    sh = Counter()
    for key, (kind, model, nets, par) in devs.items():
        if kind == "M":
            d, g, s, b = nets
            if d == s == g:
                sh[(model, "D=G=S")] += 1
            elif d == s:
                sh[(model, "D=S (capacitor or dummy)")] += 1
        elif len(set(nets[:2])) == 1:
            sh[(model, "both ends on one net")] += 1
    res["shorted"] = {" / ".join(k): v for k, v in sorted(sh.items())}

    # 7. the pad nets
    padc = {}
    for nm, net in pins:
        if net in pads:
            padc[nm] = dict(Counter(f"{k}:{model}:{t}" for _, k, model, t in conn[net]))
    res["pad_nets"] = padc
    res["pads_with_3v3_devices"] = {nm: {k: v for k, v in c.items() if "03v3" in k} for nm, c in padc.items() if any("03v3" in k for k in c)}
    return res


def selftest(pins, devs):
    """Each check must find a fault put into the netlist: one device added per case, on fresh nets t1, t2."""
    net = dict(pins)
    A, D, S = net["AVDD"], net["DVDD"], net["AVSS"]
    cases = [("a gate with no DC connection", ("M", "nfet_03v3", (A, "t1", S, S), ""), lambda r: len(r["gates_without_dc_connection"])),
             ("an island without a DC path to a pin", ("R", "ppolyf_u", ("t1", "t2", S), ""), lambda r: r["islands_without_dc_path_to_a_pin"]["count"]),
             ("a PMOS well that holds only bulks", ("M", "pfet_03v3", (A, S, A, "t1"), ""), lambda r: len(r["pmos_wells_only_bulks"])),
             ("an NMOS bulk that holds only bulks", ("M", "nfet_03v3", (S, S, S, "t1"), ""), lambda r: len(r["nmos_bulks_only_bulks"])),
             ("a PMOS on one supply with its well on another", ("M", "pfet_03v3", (A, A, A, D), ""), lambda r: len(r["pmos_sd_on_one_supply_well_on_another"])),
             ("an NMOS conducting between the supplies", ("M", "nfet_03v3", (D, D, S, S), ""), lambda r: len(r["mos_conducting_between_supplies"])),
             ("a diode forward from a supply to ground", ("D", "diode_pd2nw_06v0", (A, S), ""), lambda r: r["diodes_forward_from_supply"])]
    base = check(pins, devs)
    found = []
    for name, dev, count in cases:
        d2 = dict(devs)
        d2[("selftest", "0", "0")] = dev
        found.append((name, count(base), count(check(pins, d2))))
    return found


def main():
    pins, devs = ns.read(sys.argv[1])
    res = check(pins, devs)
    floating, nb_only = res["gates_without_dc_connection"], res["nmos_bulks_only_bulks"]
    static, padc = res["mos_conducting_between_supplies"], res["pad_nets"]
    st = selftest(pins, devs)
    res["selftest"] = [dict(fault=n, before=b, after=a, found=a > b) for n, b, a in st]
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    print("self-test:", sum(1 for _, b, a in st if a > b), "of", len(st), "added faults found:", [(n, b, a) for n, b, a in st])
    for k in ("devices", "nets", "by_kind"):
        print(k, res[k])
    print("1. gates without a DC connection:", len(floating), floating[:6])
    print("2. islands without a DC path to a pin:", res["islands_without_dc_path_to_a_pin"]["count"], "islands,",
          res["islands_without_dc_path_to_a_pin"]["nets"], "nets")
    for k, v in list(res["islands_without_dc_path_to_a_pin"]["by_content"].items())[:14]:
        print("     ", v, "x", k[:230])
    print("3. NMOS bulk nets:", res["nmos_bulk_net_count"], res["nmos_bulk_nets"], "| only bulks:", nb_only[:5])
    print("   PMOS wells:", res["pmos_well_net_count"], res["pmos_wells_by_tie"], "| devices:", res["pmos_devices_by_well_tie"], "| only bulks:", res["pmos_wells_only_bulks"][:5])
    print("   PMOS with S/D on one supply and the well on another:", res["pmos_sd_on_one_supply_well_on_another"])
    print("4. MOS conducting between supplies (gate on a supply):", len(static), static[:5])
    print("   MOS between supplies, by gate:", res["mos_between_supplies_by_gate"])
    print("5. diodes:", res["diodes"], "| forward from a supply:", res["diodes_forward_from_supply"])
    print("6. shorted:", res["shorted"])
    print("7. pad nets:")
    for nm, c in padc.items():
        if not nm.startswith("NC_"):
            print("     ", nm, c)
    print("   NC pads:", Counter(json.dumps(c, sort_keys=True) for nm, c in padc.items() if nm.startswith("NC_")))
    print("   pads with 3.3 V devices:", res["pads_with_3v3_devices"])
    print("ERC_DONE", sys.argv[2])


if __name__ == "__main__":
    main()
