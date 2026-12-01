# GF180 EEG チップ 15 回目（r15）：チップ全体とアナログ部の最終仕様（2026-12-01）

## 0. 本書の位置付け

### 0.1 対象と範囲

- 対象は 15 回目のチップ（r15）。11/28 に組み直した版（`gf180/tapeout/chip/gds/chip_top_fill_r15_20261128.gds.gz`）であり、11/28 にユーザーが使うチップと決めた。
- 14 回目と 15 回目の変更はデジタル制御のマクロのみである。したがってアナログ部は、13 回目の AFE（afe_top）と、12 回目までに決まったその他のブロックである（付録 A）。13 回目の変更は AFE の配線のみで、AFE のネットリストは 10/24 から変わらない。
- デジタル部（レジスタ、SPI、シーケンサ、データの経路、ADC 側のデジタル部、ホストの手順の全体）は `gf180_digital_final_spec_r15_20261130.md`（以下「デジタル仕様」）に定める。本書は、チップの全体（パッド、電源、クロック、ブロックのつながり）、アナログ部、基板とホストへのアナログ側の要件、性能、検証の結果を定める。
- 記録の文書（設計の覚え書き、組み立ての記録、実際に近い条件の評価、作業管理表）は、決定と経過の記録として残す。設計の覚え書きの多くは 10/22〜26 の時点のもので、その後の変更（付録 A）を含まない。値が食い違うときは本書を正とする。

### 0.2 数値の出どころと照合

- 数値は二通りの源から取る。
  - ネットリストから生成する表：ブロック、パッド、端子、主な素子、デカップリング、試験用マルチプレクサの選択。チップの LVS が比べるネットリスト（コアとチップ全体）と、各ブロックのネットリストを読む。
  - 記録の文を引く表：性能、要件、制約、検証の結果、版の経過。各行は、それが拠る記録の文を持つ（`gf180/tapeout/chip/spec/chip_records.py`）。行の値の数値はその文の数値であり、その文は今も記録にある（行の番号は照合のたびに探し直す）。
- 値には、どの版のチップの、どの条件の結果かを付す。条件は typical（27 °C）、モンテカルロ（MC）、コーナー、回路図、抽出（PEX）、チップの配線の別である。13 回目の変更（AFE の加算点の配線）に関わらない量は、12 回目以前の値を引く。
- 表と図は `gf180/tapeout/chip/spec/chip_spec.py` が生成する（`gen`）。`fresh` は、生成の部分が源と一致すること、端子とパッドの説明に過不足がないこと、記録の文の存在と数値、本文の引く数値（パッドとデカップリングの個数）を照合する。`selftest` は、わざと入れた誤りの全てを検出することを確かめる。
- 行の ID：PF（主な仕様）、SP（電源と基準）、PA（AFE）、OD（オフセット DAC）、PD（ADC）、BI（バイアス）、PC（チップとしての性能）、BD（基板への要件）、HS（ホストへの要件）、VF（検証）、LM（制約と未決）、RV（版の経過）。

**表 0-1 源**

<!-- BEGIN GENERATED sources -->
| ファイル | 中身 | sha256 の頭 8 桁 |
|---|---|---|
| `gf180/tapeout/chip/eeg_chip.spice` | チップのネットリスト（全体の LVS の比べる相手）：パッドのセルと網 | fd6b24ab |
| `gf180/tapeout/chip/padring/pad_geometry.json` | パッドリングの形：パッドの辺と位置 | d44bb5df |
| `PDK の gf180mcu_fd_io.cdl` | PDK の IO セルの CDL：端子の並び | a43ffda1 |
| `gf180/tapeout/chip/eeg_core.spice` | コアのネットリスト：ブロック、接続、デカップリング | a355d362 |
| `gf180/tapeout/afe/eeg_afe.spice` | AFE（eeg_afe）のネットリスト：端子と素子。表の行の出典（注記） | 552f454e |
| `gf180/tapeout/afe/eeg_afe_clk.spice` | AFE のクロックドライバ（eeg_afe_clk）のネットリスト：端子と素子。表の行の出典（注記） | 7d673daa |
| `gf180/tapeout/adc/eeg_adc.spice` | ADC（eeg_adc）のネットリスト：端子と素子。表の行の出典（注記） | 08ac2ea2 |
| `gf180/tapeout/adc/eeg_ref.spice` | 基準電圧の経路（eeg_ref）のネットリスト：端子と素子。表の行の出典（注記） | cfaed0a4 |
| `gf180/tapeout/bias/eeg_bias.spice` | バイアス（eeg_bias）のネットリスト：端子と素子。表の行の出典（注記） | fda2c7f1 |
| `gf180/tapeout/test/eeg_testmux.spice` | 試験用マルチプレクサ（eeg_testmux）のネットリスト：端子と素子 | d6984694 |
| `gf180/tapeout/adc/eeg_adc_otas.spice` | ADC の部分回路のネットリスト：素子 | 7111e0cc |
| `gf180/tapeout/adc/eeg_dac1.spice` | ADC の部分回路のネットリスト：素子。表の行の出典（注記） | 202b41d1 |
| `gf180/tapeout/adc/eeg_dac2.spice` | ADC の部分回路のネットリスト：素子。表の行の出典（注記） | f46bf9fb |
| `gf180/tapeout/adc/eeg_quantizer.spice` | ADC の部分回路のネットリスト：素子。表の行の出典（注記） | 5ab22b3f |
| `gf180/tapeout/adc/eeg_adc_clk.spice` | ADC の部分回路のネットリスト：素子 | cc9b50e6 |
| `documentation/gf180_afe_noise_20261022.md` | 記録：表の行の出典 | f2c91b78 |
| `documentation/gf180_chip_assembly_20261023.md` | 記録：表の行の出典 | 7604f350 |
| `documentation/gf180_digital_final_spec_r15_20261130.md` | 記録：表の行の出典 | da66da46 |
| `documentation/gf180_digital_verification_20261024.md` | 記録：表の行の出典 | 66e40184 |
| `documentation/gf180_electrode_dc_20261022.md` | 記録：表の行の出典 | 4f704c5c |
| `documentation/gf180_feasibility.md` | 記録：表の行の出典 | 2e6a9755 |
| `documentation/gf180_floorplan_20261022.md` | 記録：表の行の出典 | 6a24a60f |
| `documentation/gf180_input_output_20261112.md` | 記録：表の行の出典 | 2876287e |
| `documentation/gf180_quantizer_20261022.md` | 記録：表の行の出典 | 3dbdba7b |
| `documentation/gf180_realistic_eval_20261028.md` | 記録：表の行の出典 | dd463875 |
| `documentation/gf180_tapeout_tracker.md` | 記録：表の行の出典 | 6496b28c |
| `documentation/gf180_test_decap_20261022.md` | 記録：表の行の出典 | 66d88005 |
| `documentation/gf180_verification_coverage_20261029.md` | 記録：表の行の出典 | 0603158c |
| `gf180/tapeout/afe/make_afe_netlist.py` | 記録：表の行の出典 | 0ff25cf5 |
| `gf180/tapeout/chip/make_core_netlist.py` | 記録：表の行の出典 | 660e89ca |
| `gf180/tapeout/layout/chip_lay.py` | 記録：表の行の出典 | 56b88c56 |
<!-- END GENERATED sources -->

## 1. チップの概要

### 1.1 用途と信号の流れ

- 脳波（EEG）の一つの差動の電極入力を増幅し、デジタルの値として SPI で出すチップ。
- 信号の流れ：
  - 電極（ELP、ELN）は入力チョッパ（TG）を経て入力の容量 Cin に入る。増幅器はチョッパで変調した容量結合の計装増幅器（CCIA、以下 AFE）で、出力チョッパで復調して ADC に渡す（第 4 節）。
  - 電極の DC オフセットは、AFE の加算点に電荷を注ぐ容量の DAC（オフセット DAC）で打ち消す（第 5 節）。
  - ADC は連続時間の 2 次、5 bit の ΣΔ 変調器。第 1 段の帰還は抵抗の DAC1、第 2 段は電流の DAC2 である（第 6 節）。
  - 量子化器の 31 本の判定（TH）は ADC 側のデジタル部（eeg_adc_dig）が取り込み、符号（CODE）と DAC の選択（DWA）を作る。デジタル制御（eeg_digital_top）が CIC で間引き、SPI で出す（デジタル仕様）。
- 支えるブロック：バイアス（第 7 節）、基準電圧の経路（第 3.2 節）、AFE のクロックドライバ（第 4.6 節）、試験用マルチプレクサ（第 8 節）、デカップリング（第 3.5 節）。
- 図 1-1 は、コアのネットリストから生成したブロックのつながり。矢印は端子の向き（出力から入力へ）、電源とグラウンドは省く。網の名の「×n」は n 本の束。

**図 1-1 ブロックのつながり（コアのネットリストから生成）**

<!-- BEGIN GENERATED diagram -->
```mermaid
flowchart LR
  PD(["デジタルのパッド（MCLK、RESET_N、SPI、DRDY_N、RAW）"])
  PE(["電極 ELP／ELN"])
  PR(["基準 VREFP／VREFN"])
  PT(["ATP（試験）"])
  PV(["VCM（外付けの容量）"])
  XACLK["AFE のクロックドライバ"]
  XADC["ADC"]
  XADIG["eeg_adc_dig"]
  XAFE["AFE"]
  XBIAS["バイアス"]
  XDIG["eeg_digital_top"]
  XREF["基準電圧の経路"]
  XTM["試験用マルチプレクサ"]
  PE -->|"ELP, ELN"| XAFE
  XAFE -->|"OUTP, OUTN"| XADC
  XAFE -->|"OUTP, OUTN"| XTM
  XBIAS -->|"VCM, VBN, VBCM, BLP, BLN"| XAFE
  XBIAS -->|"VCM, VBN1, VNC1, VPC1, VBCM1, VBPC2, VBNC2, IDP, IDN, IQ"| XADC
  XBIAS -->|"VCM, VBN, VBCM, VBN1, VNC1, VPC1, VBPC2, VBNC2, ITST"| XTM
  XBIAS -->|"VCM"| PV
  XACLK -->|"RSTA, CIA, NCIA, CIB, NCIB, CDA, NCDA, CDB, NCDB, OFPH"| XAFE
  XDIG -->|"OFS, OFM×10, OFEN×4, CPF×4"| XAFE
  XDIG -->|"CHOP, CHOP_OUT, CHOP_BLANK, CHOP_EN, AFE_RST"| XACLK
  XDIG -->|"AFE_RST, CHOP1, DAC_CLK, CMP_STROBE, ADC_ZERO"| XADC
  XADIG -->|"SEL1×31, SEL2×31"| XADC
  XADC -->|"TH×31"| XADIG
  XREF -->|"VREFP, VREFN"| XADC
  XREF -->|"VREFP, VREFN"| XBIAS
  XREF -->|"VREFP, VREFN"| XTM
  XADC -->|"O2P, O2N"| XTM
  XDIG -->|"DAC_LOAD, DWA_EN, ADC_RST_N, TH_CAPTURE"| XADIG
  PD -->|"MCLK"| XADIG
  PD -->|"MCLK, CS_N, MOSI, RESET_N, SCLK"| XDIG
  XADIG -->|"CODE×5"| XDIG
  XDIG -->|"DRDY_N, MISO, MISO_OE, RAW_CLK, RAW_DATA"| PD
  XDIG -->|"IB×2, BN×2, BP×2"| XBIAS
  XDIG -->|"TC×5"| XTM
  PR -->|"VREFP_PAD, VREFN_PAD"| XREF
  XTM -->|"ATP"| PT
```
<!-- END GENERATED diagram -->

### 1.2 主な仕様

**表 1-1 主な仕様**

<!-- BEGIN GENERATED perf_sum -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| PF-01 | 入力 | 電極の差動の入力（ELP、ELN）。各々二つのパッド | — | make_core_netlist.py L28 |
| PF-02 | 帯域 | 0.5〜100 Hz | 設計の目標 | tapeout_tracker L47 |
| PF-03 | フルスケール | 電極換算 0.943 mV pk（ADC の入力で 0.279 V pk） | 判断ゲート 1 | tapeout_tracker L39 |
| PF-04 | 目標 | ENOB 16.5 bit（SNDR 101.1 dB、総残差 5.88 nVrms。電極の雑音は別に評価） | AFE と ADC 自身 | tapeout_tracker L49 |
| PF-05 | ENOB（フルスケールの正弦波、DATA の SINAD） | 16.61 bit（9 本の記録の平均） | r12 の抽出したブロックの鎖、typical | realistic_eval_20261028 L676 |
| PF-06 | ENOB のばらつき | 30 ダイで 16.54〜16.69 bit、角で 16.54〜16.63 bit | r12 の鎖 | tapeout_tracker L66 |
| PF-07 | AFE の雑音（電極換算、0.5〜100 Hz） | 5.336 nVrms | r13（今のチップの AFE）、typical、チップの動作点 | realistic_eval_20261028 L91 |
| PF-08 | AFE の雑音のばらつき | 5.248〜5.503 nVrms（平均 5.346） | r13、モンテカルロ 30 | realistic_eval_20261028 L94 |
| PF-09 | 残差の総和（予算の積み直し） | 5.60 nVrms、16.57 bit | 11/12、ADC 側は測った値 | realistic_eval_20261028 L133 |
| PF-10 | AFE の利得（電極から ADC の入力） | 297.40 | r13、typical、2 kHz | realistic_eval_20261028 L1136 |
| PF-11 | DATA への換算 | DATA ≈ −1,713 ＋ 5,144 ×（電極の入力、µV） | r12 の通し、typical | input_output_20261112 L19 |
| PF-12 | DATA の 1 カウント | 電極で 0.194 nV | r12 | input_output_20261112 L20 |
| PF-13 | 周波数特性（CIC の sinc³） | 100 Hz で −0.43 dB、262 Hz で −3 dB | — | input_output_20261112 L23 |
| PF-14 | 出力のデータ速度 | 1 kSPS（CIC R=1024） | — | tapeout_tracker L42 |
| PF-15 | クロック | MCLK 32.768 MHz、ADC 1.024 MHz（÷32）、AFE のチョッパ 128 kHz（÷256。64 kHz も選べる） | — | tapeout_tracker L42 |
| PF-16 | OTA1 のチョッパ | 4 kHz（1／2／4／8／16 kHz と停止を選べる） | — | tapeout_tracker L42 |
| PF-17 | DVDD | 3.3 V | — | tapeout_tracker L128 |
| PF-18 | AVDD | ダイごとに合わせる（ss のダイは 3.45 V、ほかは 3.40〜3.43 V） | 11/18 の決定 | tapeout_tracker L128 |
| PF-19 | AVDD の電流 | 27.4 mA | r12 の配線、typical、AFE_IBIAS 3、基板の AVDD 3.3 V | realistic_eval_20261028 L276 |
| PF-20 | デジタル制御（r15m13）の消費 | 20.80 mW、6.30 mA | r15m13、tt、RUN の 1 ms | realistic_eval_20261028 L992 |
| PF-21 | 工程 | GF180MCU（gf180mcuD、180 nm）、wafer.space Run 3 | — | feasibility L3 |
| PF-22 | スロット | Half Height（1x0.5、コア 3048 × 1647 µm） | — | tapeout_tracker L40 |
| PF-23 | ダイ | 3932 × 2531 µm | — | chip_lay.py L69 |
<!-- END GENERATED perf_sum -->

