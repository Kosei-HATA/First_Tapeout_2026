#!/usr/bin/env python3
"""Audit of an outside GDS of the chip (12/10: FGS.gds of github.com/ymoriw/FT2026-EEG, 20261209/files): what the
file is, measured from the files alone (no netlist, no report of the outside team).

  1 files      bytes, sha256, GDS stream records (version, units, record counts, largest XY record, coordinates
               off the 5 nm grid, bytes after ENDLIB)
  2 hierarchy  the outside GDS against a reference GDS (our r15, and the outside FG1), walked from the top cell:
               every pair of cells is compared exactly (own shapes per layer/datatype as strings, instances by
               placement); cells under another name are paired by their placement in the parent. The result is
               the name map and the list of cell pairs whose own shapes differ. Nothing else can differ.
  3 pads       the bond pad cell of each file: Metal2..5 area and coverage of the pad opening, slot and line
               widths, Via2..4 counts, vias under the opening, via arrays, via enclosure (what DRM 9.3 CUP.2 /
               CUP.3 / CUP.5 / CUP.7 / CUP.8 are about)
  4 pad19      per pad cell: the smallest distance from the pad opening to metal of another net, layer by layer
               (nets: Metal1..5 joined by Via1..4, grown from the Metal5 under the opening) - DRM 9.2 PAD.19a
  5 trim       the cell pairs of 2 that are not the bond pad: what was added and removed, vias near it
  6 io library the reference's cells against an IO library GDS (the precheck image's PDK): same or not
  7 openings   the layers that have shapes under the pad openings, in the whole chip
  8 guidelines the other distances of DRM 9.2: pad opening to COMP, Poly2 and gates (PAD.17 / PAD.18), to the seal
               ring's marking (PAD.15), pad metal to pad metal (PAD.20)

usage: gf180/tools/venv310/bin/python -I geom.py OUTSIDE.gds FG1.gds R15.gds IOLIB.gds OUT
       (-I: the GDS files are outside data; nothing is imported from the current or the script's folder)
Writes OUT/geom.json and prints the report (tee it to OUT/geom.out)."""
import collections
import hashlib
import json
import os
import struct
import sys

import klayout.db as pya

LN = {(22, 0): "COMP", (30, 0): "Poly2", (33, 0): "Contact", (34, 0): "Metal1", (35, 0): "Via1", (36, 0): "Metal2", (38, 0): "Via2",
      (42, 0): "Metal3", (40, 0): "Via3", (46, 0): "Metal4", (41, 0): "Via4", (81, 0): "Metal5", (37, 0): "Pad"}
METALS = [("Metal1", 34), ("Metal2", 36), ("Metal3", 42), ("Metal4", 46), ("Metal5", 81)]
VIAS = [("Via1", 35), ("Via2", 38), ("Via3", 40), ("Via4", 41)]
PAD = 37
REC = {0x05: "BGNSTR", 0x08: "BOUNDARY", 0x09: "PATH", 0x0A: "SREF", 0x0B: "AREF", 0x0C: "TEXT", 0x2D: "BOX", 0x15: "NODE", 0x2B: "PROPATTR"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 24), b""):
            h.update(blk)
    return h.hexdigest()


def stream(path):
    """GDS record statistics of a file."""
    data = open(path, "rb").read()
    n, i = len(data), 0
    cnt, ptypes, el = collections.Counter(), collections.Counter(), None
    ver = lib = units = None
    maxxy = offgrid = 0
    while i < n:
        ln, rt, _ = struct.unpack_from(">HBB", data, i)
        if ln < 4:
            break
        body = data[i + 4:i + ln]
        if rt in REC:
            cnt[REC[rt]] += 1
        if rt == 0x00:
            ver = struct.unpack(">h", body)[0]
        elif rt == 0x02:
            lib = body.rstrip(b"\0").decode("ascii", "replace")
        elif rt == 0x03:
            units = body.hex()
        elif rt == 0x21:
            ptypes[struct.unpack(">h", body)[0]] += 1
        if rt in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x2D):
            el = rt
        elif rt == 0x10:
            k = len(body) // 8
            maxxy = max(maxxy, k)
            if el in (0x08, 0x09, 0x2D) and any(v % 5 for v in struct.unpack(f">{2 * k}i", body)):
                offgrid += 1
        i += ln
        if rt == 0x04:
            break
    return dict(bytes=n, version=ver, library=lib, units=units, records=dict(sorted(cnt.items())), path_types={str(k): v for k, v in ptypes.items()},
                largest_xy=maxxy, offgrid=offgrid, trailing=n - i)


