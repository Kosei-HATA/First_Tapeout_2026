#!/usr/bin/env python3
"""Time Magic's full DRC on one cell of a layout in two precheck images.

precheck 1.8.3 carries a PDK whose Magic deck has a maximum-width rule of 30 um on every metal level. The
largest distance in a deck is also the distance within which Magic looks at neighbouring subcells, so the rule
changes the run time of the hierarchical check as well as its result. This script cuts one cell (with its
subcells) out of a GDS file and, in each image, runs Magic twice with the settings of the precheck's own DRC
script (`drc euclidean on`, `drc style drc(full)`): once only reading and loading the cell, once also checking
it. The difference of the two wall times is the time of the check. Rule names and box counts are recorded.

Usage: gf180/tools/venv310/bin/python -I magic_drc_time.py GDS CELL WORKDIR OUT.json IMAGE_A IMAGE_B [LIMIT_S [CLIP]]
  WORKDIR is mounted into the containers. LIMIT_S (default 1800) stops a check that runs longer; the entry then
  says "finished": false and its time is a lower bound. CLIP = x1,y1,x2,y2 in um takes only that window of CELL
  (KLayout's clip: subcells inside the window keep their hierarchy), to time a part of a cell too large to wait for.
"""
import json
import os
import subprocess
import sys
import time

import klayout.db as kdb

RC = "/workspace/gf180mcu/gf180mcuD/libs.tech/magic/gf180mcuD.magicrc"
READ = """crashbackups disable
locking disable
units internal
gds noduplicates true
gds readonly true
gds maskhints true
gds read /data/cell.gds
magic::suspendall
load %(cell)s
select top cell
"""
CHECK = """drc euclidean on
drc style drc(full)
drc check
set r [drc listall why]
set f [open /data/%(tag)s.out w]
foreach {why boxes} $r {
    set seen [dict create]
    foreach b $boxes { dict set seen $b 1 }
    puts $f "WHY [llength $boxes] [dict size $seen] $why"
}
puts $f "DONE"
close $f
"""


def run(work, image, tag, cell, check, limit):
    with open(os.path.join(work, tag + ".tcl"), "w") as f:
        f.write(READ % dict(cell=cell) + (CHECK % dict(tag=tag) if check else "") + "quit -noprompt\n")
    outp = os.path.join(work, tag + ".out")
    if os.path.exists(outp):
        os.remove(outp)
    name = f"magic_drc_time_{os.getpid()}_{tag}"
    cmd = ["docker", "run", "--rm", "--name", name, "--network=none", "--platform", "linux/amd64", "--memory=3g",
           "-v", f"{work}:/data", image, "magic", "-dnull", "-noconsole", "-rcfile", RC, f"/data/{tag}.tcl"]
    t0 = time.time()
    with open(os.path.join(work, tag + ".log"), "w") as log:
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        try:
            rc = p.wait(timeout=limit)
            stopped = False
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rc = p.wait()
            stopped = True
    wall = time.time() - t0
    rules, done = {}, False
    if os.path.exists(outp):
        for line in open(outp):
            if line.startswith("WHY "):
                _, n, d, why = line.rstrip("\n").split(" ", 3)
                rules[why] = {"boxes": int(n), "distinct_boxes": int(d)}
            elif line.startswith("DONE"):
                done = True
    return {"wall_s": round(wall, 1), "rc": rc, "stopped_at_limit": stopped, "finished": (done if check else rc == 0), "rules": rules}


def main():
    gds, cell, work, out, image_a, image_b = sys.argv[1:7]
    limit = float(sys.argv[7]) if len(sys.argv) > 7 else 1800.0
    os.makedirs(work, exist_ok=True)
    work = os.path.abspath(work)
    ly = kdb.Layout()
    ly.read(gds)
    c = ly.cell(cell)
    if c is None:
        sys.exit(f"no cell {cell}")
    clip = None
    if len(sys.argv) > 8:
        clip = [float(v) for v in sys.argv[8].split(",")]
        c = ly.cell(ly.clip(c.cell_index(), kdb.DBox(*clip).to_itype(ly.dbu)))
        cell = "clip_window"
        c.name = cell
    opt = kdb.SaveLayoutOptions()
    opt.add_cell(c.cell_index())
    opt.select_all_layers()
    ly.write(os.path.join(work, "cell.gds"), opt)
    box = c.dbbox()
    rep = {"gds": gds, "cell": sys.argv[2], "clip_um": clip, "size_um": [round(box.width(), 3), round(box.height(), 3)],
           "subcells": len(c.called_cells()), "instances_in_cell": c.child_instances(), "limit_s": limit, "images": {}}
    for key, image in (("a", image_a), ("b", image_b)):
        read = run(work, image, f"{key}_read", cell, False, limit)
        chk = run(work, image, f"{key}_check", cell, True, limit)
        rep["images"][key] = {"image": image, "read": read, "check": chk,
                              "check_minus_read_s": round(chk["wall_s"] - read["wall_s"], 1)}
        print(f"{key} {image[-12:]}: read {read['wall_s']} s, read+check {chk['wall_s']} s "
              f"({'finished' if chk['finished'] else 'NOT finished'}), rules {chk['rules']}", flush=True)
        with open(out, "w") as f:
            json.dump(rep, f, indent=1)
    a, b = rep["images"]["a"], rep["images"]["b"]
    if a["check"]["finished"] and b["check"]["finished"] and a["check_minus_read_s"] > 0:
        rep["ratio_b_over_a"] = round(b["check_minus_read_s"] / a["check_minus_read_s"], 2)
        print("ratio of the check time, b over a:", rep["ratio_b_over_a"])
    elif a["check"]["finished"] and a["check_minus_read_s"] > 0:
        rep["ratio_b_over_a_at_least"] = round(b["check_minus_read_s"] / a["check_minus_read_s"], 2)
        print("b did not finish; ratio at least", rep["ratio_b_over_a_at_least"])
    with open(out, "w") as f:
        json.dump(rep, f, indent=1)


if __name__ == "__main__":
    sys.exit(main())
