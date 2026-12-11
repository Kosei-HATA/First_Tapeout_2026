#!/usr/bin/env python3
"""The supply network of the bias block's PMOS mirror (12/12, FGS audit, item B6; input of gf180/tapeout/pex/supply_r.py).

cut_bridges.py / supply_cut.py found that 14 of the 15 strips of eeg_bias's GP mirror (bias_pm0 .. bias_pm13) take AVDD
through one Via3 at (2835.86, 532.44), and the last strip (bias_pm14) with bias_md and bias_su1a through another one at
(2610.1, 532.44). supply_ladder.py's network (one narrow wire directly behind the via, everything else one node) does
not fit here: behind the via a 0.38 um wire runs along all the strips, so the strips sit at different points of it and
the mirror's reference (the diode in bias_pm0) and its outputs see different source voltages.

This script reads a window of the layout around the bias block and writes, for each of the two vias:
  - the resistor network behind it: every via a resistor (1 / number in parallel), every rectangular polygon at most
    WIRE_W wide and at least WIRE_L long a wire cut at its vias (squares = length / width between neighbouring vias),
    every other polygon (and every Metal1 polygon: the devices' source columns) one node (its own resistance is left
    out: the network is a lower bound); the narrow polygons above Metal1 that are not rectangles are listed with
    their size, so the part left out is known;
  - the transistor fingers on each node (as supply_ladder.find_fingers: a gate with a source contact of the network on
    one side), with the gate's position, and the name of the net on the other side taken from the layout generator's
    order (gf180/tapeout/layout/bias_lay.py: the strips' finger pairs in order), so that the deck generator can find the
    devices in the extracted netlist by their drain net. The names are checked: every layout net gets one name, every
    name one layout net, and the fingers per name equal the schematic's multiplier.
The window's AVDD is the net of the Metal3 rail at RAIL; what the full-chip run (supply_cut.json) found behind each via
(the device contacts per layout cell) must be found here too.

The AVSS side (added 12/12, second pass): the block's NMOS strips and two resistors take AVSS each through one Via3
from the Metal3 rail at RAIL_SS (VIAS_SS): bias_nl1 (the diodes NT and NA1 and SB), bias_nl2a (the diode ND, the BLP
mirror, GP of the start-up, ND2, IDP and the ground end of the reference resistor R0), bias_nl2b (NC, NA2), bias_mn1
(the diode G1 of the beta multiplier, two vias), bias_rdiv (the ground end of the cascode bias string, and one MOS
capacitor's plate), bias_su1a / bias_su1b (resistors whose other end is a gate: no current). The same network is
written for each; the fingers are named from the drawn order per via and gate size (ORDER_SS), which must be read the
same in exactly one direction, and the Poly2 contacts (the resistors' ends) are counted per node. The n+ contacts per
via must equal the full-chip run's; a MOS capacitor's plate is compared with one unit of that run's capacitor row.

Self-test (--selftest): a drawn layout (a rail, one via, a narrow wire with two strips at different distances, a second
narrow wire inside a strip) must give the resistors and fingers drawn; the same layout with a second via must be
refused. The AVSS names: a drawn order read upward and downward, an order that fits both ways (refused), a finger of
another net (reported). The capacitor plate: a whole unit is accepted, a part of one and a missing row are not.

usage: gf180/tools/venv310/bin/python -I supply_ladder_bias.py CHIP.gds SUPPLY_CUT.json OUT.json
       gf180/tools/venv310/bin/python -I supply_ladder_bias.py --selftest
"""
import json
import os
import sys

import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_bridges as cb   # noqa: E402
import soft_connect as sc  # noqa: E402
import supply_cut as su    # noqa: E402
import supply_ladder as sl  # noqa: E402

WINDOW = (2290.0, 420.0, 2905.0, 545.0)     # um, around eeg_bias (placed r90 at (2836.4, 425.0)) and the AVDD rail above it
RAIL = (2700.0, 533.4)                      # a point of the Metal3 AVDD rail (2.4 um wide, y = 532.2 .. 534.6)
VIAS = {"A": (2835.86, 532.44), "B": (2610.1, 532.44)}
WIRE_W, WIRE_L = 0.6, 5.0                   # um: a rectangle this narrow and this long is a wire
ORIGIN = (2836.4, 425.0)                    # eeg_bias in chip_top: r90, local (x, y) -> (ORIGIN_x - y, ORIGIN_y + x)
PITCH, STRIP_H = 16.14, 14.98               # bias_pm strips: local y = PITCH * k - 0.22 .. + STRIP_H
# bias_lay.py: the GP mirror's finger pairs (two fingers each) in the order they are drawn
UNITS = [("NT", 48), ("TA", 8), ("TB", 8), ("TC", 16), ("NC", 8), ("BLN", 16), ("BNA", 16), ("BNB", 16), ("BNC", 16), ("ND", 16), ("NDA", 16),
         ("NDB", 16), ("NDC", 16), ("NA1", 40), ("NA2", 8), ("IQ", 8), ("ITST", 8)]
