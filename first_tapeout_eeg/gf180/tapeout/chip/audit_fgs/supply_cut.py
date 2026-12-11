#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): how many vias carry the supply of each group of devices.

cut_bridges.py finds the single vias a pad net depends on. A group of devices fed through two or three vias
is not a bridge, and still the vias share its whole current. This script takes the analog supply nets (the nets
of the AVDD and AVSS pads, in metal) and, for every group of devices on them, computes the minimum cut between
the bond pads and the group, counted in vias:

  graph    as in cut_bridges.py: merged polygons of Metal1..Metal5 (and MIM top plates) of the net, joined by
           edges that carry the number of vias between two polygons
  group    the device contacts (p+ diffusion in n-well, n+ diffusion outside n-well, Poly2; not the well and
           substrate taps) of one layout cell: BLOCK/CELL/CELL below the top cell, three levels
  min cut  the largest number of via-disjoint ways from the pads to the group's Metal1 (maximum flow with one
           unit per via, capped at CAP). All of the group's current crosses the cut, so at least one via of it
           carries current / min cut or more.

For the vias of a cut of 1 or 2 the script measures the width of the two metal pieces at the via (the extent
of the polygon through the via centre, the smaller of x and y): a narrow wire in series with the via.

The currents are not in the layout. CURRENTS (below) gives design values for the groups that carry the large
currents, and PLACES for single vias named by position (rows of one cell on separate straps), with their source
in the schematics; the script then prints current / min cut against the tech
LEF's DC value read per via (VIA_LIMIT_MA, as in supply_em.py) and current / width against the metal value.

Voltage drop behind a single via (DROPS): the part of the net behind the via is solved as a resistor network.
The narrow straight wire at the via is cut into pieces at its vias (sheet resistance x length / width), every
via is a resistor, every other polygon is taken as one node (its own resistance is not counted, so the result
is a lower bound), and the design current leaves through the device contacts in equal shares. Resistances
from the PDK's Magic tech file: Metal1-4 0.090 ohm/sq (0.104 in its high style), Metal5 0.040 (0.049), a via
4.5 ohm (15).

Narrow wires (WIDTHS): a wire fed by several vias is not a single-via place, and can still carry the whole current of
what hangs on it. For each width w, Metal2..Metal5 of the net are opened by w (every piece narrower than w is removed,
except pieces shorter than NARROW_MIN_LENGTH, which are landing pads and jogs; Metal1 is kept), and the device contacts
that then no longer reach the pads are counted per group: these depend on a wire narrower than w.

Narrow trunks (TRUNKS): a narrow wire fed at one end that feeds the rows of a cell through one via each (the booster
cells of the AFE). The current of every piece between rows is the sum of the rows behind it; the script prints the
largest current against the metal value and the voltage drop at each row.

Self-test (--selftest), on a drawn test layout: a PMOS source in cell A behind one via (cut 1), one in cell B
behind three via-disjoint ways (cut 3), a tap-only cell (not a group), and two sources in cells D on a 0.38 um
wire behind one via, where the drops follow by hand (23.09 and 28.97 mV at 1 mA).

