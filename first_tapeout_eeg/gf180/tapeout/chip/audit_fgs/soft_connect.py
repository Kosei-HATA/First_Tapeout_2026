#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): connections that exist only through a well or the substrate.

The LVS extraction joins everything tied to one n-well, and everything tied to the substrate, into one net.
A part of a net that hangs on the rest only through the well (kilo-ohms per square) or through the substrate
passes LVS all the same. A metal edit, such as the replaced bond pads and the trimmed clamp metal of this GDS,
can leave such a part behind. This script extracts the chip with the conductors only, drawn layers (datatype
0, so no fill):

  tap diffusion (n+ in n-well; p+ outside n-well), Contact, Metal1..5, Via1..4; Via4 on FuseTop joins Metal5
  to the MIM top plate (FuseTop), not to Metal4. Wells and substrate join nothing.

and probes, in that extraction, the net of every tap (a tap's merged polygon is one conductor, so one probe
each) and of Metal5 at the centre of each of the 72 bond openings. A net that does not reach the top cell is
told apart per instance by the subcircuit path the probe returns.

  wells        for each n-well (merged, flat): the nets of its n+ taps. More than one net = the well joins
               nets that are separate in metal. No tap = floating well.
  substrate    the nets of the p+ taps outside n-well: which pads they reach, and those that reach none.
  pads         which of the 72 pads are one net in metal, by signal (board_map.json, wire_geom.json).

Self-test, on the same layout with three plants outside the die: a well with two taps on two metal islands
(wells with more than one net + 1), a well with no tap (+ 1), a p+ tap on a metal island (substrate nets + 1).
And the AVDD pads must not be on the net of the AVSS pads (the MIM plates are kept apart).

