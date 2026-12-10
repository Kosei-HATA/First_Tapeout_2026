#!/bin/zsh
# Audit of an outside GDS (12/10, FGS): the full-chip LVS with Magic and Netgen (chip_lay.netgen_chip(): the PDK's IO
# cells with their ESD diodes, which the KLayout deck does not extract) on the copy with the PDK's pad cell names
# (prep.py names). About 1.5 to 4 h. Run from a Terminal panel tab.
# usage: run_netgen.sh GDS OUT
set -u
GDS=$1
OUT=$2
T=/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout
PY=/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tools/venv310/bin/python
[ -e /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ] && . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
command -v nix-shell > /dev/null || { echo "no nix-shell"; exit 1; }
export EEG_DIG_REV=r15
cd $T/layout || exit 1
date
$PY -u $T/chip/audit_fgs/prep.py netgen $GDS $OUT > $OUT/netgen.log 2>&1
echo "rc $?"
date
tail -3 $OUT/netgen.log
echo NETGEN_FGS_DONE
