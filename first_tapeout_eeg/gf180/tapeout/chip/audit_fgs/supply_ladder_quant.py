#!/usr/bin/env python3
"""The DVDD network of the quantizer's 31 comparators (12/12, FGS audit, item B6, round 9; input of
gf180/tapeout/pex/supply_r_qtree.py).

cut_bridges.py found that every p+ contact of the 31 comparators (2,356) and of the strobe driver (48) takes DVDD
through one Via3 at (2787.04, 1747.64), then one Via3 per row of comparators and one per comparator. Round 8 put one
resistor in series with the whole DVDD pin (15 / 45 ohm: one / three vias) and did not count the wires. This script
writes the network itself, as supply_ladder_bias.py does for the bias block:
  - every via a resistor (1 / number in parallel);
  - every rectangular polygon at most WIRE_W wide and at least WIRE_L long a wire cut at its vias (the Metal3 trunk
    behind the first via, each comparator's own Metal3 wire);
  - every long thin polygon that is not such a rectangle (STRIP_W, STRIP_L: the two Metal4 row buses, 1.0 um wide over
    the comparators and 0.38 um wide from there to the trunk) a strip cut at its vias, its squares between two vias
    summed over the pieces of constant width (exact for a rectilinear polygon);
  - every other polygon one node (its own resistance left out: the network is a lower bound).
Per comparator (eeg_qcmp instance, numbered as quant_lay.py places them: row 0 U0..U15 from the west, row 1 U16..U30)
it gives the groups of devices behind each tap of the comparator's wire: the node the group hangs on (the first
polygon behind the tap's via), its p+ contacts and its transistor fingers by gate size. supply_r_qtree.py finds the
devices in the extracted netlist by their nets (the StrongARM latch's PMOS and the logic's) and checks the finger
counts by size against these. The strobe driver's branch (behind a tap of the trunk) is given in the same way.

Checks (the exit code): the p+ contacts behind the first via equal cut_bridges_digital.json's worst bridge (2,404);
each comparator has 76 of them on exactly two taps, the same number per tap in all 31; the groups show the same
finger sizes in all 31 (the finger count is the largest over the instances: see measure()); every comparator instance
holds exactly one wire; no node is left without a resistor.

Self-test (--selftest): a drawn layout (a feed, one via, a trunk, a bus of two widths, two unit wires with two groups
each) must give the drawn squares and groups; a bus piece's squares against a hand value; a second via at the feed
must be refused.

usage: gf180/tools/venv310/bin/python -I supply_ladder_quant.py CHIP.gds CUT_BRIDGES_DIGITAL.json OUT.json
       gf180/tools/venv310/bin/python -I supply_ladder_quant.py --selftest
"""
import collections
import json
import os
import sys

import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_bridges as cb           # noqa: E402
import soft_connect as sc          # noqa: E402
import supply_cut as su            # noqa: E402
import supply_ladder as sl         # noqa: E402
import supply_ladder_bias as slb   # noqa: E402

WINDOW = (2285.0, 1575.0, 2800.0, 1995.0)   # um, around eeg_quantizer (placed r0 at (2292.4, 1584.08)); the DVDD feed crosses its east edge
VIA = (2787.04, 1747.64)                    # the single Via3 behind which all comparators sit (cut_bridges_digital.json)
WIRE_W, WIRE_L = 0.6, 5.0                   # um: as supply_ladder_bias.py
STRIP_W, STRIP_L = 1.2, 50.0                # um: a polygon whose box is this thin and this long, and that is not a wire
UNIT, QUANT = "eeg_qcmp", "eeg_quantizer"
N_UNIT, PER_UNIT = 31, 76


def is_wire(p, dbu):
    b = p.bbox()
    w, ln = min(b.width(), b.height()) * dbu, max(b.width(), b.height()) * dbu
    return p.area() >= 0.98 * b.area() and w <= WIRE_W and ln >= WIRE_L


def is_strip(p, dbu):
    b = p.bbox()
    w, ln = min(b.width(), b.height()) * dbu, max(b.width(), b.height()) * dbu
    return not is_wire(p, dbu) and w <= STRIP_W and ln >= STRIP_L and p.holes() == 0


