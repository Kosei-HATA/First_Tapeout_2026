#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): on the pad nets, which single vias the net really depends on.

dfm_cuts.py counts the overlap areas that hold one cut. That is an upper bound: two conductors may meet in
several places, and a mesh has other ways round. This script takes the nets of the bonded pads one by one (in
metal, with the connections of soft_connect.py) and builds the graph of the net:

  nodes   the merged polygons of Metal1..Metal5 on the net, and the MIM top plates on it
  edges   two polygons on adjacent levels joined by vias; the edge carries the number of vias (anywhere)

A "bridge" is an edge with one via whose loss splits the net in metal. For each bridge the script counts the
terminals on the side away from the pad, by kind:

  n-well tap            contact on n+ diffusion in an n-well (well tie: no DC current in operation)
  substrate tap         contact on p+ diffusion outside the n-wells (substrate or p-well tie: no DC current)
  p+ diffusion          contact on p+ diffusion in an n-well (PMOS source/drain, p+ resistor or diode)
  n+ diffusion          contact on n+ diffusion outside the n-wells (NMOS source/drain, deep n-well tap, diode)
  Poly2                 contact on Poly2 (gate, poly resistor, MOS capacitor plate)
  other contact         contact on none of these
  MIM top plate         a MIM top plate on the net

"Device terminals" are all kinds but the two taps. A bridge that cuts off only taps is a well or substrate tie
hanging on one via; a bridge that cuts off device terminals carries what those devices draw.

A diffusion under several Metal1 pieces also joins them (tap rings); such links are not edges here, so a
bridge means "no other way in metal".

--confirm N re-extracts the layout N times: the k-th time without the via of the k-th worst place of every net
(by device terminals cut off; one via per net, so the nets do not disturb each other). It then counts the
contacts of each kind that are still on the pad's net; the loss must equal what the graph says the bridge cuts
off. This is an independent check of the graph: it does not use the graph's polygons at all.

The digital supply nets (DVDD, DVSS: the standard-cell rails of the macro) are not analysed here.

Self-test (--selftest), on a drawn test layout: a pad whose trunk goes through one via to three taps (bridge,
cuts off all), one of them behind a further single via (bridge, cuts off 1 tap), a loop through four one-via
connections (no bridge), and a PMOS source behind its own single via (bridge with one device terminal); the
re-extraction without the trunk's via must split the net, and without a loop via must not.

