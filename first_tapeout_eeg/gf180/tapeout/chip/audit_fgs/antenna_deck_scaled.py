#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): the organizers' own antenna deck with every limit scaled down.

antenna_indep.py recomputes the antenna ratios with its own code. To show that its "deck" reading is the
organizers' evaluation, this script runs the organizers' deck itself (the PDK's KLayout deck inside the
precheck image, decks=antenna, as precheck step 11 calls it) on a copy in which every limit is multiplied by
SCALE (for example 0.1: Poly2 200 -> 20, Contact 10 -> 1, metal 400 -> 40, via 20 -> 2). Nothing else in the
deck is changed. The nets it reports are then the nets above SCALE x limit, which antenna_indep.py lists too.

The two outputs are not counted the same way: the deck writes up to 1000 gate shapes per net and stores them
cell by cell (a net inside a cell placed several times appears once), antenna_indep.py lists one entry per net
of the flat chip. The comparison therefore goes by the values the deck attaches to its markers: per rule, the
set of distinct (ratio, gate area, diode area, antenna perimeter area or via area) of the deck's markers must
equal the set of antenna_indep.py's nets (compared at 6 significant digits).

The deck is taken out of the image into WORKDIR/drc (the image is not changed); the copy's antenna.rb gets one
constant ANT_SCALE and the 32 limit arguments are multiplied by it. The script checks that 32 were patched.

