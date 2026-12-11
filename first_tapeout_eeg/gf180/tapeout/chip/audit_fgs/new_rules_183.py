#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): the rules that the organizers' precheck 1.8.3 (12/10) adds to its Magic
DRC through the PDK update (open_pdks 90e033ba -> 18519922), measured on the GDS itself with KLayout, so that the
precheck's own counts can be explained shape by shape. The design is only read.

  MSLOTn.1  metal wider than 30 um without slots. Three readings are measured side by side on every metal level:
            magic    the rule as added to gf180mcu-drc.tech ("maxwidth ... 30000 bend_ok"): a 30 x 30 um square
                     fits in the drawn metal; no exemption in the rule's text
            manual   the foundry rulebook, 14.6.3: the same, except the top metal under a pad opening and the MIM
                     bottom plate under FuseTop, each with 5 um around it
            deck     the PDK's KLayout deck (rule_decks/mslot.rb, the DRC the precheck gates on): the pad and MIM
                     areas are taken out of every metal level, and so is each via of the level below and above,
                     grown by 0.2 um; the square must fit in what is left
            Every place of the manual reading is listed with its size, the cells that draw it, its net (metal-only
            extraction, Metal1 to Metal5 with their vias and labels), the vias in it and the largest square free
            of vias.
  DF.18/19  deep n-well to diffusion spacing: the number of DNWELL shapes (no shape, no subject).

A plant test checks the method: a 31 x 31 um Metal2 square and a 29 x 200 um Metal2 bar are added in memory at a
free place; the first must be reported by all three readings, the second by none; a 31 x 31 um square with one
Via2 in its centre must be reported by magic and manual and not by deck.