usage: gf180/tools/venv310/bin/python -I cut_bridges.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json [--confirm N] [--digital]
       (--digital: also the nets of the DVDD and DVSS pads, which the default run leaves out; their graphs are very large)
       gf180/tools/venv310/bin/python -I cut_bridges.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json --window DVDD,DVSS:x1,y1,x2,y2
       (--window: only the named pad nets and only inside the box in um; every metal piece that reaches the box's edge counts as
        fed from outside, so the result is what the part inside the box depends on, seen from the box's edge)
       gf180/tools/venv310/bin/python -I cut_bridges.py --selftest
"""
import json
import os
import sys
import time

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dfm_cuts as dc  # noqa: E402
import soft_connect as sc  # noqa: E402

POLY = (30, 0)
LEVELS = (("Via1", "via1", "m1", "m2"), ("Via2", "via2", "m2", "m3"), ("Via3", "via3", "m3", "m4"), ("Via4", "via4m", "m4", "m5"), ("Via4 on MIM top plate", "via4c", "fuse", "m5"))
METALS = ("m1", "m2", "m3", "m4", "m5", "fuse")
KINDS = (("n-well tap", "c_ntap"), ("substrate tap", "c_ptap"), ("p+ diffusion", "c_pdiff"), ("n+ diffusion", "c_ndiff"), ("Poly2", "c_poly"), ("other contact", "c_other"))
TAPS = ("n-well tap", "substrate tap")
SKIP = ("DVDD (ring)", "DVSS (ring)", "unused")
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def extract(ly, top, without=()):
    """the connections of soft_connect.extract, with the contacts split by what they land on.
    without = [(layer name, box in database units), ...]: those vias are left out"""
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    l2n.threads = 4
    R = {}
    for n, ld in list(sc.L.items()) + [("poly", POLY)]:
        li = ly.find_layer(*ld)
        R[n] = l2n.make_polygon_layer(li, n) if li is not None else l2n.make_layer(n)
    diff_p, diff_n = R["comp"] & R["pplus"], R["comp"] & R["nplus"]
    R["ntap"], R["ptap"] = diff_n & R["nwell"], diff_p - R["nwell"]
    R["c_ntap"], R["c_ptap"] = R["contact"] & R["ntap"], R["contact"] & R["ptap"]
    R["c_pdiff"], R["c_ndiff"] = R["contact"] & (diff_p & R["nwell"]), R["contact"] & (diff_n - R["nwell"])
    R["c_poly"] = R["contact"] & R["poly"]
    R["c_other"] = R["contact"] - R["c_ntap"] - R["c_ptap"] - R["c_pdiff"] - R["c_ndiff"] - R["c_poly"]
    R["via4m"], R["via4c"] = R["via4"] - R["fuse"], R["via4"] & R["fuse"]
    derived = {n: n for n in ["ntap", "ptap", "via4m", "via4c"] + [k for _, k in KINDS]}
    gone = {}
    for layer, box in without:
        gone.setdefault(layer, kdb.Region()).insert(box)
    for layer, reg in gone.items():
        R[layer] = R[layer] - reg
        derived[layer] = layer + "_without"
    for n, name in derived.items():
        l2n.register(R[n], name)
    for n in ("ntap", "ptap", "m1", "m2", "m3", "m4", "m5", "fuse"):
        l2n.connect(R[n])
    conns = [("ntap", "c_ntap"), ("ptap", "c_ptap")] + [(k, "m1") for _, k in KINDS]
    conns += [("m1", "via1"), ("via1", "m2"), ("m2", "via2"), ("via2", "m3"), ("m3", "via3"), ("via3", "m4"), ("m4", "via4m"), ("via4m", "m5"), ("fuse", "via4c"), ("via4c", "m5")]
    for a, b in conns:
        l2n.connect(R[a], R[b])
    l2n.extract_netlist()
    return l2n, R


class Grid:
    """point -> index of the polygon that holds it"""

    def __init__(self, polys, cell):
        self.polys, self.cell, self.map = polys, cell, {}
        for i, p in enumerate(polys):
            b = p.bbox()
            for gx in range(b.left // cell, b.right // cell + 1):
                for gy in range(b.bottom // cell, b.top // cell + 1):
                    self.map.setdefault((gx, gy), []).append(i)

    def find(self, pt):
        for i in self.map.get((pt.x // self.cell, pt.y // self.cell), ()):
            if self.polys[i].bbox().contains(pt) and self.polys[i].inside(pt):
                return i
        return None


def add_to(d, k, n=1):
    d[k] = d.get(k, 0) + n


def n_dev(kinds):
    return sum(c for k, c in kinds.items() if k not in TAPS)


def net_graph(l2n, R, net, pad_points, dbu, zone, window=None):
    """zone(point) names the area of a point. With a window (a Box) only the part of the net inside it is looked at, and
    every metal piece that reaches the window's edge counts as fed from outside"""
    if window is None:
        def shapes(layer):
            return l2n.shapes_of_net(net, R[layer], True)
    else:
        wreg = kdb.Region(window)

        def shapes(layer):
            return l2n.shapes_of_net(net, R[layer], True) & wreg
    polys = {m: list(shapes(m).merged().each()) for m in METALS}
    grid = {m: Grid(polys[m], int(20.0 / dbu)) for m in METALS}
    wkind, wzone = {}, {}
    lost = 0
    for kind, layer in KINDS:
        for c in shapes(layer).each():
            pt = c.bbox().center()
            i = grid["m1"].find(pt)
            if i is None:
                lost += 1
                continue
            add_to(wkind.setdefault(("m1", i), {}), kind)
            add_to(wzone.setdefault(("m1", i), {}), zone(pt))
    for i, p in enumerate(polys["fuse"]):
        add_to(wkind.setdefault(("fuse", i), {}), "MIM top plate")
        add_to(wzone.setdefault(("fuse", i), {}), zone(p.bbox().center()))
    edges = {}
    cuts = {}
    for name, v, lo, up in LEVELS:
        n = 0
        for s in shapes(v).each():
            c = s.bbox().center()
            a, b = grid[lo].find(c), grid[up].find(c)
            n += 1
            if a is None or b is None:
                lost += 1
                continue
            e = edges.setdefault(((lo, a), (up, b)), [0, name, s.bbox(), v])
            e[0] += 1
        cuts[name] = n
    adj = {}
    for (a, b), e in edges.items():
        adj.setdefault(a, []).append((b, e))
        adj.setdefault(b, []).append((a, e))
    root = "PAD"
    adj[root] = []
    for pt in pad_points:
        i = grid["m5"].find(pt) if window is None or window.contains(pt) else None
        if i is not None:
            e = [2, "pad", kdb.Box(pt, pt), None]
            adj[root].append((("m5", i), e))
            adj.setdefault(("m5", i), []).append((root, e))
    if window is not None:
        for m in METALS:
            for i, p in enumerate(polys[m]):
                b = p.bbox()
                if b.left <= window.left or b.bottom <= window.bottom or b.right >= window.right or b.top >= window.top:
                    e = [2, "edge of the window", b, None]
                    adj[root].append(((m, i), e))
                    adj.setdefault((m, i), []).append((root, e))
    # bridges by an iterative depth-first search from the pad
    tin, low, parent = {root: 0}, {root: 0}, {root: (None, None)}
    order = [root]
    stack = [(root, iter(adj[root]))]
    t = 1
    while stack:
        u, it = stack[-1]
        moved = False
        for v, e in it:
            if v not in tin:
                tin[v] = low[v] = t
                t += 1
                parent[v] = (u, e)
                order.append(v)
                stack.append((v, iter(adj.get(v, ()))))
                moved = True
                break
            if v != parent[u][0]:
                low[u] = min(low[u], tin[v])
        if not moved:
            stack.pop()
            if stack:
                p = stack[-1][0]
                low[p] = min(low[p], low[u])
    sub_k, sub_z, box = {}, {}, {}
    for u in reversed(order):
        k, z = sub_k.setdefault(u, {}), sub_z.setdefault(u, {})
        for name, c in wkind.get(u, {}).items():
            add_to(k, name, c)
        for name, c in wzone.get(u, {}).items():
            add_to(z, name, c)
        b = box.get(u, kdb.Box())
        if u != root:
            b += polys[u[0]][u[1]].bbox()
        box[u] = b
        p = parent[u][0]
        if p is not None:
            pk, pz = sub_k.setdefault(p, {}), sub_z.setdefault(p, {})
            for name, c in k.items():
                add_to(pk, name, c)
            for name, c in z.items():
                add_to(pz, name, c)
            box[p] = box.get(p, kdb.Box()) + b
    total = sum(sub_k[root].values())
    total_dev = n_dev(sub_k[root])
    bridges = []
    for v in order[1:]:
        u, e = parent[v]
        if u != root and e[0] == 1 and low[v] > tin[u]:
            c = e[2].center()
            bridges.append(dict(level=e[1], x_um=round(c.x * dbu, 3), y_um=round(c.y * dbu, 3), terminals_cut_off=sum(sub_k[v].values()), device_terminals_cut_off=n_dev(sub_k[v]),
                                cut_off_by_kind=dict(sub_k[v]), cut_off_by_area=dict(sub_z[v]),
                                cut_off_box_um=[round(q * dbu, 1) for q in (box[v].left, box[v].bottom, box[v].right, box[v].top)],
                                far_side=(v[0], sc.inner_point(polys[v[0]][v[1]])), layer=e[3], via_box=e[2]))
    bridges.sort(key=lambda b: (-b["device_terminals_cut_off"], -b["terminals_cut_off"], b["level"], b["x_um"], b["y_um"]))
    hist_all = {"0": 0, "1-2": 0, "3-10": 0, "11-100": 0, "over 100": 0}
    hist_dev = dict(hist_all)
    by_level = {}
    for b in bridges:
        for h, w in ((hist_all, b["terminals_cut_off"]), (hist_dev, b["device_terminals_cut_off"])):
            h["0" if w == 0 else "1-2" if w <= 2 else "3-10" if w <= 10 else "11-100" if w <= 100 else "over 100"] += 1
        add_to(by_level, b["level"])
    # bridges in series that cut off the same part are one place to look at
    parts = []
    for b in bridges:
        key = (b["device_terminals_cut_off"], b["terminals_cut_off"], tuple(sorted(b["cut_off_by_kind"].items())))
        if parts and parts[-1]["key"] == key:
            parts[-1]["bridges_in_series"] += 1
            parts[-1]["vias"].append((b["level"], b["x_um"], b["y_um"]))
        else:
            parts.append(dict(key=key, bridges_in_series=1, vias=[(b["level"], b["x_um"], b["y_um"])], first=b))
    return dict(polygons={m: len(polys[m]) for m in METALS}, cuts=cuts, terminals=total, device_terminals=total_dev, terminals_by_kind=dict(sub_k[root]), terminals_by_area=dict(sub_z[root]),
                reached_from_pad=len(order) - 1, nodes=sum(len(polys[m]) for m in METALS), connections=len(edges), connections_with_one_via=sum(1 for e in edges.values() if e[0] == 1),
                bridges=len(bridges), bridges_cutting_off_device_terminals=sum(1 for b in bridges if b["device_terminals_cut_off"] > 0), bridges_by_level=by_level,
                bridges_by_terminals_cut_off=hist_all, bridges_by_device_terminals_cut_off=hist_dev,
                largest_share_cut_off=round(max((b["terminals_cut_off"] for b in bridges), default=0) / total, 4) if total else 0.0,
                largest_device_share_cut_off=round(bridges[0]["device_terminals_cut_off"] / total_dev, 4) if bridges and total_dev else 0.0,
                parts=parts, unresolved_cuts=lost)


def public(r):
    """the JSON form of a net's result"""
    out = {k: v for k, v in r.items() if k != "parts"}
    out["worst"] = []
    for p in r["parts"][:60]:
        b = p["first"]
        out["worst"].append(dict(bridges_in_series=p["bridges_in_series"], vias=p["vias"][:8], **{k: b[k] for k in ("terminals_cut_off", "device_terminals_cut_off", "cut_off_by_kind", "cut_off_by_area", "cut_off_box_um")}))
    return out


def same_net(a, b):
    return a is not None and b is not None and (a.circuit().name, a.cluster_id) == (b.circuit().name, b.cluster_id)


def measure(ly, top, sig_of_point, confirm=0, window=None, window_nets=()):
    dbu = ly.dbu
    l2n, R = extract(ly, top)
    log("extracted")
    nets = {}
    for b in sc.openings(ly, top):
        c = b.center()
        net = l2n.probe_net(R["m5"], kdb.DPoint(c.x * dbu, c.y * dbu))
        if net is None:
            continue
        d = nets.setdefault((net.circuit().name, net.cluster_id), dict(net=net, signals=set(), points=[]))
        d["signals"].add(sig_of_point(c))
        d["points"].append(c)
    res, todo = {}, {}
    for d in nets.values():
        name = " + ".join(sorted(d["signals"]))
        if window is not None:
            if not any(s.split(" ")[0] in window_nets for s in d["signals"]):
                continue
            name = " + ".join(sorted({s.split(" ")[0] for s in d["signals"]})) + " inside the window"
            r = net_graph(l2n, R, d["net"], d["points"], dbu, lambda pt: dc.zone_of(ly, top, pt), window)
            res[name] = public(r)
            log(name, "nodes", r["nodes"], "reached", r["reached_from_pad"], "device terminals", r["device_terminals"], "one-via connections", r["connections_with_one_via"], "bridges", r["bridges"],
                "cutting off devices", r["bridges_cutting_off_device_terminals"])
            continue
        if any(s in SKIP for s in d["signals"]):
            continue
        r = net_graph(l2n, R, d["net"], d["points"], dbu, lambda pt: dc.zone_of(ly, top, pt))
        res[name] = public(r)
        log(name, "nodes", r["nodes"], "terminals", r["terminals"], "device terminals", r["device_terminals"], "one-via connections", r["connections_with_one_via"], "bridges", r["bridges"],
            "of them cutting off device terminals", r["bridges_cutting_off_device_terminals"])
        for k, p in enumerate(r["parts"][:confirm]):
            todo.setdefault(k, []).append((name, d["points"][0], p["first"], {kind: r["terminals_by_kind"].get(kind, 0) for kind, _ in KINDS}))
    del l2n
    for k in sorted(todo):
        x, Rx = extract(ly, top, [(b["layer"], b["via_box"]) for _, _, b, _ in todo[k]])
        for name, pad, b, base in todo[k]:
            n_pad = x.probe_net(Rx["m5"], kdb.DPoint(pad.x * dbu, pad.y * dbu))
            layer, pt = b["far_side"]
            split = not same_net(n_pad, x.probe_net(Rx[layer], kdb.DPoint(pt.x * dbu, pt.y * dbu)))
            lost = {kind: base[kind] - x.shapes_of_net(n_pad, Rx[lay], True).count() for kind, lay in KINDS}
            lost = {kind: c for kind, c in lost.items() if c}
            want = {kind: c for kind, c in b["cut_off_by_kind"].items() if kind != "MIM top plate" and c}
            res[name].setdefault("confirmed_by_re_extraction", []).append(dict(level=b["level"], x_um=b["x_um"], y_um=b["y_um"], graph_cut_off_by_kind=want, lost_from_the_pad_net_by_kind=lost,
                                                                             far_side_leaves_the_net=bool(split), same=bool(split) and lost == want))
            log("without", b["level"], (b["x_um"], b["y_um"]), "on", name, "-> lost from the pad's net", lost, "| graph", want, "| same" if split and lost == want else "| DIFFERENT")
        del x
    return res


def selftest():
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("T")
    li = {n: ly.layer(*ld) for n, ld in sc.L.items()}
    li["poly"] = ly.layer(*POLY)
    lpad = ly.layer(*sc.PAD)

    def box(layer, x1, y1, x2, y2):
        top.shapes(layer if isinstance(layer, int) else li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

    def via(v, x, y):
        box(v, x, y, x + 0.26, y + 0.26)

    def tap(x, y):
        """p+ tap with a contact under Metal1 at (x, y)"""
        box("comp", x, y, x + 1, y + 1), box("pplus", x - 0.2, y - 0.2, x + 1.2, y + 1.2), box("contact", x + 0.3, y + 0.3, x + 0.52, y + 0.52)

    box("m5", 0, 0, 60, 60), box(lpad, 0, 0, 60, 60)
    box("m5", 60, 10, 100, 11)                                   # pad to the trunk
    # trunk: Metal5 -> one Via4 -> Metal4 -> ... -> Metal1 (two vias on every lower level)
    box("m4", 99, 10, 100, 11), via("via4", 99.3, 10.3)
    for v, m in (("via3", "m3"), ("via2", "m2"), ("via1", "m1")):
        box(m, 99, 10, 100.6, 11), via(v, 99.1, 10.3), via(v, 99.6, 10.3)
    box("m1", 99, 10, 140, 11)
    tap(110, 10), tap(120, 10)
    # third tap behind one more single via: Metal1 -> Via1 -> Metal2 -> Via1 x2 -> Metal1 with a tap
    box("m2", 139, 10, 160, 11), via("via1", 139.4, 10.3)
    box("m1", 159, 10, 170, 11), via("via1", 159.1, 10.3), via("via1", 159.6, 10.3)
    tap(165, 10)
    # a loop on the trunk's Metal1 through polygons of its own: Via1 -> Metal2 -> Via2 -> Metal3 -> Via2 -> Metal2 -> Via1,
    # one via at each step: four one-via connections, none of them a bridge
    box("m2", 105, 10, 106, 20), via("via1", 105.3, 10.3), box("m2", 130, 10, 131, 20), via("via1", 130.3, 10.3)
    box("m3", 105, 19, 131, 20), via("via2", 105.3, 19.3), via("via2", 130.3, 19.3)
    # a PMOS source behind its own single via: trunk Metal1 -> Via1 -> Metal2 -> Via1 x2 -> Metal1 on p+ in an n-well
    box("m2", 125, 2, 126, 11), via("via1", 125.3, 10.3)
    box("m1", 124.6, 2, 126.4, 3), via("via1", 125.1, 2.3), via("via1", 125.6, 2.3)
    box("nwell", 120, 0, 130, 5), box("comp", 124.6, 2, 125.6, 3), box("pplus", 124.4, 1.8, 125.8, 3.2), box("contact", 124.75, 2.6, 124.97, 2.82)
    res = measure(ly, top, lambda c: "X", confirm=3)["X"]
    got = dict(terminals=res["terminals"], devices=res["device_terminals"], one_via=res["connections_with_one_via"], bridges=res["bridges"], with_devices=res["bridges_cutting_off_device_terminals"],
               worst=[(w["device_terminals_cut_off"], w["terminals_cut_off"], w["vias"][0][0]) for w in res["worst"]], split=[c["same"] for c in res["confirmed_by_re_extraction"]])
    exp = dict(terminals=4, devices=1, one_via=7, bridges=3, with_devices=2, worst=[(1, 4, "Via4"), (1, 1, "Via1"), (0, 1, "Via1")], split=[True, True, True])
    print("got     ", got)
    print("expected", exp)
    ok = got == exp
    # the loop's via taken out: the net must stay whole
    x, Rx = extract(ly, top, [("via2", kdb.DBox(105.3, 19.3, 105.56, 19.56).to_itype(ly.dbu))])
    whole = same_net(x.probe_net(Rx["m5"], kdb.DPoint(30, 30)), x.probe_net(Rx["m3"], kdb.DPoint(118, 19.5)))
    print("without one via of the loop the net stays whole:", whole)
    print("SELFTEST", "ok" if ok and whole else "FAILED")
    return 0 if ok and whole else 1


def main():
    global SKIP
    args = sys.argv[1:]
    if "--digital" in args:
        # also the nets of the DVDD and DVSS pads (the IO ring, the digital macro and the ADC's digital part)
        args.remove("--digital")
        SKIP = ("unused",)
    window, window_nets = None, ()
    if "--window" in args:
        # --window NET,NET:x1,y1,x2,y2 (um): only these pad nets, only inside the box; metal reaching the box's edge counts as fed
        i = args.index("--window")
        names, box = args[i + 1].split(":")
        window_nets = tuple(names.split(","))
        window = [float(q) for q in box.split(",")]
        del args[i:i + 2]
    confirm = 0
    if "--confirm" in args:
        i = args.index("--confirm")
        confirm = int(args[i + 1])
        del args[i:i + 2]
    path, boardpath, geompath, outpath = args[:4]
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

    wbox = kdb.DBox(*window).to_itype(dbu) if window else None
    res = dict(input=path, nets=measure(ly, top, sig_of_point, confirm, wbox, window_nets), not_analysed=list(SKIP), kinds=[k for k, _ in KINDS] + ["MIM top plate"], taps=list(TAPS),
               window_um=window, window_nets=list(window_nets))
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print(f"{'pad net':32s} {'terminals':>9s} {'devices':>8s} {'1-via conn.':>11s} {'bridges':>8s} {'with dev.':>9s}  worst by device terminals")
    for n, r in sorted(res["nets"].items()):
        w = r["worst"][0] if r["worst"] else None
        print(f"{n:32s} {r['terminals']:9d} {r['device_terminals']:8d} {r['connections_with_one_via']:11d} {r['bridges']:8d} {r['bridges_cutting_off_device_terminals']:9d}  "
              + (f"{w['vias'][0]} x{w['bridges_in_series']} cuts off {w['cut_off_by_kind']} in {w['cut_off_by_area']}" if w else "none"))
    print("CUT_BRIDGES_DONE", outpath)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    main()