usage: gf180/tools/venv310/bin/python -I supply_cut.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json [--nets DVDD,DVSS [--window x1,y1,x2,y2]]
       (--window, in um: only the part of the nets inside the box; every metal piece that reaches the box's edge counts as fed.
        The whole DVDD and DVSS nets are too large for this script's graph.)
       gf180/tools/venv310/bin/python -I supply_cut.py --selftest
"""
import json
import os
import sys
import time

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cut_bridges as cb  # noqa: E402
import soft_connect as sc  # noqa: E402

CAP = 1024
VIA_LIMIT_MA = 0.18            # tech LEF, cut layers, read per via (supply_em.py)
METAL_LIMIT_MA_UM = 0.67       # tech LEF, Metal1..Metal4
DEVICE = ("p+ diffusion", "n+ diffusion", "Poly2", "other contact")
NETS = ("AVDD", "AVSS")
# Design currents (mA) of the groups that carry the large supply currents. Keys are (net, group); the value is
# (current, source). Reset trims of the r15 digital: AFE_IBIAS 3 (10 units), BLN 4 units, BLP 2 units.
CURRENTS = {
    ("AVDD", "afe_top/eeg_afe_core/afec_ptail"): (21.5, "AFE tail, simulated 21.5 mA at AFE_IBIAS 3 (eeg_afe.spice XPT; final spec SP-03)"),
    ("AVSS", "afe_top/eeg_afe_core/afec_ntail"): (21.5, "AFE tail, simulated 21.5 mA at AFE_IBIAS 3 (eeg_afe.spice XNT; final spec SP-03)"),
    ("AVDD", "adc_top/gf180_inside_cascode_ota/ota1_pload"): (3.33, "ADC OTA1: tail 128 fingers x 26 uA (eeg_adc_otas.spice Xtail, eeg_bias.spice VBN1)"),
    ("AVSS", "adc_top/gf180_inside_cascode_ota/ota1_nin"): (3.33, "ADC OTA1: tail 128 fingers x 26 uA (eeg_adc_otas.spice Xtail, eeg_bias.spice VBN1)"),
}
# Single vias named by position (um): one layout cell can hold several rows of devices on separate straps, so a
# group is too coarse for them. (net, x, y): (current mA, largest trim current mA or None, name, source)
PLACES = {
    ("AVDD", 1149.44, 1030.29): (0.625, 1.25, "AFE PMOS booster (one row)", "XGPCPB or XGPCNB, 128 gates W10/L2 in this row, the other one in the row at (1149.44, 1042.49) on a Via2 of its own: 5 x BLN; BLN 4 units = 125 uA at reset, 8 units at most (eeg_afe.spice, eeg_bias.spice)"),
    ("AVSS", 831.04, 980.64): (1.0, 4.0, "AFE NMOS boosters (one row)", "XGNCPB + XGNCNB, 64 gates W10/L4 in this row: 2 x 8 x BLP; BLP 2 units = 62.5 uA at reset, 8 units at most (eeg_afe.spice, eeg_bias.spice)"),
    ("AVDD", 2835.86, 532.44): (0.9, None, "bias block, 14 of 15 PMOS mirror groups", "at most the whole current of eeg_bias, 0.9 mA (final spec BI-01)"),
}
# Narrow trunks: one wire, fed at one end, that feeds the rows of a cell through one via each. (net, x of the wire):
# layer, title, rows [(y of the row's via, design current mA, current at the largest trim mA, what the row is)].
# Booster references of the AFE (eeg_bias.spice): a unit is 31.25 uA; BLN resets to 4 units, BLP to 2 units, both go up to 8.
# The mirrors in eeg_afe.spice: every finger W10/L8 of the NMOS loads carries BLN / 8, of the PMOS loads BLP / 8.
BLN, BLP, BMAX = 0.125, 0.0625, 0.25
TRUNKS = {
    ("AVDD", 1149.44): dict(layer="m3", title="AFE booster cell, PMOS side (afec_pboost)", rows=[
        (981.49, 4 * BLP, 4 * BMAX, "32 fingers of the PMOS loads of the NMOS boosters"),
        (993.69, 4 * BLP, 4 * BMAX, "32 fingers of the PMOS loads of the NMOS boosters"),
        (1005.89, 4 * BLP, 4 * BMAX, "32 fingers of the PMOS loads of the NMOS boosters"),
        (1018.09, 4 * BLP, 4 * BMAX, "32 fingers of the PMOS loads of the NMOS boosters"),
        (1030.29, 5 * BLN, 5 * BMAX, "one PMOS booster"),
        (1042.49, 5 * BLN, 5 * BMAX, "one PMOS booster"),
        (1054.69, BLP, BMAX, "the diode of BLP")]),
    ("AVSS", 831.04): dict(layer="m3", title="AFE booster cell, NMOS side (afec_nboost)", rows=[
        (980.64, 16 * BLP, 16 * BMAX, "both NMOS boosters"),
        (993.24, 30 / 8 * BLN, 30 / 8 * BMAX, "30 fingers of the NMOS loads of the PMOS boosters and the diode of BLN"),
        (1005.44, 30 / 8 * BLN, 30 / 8 * BMAX, "30 fingers of the NMOS loads of the PMOS boosters and the diode of BLN"),
        (1018.04, 28 / 8 * BLN, 28 / 8 * BMAX, "28 fingers of the NMOS loads of the PMOS boosters and the diode of BLN")]),
}
# Voltage drop behind a single via. (net, x, y): (current mA, kind of the contacts the current leaves through)
DROPS = {
    ("AVDD", 2619.04, 1078.9): (3.33, "p+ diffusion"),
    ("AVSS", 2187.04, 1151.66): (3.33, "n+ diffusion"),
}
WIDTHS = (0.45, 0.6, 1.0, 1.3, 2.0)   # um: 0.45 removes the wires of 0.38 um and keeps the 0.5 um straps
NARROW_MIN_LENGTH = 5.0               # um: a narrow piece shorter than this is a landing pad or a jog, not a wire
RSQ_OHM = {"m1": (0.090, 0.104), "m2": (0.090, 0.104), "m3": (0.090, 0.104), "m4": (0.090, 0.104), "m5": (0.040, 0.049), "fuse": (0.0, 0.0)}   # nominal, high
RVIA_OHM = (4.5, 15.0)
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def build(l2n, R, net, pad_points, window=None):
    """polygons, edges {(node a, node b): [vias, level, box]} and device contacts per Metal1 node {node: {kind: [points]}}.
    With a window (a Box) only the part inside it, and every metal piece that reaches its edge counts as fed"""
    if window is None:
        def shapes(layer):
            return l2n.shapes_of_net(net, R[layer], True)
    else:
        wreg = kdb.Region(window)

        def shapes(layer):
            return l2n.shapes_of_net(net, R[layer], True) & wreg
    polys = {m: list(shapes(m).merged().each()) for m in cb.METALS}
    grid = {m: cb.Grid(polys[m], int(20.0 / l2n.internal_layout().dbu)) for m in cb.METALS}
    term = {}
    for kind, layer in cb.KINDS:
        for c in shapes(layer).each():
            pt = c.bbox().center()
            i = grid["m1"].find(pt)
            if i is not None:
                term.setdefault(("m1", i), {}).setdefault(kind, []).append(pt)
    edges = {}
    vias = []
    for name, v, lo, up in cb.LEVELS:
        for s in shapes(v).each():
            c = s.bbox().center()
            vias.append((lo, up, c))
            a, b = grid[lo].find(c), grid[up].find(c)
            if a is None or b is None:
                continue
            e = edges.setdefault(((lo, a), (up, b)), [0, name, s.bbox()])
            e[0] += 1
    roots = set()
    for pt in pad_points:
        i = grid["m5"].find(pt) if window is None or window.contains(pt) else None
        if i is not None:
            roots.add(("m5", i))
    if window is not None:
        for m in cb.METALS:
            for i, p in enumerate(polys[m]):
                b = p.bbox()
                if b.left <= window.left or b.bottom <= window.bottom or b.right >= window.right or b.top >= window.top:
                    roots.add((m, i))
    return polys, edges, term, roots, vias


def max_flow(edges, roots, sinks, cap):
    """(flow, the edges of a minimum cut) with one unit per via; augmenting paths, capped at cap"""
    c = {}
    adj = {}

    def arc(a, b, w):
        c[(a, b)] = c.get((a, b), 0) + w
        c.setdefault((b, a), 0)
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    for (a, b), e in edges.items():
        arc(a, b, e[0])
        arc(b, a, e[0])
    for r in roots:
        arc("S", r, 10 ** 9)
    for s in sinks:
        arc(s, "T", 10 ** 9)
    flow = 0
    while flow < cap:
        prev = {"S": None}
        todo = ["S"]
        while todo and "T" not in prev:
            nxt = []
            for u in todo:
                for v in adj.get(u, ()):
                    if v not in prev and c[(u, v)] > 0:
                        prev[v] = u
                        nxt.append(v)
            todo = nxt
        if "T" not in prev:
            break
        f, v = 10 ** 9, "T"
        while prev[v] is not None:
            f = min(f, c[(prev[v], v)])
            v = prev[v]
        f = min(f, cap - flow)
        v = "T"
        while prev[v] is not None:
            c[(prev[v], v)] -= f
            c[(v, prev[v])] += f
            v = prev[v]
        flow += f
    cut = []
    if flow < cap:
        # the nodes still reachable from the pads; the cut is the edges that leave them
        seen = {"S"}
        todo = ["S"]
        while todo:
            u = todo.pop()
            for v in adj.get(u, ()):
                if v not in seen and c[(u, v)] > 0:
                    seen.add(v)
                    todo.append(v)
        for (a, b), e in edges.items():
            if (a in seen) != (b in seen):
                cut.append(((a, b), e))
    return flow, cut


def width_at(poly, c, dbu):
    """the smaller extent (um) of the polygon through the point c, along x and along y"""
    reach = int(200.0 / dbu)
    out = []
    for box, horizontal in ((kdb.Box(c.x - reach, c.y - 1, c.x + reach, c.y + 1), True), (kdb.Box(c.x - 1, c.y - reach, c.x + 1, c.y + reach), False)):
        for q in (kdb.Region(poly) & kdb.Region(box)).each():
            if q.bbox().contains(c):
                out.append((q.bbox().width() if horizontal else q.bbox().height()) * dbu)
    return round(min(out), 3) if out else None


def trunk_profile(polys, vias, spec, net, x, dbu):
    """currents, current per width and voltage drops along a narrow wire that is fed at one end and feeds rows through one
    via each. The fed end is where the wire becomes more than 1.5 x wider beyond the last row; the wire's resistance is
    sheet resistance x length / width per piece between rows, and each row adds its own via."""
    layer, rows = spec["layer"], sorted(spec["rows"])
    X = int(round(x / dbu))

    def w(y):
        return width_at(polys[layer][i], kdb.Point(X, int(round(y / dbu))), dbu)

    pt = kdb.Point(X, int(round(rows[0][0] / dbu)))
    i = next((k for k, q in enumerate(polys[layer]) if q.bbox().contains(pt) and q.inside(pt)), None)
    if i is None:
        return dict(title=spec["title"], net=net, x_um=x, found=0)
    w0 = w(rows[0][0])
    feeds = []
    for y0, step in ((rows[-1][0], 0.05), (rows[0][0], -0.05)):
        y = y0
        for _ in range(2000):
            y += step
            wy = w(y)
            if wy is None:
                break
            if wy > 1.5 * w0:
                lo, hi = y - step, y
                for _ in range(24):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if (w(mid) or 0) <= 1.5 * w0 else (lo, mid)
                feeds.append(round(hi, 3))
                break
    if len(feeds) != 1:
        return dict(title=spec["title"], net=net, x_um=x, found=1, width_um=w0, fed_ends=len(feeds))
    fy = feeds[0]
    order = sorted(rows, key=lambda r: abs(r[0] - fy))
    lo_y, hi_y = min(fy, rows[0][0] - 3.0), max(fy, rows[-1][0] + 3.0)
    on = [(a, b) for a, b, c in vias if abs(c.x - X) * dbu <= 0.3 and lo_y <= c.y * dbu <= hi_y and polys[layer][i].inside(c) and layer in (a, b)]
    out = dict(title=spec["title"], net=net, x_um=x, found=1, layer=layer, width_um=w0, fed_end_y_um=fy, fed_ends=1,
               vias_to_the_level_above_on_the_narrow_part=sum(1 for a, b in on if a == layer), vias_to_the_level_below_on_the_narrow_part=sum(1 for a, b in on if b == layer),
               rows=[], total_mA={}, over_metal_limit={})
    for key, col in (("design", 1), ("largest_trim", 2)):
        tot = sum(r[col] for r in rows)
        out["total_mA"][key] = round(tot, 4)
        out["over_metal_limit"][key] = round(tot / w0 / METAL_LIMIT_MA_UM, 2)
    drop = {("design", 0): 0.0, ("design", 1): 0.0, ("largest_trim", 0): 0.0, ("largest_trim", 1): 0.0}
    prev = fy
    for n, r in enumerate(order):
        length = abs(r[0] - prev)
        wm = w((r[0] + prev) / 2) or w0
        row = dict(y_um=r[0], what=r[3], piece_length_um=round(length, 3), piece_width_um=wm, piece_current_mA={}, own_current_mA={}, drop_at_the_row_mV={})
        for key, col in (("design", 1), ("largest_trim", 2)):
            cur = sum(q[col] for q in order[n:])
            row["piece_current_mA"][key] = round(cur, 4)
            row["own_current_mA"][key] = round(r[col], 4)
            for c, cname in ((0, "nominal"), (1, "high")):
                drop[(key, c)] += RSQ_OHM[layer][c] * length / wm * cur
                row["drop_at_the_row_mV"][f"{key}, {cname}"] = round(drop[(key, c)] + RVIA_OHM[c] * r[col], 2)
        out["rows"].append(row)
        prev = r[0]
    return out


def narrow_scan(polys, vias, term, pad_points, groups, dbu, widths, window=None):
    """for each width w: the device contacts that the pads reach only through a wire of Metal2..Metal5 narrower than w.
    Metal2..Metal5 of the net are opened (shrunk and grown back by w/2), which takes out every piece narrower than w; the
    pieces taken out that are shorter than NARROW_MIN_LENGTH (landing pads of stacked vias, short jogs: the current
    crosses them, it does not run along them) are put back, and Metal1 (the device straps) is kept. What then no longer
    reaches the pads depends on a wire narrower than w and at least NARROW_MIN_LENGTH long."""
    lmin = int(round(NARROW_MIN_LENGTH / dbu))
    owner = {n: g for g, d in groups.items() for n in d["nodes"]}
    out = []
    for w in widths:
        d = int(round(w / dbu / 2)) - 1
        P = {"m1": polys["m1"], "fuse": polys["fuse"]}
        for m in ("m2", "m3", "m4", "m5"):
            r = kdb.Region()
            for q in polys[m]:
                r.insert(q)
            opened = r.sized(-d).sized(d)
            back = kdb.Region()
            for q in (r - opened).merged().each():
                b = q.bbox()
                if max(b.width(), b.height()) < lmin:
                    back.insert(q)
            P[m] = list((opened + back).merged().each())
        grid = {m: cb.Grid(P[m], int(20.0 / dbu)) for m in P}
        adj = {}
        for lo, up, c in vias:
            a, b = grid[lo].find(c), grid[up].find(c)
            if a is not None and b is not None:
                adj.setdefault((lo, a), set()).add((up, b))
                adj.setdefault((up, b), set()).add((lo, a))
        seen = set()
        for pt in pad_points:
            i = grid["m5"].find(pt) if window is None or window.contains(pt) else None
            if i is not None:
                seen.add(("m5", i))
        if window is not None:
            for m in P:
                for i, q in enumerate(P[m]):
                    b = q.bbox()
                    if b.left <= window.left or b.bottom <= window.bottom or b.right >= window.right or b.top >= window.top:
                        seen.add((m, i))
        todo = list(seen)
        while todo:
            u = todo.pop()
            for v in adj.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        lost, total = {}, 0
        for node, kinds in term.items():
            n = sum(len(v) for k, v in kinds.items() if k in DEVICE)
            if n and node not in seen:
                total += n
                g = owner.get(node, "?")
                lost[g] = lost.get(g, 0) + n
        out.append(dict(narrower_than_um=w, device_contacts_cut_off=total,
                        groups=[dict(group=g, cut_off=n, of=sum(groups[g]["contacts"].values()) if g in groups else None) for g, n in sorted(lost.items(), key=lambda kv: -kv[1])]))
    return out


def drop_behind(polys, edges, term, roots, xy, current_mA, kind, dbu):
    """the voltage between the pad side of a single via and the device contacts behind it (see the docstring)"""
    import numpy as np
    hit = [k for k, e in edges.items() if abs(e[2].center().x * dbu - xy[0]) < 0.01 and abs(e[2].center().y * dbu - xy[1]) < 0.01]
    if len(hit) != 1 or edges[hit[0]][0] != 1:
        return dict(x_um=xy[0], y_um=xy[1], found=len(hit))
    nb = {}
    for (u, v) in edges:
        if (u, v) != hit[0]:
            nb.setdefault(u, []).append(v)
            nb.setdefault(v, []).append(u)

    def reach(start):
        seen = set(start)
        todo = list(start)
        while todo:
            u = todo.pop()
            for v in nb.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return seen

    padside = reach(roots)
    a, b = hit[0]
    near, far = (a, b) if a in padside else (b, a)
    if far in padside:
        return dict(x_um=xy[0], y_um=xy[1], error="the pads reach both sides without this via")
    behind = reach([far])
    wire = far
    bb = polys[wire[0]][wire[1]].bbox()
    width = min(bb.width(), bb.height()) * dbu
    length = max(bb.width(), bb.height()) * dbu
    straight = polys[wire[0]][wire[1]].area() >= 0.98 * bb.area() and width <= 0.6
    horizontal = bb.width() >= bb.height()

    def pos(e):
        c = e[2].center()
        return round((c.x if horizontal else c.y) * dbu, 3)

    taps = sorted({pos(e) for (u, v), e in edges.items() if wire in (u, v)}) if straight else []
    index = {}
    for n in behind:
        if not (straight and n == wire):
            index[n] = len(index)
    for t in taps:
        index[("wire", t)] = len(index)

    def node(n, e):
        if n == near:
            return None
        if straight and n == wire:
            return index[("wire", pos(e))]
        return index[n]

    loads = {index[n]: len(term.get(n, {}).get(kind, ())) for n in behind if n in index and term.get(n, {}).get(kind)}
    total = sum(loads.values())
    out = dict(x_um=xy[0], y_um=xy[1], level=edges[hit[0]][1], current_mA=current_mA, contacts=total, kind=kind, polygons_behind=len(behind),
               wire=dict(layer=wire[0], width_um=round(width, 3), length_um=round(length, 2), straight=bool(straight), vias_on_it=len(taps),
                         box_um=[round(bb.left * dbu, 2), round(bb.bottom * dbu, 2), round(bb.right * dbu, 2), round(bb.top * dbu, 2)]), corners={})
    for ci, cname in enumerate(("nominal", "high")):
        n = len(index)
        g = np.zeros((n, n))
        rhs = np.zeros(n)

        def res(i, j, ohm):
            y = 1.0 / ohm
            if i is not None:
                g[i, i] += y
            if j is not None:
                g[j, j] += y
            if i is not None and j is not None:
                g[i, j] -= y
                g[j, i] -= y

        for (u, v), e in edges.items():
            if (u in behind or u == near) and (v in behind or v == near) and (u in behind or v in behind):
                res(node(u, e), node(v, e), RVIA_OHM[ci] / e[0])
        for t1, t2 in zip(taps, taps[1:]):
            res(index[("wire", t1)], index[("wire", t2)], RSQ_OHM[wire[0]][ci] * (t2 - t1) / width)
        for i, c in loads.items():
            rhs[i] = -current_mA * 1e-3 * c / total
        v = np.linalg.solve(g, rhs)                      # volts relative to the pad side of the via; negative = below
        d = -v * 1e3
        w = np.array([loads.get(i, 0) for i in range(n)], dtype=float)
        at = d[w > 0]
        feed = index[("wire", pos(edges[hit[0]]))] if straight else index[far]
        out["corners"][cname] = dict(metal_ohm_per_sq=RSQ_OHM[wire[0]][ci], via_ohm=RVIA_OHM[ci], over_the_single_via_mV=round(float(d[feed]), 2),
                                     along_the_wire_mV=round(float(max(d[index[("wire", t)]] for t in taps) - d[feed]), 2) if straight else None,
                                     at_the_contacts_mV=dict(smallest=round(float(at.min()), 2), mean=round(float((d * w).sum() / w.sum()), 2), largest=round(float(at.max()), 2)))
    return out


def group_of(ly, top, li_contact, pt, depth=3):
    it = kdb.RecursiveShapeIterator(ly, top, li_contact, kdb.Box(pt.x - 1, pt.y - 1, pt.x + 1, pt.y + 1))
    while not it.at_end():
        names = [e.inst().cell.name for e in it.path()]
        return "/".join(names[:depth]) if names else top.name
    return "?"


def measure(ly, top, sig_of_point, nets=NETS, drops=None, window=None):
    drops = DROPS if drops is None else drops
    dbu = ly.dbu
    l2n, R = cb.extract(ly, top)
    log("extracted")
    li_contact = ly.find_layer(*sc.L["contact"])
    found = {}
    for b in sc.openings(ly, top):
        c = b.center()
        net = l2n.probe_net(R["m5"], kdb.DPoint(c.x * dbu, c.y * dbu))
        if net is None:
            continue
        d = found.setdefault((net.circuit().name, net.cluster_id), dict(net=net, signals=set(), points=[]))
        d["signals"].add(sig_of_point(c).split(" ")[0])
        d["points"].append(c)
    res = {}
    for d in found.values():
        name = "+".join(sorted(d["signals"]))
        if name not in nets:
            continue
        polys, edges, term, roots, vias = build(l2n, R, d["net"], d["points"], window)
        groups = {}
        for node, kinds in term.items():
            dev = {k: len(v) for k, v in kinds.items() if k in DEVICE}
            if not dev:
                continue
            first = next(v[0] for k, v in kinds.items() if k in DEVICE)
            g = groups.setdefault(group_of(ly, top, li_contact, first), dict(nodes=[], contacts={}))
            g["nodes"].append(node)
            for k, n in dev.items():
                g["contacts"][k] = g["contacts"].get(k, 0) + n
        log(name, "polygons", sum(len(p) for p in polys.values()), "connections", len(edges), "groups", len(groups))
        rows = []
        for gname, g in groups.items():
            flow, cut = max_flow(edges, roots, g["nodes"], CAP)
            row = dict(group=gname, device_contacts=sum(g["contacts"].values()), contacts_by_kind=g["contacts"], metal1_pieces=len(g["nodes"]), min_cut_vias=flow, capped=flow >= CAP)
            if flow <= 2 and cut:
                row["cut"] = []
                for (a, b), e in cut:
                    c = e[2].center()
                    row["cut"].append(dict(level=e[1], x_um=round(c.x * dbu, 3), y_um=round(c.y * dbu, 3), vias=e[0],
                                           width_below_um=width_at(polys[a[0]][a[1]], c, dbu), width_above_um=width_at(polys[b[0]][b[1]], c, dbu)))
            cur = CURRENTS.get((name, gname))
            if cur:
                row["design_current_mA"], row["current_source"] = cur
                row["mA_per_via_at_least"] = round(cur[0] / flow, 4) if flow else None
                row["over_via_limit"] = round(cur[0] / flow / VIA_LIMIT_MA, 2) if flow else None
                if "cut" in row:
                    w = [q for x in row["cut"] for q in (x["width_below_um"], x["width_above_um"]) if q]
                    if w:
                        row["narrowest_metal_at_the_cut_um"] = min(w)
                        row["over_metal_limit"] = round(cur[0] / len(row["cut"]) / min(w) / METAL_LIMIT_MA_UM, 2)
            rows.append(row)
        rows.sort(key=lambda r: (r["min_cut_vias"], -r["device_contacts"]))
        hist = {}
        for r in rows:
            k = str(r["min_cut_vias"]) if r["min_cut_vias"] < 4 else "4-7" if r["min_cut_vias"] < 8 else f"8-{CAP - 1}" if r["min_cut_vias"] < CAP else f"{CAP} or more"
            h = hist.setdefault(k, dict(groups=0, device_contacts=0))
            h["groups"] += 1
            h["device_contacts"] += r["device_contacts"]
        places = []
        for (pn, px, py), (cur, cur_max, title, src) in PLACES.items():
            if pn != name:
                continue
            hit = [(k, e) for k, e in edges.items() if abs(e[2].center().x * dbu - px) < 0.01 and abs(e[2].center().y * dbu - py) < 0.01]
            if len(hit) != 1:
                places.append(dict(name=title, x_um=px, y_um=py, found=len(hit)))
                continue
            (a, b), e = hit[0]
            # what the pads no longer reach without this connection (a walk over the graph, not cut_bridges' search)
            nb = {}
            for (u, v), e2 in edges.items():
                if (u, v) != (a, b):
                    nb.setdefault(u, []).append(v)
                    nb.setdefault(v, []).append(u)
            seen = set(roots)
            todo = list(roots)
            while todo:
                u = todo.pop()
                for v in nb.get(u, ()):
                    if v not in seen:
                        seen.add(v)
                        todo.append(v)
            behind = {}
            for node, kinds in term.items():
                if node not in seen:
                    for k, v in kinds.items():
                        behind[k] = behind.get(k, 0) + len(v)
            c = e[2].center()
            w = [q for q in (width_at(polys[a[0]][a[1]], c, dbu), width_at(polys[b[0]][b[1]], c, dbu)) if q]
            places.append(dict(name=title, level=e[1], x_um=px, y_um=py, vias=e[0], contacts_behind_by_kind=behind, design_current_mA=cur, largest_trim_current_mA=cur_max, current_source=src,
                               over_via_limit=round(cur / e[0] / VIA_LIMIT_MA, 2), over_via_limit_largest_trim=round(cur_max / e[0] / VIA_LIMIT_MA, 2) if cur_max else None,
                               narrowest_metal_um=min(w) if w else None, over_metal_limit=round(cur / min(w) / METAL_LIMIT_MA_UM, 2) if w else None))
        dr = [drop_behind(polys, edges, term, roots, (px, py), cur, kind, dbu) for (pn, px, py), (cur, kind) in drops.items() if pn == name]
        ns = narrow_scan(polys, vias, term, d["points"], groups, dbu, WIDTHS, window)
        tr = [trunk_profile(polys, vias, spec, name, tx, dbu) for (pn, tx), spec in TRUNKS.items() if pn == name]
        res[name] = dict(groups=len(rows), by_min_cut=hist, rows=rows, places=places, drops=dr, narrow=ns, trunks=tr)
    return res


def selftest():
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("T")
    li = {n: ly.layer(*ld) for n, ld in sc.L.items()}
    li["poly"] = ly.layer(*cb.POLY)
    lpad = ly.layer(*sc.PAD)

    def box(cell, layer, x1, y1, x2, y2):
        cell.shapes(layer if isinstance(layer, int) else li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

    def via(v, x, y):
        box(top, v, x, y, x + 0.26, y + 0.26)

    def pmos_cell(name):
        """a p+ diffusion in an n-well with one contact under Metal1 (0..2, 0..1)"""
        c = ly.create_cell(name)
        box(c, "nwell", -1, -1, 3, 2), box(c, "comp", 0, 0, 1, 1), box(c, "pplus", -0.2, -0.2, 1.2, 1.2), box(c, "contact", 0.3, 0.3, 0.52, 0.52), box(c, "m1", 0, 0, 2, 1)
        return c

    def tap_cell(name):
        c = ly.create_cell(name)
        box(c, "comp", 0, 0, 1, 1), box(c, "pplus", -0.2, -0.2, 1.2, 1.2), box(c, "contact", 0.3, 0.3, 0.52, 0.52), box(c, "m1", 0, 0, 2, 1)
        return c

    box(top, "m5", 0, 0, 60, 60), box(top, lpad, 0, 0, 60, 60)
    box(top, "m5", 60, 10, 300, 12)
    # a Metal2 rail joined to the Metal5 by many vias on every level
    for m in ("m4", "m3", "m2"):
        box(top, m, 100, 10, 300, 12)
    for x in range(101, 299, 2):
        for v in ("via4", "via3", "via2"):
            via(v, x, 10.8)
    # cell A at (110, 0): its Metal1 reaches the rail through one Via1
    top.insert(kdb.DCellInstArray(pmos_cell("A").cell_index(), kdb.DTrans(110.0, 0.0)))
    box(top, "m1", 110, 0, 112, 12), via("via1", 110.8, 10.8)
    # cell B at (150, 0): its Metal1 reaches the rail through three Via1 in three separate Metal1 fingers
    top.insert(kdb.DCellInstArray(pmos_cell("B").cell_index(), kdb.DTrans(150.0, 0.0)))
    box(top, "m1", 150, 0, 156, 1)
    for x in (150.5, 152.5, 154.5):
        box(top, "m1", x, 0, x + 1, 12), via("via1", x + 0.3, 10.8)
    # cell C at (200, 0): a tap only
    top.insert(kdb.DCellInstArray(tap_cell("C").cell_index(), kdb.DTrans(200.0, 0.0)))
    box(top, "m1", 200, 0, 202, 12), via("via1", 200.8, 10.8)
    # cells D at (449.5, 0) and (499.2, 0): a Metal4 wire 0.38 um wide from x = 400 to 500, fed at its left end through one
    # Via3 from the rail's Metal3; each source hangs on it through one Via3, one Via2 and one Via1
    box(top, "m3", 299, 10, 401, 12), box(top, "m4", 400, 10.81, 500, 11.19), via("via3", 400.0, 10.87)
    d = pmos_cell("D").cell_index()
    for x0, xv in ((449.5, 450.0), (499.2, 499.6)):
        top.insert(kdb.DCellInstArray(d, kdb.DTrans(x0, 0.0)))
        box(top, "m3", x0, 0, x0 + 1.5, 12), box(top, "m2", x0, 0, x0 + 1.5, 6)
        via("via3", xv, 10.87), via("via2", xv, 5.0), via("via1", xv, 0.5)
    # cell E at (250, 0): fed through a stack whose Metal2 landing pad is 0.38 x 1.74 um (narrow and short: not a wire)
    top.insert(kdb.DCellInstArray(pmos_cell("E").cell_index(), kdb.DTrans(250.0, 0.0)))
    box(top, "m1", 250, 0, 252, 6), box(top, "m2", 250.74, 4.3, 251.12, 6.04), box(top, "m3", 250, 4, 252, 12)
    via("via1", 250.8, 5.0), via("via2", 250.8, 5.0)
    res = measure(ly, top, lambda c: "AVDD (1)", nets=("AVDD",), drops={("AVDD", 400.13, 11.0): (1.0, "p+ diffusion")})["AVDD"]
    got = {r["group"]: (r["min_cut_vias"], r["device_contacts"]) for r in res["rows"]}
    exp = {"A": (1, 1), "B": (3, 1), "D": (1, 2), "E": (1, 1)}
    cutw = [(x["level"], x["width_below_um"], x["width_above_um"]) for r in res["rows"] if r["group"] == "A" for x in r["cut"]]
    dn = res["drops"][0]["corners"]["nominal"]
    # by hand: via 4.5 mV; wire 0.09 x 50.0 / 0.38 x 1 mA = 11.842 mV, then 0.09 x 49.6 / 0.38 x 0.5 mA = 5.874 mV; three vias at 0.5 mA = 6.75 mV
    hand = dict(over_the_single_via_mV=4.5, along_the_wire_mV=17.72, at_the_contacts_mV=dict(smallest=23.09, mean=26.03, largest=28.97))
    gotd = {k: dn[k] for k in hand}
    print("got     ", got, cutw, gotd, res["drops"][0]["wire"])
    print("expected", exp, [("Via1", 2.0, 2.0)], hand)
    # narrow wires: only the two sources of cells D hang on a wire narrower than 0.45 um; the rail is 2 um wide, and the
    # landing pad of cell E is shorter than NARROW_MIN_LENGTH
    nar = {q["narrower_than_um"]: {g["group"]: g["cut_off"] for g in q["groups"]} for q in res["narrow"]}
    print("narrow  ", nar)
    ok = got == exp and cutw == [("Via1", 2.0, 2.0)] and gotd == hand and all(nar[w] == {"D": 2} for w in WIDTHS)
    # a trunk: 0.38 um wide from y = 0 to 30, 1.2 um wide above; rows at y = 5 (1 mA) and y = 15 (2 mA), fed from the top.
    # By hand: 3 mA x 0.09 x 15 / 0.38 = 10.658 mV, then 1 mA x 0.09 x 10 / 0.38 = 2.368 mV; the rows' own vias 4.5 mV x 2 and x 1
    tp = (kdb.Region(kdb.Box(0, 0, 380, 30000)) + kdb.Region(kdb.Box(-410, 30000, 790, 40000))).merged()
    tv = [("m2", "m3", kdb.Point(190, 5000)), ("m2", "m3", kdb.Point(190, 15000)), ("m3", "m4", kdb.Point(190, 35000))]
    tr = trunk_profile({"m3": list(tp.each())}, tv, dict(layer="m3", title="t", rows=[(5.0, 1.0, 2.0, "a"), (15.0, 2.0, 4.0, "b")]), "T", 0.19, 0.001)
    gott = (tr.get("width_um"), tr.get("fed_end_y_um"), tr.get("vias_to_the_level_above_on_the_narrow_part"), tr.get("vias_to_the_level_below_on_the_narrow_part"),
            tr["over_metal_limit"]["design"], [(q["y_um"], q["piece_current_mA"]["design"], q["drop_at_the_row_mV"]["design, nominal"], q["drop_at_the_row_mV"]["largest_trim, nominal"]) for q in tr["rows"]])
    expt = (0.38, 30.0, 0, 2, 11.78, [(15.0, 3.0, 19.66, 39.32), (5.0, 1.0, 17.53, 35.05)])
    print("trunk   ", gott)
    print("expected", expt)
    ok = ok and gott == expt
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


def main():
    path, boardpath, geompath, outpath = sys.argv[1:5]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    pads_mm = json.load(open(geompath))["geometry"]["pads"]
    sig = {r[0]: r[5] for r in json.load(open(boardpath))}
    centre, dbu = top.bbox().center(), ly.dbu

    def sig_of_point(c):
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        return sig.get(f, "?") if d <= 0.01 else "?"

    nets = tuple(sys.argv[6].split(",")) if len(sys.argv) > 6 and sys.argv[5] == "--nets" else NETS
    window = [float(q) for q in sys.argv[8].split(",")] if len(sys.argv) > 8 and sys.argv[7] == "--window" else None
    res = dict(input=path, cap=CAP, via_limit_mA=VIA_LIMIT_MA, metal_limit_mA_per_um=METAL_LIMIT_MA_UM, window_um=window,
               nets=measure(ly, top, sig_of_point, nets=nets, window=kdb.DBox(*window).to_itype(dbu) if window else None))
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    for n, r in res["nets"].items():
        print(n, "groups", r["groups"], "by min cut", r["by_min_cut"])
        for row in r["rows"]:
            if row["min_cut_vias"] <= 3 or "design_current_mA" in row:
                print(f"  {row['group'][:58]:58s} contacts {row['device_contacts']:6d} cut {row['min_cut_vias']:3d}"
                      + (f"  {row['design_current_mA']} mA -> {row['mA_per_via_at_least']} mA/via, x{row['over_via_limit']} of the via value" if "design_current_mA" in row else "")
                      + (f"  narrowest metal {row['narrowest_metal_at_the_cut_um']} um, x{row['over_metal_limit']}" if "over_metal_limit" in row else ""))
        for pl in r["places"]:
            print("  place", pl)
        for d in r["drops"]:
            print("  drop", d)
        for t in r["trunks"]:
            print("  trunk", {k: v for k, v in t.items() if k != "rows"})
            for row in t.get("rows", ()):
                print("     ", row)
        for q in r["narrow"]:
            print(f"  only through Metal2-5 narrower than {q['narrower_than_um']} um: {q['device_contacts_cut_off']} device contacts;",
                  ", ".join(f"{g['group'].split('/')[-1]} {g['cut_off']}/{g['of']}" for g in q["groups"][:14]))
    print("SUPPLY_CUT_DONE", outpath)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    main()
