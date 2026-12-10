#!/bin/zsh
# usage: run_connect.sh GDS OUT   (prep.py connect: connect_check + supply_check on OUT/chip_top_pdknames.gds; Terminal tab)
[ -e /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ] && . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
cd /Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/layout || exit 1
date
EEG_DIG_REV=r15 /Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tools/venv310/bin/python -u /Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/prep.py connect $1 $2 2>&1 | tee $2/connect.log
echo "CONNECT_FGS_DONE rc=${pipestatus[1]}" | tee -a $2/connect.log
date