- ENOB（PF-05、PF-06）は、抽出したブロックをつないだ鎖（12 回目の AFE の静的な伝達、ADC のブロックの行動モデル、ビット一致の CIC）でのフルスケールの正弦波の試験による。13 回目の AFE の雑音は 12 回目より 0.2〜0.3 % 大きいだけであり（PA-30）、この見込みは変わらない。
- 雑音（PF-07、PF-08）は、片側 100 Ω の低インピーダンスの信号源でのチップ自身の値。電極の抵抗の雑音は含まない。

### 1.3 ブロック

**表 1-2 コアのブロック**

<!-- BEGIN GENERATED blocks -->
| インスタンス | サブ回路 | ブロック | ネットリスト | 本書の節 |
|---|---|---|---|---|
| XAFE | eeg_afe | AFE | `gf180/tapeout/afe/eeg_afe.spice` | 第 4 節 |
| XACLK | eeg_afe_clk | AFE のクロックドライバ | `gf180/tapeout/afe/eeg_afe_clk.spice` | 第 4.6 節 |
| XADC | eeg_adc | ADC | `gf180/tapeout/adc/eeg_adc.spice` | 第 6 節 |
| XADIG | eeg_adc_dig | ADC 側のデジタル部（eeg_adc_dig f3） | `gf180/tapeout/layout/gds/eeg_adc_dig.nl.v` | デジタル仕様 第 7 節 |
| XDIG | eeg_digital_top | デジタル制御（eeg_digital_top r15m13） | `gf180/tapeout/layout/gds/r15/eeg_digital_top.nl.v` | デジタル仕様 |
| XBIAS | eeg_bias | バイアス | `gf180/tapeout/bias/eeg_bias.spice` | 第 7 節 |
| XREF | eeg_ref | 基準電圧の経路 | `gf180/tapeout/adc/eeg_ref.spice` | 第 3.2 節 |
| XTM | eeg_testmux | 試験用マルチプレクサ | `gf180/tapeout/test/eeg_testmux.spice` | 第 8 節 |
<!-- END GENERATED blocks -->

## 2. パッド

### 2.1 パッドの一覧

- 表 2-1 は、チップのネットリスト（`eeg_chip.spice`。チップ全体の LVS の比べる相手）のパッドのセルと網を、パッドリングの形（`pad_geometry.json`）の位置の順に並べたもの。
- 順：西辺と東辺は上から下、北辺と南辺は西から東。順の番号は、使わないパッドを含めた辺の上の位置。座標はダイの座標で、接点（ボンドパッド）の中心。
- 双方向のセル（bi_24t）の「向きと設定」は、ネットリストのセルの端子（IE、OE、PU、PD、CS、SL）の接続から導いた。IE が DVDD で OE が DVSS なら入力、逆なら出力。PU／PD が DVDD なら引き上げ／引き下げ、CS が DVDD ならシュミット入力、SL が DVDD ならスルー制限。

**表 2-1 パッド（使うもの）**

<!-- BEGIN GENERATED pads -->
| 辺 | 順 | パッド | セル | 接点の中心（µm） | 網 | 向きと設定 | 働き |
|---|---|---|---|---|---|---|---|
| 西 | 1 | dvdd_pads[6] | dvdd | (58, 2041) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 西 | 2 | dvss_pads[6] | dvss | (58, 1900) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 西 | 3 | analog[0] | asig_5p0 | (58, 1759) | AVDD | アナログ（asig_5p0） | アナログの電源。AFE、ADC、バイアス、基準電圧の経路、試験用マルチプレクサ、AFE のクロックドライバ（専用の濾波を経る）。パッドは全て一つの網 |
| 西 | 4 | analog[1] | asig_5p0 | (58, 1618) | AVSS | アナログ（asig_5p0） | アナログのグラウンド。パッドは全て一つの網 |
| 西 | 5 | analog[2] | asig_5p0 | (58, 1477) | ELP | アナログ（asig_5p0） | 電極の入力の正側。隣り合う二つのパッドを並列にして配線の抵抗を下げる |
| 西 | 6 | analog[3] | asig_5p0 | (58, 1336) | ELP | アナログ（asig_5p0） | 電極の入力の正側。隣り合う二つのパッドを並列にして配線の抵抗を下げる |
| 西 | 7 | analog[4] | asig_5p0 | (58, 1195) | ELN | アナログ（asig_5p0） | 電極の入力の負側。ELP と同じく二つのパッドを並列 |
| 西 | 8 | analog[5] | asig_5p0 | (58, 1054) | ELN | アナログ（asig_5p0） | 電極の入力の負側。ELP と同じく二つのパッドを並列 |
| 西 | 9 | analog[6] | asig_5p0 | (58, 913) | AVSS | アナログ（asig_5p0） | アナログのグラウンド。パッドは全て一つの網 |
| 西 | 10 | analog[7] | asig_5p0 | (58, 772) | AVDD | アナログ（asig_5p0） | アナログの電源。AFE、ADC、バイアス、基準電圧の経路、試験用マルチプレクサ、AFE のクロックドライバ（専用の濾波を経る）。パッドは全て一つの網 |
| 西 | 11 | vdd_pads[0] | dvdd | (58, 631) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 西 | 12 | vss_pads[0] | dvss | (58, 490) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 北 | 1 | analog[8] | asig_5p0 | (482.5, 2473) | ATP | アナログ（asig_5p0） | 試験用マルチプレクサの出力（第 8 節） |
| 北 | 2 | analog[9] | asig_5p0 | (611.5, 2473) | VCM | アナログ（asig_5p0） | コモンモードの電圧。外付けの容量をつなぐ（第 3.3 節） |
| 北 | 3 | analog[10] | asig_5p0 | (740.5, 2473) | VREFP_PAD | アナログ（asig_5p0） | 外付けの基準電圧の正側（第 3.2 節） |
| 北 | 4 | analog[11] | asig_5p0 | (869.5, 2473) | VREFN_PAD | アナログ（asig_5p0） | 外付けの基準電圧の負側（第 3.2 節） |
| 北 | 5 | dvss_pads[5] | dvss | (998.5, 2473) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 北 | 6 | dvdd_pads[5] | dvdd | (1127.5, 2473) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 北 | 7 | analog[12] | asig_5p0 | (1256.5, 2473) | AVDD | アナログ（asig_5p0） | アナログの電源。AFE、ADC、バイアス、基準電圧の経路、試験用マルチプレクサ、AFE のクロックドライバ（専用の濾波を経る）。パッドは全て一つの網 |
| 北 | 8 | analog[13] | asig_5p0 | (1385.5, 2473) | AVSS | アナログ（asig_5p0） | アナログのグラウンド。パッドは全て一つの網 |
| 北 | 19 | dvss_pads[4] | dvss | (2804.5, 2473) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 北 | 20 | dvdd_pads[4] | dvdd | (2933.5, 2473) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 北 | 24 | bidir[8] | bi_24t | (3449.5, 2473) | RAW_CLK_PAD | 出力、スルー制限。コア側 RAW_CLK | 生コードの流れのクロック（評価用） |
| 東 | 1 | dvdd_pads[3] | dvdd | (3874, 2041) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 東 | 2 | dvss_pads[3] | dvss | (3874, 1900) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 東 | 3 | bidir[7] | bi_24t | (3874, 1759) | RAW_DATA_PAD | 出力、スルー制限。コア側 RAW_DATA | 生コードの流れのデータ（評価用、デジタル仕様 第 5.5 節） |
| 東 | 4 | bidir[6] | bi_24t | (3874, 1618) | DRDY_N_PAD | 出力、スルー制限。コア側 DRDY_N | データの準備の通知、Low で有効（デジタル仕様 第 3.3 節） |
| 東 | 5 | bidir[5] | bi_24t | (3874, 1477) | MISO_PAD | 出力（MISO_OE で駆動、0 で高インピーダンス）、スルー制限。コア側 MISO | SPI のデータ出力。CS_N が High の間は高インピーダンス |
| 東 | 6 | bidir[4] | bi_24t | (3874, 1336) | MOSI_PAD | 入力、引き下げ。コア側 MOSI | SPI のデータ入力 |
| 東 | 7 | bidir[3] | bi_24t | (3874, 1195) | CS_N_PAD | 入力、引き上げ。コア側 CS_N | SPI の選択、Low で有効 |
| 東 | 8 | bidir[2] | bi_24t | (3874, 1054) | SCLK_PAD | 入力、引き下げ。コア側 SCLK | SPI のクロック（デジタル仕様 第 3 節） |
| 東 | 9 | bidir[1] | bi_24t | (3874, 913) | RESET_N_PAD | 入力、引き上げ、シュミット入力。コア側 RESET_N | 全体のリセット、Low で有効（デジタル仕様 第 9 節） |
| 東 | 10 | bidir[0] | bi_24t | (3874, 772) | MCLK_PAD | 入力。コア側 MCLK | 主クロック（デジタル仕様 第 1.1 節） |
| 東 | 11 | dvdd_pads[2] | dvdd | (3874, 631) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 東 | 12 | dvss_pads[2] | dvss | (3874, 490) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 南 | 5 | dvss_pads[0] | dvss | (998.5, 58) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 南 | 6 | dvdd_pads[0] | dvdd | (1127.5, 58) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |
| 南 | 19 | dvss_pads[1] | dvss | (2804.5, 58) | DVSS | 電源セル（IO リングとコア） | デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS） |
| 南 | 20 | dvdd_pads[1] | dvdd | (2933.5, 58) | DVDD | 電源セル（IO リングとコア） | デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD） |

使わないパッド（asig_5p0、それぞれ自身の網 NC_* のまま）：北辺 13 個（analog[32〜44]）、南辺 20 個（clk_pad、rst_n_pad、analog[14〜31]）。

セルの数：asig_5p0 47 個、bi_24t 9 個、cor 4 個、dvdd 8 個、dvss 8 個（計 76 個）。
<!-- END GENERATED pads -->

### 2.2 アナログのパッド

- アナログのパッドは全て PDK の asig_5p0 である。電極（ELP、ELN）は、それぞれ隣り合う 2 個のパッドを並列にし、配線の抵抗を下げる。
- AVDD と AVSS は、それぞれ 3 個のパッドが一つの網である（西辺に二つずつ、北辺に一つずつ）。
- asig_5p0 の中身は保護のダイオードのみで、クランプはない（SP-11）。ダイオードは IO リングの DVDD と DVSS につながるため、アナログのパッドの電圧を DVDD より先に上げない（BD-02、BD-03）。
- 使わない asig_5p0 の 33 個は、それぞれ自身の網のまま残す（どこにもつながらない）。
- アナログ部の AVDD–AVSS の間の RC トリガのクランプは、配置の計画（10/22）にあるが置いていない（コアのネットリストにない。表 1-2、表 3-4）。

### 2.3 デジタルのパッド

- デジタルのパッドは PDK の bi_24t で、向きと引き上げ・引き下げなどの設定は表 2-1 のとおり端子の接続で固定する。
- 信号の働きと SPI の時間はデジタル仕様（第 1 節、第 3 節）に定める。MISO は MISO_OE で駆動し、CS_N が High の間は高インピーダンスである。
- IO リングの電源は DVDD と DVSS の一つの領域で、全てのパッドセル（アナログのパッドを含む）の DVDD／VDD と DVSS／VSS がこれにつながる。

## 3. 電源、基準電圧、VCM、クロック

### 3.1 電源とグラウンド

- 電源は AVDD（アナログ）と DVDD（デジタルと IO リング）の二系統。AVSS と DVSS は金属では分け、p 基板でつながる（SP-10）。
- DVDD は 3.3 V（PF-17）。AVDD は調整できるレギュレータで、ダイごとに合わせる（PF-18、BD-07、BD-08）。AVDD を下げると角によってフルスケールの HD3 が要求に届かない（PA-14）。
- AFE のクロックドライバは、AVDD／AVSS から直列の抵抗（SP-13）と専用の容量（SP-14）で分けた AVDD_CLK／AVSS_CLK で動く。チョッパの縁ごとの電荷（PA-29）をこの容量から出し、AFE の電源に乗せない。
- チップの中の配線による AVDD の降下と各ブロックの電流は表 3-1。

**表 3-1 電源、基準電圧、VCM**

<!-- BEGIN GENERATED supply -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| SP-01 | AVDD のパッドの電流 | 1 本あたり約 9.3 mA（上限 13.6 mA）、合計約 28 mA | — | tapeout_tracker L45 |
| SP-02 | チップの中の AVDD の降下 | 基板の 3.3 V で AFE は 3.196 V（AVDD 側で 44 mV、AVSS 側で 60 mV） | チップの配線、typical | realistic_eval_20261028 L394 |
| SP-03 | AFE の電流 | 21.77 mA（AFE の電源 3.198 V） | r13、typical、AFE_IBIAS 3 | realistic_eval_20261028 L93 |
| SP-04 | ADC の電流 | 4.72 mA | r12、ADC の AVDD 3.39 V | realistic_eval_20261028 L433 |
| SP-05 | ADC 側のデジタル部の電流（DVDD） | 1.25 mA | tt | digital_verification_20261024 L414 |
| SP-06 | ADC での基準電圧 | 488.0 mV | r12 の通し、9〜10 ms の平均 | input_output_20261112 L61 |
| SP-07 | 基準電圧のフィルタの損失 | 0.494 V（0.5 V に対して 1.2 % の一定の利得の差） | 設計 | eeg_ref.spice L11 |
| SP-08 | 基準電圧の負荷 | 符号によらない一定の電流 | 設計 | eeg_ref.spice L5 |
| SP-09 | VCM | 1.651 V。外付け 10 nF で 1 mV 以内に 4.55 ms | r12 | realistic_eval_20261028 L291 |
| SP-10 | 基板（p 基板） | AVSS、AVSS_CLK、DVSS は一つの p 基板でつながる（金属は別） | — | make_core_netlist.py L31 |
| SP-11 | アナログのパッドの保護 | HBM 用のダイオード 2 個のみ（クランプはない） | PDK の asig_5p0 | floorplan_20261022 L259 |
| SP-12 | AVDD の上限の目安 | AVDD 3.6 V でクロックの TG のゲートとバルクの間が 3.666 V（DC の目安 3.63 V） | — | chip_assembly_20261023 L535 |
| SP-13 | AFE のクロックドライバの電源の直列抵抗 | 片側 100 Ω（ppolyf_u_1k 2 × 20 µm） | 設計 | make_core_netlist.py L9 |
| SP-14 | AFE のクロックドライバの電源の容量 | 約 105 pF（cap_nmos_03v3 28.6 × 92 µm を 10 個） | 設計 | make_core_netlist.py L10 |
| SP-15 | デカップリングの 1 個 | 約 5.3 pF | cap_nmos_03v3 28.6 × 44 µm | make_core_netlist.py L45 |
| SP-16 | AVDD–AVSS のデカップリング | 約 400 pF | — | make_core_netlist.py L46 |
| SP-17 | DVDD–DVSS のデカップリング | 約 250 pF | — | make_core_netlist.py L48 |
<!-- END GENERATED supply -->

