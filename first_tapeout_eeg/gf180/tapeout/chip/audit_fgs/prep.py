#!/usr/bin/env python3
"""Audit of an outside GDS of the chip (12/10: FGS.gds of github.com/ymoriw/FT2026-EEG, 20261209/files): what our
own checks need before they can read it. The outside GDS is our r15 chip with other pad cells (their names too:
T62P_gf180mcu_fd_io__*, FG2E_*), so

  names   writes OUT/chip_top_pdknames.gds: the same layout with the four pad cells under their PDK names again
          (nothing else: the shapes and instances are checked to be the same), for the tools that find the IO cells
          by name (netgen_chip()'s flattening, supply_check.py)
  lvs     writes OUT/lvs_chip/chip_top.oas and chip_top.cdl as chip_lay.lvs_chip() prepares them for the KLayout
          LVS of the whole chip (labels of our pad table and core ports, flat), without running the LVS (KLayout
          0.30.12 stops after its compare: run_lvs_k309.sh runs 0.30.9 on the two files)
  netgen  chip_lay.netgen_chip() (Magic and Netgen) on OUT/chip_top_pdknames.gds, output in OUT/lvs_netgen
  connect chip_lay.connect_check() and supply_check.main() (the supplies from the GDS alone)

usage: EEG_DIG_REV=r15 gf180/tools/venv310/bin/python prep.py names|lvs|netgen|connect GDS OUT
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TAPEOUT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(TAPEOUT, "layout"))
sys.path.insert(0, os.path.join(TAPEOUT, "pex"))

# the outside pad cells -> the PDK cells whose devices they hold
PAD_NAMES = {"T62P_gf180mcu_fd_io__asig_5p0": "gf180mcu_fd_io__asig_5p0", "T62P_gf180mcu_fd_io__bi_24t": "gf180mcu_fd_io__bi_24t",
             "T62P_gf180mcu_fd_io__dvss": "gf180mcu_fd_io__dvss", "T62P_gf180mcu_fd_io__dvdd": "gf180mcu_fd_io__dvdd",
             "FG2E_b5a05466db29": "gf180mcu_fd_io__dvdd"}


def names(gds, out):
    import klayout.db as pya
    ly = pya.Layout()
    ly.read(gds)
    done = {}
    for a, b in PAD_NAMES.items():
        c = ly.cell(a)
        if c is None:
            continue
        assert ly.cell(b) is None, f"{b} is already in the layout"
        c.name = b
        done[a] = b
    assert sorted(done.values()) == sorted(set(PAD_NAMES.values())), f"not every pad cell found: {done}"
    path = os.path.join(out, "chip_top_pdknames.gds")
    ly.write(path)
    # the copy against the original: every cell's own shapes and instances, with the name map
    a, b = pya.Layout(), pya.Layout()
    a.read(gds)
    b.read(path)
    bad = 0
    for ca in a.each_cell():
        cb = b.cell(done.get(ca.name, ca.name))
        if cb is None:
            bad += 1
            continue
        for li in a.layer_indexes():
            info = a.get_info(li)
            lb = b.find_layer(info.layer, info.datatype)
            sa = collections.Counter(str(s) for s in ca.shapes(li).each())
            sb = collections.Counter(str(s) for s in cb.shapes(lb).each()) if lb is not None else collections.Counter()
            bad += sa != sb
        ia = collections.Counter((done.get(a.cell(i.cell_index).name, a.cell(i.cell_index).name), str(i.cplx_trans), i.na, i.nb) for i in ca.each_inst())
        ib = collections.Counter((b.cell(i.cell_index).name, str(i.cplx_trans), i.na, i.nb) for i in cb.each_inst())
        bad += ia != ib
    print(f"{path}: {len(done)} pad cells renamed {done}; cells that differ from the original: {bad}")
    return 1 if bad else 0


def lvs(gds, out):
    import chip_lay as C
    C.g.lvs = lambda *a, **k: (False, ["(not run here: run_lvs_k309.sh)"])
    a, I, nets = C.build()
    C.lvs_chip(gds, I, out)
    for f in ("chip_top.oas", "chip_top.cdl"):
        p = os.path.join(out, "lvs_chip", f)
        print(p, os.path.getsize(p), "bytes")
    return 0


def netgen(gds, out):
    import chip_lay as C
    ok = C.netgen_chip(os.path.join(out, "chip_top_pdknames.gds"), {"pads": C.pads()}, out)
    return 0 if ok else 1


def connect(gds, out):
    import chip_lay as C
    import supply_check
    bad = C.connect_check(os.path.join(out, "chip_top_pdknames.gds"), {"pads": C.pads()})
    print("chip_top connectivity with the pad ring:", "ok" if not bad else f"{len(bad)} problems")
    for b in bad:
        print("  " + b)
    rc = supply_check.main(os.path.join(out, "chip_top_pdknames.gds"))
    print("supply_check:", "ok" if not rc else "PROBLEMS")
    return 1 if (bad or rc) else 0


if __name__ == "__main__":
    cmd, gds, out = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    os.makedirs(out, exist_ok=True)
    sys.exit({"names": names, "lvs": lvs, "netgen": netgen, "connect": connect}[cmd](gds, out))