usage: gf180/tools/venv310/bin/python -I new_rules_183.py CHIP.gds OUT.json
"""
import json
import sys

import klayout.db as kdb

METALS = [("Metal1", (34, 0)), ("Metal2", (36, 0)), ("Metal3", (42, 0)), ("Metal4", (46, 0)), ("Metal5", (81, 0))]
LABELS = {"Metal1": (34, 10), "Metal2": (36, 10), "Metal3": (42, 10), "Metal4": (46, 10), "Metal5": (81, 10)}
VIAS = {"Contact": (33, 0), "Via1": (35, 0), "Via2": (38, 0), "Via3": (40, 0), "Via4": (41, 0)}
BELOW = {"Metal1": "Contact", "Metal2": "Via1", "Metal3": "Via2", "Metal4": "Via3", "Metal5": "Via4"}
ABOVE = {"Metal1": "Via1", "Metal2": "Via2", "Metal3": "Via3", "Metal4": "Via4", "Metal5": None}
SLOTS = {"Metal1_Slot": (34, 3), "Metal2_Slot": (36, 3), "Metal3_Slot": (42, 3), "Metal4_Slot": (46, 3), "Metal5_Slot": (81, 3), "MetalTop_Slot": (53, 3)}
PAD = (37, 0)
FUSETOP = (75, 0)
DNWELL = (12, 0)
LIMIT = 30.0
TOP_METAL = "Metal5"
MIM_BOTTOM = "Metal4"


def region(ly, top, ld):
    li = ly.find_layer(*ld)
    if li is None:
        return kdb.Region()
    r = kdb.Region(top.begin_shapes_rec(li))
    r.merge()
    return r


def opened(r, d):
    """the part of r covered by 2d x 2d squares that fit in r (the deck's four one-direction sizings)"""
    return r.sized(0, -d, 2).sized(-d, 0, 2).sized(0, d, 2).sized(d, 0, 2).merged()


def eroded(r, d):
    return r.sized(0, -d, 2).sized(-d, 0, 2)


def owner(ly, top, li, box):
    names = {}
    it = top.begin_shapes_rec_touching(li, box)
    while not it.at_end():
        c = ly.cell(it.cell_index()).name
        names[c] = names.get(c, 0) + 1
        it.next()
    return dict(sorted(names.items(), key=lambda kv: -kv[1])[:4])


def free_square(r, vias, dbu):
    """side (um) of the largest square that fits in r without a via (grown by 0.2 um) under it"""
    free = r - vias
    lo, hi = 0, int(round(40 / dbu))
    if not eroded(free, hi).is_empty():
        return 2 * hi * dbu
    while hi - lo > int(round(0.05 / dbu)):
        mid = (lo + hi) // 2
        if eroded(free, mid).is_empty():
            hi = mid
        else:
            lo = mid
    return round(2 * lo * dbu, 2)


def readings(ly, top, extra=None):
    """per metal level: the three readings as regions, plus the layers they used"""
    dbu = ly.dbu
    d = int(round(LIMIT / 2 / dbu))
    g5 = int(round(5 / dbu))
    g02 = int(round(0.2 / dbu))
    metal = {n: region(ly, top, ld) for n, ld in METALS}
    if extra:
        for n, boxes in extra.items():
            if n in metal:
                for b in boxes:
                    metal[n].insert(b)
                metal[n].merge()
    via = {n: region(ly, top, ld) for n, ld in VIAS.items()}
    if extra:
        for n, boxes in extra.items():
            if n in via:
                for b in boxes:
                    via[n].insert(b)
    padr = region(ly, top, PAD)
    fuse = region(ly, top, FUSETOP)
    pad_ex = (metal[TOP_METAL] & padr).sized(g5)
    mim_ex = (metal[MIM_BOTTOM] & fuse).sized(g5)
    dont_slot = (pad_ex | mim_ex).merged()
    out = {}
    for n, _ in METALS:
        large = opened(metal[n], d)
        magic = large
        if n == TOP_METAL:
            manual = opened(large - pad_ex, d)
        elif n == MIM_BOTTOM:
            manual = opened(large - mim_ex, d)
        else:
            manual = large
        vb = via[BELOW[n]].sized(g02)
        va = via[ABOVE[n]].sized(g02) if ABOVE[n] else kdb.Region()
        deck = opened(large - dont_slot - vb - va, d)
        out[n] = dict(magic=magic, manual=manual, deck=deck, vias=(vb | va), nvia_below=via[BELOW[n]], nvia_above=via[ABOVE[n]] if ABOVE[n] else kdb.Region(),
                      metal=metal[n])
    return out, padr, fuse, pad_ex, mim_ex


def nets(ly, top):
    """metal-only extraction (Metal1..5, Via1..4, labels); returns probe(layer name, x_um, y_um) -> net name"""
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    l2n.threads = 4
    L = {}
    for n, ld in METALS:
        L[n] = l2n.make_polygon_layer(ly.find_layer(*ld), n)
        l2n.connect(L[n])
    for n in ("Via1", "Via2", "Via3", "Via4"):
        L[n] = l2n.make_polygon_layer(ly.find_layer(*VIAS[n]), n)
    for lo, v, hi in (("Metal1", "Via1", "Metal2"), ("Metal2", "Via2", "Metal3"), ("Metal3", "Via3", "Metal4"), ("Metal4", "Via4", "Metal5")):
        l2n.connect(L[lo], L[v])
        l2n.connect(L[v], L[hi])
    for n, ld in LABELS.items():
        li = ly.find_layer(*ld)
        if li is not None:
            t = l2n.make_text_layer(li, n + "_label")
            l2n.connect(L[n], t)
    l2n.extract_netlist()

    def probe(layer, x, y):
        net = l2n.probe_net(L[layer], kdb.DPoint(x, y))
        if net is None:
            return None
        return net.expanded_name()
    return probe


def classify(one, padr, fuse, dbu):
    a = one.area()
    if a and (one & padr).area() > 0.5 * a:
        return "under a pad opening"
    if not (one & fuse).is_empty():
        return "over or under a MIM capacitor"
    return "other"


def measure(ly, top, with_nets=True):
    dbu = ly.dbu
    d = int(round(LIMIT / 2 / dbu))
    rd, padr, fuse, pad_ex, mim_ex = readings(ly, top)
    probe = nets(ly, top) if with_nets else None
    res = dict(limit_um=LIMIT, layers={}, slot_marks={}, exempt=dict(top_metal_under_pad_um2=round(pad_ex.area() * dbu * dbu, 1),
               mim_bottom_under_fusetop_um2=round(mim_ex.area() * dbu * dbu, 1)))
    for n, ld in METALS:
        li = ly.find_layer(*ld)
        r = rd[n]
        row = dict(magic_places=r["magic"].count(), magic_area_um2=round(r["magic"].area() * dbu * dbu, 1), manual_places=r["manual"].count(),
                   manual_area_um2=round(r["manual"].area() * dbu * dbu, 1), deck_places=r["deck"].count(), deck_area_um2=round(r["deck"].area() * dbu * dbu, 1))
        kinds_magic = {}
        for p in r["magic"].each():
            k = classify(kdb.Region(p), padr, fuse, dbu)
            kinds_magic[k] = kinds_magic.get(k, 0) + 1
        row["magic_by_kind"] = kinds_magic
        lst = []
        for p in r["manual"].each():
            one = kdb.Region(p)
            b = p.bbox()
            core = eroded(one, d - 1)
            q = next(core.each()).bbox().center() if not core.is_empty() else b.center()
            nb = (r["nvia_below"] & one).count()
            na = (r["nvia_above"] & one).count()
            lst.append(dict(bbox_um=[round(b.left * dbu, 3), round(b.bottom * dbu, 3), round(b.right * dbu, 3), round(b.top * dbu, 3)],
                            w_um=round(b.width() * dbu, 3), h_um=round(b.height() * dbu, 3), area_um2=round(one.area() * dbu * dbu, 1),
                            kind=classify(one, padr, fuse, dbu), cells=owner(ly, top, li, b), vias_below=nb, vias_above=na,
                            largest_via_free_square_um=free_square(one, r["vias"] & kdb.Region(b.enlarged(10, 10)), dbu),
                            net=probe(n, q.x * dbu, q.y * dbu) if probe else None))
        kinds = {}
        for x in lst:
            kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        row["manual_by_kind"] = kinds
        row["manual_list"] = lst
        res["layers"][n] = row
        print(f"{n}: magic {row['magic_places']} places {kinds_magic}; manual {row['manual_places']} {kinds}; deck {row['deck_places']}", flush=True)
    for n, ld in SLOTS.items():
        res["slot_marks"][n] = region(ly, top, ld).count()
    res["dnwell_shapes"] = region(ly, top, DNWELL).count()
    print("slot mark shapes:", res["slot_marks"], "| DNWELL shapes:", res["dnwell_shapes"], flush=True)
    return res


def selftest(ly, top):
    dbu = ly.dbu
    d = int(round(LIMIT / 2 / dbu))
    bb = top.bbox()
    m = {n: region(ly, top, ld) for n, ld in METALS}
    allm = m["Metal1"] | m["Metal2"] | m["Metal3"]
    u = lambda v: int(round(v / dbu))  # noqa: E731
    free = None
    y = bb.bottom + u(400)
    while free is None and y + u(80) < bb.top - u(400):
        x = bb.left + u(400)
        while x + u(340) < bb.right - u(400):
            box = kdb.Box(x, y, x + u(340), y + u(80))
            if (allm & kdb.Region(box)).is_empty():
                free = box
                break
            x += u(50)
        y += u(50)
    if free is None:
        return dict(ok=False, why="no free place")
    x0, y0 = free.left, free.bottom
    s31 = kdb.Box(x0 + u(5), y0 + u(5), x0 + u(36), y0 + u(36))
    s29 = kdb.Box(x0 + u(50), y0 + u(5), x0 + u(250), y0 + u(34))
    sv = kdb.Box(x0 + u(270), y0 + u(5), x0 + u(301), y0 + u(36))
    c = sv.center()
    v2 = kdb.Box(c.x - u(0.13), c.y - u(0.13), c.x + u(0.13), c.y + u(0.13))
    rd, *_ = readings(ly, top, extra={"Metal2": [s31, s29, sv], "Via2": [v2]})

    def hit(reading, box):
        return not (rd["Metal2"][reading] & kdb.Region(box)).is_empty()
    st = dict(planted_at_um=[round(x0 * dbu, 1), round(y0 * dbu, 1)])
    for nm, box in (("square_31um", s31), ("bar_29um", s29), ("square_31um_with_one_via", sv)):
        st[nm] = {k: hit(k, box) for k in ("magic", "manual", "deck")}
    st["ok"] = (st["square_31um"] == dict(magic=True, manual=True, deck=True) and st["bar_29um"] == dict(magic=False, manual=False, deck=False)
                and st["square_31um_with_one_via"] == dict(magic=True, manual=True, deck=False))
    return st


def main():
    path, outpath = sys.argv[1:3]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.cell("chip_top")
    res = measure(ly, top)
    res["selftest"] = selftest(ly, top)
    print("self-test:", res["selftest"], flush=True)
    json.dump(res, open(outpath, "w"), indent=1)
    for n, row in res["layers"].items():
        for x in row["manual_list"]:
            if x["kind"] == "other":
                print(f"  {n} {x['w_um']:.1f} x {x['h_um']:.1f} um at ({x['bbox_um'][0]:.0f}, {x['bbox_um'][1]:.0f}) net {x['net']} cells {list(x['cells'])[:2]} "
                      f"vias below/above {x['vias_below']}/{x['vias_above']} largest via-free square {x['largest_via_free_square_um']} um")


if __name__ == "__main__":
    main()