### 3.2 基準電圧の経路

- 外付けの低雑音の基準電圧（BD-04〜BD-06）を VREFP_PAD と VREFN_PAD で受け、直列の抵抗 R_f と、VREFP–VREFN の間の容量 C_d、各基準から AVSS への容量 C_g で濾波する（eeg_ref）。
- 濾波した VREFP と VREFN は、DAC1、量子化器のラダー、バイアスの VCM の分圧、試験用マルチプレクサへ配る。負荷の電流は符号によらない（SP-08）。
- R_f による一定の利得の差（SP-07）と、チップの配線による降下で、ADC での基準電圧は外の値より小さい（SP-06）。この利得の差は一定であり、分解能には効かない（校正は HS-20）。

**表 3-2 eeg_ref の端子**

<!-- BEGIN GENERATED ports_ref -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| VREFP_PAD | 入力 | VREFP_PAD | パッド | 外付けの基準電圧の正側（パッド）。直列の抵抗を経て VREFP へ |
| VREFN_PAD | 入力 | VREFN_PAD | パッド | 外付けの基準電圧の負側（パッド）。直列の抵抗を経て VREFN へ |
| VREFP | 出力 | VREFP | ADC、バイアス、試験用マルチプレクサ | 濾波した VREFP。DAC1、量子化器のラダー、バイアスの VCM の分圧、試験用マルチプレクサへ |
| VREFN | 出力 | VREFN | ADC、バイアス、試験用マルチプレクサ | 濾波した VREFN。行き先は VREFP と同じ |
| VSS | 電源 | AVSS | ADC、AFE、デカップリング・抵抗、バイアス、試験用マルチプレクサ、パッド | AVSS。対地の容量と抵抗の基板 |
<!-- END GENERATED ports_ref -->

**表 3-3 eeg_ref の素子**

<!-- BEGIN GENERATED dev_ref -->
| 素子 | インスタンス（サブ回路） | 型 | 大きさ | ブロック全体の個数 | 目安 | 注 |
|---|---|---|---|---|---|---|
| 直列の抵抗 R_f | XRFP、XRFN（eeg_ref） | ppolyf_u | L 2 µm、W 7 µm | 2 | 0.2857 □（1 個） | パッドと VREFP、VREFN の間 |
| VREFP–VREFN の容量 C_d | XCD1、XCD2、XCD3（eeg_ref） | cap_mim_2f0ff | 44 × 190 µm | 3 | 50.2 pF（並列 3 個の和） |  |
| 対地の容量 C_g | XCGP1〜XCGN4（8 個）（eeg_ref） | cap_nmos_03v3 | 28.6 × 44 µm | 8 |  | 各基準から AVSS へ |
<!-- END GENERATED dev_ref -->

### 3.3 VCM

- VCM は、バイアスの中で VREFP と VREFN の中点をポリ抵抗で分けて作る（BI-12）。VCM のパッドに外付けの容量をつなぐ（BD-15、BD-16）。
- VCM は AFE の CMFB の基準、ADC の基準、試験用マルチプレクサの節点に使う。値と整定の時間は SP-09。

### 3.4 クロック

- 主クロック MCLK から、ADC の 1.024 MHz、AFE のチョッパ（128 kHz、64 kHz も選べる）、OTA1 のチョッパ、CIC の出力（1 kSPS）を作る（PF-14〜PF-16）。
- フレーム（MCLK 32 周期）の中の事象（比較器のストローブ、TH の取り込み、DAC2 と DAC1 の更新、CHOP1 の縁、tick）と、チョッパとブランキングの時刻は、デジタル仕様 第 4 節に定める。DAC の更新の遅れは PD-09、PD-10。

### 3.5 デカップリング

- コアのデカップリングは、AVDD–AVSS に 75 個、DVDD–DVSS に 48 個の MOS 容量（表 3-4）。AVDD–AVSS は ADC と AFE の間の電源の幹の下、DVDD–DVSS はデジタル制御のマクロの上に置く。
- AFE のクロックドライバの専用の容量（SP-14）は、オフセット DAC（N 側）の MIM の下に置く。
- 容量の値の目安は SP-15〜SP-17。MOS 容量の値は電圧で変わるため、表 3-4 は大きさと個数のみを示す。

**表 3-4 コアのデカップリング（コアのネットリストから）**

<!-- BEGIN GENERATED decap -->
| インスタンス | 素子 | 端子の網 | 1 個の大きさ（L × W） | 個数 | 面積の和 |
|---|---|---|---|---|---|
| XDCK0〜XDCK9 | cap_nmos_03v3 | AVDD_CLK － AVSS_CLK | 28.6 × 92 µm | 10 | 26,312 µm² |
| XDCA0〜XDCA74 | cap_nmos_03v3 | AVDD － AVSS | 28.6 × 44 µm | 75 | 94,380 µm² |
| XDCD0〜XDCD47 | cap_nmos_03v3 | DVDD － DVSS | 28.6 × 44 µm | 48 | 60,403 µm² |
<!-- END GENERATED decap -->

## 4. AFE

### 4.1 構成

- チョッパで変調した容量結合の計装増幅器（CCIA）。入力チョッパが Cin の前にあるため、電極の DC オフセットも変調されて増幅される。これはオフセット DAC で打ち消す（第 5 節）。
- 信号の経路：
  - 入力チョッパ：相 A で ELP を WP へ、ELN を WN へ、相 B で入れ替えてつなぐ TG（表 4-2）。
  - Cin：WP–INP、WN–INN。INP と INN が増幅器の加算点である。
  - 増幅器：NMOS と PMOS の相補の入力対（ゲートが INP／INN）と、調整型のカスコード（ブースタ 4 個）。出力は OPI／ONI。NMOS のテールは VBN、PMOS のテールのゲート VBP は CMFB（基準 VCM、テール VBCM）が作る。
  - 出力チョッパ：相 A で OPI を OUTP へ、相 B で OUTN へつなぐ TG。出力チョッパの縁の前後は両相を開き（ブランキング）、保持の容量で OUTP／OUTN を保つ。
- 帰還：Cf（INP–ONI、INN–OPI）。正帰還の Cpf（OPI→WP、ONI→WN）が入力の容量を補償し、入力インピーダンスを上げる。Cpf は固定の分と 4 bit のトリム（CPF_TRIM、PA-25）。
- 入力の DC 経路：加算点から反対の出力へのスイッチト・キャパシタ（PA-23）。相の入れ替わる 2 本ずつを出力チョッパの相で駆動し、入力チョッパの縁ではスイッチを開かない。
- リセット：RST（AFE_RST）の間、INP–ONI、INN–OPI をつなぐ。
- 13 回目の変更：加算点 INP と INN の配線をコア全体で交互に通し、AVDD などへの容量の差を縮めた（PSRR の直し。PC-14〜PC-21、RV-13）。回路（ネットリスト）は変えていない。

### 4.2 端子

**表 4-1 eeg_afe の端子**

<!-- BEGIN GENERATED ports_afe -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| ELP | 入力 | ELP | パッド | 電極の入力の正側。入力チョッパ（TG）を経て Cin へ |
| ELN | 入力 | ELN | パッド | 電極の入力の負側 |
| OUTP | 出力 | OUTP | ADC、試験用マルチプレクサ | 出力チョッパと保持の容量のあとの出力の正側。ADC の入力と試験用マルチプレクサへ |
| OUTN | 出力 | OUTN | ADC、試験用マルチプレクサ | 出力の負側 |
| VCM | 入力 | VCM | ADC、バイアス、試験用マルチプレクサ、パッド | コモンモードの基準。CMFB の基準、使わないオフセット DAC の群と Cpf のトリムの切り離した容量の置き場 |
| VBN | 入力 | VBN | バイアス、試験用マルチプレクサ | NMOS のテールのゲート |
| VBCM | 入力 | VBCM | バイアス、試験用マルチプレクサ | CMFB のテールのゲート |
| BLP | 入力 | BLP | バイアス | NMOS カスコードのブースタの基準（電流は BTRIM_N） |
| BLN | 入力 | BLN | バイアス | PMOS カスコードのブースタの基準（電流は BTRIM_P） |
| RST | 入力 | RSTA | AFE のクロックドライバ | リセット。High の間 INP と ONI、INN と OPI をつなぐ |
| CIA | 入力 | CIA | AFE のクロックドライバ | 入力チョッパの相 A（NMOS のゲート） |
| NCIA | 入力 | NCIA | AFE のクロックドライバ | 入力チョッパの相 A の反転（PMOS のゲート） |
| CIB | 入力 | CIB | AFE のクロックドライバ | 入力チョッパの相 B |
| NCIB | 入力 | NCIB | AFE のクロックドライバ | 入力チョッパの相 B の反転 |
| CDA | 入力 | CDA | AFE のクロックドライバ | 出力チョッパの相 A。DC 経路のスイッチも駆動する |
| NCDA | 入力 | NCDA | AFE のクロックドライバ | 出力チョッパの相 A の反転 |
| CDB | 入力 | CDB | AFE のクロックドライバ | 出力チョッパの相 B。DC 経路のスイッチも駆動する |
| NCDB | 入力 | NCDB | AFE のクロックドライバ | 出力チョッパの相 B の反転 |
| OFPH | 入力 | OFPH | AFE のクロックドライバ | オフセット DAC の相 |
| OFS | 入力 | OFS | デジタル制御（eeg_digital_top r15m13） | オフセット DAC の符号（OFF_CTRL.SIGN） |
| OFM0〜OFM9（10 本） | 入力 | OFM0〜OFM9 | デジタル制御（eeg_digital_top r15m13） | オフセット DAC の大きさ M（OFF_M_H と OFF_M_L） |
| OFEN0〜OFEN3（4 本） | 入力 | OFEN0〜OFEN3 | デジタル制御（eeg_digital_top r15m13） | オフセット DAC の群の有効（OFF_CTRL.RANGE の温度計の符号） |
| CPF0〜CPF3（4 本） | 入力 | CPF0〜CPF3 | デジタル制御（eeg_digital_top r15m13） | 補償容量 Cpf のトリム（CPF_TRIM） |
| VDD | 電源 | AVDD | ADC、デカップリング・抵抗、バイアス、試験用マルチプレクサ、パッド | AVDD |
| VSS | 電源 | AVSS | ADC、デカップリング・抵抗、バイアス、基準電圧の経路、試験用マルチプレクサ、パッド | AVSS |
<!-- END GENERATED ports_afe -->

### 4.3 主な素子

- 表 4-2 はネットリストの素子の型、大きさ、ブロック全体の個数（m を含む）。MIM の容量の目安は、AFE のネットリストを作る台本（`make_afe_netlist.py`）の MIM の模型（面積と周の項）による。オフセット DAC の容量は P 側を示す（N 側も同じ）。

**表 4-2 eeg_afe の主な素子**