def load(path):
    ly = pya.Layout()
    ly.read(path)
    return ly


def flat(ly, cell, layer, datatype=0):
    """The shapes of a layer under a cell as a flat region of its own (counts are then those of this cell)."""
    r = pya.Region()
    li = ly.find_layer(layer, datatype)
    if li is not None:
        r.insert(cell.begin_shapes_rec(li))
    return r


class Sig:
    """Own shapes and instances of every cell of a layout, as exact strings."""

    def __init__(self, ly):
        self.ly = ly
        self.cells = {c.name: c for c in ly.each_cell()}
        self.layers = {(ly.get_info(li).layer, ly.get_info(li).datatype): li for li in ly.layer_indexes()}
        self._sh, self._in = {}, {}

    def shapes(self, name):
        if name not in self._sh:
            c, out = self.cells[name], {}
            for k, li in self.layers.items():
                if c.shapes(li).size():
                    out[k] = collections.Counter(str(s) for s in c.shapes(li).each())
            self._sh[name] = out
        return self._sh[name]

    def insts(self, name):
        """{placement: Counter(child name)}"""
        if name not in self._in:
            out = collections.defaultdict(collections.Counter)
            for i in self.cells[name].each_inst():
                out[(str(i.cplx_trans), i.na, i.nb, str(i.a), str(i.b))][self.ly.cell(i.cell_index).name] += 1
            self._in[name] = dict(out)
        return self._in[name]


def walk(A, B, top):
    """Compare layouts A and B from the top cell down. Returns (pairs visited, name map A->B, {pair: layers whose own
    shapes differ}, pairs whose placements of children differ (to be compared flattened; not descended into),
    structural problems)."""
    seen, queue = set(), [(top, top)]
    ren, shape_diff, bad, flat_pairs = {}, {}, [], set()
    while queue:
        na, nb = queue.pop()
        if (na, nb) in seen:
            continue
        seen.add((na, nb))
        ia, ib = A.insts(na), B.insts(nb)
        if set(ia) != set(ib):
            flat_pairs.add((na, nb))
            continue
        sa, sb = A.shapes(na), B.shapes(nb)
        lay = sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))
        if lay:
            shape_diff[(na, nb)] = lay
        for key in set(ia) & set(ib):
            ca, cb = ia[key], ib[key]
            if ca == cb:
                queue.extend((n, n) for n in ca)
            elif len(ca) == 1 and len(cb) == 1 and sum(ca.values()) == sum(cb.values()):
                x, y = next(iter(ca)), next(iter(cb))
                if ren.setdefault(x, y) != y:
                    bad.append(f"{x} stands for both {ren[x]} and {y}")
                queue.append((x, y))
            else:
                bad.append(f"{na} / {nb} at {key[0]}: children {dict(ca)} / {dict(cb)}")
    inv = collections.Counter(ren.values())
    bad += [f"{y} is the counterpart of {k} cells" for y, k in inv.items() if k > 1]
    return seen, ren, shape_diff, flat_pairs, bad


def below(S, name):
    """The cells under a cell (itself included)."""
    out, stack = set(), [name]
    while stack:
        n = stack.pop()
        if n not in out:
            out.add(n)
            for cnt in S.insts(n).values():
                stack.extend(cnt)
    return out


