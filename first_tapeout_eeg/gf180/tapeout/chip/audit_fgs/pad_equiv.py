"""Audit of an outside GDS (12/10, FGS): is the metal connectivity of the changed pad cells the same as in our r15?

FGS differs from r15 only inside the pad cells (geom.py): the bond pad's Metal2-4 and Via2-4, and five Metal2 ends in
the DVDD pad's clamp. This script proves, cell by cell and without an LVS comparer, that the change leaves every net
as it was:

  1. each pad cell is flattened in both versions and its nets on Metal1-Metal5 / Via1-Via4 are extracted
     (klayout.db LayoutToNetlist);
  2. reference shapes are the ones present in both versions: every Metal1 and Metal5 polygon (those layers must be
     identical) and every polygon of (r15 AND FGS) on Metal2-4. One point inside each is probed in both versions;
  3. the nets are the same if the pairs (r15 net, FGS net) over all probes are one-to-one, and if no net of either
     version is left without a probe (such a net would be an island that exists in one version only);
  4. at chip level, no shape outside the pad cells may touch the geometry that differs (r15 XOR FGS on Metal2-4), nor
     may a via outside the pad cells land on it: then everything outside meets the pad cells on shapes that both
     versions have.

With 1-4 and the rest of the layout identical, the two chips have the same nets, so r15's LVS results carry over.
Connections below Metal1 (poly, diffusion) are the same in both and only join Metal1 shapes that both have.

usage: python -I pad_equiv.py R15.gds FGS.gds OUT        (writes OUT/pad_equiv.json)
"""
import json
import os
import sys

import klayout.db as kdb

LAY = {"m1": (34, 0), "m2": (36, 0), "m3": (42, 0), "m4": (46, 0), "m5": (81, 0),
       "v1": (35, 0), "v2": (38, 0), "v3": (40, 0), "v4": (41, 0)}
STACK = [("v1", "m1", "m2"), ("v2", "m2", "m3"), ("v3", "m3", "m4"), ("v4", "m4", "m5")]
METALS = ["m1", "m2", "m3", "m4", "m5"]
SAME = ["m1", "m5", "v1"]          # must be identical in the two versions
CELLS = [("gf180mcu_fd_io__asig_5p0", "T62P_gf180mcu_fd_io__asig_5p0"),
         ("gf180mcu_fd_io__bi_24t", "T62P_gf180mcu_fd_io__bi_24t"),
         ("gf180mcu_fd_io__dvdd", "FG2E_b5a05466db29"),
         ("gf180mcu_fd_io__dvss", "T62P_gf180mcu_fd_io__dvss")]


def flat_copy(ly, name):
    """A new layout holding the cell `name` of ly, flattened."""
    out = kdb.Layout()
    out.dbu = ly.dbu
    c = out.create_cell("X")
    c.copy_tree(ly.cell(name))
    c.flatten(True)
    return out, c


def regions(ly, c):
    return {k: kdb.Region(c.begin_shapes_rec(ly.layer(*LAY[k]))).merged() for k in LAY}


def nets(ly, c):
    """LayoutToNetlist of the flat cell with the metal stack connected; returns (l2n, layer regions)."""
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, c, []))
    m = {k: l2n.make_layer(ly.layer(*LAY[k]), k) for k in LAY}
    for k in LAY:
        l2n.connect(m[k])
    for v, lo, hi in STACK:
        l2n.connect(m[v], m[lo])
        l2n.connect(m[v], m[hi])
    l2n.extract_netlist()
    return l2n, m


def inside_point(poly, dbu):
    """A point strictly inside the polygon (µm): the mean corner of its first trapezoid."""
    for t in kdb.Region(poly).decompose_trapezoids_to_region().each():
        pts = list(t.each_point_hull())
        if t.area() > 0 and len(pts) >= 3:
            return kdb.DPoint(sum(p.x for p in pts) / len(pts) * dbu, sum(p.y for p in pts) / len(pts) * dbu)
    return None


