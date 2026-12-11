#!/bin/zsh
# Audit of an outside GDS (12/11, FGS): the organizers' precheck, version 1.8.3 (tagged 12/10 22:12 JST, revision
# f4fd9881: PDK commit 18519922, LibreLane 3.1.0rc1 ad205bb2, nix-eda 8.0.0; index digest below, taken from the
# registry on 12/11), as they specify it for our order: --slot 1x0p5 --cob. Same wrapper as the 1.8.2 run of
# 12/10 (run_precheck_fgs.sh): chip/precheck/run_precheck.sh checks every count of metrics.json, that the Magic
# DRC really finished, the ID cells and the pad mask.
# What 1.8.3 changes against 1.8.2 for a finished GDS: the Magic DRC gains MSLOTn.1 (metal wider than 30 um) and
# DF.18 / DF.19 (deep n-well to diffusion); the KLayout deck's DF.13 is rewritten (size_inside); tool versions.
# About 1 to 2 h. Run from a Terminal panel tab.
# usage: run_precheck_fgs_v183.sh GDS TAG OUT
set -u
GDS=$1
TAG=$2
OUT=$3
export PRECHECK_IMAGE=ghcr.io/wafer-space/gf180mcu-precheck@sha256:7c1e66a29f9841ef2e9ab17f5954ccef17a7868b86d07242399e4568d1509c97
date
/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/chip/precheck/run_precheck.sh $GDS $TAG > $OUT/precheck_$TAG.out 2>&1
echo "rc $?"
date
tail -25 $OUT/precheck_$TAG.out
echo PRECHECK_FGS_V183_DONE