usage: gf180/tools/venv310/bin/python -I soft_connect.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json
"""
import json
import re
import sys
import time

import klayout.db as kdb

L = dict(comp=(22, 0), nwell=(21, 0), dnwell=(12, 0), lvpwell=(204, 0), pplus=(31, 0), nplus=(32, 0), contact=(33, 0), m1=(34, 0), via1=(35, 0), m2=(36, 0), via2=(38, 0),
         m3=(42, 0), via3=(40, 0), m4=(46, 0), via4=(41, 0), m5=(81, 0), fuse=(75, 0))
PAD = (37, 0)
GRID = 100.0             # um, cell of the lookup grid for the wells
T0 = time.time()
UNRESOLVED = {}


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def flat(ly, top, ld):
    li = ly.find_layer(*ld)
    r = kdb.Region()
    if li is not None:
        r.insert(top.begin_shapes_rec(li))
    r.merge()
    return r


def extract(ly, top):
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    l2n.threads = 4
    R = {}
    for n, ld in L.items():
        li = ly.find_layer(*ld)
        R[n] = l2n.make_polygon_layer(li, n) if li is not None else l2n.make_layer(n)
    R["ntap"] = (R["comp"] & R["nplus"]) & R["nwell"]
    R["ptap"] = (R["comp"] & R["pplus"]) - R["nwell"]
    R["via4m"] = R["via4"] - R["fuse"]
    R["via4c"] = R["via4"] & R["fuse"]
    for n in ("ntap", "ptap", "via4m", "via4c"):
        l2n.register(R[n], n)
    for n in ("ntap", "ptap", "m1", "m2", "m3", "m4", "m5", "fuse"):
        l2n.connect(R[n])
    for a, b in (("ntap", "contact"), ("ptap", "contact"), ("contact", "m1"), ("m1", "via1"), ("via1", "m2"), ("m2", "via2"), ("via2", "m3"), ("m3", "via3"), ("via3", "m4"),
                 ("m4", "via4m"), ("via4m", "m5"), ("fuse", "via4c"), ("via4c", "m5")):
        l2n.connect(R[a], R[b])
    l2n.extract_netlist()
    return l2n, R


def inner_point(p):
    for t in p.decompose_trapezoids():
        c = t.bbox().center()
        if p.inside(c):
            return c
    for t in p.decompose_trapezoids():
        pts = list(t.each_point())
        if len(pts) >= 3:
            c = kdb.Point((pts[0].x + pts[1].x + pts[2].x) // 3, (pts[0].y + pts[1].y + pts[2].y) // 3)
            if p.inside(c):
                return c
    return None


def ident(l2n, layer, c, dbu):
    """(identity, name, cell) of the net at a point (database units); the identity keeps the subcircuit path
    of a net that does not reach the top cell, so two instances of one cell are told apart"""
    path = []
    net = l2n.probe_net(layer, kdb.DPoint(c.x * dbu, c.y * dbu), path)
    if net is None:
        return None, None, None
    cname = net.circuit().name
    if any(s is None for s in path):
        # the probe gave no usable path: keep this tap as a net of its own (never hides a second net in a well;
        # a well with two such taps is listed and looked at by hand)
        UNRESOLVED[cname] = UNRESOLVED.get(cname, 0) + 1
        return (cname, net.cluster_id, ("at", c.x, c.y)), net.expanded_name(), cname
    return (cname, net.cluster_id, tuple(s.id() for s in path)), net.expanded_name(), cname


def openings(ly, top):
    dbu = ly.dbu
    out = []
    for p in flat(ly, top, PAD).each():
        b = p.bbox()
        if p.is_box() and abs(b.width() * dbu - 60) < 0.01 and abs(b.height() * dbu - 60) < 0.01:
            out.append(b)
    return out


def bbox_um(b, dbu):
    return [round(b.left * dbu, 2), round(b.bottom * dbu, 2), round(b.right * dbu, 2), round(b.top * dbu, 2)]


def measure(ly, top, sig_of_finger, pads_mm, die_centre):
    dbu = ly.dbu
    x1, R = extract(ly, top)
    log("extracted")
    # pads
    op = openings(ly, top)
    padkey, pad_rows = {}, []
    for b in op:
        c = b.center()
        key, name, cell = ident(x1, R["m5"], c, dbu)
        f = None
        if pads_mm is not None:
            x, y = (c.x - die_centre.x) * dbu * 1e-3, (c.y - die_centre.y) * dbu * 1e-3
            d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
            if d > 0.01:
                f = None
        s = sig_of_finger.get(f, "?")
        padkey.setdefault(key, set()).add(s)
        pad_rows.append((f, s, key))
    padname = {k: " + ".join(sorted(v)) for k, v in padkey.items()}
    per_signal = {}
    for f, s, key in pad_rows:
        per_signal.setdefault(s, set()).add(key)
    pads = dict(openings=len(op), matched_to_fingers=sum(1 for f, _, _ in pad_rows if f), nets=len(padkey),
                nets_per_signal={s: len(v) for s, v in sorted(per_signal.items())},
                nets_with_more_than_one_signal=sorted(n for n in padname.values() if " + " in n))
    log("pads:", pads)

    def kind(key, name, cell):
        if key in padname:
            return "pad net " + padname[key]
        return f"no pad (cell {cell})"

    nwell = flat(ly, top, L["nwell"])
    comp, nplus, pplus = flat(ly, top, L["comp"]), flat(ly, top, L["nplus"]), flat(ly, top, L["pplus"])
    ntap = ((comp & nplus) & nwell).merged()
    ptap = ((comp & pplus) - nwell).merged()
    contact = flat(ly, top, L["contact"])
    no_contact = dict(ntap=ntap.not_interacting(contact).count(), ptap=ptap.not_interacting(contact).count())
    log("taps:", ntap.count(), "n+ in n-well,", ptap.count(), "p+ outside; without a contact:", no_contact)
    # substrate taps by net
    sub = {}
    for p in ptap.each():
        key, name, cell = ident(x1, R["ptap"], inner_point(p), dbu)
        d = sub.setdefault(key, dict(kind=kind(key, name, cell), name=name, taps=0, area=0.0, bbox=p.bbox()))
        d["taps"] += 1
        d["area"] += p.area() * dbu * dbu
        d["bbox"] = d["bbox"] + p.bbox()
    sub_kinds = {}
    for d in sub.values():
        k = sub_kinds.setdefault(d["kind"], dict(nets=0, taps=0, area_um2=0.0))
        k["nets"] += 1
        k["taps"] += d["taps"]
        k["area_um2"] = round(k["area_um2"] + d["area"], 1)
    sub_nopad = sorted((dict(kind=d["kind"], name=d["name"], taps=d["taps"], area_um2=round(d["area"], 2), bbox_um=bbox_um(d["bbox"], dbu))
                        for d in sub.values() if d["kind"].startswith("no pad")), key=lambda d: -d["area_um2"])
    log("substrate taps by net:", sub_kinds)
    # wells
    wl = list(nwell.each())
    g = int(round(GRID / dbu))
    grid = {}
    for i, w in enumerate(wl):
        b = w.bbox()
        for gx in range(b.left // g, b.right // g + 1):
            for gy in range(b.bottom // g, b.top // g + 1):
                grid.setdefault((gx, gy), []).append(i)
    per_well = {}
    lost = 0
    for p in ntap.each():
        c = inner_point(p)
        key, name, cell = ident(x1, R["ntap"], c, dbu)
        for i in grid.get((c.x // g, c.y // g), []):
            if wl[i].inside(c):
                per_well.setdefault(i, {}).setdefault(key, [kind(key, name, cell), name, 0])[2] += 1
                break
        else:
            lost += 1
    well_kinds, bridging, nopad = {}, [], []
    for i, w in enumerate(wl):
        nets = per_well.get(i, {})
        if not nets:
            k = "no tap"
        elif len(nets) > 1:
            k = "more than one net"
            bridging.append(dict(bbox_um=bbox_um(w.bbox(), dbu), nets=sorted(f"{v[0]} [{v[1]}] x{v[2]}" for v in nets.values())))
        else:
            v = next(iter(nets.values()))
            k = v[0]
            if k.startswith("no pad"):
                nopad.append(dict(bbox_um=bbox_um(w.bbox(), dbu), area_um2=round(w.area() * dbu * dbu, 1), kind=k, name=v[1], taps=v[2]))
        d = well_kinds.setdefault(k, dict(wells=0, area_um2=0.0))
        d["wells"] += 1
        d["area_um2"] = round(d["area_um2"] + w.area() * dbu * dbu, 1)
    log("wells by net:", well_kinds, "| taps not placed in a well:", lost, "| probes without a path, by cell:", dict(UNRESOLVED))
    return dict(pads=pads, taps=dict(ntap=ntap.count(), ptap=ptap.count(), without_contact=no_contact, ntap_not_in_a_well=lost),
                substrate=dict(by_kind=sub_kinds, nets=len(sub), no_pad=sub_nopad[:200]),
                wells=dict(count=len(wl), by_kind=well_kinds, more_than_one_net=bridging, no_tap=well_kinds.get("no tap", dict(wells=0))["wells"],
                           no_pad=sorted(nopad, key=lambda d: -d["area_um2"])[:200]),
                probes_without_path=dict(UNRESOLVED), dnwell_shapes=flat(ly, top, L["dnwell"]).count(), lvpwell_shapes=flat(ly, top, L["lvpwell"]).count()), padname


def plant(ly, top):
    """three plants 200 um right of the die: (a) a well with two taps on two metal islands, (b) a well with no
    tap, (c) a p+ tap on a metal island"""
    dbu = ly.dbu
    bb = top.bbox()
    x0, y0 = bb.right + int(200 / dbu), bb.bottom + int(100 / dbu)
    li = {n: ly.layer(*ld) for n, ld in L.items()}

    def box(n, x, y, w, h):
        top.shapes(li[n]).insert(kdb.Box(x0 + int(round(x / dbu)), y0 + int(round(y / dbu)), x0 + int(round((x + w) / dbu)), y0 + int(round((y + h) / dbu))))
    box("nwell", 0, 0, 20, 10)
    for x in (3, 13):
        box("comp", x, 3, 2, 2)
        box("nplus", x - 0.5, 2.5, 3, 3)
        box("contact", x + 0.9, 3.9, 0.22, 0.22)
        box("m1", x, 3, 2, 2)
    box("nwell", 0, 30, 20, 10)
    box("comp", 3, 60, 2, 2)
    box("pplus", 2.5, 59.5, 3, 3)
    box("contact", 3.9, 60.9, 0.22, 0.22)
    box("m1", 3, 60, 2, 2)


def main():
    gds, mappath, geompath, outpath = sys.argv[1:5]
    sig = {int(r[0]): re.sub(r" \(\d\)$", "", str(r[5])) for r in json.load(open(mappath))}
    pads_mm = dict(json.load(open(geompath))["geometry"])["pads"]
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    centre = top.bbox().center()
    log("read", top.name, "die centre (um)", centre.x * ly.dbu, centre.y * ly.dbu)
    res, padname = measure(ly, top, sig, pads_mm, centre)
    names = set(padname.values())
    res["mim_plates_apart"] = bool(not any("AVDD" in n and "AVSS" in n for n in names) and not any("DVDD" in n and "DVSS" in n for n in names))
    plant(ly, top)
    t, _ = measure(ly, top, sig, pads_mm, centre)
    res["selftest"] = dict(wells_more_than_one_net_plus_1=len(t["wells"]["more_than_one_net"]) - len(res["wells"]["more_than_one_net"]) == 1,
                           wells_no_tap_plus_1=t["wells"]["no_tap"] - res["wells"]["no_tap"] == 1,
                           substrate_nets_plus_1=t["substrate"]["nets"] - res["substrate"]["nets"] == 1,
                           pads_unchanged=t["pads"] == res["pads"], mim_plates_apart=res["mim_plates_apart"])
    res["selftest"]["ok"] = all(res["selftest"].values())
    json.dump(res, open(outpath, "w"), indent=1)
    print("wells with more than one net:", len(res["wells"]["more_than_one_net"]), "| wells with no tap:", res["wells"]["no_tap"],
          "| substrate nets:", res["substrate"]["nets"], "| supply plates apart:", res["mim_plates_apart"])
    print("self-test:", res["selftest"])


if __name__ == "__main__":
    main()
