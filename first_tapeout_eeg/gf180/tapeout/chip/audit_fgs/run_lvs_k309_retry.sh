#!/bin/zsh
# Audit of an outside GDS (12/10, FGS): second pass of the full-chip KLayout 0.30.9 LVS, after the first run
# (run_lvs_k309.sh) stopped with SIGSEGV inside the compare (NetlistCompareCore::derive_node_identities_from_ambiguity_group).
# The deck is a copy of layout/shims/gf180mcu_deep.lvs with one added line just before "result = compare" that writes
# the extracted layout netlist (after combine) to chip_top_dump.cir, so that a netlist exists even if the compare stops.
# Runs one after another, never side by side (each takes ~10 GB):
#   1. FGS      OUT/lvs_chip/chip_top.oas                        -> OUT/lvs_k309_chip_retry
#   2. r15      layout/runs/chip_top_r15/lvs_chip/chip_top.oas   -> OUT/lvs_k309_chip_r15ctl   (control: the 11/28 input)
# Both against the same CDL (the two chip_top.cdl files are byte-identical; checked here).
# usage: run_lvs_k309_retry.sh OUT          (from a Terminal panel tab, ~1 h per run)
set -u
OUT=$1
T=/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout
L=$T/layout
K=/Applications/KLayout/klayout.app/Contents/MacOS/klayout
R15=$L/runs/chip_top_r15/lvs_chip
cmp -s $OUT/lvs_chip/chip_top.cdl $R15/chip_top.cdl || { echo "the two CDL files differ"; exit 1; }
one() {   # tag oas dir
    local O=$3
    mkdir -p $O
    rm -f $O/done
    cp -p $2 $O/chip_top.oas || return 1
    cp -p $OUT/lvs_chip/chip_top.cdl $O/chip_top.cdl || return 1
    awk -v f="$O/chip_top_dump.cir" '/^result = compare/ { print "netlist.write(\"" f "\", RBA::NetlistSpiceWriter.new, \"layout netlist before the compare\")" } { print }' \
        $L/shims/gf180mcu_deep.lvs > $O/gf180mcu_deep_dump.lvs
    [ $(diff $L/shims/gf180mcu_deep.lvs $O/gf180mcu_deep_dump.lvs | grep -c '^>') -eq 1 ] || { echo "deck copy: not exactly one added line"; return 1; }
    shasum -a 256 $O/chip_top.oas $O/chip_top.cdl $L/shims/gf180mcu_deep.lvs $O/gf180mcu_deep_dump.lvs > $O/inputs.sha256
    echo "== $1: start $(date)"
    PATH=$L/shims:$PATH $K -b -r $O/gf180mcu_deep_dump.lvs -rd thr=8 -rd run_mode=flat -rd metal_top=11K -rd mim_option=B \
        -rd metal_level=5LM -rd poly_res=1k -rd mim_cap=2 -rd lvs_sub=VSS -rd verbose=false -rd spice_net_names=true \
        -rd spice_comments=false -rd scale=false -rd schematic_simplify=false -rd net_only=false -rd top_lvl_pins=false \
        -rd combine=true -rd purge=false -rd purge_nets=false -rd topcell=chip_top -rd input=$O/chip_top.oas \
        -rd schematic=$O/chip_top.cdl -rd report=$O/chip_top.lvsdb -rd target_netlist=$O/chip_top_ext.cir > $O/chip_top_lvs.log 2>&1
    echo "== $1: rc $? end $(date)"
    grep -E "Congratulations|don't match|Signal number|Total Run" $O/chip_top_lvs.log | cut -c1-160
    ls -la $O | cut -c1-120
    echo "rc_and_result: $(grep -c 'Congratulations! Netlists match' $O/chip_top_lvs.log) match line(s), $(grep -c 'Signal number' $O/chip_top_lvs.log) signal line(s)" > $O/done
}
$K -v
one FGS $OUT/lvs_chip/chip_top.oas $OUT/lvs_k309_chip_retry
one r15 $R15/chip_top.oas $OUT/lvs_k309_chip_r15ctl
echo LVS_K309_RETRY_DONE