<!-- BEGIN GENERATED dev_afe -->
| 素子 | インスタンス（サブ回路） | 型 | 大きさ | ブロック全体の個数 | 目安 | 注 |
|---|---|---|---|---|---|---|
| 入力の容量 Cin | XC0〜XC31（32 個）（eeg_cin） | cap_mim_2f0ff | 99.7 × 99.7 µm | 64 | 636 pF（並列 32 個の和） | 片側に一つ（XCINP、XCINN） |
| 帰還の容量 Cf | XCFBP、XCFBN（eeg_afe） | cap_mim_2f0ff | 31.46 × 31.46 µm | 2 | 2 pF（1 個） | INP–ONI、INN–OPI |
| 補償容量 Cpf の固定の分 | XCPFP、XCPFN（eeg_afe） | cap_mim_2f0ff | 30.92 × 30.92 µm | 2 | 1.93 pF（1 個） | WP–OPI、WN–ONI |
| Cpf のトリムの容量、ビット 0 | XCTP0A〜XCTN0B（4 個）（eeg_afe_cpftrim） | cap_mim_2f0ff | 5 × 5 µm | 4 | 54.5 fF（1 個） | 最小の容量 2 個の直列（片側） |
| Cpf のトリムの容量、ビット 1〜3 | XCTP1、XCTN1（eeg_afe_cpftrim） | cap_mim_2f0ff | 5 × 5 µm | 2 | 54.5 fF（1 個） | 2 進の重み |
| Cpf のトリムの容量、ビット 1〜3 | XCTP2、XCTN2（eeg_afe_cpftrim） | cap_mim_2f0ff | 7.17 × 7.17 µm | 2 | 109 fF（1 個） | 2 進の重み |
| Cpf のトリムの容量、ビット 1〜3 | XCTP3、XCTN3（eeg_afe_cpftrim） | cap_mim_2f0ff | 10.23 × 10.23 µm | 2 | 218 fF（1 個） | 2 進の重み |
| 入力チョッパの TG | XN（eeg_afe_input_tg） | nfet_03v3 | W 20 µm、L 0.28 µm | 1024 |  | TG 4 個（XIP_A、XIN_A、XIP_B、XIN_B） |
| 入力チョッパの TG | XP（eeg_afe_input_tg） | pfet_03v3 | W 40 µm、L 0.28 µm | 1024 |  | TG 4 個（XIP_A、XIN_A、XIP_B、XIN_B） |
| 入力対 | XN_P、XN_N（eeg_afe_core） | nfet_03v3 | W 10 µm、L 1.5 µm | 4096 |  | NMOS と PMOS の相補の対 |
| 入力対 | XP_P、XP_N（eeg_afe_core） | pfet_03v3 | W 10 µm、L 0.28 µm | 8192 |  | NMOS と PMOS の相補の対 |
| テール | XNT（eeg_afe_core） | nfet_03v3 | W 10 µm、L 1 µm | 768 |  |  |
| テール | XPT（eeg_afe_core） | pfet_03v3 | W 10 µm、L 2 µm | 2048 |  |  |
| カスコード | XNC_P、XNC_N（eeg_afe_core） | nfet_03v3 | W 10 µm、L 1 µm | 1024 |  |  |
| カスコード | XPC_P、XPC_N（eeg_afe_core） | pfet_03v3 | W 10 µm、L 1 µm | 2048 |  |  |
| カスコードのブースタ | XGNCPB、XGNCNB（eeg_afe_core） | nfet_03v3 | W 20 µm、L 4 µm | 32 |  | B は増幅、L は負荷 |
| カスコードのブースタ | XGNCPL、XGNCNL（eeg_afe_core） | pfet_03v3 | W 20 µm、L 8 µm | 64 |  | B は増幅、L は負荷 |
| カスコードのブースタ | XGPCPB、XGPCNB（eeg_afe_core） | pfet_03v3 | W 20 µm、L 2 µm | 128 |  | B は増幅、L は負荷 |
| カスコードのブースタ | XGPCPL、XGPCNL（eeg_afe_core） | nfet_03v3 | W 20 µm、L 8 µm | 40 |  | B は増幅、L は負荷 |
| CMFB の補償の容量 | XCCP、XCCN（eeg_afe_amp） | cap_mim_2f0ff | 70.65 × 70.65 µm | 2 | 10 pF（1 個） |  |
| 出力チョッパの TG | XN（eeg_afe_output_tg） | nfet_03v3 | W 20 µm、L 0.28 µm | 32 |  | TG 4 個 |
| 出力チョッパの TG | XP（eeg_afe_output_tg） | pfet_03v3 | W 40 µm、L 0.28 µm | 32 |  | TG 4 個 |
| リセットのスイッチ | XRSTP、XRSTN（eeg_afe） | nfet_03v3 | W 1 µm、L 1 µm | 2 |  |  |
| DC 経路の容量 | XCSCP〜XCSCN2（4 個）（eeg_afe） | cap_mim_2f0ff | 5 × 5 µm | 4 | 54.5 fF（1 個） | スイッチト・キャパシタ（相の入れ替わる 2 本ずつ） |
| DC 経路のスイッチ | XSCP1〜XSCN4（8 個）（eeg_afe） | nfet_03v3 | W 0.5 µm、L 0.28 µm | 8 |  |  |
| 保持の容量 | XCHOLDP_0〜XCHOLDN_1（4 個）（eeg_afe） | cap_mim_2f0ff | 86.58 × 86.58 µm | 4 | 15 pF（1 個） | ブランキングの間 OUTP、OUTN を保つ |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP0（eeg_afe_offdac_p） | cap_mim_2f0ff | 5.26 × 5.26 µm | 1 | 60.1 fF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP1（eeg_afe_offdac_p） | cap_mim_2f0ff | 7.53 × 7.53 µm | 1 | 120 fF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP2（eeg_afe_offdac_p） | cap_mim_2f0ff | 10.75 × 10.75 µm | 1 | 240 fF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP3（eeg_afe_offdac_p） | cap_mim_2f0ff | 15.29 × 15.29 µm | 1 | 480 fF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP4（eeg_afe_offdac_p） | cap_mim_2f0ff | 21.73 × 21.73 µm | 1 | 960 fF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP5（eeg_afe_offdac_p） | cap_mim_2f0ff | 30.82 × 30.82 µm | 1 | 1.92 pF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP6（eeg_afe_offdac_p） | cap_mim_2f0ff | 43.69 × 43.69 µm | 1 | 3.84 pF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP7（eeg_afe_offdac_p） | cap_mim_2f0ff | 61.88 × 61.88 µm | 1 | 7.68 pF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ） | XCOFP8（eeg_afe_offdac_p） | cap_mim_2f0ff | 87.62 × 87.62 µm | 1 | 15.4 pF（1 個） | 2 進の重み |
| オフセット DAC の容量、ビット 9（P 側、N 側も同じ） | XCOFP9_0、XCOFP9_1（eeg_afe_offdac_p） | cap_mim_2f0ff | 87.62 × 87.62 µm | 2 | 30.7 pF（並列 2 個の和） | 2 個の並列 |
<!-- END GENERATED dev_afe -->

### 4.4 制御と調整

- AFE を変える設定は全てデジタル制御のレジスタから出る（番地と既定値はデジタル仕様 第 2 節）。
  - CPF_TRIM：Cpf のトリム（PA-25）。ホストは打ち消し不足の側に合わせる（HS-17）。
  - AFE_IBIAS：テールの電流の単位の数（BI-02〜BI-04）。通常の動作は 3（リセット値）。
  - BOOST_TRIM（BTRIM_P、BTRIM_N）：カスコードのブースタの電流（BI-05〜BI-07）。AVDD と一緒にダイごとに決める（HS-06〜HS-09）。
  - CHOP_FAST：AFE のチョッパの速さ（128 kHz、64 kHz）。BLANK_LEN：ブランキングの長さ（オフセット DAC を使う間は自動で 15。HS-02、PA-26）。
  - オフセット DAC の符号、大きさ、範囲（第 5 節）。AFE_RST はシーケンサのみが駆動する（HS-04）。

### 4.5 性能

**表 4-3 AFE の性能**

<!-- BEGIN GENERATED perf_afe -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| PA-01 | 利得の設計 | Cin/Cf = 318（Cin 636 pF、Cf 2 pF） | 設計 | tapeout_tracker L39 |
| PA-02 | オフセット DAC を使うとき（BLANK 15）の利得 | 287.02 | r12 | input_output_20261112 L69 |
| PA-03 | 雑音の内訳 | 熱雑音 4.629、1/f 2.653 nVrms | r13、typical | realistic_eval_20261028 L92 |
| PA-04 | 雑音、typical 4/2、AVDD 3.40 V | 5.342 nVrms | r13 | realistic_eval_20261028 L99 |
| PA-05 | 雑音、typical 4/2、AVDD 3.45 V | 5.362 nVrms | r13 | realistic_eval_20261028 L101 |
| PA-06 | 雑音、ss 2/2、AVDD 3.45 V | 5.674 nVrms | r13 | realistic_eval_20261028 L102 |
| PA-07 | 雑音、ff 8/2、AVDD 3.40 V | 5.126 nVrms | r13 | realistic_eval_20261028 L103 |
| PA-08 | 雑音、sf 8/2、AVDD 3.43 V | 5.417 nVrms | r13 | realistic_eval_20261028 L104 |
| PA-09 | 雑音、fs 2/2、AVDD 3.43 V | 5.386 nVrms | r13 | realistic_eval_20261028 L105 |
| PA-10 | フルスケールの HD3 の要求 | −111 dBc（帯域内） | — | realistic_eval_20261028 L380 |
| PA-11 | フルスケールの HD3（2 kHz）、AVDD 3.40 V、各角の推奨のトリム | typical −116.8、ss −111.2、ff −114.9、sf −115.3、fs −117.8 dBc | r12 のチップの配線 | realistic_eval_20261028 L412 |
| PA-12 | 同、typical 4/2 | −117.0 dBc | r12、AVDD 3.40 V | realistic_eval_20261028 L468 |
| PA-13 | AVDD の窓（HD3 と入力対の余裕） | 約 3.394〜3.460 V | r12、typical を 4/2 にした場合、2 kHz、27 °C | realistic_eval_20261028 L472 |
| PA-14 | AVDD −5 % | −5 %（3.135 V）では typical、ss、sf、fs はどのトリムでも要求に届かない | r12 | realistic_eval_20261028 L404 |
| PA-15 | 出力のオフセット | −0.100 ± 0.006 mV（AFE の出力） | r12、モンテカルロ | realistic_eval_20261028 L279 |
| PA-16 | 解除から 1 mV／0.1 mV まで | 10 µs／10 µs（モンテカルロの最大） | r12 | realistic_eval_20261028 L278 |
| PA-17 | 角での利得 | typical の −2.2〜+0.9 % | r12 | realistic_eval_20261028 L378 |
| PA-18 | 同相の入力アドミタンス（脚あたり、1 kHz） | ELP 14.71 nS ＋ 137.61 pF、ELN 22.71 nS ＋ 137.56 pF | r13、釣り合い。ngspice の gmin の分（脚あたり約 6.1 nS）を含む | realistic_eval_20261028 L1149 |
| PA-19 | AFE_RST の間の脚の容量 | 795.0 pF（156.2 nS） | r13、釣り合い | realistic_eval_20261028 L1152 |
| PA-20 | 差動の入力抵抗（増幅される信号に対して） | DC で 3.56 MΩ | r12 | input_output_20261112 L125 |
| PA-21 | 信号がないときの電極の DC 電流 | −1.707／+1.723 nA | r12 の AFE の抽出 | chip_assembly_20261023 L752 |
| PA-22 | 閉ループの帯域とスルーレート | 帯域 5 MHz、スルーレート約 500 V/µs | 回路図 | afe_noise_20261022 L119 |
| PA-23 | 入力の DC 経路（スイッチト・キャパシタ） | 片側約 72 MΩ（128 kHz） | 設計 | eeg_afe.spice L392 |
| PA-24 | リセットの記憶の減衰の時定数 | 143 µs（設計）、138 µs（抽出） | — | electrode_dc_20261022 L362 |
| PA-25 | Cpf とトリム | 1.932 pF ＋ 符号 × 27.26 fF（リセット値 8 で 2.150 pF） | 設計 | make_afe_netlist.py L43 |
| PA-26 | ブランキングによる雑音の折り返し | 7 MCLK で約 1 %、15 MCLK で約 3.5 % | 128 kHz | digital_final_spec_r15_20261130 L826 |
| PA-27 | 入力チョッパの不感時間（抽出した線。ドライバの電源の容量は計画の値の模型） | 4.93 ns | typical、r14 と同じ駆動（r15） | digital_verification_20261024 L474 |
| PA-28 | 入力チョッパの TG のゲートの負荷 | NMOS 側 16.6 pF、PMOS 側の相補線 33 pF | — | test_decap_20261022 L92 |
| PA-29 | クロックドライバの 1 回の縁の電荷 | 80〜90 pC | 設計 | eeg_afe_clk.spice L19 |
| PA-30 | 13 回目と 12 回目の雑音の差 | 0.2〜0.3 % 大きいだけ（ENOB と AVDD の決め方の見込みは変わらない） | r13、各角の動作点 | realistic_eval_20261028 L107 |
<!-- END GENERATED perf_afe -->

- 雑音は 13 回目（今のチップ）の抽出による。フルスケールの HD3 と AVDD の窓は 12 回目のチップの配線での値で、13 回目の AFE では回していない（13 回目の 2 kHz のランは利得のみを報告。第 13 節）。
- HD3 は AVDD とブースタのトリムに強く依存する。推奨のトリムで、AVDD 3.40 V の全ての角が要求を満たす（PA-11）。窓の幅は狭く（LM-08）、27 °C でのみ確かめた（LM-09）。

### 4.6 AFE のクロックドライバ

- 入力チョッパの重ならない相（CIA／NCIA／CIB／NCIB）を CHOP から作る。相の切り替えの後に両相が Low の不感時間を置く（PA-27）。TG のゲートの負荷は PA-28。
- 出力チョッパの相（CDA／NCDA／CDB／NCDB）を CHOP_OUT から作り、CHOP_BLANK の間は両相を Low にする。CHOP_EN が Low の間は、両チョッパを相 A に留める（試験の設定）。
- オフセット DAC の相 OFPH を、CIA の立ち上がりでセット、CIB の立ち上がりでリセットする SR ラッチで作る。RST は AFE_RST を緩衝したもの。
- 電源は AVDD_CLK／AVSS_CLK（第 3.1 節）。不感時間（PA-27）は、デジタルの検証の記録の台（抽出した線。ドライバの電源の容量は計画の値の模型）による。チップの実際の容量（SP-14）での値は第 13 節。

**表 4-4 eeg_afe_clk の端子**

<!-- BEGIN GENERATED ports_aclk -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| CHOP | 入力 | CHOP | デジタル制御（eeg_digital_top r15m13） | 入力チョッパの相（High で相 A） |
| CHOP_OUT | 入力 | CHOP_OUT | デジタル制御（eeg_digital_top r15m13） | 出力チョッパの相 |
| CHOP_BLANK | 入力 | CHOP_BLANK | デジタル制御（eeg_digital_top r15m13） | 出力チョッパのブランキング（High の間は出力チョッパの両相を開く） |
| CHOP_EN | 入力 | CHOP_EN | デジタル制御（eeg_digital_top r15m13） | チョッパの有効（Low の間は両チョッパを相 A に留める） |
| AFE_RST | 入力 | AFE_RST | ADC、デジタル制御（eeg_digital_top r15m13） | AFE のリセット（High で INP／INN のリセットスイッチを閉じる） |
| CIA | 出力 | CIA | AFE | 入力チョッパの相 A（NMOS のゲート）。CIB と重ならない |
| NCIA | 出力 | NCIA | AFE | 入力チョッパの相 A の反転（PMOS のゲート） |
| CIB | 出力 | CIB | AFE | 入力チョッパの相 B（NMOS のゲート） |
| NCIB | 出力 | NCIB | AFE | 入力チョッパの相 B の反転（PMOS のゲート） |
| CDA | 出力 | CDA | AFE | 出力チョッパの相 A（ブランキングの間は Low） |
| NCDA | 出力 | NCDA | AFE | 出力チョッパの相 A の反転 |
| CDB | 出力 | CDB | AFE | 出力チョッパの相 B（ブランキングの間は Low） |
| NCDB | 出力 | NCDB | AFE | 出力チョッパの相 B の反転 |
| OFPH | 出力 | OFPH | AFE | オフセット DAC の相。CIA の立ち上がりでセット、CIB の立ち上がりでリセット（SR ラッチ） |
| RST | 出力 | RSTA | AFE | AFE_RST を緩衝した、INP／INN のリセットスイッチの駆動 |
| VDD | 電源 | AVDD_CLK | デカップリング・抵抗 | AVDD_CLK：AVDD のパッドから直列の抵抗と専用の容量で分けたクロックドライバの電源 |
| VSS | 電源 | AVSS_CLK | デカップリング・抵抗 | AVSS_CLK：同じく分けたグラウンド。ドライバの基板の接続もこちら |
<!-- END GENERATED ports_aclk -->

## 5. 電極の DC オフセットの打ち消し

### 5.1 構成と範囲

