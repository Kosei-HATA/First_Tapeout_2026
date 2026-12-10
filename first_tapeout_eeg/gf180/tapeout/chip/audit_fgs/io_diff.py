#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the core diffusion that connects directly to each bond pad, and how it
is guarded (the foundry design manual's I/O latch-up rules IO.1 and IO.3; the public DRC decks do not code
them). The design is only read.

  step 1  the nets of the chip with their source / drain diffusion (supply_check.extract with taps: Metal1..5,
          vias, contacts, n+ / p+ active without the gate area; the pad ring's own cells keep only their metal,
          so that what is found is the core's diffusion, not the pad cell's own ESD devices)
  step 2  for each of the 72 bond pads: the net under the bond opening (Metal5) and that net's n+ active in the
          substrate and p+ active in an n-well, with the cells that hold them
  step 3  for each pad with such diffusion, on a FINE um raster of a window around it:
          n+ on the pad (IO.1): the distance of every point to the nearest p-substrate tap; whether a closed
            ring of n-well taps (n+ active in an n-well) encloses it, and how far that ring is (the rule: an
            unbroken n-well guard ring at most 15 um away); p+ active in a well within 15 um and its distance
            to an n tap of its own well (the rule: at most 2 um)
          p+ on the pad (IO.3): the distance of every point to the nearest n tap of its own well; whether a
            closed ring of p-substrate taps encloses it and how far (the rule: at most 15 um); n+ active in
            the substrate within 10 um and its distance to a p tap (the rule: at most 5 um)
          "encloses": the diffusion cannot reach the window's border on the raster without crossing the taps;
          tested with the window at 15 um and at MARGIN um around the diffusion
  self-test: a ring with a gap of 1 um must be reported as open and the same ring closed as closed

usage: gf180/tools/venv310/bin/python -I io_diff.py CHIP.gds PAD_COORDINATES.csv OUT.json
"""
import csv
import json
import os
import sys
import time

import numpy as np
import klayout.db as kdb
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "gf180", "tapeout", "pex"))
import supply_check as SC  # noqa: E402

FINE = 0.2
MARGIN = 150.0
L = {"comp": (22, 0), "poly": (30, 0), "nplus": (32, 0), "pplus": (31, 0), "nwell": (21, 0)}


def ras(region, box, dbu):
    """Raster of a region inside box (database units) at FINE um; every touched point is set."""
    g = FINE / dbu
    shape = (int(np.ceil(box.height() / g)) + 1, int(np.ceil(box.width() / g)) + 1)
    a = np.zeros(shape, dtype=bool)
    for p in (region & kdb.Region(box)).decompose_trapezoids_to_region().each():
        b = p.bbox()
        i0, i1 = int(np.floor((b.left - box.left) / g)), int(np.ceil((b.right - box.left) / g))
        j0, j1 = int(np.floor((b.bottom - box.bottom) / g)), int(np.ceil((b.top - box.bottom) / g))
        a[max(j0, 0):max(j1, j0 + 1), max(i0, 0):max(i1, i0 + 1)] = True
    return a


def enclosed(src, barrier):
    """True if no point of src reaches the raster's border through points that are not barrier."""
    free = ~barrier
    lab, n = ndimage.label(free)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    mine = set(np.unique(lab[src & free])) - {0}
    return not (mine & edge)


def selftest():
    a = np.zeros((300, 300), dtype=bool)
    ring = np.zeros_like(a)
    ring[100:200, 100:104] = ring[100:200, 196:200] = ring[100:104, 100:200] = ring[196:200, 100:200] = True
    a[140:160, 140:160] = True
    closed = enclosed(a, ring)
    gap = ring.copy()
    gap[100:104, 150:155] = False                 # 1 um at 0.2 um
    return [bool(closed), bool(not enclosed(a, gap))]


