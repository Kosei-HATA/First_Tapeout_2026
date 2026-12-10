#!/bin/zsh
# Audit of an outside GDS (12/10, FGS): the organizers' precheck, latest version 1.8.2 (released 12/4: PDK commit
# 90e033ba, LibreLane d6d652bb; index digest below), as they specify it for our order: --slot 1x0p5 --cob. Uses
# chip/precheck/run_precheck.sh (every count of metrics.json checked, Magic DRC really finished, ID cells, pad mask).
# About 1 to 2 h. Run from a Terminal panel tab.
# usage: run_precheck_fgs.sh GDS TAG OUT
set -u
GDS=$1
TAG=$2
OUT=$3
export PRECHECK_IMAGE=ghcr.io/wafer-space/gf180mcu-precheck@sha256:1273fe4a81a4df2aaa3a84254e337d430250fd1335159dbd1af60a47c577f615
date
/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/chip/precheck/run_precheck.sh $GDS $TAG > $OUT/precheck_$TAG.out 2>&1
echo "rc $?"
date
tail -25 $OUT/precheck_$TAG.out
echo PRECHECK_FGS_DONE