def cell_check(la, na, lb, nb):
    fa, ca = flat_copy(la, na)
    fb, cb = flat_copy(lb, nb)
    ra, rb = regions(fa, ca), regions(fb, cb)
    u = fa.dbu
    r = {"r15": na, "fgs": nb, "identical_layers": {k: (ra[k] ^ rb[k]).is_empty() for k in LAY}}
    r["xor_area_um2"] = {k: round((ra[k] ^ rb[k]).area() * u * u, 3) for k in LAY}
    l2a, ma = nets(fa, ca)
    l2b, mb = nets(fb, cb)
    pairs, probes, lost = set(), 0, []
    for k in METALS:
        ref = ra[k] if k in SAME else (ra[k] & rb[k]).merged()
        for poly in ref.each():
            p = inside_point(poly, u)
            if p is None:
                lost.append((k, str(poly.bbox())))
                continue
            a, b = l2a.probe_net(ma[k], p), l2b.probe_net(mb[k], p)
            if a is None or b is None:
                lost.append((k, f"{p.x:.3f},{p.y:.3f}", a is None, b is None))
                continue
            pairs.add((a.cluster_id, b.cluster_id))
            probes += 1
    a_of, b_of = {}, {}
    for a, b in pairs:
        a_of.setdefault(a, set()).add(b)
        b_of.setdefault(b, set()).add(a)
    na_all = [n.cluster_id for n in l2a.netlist().top_circuit().each_net()]
    nb_all = [n.cluster_id for n in l2b.netlist().top_circuit().each_net()]
    r.update(probes=probes, probes_lost=lost, nets_r15=len(na_all), nets_fgs=len(nb_all),
             r15_nets_split_in_fgs=sum(1 for v in a_of.values() if len(v) > 1),
             fgs_nets_split_in_r15=sum(1 for v in b_of.values() if len(v) > 1),
             r15_nets_without_probe=sum(1 for n in na_all if n not in a_of),
             fgs_nets_without_probe=sum(1 for n in nb_all if n not in b_of))
    r["ok"] = (all(r["identical_layers"][k] for k in SAME) and not lost and r["nets_r15"] == r["nets_fgs"]
               and not r["r15_nets_split_in_fgs"] and not r["fgs_nets_split_in_r15"]
               and not r["r15_nets_without_probe"] and not r["fgs_nets_without_probe"])
    return r


def outside_check(la, lb):
    """Shapes outside the pad cells that touch the geometry that differs between the versions (must be none)."""
    out = {}
    ta, tb = la.top_cell(), lb.top_cell()
    assert ta.name == tb.name == "chip_top", (ta.name, tb.name)
    u = la.dbu
    full = {}
    for tag, ly, top in (("r15", la, ta), ("fgs", lb, tb)):
        full[tag] = {k: kdb.Region(top.begin_shapes_rec(ly.layer(*LAY[k]))).merged() for k in ("m2", "m3", "m4")}
    diff = {k: (full["r15"][k] ^ full["fgs"][k]) for k in ("m2", "m3", "m4")}
    out["xor_area_um2"] = {k: round(diff[k].area() * u * u, 1) for k in diff}
    out["xor_boxes"] = {k: diff[k].merged().count() for k in diff}
    for tag, ly, top, names in (("r15", la, ta, [a for a, b in CELLS]), ("fgs", lb, tb, [b for a, b in CELLS])):
        skip = [ly.cell(n).cell_index() for n in names]
        hits = {}
        for k in ("m2", "m3", "m4"):
            search = kdb.Region([b.bbox().enlarged(10, 10) for b in diff[k].merged().each()]).merged()
            touch = {"m2": ["m2", "v1", "v2"], "m3": ["m3", "v2", "v3"], "m4": ["m4", "v3", "v4"]}[k]
            for q in touch:
                it = kdb.RecursiveShapeIterator(ly, top, ly.layer(*LAY[q]), search, True)
                it.unselect_cells(skip)
                other = kdb.Region(it)
                n = other.interacting(diff[k]).count()
                if n:
                    hits[f"{q} on changed {k}"] = n
        out[tag] = hits
    out["ok"] = not out["r15"] and not out["fgs"]
    return out


def main(r15, fgs, outdir):
    la, lb = kdb.Layout(), kdb.Layout()
    la.read(r15)
    lb.read(fgs)
    res = {"cells": [cell_check(la, a, lb, b) for a, b in CELLS]}
    for c in res["cells"]:
        print(f"{c['r15']}: {'same nets' if c['ok'] else 'DIFFERENT'}; nets {c['nets_r15']} / {c['nets_fgs']}, probes "
              f"{c['probes']} (lost {len(c['probes_lost'])}), split {c['r15_nets_split_in_fgs']} / "
              f"{c['fgs_nets_split_in_r15']}, without probe {c['r15_nets_without_probe']} / "
              f"{c['fgs_nets_without_probe']}; identical layers "
              f"{[k for k, v in c['identical_layers'].items() if v]}")
    res["outside"] = outside_check(la, lb)
    o = res["outside"]
    print(f"outside the pad cells: {'nothing touches the changed geometry' if o['ok'] else 'TOUCHES'}; "
          f"changed area {o['xor_area_um2']} um2, r15 {o['r15']}, FGS {o['fgs']}")
    res["ok"] = all(c["ok"] for c in res["cells"]) and o["ok"]
    os.makedirs(outdir, exist_ok=True)
    json.dump(res, open(os.path.join(outdir, "pad_equiv.json"), "w"), indent=1)
    print("PAD_EQUIV:", "the pad cells' nets are the same in both versions" if res["ok"] else "DIFFERENCES")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