def squares(p, t1, t2, horiz, dbu):
    """squares of the polygon between the positions t1 < t2 (um) along its long axis: the sum over the pieces of
    constant width (between the polygon's vertices) of length / width, the width of a piece = its area / its length"""
    a, b = int(round(t1 / dbu)), int(round(t2 / dbu))
    assert a < b
    bb = p.bbox()
    cuts = sorted({a, b} | {(pt.x if horiz else pt.y) for pt in p.each_point_hull() if a < (pt.x if horiz else pt.y) < b})
    reg = kdb.Region(p)
    sq = 0.0
    for c1, c2 in zip(cuts, cuts[1:]):
        box = kdb.Box(c1, bb.bottom, c2, bb.top) if horiz else kdb.Box(bb.left, c1, bb.right, c2)
        area = (reg & kdb.Region(box)).area()
        if area <= 0:
            raise SystemExit(f"a gap in the polygon between {c1 * dbu} and {c2 * dbu}")
        sq += (c2 - c1) ** 2 / area
    return sq


def network(polys, edges, roots, xy, dbu):
    """supply_ladder_bias.network with the strips: (resistors, {graph node: network node or None for a wire / strip},
    {wire or strip graph node: {tap position: node name}}, info)"""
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
        raise SystemExit(f"the via at {xy} is not fed from the window's edge")
    if far in padside:
        raise SystemExit(f"the feed reaches both sides of the via at {xy}")
    behind = sl.reach(nb, [far])
    wires = {n for n in behind if n[0] != "m1" and is_wire(polys[n[0]][n[1]], dbu)}
    strips = {n for n in behind if n[0] != "m1" and is_strip(polys[n[0]][n[1]], dbu)}
    lines = wires | strips
    horiz = {n: polys[n[0]][n[1]].bbox().width() >= polys[n[0]][n[1]].bbox().height() for n in lines}

    def pos(n, e):
        c = e[2].center()
        return round((c.x if horiz[n] else c.y) * dbu, 3)

    def tapname(n, t):
        return f"{n[0]}_{n[1]}_at_{t:.3f}".replace(".", "p")

    def node(n, e):
        return "IN" if n == near else tapname(n, pos(n, e)) if n in lines else sl.name_of(n)

    res, taps = [], {n: set() for n in lines}
    for (u, v), e in edges.items():
        if (u in behind or u == near) and (v in behind or v == near) and (u in behind or v in behind):
            c = e[2].center()
            res.append([node(u, e), node(v, e), "via", e[0], e[1], round(c.x * dbu, 3), round(c.y * dbu, 3)])
            for n in (u, v):
                if n in lines:
                    taps[n].add(pos(n, e))
    winfo = []
    for n in sorted(lines):
        p = polys[n[0]][n[1]]
        bb = p.bbox()
        t = sorted(taps[n])
        tot = 0.0
        for t1, t2 in zip(t, t[1:]):
            sq = squares(p, t1, t2, horiz[n], dbu)
            tot += sq
            res.append([tapname(n, t1), tapname(n, t2), "wire", n[0], round(sq, 4)])
        winfo.append(dict(node=sl.name_of(n), kind="wire" if n in wires else "strip", layer=n[0], horizontal=horiz[n],
                          width_um=round(min(bb.width(), bb.height()) * dbu, 3), length_um=round(max(bb.width(), bb.height()) * dbu, 2), taps=len(t),
                          squares_between_taps=round(tot, 2), box_um=[round(q * dbu, 2) for q in (bb.left, bb.bottom, bb.right, bb.top)]))
    left = []
    for n in sorted(behind - lines):
        p = polys[n[0]][n[1]]
        bb = p.bbox()
        if n[0] != "m1" and max(bb.width(), bb.height()) * dbu >= WIRE_L and 2 * p.area() / p.perimeter() * dbu <= WIRE_W:
            left.append(dict(node=sl.name_of(n), layer=n[0], mean_width_um=round(2 * p.area() / p.perimeter() * dbu, 3), box_um=[round(q * dbu, 2) for q in (bb.left, bb.bottom, bb.right, bb.top)],
                             points=p.num_points()))
    return res, {n: (None if n in lines else sl.name_of(n)) for n in behind}, {n: {t: tapname(n, t) for t in taps[n]} for n in lines}, dict(via_um=list(xy), wires=winfo, narrow_polygons_as_one_node=left)


