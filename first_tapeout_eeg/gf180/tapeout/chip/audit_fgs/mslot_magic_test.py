#!/usr/bin/env python3
"""What Magic's new slot rule (precheck 1.8.3, MSLOT1.1 .. MSLOTMT.1) flags.

Builds a small layout with known shapes, runs Magic of the precheck image on it
with the DRC style the precheck uses (drc(full)), and compares the flagged
shapes with the expectation:

  A  Metal5 31 x 31 um square                      flagged
  B  Metal5 29 x 200 um bar                        not flagged
  C  Metal5 L of two 29 um wide arms               not flagged (bend_ok)
  D  Metal5 60 x 31 um                             flagged
  E  Metal5 and Metal4 31 x 31 um with a Via4 row  flagged on both (no via exemption)
  F  Metal4 31 x 31 um                             flagged

With GDS and cell names, each named cell is also cut out of the GDS (with its subcells) and run alone:
the rules Magic reports for it, the number of boxes and of distinct boxes. This shows what the rule does
on real cells (a PDK pad cell, a MIM capacitor cell) without the hours of a full-chip run.

Usage: mslot_magic_test.py WORKDIR IMAGE OUT.json [GDS CELL [CELL ...]]
  (WORKDIR is mounted into the container; python with klayout.db)
"""
import json
import os
import subprocess
import sys

import klayout.db as kdb

UNIT_UM = 0.005        # Magic's internal unit in this technology
SHAPES = {             # name: (x0, expected Metal5, expected Metal4)
    "A": (0.0, True, False),
    "B": (100.0, False, False),
    "C": (200.0, False, False),
    "D": (400.0, True, False),
    "E": (500.0, True, True),
    "F": (600.0, False, True),
}
TCL = """gds read /data/t.gds
load t
select top cell
expand
drc style drc(full)
drc euclidean on
drc check
drc catchup
set r [drc listall why]
set f [open /data/t.out w]
foreach {why boxes} $r {
    puts $f "WHY $why"
    foreach b $boxes { puts $f "BOX $b" }
}
puts $f "COUNT [drc list count total]"
close $f
quit -noprompt
"""


def build(path):
    ly = kdb.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("t")
    m5, m4, v4 = ly.layer(81, 0), ly.layer(46, 0), ly.layer(41, 0)

    def box(layer, x0, y0, x1, y1):
        top.shapes(layer).insert(kdb.DBox(x0, y0, x1, y1))

    box(m5, 0, 0, 31, 31)
    box(m5, 100, 0, 129, 200)
    box(m5, 200, 0, 229, 100)
    box(m5, 200, 71, 300, 100)
    box(m5, 400, 0, 460, 31)
    box(m5, 500, 0, 531, 31)
    box(m4, 500, 0, 531, 31)
    for i in range(20):
        box(v4, 515.37, 2 + i * 1.4, 515.63, 2.26 + i * 1.4)
    box(m4, 600, 0, 631, 31)
    ly.write(path)


CELL_TCL = """gds readonly true
gds read /data/%(gds)s
load %(cell)s
select top cell
expand
drc euclidean on
drc style drc(full)
drc check
drc catchup
set r [drc listall why]
set f [open /data/%(tag)s.out w]
foreach {why boxes} $r {
    set seen [dict create]
    foreach b $boxes { dict set seen $b 1 }
    puts $f "WHY [llength $boxes] [dict size $seen] $why"
}
close $f
quit -noprompt
"""


