#!/bin/zsh
# Audit of an outside GDS (12/10, FGS): the full-chip LVS (with the pad ring) with KLayout 0.30.9, as
# layout/runs/chip_top_r15/run_lvs_k309_chip_r15b.sh ran it for our r15 (same deck and switches as gf180lay.lvs();
# 0.30.12 / 0.30.13 stop after the compare on this design). First prep.py lvs GDS OUT (the flat OASIS with our labels
# and the CDL of our chip netlist with the PDK's IO cells), then this. Run from a Terminal panel tab (~50 min, ~5 GB).
# usage: run_lvs_k309.sh GDS OUT
set -u
GDS=$1
OUT=$2
T=/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout
L=$T/layout
PY=/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tools/venv310/bin/python
K=/Applications/KLayout/klayout.app/Contents/MacOS/klayout
[ -e /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ] && . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
export EEG_DIG_REV=r15
date
cd $L || exit 1
$PY -u $T/chip/audit_fgs/prep.py lvs $GDS $OUT > $OUT/lvs_prep.log 2>&1
echo "prep rc $?"
tail -3 $OUT/lvs_prep.log
O=$OUT/lvs_k309_chip
mkdir -p $O
cp -p $OUT/lvs_chip/chip_top.oas $OUT/lvs_chip/chip_top.cdl $O/ || exit 1
shasum -a 256 $GDS $O/chip_top.oas $O/chip_top.cdl $L/shims/gf180mcu_deep.lvs > $O/inputs.sha256
$K -v
date
PATH=$L/shims:$PATH $K -b -r $L/shims/gf180mcu_deep.lvs -rd thr=8 -rd run_mode=flat -rd metal_top=11K -rd mim_option=B \
    -rd metal_level=5LM -rd poly_res=1k -rd mim_cap=2 -rd lvs_sub=VSS -rd verbose=false -rd spice_net_names=true \
    -rd spice_comments=false -rd scale=false -rd schematic_simplify=false -rd net_only=false -rd top_lvl_pins=false \
    -rd combine=true -rd purge=false -rd purge_nets=false -rd topcell=chip_top -rd input=$O/chip_top.oas \
    -rd schematic=$O/chip_top.cdl -rd report=$O/chip_top.lvsdb -rd target_netlist=$O/chip_top_ext.cir > $O/chip_top_lvs.log 2>&1
echo "rc $?"
date
tail -4 $O/chip_top_lvs.log
echo LVS_K309_FGS_DONE