- 片側に 2 進重みの容量の DAC を持ち、加算点 INP／INN に電荷を注いで電極の DC オフセットを打ち消す（OD-01〜OD-03）。符号 S（OFS）、大きさ M（OFM）、範囲（使う群、OFEN）を選ぶ。
- 容量の群ごとに範囲の TG と駆動の抵抗を持ち、相 OFPH で駆動する。使わない群は板を Low に、上の板を VCM に置く。
- 範囲ごとの M の上限と OFEN の符号は、デジタル仕様 第 2.4 節の表に定める。範囲を超える M はチップが拒む（HS-03）。

### 5.2 性能と電極への影響

**表 5-1 オフセット DAC**

<!-- BEGIN GENERATED offdac -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| OD-01 | 構成 | 片側に 10 bit の 2 進重みの容量（単位 60 fF、合計 61.4 pF）。符号と大きさ | 設計 | electrode_dc_20261022 L24 |
| OD-02 | 範囲と 1 単位 | 4 段（±39／±79／±159／±318 mV）と「切」。1 単位は公称 0.311 mV | 設計 | electrode_dc_20261022 L26 |
| OD-03 | 打ち消す量 | (1 − 2 S) × M × 0.311 mV（ELP − ELN） | 設計 | electrode_dc_20261022 L66 |
| OD-04 | 実際の 1 段（増幅器の入力） | 0.30153 mV | r9 のチップの動作点（AFE の電源 3.1963 V） | realistic_eval_20261028 L296 |
| OD-05 | 1 段のばらつきと単調性 | 範囲 1 で 222〜307 µV、範囲 2 で 122〜332 µV、範囲 3、4 で 100〜332 µV。どの範囲でも単調 | r9 の抽出 | realistic_eval_20261028 L315 |
| OD-06 | 残差の最大 | 範囲 1 で 153.4 µV（ADC の入力で ±44.1 mV）、範囲 2 以上で 166.2 µV（±47.7 mV） | r9 の抽出 | realistic_eval_20261028 L316 |
| OD-07 | 解除から 0.1 mV まで | 300 mV で 0.34 ms、30 mV で 0.040 ms | r12 | realistic_eval_20261028 L319 |
| OD-08 | MIM のずれ 4 倍での運転中の窓の余裕 | 6.9 %（窓は電極換算 180.6 µV） | 20,000 ダイ | realistic_eval_20261028 L1028 |
| OD-09 | 打ち消したオフセットにかかる抵抗と電流 | 5.36 kΩ、54.0 µA（300 mV、M 997） | r12、片側 100 Ω、解除のあと | realistic_eval_20261028 L1187 |
| OD-10 | DAC の 1 段あたりの電流 | 56 nA | r12 | realistic_eval_20261028 L1195 |
| OD-11 | 電極に抵抗 R_e があるときの 1 段 | 0.301 mV ×（1 ＋ R_e ／ R_sc） | — | electrode_dc_20261022 L17 |
| OD-12 | 同、51 kΩ ∥ 47 nF の電極 | 3.0 mV（R_sc 5.67 kΩ） | r12 | realistic_eval_20261028 L1239 |
| OD-13 | 打ち消せる電極の抵抗の上限 | 約 55 kΩ | r12 | realistic_eval_20261028 L1242 |
| OD-14 | 受動の電極で打ち消しを使える目安 | 電極の DC の抵抗が約 20 kΩ まで（1 段 1.36 mV 以下） | r12 | realistic_eval_20261028 L1269 |
| OD-15 | 電極の抵抗の変化への感度 | 5.31 µV/Ω（約 0.3 kΩ の変化で ADC の範囲を出る） | r12、51 kΩ ∥ 47 nF、300 mV | realistic_eval_20261028 L1266 |
| OD-16 | 大きなオフセットでの分解能 | 300 mV で HD2 −91 dBc、AFE の雑音 7.6 nVrms、ENOB 15 bit 前後 | 回路図 | electrode_dc_20261022 L37 |
| OD-17 | ±30 mV までの分解能 | 16.4 bit（AVDD の帯域内の雑音 0.1 µVrms 以下） | 回路図 | electrode_dc_20261022 L32 |
<!-- END GENERATED offdac -->

- 打ち消したオフセットは、電極から見ると約 5.4 kΩ の抵抗にかかり、オフセットに比例する DC 電流が電極に流れる（OD-09、OD-10）。電極に抵抗があると、M の 1 段が大きくなり（OD-11、OD-12）、打ち消せる電極の抵抗に上限がある（OD-13）。これは今回の rev の限界として記録した（LM-01〜LM-06）。

### 5.3 運用

- 探索と追従の手順はデジタル仕様 第 10 節（手順 7）に定める。アナログ側の条件は第 11 節の HS-11〜HS-16。

## 6. ADC

### 6.1 構成

- 連続時間の 2 次、5 bit の ΣΔ 変調器（PD-01）。
  - 第 1 段：入力抵抗 RIN（PD-02）、チョッパ付きの OTA1、積分の容量 C1（PD-03）。帰還は抵抗の DAC1（31 素子。抵抗は基準電圧につないだまま、NMOS で仮想接地側を振り分ける。共通ブレーク駆動）。
  - 第 2 段：R21（PD-04）、OTA2、C2（PD-05）。帰還は電流の DAC2（31 単位）。段 2 は R と C の積を保ったまま 10 倍にスケールした。
  - 量子化器：比較器 31 個（PMOS の前置増幅器と StrongARM）、VREFP から VREFN までの抵抗のラダー（PD-06）。しきい値は基準電圧に比例し、量子化器の利得は基準電圧によらない。
  - ループの遅れ：DAC2 は比較器のストローブから MCLK 3 周期後、DAC1 はその 1 MCLK 後の DAC_CLK で更新する（PD-09、PD-10）。
- RST（AFE_RST）の間、C1 と C2 を短絡し、積分器を 0 から始める。ADC_ZERO は入力 INP と INN を短絡する試験の設定（AFE の出力チョッパは開いたまま）。
- 版の変更：7 回目に C1 と C2 を 1.25 倍、10 回目に量子化器のラッチのグラウンドを AVSS に、11 回目に RIN、DAC1、R21 を ppolyf_u に、12 回目に SEL1 と DAC_CLK を幹の下で遮蔽した（付録 A）。

### 6.2 端子

**表 6-1 eeg_adc の端子**

<!-- BEGIN GENERATED ports_adc -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| INP | 入力 | OUTP | AFE、試験用マルチプレクサ | ADC の入力の正側（AFE の OUTP） |
| INN | 入力 | OUTN | AFE、試験用マルチプレクサ | ADC の入力の負側（AFE の OUTN） |
| CHOP1 | 入力 | CHOP1 | デジタル制御（eeg_digital_top r15m13） | OTA1 のチョッパの相（ADC の中のドライバ eeg_adc_clk を経る） |
| DAC_CLK | 入力 | DAC_CLK | デジタル制御（eeg_digital_top r15m13） | DAC1 の素子のラッチのクロック。立ち上がりで SEL1 を取る（共通ブレーク駆動） |
| CMP_STROBE | 入力 | CMP_STROBE | デジタル制御（eeg_digital_top r15m13） | 量子化器の比較器のストローブ（High の間に判定） |
| RST | 入力 | AFE_RST | AFE のクロックドライバ、デジタル制御（eeg_digital_top r15m13） | 積分器のリセット（AFE_RST）。High の間 C1 と C2 を短絡する |
| ADC_ZERO | 入力 | ADC_ZERO | デジタル制御（eeg_digital_top r15m13） | 入力の短絡（INP と INN の間の TG。TEST_CTRL.ADC_ZERO） |
| SEL1_0〜SEL1_30（31 本） | 入力 | SEL1_0〜SEL1_30 | ADC 側のデジタル部（eeg_adc_dig f3） | DAC1 の素子の選択（eeg_adc_dig の DWA から。High で正の向き） |
| SEL2_0〜SEL2_30（31 本） | 入力 | SEL2_0〜SEL2_30 | ADC 側のデジタル部（eeg_adc_dig f3） | DAC2 の単位の選択（SEL1 と同じ値） |
| TH0〜TH30（31 本） | 出力 | TH0〜TH30 | ADC 側のデジタル部（eeg_adc_dig f3） | 量子化器の比較器の出力（温度計の符号）。eeg_adc_dig が取り込む |
| VREFP | 入力 | VREFP | バイアス、基準電圧の経路、試験用マルチプレクサ | 濾波した基準電圧の正側（DAC1 と量子化器のラダー） |
| VREFN | 入力 | VREFN | バイアス、基準電圧の経路、試験用マルチプレクサ | 濾波した基準電圧の負側 |
| VCM | 入力 | VCM | AFE、バイアス、試験用マルチプレクサ、パッド | コモンモードの基準 |
| VBN1 | 入力 | VBN1 | バイアス、試験用マルチプレクサ | OTA のテールのゲート |
| VNC1 | 入力 | VNC1 | バイアス、試験用マルチプレクサ | OTA の NMOS カスコードのゲート |
| VPC1 | 入力 | VPC1 | バイアス、試験用マルチプレクサ | OTA の PMOS カスコードのゲート |
| VBCM1 | 入力 | VBCM1 | バイアス | OTA の CMFB のテールのゲート |
| VBPC2 | 入力 | VBPC2 | バイアス、試験用マルチプレクサ | DAC2 の PMOS カスコードのゲート |
| VBNC2 | 入力 | VBNC2 | バイアス、試験用マルチプレクサ | DAC2 の NMOS カスコードのゲート |
| IDP | 入力 | IDP | バイアス | DAC2 の電流の基準（P 側の写しの元） |
| IDN | 入力 | IDN | バイアス | DAC2 の電流の基準（N 側の写しの元） |
| IQ | 入力 | IQ | バイアス | 量子化器のバイアス電流 |
| O2P | 出力 | O2P | 試験用マルチプレクサ | 第 2 段の積分器の出力の正側（試験用マルチプレクサへ） |
| O2N | 出力 | O2N | 試験用マルチプレクサ | 第 2 段の積分器の出力の負側 |
| AVDD | 電源 | AVDD | AFE、デカップリング・抵抗、バイアス、試験用マルチプレクサ、パッド | AVDD |
| AVSS | 電源 | AVSS | AFE、デカップリング・抵抗、バイアス、基準電圧の経路、試験用マルチプレクサ、パッド | AVSS。量子化器のラッチのグラウンドもこちら |
| DVDD | 電源 | DVDD | ADC 側のデジタル部（eeg_adc_dig f3）、デカップリング・抵抗、デジタル制御（eeg_digital_top r15m13）、パッド | DVDD。量子化器のラッチとストローブの緩衝（TH の電源） |
| DVSS | 電源 | DVSS | ADC 側のデジタル部（eeg_adc_dig f3）、デカップリング・抵抗、デジタル制御（eeg_digital_top r15m13）、パッド | DVSS。端子の並びのために残す（中では使わない） |
<!-- END GENERATED ports_adc -->

### 6.3 主な素子

- 表 6-2 は ADC とその部分回路（OTA、DAC1、DAC2、量子化器）のネットリストの素子。ppolyf_u の 1 本の帯の □ の数を示す（RIN、DAC1、R21 の 300 kΩ の単位は 2 本または 3 本の帯の直列）。

**表 6-2 eeg_adc の主な素子**

<!-- BEGIN GENERATED dev_adc -->
| 素子 | インスタンス（サブ回路） | 型 | 大きさ | ブロック全体の個数 | 目安 | 注 |
|---|---|---|---|---|---|---|
| 入力抵抗 RIN の帯 | XRINPA〜XRINNB（4 個）（eeg_adc） | ppolyf_u | L 320.48 µm、W 0.8 µm | 64 | 400.6 □（1 個） | 片側 16 本の並列を 2 段の直列 |
| 積分の容量 C1（主） | XC0〜XC19（20 個）（eeg_c1a） | cap_mim_2f0ff | 98.33 × 98.33 µm | 40 | 387 pF（並列 20 個の和） | 片側 |
| 積分の容量 C1（追加） | XC0〜XC3（4 個）（eeg_c1x） | cap_mim_2f0ff | 69.47 × 69.47 µm | 8 | 38.7 pF（並列 4 個の和） | 片側 |
| R21 の帯 | XR21P1〜XR21N3（6 個）（eeg_adc） | ppolyf_u | L 213.54 µm、W 0.8 µm | 18 | 266.9 □（1 個） | 片側 3 本の並列を 3 段の直列 |
| 積分の容量 C2 | XC0、XC1（eeg_c2） | cap_mim_2f0ff | 98.83 × 61.68 µm | 4 | 24.4 pF（並列 2 個の和） | 片側 |
| OTA1 の入力チョッパの TG | XN（chop_tg） | nfet_03v3 | W 20 µm、L 0.28 µm | 32 |  |  |
| OTA1 の入力チョッパの TG | XP（chop_tg） | pfet_03v3 | W 40 µm、L 0.28 µm | 32 |  |  |
| OTA1 の入力対 | Xin_p、Xin_n（gf180_ct_core_currentchop） | nfet_03v3 | W 10 µm、L 1 µm | 2048 |  |  |
| OTA2 の入力対 | Xin_p、Xin_n（gf180_ct_telescopic_tel16_core） | nfet_03v3 | W 10 µm、L 4 µm | 64 |  |  |
| OTA2 の補償の容量 | XCCOMP_P、XCCOMP_N（gf180_ct_ota_tel16_cmfb） | cap_mim_2f0ff | 70.65 × 70.65 µm | 2 | 10 pF（1 個） |  |
| DAC1 の帯 | XRPA1〜XRNB2（8 個）（eeg_dac1_cell） | ppolyf_u | L 320.48 µm、W 0.8 µm | 248 | 400.6 □（1 個） | 素子ごとに VRP 側と VRN 側の 600 kΩ |
| DAC2 の電流源 | XPS（eeg_dac2_unit） | pfet_03v3 | W 1 µm、L 20 µm | 31 |  |  |
| DAC2 の電流源 | XNS（eeg_dac2_unit） | nfet_03v3 | W 1 µm、L 20 µm | 31 |  |  |
| 量子化器の前置増幅器の入力対 | XA1〜XB2（4 個）（eeg_qcmp） | pfet_03v3 | W 20 µm、L 1.25 µm、nf 2 | 124 |  |  |
| 量子化器の前置増幅器の負荷 | XRLP、XRLN（eeg_qcmp） | ppolyf_u_1k | L 297.98 µm、W 1 µm | 62 | 298 □（1 個） |  |
| 量子化器のラダーの単位 | XR0〜XR319（320 個）（eeg_qladder） | ppolyf_u_1k | L 2 µm、W 2 µm | 320 | 1 □（1 個） | VREFP から VREFN まで |
| ADC_ZERO の TG | XN（eeg_adc_zero） | nfet_03v3 | W 10 µm、L 0.28 µm、nf 2 | 1 |  |  |
| ADC_ZERO の TG | XP（eeg_adc_zero） | pfet_03v3 | W 20 µm、L 0.28 µm、nf 4 | 1 |  |  |
<!-- END GENERATED dev_adc -->

