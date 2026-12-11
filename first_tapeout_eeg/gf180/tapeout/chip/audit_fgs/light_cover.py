#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): how much of the junctions a bare die shows to light.

The chip is ordered as a bare die bonded on a board (chip on board). Light that reaches silicon makes a
photocurrent in every junction; on a node with a high source impedance (the electrode inputs) this is an
offset, and with mains-powered lighting a 100 / 120 Hz interferer. No deck looks at this. The script measures,
on the submitted layout:

  cover       the union of Metal1..Metal5, drawn and fill (datatypes 0 and 4): where no light reaches silicon
              from straight above. Open share of the die and of each block, measured tile by tile (TILE_UM;
              a tile belongs to the area that holds its centre) with a tiling processor; the tiles also give
              the map of the open share.
  junctions   n+ diffusion outside n-well and p+ diffusion inside n-well (the deck's n_diode / p_diode: comp
              under the implant, minus Poly2), and n-well. Total and open (not under any metal), per block.
  pad nets    for each of the 72 pads: the junction area on its net (through all metal, real stack: a Via4 on
              a MIM top plate joins Metal5 to the plate only) and the open part of it.
  internal    the nets without a pad that have the largest open junction area.

Photocurrent is not computed here: the report multiplies the open areas by a stated current density. The open
area is a lower bound of what collects light: carriers made in open silicon near a covered junction diffuse
to it.

Self-test (--selftest), on a drawn test layout: a 4 x 4 um n+ diode on a pad net, half under drawn Metal2
(open 8 um2), a second one fully under fill Metal3 (open 0), a p+ diode in n-well with no metal over it
except its contact's Metal1 (open = area minus the Metal1 overlap); the covered area of the whole test layout from
the tiles against the hand-computed union.

usage: gf180/tools/venv310/bin/python -I light_cover.py CHIP.gds BOARD_MAP.json WIRE_GEOM.json OUT.json
       gf180/tools/venv310/bin/python -I light_cover.py --selftest