def groups(res, src, fl, line_taps):
    """{tap node: (the node behind the tap's via, p+ contacts, {finger size: n}, nodes)} for every tap of a wire whose
    via leads to device contacts without passing a wire or strip again (the leaves of the tree)"""
    nb = collections.defaultdict(set)
    for r in res:
        nb[r[0]].add(r[1])
        nb[r[1]].add(r[0])
    out = {}
    alltaps = set().union(*line_taps) if line_taps else set()
    for taps in line_taps:
        own = set(taps)
        for t in sorted(own):
            for o in sorted(nb[t] - own):
                seen, todo = {o}, [o]
                while todo:
                    u = todo.pop()
                    for v in nb[u]:
                        if v not in seen and v not in own:
                            seen.add(v)
                            todo.append(v)
                if "IN" in seen or seen & alltaps:          # the feed's side, or a branch that holds further wires (a row, a whole comparator)
                    continue
                n = sum(src.get(x, 0) for x in seen)
                if n:
                    f = collections.Counter(f"W{max(q[4], q[5]):g}/L{min(q[4], q[5]):g}" for q in fl if q[2] in seen)
                    assert t not in out, t
                    out[t] = dict(node=o, contacts=n, fingers=dict(sorted(f.items())), nodes=len(seen))
    return out


def unit_boxes(ly, top):
    """the comparator instances' boxes in the top cell's coordinates, numbered as quant_lay.py places them (row 0 the
    lower one in the block, 16 units from the west; row 1 above, 15 units), and the block's transformation"""
    q, u = ly.cell(QUANT), ly.cell(UNIT)
    if q is None or u is None:
        raise SystemExit(f"no cell {QUANT} / {UNIT}")
    called = {c.cell_index(): set(c.called_cells()) for c in ly.each_cell()}

    def paths(cell, trans, depth, out):
        for inst in cell.each_inst():
            c = ly.cell(inst.cell_index)
            t = trans * inst.dcplx_trans
            if c.cell_index() == q.cell_index():
                out.append(t)
            elif depth < 8 and q.cell_index() in called[c.cell_index()]:
                paths(c, t, depth + 1, out)
        return out

    ts = paths(top, kdb.DCplxTrans(), 0, [])
    if len(ts) != 1:
        raise SystemExit(f"{len(ts)} instances of {QUANT}")
    if ts[0].is_mirror() or abs(ts[0].angle) > 1e-9 or abs(ts[0].mag - 1) > 1e-9:
        raise SystemExit(f"{QUANT} is not placed r0: {ts[0]}")          # the numbering below reads the rows in the block's own directions
    loc = sorted(((i.dcplx_trans * u.dbbox()) for i in q.each_inst() if i.cell_index == u.cell_index()), key=lambda b: (round(b.bottom, 3), round(b.left, 3)))
    if len(loc) != N_UNIT:
        raise SystemExit(f"{len(loc)} instances of {UNIT}")
    rows = sorted({round(b.bottom, 3) for b in loc})
    n0 = sum(1 for b in loc if round(b.bottom, 3) == rows[0])
    if len(rows) != 2 or n0 != 16:
        raise SystemExit(f"rows {rows}, {n0} units in the lower one")
    return [ts[0] * b for b in loc], str(ts[0])