MAXF = 20
SCHEM_M = dict(UNITS, GP=8, G1=8)           # eeg_bias.spice: XMP4 (GP, the diode) and XMP3 (G1) m=8
# The AVSS side (added 12/12): every NMOS strip of the block takes AVSS through its own Via3 from the Metal3 rail below
# the block, and the reference resistor R0 shares the via of bias_nl2a.
RAIL_SS = (2500.0, 427.0)                   # a point of the Metal3 AVSS rail (y = 425.8 .. 428.2)
VIAS_SS = {"rdiv": (2354.42, 427.64), "nl2a": (2399.3, 427.64), "nl2b": (2409.5, 427.64), "nl1": (2425.14, 427.64), "mn1_1": (2439.42, 427.64),
           "mn1_0": (2455.06, 427.64), "su1b": (2572.02, 427.64), "su1a": (2589.02, 427.64)}
# bias_lay.py: the fingers of each NMOS strip in the order they are drawn, by the net on the other side (the drain),
# per gate size (W, L in um); a via with no entry has no transistor behind it
ORDER_SS = {"nl1": {(10.0, 1.0): ["SB"] + ["NT"] * 10 + ["NA1"] * 6},
            "nl2a": {(10.0, 2.0): ["ND", "ND", "BLP", "BLP"] * 4, (2.0, 1.0): ["GP"], (1.0, 20.0): ["ND2", "IDP"]},
            "nl2b": {(10.0, 2.0): ["NC"] * 3 + ["NA2"] * 3}, "mn1_1": {(10.0, 4.0): ["G1"] * 16}, "mn1_0": {(10.0, 4.0): ["G1"] * 16}}