usage: gf180/tools/venv310/bin/python -I antenna_deck_scaled.py WORKDIR IMAGE CHIP.gds SCALE OUT.json [INDEP.json]
"""
import json
import os
import re
import subprocess
import sys
import time

import klayout.db as kdb  # noqa: F401  (binds the geometry classes the report values use)
import klayout.rdb as rdb

DECK = "/workspace/gf180mcu/gf180mcuD/libs.tech/klayout/tech/drc"


def key(ratio, gate, diodes, ant):
    """the values of one net at 6 significant digits"""
    return tuple(float(f"{v:.6g}") for v in (ratio, gate, diodes, ant))


def patch(path, scale):
    s = open(path).read()
    n = 0
    s, k = re.subn(r"(antenna_check\(tgate, perimeter_only\(poly2_drawn, 0\.2\.um\), )200\)", r"\g<1>200 * ANT_SCALE)", s)
    n += k
    s, k = re.subn(r"(antenna_check\(tgate, contact, )10\)", r"\g<1>10 * ANT_SCALE)", s)
    n += k
    s, k = re.subn(r"(antenna_check_gf180mcu\(\w+, \w+, [\w.]+, )400(, n_diode)", r"\g<1>400 * ANT_SCALE\2", s)
    n += k
    s, k = re.subn(r"(antenna_check_gf180mcu_area\(\w+, \w+, )20(, n_diode)", r"\g<1>20 * ANT_SCALE\2", s)
    n += k
    calls = len(re.findall(r"^\s+antenna_check(?:_gf180mcu(?:_area)?)?\(", s, flags=re.M))
    if n != calls or n != 32:
        raise SystemExit(f"patched {n} of {calls} calls (expected 32)")
    i = s.index("def antenna_check_gf180mcu(")
    s = s[:i] + f"ANT_SCALE = {scale}\n\n" + s[i:]
    open(path, "w").write(s)
    return n


def main():
    work, image, gds, scale, outpath = os.path.abspath(sys.argv[1]), sys.argv[2], os.path.abspath(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    indep = sys.argv[6] if len(sys.argv) > 6 else None
    os.makedirs(work, exist_ok=True)
    base = ["docker", "run", "--rm", "--network=none", "--platform", "linux/amd64"]
    lyrdb = os.path.join(work, "antenna_scaled.lyrdb")
    if not os.path.exists(lyrdb):
        subprocess.run(f"{' '.join(base)} --entrypoint /bin/sh {image} -c 'tar -C {os.path.dirname(DECK)} -cf - drc' | tar -xf - -C {work}", shell=True, check=True)
        n = patch(os.path.join(work, "drc", "rule_decks", "antenna.rb"), scale)
        print("patched", n, "limits by", scale, flush=True)
        t0 = time.time()
        with open(os.path.join(work, "antenna_scaled.log"), "w") as log:
            subprocess.run(base + ["--memory=10g", "-v", f"{work}:/work", "-v", f"{os.path.dirname(gds)}:/in:ro", image, "klayout", "-b", "-zz", "-r", "/work/drc/gf180mcu.drc",
                                   "-rd", f"input=/in/{os.path.basename(gds)}", "-rd", "topcell=chip_top", "-rd", "report=/work/antenna_scaled.lyrdb", "-rd", "decks=antenna",
                                   "-rd", "variant=gf180mcuD", "-rd", "workers=1"], stdout=log, stderr=subprocess.STDOUT, check=True)
        print("deck run", round(time.time() - t0), "s", flush=True)
    r = rdb.ReportDatabase("x")
    r.load(lyrdb)
    rules = {}
    names = {}
    for cat in r.each_category():
        name = cat.name().strip("'\"")
        names[cat.rdb_id()] = name
        rules[name] = dict(text=cat.description, items=cat.num_items(), values=set())
    for it in r.each_item():
        v = {r.tag_name(x.tag_id): x.float() for x in it.each_value() if x.tag_id and x.is_float()}
        if "RATIO" in v:
            rules[names[it.category_id()]]["values"].add(key(v["RATIO"], v.get("GATE_AREA", 0.0), v.get("DIODES_AREA", 0.0), v.get("ANT_PERIMETER", v.get("ANT_AREA", 0.0))))
    rep = dict(image=image, input=gds, scale=scale, rules=rules)
    if indep:
        d = json.load(open(indep))
        f = d["min_frac"]
        if abs(f - scale) > 1e-12:
            raise SystemExit(f"antenna_indep.py listed nets above {f} of the limit, the deck was scaled by {scale}")
        cmp_ = {}
        ok = True
        print(f"{'rule':28s} {'deck markers':>12s} {'deck values':>11s} {'indep nets':>10s} {'indep values':>12s} {'only deck':>9s} {'only indep':>10s} {'deck max':>10s} {'indep max':>10s}")
        for rid, x in d["readings"]["deck"].items():
            # the deck's category names of the MIM rules: ANT.16_iii_ANT.14_M5_MIMB (metal) and ANT.16_iii_ANT.15_V4_MIMB (via)
            a = rules.get(rid, {}).get("values", set())
            b = {key(*n[:4]) for n in x["nets"]}
            same = a == b and rid in rules
            cmp_[rid] = dict(deck_markers=rules.get(rid, {}).get("items"), deck_distinct_values=len(a), indep_nets=x["nets_listed"], indep_distinct_values=len(b),
                             only_in_the_deck=sorted(a - b)[:20], only_in_antenna_indep=sorted(b - a)[:20], n_only_in_the_deck=len(a - b), n_only_in_antenna_indep=len(b - a),
                             deck_max_ratio=max((v[0] for v in a), default=0.0), indep_max_ratio=max((v[0] for v in b), default=0.0), same=same)
            ok = ok and same
            c = cmp_[rid]
            print(f"{rid:28s} {c['deck_markers']!s:>12s} {c['deck_distinct_values']:11d} {c['indep_nets']:10d} {c['indep_distinct_values']:12d} {c['n_only_in_the_deck']:9d} {c['n_only_in_antenna_indep']:10d} "
                  f"{c['deck_max_ratio']:10.4f} {c['indep_max_ratio']:10.4f}  {'same' if same else 'DIFFERENT'}")
        extra = sorted(set(rules) - set(cmp_))
        rep["compare"] = dict(rules=cmp_, categories_only_in_the_deck={n: rules[n]["items"] for n in extra}, all_same=ok and not any(rules[n]["items"] for n in extra))
        print("only in the deck:", rep["compare"]["categories_only_in_the_deck"])
        print("COMPARE", "ok" if rep["compare"]["all_same"] else "DIFFERENT")
    for x in rules.values():
        x["values"] = len(x["values"])
    with open(outpath, "w") as fo:
        json.dump(rep, fo, indent=1)
    print("ANTENNA_DECK_SCALED_DONE", outpath)


if __name__ == "__main__":
    main()