def measure(ly, top, via=VIA, win=WINDOW, boxes=None):
    wl, wtop, box = slb.window_layout(ly, top, win)
    dbu = wl.dbu
    l2n, R = cb.extract(wl, wtop)
    net = l2n.probe_net(R["m4"], kdb.DPoint(*via)) or l2n.probe_net(R["m3"], kdb.DPoint(*via))
    if net is None:
        raise SystemExit(f"no net at {via}")
    polys, edges, term, roots, _ = su.build(l2n, R, net, [], window=box)
    res, nodes, taps, info = network(polys, edges, roots, via, dbu)
    p = slb.place(wl, wtop, l2n, R, dbu, res, nodes, term)
    fl = p.pop("finger_list")
    grp = groups(res, p["source_contacts"], fl, [set(t.values()) for t in taps.values()])
    problems = []
    units = []
    lines = {n: polys[n[0]][n[1]].bbox() for n in taps}
    for e, b in enumerate(boxes or []):
        inside = [n for n, bb in lines.items() if n[0] == "m3" and b.contains(kdb.DPoint(bb.center().x * dbu, bb.center().y * dbu)) and bb.height() > bb.width()]
        if len(inside) != 1:
            problems.append(f"U{e}: {len(inside)} wires inside the instance")
            continue
        n = inside[0]
        mine = {t: grp[name] | dict(tap=name, at_um=t) for t, name in sorted(taps[n].items()) if name in grp}
        feed = [(t, name) for t, name in taps[n].items() if name not in grp]
        if len(mine) != 2 or len(feed) != 1 or sum(g["contacts"] for g in mine.values()) != PER_UNIT:
            problems.append(f"U{e}: {len(mine)} groups, {len(feed)} feeds, {sum(g['contacts'] for g in mine.values())} contacts")
            continue
        order = sorted(mine.values(), key=lambda g: abs(g["at_um"] - feed[0][0]))            # the group nearer to the bus first
        units.append(dict(unit=e, wire=sl.name_of(n), x_um=round(lines[n].center().x * dbu, 3), row=0 if e < 16 else 1, feed_tap=feed[0][1], near=order[0], far=order[1]))
    fmax = {}
    if boxes:
        # The p+ contacts per group are exact and must be the same in all 31 (one cell, 31 instances). The finger search
        # (supply_ladder.find_fingers' rule: a gate with a contact of the network within 1.5 um on one side and a contact of
        # another net on the other) takes the first contact it meets on each side, so next to a neighbouring device it
        # misses a finger in some instances, and it counts both gates of a two-gate stack (the NOR gates' series PMOS)
        # as fingers on the supply. The largest count over the instances is kept; no instance may show a size the others lack.
        sig = {(u["near"]["contacts"], u["far"]["contacts"]) for u in units}
        if len(units) != N_UNIT or len(sig) != 1:
            problems.append(f"{len(units)} units read, {len(sig)} different contact counts")
        for k in ("near", "far"):
            sizes = {tuple(sorted(u[k]["fingers"])) for u in units}
            if len(sizes) != 1:
                problems.append(f"{k}: different finger sizes {sorted(sizes)}")
            fmax[k] = {q: max(u[k]["fingers"].get(q, 0) for u in units) for q in sorted({q for u in units for q in u[k]["fingers"]})}
    unit_taps = {u[k]["tap"] for u in units for k in ("near", "far")}
    others = {t: g for t, g in grp.items() if t not in unit_taps}
    used = {a for r in res for a in r[:2]}
    return dict(title=f"single Via3 at {via}", net="DVDD", via_um=list(via), resistors=[r[:5] if r[2] == "wire" else r[:4] for r in res],
                vias=[dict(a=r[0], b=r[1], n=r[3], level=r[4], x_um=r[5], y_um=r[6]) for r in res if r[2] == "via"],
                wires=info["wires"], narrow_polygons_as_one_node=info["narrow_polygons_as_one_node"], units=units, other_groups=others, group_fingers_max=fmax,
                units_with_all_fingers=sum(1 for u in units if all(u[k]["fingers"] == fmax[k] for k in ("near", "far"))) if fmax else 0,
                source_contacts_total=sum(p["source_contacts"].values()), tap_contacts_total=sum(p["tap_contacts"].values()),
                both_sides_on_supply=p["both_sides_on_supply"], nodes_without_resistor=p["nodes_without_resistor"], problems=problems,
                all_nodes=sorted(used)), dict(window_um=list(win), polygons={m: len(polys[m]) for m in cb.METALS}, edges=len(edges))