### 6.4 性能

**表 6-3 ADC の性能**

<!-- BEGIN GENERATED perf_adc -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| PD-01 | 方式 | 連続時間の 2 次、5 bit の ΣΔ 変調器 | ネットリスト | eeg_adc.spice L1 |
| PD-02 | 入力抵抗 RIN | 片側 18750 Ω（300 kΩ の単位 16 本の並列） | r11 から | eeg_adc.spice L4 |
| PD-03 | 積分の容量 C1 | 片側 425.4 pF | r7 から | eeg_adc.spice L9 |
| PD-04 | 第 2 段の抵抗 R21 | 100 kΩ（300 kΩ の単位 3 本の並列） | r11 から | eeg_adc.spice L11 |
| PD-05 | 積分の容量 C2 | 片側 24.41 pF | r7 から | eeg_adc.spice L15 |
| PD-06 | 量子化器 | 比較器 31 個、しきい値 (k − 15) × 3.125 mV、フルスケール ±50 mV（差動） | 設計 | eeg_quantizer.spice L4 |
| PD-07 | オーバーサンプリング比 | 5120（fs 1.024 MHz、帯域 100 Hz） | — | quantizer_20261022 L75 |
| PD-08 | DAC1 のフルスケール | ADC の入力で ±0.484 V | — | realistic_eval_20261028 L506 |
| PD-09 | DAC2 の更新の遅れ | 91.6 ns（ELD 9.4 %） | — | tapeout_tracker L42 |
| PD-10 | DAC1 の更新の遅れ | 122 ns（12.5 %） | 共通ブレーク駆動 | tapeout_tracker L42 |
| PD-11 | DAC1 の基準電流 | 12.9 µA（符号によらない） | 設計 | eeg_dac1.spice L15 |
| PD-12 | DAC2 の単位電流 | 23.4 nA | 設計 | eeg_dac2.spice L5 |
| PD-13 | ブロックのモンテカルロの SNDR | 30 ダイで 114.8〜153.8 dB、角 11 通りで 122.0〜123.5 dB | r11 の抽出（ブロックは r12 と同じ）、行動モデルのループ | tapeout_tracker L104 |
| PD-14 | 要求への余裕 | 101.1 dB を 13.7 dB 以上上回る | 同 | realistic_eval_20261028 L645 |
| PD-15 | OTA1 の負荷のある DC 利得 | 平均 70.26 dB（σ 0.46）、最悪 69.26 dB | r11、モンテカルロ | realistic_eval_20261028 L627 |
| PD-16 | トランジスタのループの信号の利得 | 1.013 | r12 の抽出、typical、20 kHz 0.28 V pk | realistic_eval_20261028 L598 |
| PD-17 | 同、モンテカルロ 10 | 0.998〜1.017 | r12 の抽出 | realistic_eval_20261028 L602 |
| PD-18 | 入力のないときの量子化器の入力 | −4.8〜+7.1 mV（リミットサイクルなし） | r12 の抽出 | realistic_eval_20261028 L604 |
| PD-19 | 比較器のオフセット | σ 2.12 mV（0.68 LSB）、最大 4.47 mV | 回路図 | quantizer_20261022 L29 |
| PD-20 | 比較器の雑音 | 0.18〜0.23 mVrms | 回路図、全コーナー | quantizer_20261022 L30 |
| PD-21 | 判定の確定 | typical 2.3 ns、ss・−20 °C 4.0 ns | 回路図 | quantizer_20261022 L33 |
| PD-22 | DAC1 の偶成分 | 31 セル全部で −0.00138 fC | r11 の抽出 | chip_assembly_20261023 L570 |
| PD-23 | 同、要求との比 | 要求 0.008 fC の約 1/6 | r11 の抽出 | chip_assembly_20261023 L572 |
| PD-24 | ADC の熱雑音（電極換算） | 抵抗 1.17、OTA1 0.27、OTA1 のチョッパの折り返し 0.17 nVrms | AFE の利得 297.75 で換算 | realistic_eval_20261028 L670 |
| PD-25 | 正弦波の試験での ADC 側 | 約 1.37 nVrms（熱雑音 1.21、ループの量子化・DAC・歪み 0.50、ポリ抵抗の 1/f 約 0.37） | r12 の鎖 | realistic_eval_20261028 L687 |
| PD-26 | ポリ抵抗の 1/f（ppolyf_u） | RIN 0.26、DAC1 0.13、合わせて 0.29 nVrms | r11 から、フルスケール | realistic_eval_20261028 L253 |
| PD-27 | OTA1 の非線形（フルスケール、帯域内） | −150（mc10）〜−188 dBc、typical −182 dBc | r12 | realistic_eval_20261028 L734 |
| PD-28 | OTA2 の非線形 | −275 dBc 以下 | r12 | realistic_eval_20261028 L735 |
| PD-29 | DAC1 の縁のジッタ | 10 ps rms あたり 0.010〜0.023 nVrms（0.5 nVrms になるのは 220 ps rms） | — | realistic_eval_20261028 L746 |
| PD-30 | 過負荷からの戻り | 0.28 V までの入力で最大 186 µs、OTA2 の戻りを足して約 0.22 ms | 行動モデル、42 ダイ × 300 状態 | realistic_eval_20261028 L529 |
| PD-31 | 1 ビットのモード | ADC の入力で 0.1 V を大きく超える 10〜20 kHz が続くときのみ | 行動モデル | realistic_eval_20261028 L530 |
| PD-32 | トランジスタのループで確かめた入力の範囲 | ADC の入力 ±0.30 V（電極 ±1.01 mV） | — | input_output_20261112 L28 |
<!-- END GENERATED perf_adc -->

### 6.5 ADC 側のデジタル部との境目

- 量子化器の 31 本の TH は eeg_adc_dig が取り込み、TH の 1 の数を符号（CODE、5 bit）にする。DWA が DAC1 の素子の選択 SEL1 を作り、DAC2 の選択 SEL2 は SEL1 と同じ値である。TH、SEL1、SEL2 は ADC と eeg_adc_dig の間で完結し、CODE のみがデジタル制御へ渡る（デジタル仕様 第 7 節）。
- DAC1 と DAC2 の選択の論理は AVDD／AVSS、eeg_adc_dig は DVDD／DVSS で動く。量子化器のラッチと TH の緩衝は DVDD で動き、ラッチのグラウンドは AVSS である。

## 7. バイアス

### 7.1 構成

- β マルチプライヤ（抵抗は ppolyf_u_1k）が基準電流の単位 I0 を作り（BI-01）、全ての出力をその写しから作る。起動の回路を持つ（BI-15）。
- 出力：AFE のテール（VBN）と CMFB（VBCM）、カスコードのブースタの基準（BLP、BLN）、ADC の OTA のテール（VBN1）と CMFB（VBCM1）、カスコードのゲート（ポリ抵抗の分圧、BI-08、BI-09）、DAC2 の基準電流（BI-10）、量子化器のバイアス（BI-11）、試験用の写し（ITST）、VCM（BI-12）。
- AFE のテールの AVSS は、バイアスの AVSS よりチップの配線とレールの分だけ高い（BI-16）。リセット値の AFE_IBIAS ＝ 3 はこの分を見込んだ値である（10/28 に決めたファームウェアの書き込みを、今のデジタル制御ではリセット値にした。HS-01）。

### 7.2 端子

**表 7-1 eeg_bias の端子**

<!-- BEGIN GENERATED ports_bias -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| VBN | 出力 | VBN | AFE、試験用マルチプレクサ | AFE の NMOS テールのゲート（単位の数は AFE_IBIAS） |
| VBCM | 出力 | VBCM | AFE、試験用マルチプレクサ | AFE の CMFB のテールのゲート |
| BLP | 出力 | BLP | AFE | AFE の NMOS カスコードのブースタの基準（BTRIM_N） |
| BLN | 出力 | BLN | AFE | AFE の PMOS カスコードのブースタの基準（BTRIM_P） |
| VBN1 | 出力 | VBN1 | ADC、試験用マルチプレクサ | ADC の OTA のテールのゲート |
| VBCM1 | 出力 | VBCM1 | ADC | ADC の OTA の CMFB のテールのゲート |
| VNC1 | 出力 | VNC1 | ADC、試験用マルチプレクサ | ADC の OTA の NMOS カスコードのゲート |
| VPC1 | 出力 | VPC1 | ADC、試験用マルチプレクサ | ADC の OTA の PMOS カスコードのゲート |
| VBPC2 | 出力 | VBPC2 | ADC、試験用マルチプレクサ | DAC2 の PMOS カスコードのゲート |
| VBNC2 | 出力 | VBNC2 | ADC、試験用マルチプレクサ | DAC2 の NMOS カスコードのゲート |
| IDP | 出力 | IDP | ADC | DAC2 の電流の基準（P 側） |
| IDN | 出力 | IDN | ADC | DAC2 の電流の基準（N 側） |
| IQ | 出力 | IQ | ADC | 量子化器のバイアス電流 |
| ITST | 出力 | ITST | 試験用マルチプレクサ | 基準電流の 1 単位の写し（試験用マルチプレクサへ） |
| VCM | 出力 | VCM | ADC、AFE、試験用マルチプレクサ、パッド | VREFP と VREFN の中点（ポリ抵抗の分圧）。VCM のパッドで外付けの容量につなぐ |
| VREFP | 入力 | VREFP | ADC、基準電圧の経路、試験用マルチプレクサ | 濾波した VREFP（VCM の分圧の上端） |
| VREFN | 入力 | VREFN | ADC、基準電圧の経路、試験用マルチプレクサ | 濾波した VREFN（VCM の分圧の下端） |
| IB1〜IB0（2 本） | 入力 | IB1〜IB0 | デジタル制御（eeg_digital_top r15m13） | AFE のテールの電流の選択（AFE_IBIAS） |
| BP1〜BP0（2 本） | 入力 | BP1〜BP0 | デジタル制御（eeg_digital_top r15m13） | PMOS カスコードのブースタの単位（BTRIM_P） |
| BN1〜BN0（2 本） | 入力 | BN1〜BN0 | デジタル制御（eeg_digital_top r15m13） | NMOS カスコードのブースタの単位（BTRIM_N） |
| VDD | 電源 | AVDD | ADC、AFE、デカップリング・抵抗、試験用マルチプレクサ、パッド | AVDD |
| VSS | 電源 | AVSS | ADC、AFE、デカップリング・抵抗、基準電圧の経路、試験用マルチプレクサ、パッド | AVSS |
<!-- END GENERATED ports_bias -->

### 7.3 調整と性能

**表 7-2 バイアス**

<!-- BEGIN GENERATED bias -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| BI-01 | 基準電流 I0 と回路全体の電流 | I0 31.4 µA、0.9 mA | 回路図、typical | tapeout_tracker L84 |
| BI-02 | AFE_IBIAS の単位の数 | 00 で 6、01 で 7、10 で 8、11 で 10 単位 | 設計 | eeg_bias.spice L10 |
| BI-03 | AFE のテールの電流 | 10 単位で 24 mA | 設計 | eeg_bias.spice L12 |
| BI-04 | AFE_IBIAS のリセット値 | 0x03（通常の動作の値） | r15 | digital_final_spec_r15_20261130 L155 |
| BI-05 | ブースタの単位の数 | 00 で 2、01 で 4、10 で 6、11 で 8 単位 | 設計 | eeg_bias.spice L99 |
| BI-06 | BTRIM_N のリセット値 | 00（2 単位） | r15 | digital_final_spec_r15_20261130 L227 |
| BI-07 | BTRIM_P のリセット値 | 01（4 単位） | r15 | digital_final_spec_r15_20261130 L228 |
| BI-08 | ADC の OTA のカスコードのゲート | NMOS 側 2.0 V、PMOS 側 1.7 V | 設計 | eeg_bias.spice L21 |
| BI-09 | DAC2 のカスコードのゲート | PMOS 側 1.8 V、NMOS 側 1.5 V | 設計 | eeg_dac2.spice L14 |
| BI-10 | DAC2 の基準電流 | 234 nA（10:1 で写す） | 設計 | eeg_dac2.spice L12 |
| BI-11 | 量子化器のバイアス電流 | 31.25 µA | 設計 | eeg_quantizer.spice L32 |
| BI-12 | VCM の作り方 | VREFP と VREFN の中点（100 kΩ のポリ抵抗 2 本）。VCM のパッドで外付けの容量 | 設計 | eeg_bias.spice L31 |
| BI-13 | VBN が最後の値の 1 % 以内に入るまで | 電源の立ち上がり 10 µs で 0.38 ms、1 ms で 0.93 ms、10 ms で 5.26 ms、100 ms で 47.5 ms | r12 のチップの配線 | realistic_eval_20261028 L362 |
| BI-14 | 同、角 | 0.82〜1.05 ms（ss が遅く ff が速い） | 電源の立ち上がり 1 ms | realistic_eval_20261028 L350 |
| BI-15 | 起動の枝が切れる AVDD | 0.61〜1.03 V | r12 | realistic_eval_20261028 L351 |
| BI-16 | バイアスと AFE のテールのグラウンドの差 | 25.3 mV（チップの配線で 13.7 mV） | チップの配線 | realistic_eval_20261028 L35 |
<!-- END GENERATED bias -->

## 8. 試験用マルチプレクサ

### 8.1 構成

- TEST_MUX のレジスタ（試験の鍵が要る。デジタル仕様 第 2 節）の TC[4] で有効にし、TC[3:0] で選んだ一つの節点を ATP のパッドへつなぐ。TC[4] ＝ 0（リセット値）では全てのスイッチが開く。
- 動きのある節点（AFE の出力、ADC の第 2 段の出力）は、中点を切るときに AVSS へ落とす T スイッチでつなぐ。ITST は選ばないときは AVSS へ流す。電極の入力はつながない。
- 選んだ節点にはパッドの容量と漏れが付く。試験のあとは再整定が要る（デジタル仕様 第 8 節）。

### 8.2 端子

**表 8-1 eeg_testmux の端子**