def flat_xor(A, B, na, nb):
    """Flattened comparison of a cell pair, every layer of either file."""
    out, u = {}, A.ly.dbu
    for k in sorted(set(A.layers) | set(B.layers)):
        ra, rb = flat(A.ly, A.cells[na], *k), flat(B.ly, B.cells[nb], *k)
        if ra.is_empty() and rb.is_empty():
            continue
        x = ra ^ rb
        out[f"{k[0]}/{k[1]} {LN.get(k, '')}".strip()] = dict(shapes_first=ra.count(), shapes_second=rb.count(), xor_um2=round(x.area() * u * u, 3),
                                                           removed_um2=round((rb - ra).area() * u * u, 3), added_um2=round((ra - rb).area() * u * u, 3),
                                                           area_first_um2=round(ra.merged().area() * u * u, 3), area_second_um2=round(rb.merged().area() * u * u, 3),
                                                           box=x.bbox().to_s())
    return out


def own_xor(A, B, na, nb, layers):
    out = {}
    for k in layers:
        ra, rb = pya.Region(), pya.Region()
        la, lb = A.layers.get(k), B.layers.get(k)
        if la is not None:
            ra.insert(A.cells[na].shapes(la))
        if lb is not None:
            rb.insert(B.cells[nb].shapes(lb))
        x, u = ra ^ rb, A.ly.dbu
        sa, sb = A.shapes(na).get(k, collections.Counter()), B.shapes(nb).get(k, collections.Counter())
        out[f"{k[0]}/{k[1]} {LN.get(k, '')}".strip()] = dict(only_first=sum((sa - sb).values()), only_second=sum((sb - sa).values()),
                                                           xor_um2=round(x.area() * u * u, 3), removed_um2=round((rb - ra).area() * u * u, 3),
                                                           added_um2=round((ra - rb).area() * u * u, 3), box=x.bbox().to_s())
    return out


def bondpad(ly, cell):
    """Metal and via figures of a bond pad cell."""
    u = ly.dbu
    pad = flat(ly, cell, PAD).merged()
    out = dict(opening=pad.bbox().to_s(), opening_um2=round(pad.area() * u * u, 1), metal={}, via={})
    for name, m in METALS[1:]:
        r = flat(ly, cell, m).merged()
        slots = collections.Counter(round(e.distance() * u, 3) for e in r.notch_check(3000).each())
        slots.update(round(e.distance() * u, 3) for e in r.space_check(3000).each())
        lines = collections.Counter(round(e.distance() * u, 3) for e in r.width_check(3000).each())
        under = (r & pad).area()
        out["metal"][name] = dict(area_um2=round(r.area() * u * u, 1), under_opening_um2=round(under * u * u, 1),
                                  coverage_pct=round(100 * under / pad.area(), 1),
                                  slot_widths={str(k): v for k, v in sorted(slots.items())}, line_widths={str(k): v for k, v in sorted(lines.items())})
    lo_hi = {"Via2": (36, 42), "Via3": (42, 46), "Via4": (46, 81)}
    for name, v in VIAS[1:]:
        r = flat(ly, cell, v)
        arrays = collections.Counter()
        for p in r.sized(240).merged().each():         # vias less than 0.48 um apart form one array
            arrays[r.interacting(pya.Region(p)).count()] += 1
        enc = {}
        for side, m in zip(("below", "above"), lo_hi[name]):
            mr = flat(ly, cell, m).merged()
            vals = [e.distance() * u for e in mr.enclosing_check(r, 600).each()]
            enc[side] = dict(min_um=round(min(vals), 3) if vals else None, not_inside=r.not_inside(mr).count())
        gaps = collections.Counter(round(e.distance() * u, 3) for e in r.space_check(500).each())
        out["via"][name] = dict(count=r.count(), touch_opening=r.interacting(pad).count(), inside_opening=r.inside(pad).count(),
                                arrays={str(k): n for k, n in sorted(arrays.items())}, largest_array=max(arrays) if arrays else 0,
                                gaps={str(k): n for k, n in sorted(gaps.items())[:4]}, enclosure=enc)
    return out