def path_r(place, rvia, rsq, node):
    """the resistance from IN to a node with every other node open (numpy; the tree's path resistance)"""
    import numpy as np
    names = sorted({a for r in place["resistors"] for a in r[:2]})
    ix = {n: i for i, n in enumerate(names)}
    g = np.zeros((len(names), len(names)))
    for r in place["resistors"]:
        ohm = rvia / r[3] if r[2] == "via" else rsq * r[4]
        i, j = ix[r[0]], ix[r[1]]
        g[i, i] += 1 / ohm
        g[j, j] += 1 / ohm
        g[i, j] -= 1 / ohm
        g[j, i] -= 1 / ohm
    keep = [i for n, i in ix.items() if n != "IN"]
    cur = np.zeros(len(names))
    cur[ix[node]] = 1.0
    v = np.linalg.solve(g[np.ix_(keep, keep)], cur[keep])
    return float(v[keep.index(ix[node])])


def drops(place, rvia, rsq, load):
    """{node: drop in V} for the currents load = {node: A} drawn at the nodes (the network solved with IN at 0)"""
    import numpy as np
    names = sorted({a for r in place["resistors"] for a in r[:2]})
    ix = {n: i for i, n in enumerate(names)}
    g = np.zeros((len(names), len(names)))
    for r in place["resistors"]:
        ohm = rvia / r[3] if r[2] == "via" else rsq * r[4]
        i, j = ix[r[0]], ix[r[1]]
        g[i, i] += 1 / ohm
        g[j, j] += 1 / ohm
        g[i, j] -= 1 / ohm
        g[j, i] -= 1 / ohm
    keep = [i for n, i in ix.items() if n != "IN"]
    cur = np.zeros(len(names))
    for n, a in load.items():
        cur[ix[n]] += a
    v = np.linalg.solve(g[np.ix_(keep, keep)], cur[keep])
    return {names[i]: float(x) for i, x in zip(keep, v)}


def summary(place, rvia_ohm, rsq_ohm):
    out = {}
    for k, tag in ((0, "nominal"), (1, "high")):
        rv, rs = rvia_ohm[k], rsq_ohm["m3"][k]
        assert rsq_ohm["m4"][k] == rs and rsq_ohm["m2"][k] == rs
        pr = {u["unit"]: (path_r(place, rv, rs, u["near"]["node"]), path_r(place, rv, rs, u["far"]["node"])) for u in place["units"]}
        # equal currents in all comparators (1 A in total, split by the groups' p+ contacts): the drop per unit current = an equivalent series resistance
        load = {}
        for u in place["units"]:
            for g in (u["near"], u["far"]):
                load[g["node"]] = load.get(g["node"], 0.0) + g["contacts"] / (PER_UNIT * len(place["units"]))
        d = drops(place, rv, rs, load)
        eq = {u["unit"]: (d[u["near"]["node"]], d[u["far"]["node"]]) for u in place["units"]}
        out[tag] = dict(rvia_ohm=rv, rsq_ohm=rs, path_ohm_near=[round(pr[e][0], 3) for e in sorted(pr)], path_ohm_far=[round(pr[e][1], 3) for e in sorted(pr)],
                        equal_current_ohm_near=[round(eq[e][0], 3) for e in sorted(eq)], equal_current_ohm_far=[round(eq[e][1], 3) for e in sorted(eq)],
                        path_ohm_range=[round(min(min(v) for v in pr.values()), 2), round(max(max(v) for v in pr.values()), 2)],
                        equal_current_ohm_range=[round(min(min(v) for v in eq.values()), 2), round(max(max(v) for v in eq.values()), 2)])
    return out