def main():
    gds, padcsv, outpath = sys.argv[1:4]
    t = time.time()
    st = selftest()
    print("self-test (closed ring enclosed, ring with a 1 um gap open):", st)
    assert all(st)
    ly, top, l2n, R = SC.extract(gds, taps=True)
    dbu = ly.dbu
    print(f"nets extracted ({time.time() - t:.0f} s)")
    # the flat device layers of the original file (the extraction cleared the pad ring's diffusion in its copy)
    ly0 = kdb.Layout()
    ly0.read(gds)
    top0 = ly0.top_cell()
    F = {k: kdb.Region(top0.begin_shapes_rec(ly0.find_layer(*ld))).merged() for k, ld in L.items()}
    diff = F["comp"] - F["poly"]
    ptap = (diff & F["pplus"]) - F["nwell"]
    ntap = (diff & F["nplus"]) & F["nwell"]
    nact = (F["comp"] & F["nplus"]) - F["nwell"]
    pact = ((F["comp"] & F["pplus"]) & F["nwell"])
    print(f"flat layers ({time.time() - t:.0f} s)")
    pads = [r for r in csv.DictReader(open(padcsv))]
    res = {"fine_um": FINE, "margin_um": MARGIN, "selftest": st, "pads": {}}
    seen = {}
    for row in pads:
        x, y = float(row["bond_x_um"]), float(row["bond_y_um"])
        net = SC.top_net(l2n, R, "m5", x, y)
        name = f'{row["signal"]} [{row["inst"]}]'
        if net is None:
            res["pads"][name] = dict(net=None)
            continue
        cid = net.cluster_id
        if cid in seen:
            res["pads"][name] = dict(same_net_as=seen[cid])
            continue
        seen[cid] = name
        nsd = l2n.shapes_of_net(net, R["nsd"], True).merged()
        psd = l2n.shapes_of_net(net, R["psd"], True).merged()
        e = dict(n_um2=round(nsd.area() * dbu * dbu, 1), n_polygons=nsd.count(), p_um2=round(psd.area() * dbu * dbu, 1), p_polygons=psd.count(),
                 ptap_polygons=l2n.shapes_of_net(net, R["ptap"], True).count(), ntap_polygons=l2n.shapes_of_net(net, R["ntap"], True).count())
        res["pads"][name] = e
        if nsd.is_empty() and psd.is_empty():
            continue
        # the cells that hold the diffusion
        cells = {}
        for reg in (nsd, psd):
            for p in list(reg.each())[:400]:
                c = p.bbox().center()
                it = top0.begin_shapes_rec_overlapping(ly0.find_layer(*L["comp"]), kdb.Box(c.x - 50, c.y - 50, c.x + 50, c.y + 50))
                path = "/".join(ly0.cell(el.inst().cell_index).name for el in it.path())[:100] if not it.at_end() else "?"
                cells[path] = cells.get(path, 0) + 1
        e["cells"] = cells
        for typ, sd in (("n", nsd), ("p", psd)):
            if sd.is_empty():
                continue
            out = {}
            for tag, margin in (("15um", 15.0), ("wide", MARGIN)):
                box = sd.bbox().enlarged(int(margin / dbu), int(margin / dbu))
                s = ras(sd, box, dbu)
                rp, rn, rw = ras(ptap, box, dbu), ras(ntap, box, dbu), ras(F["nwell"], box, dbu)
                if typ == "n":
                    ring, own = rn, rp                      # guard ring: n-well taps; own tap: p-substrate taps
                else:
                    lab, _ = ndimage.label(rw)
                    wells = set(np.unique(lab[s])) - {0}
                    own = rn & np.isin(lab, list(wells))    # the n taps of the wells that hold the diffusion
                    ring = rp
                out[f"own_tap_ring_closed_{tag}"] = bool(enclosed(s, own))
                out[f"guard_ring_closed_{tag}"] = bool(enclosed(s, ring))
                if tag == "wide":
                    d_own = ndimage.distance_transform_edt(~own, sampling=FINE) if own.any() else np.full(s.shape, np.inf)
                    d_ring = ndimage.distance_transform_edt(~ring, sampling=FINE) if ring.any() else np.full(s.shape, np.inf)
                    out["own_tap_distance_um"] = [round(float(np.median(d_own[s])), 1), round(float(d_own[s].max()), 1)]
                    out["own_tap_share_beyond_15_50um"] = [round(float((d_own[s] > 15).mean()), 3), round(float((d_own[s] > 50).mean()), 3)]
                    # per polygon: the spacing to the guard ring's kind of tap
                    lab_s, ns_ = ndimage.label(s)
                    sp = ndimage.minimum(d_ring, lab_s, index=np.arange(1, ns_ + 1))
                    out["guard_tap_spacing_per_polygon_um"] = [round(float(np.min(sp)), 1), round(float(np.max(sp)), 1)]
                    out["polygons_farther_than_15um_from_guard_tap"] = [int((np.asarray(sp) > 15).sum()), int(ns_)]
                    out["guard_tap_distance_point_max_um"] = round(float(d_ring[s].max()), 1)
                    # the other kind of active near the diffusion
                    ds = ndimage.distance_transform_edt(~s, sampling=FINE)
                    if typ == "n":
                        other, lim, tapk = ras(pact, box, dbu) & ~rn, 15.0, "n tap of its own well"
                        labw, _ = ndimage.label(rw)
                        dd = np.full(s.shape, np.inf)
                        for w, sl in enumerate(ndimage.find_objects(labw), 1):
                            m = labw[sl] == w
                            tt = rn[sl] & m
                            if tt.any():
                                dd[sl][m] = ndimage.distance_transform_edt(~tt, sampling=FINE)[m]
                    else:
                        other, lim, tapk = ras(nact, box, dbu) & ~rw, 10.0, "p-substrate tap"
                        dd = ndimage.distance_transform_edt(~rp, sampling=FINE) if rp.any() else np.full(s.shape, np.inf)
                    near = other & (ds <= lim) & ~s
                    out["other_active_near"] = dict(within_um=lim, area_um2=round(float(near.sum()) * FINE * FINE, 1), nearest_um=round(float(ds[other & ~s].min()), 1) if (other & ~s).any() else None,
                                                    tap=tapk, tap_distance_max_um=round(float(dd[near].max()), 1) if near.any() else None)
            e[typ] = out
        print(f"{name}: n+ {e['n_um2']} um2 ({e['n_polygons']}), p+ {e['p_um2']} um2 ({e['p_polygons']}); cells {cells}")
        for typ in "np":
            if typ in e:
                print(f"   {typ}+:", e[typ])
    none = [k for k, v in res["pads"].items() if v.get("n_um2") == 0 and v.get("p_um2") == 0]
    print(f"pads whose net holds no core diffusion: {len(none)}; same net as another pad: {sum(1 for v in res['pads'].values() if 'same_net_as' in v)}; no net: {sum(1 for v in res['pads'].values() if v.get('net', 1) is None)}")
    json.dump(res, open(outpath, "w"), indent=1)
    print(f"IO_DIFF_DONE {outpath} ({time.time() - t:.0f} s)")


if __name__ == "__main__":
    main()
