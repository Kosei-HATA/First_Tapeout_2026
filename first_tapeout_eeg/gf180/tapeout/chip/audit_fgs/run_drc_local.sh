#!/bin/zsh
# usage: run_drc_local.sh GDS OUTDIR DECKS   (drc_local.py under nix for klayout; from a Terminal panel tab)
[ -e /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ] && . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
cd /Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/layout || exit 1
mkdir -p $2
date
/Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tools/venv310/bin/python -u /Users/noah/Codings/First_Tapeout_2026/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/drc_local.py $1 $2 $3 2>&1 | tee $2/drc_local_$3.out
date