<!-- BEGIN GENERATED ports_tm -->
| 端子 | 向き | コアの網 | つながる先 | 働き |
|---|---|---|---|---|
| ATP | 出力 | ATP | パッド | 選んだ節点を ATP のパッドへ出す（選ばないときは開く） |
| TC0〜TC4（5 本） | 入力 | TC0〜TC4 | デジタル制御（eeg_digital_top r15m13） | 選択（TC[3:0]）と有効（TC[4]）。デジタル制御の TEST_CFG[4:0] |
| VCM | 入力 | VCM | ADC、AFE、バイアス、パッド | コモンモードの電圧 |
| VREFP | 入力 | VREFP | ADC、バイアス、基準電圧の経路 | 濾波したあとの VREFP |
| VREFN | 入力 | VREFN | ADC、バイアス、基準電圧の経路 | 濾波したあとの VREFN |
| VBN | 入力 | VBN | AFE、バイアス | AFE のテールのゲート |
| VBCM | 入力 | VBCM | AFE、バイアス | AFE の CMFB のテールのゲート |
| VBN1 | 入力 | VBN1 | ADC、バイアス | ADC の OTA のテールのゲート |
| VNC1 | 入力 | VNC1 | ADC、バイアス | ADC の NMOS カスコードのゲート |
| VPC1 | 入力 | VPC1 | ADC、バイアス | ADC の PMOS カスコードのゲート |
| VBPC2 | 入力 | VBPC2 | ADC、バイアス | DAC2 の PMOS カスコードのゲート |
| VBNC2 | 入力 | VBNC2 | ADC、バイアス | DAC2 の NMOS カスコードのゲート |
| ITST | 入力 | ITST | バイアス | 基準電流の 1 単位の写し。選ぶと ATP へ流し出す（ATP を外で受ける） |
| AOP | 入力 | OUTP | ADC、AFE | AFE の出力 OUTP（デバッグ用） |
| AON | 入力 | OUTN | ADC、AFE | AFE の出力 OUTN（デバッグ用） |
| O2P | 入力 | O2P | ADC | ADC の第 2 段の出力の正側（デバッグ用） |
| O2N | 入力 | O2N | ADC | ADC の第 2 段の出力の負側（デバッグ用） |
| AVDD | 電源 | AVDD | ADC、AFE、デカップリング・抵抗、バイアス、パッド | AVDD |
| AVSS | 電源 | AVSS | ADC、AFE、デカップリング・抵抗、バイアス、基準電圧の経路、パッド | AVSS。経路の確かめ（コード 0）でも選ぶ |
<!-- END GENERATED ports_tm -->

### 8.3 選べる節点

- 表 8-2 は、試験用マルチプレクサのネットリストから導いた選択の表。選択の線は TC と TC の反転の NOR、スイッチはその線で閉じる TG である。

**表 8-2 選択の表（ネットリストから導出）**

<!-- BEGIN GENERATED testmux -->
| TC[4:0] | TEST_CFG[4:0] | 節点（端子） | コアの網 | つなぎ方 | 選ばないとき | 働き |
|---|---|---|---|---|---|---|
| 10000 | 0x10 | AVSS | AVSS | TG | 開く | AVSS。経路の確かめ（コード 0）でも選ぶ |
| 10001 | 0x11 | VCM | VCM | TG | 開く | コモンモードの電圧 |
| 10010 | 0x12 | VREFP | VREFP | TG | 開く | 濾波したあとの VREFP |
| 10011 | 0x13 | VREFN | VREFN | TG | 開く | 濾波したあとの VREFN |
| 10100 | 0x14 | VBN | VBN | TG | 開く | AFE のテールのゲート |
| 10101 | 0x15 | VBCM | VBCM | TG | 開く | AFE の CMFB のテールのゲート |
| 10110 | 0x16 | VBN1 | VBN1 | TG | 開く | ADC の OTA のテールのゲート |
| 10111 | 0x17 | VNC1 | VNC1 | TG | 開く | ADC の NMOS カスコードのゲート |
| 11000 | 0x18 | VPC1 | VPC1 | TG | 開く | ADC の PMOS カスコードのゲート |
| 11001 | 0x19 | VBPC2 | VBPC2 | TG | 開く | DAC2 の PMOS カスコードのゲート |
| 11010 | 0x1A | VBNC2 | VBNC2 | TG | 開く | DAC2 の NMOS カスコードのゲート |
| 11011 | 0x1B | ITST | ITST | TG | ITST を AVSS へ | 基準電流の 1 単位の写し。選ぶと ATP へ流し出す（ATP を外で受ける） |
| 11100 | 0x1C | AOP | OUTP | T スイッチ（中点を AVSS へ） | 開く | AFE の出力 OUTP（デバッグ用） |
| 11101 | 0x1D | AON | OUTN | T スイッチ（中点を AVSS へ） | 開く | AFE の出力 OUTN（デバッグ用） |
| 11110 | 0x1E | O2P | O2P | T スイッチ（中点を AVSS へ） | 開く | ADC の第 2 段の出力の正側（デバッグ用） |
| 11111 | 0x1F | O2N | O2N | T スイッチ（中点を AVSS へ） | 開く | ADC の第 2 段の出力の負側（デバッグ用） |

TC[4] ＝ 0 の 16 通り（0x00〜0x0F）では全てのスイッチが開く。
<!-- END GENERATED testmux -->

## 9. チップとしての性能

- 電源投入から CIC の出力までのトランジスタの通し、デジタル側の結合、PDK にない係数への余裕、同相と電源の除去、起動の値。
- 通しは 12 回目までのチップで済み（LM-19）、13 回目の変更（AFE の配線）では CMRR と PSRR を回し直した。15 回目のマクロの電流の形での結合（PC-08）は、通しを回し終え、解析は残っている（第 13 節）。

**表 9-1 チップとしての性能**

<!-- BEGIN GENERATED perf_chip -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| PC-01 | 通しの DATA（解除から 3、4、5 ms） | +1,541,526、+1,541,526、+1,541,528 | r12、電源投入から CIC まで、typical | realistic_eval_20261028 L764 |
| PC-02 | RTL の CIC との一致 | 3 つともビット一致 | r6、r7、r9、r10、r12 の通し | realistic_eval_20261028 L765 |
| PC-03 | 電極から DATA までの利得（DATA ／（2^24 × 0.3 mV）） | 306.3 | r12 | realistic_eval_20261028 L766 |
| PC-04 | 一定の利得の誤差（単位利得の ADC との差） | +3.07 % | r12 | realistic_eval_20261028 L768 |
| PC-05 | 通しの量子化器の符号 | 11〜26（0 と 31 は出ない） | r12 | realistic_eval_20261028 L806 |
| PC-06 | デジタル側の結合（AFE の出力の一定のずれ、電極換算）、13 回目のマクロ | 0.00 ± 0.18 nV | 組 S（一つのデッキ）、アナログは r12 の通しの区間 | realistic_eval_20261028 L955 |
| PC-07 | 同、14 回目のマクロ | +0.55 ± 0.08 nV | 同 | realistic_eval_20261028 L956 |
| PC-08 | 同、15 回目のマクロ（r15m13） | 14 回目（+0.55 nV）以下の見込み（解析は未） | 通し S15 | realistic_eval_20261028 L999 |
| PC-09 | CMRR、50 Hz、ELP に 51 kΩ ∥ 47 nF | 54.61 dB | r13、typical | realistic_eval_20261028 L1141 |
| PC-10 | 同、ELN に同じ（見込み） | 54.05 dB | r13 | realistic_eval_20261028 L1142 |
| PC-11 | CMRR、1 kHz、ELP に 51 kΩ ∥ 47 nF | 50.71 dB | r13 | realistic_eval_20261028 L1140 |
| PC-12 | CMRR、釣り合い、帯域内 | 146.2 dB、146.7 dB | r13、片側 100 Ω | realistic_eval_20261028 L1145 |
| PC-13 | 同相 100 mV pk の電極換算 | 186〜198 µV pk（フルスケールの約 20〜21 %） | r13、51 kΩ ∥ 47 nF | realistic_eval_20261028 L1163 |
| PC-14 | PSRR（AVDD）、128 kHz の近傍の折り返し | 68.7 dB | r13、typical、釣り合い | realistic_eval_20261028 L1381 |
| PC-15 | 同、モンテカルロ | 68.4〜69.3 dB（384 kHz の近傍 77.2〜78.1 dB） | r13、1〜8 | realistic_eval_20261028 L1393 |
| PC-16 | 同、角 | ff 67.7 dB（最低）、ss 69.3 dB、sf と fs 68.6 dB | r13 | realistic_eval_20261028 L1393 |
| PC-17 | 同、ELP に 51 kΩ ∥ 47 nF | 64.4 dB | r13、typical | realistic_eval_20261028 L1384 |
| PC-18 | PSRR（AVDD）、帯域内、51 kΩ ∥ 47 nF | 62.5 dB | r13、typical | realistic_eval_20261028 L1376 |
| PC-19 | PSRR（AVDD）、1 kHz、釣り合い | 139.9 dB | r13 | realistic_eval_20261028 L1376 |
| PC-20 | PSRR（DVDD）、帯域内 | 197.1 dB | r12（13 回目では回していない） | realistic_eval_20261028 L1299 |
| PC-21 | PSRR の改善（12 回目から） | 16.1〜16.3 dB | r13、釣り合い | realistic_eval_20261028 L1389 |
| PC-22 | バイアスの立ち上がり | 0.93 ms（モンテカルロ 0.89〜0.97 ms） | r12、電源 1 ms で立ち上げ | realistic_eval_20261028 L273 |
| PC-23 | 電源投入（角 4 つ × AVDD ±5 %、立ち上がり 10 µs〜100 ms） | 20 本とも立ち上がった | r12 | realistic_eval_20261028 L350 |
| PC-24 | オフセットのある最初の電源投入：AFE_RST を上げてから ADC の入力が範囲に入るまで | 0.2〜0.5 µs | r12 | realistic_eval_20261028 L492 |
| PC-25 | 雑音のない正弦波の SINAD（AFE の伝達とループ） | 19.37 bit（118.36 dB） | r12 | realistic_eval_20261028 L679 |
| PC-26 | ダイナミックレンジ（フルスケールの SNR） | 101.9 dB | r12 | realistic_eval_20261028 L690 |
| PC-27 | DAC1 の素子のずれ（仮の係数の 1、2、4、8 倍）での ENOB | 平均 16.600、16.594、16.601、16.601 bit | r12 の模型 | realistic_eval_20261028 L1016 |
| PC-28 | ppolyf_u の電圧係数 vc2 の許容 | 約 300 ppm/V²（16.5 bit を保つ） | r12 の模型 | realistic_eval_20261028 L1022 |
| PC-29 | ADC の歪みへの感度 | −110 dBc で 16.47 bit、−120 dBc で 16.56 bit | 予算 | realistic_eval_20261028 L139 |
<!-- END GENERATED perf_chip -->

## 10. 基板への要件

- アナログ側の要件を表 10-1 に示す。デジタル側の要件（RESET_N、MCLK と RESET_N の共有、CS_N と DRDY_N の配線、MISO の保持、読み出しの時間）はデジタル仕様 第 11 節に定める。

**表 10-1 基板への要件（アナログ側）**

<!-- BEGIN GENERATED board -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| BD-01 | 電源と発振器 | DVDD 3.3 V、AVDD は低雑音 LDO からアナログのパッドへ、基準電圧の供給、32.768 MHz の発振器 | — | tapeout_tracker L128 |
| BD-02 | 電源の順序 | DVDD は、AVDD、VREFP／VREFN、発振器と同時か先に上げ、切るときは後に切る | — | tapeout_tracker L128 |
| BD-03 | 順序の理由 | アナログのパッドの保護ダイオードが DVDD へ向く。DVDD より約 0.5 V 以上高いと DVDD へ電流が流れる | — | tapeout_tracker L128 |
| BD-04 | 基準電圧の極性 | VREFP ＞ VREFN（ADC のループが負帰還になる前提） | — | tapeout_tracker L128 |
| BD-05 | 基準電圧の値 | VREFP 1.9 V、VREFN 1.4 V | 評価の条件 | realistic_eval_20261028 L17 |
| BD-06 | 基準電圧の雑音 | 差動で、信号の周りの帯域で 375 nVrms 以下 | — | tapeout_tracker L57 |
| BD-07 | AVDD | ss のダイは 3.45 V、ほかは 3.40〜3.43 V（試験で正弦波の THD を見ながら BOOST_TRIM と一緒に決める） | 11/18 の決定 | tapeout_tracker L128 |
| BD-08 | AVDD を固定にしない | 固定の 3.43 V ±0.5 % にはしない | 11/18 の決定 | tapeout_tracker L128 |
| BD-09 | AVDD の雑音、チョッパの奇数倍の近く | 128 kHz と 384 kHz（± 100 Hz）で約 260 nV/√Hz 以下 | r13 の 14 本、11/28 の改訂 | tapeout_tracker L128 |
| BD-10 | 同、ELP に 51 kΩ ∥ 47 nF の電極 | 約 180 nV/√Hz 以下 | r13 | tapeout_tracker L128 |
| BD-11 | AVDD の雑音、帯域内 | 51 kΩ ∥ 47 nF で約 225 nV/√Hz 以下 | — | tapeout_tracker L128 |
| BD-12 | レギュレータの種類 | 低雑音の LDO。スイッチングレギュレータを直接使わない | — | tapeout_tracker L128 |
| BD-13 | 周期の成分 | チップのクロックと同期しない周期の成分を 128 kHz の奇数倍 ± 100 Hz に置かない（1 µV pk で帯域に 2.4 nV pk） | — | tapeout_tracker L128 |
| BD-14 | DVDD の雑音 | 帯域内 6.4 µV/√Hz、128 kHz のそばで 30 µV/√Hz（普通の LDO で足りる） | — | tapeout_tracker L128 |
| BD-15 | VCM の外付けの容量 | 10 nF（T_WARM の既定 5 ms の前提） | — | digital_final_spec_r15_20261130 L910 |
| BD-16 | VCM の容量を増やすとき | 時定数の約 5 倍（100 nF なら 25 ms、1 µF なら 250 ms）待ってから AFE_RST を下ろす | — | realistic_eval_20261028 L339 |
| BD-17 | 電極（アクティブ電極） | チップから見て約 100 Ω なら、オフセット DAC の 1 段は 0.31 mV のまま | — | realistic_eval_20261028 L1268 |
| BD-18 | 電極のバッファ | DC で最大 54 µA と、チョッパの切り替えのたびのスパイクを流せること | — | realistic_eval_20261028 L1268 |
| BD-19 | 電極の選び方 | 電極の側（オフセットの小さい濡れた電極、アクティブ電極）で扱う | — | electrode_dc_20261022 L18 |
| BD-20 | 同相の対策 | 基準電極を低いインピーダンスで VCM へ、右足駆動 | — | realistic_eval_20261028 L1120 |
| BD-21 | 帯域の外の妨害 | 0.9〜1.1 kHz の成分は −58〜−63 dB で帯域の端に出る（チップの前で落とす） | — | tapeout_tracker L158 |
| BD-22 | 評価の信号源 | 出力インピーダンス片側 1 Ω 程度、歪み −120 dBc より小さい | — | realistic_eval_20261028 L699 |
<!-- END GENERATED board -->