def run_cells(work, image, gds, names):
    ly = kdb.Layout()
    ly.read(gds)
    res = {}
    for i, name in enumerate(names):
        cell = ly.cell(name)
        if cell is None:
            res[name] = {"error": "no such cell"}
            continue
        tag = f"cell{i}"
        opt = kdb.SaveLayoutOptions()
        opt.add_cell(cell.cell_index())
        opt.select_all_layers()
        ly.write(os.path.join(work, tag + ".gds"), opt)
        with open(os.path.join(work, tag + ".tcl"), "w") as f:
            f.write(CELL_TCL % dict(gds=tag + ".gds", cell=name, tag=tag))
        outp = os.path.join(work, tag + ".out")
        if os.path.exists(outp):
            os.remove(outp)
        cmd = ["docker", "run", "--rm", "--network=none", "--platform", "linux/amd64", "--memory=1500m",
               "-v", f"{work}:/data", image, "magic", "-dnull", "-noconsole", "-rcfile",
               "/workspace/gf180mcu/gf180mcuD/libs.tech/magic/gf180mcuD.magicrc", f"/data/{tag}.tcl"]
        with open(os.path.join(work, tag + ".log"), "w") as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
        rules = {}
        if os.path.exists(outp):
            for line in open(outp):
                if line.startswith("WHY "):
                    _, n, d, why = line.rstrip("\n").split(" ", 3)
                    rules[why] = {"boxes": int(n), "distinct_boxes": int(d)}
        box = cell.dbbox()
        res[name] = {"rc": rc, "size_um": [round(box.width(), 3), round(box.height(), 3)], "finished": os.path.exists(outp), "rules": rules}
        print(f"cell {name} ({box.width():.1f} x {box.height():.1f} um): rc {rc}, rules {rules}")
    return res


def main():
    work, image, out = sys.argv[1:4]
    os.makedirs(work, exist_ok=True)
    work = os.path.abspath(work)
    build(os.path.join(work, "t.gds"))
    with open(os.path.join(work, "t.tcl"), "w") as f:
        f.write(TCL)
    res = os.path.join(work, "t.out")
    if os.path.exists(res):
        os.remove(res)
    cmd = ["docker", "run", "--rm", "--network=none", "--platform", "linux/amd64", "--memory=1g",
           "-v", f"{work}:/data", image, "magic", "-dnull", "-noconsole", "-rcfile",
           "/workspace/gf180mcu/gf180mcuD/libs.tech/magic/gf180mcuD.magicrc", "/data/t.tcl"]
    with open(os.path.join(work, "t.log"), "w") as log:
        rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
    hits = {}
    why = None
    count = None
    for line in open(res):
        if line.startswith("WHY "):
            why = line[4:].strip()
        elif line.startswith("BOX "):
            hits.setdefault(why, set()).add(tuple(int(v) for v in line.split()[1:5]))
        elif line.startswith("COUNT "):
            count = int(line.split()[1])
    found = {n: {"Metal5": False, "Metal4": False} for n in SHAPES}
    other = []
    for why, boxes in hits.items():
        level = "Metal5" if "MSLOTMT.1" in why else "Metal4" if "MSLOT4.1" in why else None
        if level is None:
            other.append(why)
            continue
        for b in boxes:
            x = b[0] * UNIT_UM
            for n, (x0, _, _) in SHAPES.items():
                if x0 - 0.5 <= x <= x0 + 99.5:
                    found[n][level] = True
    ok = rc == 0 and not other and all(found[n]["Metal5"] == e5 and found[n]["Metal4"] == e4 for n, (_, e5, e4) in SHAPES.items())
    rep = {"image": image, "rc": rc, "magic_count": count, "rules": sorted(hits), "distinct_boxes": {k: len(v) for k, v in hits.items()},
           "found": found, "expected": {n: {"Metal5": e5, "Metal4": e4} for n, (_, e5, e4) in SHAPES.items()}, "other_rules": other, "ok": ok}
    if len(sys.argv) > 5:
        rep["cells_of"] = sys.argv[4]
        rep["cells"] = run_cells(work, image, sys.argv[4], sys.argv[5:])
    with open(out, "w") as f:
        json.dump(rep, f, indent=1)
    for n in SHAPES:
        print(n, "found", found[n], "expected", rep["expected"][n])
    print("rules:", rep["rules"], "| count reported by Magic:", count)
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