def pad19(ly, cell):
    """{layer: smallest distance (um) from the pad opening to metal that is not on the bond pad's net}"""
    u = ly.dbu
    pad = flat(ly, cell, PAD).merged()
    m = [flat(ly, cell, l).merged() for _, l in METALS]
    v = [flat(ly, cell, l).merged() for _, l in VIAS]
    net = [pya.Region() for _ in METALS]
    net[4] = m[4].interacting(pad)
    changed = True
    while changed:
        changed = False
        for i in range(4):
            for a, b in ((i, i + 1), (i + 1, i)):
                add = m[b].interacting(v[i].interacting(net[a])) - net[b]
                if not add.is_empty():
                    net[b] = (net[b] + add).merged()
                    net[b] = m[b].interacting(net[b])
                    changed = True
    out = {}
    for i, (name, _) in enumerate(METALS):
        other = m[i] - net[i]
        if not (other & pad).is_empty():
            out[name] = 0.0
            continue
        vals = [e.distance() * u for e in other.separation_check(pad, 12000).each()]
        out[name] = round(min(vals), 3) if vals else None
    return out


def near_vias(A, B, na, nb, layer_key):
    """Vias of the reference cell (flattened) that touch, or lie within 0.3 um of, the metal that differs."""
    ra, rb = flat(A.ly, A.cells[na], *layer_key), flat(B.ly, B.cells[nb], *layer_key)
    gone, u = (rb - ra).merged(), A.ly.dbu
    out = dict(removed_pieces=gone.count(), removed_um2=round(gone.area() * u * u, 3), added_um2=round((ra - rb).area() * u * u, 3),
               removed_boxes=[p.bbox().to_s() for p in gone.each()][:12])
    for name, l in VIAS:
        v = flat(B.ly, B.cells[nb], l)
        if not v.is_empty():
            out[name] = dict(touch=v.interacting(gone).count(), within_0p3=v.interacting(gone.sized(300)).count())
    return out


def libcmp(L, C):
    common = sorted(set(L.cells) & set(C.cells))
    diff = {}
    for n in common:
        def polys(S):
            out = {}
            for k, li in S.layers.items():
                items = collections.Counter(str(s.polygon) if (s.is_box() or s.is_polygon() or s.is_simple_polygon()) else str(s)
                                            for s in S.cells[n].shapes(li).each() if not s.is_text())
                if items:
                    out[k] = items
            return out
        sa, sb = polys(L), polys(C)
        lay = sorted(k for k in set(sa) | set(sb) if sa.get(k) != sb.get(k))
        if lay or L.insts(n) != C.insts(n):
            diff[n] = {f"{k[0]}/{k[1]}": [sum((sa.get(k, collections.Counter()) - sb.get(k, collections.Counter())).values()),
                                          sum((sb.get(k, collections.Counter()) - sa.get(k, collections.Counter())).values())] for k in lay}
            diff[n]["instances"] = "differ" if L.insts(n) != C.insts(n) else "same"
            fx = flat_xor(L, C, n, n)                 # the same cell flattened: is the mask the same
            diff[n]["flattened_xor_um2"] = round(sum(v["xor_um2"] for v in fx.values()), 3)
    return dict(common=len(common), differ=diff)