## 11. ホストへの要件（アナログ側）

- ホストの手順の全体はデジタル仕様 第 10 節に定める。表 11-1 は、その手順がアナログ部のために守る条件と、15 回目のチップが自身で行うもの。

**表 11-1 ホストへの要件（アナログ側）**

<!-- BEGIN GENERATED host -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| HS-01 | AFE_IBIAS | リセット値が 3（書き込みは要らない） | r15 | tapeout_tracker L130 |
| HS-02 | ブランキング | オフセット DAC の範囲が 1 以上の間は自動で 15 | r15 | tapeout_tracker L130 |
| HS-03 | オフセット DAC の M | 範囲の上限を超える M の START／APPLY／APPLY_NR はチップが CFG_ERR として拒む | r15 | tapeout_tracker L130 |
| HS-04 | AFE_RST のパルスと戻り | シーケンサが PULSE（T_RST 既定 101.6 µs）、RECOVER（T_REC 既定 0.25 ms）を行う | r15 | tapeout_tracker L130 |
| HS-05 | 電極の待ち | T_ELEC を電極の約 5 R_e C_e に | r15 | tapeout_tracker L130 |
| HS-06 | BOOST_TRIM と AVDD | ダイごとに決める（BOOST_TRIM のリセット値は 4/2） | r15 | tapeout_tracker L130 |
| HS-07 | トリムの目安（AVDD 3.40 V） | typical 4/2、ss 2/2、ff 8/2、sf 8/2、fs 2/2 | — | tapeout_tracker L130 |
| HS-08 | トリムの選び方 | THD が要求に届くトリムの中から、雑音（入力を短絡した出力）が最も小さいものを選ぶ | — | realistic_eval_20261028 L473 |
| HS-09 | BTRIM_P と BTRIM_N の順 | 入れ違えると ff では入力対が飽和から外れる | — | tapeout_tracker L130 |
| HS-10 | DWA_EN | リセット値の 1 のまま（0 では入力がなくても 5.27 nVrms） | — | realistic_eval_20261028 L160 |
| HS-11 | パルスの間のチョッパ | チョッパを動かしたまま（CHOP_EN は 1 のまま） | — | electrode_dc_20261022 L182 |
| HS-12 | M の決め方 | ピンの値から計算せず、探索で決める | — | electrode_dc_20261022 L184 |
| HS-13 | 読む前の待ち | 電極が動くあいだ（R_e × C_e、51 kΩ ∥ 47 nF で 2.4 ms）の 5 倍ほど待ってから読む | — | electrode_dc_20261022 L184 |
| HS-14 | 合わない M | 合わない M を残したまま待たない | — | realistic_eval_20261028 L1216 |
| HS-15 | ss のダイの探索 | 探索で M を約 5 段下げ、もう一度書いて 100 µs のパルスを入れる | — | electrode_dc_20261022 L397 |
| HS-16 | 運転中の追従 | 出力の平均が 0.6 段を出たときだけ M を 1 動かす（抵抗の大きい電極ではそのままでは使えない） | — | electrode_dc_20261022 L188 |
| HS-17 | CPF_TRIM | 打ち消し不足（正）の側に合わせる | — | tapeout_tracker L153 |
| HS-18 | 試験の設定のあと | ADC_ZERO を戻したあとは AFE_RST か待ちが要る | — | digital_final_spec_r15_20261130 L831 |
| HS-19 | CIC のクリアのあと | 最初の 2 個は SETTLING で使えない。最初の有効な値はクリアから 3 ms 後 | — | input_output_20261112 L16 |
| HS-20 | 校正 | 実際のチップでは既知の入力で 1 度合わせる | — | input_output_20261112 L115 |
<!-- END GENERATED host -->

## 12. 実装と検証

- 15 回目の組み直し（11/28）のチップの検証の結果を表 12-1 に示す。デジタル部の検証（単体の試験、通しの試験、ゲートレベル、全変異の試験）はデジタル仕様 第 13 節。
- 11/30 に、precheck とテンプレートが除く CUP（パッドの下の回路の規則）を当てた。CUP.3 の該当は全て PDK の Bondpad_5LM の中のスロットで、自前の配置にはない（`chip/precheck/cup_check.py`。組み立ての記録の 11/30 の項）。

**表 12-1 15 回目のチップの検証**

<!-- BEGIN GENERATED verif -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| VF-01 | DRC（穴埋めの前と後） | 違反なし | r15（11/28） | chip_assembly_20261023 L940 |
| VF-02 | precheck | pre_20261128_r15b（v1.8.1、--slot 1x0p5 --cob）：全て 0 件、パッドマスク一致 | r15 | chip_assembly_20261023 L941 |
| VF-03 | KLayout の LVS、コア | 一致 | KLayout 0.30.9 | chip_assembly_20261023 L947 |
| VF-04 | KLayout の LVS、チップ全体（パッドリング込み） | 一致 | KLayout 0.30.9 | chip_assembly_20261023 L948 |
| VF-05 | KLayout 0.30.12／0.30.13 の落ち | ツールの不具合で、回路の不一致ではない | — | chip_assembly_20261023 L949 |
| VF-06 | Magic と Netgen のチップ全体の LVS | 一致（「no such node」による併合の失われ 0 件） | r15 | chip_assembly_20261023 L886 |
| VF-07 | XOR（11/27 の r15m1 のチップと） | 違いはマクロの外形の中と東西の縁の 3 µm の帯のみ | 穴埋めの前 | chip_assembly_20261023 L939 |
| VF-08 | チップの STA | max ss で TH の setup ＋4.80 ns、ブロック間の setup／hold ≥ ＋3.19／＋2.72 ns | 9 コーナー、r15m13 | digital_verification_20261024 L666 |
| VF-09 | GDS | chip_top_fill_r15_20261128.gds.gz（42,323,691 バイト、sha256 3a8aa2d9…）。展開した GDS の sha256 816484ef… | r15 | chip_assembly_20261023 L940 |
<!-- END GENERATED verif -->

## 13. 既知の制約と未決

**表 13-1 既知の制約と未決**

<!-- BEGIN GENERATED limits -->
| ID | 項目 | 値 | 条件 | 出典 |
|---|---|---|---|---|
| LM-01 | 打ち消したオフセットの電流 | 電極にオフセット ／ 5.4 kΩ（30 mV で 5.4 µA、300 mV で 54 µA）の DC 電流が流れる | r12 | tapeout_tracker L108 |
| LM-02 | 要求との関係 | 電極 1 本 1 nA 以下の要求を DAC の 1 段（56 nA）から外れる | — | tapeout_tracker L108 |
| LM-03 | 判断 | 今回の rev ではチップを直さず、限界として記録する（11/18 の朝） | — | electrode_dc_20261022 L18 |
| LM-04 | 抵抗の大きい電極での再確認 | 夕方にもう一度ユーザーに判断をあおいだ（未回答） | — | electrode_dc_20261022 L18 |
| LM-05 | 安全の上限 | 患者補助電流（DC、正常状態 10 µA）に、抵抗の小さい電極でオフセット約 54 mV で届く | — | realistic_eval_20261028 L1197 |
| LM-06 | 抵抗の大きい電極 | 最良の M でも最大 ±1.5 mV が残り、約 55 kΩ を超えると範囲に入らないオフセットが出る | r12 | tapeout_tracker L108 |
| LM-07 | 同相の大きさの前提 | 体の 50 Hz の同相の大きさ（何 mV を前提にするか）は未定 | — | realistic_eval_20261028 L1120 |
| LM-08 | AVDD の窓の幅 | 62 mV（3.425 V の ±0.9 %） | r12、27 °C | realistic_eval_20261028 L421 |
| LM-09 | 窓の温度 | 27 °C のみで見ている | — | realistic_eval_20261028 L429 |
| LM-10 | 構造からの直し | 入力対のソースを基準にした差動のブースト段か 5 V 素子。次の rev で行う | — | realistic_eval_20261028 L424 |
| LM-11 | ss の予算 | ss 2/2 は AVDD によらず 16.49 bit | r12、予算 | realistic_eval_20261028 L460 |
| LM-12 | ADC の角と AVDD | 3.39 V で回したのは typical だけ。MOS の角とモンテカルロは 3.245 V のみ | — | realistic_eval_20261028 L436 |
| LM-13 | 電源の順序 | 順序をずらした計算はしていない | — | realistic_eval_20261028 L368 |
| LM-14 | ESD | 自分たちでは確かめていない（PDK の IO セルの ESD ダイオードとクランプ） | — | verification_coverage_20261029 L49 |
| LM-15 | 基板を通る結合 | 見ていない | — | verification_coverage_20261029 L81 |
| LM-16 | デジタルブロックの中の線 | デジタルブロックの中の線とアナログの間は見ていない | — | verification_coverage_20261029 L36 |
| LM-17 | 敏感な網の隣の線 | NCDB が VCM／VBCM の隣を走る（94／51 fF） | — | verification_coverage_20261029 L80 |
| LM-18 | 温度 | 27 °C のみ | ユーザーの指定 | verification_coverage_20261029 L56 |
| LM-19 | 通しの版 | 電源投入から CIC までの通しは r6、r7、r9、r10、r12 まで | — | realistic_eval_20261028 L1400 |
| LM-20 | PSRR の残り | AVDD の 50 Hz のラン、温度、ダイごとの AVDD（3.4 V 前後）での値は未 | — | realistic_eval_20261028 L1405 |
| LM-21 | ADC 側の予算 | 割り当ての 2.93 nVrms は測った値ではない | — | realistic_eval_20261028 L125 |
| LM-22 | CIC の垂れ | 100 Hz の −0.43 dB（4.8 %）はチップの中で補正しない | — | input_output_20261112 L87 |
| LM-23 | ポリ抵抗の電圧係数 | PDK に値がない。許容は vc2 で約 300 ppm/V²（シリコンで確かめる） | — | realistic_eval_20261028 L140 |
| LM-24 | 説明のない利得の差 | 9 回目より 0.09 % 小さい（原因は未確認） | r12 | input_output_20261112 L66 |
<!-- END GENERATED limits -->

- 記録の文を引けない残りの事項（記録に結果がないもの）：
  - 13 回目の AFE でのフルスケールの HD3：回していない（第 4.5 節）。12 回目の値を使う。
  - 15 回目のマクロの電流の形での結合（通し S15）：`gf180/tapeout/pex/runs/digital_noise_r12/S15/` で回し終えたが、解析していない。
  - AFE のクロックドライバの不感時間：計画の 150 pF の容量の台で確かめた。チップの実際の容量（SP-14）での値は出していない。
  - アナログ部の AVDD–AVSS のクランプ：置いていない（第 2.2 節）。

## 付録 A 版の経過

**表 A-1 組み立ての経過**

<!-- BEGIN GENERATED history -->
| ID | 版 | 変更 | 日付 | 出典 |
|---|---|---|---|---|
| RV-01 | 1 回目の組み直し | PEX で見つかった点（D6）の直し | 10/24 | chip_assembly_20261023 L148 |
| RV-02 | 2 回目 | AFE の INP と出力の結合の直し | 10/24 | chip_assembly_20261023 L163 |
| RV-03 | 3 回目 | B7 の DC 経路の対称化と B4 のラッチの対称化 | 10/24 | chip_assembly_20261023 L171 |
| RV-04 | 4 回目 | 電極の DC 電流の直し | 10/25 | chip_assembly_20261023 L179 |
| RV-05 | 5 回目 | WN の配線抵抗の直し | 10/25 | chip_assembly_20261023 L186 |
| RV-06 | 6 回目 | Magic DRC の直し | 10/26 | chip_assembly_20261023 L193 |
| RV-07 | 7 回目 | ADC の C1・C2 を 1.25 倍 | 10/29 | chip_assembly_20261023 L258 |
| RV-08 | 8 回目 | コアの DVDD をパッドにつなぐ | 10/29 | chip_assembly_20261023 L307 |
| RV-09 | 9 回目 | AFE の AVSS の渡りに Metal3 | 10/29 | chip_assembly_20261023 L405 |
| RV-10 | 10 回目 | 量子化器のラッチのグラウンドを AVSS に | 11/9 | chip_assembly_20261023 L435 |
| RV-11 | 11 回目 | ADC の RIN、DAC1、R21 を ppolyf_u に | 11/12〜13 | chip_assembly_20261023 L537 |
| RV-12 | 12 回目 | 敏感な網の下からクロックとデータの線を外す | 11/13 | chip_assembly_20261023 L626 |
| RV-13 | 13 回目 | 増幅器の加算点 INP と INN の配線をコア全体で交互に | 11/19 | chip_assembly_20261023 L769 |
| RV-14 | 14 回目 | r14 のデジタル制御のマクロ | 11/24 | chip_assembly_20261023 L860 |
| RV-15 | 15 回目 | r15 のデジタル制御のマクロ | 11/27 | chip_assembly_20261023 L895 |
| RV-16 | 15 回目の組み直し（今のチップ） | マクロ r15m13 | 11/28 | chip_assembly_20261023 L935 |
<!-- END GENERATED history -->

## 付録 B 用語

| 用語 | 意味 |
|---|---|
| CCIA | チョッパで変調した容量結合の計装増幅器。本書の AFE |
| CMFB | 全差動の増幅器のコモンモードの帰還 |
| CIC | 積分と差分の段からなる間引きのフィルタ（デジタル仕様 第 5.1 節） |
| DWA | DAC の素子を順に回して使い、素子のずれを帯域の外へ追う方式 |
| ELD | ループの過剰な遅れ（比較器の判定から DAC の更新まで） |
| ブランキング | 出力チョッパの縁の前後で出力チョッパを開き、保持の容量で出力を保つこと |
| R_e、C_e | 電極の抵抗と容量 |
| R_sc | 打ち消したオフセットに対して増幅器の入力が電極に見せる実効の抵抗 |
| typical、ss、ff、sf、fs | MOS の角（typical と、NMOS／PMOS の遅い・速いの組） |
| MC | モンテカルロ（素子のずれの乱数） |
| PEX | 寄生の抽出 |
| 通し | 電源投入から CIC の出力までの、トランジスタの水準の連続のシミュレーション |
| 鎖 | 抽出したブロックの伝達と行動モデルをつないだ、長い記録のためのシミュレーション |
