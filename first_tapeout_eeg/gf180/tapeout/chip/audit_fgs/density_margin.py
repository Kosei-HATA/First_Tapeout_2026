#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): the whole-die layer ratios of the precheck's density step against the
limits of the PDK's density deck (rule_decks/density.rb: COMP 25 to 70 %, Poly2 at least 14 %, Metal1..5 above
30 %), for FGS and for r15. The logs are only read.

usage: gf180/tools/venv310/bin/python -I density_margin.py FGS_klayout-density.log R15_klayout-density.log OUT.json
"""
import json
import re
import sys

RULES = {"COMP": (25.0, 70.0, "DCF.1b / DCF.1d"), "Poly2": (14.0, None, "PL.8"), "Metal1": (30.0, None, "M1.4"), "Metal2": (30.0, None, "M2.4"),
         "Metal3": (30.0, None, "M3.4"), "Metal4": (30.0, None, "M4.4"), "Metal5": (30.0, None, "M5.4")}


def ratios(path):
    out = {}
    for line in open(path, errors="replace"):
        m = re.search(r": (\w+) ratio: ([\d.]+) %", line)
        if m:
            out[m.group(1)] = float(m.group(2))
    return out


def main():
    fgs, r15, outpath = sys.argv[1:4]
    a, b = ratios(fgs), ratios(r15)
    res = {}
    for k, (lo, hi, rule) in RULES.items():
        res[k] = dict(rule=rule, min=lo, max=hi, fgs=round(a[k], 2), r15=round(b[k], 2), fgs_margin=round(min(a[k] - lo, (hi - a[k]) if hi else 1e9), 2),
                      r15_margin=round(min(b[k] - lo, (hi - b[k]) if hi else 1e9), 2))
        print(f"{k:7s} {rule:16s} limit {lo}{' to ' + str(hi) if hi else ' or more'} %: FGS {a[k]:.2f} % (margin {res[k]['fgs_margin']:.2f}), r15 {b[k]:.2f} % (margin {res[k]['r15_margin']:.2f})")
    json.dump(res, open(outpath, "w"), indent=1)
    print("smallest margin, FGS:", min(res.items(), key=lambda kv: kv[1]["fgs_margin"])[0], "| r15:", min(res.items(), key=lambda kv: kv[1]["r15_margin"])[0])


if __name__ == "__main__":
    main()
