#!/usr/bin/env python3
"""Audit of an outside GDS: the PDK's KLayout DRC with a chosen set of rule decks (our local PDK, the wafer.space
template's; the precheck runs "all,-antenna,-density,-cup" and antenna and density apart with its own PDK).
usage: gf180/tools/venv310/bin/python drc_local.py GDS OUTDIR DECKS     e.g. DECKS = cup   or   all
Prints {rule: violations}; the report is OUTDIR/chip_top.lyrdb."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "layout")))
import gf180lay as g  # noqa: E402

gds, out, decks = sys.argv[1], sys.argv[2], sys.argv[3]
counts = g.drc(gds, "chip_top", out, decks=decks)
log = open(os.path.join(out, "chip_top_drc.log")).read()
rules = sum(1 for ln in log.split("\n") if "Executing rule" in ln)
print(f"decks {decks}: {rules} rules run, {sum(counts.values())} violations {dict(sorted(counts.items()))}")
print("DRC_LOCAL_DONE")