def main():
    p_out, p_fg1, p_ref, p_lib, out = sys.argv[1:6]
    os.makedirs(out, exist_ok=True)
    R = dict(files={}, layouts={})
    for tag, p in (("outside", p_out), ("fg1", p_fg1), ("r15", p_ref)):
        R["files"][tag] = dict(path=os.path.basename(p), sha256=sha256(p), **stream(p))
        f = R["files"][tag]
        print(f"[1] {tag}: {f['path']} {f['bytes']} bytes sha256 {f['sha256']}\n      stream version {f['version']}, library {f['library']!r}, units {f['units']}, "
              f"records {f['records']}, path types {f['path_types']}, largest XY {f['largest_xy']} points, off the 5 nm grid {f['offgrid']}, "
              f"bytes after ENDLIB {f['trailing']}")
    S = {tag: Sig(load(p)) for tag, p in (("outside", p_out), ("fg1", p_fg1), ("r15", p_ref))}
    for tag, s in S.items():
        tops = [c.name for c in s.ly.top_cells()]
        b = s.ly.top_cells()[0].dbbox()
        R["layouts"][tag] = dict(dbu=s.ly.dbu, cells=s.ly.cells(), top_cells=tops, bbox=[b.left, b.bottom, b.right, b.top])
        print(f"[2] {tag}: dbu {s.ly.dbu}, {s.ly.cells()} cells, top cells {tops}, bbox ({b.left:g}, {b.bottom:g}) - ({b.right:g}, {b.top:g}) um")
    R["compare"] = {}
    for ref in ("r15", "fg1"):
        A, B = S["outside"], S[ref]
        top = A.ly.top_cells()[0].name
        assert [c.name for c in A.ly.top_cells()] == [c.name for c in B.ly.top_cells()] == [top]
        seen, ren, sd, fp, bad = walk(A, B, top)
        # cells the walk did not reach must lie under a pair that is compared flattened
        under = [set().union(*[below(A, a) for a, _ in fp]) if fp else set(), set().union(*[below(B, b) for _, b in fp]) if fp else set()]
        unreached = [sorted(set(A.cells) - {a for a, _ in seen} - under[0]), sorted(set(B.cells) - {b for _, b in seen} - under[1])]
        bad += [f"cell {n} of the outside file is not reached from {top}" for n in unreached[0]]
        bad += [f"cell {n} of {ref} is not reached from {top}" for n in unreached[1]]
        details = {f"{a} = {b}": own_xor(A, B, a, b, lay) for (a, b), lay in sorted(sd.items())}
        flats = {}
        for a, b in sorted(fp):
            d = flat_xor(A, B, a, b)
            flats[f"{a} = {b}"] = dict(layers_same=sorted(k for k, v in d.items() if v["xor_um2"] == 0 and v["shapes_first"] + v["shapes_second"] > 0),
                                       layers_differ={k: v for k, v in d.items() if v["xor_um2"] != 0})
        identical = len(seen) - len(sd) - len(fp)
        R["compare"][ref] = dict(pairs=len(seen), same_name=sum(a == b for a, b in seen), identical_pairs=identical, name_map=dict(sorted(ren.items())),
                                 shape_differences=details, flattened_pairs=flats, structural_problems=bad,
                                 cells_under_flattened_pairs=[len(under[0]), len(under[1])])
        print(f"[2] outside against {ref}: {len(seen)} cell pairs reached from {top} ({sum(a == b for a, b in seen)} under the same name), "
              f"{identical} identical (own shapes and placements of children); structural problems {len(bad)}")
        for b in bad[:20]:
            print("      PROBLEM " + b)
        print(f"      name map ({len(ren)}): {dict(sorted(ren.items()))}")
        print(f"      cell pairs with the same children whose own shapes differ: {len(sd)}")
        for k, d in details.items():
            print(f"        {k}")
            for lay, v in d.items():
                print(f"          {lay}: shapes only outside {v['only_first']}, only {ref} {v['only_second']}; removed {v['removed_um2']} um2, "
                      f"added {v['added_um2']} um2, box {v['box']}")
        print(f"      cell pairs whose children differ, compared flattened: {len(fp)} (cells under them: {len(under[0])} / {len(under[1])})")
        for k, d in flats.items():
            print(f"        {k}: layers the same {d['layers_same']}")
            for lay, v in d["layers_differ"].items():
                print(f"          {lay}: {v['shapes_first']} / {v['shapes_second']} shapes, area {v['area_first_um2']} / {v['area_second_um2']} um2, "
                      f"XOR {v['xor_um2']} um2 (removed {v['removed_um2']}, added {v['added_um2']}), box {v['box']}")
    # 3 bond pads: the cells that hold the pad opening's own shape
    A, B = S["outside"], S["r15"]
    cmp15 = R["compare"]["r15"]
    inv = {v: k for k, v in cmp15["name_map"].items()}

    def io_openings(s):
        """[(pad cell of the pad ring, cell that holds the opening, box in chip dbu)] of the Pad-layer shapes under an IO cell."""
        out = []
        it = s.ly.top_cells()[0].begin_shapes_rec(s.layers[(PAD, 0)])
        while not it.at_end():
            io = [n for n in (e.inst().cell.name for e in it.path()) if "fd_io__" in n or n.startswith("FG2E_")]
            if io:
                out.append((io[0], it.cell().name, it.shape().bbox().transformed(it.trans())))
            it.next()
        return out
    OPEN = {tag: io_openings(S[tag]) for tag in ("outside", "r15")}
    bp = {}
    for tag, o in OPEN.items():
        holders = {c for _, c, _ in o}
        assert len(holders) == 1, holders
        bp[tag] = holders.pop()
    R["openings"] = {tag: dict(count=len(o), by_pad_cell=dict(collections.Counter(io for io, _, _ in o)),
                               boxes=sorted({(b.width(), b.height()) for _, _, b in o})) for tag, o in OPEN.items()}
    same_places = sorted(str(b) for _, _, b in OPEN["outside"]) == sorted(str(b) for _, _, b in OPEN["r15"])
    R["openings"]["same_places"] = same_places
    print(f"[3] pad openings under IO cells: {R['openings']['outside']} / r15 {R['openings']['r15']}; the same boxes in both files: {same_places}")
    R["bondpad"] = {tag: dict(cell=bp[tag], **bondpad(S[tag].ly, S[tag].cells[bp[tag]])) for tag in ("outside", "r15")}
    for tag, d in R["bondpad"].items():
        print(f"[3] {tag}: bond pad cell {d['cell']}, opening {d['opening']} ({d['opening_um2']} um2)")
        for name, m in d["metal"].items():
            print(f"      {name}: area {m['area_um2']} um2, under the opening {m['under_opening_um2']} um2 = {m['coverage_pct']} %; "
                  f"slots {m['slot_widths']}; lines {dict(list(m['line_widths'].items())[:6])}")
        for name, v in d["via"].items():
            print(f"      {name}: {v['count']} vias, {v['touch_opening']} touch the opening ({v['inside_opening']} inside); arrays {v['arrays']}; "
                  f"gaps {v['gaps']}; enclosure {v['enclosure']}")
    # 4 PAD.19a per pad cell (the cells placed in the pad ring that hold a bond pad)
    R["pad19"] = {}
    for tag, s in (("outside", A), ("r15", B)):
        for n in sorted({io for io, _, _ in OPEN[tag]}):
            key = cmp15["name_map"].get(n, n) if tag == "outside" else n
            R["pad19"].setdefault(key, {})[tag] = dict(cell=n, **pad19(s.ly, s.cells[n]))
    for key, d in sorted(R["pad19"].items()):
        for tag, v in d.items():
            print(f"[4] {key} ({tag}: {v['cell']}): pad opening to metal of another net, um: " + ", ".join(f"{m} {v[m]}" for m, _ in METALS))
    # 5 the other changed cells
    R["trim"] = {}
    for pair, d in cmp15["shape_differences"].items():
        a, b = pair.split(" = ")
        R["trim"][pair] = {}
        for lay in d:
            k = tuple(int(x) for x in lay.split(" ")[0].split("/"))
            R["trim"][pair][lay] = near_vias(A, B, a, b, k)
            print(f"[5] {pair} {lay}: {R['trim'][pair][lay]}")
    # how many placements each changed cell has in the chip
    def placements(s, name):
        memo = {}

        def under(c):
            if c == name:
                return 1
            if c not in memo:
                memo[c] = sum(max(1, key[1]) * max(1, key[2]) * m * under(child) for key, cnt in s.insts(c).items() for child, m in cnt.items())
            return memo[c]
        return under(s.ly.top_cells()[0].name)
    R["placements"] = {n: placements(A, n) for n in sorted(set(cmp15["name_map"]) | {bp["outside"]})}
    print(f"[5] placements in the chip of the cells under another name: {R['placements']}")
    # 6 the IO library of the precheck image
    L = Sig(load(p_lib))
    R["iolib"] = dict(path=os.path.basename(p_lib), sha256=sha256(p_lib), r15=libcmp(L, B), outside=libcmp(L, A),
                      outside_pad_cells_in_library={n: (n in L.cells) for n in sorted(cmp15["name_map"])})
    for tag in ("r15", "outside"):
        d = R["iolib"][tag]
        print(f"[6] {tag} against {R['iolib']['path']}: {d['common']} cells of the same name, {len(d['differ'])} differ: {d['differ']}")
    print(f"[6] the outside file's renamed cells in the library by name: {R['iolib']['outside_pad_cells_in_library']}")
    # 7 what lies under the pad openings in the whole chip (DRM 9.3 is about circuits under the pad)
    R["under_openings"] = {}
    for tag in ("outside", "r15"):
        s = S[tag]
        top = s.ly.top_cells()[0]
        boxes = [b for _, _, b in OPEN[tag]]
        found = collections.Counter()
        for k, li in sorted(s.layers.items()):
            for b in boxes:
                it = top.begin_shapes_rec_overlapping(li, b)
                while not it.at_end():
                    if not it.shape().is_text():
                        found[f"{k[0]}/{k[1]} {LN.get(k, '')}".strip()] += 1
                    it.next()
        R["under_openings"][tag] = dict(found)
        print(f"[7] {tag}: shapes that overlap the {len(boxes)} pad openings, by layer: {dict(found)}")
    # 8 the other distances of DRM 9.2 (wedge bonding without CUP): pad opening to COMP / Poly2 / gates per pad cell
    #   (PAD.17, PAD.18: 15), to the seal ring's GUARD_RING_MK (167/5; PAD.15: 30) and pad metal to pad metal (PAD.20: 5)
    R["pad_guidelines"] = {}
    for tag in ("outside", "r15"):
        s, u = S[tag], S[tag].ly.dbu
        d = {}
        for n in sorted({io for io, _, _ in OPEN[tag]}):
            cell = s.cells[n]
            pad = flat(s.ly, cell, PAD).merged()
            comp, poly = flat(s.ly, cell, 22).merged(), flat(s.ly, cell, 30).merged()

            def dist(r):
                if not (r & pad).is_empty():
                    return 0.0
                v = [e.distance() * u for e in r.separation_check(pad, 40000).each()]
                return round(min(v), 3) if v else None
            key = cmp15["name_map"].get(n, n) if tag == "outside" else n
            d[key] = dict(cell=n, comp=dist(comp), poly2=dist(poly), gate=dist(comp & poly))
        top = s.ly.top_cells()[0]
        boxes = [b for _, _, b in OPEN[tag]]
        openings = pya.Region()
        for b in boxes:
            openings.insert(b)
        mk = flat(s.ly, top, 167, 5).merged()
        ring = mk.not_interacting(openings)                      # the seal ring's marking (the pads carry one each too)
        v = [e.distance() * u for e in ring.separation_check(openings, 60000).each()]
        m5 = flat(s.ly, top, 81).merged().interacting(openings)   # the pads' top metal
        sp = [e.distance() * u for e in m5.space_check(20000).each()]
        R["pad_guidelines"][tag] = dict(per_cell=d, opening_to_seal_ring_mark=round(min(v), 3) if v else None,
                                        seal_ring_mark_pieces=ring.count(), pad_metal5_space_min=round(min(sp), 3) if sp else None)
        print(f"[8] {tag}: pad opening to COMP / Poly2 / gate (um) per pad cell: " +
              "; ".join(f"{k.split('__')[-1]} {x['comp']} / {x['poly2']} / {x['gate']}" for k, x in d.items()) +
              f"; pad opening to the seal ring's GUARD_RING_MK: {R['pad_guidelines'][tag]['opening_to_seal_ring_mark']} um "
              f"({ring.count()} pieces of the mark away from the pads); smallest space between pads' Metal5 (< 20 um only): "
              f"{R['pad_guidelines'][tag]['pad_metal5_space_min']}")
    json.dump(R, open(os.path.join(out, "geom.json"), "w"), indent=1)
    print("GEOM_DONE", os.path.join(out, "geom.json"))


if __name__ == "__main__":
    main()