def strips():
    pairs = []
    for n, k in UNITS:
        pairs += [n] * (k // 2)
    first = ["GP", "G1"] * 4 + pairs[:MAXF // 2 - 8]
    rest = pairs[MAXF // 2 - 8:]
    return [first] + [rest[i:i + MAXF // 2] for i in range(0, len(rest), MAXF // 2)]


def window_layout(ly, top, win):
    """a flat copy of the layers the extraction reads, inside the window"""
    out = kdb.Layout()
    out.dbu = ly.dbu
    cell = out.create_cell("WIN")
    box = kdb.Box(*(int(round(v / ly.dbu)) for v in win))
    for ld in list(sc.L.values()) + [cb.POLY]:
        li = ly.find_layer(*ld)
        if li is None:
            continue
        reg = kdb.Region(kdb.RecursiveShapeIterator(ly, top, li, box)) & kdb.Region(box)
        cell.shapes(out.layer(*ld)).insert(reg)
    return out, cell, box


def is_wire(p, dbu):
    b = p.bbox()
    w, ln = min(b.width(), b.height()) * dbu, max(b.width(), b.height()) * dbu
    return p.area() >= 0.98 * b.area() and w <= WIRE_W and ln >= WIRE_L


def network(polys, edges, roots, xy, dbu):
    """(resistors, {graph node: network node or None for a wire}, wire node of (graph node, position), info) behind the
    single via at xy"""
    hit = [k for k, e in edges.items() if abs(e[2].center().x * dbu - xy[0]) < 0.01 and abs(e[2].center().y * dbu - xy[1]) < 0.01]
    if len(hit) != 1 or edges[hit[0]][0] != 1:
        raise SystemExit(f"no single via at {xy}: {len(hit)}")
    nb = {}
    for (u, v) in edges:
        if (u, v) != hit[0]:
            nb.setdefault(u, []).append(v)
            nb.setdefault(v, []).append(u)
    padside = sl.reach(nb, roots)
    a, b = hit[0]
    near, far = (a, b) if a in padside else (b, a)
    if near not in padside:
        raise SystemExit(f"the via at {xy} is not fed from the rail")
    if far in padside:
        raise SystemExit(f"the rail reaches both sides of the via at {xy}")
    behind = sl.reach(nb, [far])
    # Metal1 is left as nodes: there it is the source columns of the devices (one finger pair each)
    wires = {n for n in behind if n[0] != "m1" and is_wire(polys[n[0]][n[1]], dbu)}
    horiz = {n: polys[n[0]][n[1]].bbox().width() >= polys[n[0]][n[1]].bbox().height() for n in wires}

    def pos(n, e):
        c = e[2].center()
        return round((c.x if horiz[n] else c.y) * dbu, 3)

    def node(n, e):
        return "IN" if n == near else f"{n[0]}_{n[1]}_at_{pos(n, e):.3f}".replace(".", "p") if n in wires else sl.name_of(n)

    res, taps = [], {n: set() for n in wires}
    for (u, v), e in edges.items():
        if (u in behind or u == near) and (v in behind or v == near) and (u in behind or v in behind):
            res.append([node(u, e), node(v, e), "via", e[0]])
            for n in (u, v):
                if n in wires:
                    taps[n].add(pos(n, e))
    winfo = []
    for n in sorted(wires):
        bb = polys[n[0]][n[1]].bbox()
        width = min(bb.width(), bb.height()) * dbu
        t = sorted(taps[n])
        for t1, t2 in zip(t, t[1:]):
            res.append([f"{n[0]}_{n[1]}_at_{t1:.3f}".replace(".", "p"), f"{n[0]}_{n[1]}_at_{t2:.3f}".replace(".", "p"), "wire", n[0], round((t2 - t1) / width, 4)])
        winfo.append(dict(node=sl.name_of(n), layer=n[0], width_um=round(width, 3), length_um=round(max(bb.width(), bb.height()) * dbu, 2), taps=len(t),
                          squares_between_taps=round((t[-1] - t[0]) / width, 2) if t else 0.0, box_um=[round(q * dbu, 2) for q in (bb.left, bb.bottom, bb.right, bb.top)]))
    left = []
    for n in sorted(behind - wires):
        p = polys[n[0]][n[1]]
        bb = p.bbox()
        if n[0] != "m1" and max(bb.width(), bb.height()) * dbu >= WIRE_L and 2 * p.area() / p.perimeter() * dbu <= WIRE_W:
            left.append(dict(node=sl.name_of(n), layer=n[0], mean_width_um=round(2 * p.area() / p.perimeter() * dbu, 3), box_um=[round(q * dbu, 2) for q in (bb.left, bb.bottom, bb.right, bb.top)],
                             points=p.num_points()))
    return res, {n: (None if n in wires else sl.name_of(n)) for n in behind}, dict(via_um=list(xy), wires=winfo, narrow_polygons_as_one_node=left)


def fingers_at(ly, top, l2n, R, dbu, box, sup, pmos=True):
    """supply_ladder.find_fingers with the gates' positions: [(x um, y um, node, (circuit, cluster) of the other side)]"""
    def flat(ld):
        return kdb.Region(kdb.RecursiveShapeIterator(ly, top, ly.find_layer(*ld), box))

    comp, poly, cont, nwell = flat(sc.L["comp"]), flat(cb.POLY), flat(sc.L["contact"]), flat(sc.L["nwell"])
    diff = (comp & flat(sc.L["pplus"]) & nwell) if pmos else ((comp & flat(sc.L["nplus"])) - nwell)
    gates = (poly & diff).merged()
    cont_sd = list((cont & (diff - poly)).each())
    cell = int(2.0 / dbu)
    grid = {}
    for c in cont_sd:
        p = c.bbox().center()
        grid.setdefault((p.x // cell, p.y // cell), []).append(p)
    cache = {}

    def key_of(p):
        k = (p.x, p.y)
        if k in sup:
            return ("S", sup[k])
        if k not in cache:
            net = l2n.probe_net(R["m1"], kdb.DPoint(p.x * dbu, p.y * dbu))
            cache[k] = ("?",) if net is None else ("X", net.circuit().name, net.cluster_id)
        return cache[k]

    def first_in(b):
        for gx in range(b.left // cell, b.right // cell + 1):
            for gy in range(b.bottom // cell, b.top // cell + 1):
                for p in grid.get((gx, gy), ()):
                    if b.contains(p):
                        return p
        return None

    d = int(sl.SIDE / dbu)
    out, both, n = [], 0, 0
    for g in gates.each():
        b = g.bbox()
        n += 1
        side = dict(l=kdb.Box(b.left - d, b.bottom, b.left, b.top), r=kdb.Box(b.right, b.bottom, b.right + d, b.top),
                    b=kdb.Box(b.left, b.bottom - d, b.right, b.bottom), t=kdb.Box(b.left, b.top, b.right, b.top + d))
        found = {s: first_in(q) for s, q in side.items()}
        pair = ("l", "r") if found["l"] and found["r"] else ("b", "t") if found["b"] and found["t"] else None
        if pair is None:
            continue
        ka, kb = key_of(found[pair[0]]), key_of(found[pair[1]])
        if ka[0] == "S" and kb[0] == "S":
            both += 1
        elif ka[0] == "S" or kb[0] == "S":
            s, x = (ka, kb) if ka[0] == "S" else (kb, ka)
            c = b.center()
            out.append((c.x * dbu, c.y * dbu, s[1], x[1:] if x[0] == "X" else ("?",), round(b.width() * dbu, 3), round(b.height() * dbu, 3)))
    return out, both, n


def place(ly, top, l2n, R, dbu, res, nodes, term, kinds=("p+ diffusion", "n-well tap"), pmos=True):
    """the source and tap contacts per network node; a Metal1 piece that is a wire takes the wire's tap nearest to
    the contact (Metal1 wires carry no device contact in these places: refused if one does)"""
    sup, sources, taps, box = {}, {}, {}, kdb.Box()
    for n, name in nodes.items():
        t = term.get(n, {})
        if name is None:
            if any(t.get(k) for k in kinds):
                raise SystemExit(f"device contacts on a wire polygon {n}")
            continue
        for p in t.get(kinds[0], ()):
            sup[(p.x, p.y)] = name
            box += kdb.Box(p, p)
        if t.get(kinds[0]):
            sources[name] = sources.get(name, 0) + len(t[kinds[0]])
        if t.get(kinds[1]):
            taps[name] = taps.get(name, 0) + len(t[kinds[1]])
    m = int(sl.MARGIN / dbu)
    fl, both, gates = fingers_at(ly, top, l2n, R, dbu, box.enlarged(m, m), sup, pmos) if sup else ([], 0, 0)
    used = {a for r in res for a in r[:2]}
    poly = {name: len(term[n]["Poly2"]) for n, name in nodes.items() if name is not None and term.get(n, {}).get("Poly2")}
    for n, name in nodes.items():
        if name is None and term.get(n, {}).get("Poly2"):
            raise SystemExit(f"Poly2 contacts on a wire polygon {n}")
    return dict(source_contacts=sources, tap_contacts=taps, poly_contacts=poly, finger_list=fl, both_sides_on_supply=both, gates_in_the_box=gates,
                nodes_without_resistor=sorted(set(sources) - used), box_um=[round(q * dbu, 2) for q in (box.left, box.bottom, box.right, box.top)])


def name_fingers(fl, origin=ORIGIN):
    """names for the layout's drain nets from bias_lay.py's order. Returns ({node: {name: fingers}}, {name: fingers},
    {layout net: name}, problems)"""
    seqs = strips()
    by_strip = {}
    other = []
    for (x, y, node, net, w, h) in fl:
        ly_, lx = origin[0] - x, y - origin[1]                      # local coordinates of eeg_bias
        k = int((ly_ + 0.22) // PITCH)
        inside = 0 <= k < len(seqs) and (ly_ + 0.22) - PITCH * k <= STRIP_H and abs(max(w, h) - 10.0) < 0.05 and abs(min(w, h) - 4.0) < 0.05
        if inside:
            by_strip.setdefault(k, []).append((lx, node, net))
        else:
            other.append((x, y, node, net, w, h))
    name_of_net, fingers, totals, problems = {}, {}, {}, []
    for k, fs in sorted(by_strip.items()):
        fs.sort()
        if len(fs) != 2 * len(seqs[k]):
            problems.append(f"strip {k}: {len(fs)} fingers, the generator draws {2 * len(seqs[k])}")
            continue
        ok = None
        for order in (seqs[k], seqs[k][::-1]):
            trial = dict(name_of_net)
            good = True
            for j, (_, node, net) in enumerate(fs):
                nm = order[j // 2]
                if trial.setdefault(net, nm) != nm:
                    good = False
                    break
            if good and len(set(trial.values())) == len(trial):
                ok = (order, trial) if ok is None else "both"
        if ok is None or ok == "both":
            # a strip of one net, or the first strip seen (no net named yet): take the drawn order, the checks below decide
            ok = (seqs[k], None)
        order = ok[0]
        for j, (_, node, net) in enumerate(fs):
            nm = order[j // 2]
            if name_of_net.setdefault(net, nm) != nm:
                problems.append(f"strip {k}: layout net {net} is {name_of_net[net]} and {nm}")
            f = fingers.setdefault(node, {})
            f[nm] = f.get(nm, 0) + 1
            totals[nm] = totals.get(nm, 0) + 1
    if len(set(name_of_net.values())) != len(name_of_net):
        problems.append("two layout nets with one name")
    return fingers, totals, {":".join(str(q) for q in k): v for k, v in name_of_net.items()}, problems, other


def name_fingers_ss(fl, order, forward=None):
    """names for the drain nets of one via's NMOS fingers from the drawn order (the strips run along the chip's y: the
    block is placed r90, and a strip is drawn from low local x). Per gate size the fingers sorted by y must be the
    drawn list or its reverse, with one name per layout net. A size whose list reads the same both ways up to the
    names (ND / BLP) takes the direction of `forward` (found on a strip that has only one way).
    Returns ({node: {name: fingers}}, {name: fingers}, {layout net: name}, problems, forward or None)"""
    by, problems = {}, []
    for (x, y, node, net, w, h) in fl:
        by.setdefault((round(max(w, h), 2), round(min(w, h), 2)), []).append((y, x, node, net))
    by = {((a, b) if (a, b) in order else (b, a)): v for (a, b), v in by.items()}
    for k in sorted(set(by) ^ set(order)):
        problems.append(f"gate size {k}: {len(by.get(k, ()))} fingers found, {len(order.get(k, ()))} drawn")
    fingers, totals, names, found = {}, {}, {}, None
    for k in sorted(set(by) & set(order)):
        fs, seq = sorted(by[k]), order[k]
        if len(fs) != len(seq):
            problems.append(f"gate size {k}: {len(fs)} fingers found, {len(seq)} drawn")
            continue
        good = []
        for fwd in (True, False):
            trial, ok = {}, True
            for (_, _, _, net), nm in zip(fs, seq if fwd else seq[::-1]):
                ok &= trial.setdefault(net, nm) == nm
            if ok and len(set(trial.values())) == len(trial):
                good.append(fwd)
        if not good:
            problems.append(f"gate size {k}: the fingers' nets follow the drawn order in neither direction")
            continue
        if len(good) == 2 and len(set(seq)) > 1:
            if forward is None:
                problems.append(f"gate size {k}: both directions fit and no direction is given")
                continue
            fwd = forward
        else:
            fwd = good[0]
            if len(set(seq)) > 1:
                found = fwd if found in (None, fwd) else "conflict"
        for (_, _, node, net), nm in zip(fs, seq if fwd else seq[::-1]):
            names[":".join(str(q) for q in net)] = nm
            fingers.setdefault(node, {})
            fingers[node][nm] = fingers[node].get(nm, 0) + 1
            totals[nm] = totals.get(nm, 0) + 1
    if found == "conflict":
        problems.append("two sizes give two directions")
    return fingers, totals, names, problems, (found if found in (True, False) else None)


def measure_ss(ly, top, rail=RAIL_SS, vias=VIAS_SS, win=WINDOW, order=ORDER_SS):
    """the AVSS side: every via of `vias` with its network, the NMOS fingers by name, the resistor ends (Poly2
    contacts) and the substrate taps on each node"""
    wl, wtop, box = window_layout(ly, top, win)
    dbu = wl.dbu
    l2n, R = cb.extract(wl, wtop)
    net = l2n.probe_net(R["m3"], kdb.DPoint(*rail))
    if net is None:
        raise SystemExit(f"no Metal3 net at {rail}")
    polys, edges, term, roots, _ = su.build(l2n, R, net, [], window=box)
    rail_node = ("m3", cb.Grid(polys["m3"], int(20.0 / dbu)).find(kdb.Point(int(round(rail[0] / dbu)), int(round(rail[1] / dbu)))))
    if rail_node not in roots:
        raise SystemExit("the rail does not reach the window's edge")
    raw = {}
    for tag, xy in vias.items():
        res, nodes, info = network(polys, edges, roots, xy, dbu)
        p = place(wl, wtop, l2n, R, dbu, res, nodes, term, kinds=("n+ diffusion", "substrate tap"), pmos=False)
        raw[tag] = (res, info, p)
    # the direction of the drawn order from the strips that fit one way only (bias_nl1: the SB finger at one end)
    forward = None
    for tag, (res, info, p) in raw.items():
        f = name_fingers_ss(p["finger_list"], order.get(tag, {}))[4]
        if f is not None:
            if forward not in (None, f):
                raise SystemExit("the strips give two directions of the drawn order")
            forward = f
    out = {}
    for tag, (res, info, p) in raw.items():
        fl = p.pop("finger_list")
        fingers, totals, names, problems, _ = name_fingers_ss(fl, order.get(tag, {}), forward)
        want = {}
        for seq in order.get(tag, {}).values():
            for nm in seq:
                want[nm] = want.get(nm, 0) + 1
        if totals != want:
            problems.append(f"fingers per name {totals} against the drawn strips {want}")
        used = {a for r in res for a in r[:2]}
        out[tag] = dict(title=f"single Via3 at {vias[tag]}", net="AVSS", via_um=list(vias[tag]), resistors=res, wires=info["wires"],
                        narrow_polygons_as_one_node=info["narrow_polygons_as_one_node"], fingers=fingers, drains=totals, layout_net_names=names,
                        drawn_order_forward=forward, problems=problems, poly_nodes_without_resistor=sorted(set(p["poly_contacts"]) - used), **p)
    return out, dict(rail_um=list(rail), polygons={m: len(polys[m]) for m in cb.METALS}, edges=len(edges))


def check_against_cut_ss(places, cutpath):
    """the n+ contacts behind each AVSS via as the full-chip run counted them per layout cell.

    The bias block's MOS capacitors (cap_nmos, the plate on VSS) are one layout cell: the full-chip run lists all their
    units in one row, whose smallest cut is larger than one via, so a unit behind one of these vias is not in the via's
    count there. Such a plate (n+ contacts without a finger, both sides of the gate on the supply) is compared with the
    contacts of one Metal1 piece of that row instead; it is returned apart (caps: contacts found, contacts per unit)."""
    j = json.load(open(cutpath))
    want, unit = {}, None
    for row in j["nets"]["AVSS"]["rows"]:
        if row.get("group", "").startswith("eeg_bias/") and "cap_nmos" in row["group"]:
            unit = row["contacts_by_kind"].get("n+ diffusion", 0) / row["metal1_pieces"]
        for c in row.get("cut", ())[:1]:
            for tag, xy in VIAS_SS.items():
                if row["min_cut_vias"] == 1 and abs(c["x_um"] - xy[0]) < 0.01 and abs(c["y_um"] - xy[1]) < 0.01:
                    want[tag] = want.get(tag, 0) + row["contacts_by_kind"].get("n+ diffusion", 0)
    got, caps = {}, {}
    for tag, p in places.items():
        n = sum(p["source_contacts"].values())
        if n and not p["fingers"] and p["both_sides_on_supply"]:
            caps[tag] = [n, unit]
            n = 0
        if n or tag in want:
            got[tag] = n
    return got, want, caps


def caps_ok(caps):
    """every capacitor plate found behind a via is a whole number of the full-chip run's capacitor units"""
    return all(u and n >= u and abs(n / u - round(n / u)) < 1e-9 for n, u in caps.values())


def measure(ly, top, rail=RAIL, vias=VIAS, win=WINDOW, origin=ORIGIN, small=True):
    wl, wtop, box = window_layout(ly, top, win)
    dbu = wl.dbu
    l2n, R = cb.extract(wl, wtop)
    net = l2n.probe_net(R["m3"], kdb.DPoint(*rail))
    if net is None:
        raise SystemExit(f"no Metal3 net at {rail}")
    polys, edges, term, roots, _ = su.build(l2n, R, net, [], window=box)
    rail_node = ("m3", cb.Grid(polys["m3"], int(20.0 / dbu)).find(kdb.Point(int(round(rail[0] / dbu)), int(round(rail[1] / dbu)))))
    if rail_node not in roots:
        raise SystemExit("the rail does not reach the window's edge")
    out = {}
    for tag, xy in vias.items():
        res, nodes, info = network(polys, edges, roots, xy, dbu)
        p = place(wl, wtop, l2n, R, dbu, res, nodes, term)
        fl = p.pop("finger_list")
        fingers, totals, names, problems, other = name_fingers(fl, origin)
        # the small devices behind the via that are not in a mirror strip (bias_md: two W1 / L6.2 on one source column;
        # bias_su1a: W1 / L50), by size
        small_dev = {}
        for (x, y, node, netk, w, h) in other:
            key = f"W{min(w, h):g}/L{max(w, h):g}" if abs(min(w, h) - 1.0) < 0.05 else f"{w:g}x{h:g}"
            small_dev.setdefault(key, {}).setdefault(node, 0)
            small_dev[key][node] += 1
        want = {n: SCHEM_M[n] for n in totals}
        if totals != want:
            problems.append(f"fingers per name {totals} against the schematic {want}")
        out[tag] = dict(title=f"single Via3 at {xy}", net="AVDD", via_um=list(xy), resistors=res, wires=info["wires"],
                        narrow_polygons_as_one_node=info["narrow_polygons_as_one_node"], fingers=fingers, drains=totals, layout_net_names=names,
                        small_devices=small_dev, problems=problems, **p)
    return out, dict(window_um=list(win), rail_um=list(rail), polygons={m: len(polys[m]) for m in cb.METALS}, edges=len(edges))


def check_against_cut(places, cutpath):
    """the device contacts behind each via as the full-chip run counted them per layout cell"""
    j = json.load(open(cutpath))
    want = {}
    for row in j["nets"]["AVDD"]["rows"]:
        for c in row.get("cut", ())[:1]:
            for tag, xy in VIAS.items():
                if row["min_cut_vias"] == 1 and abs(c["x_um"] - xy[0]) < 0.01 and abs(c["y_um"] - xy[1]) < 0.01:
                    want[tag] = want.get(tag, 0) + row["contacts_by_kind"].get("p+ diffusion", 0)
    got = {tag: sum(p["source_contacts"].values()) for tag, p in places.items()}
    return got, want


def selftest():
    def draw(second_via=False):
        ly = kdb.Layout()
        ly.dbu = 0.001
        top = ly.create_cell("T")
        li = {n: ly.layer(*ld) for n, ld in list(sc.L.items()) + [("poly", cb.POLY)]}

        def box(layer, x1, y1, x2, y2):
            top.shapes(li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

        def via(v, x, y):
            box(v, x - 0.13, y - 0.13, x + 0.13, y + 0.13)

        # the rail (Metal3, reaches the window's left edge), one Via3 up to a short Metal4 piece, one Via3 down to a
        # Metal3 wire 0.38 um wide that runs to the left past two strips
        box("m3", -10, 100, 200, 102.4)
        box("m4", 189.81, 89.0, 190.19, 101.5), via("via3", 190.0, 101.0), via("via3", 190.0, 90.0)
        if second_via:
            via("via3", 150.0, 101.0), box("m4", 149.81, 89.0, 150.19, 101.5), via("via3", 150.0, 90.0)
        box("m3", 100.0, 89.81, 191.0, 90.19)
        box("nwell", 90, 20, 200, 80)
        for k, xs in enumerate((180.0, 110.0)):          # strip k: a Metal2 strap 0.5 um wide down from the wire
            box("m2", xs - 0.25, 30, xs + 0.25, 90.5), via("via2", xs, 90.0)
            for j, ys in enumerate((70.0, 40.0)):        # two source columns per strip, Metal1, one finger pair each
                box("m1", xs - 3, ys - 0.3, xs + 3, ys + 0.3), via("via1", xs, ys)
                box("comp", xs - 2.5, ys - 6, xs + 2.5, ys + 6), box("pplus", xs - 2.7, ys - 6.2, xs + 2.7, ys + 6.2)
                box("contact", xs - 0.11, ys - 0.11, xs + 0.11, ys + 0.11)
                for sgn in (-1, 1):
                    yg = ys + sgn * 2.5
                    box("poly", xs - 3, yg - 2.0, xs + 3, yg + 2.0)
                    yd = ys + sgn * 5.2
                    box("contact", xs - 0.11, yd - 0.11, xs + 0.11, yd + 0.11)
                    box("m1", xs - 3, yd - 0.3, xs + 3 + (2 if (k, j, sgn) == (0, 0, 1) else 0), yd + 0.3)
        return ly, top

    ly, top = draw()
    wl, wtop, box = window_layout(ly, top, (-5.0, 0.0, 210.0, 110.0))
    l2n, R = cb.extract(wl, wtop)
    net = l2n.probe_net(R["m3"], kdb.DPoint(50.0, 101.0))
    polys, edges, term, roots, _ = su.build(l2n, R, net, [], window=box)
    res, nodes, info = network(polys, edges, roots, (190.0, 101.0), wl.dbu)
    p = place(wl, wtop, l2n, R, wl.dbu, res, nodes, term)
    wires = sorted((r[3], r[4]) for r in res if r[2] == "wire")
    nvia = sorted(r[3] for r in res if r[2] == "via")
    per_node = sorted(sum(1 for f in p["finger_list"] if f[2] == n) for n in {f[2] for f in p["finger_list"]})
    got = (wires, nvia, per_node, sum(p["source_contacts"].values()), p["nodes_without_resistor"])
    # by hand: Metal4 piece (101.0 - 90.0) / 0.38 = 28.9474 squares; the Metal3 wire between the taps at x = 110, 180, 190:
    # 70 / 0.38 = 184.2105 and 10 / 0.38 = 26.3158; each Metal2 strap between its taps at y = 40, 70, 90: 30 / 0.5 = 60 and
    # 20 / 0.5 = 40; vias: 2 Via3, 2 Via2, 4 Via1; four source columns with two fingers each, four source contacts
    exp = ([("m2", 40.0), ("m2", 40.0), ("m2", 60.0), ("m2", 60.0), ("m3", 26.3158), ("m3", 184.2105), ("m4", 28.9474)], [1] * 8, [2, 2, 2, 2], 4, [])
    print("got     ", got)
    print("expected", exp)
    ok = got == exp
    # the fault: a second via from the rail to the wire -> the first via is not a single feed any more
    ly2, top2 = draw(second_via=True)
    wl2, wtop2, box2 = window_layout(ly2, top2, (-5.0, 0.0, 210.0, 110.0))
    l2n2, R2 = cb.extract(wl2, wtop2)
    polys2, edges2, term2, roots2, _ = su.build(l2n2, R2, l2n2.probe_net(R2["m3"], kdb.DPoint(50.0, 101.0)), [], window=box2)
    try:
        network(polys2, edges2, roots2, (190.0, 101.0), wl2.dbu)
        refused = False
    except SystemExit as e:
        refused = "both sides" in str(e)
    print("a second via from the rail:", "refused" if refused else "NOT refused")
    # the naming: the generator's strips, fingers at their drawn places -> every name with its multiplier; one strip's
    # fingers shifted by a pair -> a problem is reported
    seqs = strips()
    fl, nets = [], {}
    for k, seq in enumerate(seqs):
        for j in range(2 * len(seq)):
            nm = seq[j // 2]
            fl.append((ORIGIN[0] - (PITCH * k + 7.0), ORIGIN[1] + 5.0 + 4.6 * j, f"n{k}_{(j + 1) // 2}", ("c", nets.setdefault(nm, len(nets))), 10.0, 4.0))
    fingers, totals, names, problems, other = name_fingers(fl)
    ok_names = totals == SCHEM_M and not problems and not other and sorted(names.values()) == sorted(SCHEM_M)
    bad = [f if not (f[2].startswith("n3_")) else (f[0], f[1], f[2], ("c", (f[3][1] + 1) % len(nets)), f[4], f[5]) for f in fl]
    _, _, _, problems2, _ = name_fingers(bad)
    print("names from the generator's order:", "ok" if ok_names else f"FAILED {totals} {problems}", "| a strip with other nets:", "reported" if problems2 else "NOT reported")
    ok = ok and refused and ok_names and bool(problems2)
    # the AVSS side's naming: fingers at their drawn places (the strip along y); the same strip drawn downwards; a strip
    # whose list fits both ways takes the given direction and is refused without one; a finger on another net is reported
    def strip(seq, size, down=False, x0=0.0):
        nets = {}
        fl = []
        for j, nm in enumerate(seq[::-1] if down else seq):
            fl.append((x0, 10.0 + 2.5 * j, f"c{(j + 1) // 2}", ("c", nets.setdefault(nm, 100 + len(nets) + int(x0))), size[0], size[1]))
        return fl
    o1, o2 = ORDER_SS["nl1"], ORDER_SS["nl2a"]
    f1, t1, _, p1, d1 = name_fingers_ss(strip(o1[(10.0, 1.0)], (10.0, 1.0)), o1)
    f1d, t1d, _, p1d, d1d = name_fingers_ss(strip(o1[(10.0, 1.0)], (10.0, 1.0), down=True), o1)
    fl2 = strip(o2[(10.0, 2.0)], (10.0, 2.0)) + strip(o2[(2.0, 1.0)], (2.0, 1.0), x0=50.0) + strip(o2[(1.0, 20.0)], (1.0, 20.0), x0=80.0)
    _, t2, n2, p2, _ = name_fingers_ss(fl2, o2, True)
    _, t2r, n2r, p2r, _ = name_fingers_ss(fl2, o2, False)
    _, _, _, p2n, _ = name_fingers_ss(fl2, o2, None)
    bad = list(fl2)
    bad[3] = bad[3][:3] + (("c", 999),) + bad[3][4:]
    _, _, _, p2b, _ = name_fingers_ss(bad, o2, True)
    ok_ss = (t1 == {"SB": 1, "NT": 10, "NA1": 6} and not p1 and d1 is True and t1d == t1 and not p1d and d1d is False and f1["c0"] == {"SB": 1}
             and t2 == {"ND": 8, "BLP": 8, "GP": 1, "ND2": 1, "IDP": 1} and not p2 and not p2r and sorted(n2.values()) == sorted(n2r.values())
             and [n2[k] for k in sorted(n2)] != [n2r[k] for k in sorted(n2r)] and bool(p2n) and bool(p2b))
    print("AVSS names from the drawn order:", "ok" if ok_ss else f"FAILED {t1} {p1} {d1} {t1d} {p1d} {d1d} {t2} {p2} {p2r} {p2n} {p2b}")
    ok = ok and ok_ss
    # the capacitor plate against the full-chip run's row: a whole unit is accepted, a part of one and a missing row are not
    import tempfile
    rows = [dict(group="eeg_bias/bias_mcn/cap_nmos$1", contacts_by_kind={"n+ diffusion": 3440}, metal1_pieces=20, min_cut_vias=11, cut=[]),
            dict(group="eeg_bias/bias_rdiv", contacts_by_kind={"Poly2": 2}, metal1_pieces=1, min_cut_vias=1, cut=[dict(x_um=VIAS_SS["rdiv"][0], y_um=VIAS_SS["rdiv"][1])]),
            dict(group="eeg_bias/bias_nl1", contacts_by_kind={"n+ diffusion": 90}, metal1_pieces=1, min_cut_vias=1, cut=[dict(x_um=VIAS_SS["nl1"][0], y_um=VIAS_SS["nl1"][1])])]
    pl = lambda n, fing, both: dict(source_contacts={"a": n} if n else {}, fingers=fing, both_sides_on_supply=both)  # noqa: E731
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "cut.json")
        json.dump(dict(nets=dict(AVSS=dict(rows=rows))), open(f, "w"))
        g1, w1, c1 = check_against_cut_ss(dict(rdiv=pl(172, {}, 1), nl1=pl(90, {"NT": [1]}, 0)), f)
        g2, w2, c2 = check_against_cut_ss(dict(rdiv=pl(100, {}, 1), nl1=pl(90, {"NT": [1]}, 0)), f)
        g3, w3, c3 = check_against_cut_ss(dict(rdiv=pl(172, {"X": [1]}, 0), nl1=pl(90, {"NT": [1]}, 0)), f)
        json.dump(dict(nets=dict(AVSS=dict(rows=rows[1:]))), open(f, "w"))
        g4, w4, c4 = check_against_cut_ss(dict(rdiv=pl(172, {}, 1), nl1=pl(90, {"NT": [1]}, 0)), f)
    ok_cap = (g1 == w1 == {"rdiv": 0, "nl1": 90} and caps_ok(c1) and c1 == {"rdiv": [172, 172.0]} and g2 == w2 and not caps_ok(c2)
              and g3 != w3 and not c3 and not caps_ok(c4))
    print("capacitor plates against the full-chip run:", "ok" if ok_cap else f"FAILED {g1} {w1} {c1} {c2} {g3} {w3} {c3} {c4}")
    ok = ok and ok_cap
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


def main():
    path, cutpath, outpath = sys.argv[1:4]
    ly = kdb.Layout()
    ly.read(path)
    places, info = measure(ly, ly.top_cell())
    got, want = check_against_cut(places, cutpath)
    pss, info_ss = measure_ss(ly, ly.top_cell())
    got_ss, want_ss, caps_ss = check_against_cut_ss(pss, cutpath)
    res = dict(input=path, rvia_ohm=list(su.RVIA_OHM), rsq_ohm={k: list(v) for k, v in su.RSQ_OHM.items()}, window=info, window_avss=info_ss,
               source_contacts_behind=got, source_contacts_behind_full_chip_run=want, source_contacts_behind_avss=got_ss,
               source_contacts_behind_avss_full_chip_run=want_ss, capacitor_plate_contacts_behind_avss=caps_ss,
               places={f"AVDD bias via {k}": v for k, v in places.items()} | {f"AVSS bias via {k}": v for k, v in pss.items()})
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    for k, p in places.items():
        print(f"via {k} {p['via_um']}: resistors {len(p['resistors'])} | wires {[(w['layer'], w['width_um'], w['length_um'], w['taps'], w['squares_between_taps']) for w in p['wires']]}")
        print(f"   source contacts {sum(p['source_contacts'].values())} on {len(p['source_contacts'])} nodes | taps {sum(p['tap_contacts'].values())} | drains {p['drains']} | small {p['small_devices']}")
        print(f"   both sides on the supply {p['both_sides_on_supply']} | nodes without a resistor {p['nodes_without_resistor']} | narrow polygons taken as one node {len(p['narrow_polygons_as_one_node'])} | problems {p['problems']}")
    print("source contacts behind the vias:", got, "| the full-chip run:", want, "|", "equal" if got == want else "DIFFERENT")
    for k, p in pss.items():
        print(f"AVSS via {k} {p['via_um']}: resistors {len(p['resistors'])} | wires {[(w['layer'], w['width_um'], w['length_um'], w['taps'], w['squares_between_taps']) for w in p['wires']]}")
        print(f"   n+ source contacts {sum(p['source_contacts'].values())} on {len(p['source_contacts'])} nodes | substrate taps {sum(p['tap_contacts'].values())} on {len(p['tap_contacts'])} | "
              f"Poly2 contacts {p['poly_contacts']} | fingers by drain {p['drains']} | both sides on the supply {p['both_sides_on_supply']}")
        print(f"   nodes without a resistor {p['nodes_without_resistor']} {p['poly_nodes_without_resistor']} | narrow polygons taken as one node {len(p['narrow_polygons_as_one_node'])} | "
              f"drawn order forward {p['drawn_order_forward']} | problems {p['problems']}")
    print("n+ contacts behind the AVSS vias:", got_ss, "| the full-chip run:", want_ss, "|", "equal" if got_ss == want_ss else "DIFFERENT")
    print("MOS capacitor plates behind the AVSS vias (n+ contacts found, contacts of one unit in the full-chip run's capacitor row):", caps_ss, "|",
          "whole units" if caps_ok(caps_ss) else "DIFFERENT")
    print("SUPPLY_LADDER_BIAS_DONE", outpath)
    return 0 if got == want and got_ss == want_ss and caps_ok(caps_ss) and not any(p["problems"] for p in list(places.values()) + list(pss.values())) else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else main())
