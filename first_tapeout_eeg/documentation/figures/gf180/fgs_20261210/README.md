# 外部の提出候補 FGS の監査の図（2026-12-10）

外部のリポジトリ ymoriw/FT2026-EEG（コミット 930ac459）の `20261209/files/FGS.gds.gz` を、当方の 15 回目のチップ（r15、11/28）と比べた図。説明は [`gf180_fgs_audit_20261210.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_fgs_audit_20261210.md)。

| 図 | 中身 |
|---|---|
| `gf180_fgs_01_changes.png` | FGS が r15 から変えた箇所：72 個のパッドのボンドパッド（Metal3 と Via3 の左下の角の比べ）、DVDD のパッド 8 個のクランプの Metal2 の端、名前の違うセルの対応 |
| `gf180_fgs_02_pad_rules.png` | 変えたパッドと規則：スロットの幅（CUP.3）、開口の下の Via4（CUP.5）、ビアの配列の大きさ（CUP.7c）、開口から別の網の金属までの距離（PAD.19a） |
| `gf180_fgs_03_pad_inputs.png` | デジタルマクロの出力 5 本（MISO、MISO_OE、DRDY_N、RAW_DATA、RAW_CLK）のパッドの入力での遷移時間と IO ライブラリの上限、パッドを含めた MISO の遅れ（r15。FGS も同じ配線） |
| `gf180_fgs_04_pad_current.png` | 置き換えたボンドパッドの電気的な影響（アナログのパッド）：ボンドからコア側へ出るまでの層ごとの電流の分担（PDK のパッドと FGS）、パッドのセルの上限の電流 13.6 mA での最大の電流密度と tech LEF の上限、パッド 1 個あたりの抵抗の増加 |
| `gf180_fgs_05_more_checks.png` | 追加の分析（12/10 夜）：平坦にした全 52 層の XOR で差のある 6 層の面積（全てパッドのセルの中）、チップの電源の配線の層ごとの最大の電流密度と DC の上限、アナログの電源のパッドの帯 8 本ずつの電流と上限、AVDD のパッドの保護ダイオードの AVDD から DVDD への電流 |

- 対象：FGS.gds（展開、sha256 a4ce95a3…）、r15 の GDS（展開、sha256 816484ef…）。
- 図 05 の台本：[`xor_flat.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/xor_flat.py)、[`supply_em.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/supply_em.py)、[`pad_diode.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/pad_diode.py)（測定）、[`figs_more.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/figs_more.py)（図）。
- 台本：[`geom.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/geom.py)（測定、`geom.json`）、[`figs.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/figs.py)（図 01、02）、[`pad_nets.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/pad_nets.py) と [`pad_delay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/pad_delay.py)（測定）、[`figs_pad.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/figs_pad.py)（図 03）、[`pad_rc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/pad_rc.py)（ボンドパッドの抵抗、電流密度、容量。`pad_rc.json`）、[`figs_padrc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs/figs_padrc.py)（図 04）。