"""
import json
import os
import sys
import time

import klayout.db as kdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dfm_cuts as dc  # noqa: E402
import soft_connect as sc  # noqa: E402

LD = dict(comp=(22, 0), dnwell=(12, 0), nwell=(21, 0), lvpwell=(204, 0), poly=(30, 0), nplus=(32, 0), pplus=(31, 0), res_mk=(110, 5), fuse=(75, 0), contact=(33, 0),
          m1=(34, 0), via1=(35, 0), m2=(36, 0), via2=(38, 0), m3=(42, 0), via3=(40, 0), m4=(46, 0), via4=(41, 0), m5=(81, 0))
FILL = dict(m1=(34, 4), m2=(36, 4), m3=(42, 4), m4=(46, 4), m5=(81, 4))
PADMARK = (250, 250)      # scratch layer for the 72 bond openings (in memory only)
METALS = ("m1", "m2", "m3", "m4", "m5")
TILE_UM = 20.0
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def region(ly, top, dss, ld):
    li = ly.find_layer(*ld)
    if li is None:
        li = ly.insert_layer(kdb.LayerInfo(*ld))
    return kdb.Region(kdb.RecursiveShapeIterator(ly, top, li), dss)


class Collect(kdb.TileOutputReceiver):
    def __init__(self):
        super().__init__()
        self.v = {}

    def put(self, ix, iy, tile, obj, dbu, clip):
        # the box belongs to the processor: keep a copy of its numbers, not the object
        self.v[(ix, iy)] = (kdb.Box(tile.left, tile.bottom, tile.right, tile.top), float(obj))


def cover_tiles(ly, top, tile_um):
    """{(ix, iy): dict(box, tile area, covered area, covered per layer)} in database units, by a tiling processor"""
    dbu = ly.dbu
    die = top.bbox()
    tp = kdb.TilingProcessor()
    tp.dbu = dbu
    tp.frame = kdb.DBox(die.left * dbu, die.bottom * dbu, die.right * dbu, die.top * dbu)
    tp.tile_size(tile_um, tile_um)
    tp.threads = 6
    for n in METALS:
        for tag, ld in (("d", LD[n]), ("f", FILL[n])):
            li = ly.find_layer(*ld)
            if li is None:
                li = ly.insert_layer(kdb.LayerInfo(*ld))
            tp.input(n + tag, kdb.RecursiveShapeIterator(ly, top, li))
    recs = {k: Collect() for k in ("tile", "cov") + METALS}
    for k, r in recs.items():
        tp.output("o_" + k, r)
    script = "_tile && (" + " ".join(f"var c_{n} = ({n}d + {n}f) & _tile;" for n in METALS)
    script += " _output(o_tile, to_f(_tile.area)); _output(o_cov, to_f((" + " + ".join(f"c_{n}" for n in METALS) + ").area)); "
    script += " ".join(f"_output(o_{n}, to_f(c_{n}.area));" for n in METALS) + " 1)"
    tp.queue(script)
    tp.execute("metal cover")
    out = {}
    for key, (box, a) in recs["tile"].v.items():
        # the tiles of the last row and column reach past the die: count the part inside
        out[key] = dict(box=box, area=float((box & die).area()), cov=recs["cov"].v[key][1], **{n: recs[n].v[key][1] for n in METALS})
    return out


def measure(ly, top, openings, sig_of_pad=None, tile_um=None):
    dbu = ly.dbu
    um2 = dbu * dbu
    tile_um = TILE_UM if tile_um is None else tile_um
    lp = ly.layer(*PADMARK)
    for b in openings:
        top.shapes(lp).insert(b)
    tiles = cover_tiles(ly, top, tile_um)
    log("tiles", len(tiles))
    dss = kdb.DeepShapeStore()
    dss.threads = 6
    R = {n: region(ly, top, dss, ld) for n, ld in LD.items()}
    R["padopen"] = region(ly, top, dss, PADMARK)
    R["n_diode"] = ((R["comp"] & R["nplus"]) - R["poly"]) - R["nwell"]
    R["p_diode"] = ((R["comp"] & R["pplus"]) - R["poly"]) & R["nwell"]
    R["all_nwell"] = (R["dnwell"] - R["lvpwell"]) + R["nwell"]
    R["ntap"] = ((R["comp"] & R["nplus"]) & R["all_nwell"]) - R["res_mk"]
    # the open part of a junction: minus each metal layer in turn (no union of the metals is built)
    for o, src in (("n_open", "n_diode"), ("p_open", "p_diode"), ("w_open", "nwell")):
        r = R[src]
        for n in METALS:
            r = (r - R[n]) - region(ly, top, dss, FILL[n])
        R[o] = r
        log(o, "done")
    R["via4n"] = R["via4"] - R["fuse"]
    R["via4c"] = R["via4"] & R["fuse"]
    zones = dc.areas(ly, top)
    die = top.bbox()
    res = dict(die_um2=round(die.area() * um2, 1), tile_um=tile_um, zones={},
               assumptions="cover = Metal1..5, datatypes 0 and 4; junction = comp under implant minus Poly2 (the deck's n_diode, p_diode); cover per area from tiles by their centre")
    by_zone = {}
    for t in tiles.values():
        for z in (dc.zone_of(ly, top, t["box"].center()), "whole die"):
            d = by_zone.setdefault(z, dict(area=0.0, cov=0.0, **{n: 0.0 for n in METALS}))
            for k in d:
                d[k] += t[k]
    nx, ny = max(k[0] for k in tiles) + 1, max(k[1] for k in tiles) + 1
    res["open_share_map"] = dict(nx=nx, ny=ny, rows=[[round(1 - tiles[(ix, iy)]["cov"] / tiles[(ix, iy)]["area"], 3) if (ix, iy) in tiles and tiles[(ix, iy)]["area"] else None for ix in range(nx)]
                                                    for iy in range(ny)])
    zall = dict(zones)
    zall["whole die"] = kdb.Region(die)
    for z, zr in zall.items():
        a = zr.area() * um2
        t = by_zone.get(z, dict(area=0.0, cov=0.0, **{n: 0.0 for n in METALS}))
        row = dict(area_um2=round(a, 1), tiles_area_um2=round(t["area"] * um2, 1), covered_um2=round(t["cov"] * um2, 1))
        row["open_share"] = round(1 - t["cov"] / t["area"], 4) if t["area"] else None
        row["cover_by_layer"] = {n: round(t[n] / t["area"], 4) for n in METALS} if t["area"] else {}
        row["covered_by_layer_um2"] = {n: round(t[n] * um2, 1) for n in METALS}
        for n in ("n_diode", "p_diode", "nwell"):
            row[n + "_um2"] = round((R[n] & zr).area() * um2, 1)
        for n, o in (("n_diode", "n_open"), ("p_diode", "p_open"), ("nwell", "w_open")):
            row[n + "_open_um2"] = round((R[o] & zr).area() * um2, 1)
        res["zones"][z] = row
        log(z, {k: v for k, v in row.items() if k != "cover_by_layer"})
    # nets
    l2n = kdb.LayoutToNetlist(dss)
    names = ("n_diode", "p_diode", "n_open", "p_open", "ntap", "nwell", "w_open", "poly", "contact", "m1", "via1", "m2", "via2", "m3", "via3", "m4", "via4n", "via4c", "m5", "fuse", "padopen")
    for n in names:
        l2n.register(R[n], n)
        l2n.connect(R[n])
    for a, b in (("n_diode", "n_open"), ("p_diode", "p_open"), ("nwell", "w_open"), ("ntap", "nwell"), ("contact", "n_diode"), ("contact", "p_diode"), ("contact", "ntap"),
                 ("contact", "poly"), ("contact", "m1"), ("m1", "via1"), ("via1", "m2"), ("m2", "via2"), ("via2", "m3"), ("m3", "via3"), ("via3", "m4"), ("m4", "via4n"),
                 ("via4n", "m5"), ("fuse", "via4c"), ("via4c", "m5"), ("m5", "padopen")):
        l2n.connect(R[a], R[b])
    l2n.extract_netlist()
    log("extracted")
    sec = {n: R[n] for n in ("n_diode", "p_diode", "n_open", "p_open", "nwell", "w_open", "padopen")}
    puts = ("put('JN', area(n_diode)); put('JP', area(p_diode)); put('ON', area(n_open)); put('OP', area(p_open)); put('NW', area(nwell)); put('OW', area(w_open)); "
            "put('PAD', area(padopen)); ")
    pads = []
    out = l2n.evaluate_nets(R["padopen"], sec, puts + "copy(layer=0);", {})
    for p in out.each():
        c = p.bbox().center()
        row = dict(x_um=round(c.x * dbu, 2), y_um=round(c.y * dbu, 2), signal=sig_of_pad(c) if sig_of_pad else "?",
                   pads_on_net=int(round(float(p.property("PAD")) / 3600.0)))
        for k, key in (("JN", "n_junction_um2"), ("JP", "p_junction_um2"), ("ON", "n_open_um2"), ("OP", "p_open_um2"), ("NW", "nwell_um2"), ("OW", "nwell_open_um2")):
            row[key] = round(float(p.property(k)), 2)
        pads.append(row)
    pads.sort(key=lambda r: (r["signal"], r["x_um"], r["y_um"]))
    res["pads"] = pads
    log("pads", len(pads))
    internal = {}
    for prim, key in (("n_open", "n"), ("p_open", "p")):
        out = l2n.evaluate_nets(R[prim], sec, puts + "copy(area(padopen) <= 0.0 && area > thr, layer=0, limit=1);", {"thr": 5.0})
        rows = []
        for p in out.each():
            b = p.bbox()
            rows.append(dict(open_um2=round(float(p.property("ON" if key == "n" else "OP")), 2), n_junction_um2=round(float(p.property("JN")), 2),
                             p_junction_um2=round(float(p.property("JP")), 2), n_open_um2=round(float(p.property("ON")), 2), p_open_um2=round(float(p.property("OP")), 2),
                             bbox_um=[round(b.left * dbu, 2), round(b.bottom * dbu, 2), round(b.right * dbu, 2), round(b.top * dbu, 2)], area=dc.zone_of(ly, top, b.center())))
        rows.sort(key=lambda r: -r["open_um2"])
        by = {}
        for r in rows:
            d = by.setdefault(r["area"], dict(nets=0, open_um2=0.0))
            d["nets"] += 1
            d["open_um2"] = round(d["open_um2"] + r["open_um2"], 2)
        internal[key] = dict(nets_over_5um2=len(rows), by_area=by, top=rows[:40])
        log("internal", key, len(rows), by)
    res["internal_nets"] = internal
    l2n._destroy()
    return res


def selftest():
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("T")
    li = {n: ly.layer(*ld) for n, ld in LD.items()}
    lf = {n: ly.layer(*ld) for n, ld in FILL.items()}

    def box(layer, x1, y1, x2, y2):
        top.shapes(layer if isinstance(layer, int) else li[layer]).insert(kdb.DBox(x1, y1, x2, y2))

    def pad_stack(x, y):
        """Metal1 .. Metal5 squares 1 x 1 um with vias at (x, y); returns nothing"""
        for m in ("m1", "m2", "m3", "m4", "m5"):
            box(m, x, y, x + 1, y + 1)
        for v in ("via1", "via2", "via3", "via4"):
            box(v, x + 0.3, y + 0.3, x + 0.56, y + 0.56)

    box("m1", -500, -500, 1500, -499)                                 # die-sized extent
    # pad A at (100, 100): Metal5 pad 60 x 60, n+ diode 4 x 4 at (200, 100), half under drawn Metal2
    box("m5", 70, 70, 130, 130)
    box("comp", 200, 100, 204, 104), box("nplus", 199.8, 99.8, 204.2, 104.2), box("contact", 200.1, 100.1, 200.32, 100.32)
    pad_stack(200, 100)                                               # covers (200..201, 100..101) on every metal
    box("m5", 130, 100, 201, 101)                                     # pad to the stack
    box("m2", 202, 100, 204, 104)                                     # covers the right half
    exp_a = 16.0 - 1.0 - 8.0                                          # diode minus the stack square minus the half
    # pad B at (100, 300): n+ diode fully under fill Metal3
    box("m5", 70, 270, 130, 330)
    box("comp", 200, 300, 204, 304), box("nplus", 199.8, 299.8, 204.2, 304.2), box("contact", 200.1, 300.1, 200.32, 300.32)
    pad_stack(200, 300)
    box("m5", 130, 300, 201, 301)
    box(lf["m3"], 199, 299, 205, 305)
    exp_b = 0.0
    # pad C at (100, 500): p+ diode 3 x 3 in n-well, open except under its stack
    box("m5", 70, 470, 130, 530)
    box("nwell", 198, 498, 206, 506)
    box("comp", 200, 500, 203, 503), box("pplus", 199.8, 499.8, 203.2, 503.2), box("contact", 200.1, 500.1, 200.32, 500.32)
    pad_stack(200, 500)
    box("m5", 130, 500, 201, 501)
    exp_c = 9.0 - 1.0
    ops = [kdb.Box(int(70 / ly.dbu), int(y / ly.dbu), int(130 / ly.dbu), int((y + 60) / ly.dbu)) for y in (70, 270, 470)]
    res = measure(ly, top, ops, lambda c: {100: "A", 300: "B", 500: "C"}[round(c.y * ly.dbu)])
    got = {r["signal"]: (r["n_open_um2"], r["p_open_um2"], r["n_junction_um2"], r["p_junction_um2"]) for r in res["pads"]}
    exp = {"A": (exp_a, 0.0, 16.0, 0.0), "B": (exp_b, 0.0, 16.0, 0.0), "C": (0.0, exp_c, 0.0, 9.0)}
    print("got     ", got)
    print("expected", exp)
    # metal cover of the whole test layout from the tiles: the Metal1 line 2000, three pads with their wires 3 x (3600 + 71),
    # the Metal2 half 8, the fill Metal3 square 36 minus its 2 um2 under the wire
    cov, exp_cov = res["zones"]["whole die"]["covered_um2"], 2000.0 + 3 * 3671.0 + 8.0 + 34.0
    m3 = res["zones"]["whole die"]["covered_by_layer_um2"]["m3"]
    print("covered um2 from the tiles", cov, "expected", exp_cov, "| Metal3 alone (fill square 36 and the two stacks outside it)", m3, "expected 38.0 | tiles area", res["zones"]["whole die"]["tiles_area_um2"], "die", res["die_um2"])
    ok = got == exp and abs(cov - exp_cov) < 0.2 and abs(m3 - 38.0) < 0.2 and abs(res["zones"]["whole die"]["tiles_area_um2"] - res["die_um2"]) < 0.2
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


def main():
    path, boardpath, geompath, outpath = sys.argv[1:5]
    ly = kdb.Layout()
    ly.read(path)
    top = ly.top_cell()
    board = json.load(open(boardpath))
    pads_mm = json.load(open(geompath))["geometry"]["pads"]
    sig = {r[0]: r[5] for r in board}
    centre = top.bbox().center()
    dbu = ly.dbu

    def sig_of_pad(c):
        x, y = (c.x - centre.x) * dbu * 1e-3, (c.y - centre.y) * dbu * 1e-3
        d, f = min((abs(px - x) + abs(py - y), i + 1) for i, (px, py, _) in enumerate(pads_mm))
        return sig.get(f, "?") if d <= 0.01 else "?"

    ops = sc.openings(ly, top)
    res = measure(ly, top, ops, sig_of_pad)
    res["input"] = path
    res["openings"] = len(ops)
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    tiled = sum(r["tiles_area_um2"] for z, r in res["zones"].items() if z != "whole die")
    if abs(tiled - res["zones"]["whole die"]["tiles_area_um2"]) > 1.0:
        raise SystemExit(f"the tiles of the areas sum to {tiled}, the die's to {res['zones']['whole die']['tiles_area_um2']}")
    for z, r in res["zones"].items():
        print(f"{z:16s} open {r['open_share']:.3f}  n+ {r['n_diode_um2']:10.0f} open {r['n_diode_open_um2']:9.0f}  p+ {r['p_diode_um2']:10.0f} open {r['p_diode_open_um2']:9.0f}  "
              f"n-well {r['nwell_um2']:10.0f} open {r['nwell_open_um2']:9.0f}")
    for r in res["pads"]:
        if r["signal"] != "unused":
            print(f"{r['signal']:12s} n+ {r['n_junction_um2']:10.1f} open {r['n_open_um2']:9.1f}  p+ {r['p_junction_um2']:10.1f} open {r['p_open_um2']:9.1f}  n-well open {r['nwell_open_um2']:10.1f}")
    print("LIGHT_COVER_DONE", outpath)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    main()
