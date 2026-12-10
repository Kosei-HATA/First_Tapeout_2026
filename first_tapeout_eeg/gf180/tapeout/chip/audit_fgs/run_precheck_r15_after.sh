#!/bin/zsh
# The control for the audit of the outside GDS: the same precheck (latest, 1.8.2) on our r15 chip, after the run on
# the outside GDS has ended (two prechecks at once do not fit the Docker VM's 7.8 GiB, and both copy their input to
# runs/precheck/chip_top.gds). Run from a Terminal panel tab.
# usage: run_precheck_r15_after.sh WAIT_OUT R15_GDS TAG OUT
#        WAIT_OUT: the first run's output file (run_precheck.sh writes "precheck: passed|FAILED" into it at its end)
set -u
WAIT_OUT=$1
GDS=$2
TAG=$3
OUT=$4
date
echo "waiting for the first precheck to end ($WAIT_OUT)"
until grep -q -E '^precheck: (passed|FAILED)' $WAIT_OUT 2>/dev/null; do sleep 20; done
sleep 30
date
/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/run_precheck_fgs.sh $GDS $TAG $OUT
echo PRECHECK_R15_DONE