def selftest():
    ly = kdb.Layout()
    ly.dbu = 0.005
    top = ly.create_cell("T")
    L = {k: ly.layer(*v) for k, v in sc.L.items()}
    poly = ly.layer(*cb.POLY)

    def box(layer, x1, y1, x2, y2):
        top.shapes(L[layer] if layer != "poly" else poly).insert(kdb.DBox(x1, y1, x2, y2))

    def via(layer, x, y, s=0.26):
        box(layer, x - s / 2, y - s / 2, x + s / 2, y + s / 2)

    # the feed on Metal4 from the window's east edge, one Via3 to the Metal3 trunk (0.4 wide, vertical)
    box("m4", 195.0, 49.0, 210.0, 51.0)
    box("m3", 199.8, 0.0, 200.2, 100.0)
    via("via3", 200.0, 50.0)
    # the bus on Metal4 at y = 2: 1.0 wide from x = 10 to 110, 0.4 wide from 110 to 200.2; joined to the trunk by a Via3 at (200, 2)
    top.shapes(L["m4"]).insert(kdb.DPolygon([kdb.DPoint(10, 1.5), kdb.DPoint(10, 2.5), kdb.DPoint(110, 2.5), kdb.DPoint(110, 2.2), kdb.DPoint(200.2, 2.2), kdb.DPoint(200.2, 1.8),
                                                 kdb.DPoint(110, 1.8), kdb.DPoint(110, 1.5)]))
    via("via3", 200.0, 2.0)
    # two unit wires on Metal3 (0.4 wide, vertical, x = 20 and x = 60), each a Via3 to the bus and two Via2 to Metal2 pads with a PMOS each
    for x in (20.0, 60.0):
        box("m3", x - 0.2, 1.6, x + 0.2, 42.0)
        via("via3", x, 2.0)
        for y, nf in ((22.0, 1), (40.0, 2)):
            box("m2", x - 1.0, y - 0.5, x + 4.2, y + 0.5)
            via("via2", x, y)
            box("nwell", x - 2.0, y - 4.0, x + 7.0, y + 4.0)
            for k in range(nf):
                x0 = x + 1.0 + 3.0 * k                                               # apart: a gate's contact search must not reach the neighbour's drain
                box("comp", x0 - 0.6, y - 2.0, x0 + 1.4, y + 2.0)
                box("pplus", x0 - 0.8, y - 2.2, x0 + 1.6, y + 2.2)
                box("poly", x0 + 0.26, y - 2.4, x0 + 0.54, y + 2.4)                   # the gate: 0.28 x 4
                box("m1", x0 - 0.5, y - 1.8, x0 + 0.1, y + 1.8)                   # the source column, on the network
                box("contact", x0 - 0.31, y - 1.0, x0 - 0.09, y - 0.78)
                box("contact", x0 - 0.31, y + 0.78, x0 - 0.09, y + 1.0)
                via("via1", x0 - 0.2, y)
                box("m2", x0 - 0.5, y - 0.5, x0 + 0.1, y + 0.5)
                box("m1", x0 + 0.7, y - 1.8, x0 + 1.3, y + 1.8)                   # the drain column, another net
                box("contact", x0 + 0.89, y - 0.11, x0 + 1.11, y + 0.11)
    place, _ = measure(ly, top, via=(200.0, 50.0), win=(0.0, -5.0, 205.0, 105.0))
    ok = True
    wires = {w["node"]: w for w in place["wires"]}
    strip = [w for w in place["wires"] if w["kind"] == "strip"]
    ok &= len(strip) == 1 and abs(strip[0]["squares_between_taps"] - (40 + 50 + (200 - 110) / 0.4)) < 0.01           # 20 -> 60 -> 110 at 1.0 wide, 110 -> 200 at 0.4
    trunk = [w for w in place["wires"] if w["kind"] == "wire" and w["length_um"] > 90]
    ok &= len(trunk) == 1 and abs(trunk[0]["squares_between_taps"] - 48 / 0.4) < 0.01
    cols = [w for w in place["wires"] if w["kind"] == "wire" and w["length_um"] < 90]
    ok &= len(cols) == 2 and all(abs(w["squares_between_taps"] - 38 / 0.4) < 0.01 for w in cols)
    grp = place["other_groups"]
    ok &= len(grp) == 4 and sorted(g["contacts"] for g in grp.values()) == [2, 2, 4, 4] and sorted(sum(g["fingers"].values()) for g in grp.values()) == [1, 1, 2, 2]
    ok &= all(set(g["fingers"]) == {"W4/L0.28"} for g in grp.values()) and place["source_contacts_total"] == 12 and not place["nodes_without_resistor"]
    # path resistance to the far group of the unit at x = 20: via + trunk 120 sq + via + bus 315 sq + via + unit wire 95 sq + via2
    v20 = next(v for v in place["vias"] if abs(v["x_um"] - 20.0) < 0.01 and abs(v["y_um"] - 40.0) < 0.01)
    far20 = grp[v20["a"] if v20["a"] in grp else v20["b"]]["node"]
    want = 4 * 4.5 + (120 + 315 + 95) * 0.09
    got = path_r(place, 4.5, 0.09, far20)
    ok &= abs(got - want) < 0.01
    d = drops(place, 4.5, 0.09, {far20: 1e-3})
    ok &= abs(d[far20] - want * 1e-3) < 1e-8
    sq = squares(kdb.Polygon([kdb.Point(0, 0), kdb.Point(0, 200), kdb.Point(20000, 200), kdb.Point(20000, 140), kdb.Point(30000, 140), kdb.Point(30000, 60), kdb.Point(20000, 60),
                              kdb.Point(20000, 0)]), 5.0, 28.0, True, 0.001)
    ok &= abs(sq - (15 / 0.2 + 8 / 0.08)) < 1e-6
    # a second via at the feed: refused
    via("via3", 199.9, 50.6)
    refused = False
    try:
        measure(ly, top, via=(200.0, 50.0), win=(0.0, -5.0, 205.0, 105.0))
    except SystemExit:
        refused = True
    ok &= refused
    print("SELFTEST", "ok" if ok else "FAILED", dict(strip=strip[0]["squares_between_taps"] if strip else None, trunk=trunk[0]["squares_between_taps"] if trunk else None,
                                                     groups=sorted((g["contacts"], sum(g["fingers"].values())) for g in grp.values()), path=round(got, 3), want=round(want, 3), refused=refused))
    return 0 if ok else 1


def main():
    path, cutpath, outpath = sys.argv[1:4]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    boxes, trans = unit_boxes(ly, top)
    place, info = measure(ly, top, boxes=boxes)
    cut = json.load(open(cutpath))
    worst = next(w for w in cut["nets"]["DVDD inside the window"]["worst"] if abs(w["vias"][0][1] - VIA[0]) < 0.01 and abs(w["vias"][0][2] - VIA[1]) < 0.01)
    want = worst["cut_off_by_kind"]["p+ diffusion"]
    rvia, rsq = list(su.RVIA_OHM), {k: list(v) for k, v in su.RSQ_OHM.items()}
    summ = summary(place, rvia, rsq) if not place["problems"] else {}
    res = dict(input=path, rvia_ohm=rvia, rsq_ohm=rsq, window=info, quantizer_placed=trans, source_contacts_behind=place["source_contacts_total"],
               source_contacts_behind_full_run=want, summary=summ, places={"DVDD quantizer": place})
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print(f"via {place['via_um']}: resistors {len(place['resistors'])}, nodes {len(place['all_nodes'])}")
    for w in sorted(place["wires"], key=lambda w: -w["length_um"])[:4]:
        print("  ", w)
    kinds = collections.Counter((w["kind"], w["layer"], w["width_um"], w["length_um"], w["taps"], w["squares_between_taps"]) for w in place["wires"])
    for k, n in kinds.most_common():
        print(f"   {n} x {k}")
    u0 = place["units"][0] if place["units"] else None
    print("   unit 0:", {k: (u0[k] if not isinstance(u0[k], dict) else {q: u0[k][q] for q in ('node', 'contacts', 'fingers', 'at_um')}) for k in u0} if u0 else None)
    print(f"   fingers per group, the largest over the instances: {place['group_fingers_max']} (found in full in {place['units_with_all_fingers']} of {len(place['units'])} instances)")
    print("   other groups:", {t: {q: g[q] for q in ("node", "contacts", "fingers")} for t, g in place["other_groups"].items()})
    print(f"   p+ contacts behind the via {place['source_contacts_total']} | the full run: {want} | n-well taps {place['tap_contacts_total']} | both sides on the supply {place['both_sides_on_supply']} | "
          f"nodes without a resistor {place['nodes_without_resistor']} | narrow polygons taken as one node {len(place['narrow_polygons_as_one_node'])} | problems {place['problems']}")
    for tag, s in summ.items():
        print(f"   {tag} (via {s['rvia_ohm']} ohm, {s['rsq_ohm']} ohm/sq): path to a group {s['path_ohm_range']} ohm; drop per total current with equal currents in all comparators {s['equal_current_ohm_range']} ohm")
    print("SUPPLY_LADDER_QUANT_DONE", outpath)
    return 0 if place["source_contacts_total"] == want and not place["problems"] and not place["nodes_without_resistor"] else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else main())
