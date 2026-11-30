# デジタル部の最終仕様（15 回目のチップ：eeg_digital_top r15m13、eeg_adc_dig f3）

2026-11-30

## 0. 本書の位置付け

- 対象：15 回目のチップ（`gf180/tapeout/chip/gds/chip_top_fill_r15_20261128.gds.gz`）のデジタル部。
  - eeg_digital_top：制御の版 r15（ID ＝ 0xE6、VERSION ＝ 0x11）。マクロ r15m13_20261128（外形 440 × 900 µm）。RTL は `gf180/tapeout/rtl_r15/`（コミット 8cbe4bd7 の版）。
  - eeg_adc_dig：マクロ f3（外形 420 × 240 µm、10/23 から不変）。RTL は `gf180/tapeout/rtl/eeg_adc_dig.sv`。
- 本書は、要件定義 r15（`gf180_digital_control_requirements_r15_20261127.md`）、詳細仕様 r15（`gf180_digital_control_spec_r15_20261127.md`）、検証の記録の第 9 節（`gf180_digital_verification_20261024.md`）を、最終のチップの仕様として一冊に整理したものである。規範となる事項と、その根拠の数値のみを記す。決定の経緯、監査の指摘と訂正、試験台の詳細は旧版に残し、本書では扱わない。
- 表と図の多くは、仕様源と最終のネットリストから `final_spec.py` が生成する（表 0-1。印 `GENERATED` の間は手で書き換えない）。`final_spec.py fresh` は、生成の部分が源に一致すること、ネットリストの全ての端子に説明があること、本文の引く主な数値（MCLK、フレーム、SPI の時間、tick の位置、ID、VERSION、FIFO の深さなど）が源に一致することを確かめる。`gf180/tapeout/rtl_r15/run_tests_r14.sh` の spec の群がこれを回す。
- 文の部分と仕様源・RTL が食い違う場合は、仕様源と RTL を正とする。
- 要件の ID（SEQ-01 など）は要件定義の番号である。本書の節との対応は付録 A、用語は付録 B に示す。

**表 0-1 生成の源**

<!-- BEGIN GENERATED sources -->
| 源 | 本書に生成するもの | sha256（先頭 8 桁） |
|---|---|---|
| `gf180/tapeout/rtl_r15/spec/regmap.py` | レジスタ表、命令、サンプルの状態、整合の条件、範囲の上限、過負荷の規則 | 761c9258 |
| `gf180/tapeout/rtl_r15/spec/fsm_spec.py` | シーケンサ、SPI のトランザクション、FIFO の状態遷移表、フレームの時刻、タイマ、SPI の時間 | 9929ddd9 |
| `gf180/tapeout/rtl_r15/spec/wave.py` | タイミング図（WaveDrom、`wave_*.png`） | 040d6f29 |
| `gf180/tapeout/layout/gds/r15/eeg_digital_top.nl.v` | eeg_digital_top（r15m13）の最終のネットリスト：端子の名前、向き、幅 | a8d1c089 |
| `gf180/tapeout/layout/gds/eeg_adc_dig.nl.v` | eeg_adc_dig（f3）の最終のネットリスト：端子の名前、向き、幅 | c39fe2cf |
| `gf180/tapeout/chip/eeg_core.spice` | コアのネットリスト（チップの LVS の比べる相手）：端子の接続先 | a355d362 |
| `gf180/tapeout/rtl_r15/spec/final_spec.py` | 本書の生成と検査（`gen`、`fresh`、`selftest`） | — |

検査の項目：`regmap.py check` 20 項目、`fsm_spec.py check` 39 項目。
<!-- END GENERATED sources -->

## 1. 全体の構成

### 1.1 クロックとフレーム

- 単一のクロック MCLK（32.768 MHz）。1 フレーム ＝ 32 MCLK（1.024 MHz、0.977 µs）、1 ms ＝ 1,024 フレーム。CIC の出力は 1 ms ごと（1,000 SPS）。
- 全てのフリップフロップと記憶の書き込みは、MCLK の立ち上がりで動く（RST-05）。非同期の入力（RESET_N、CS_N、SCLK、MOSI）は 2 段のフリップフロップで同期する。
- 出力の時刻の格子と SEQ の原点は RESET_N の解除とし、START でも SOFT_RESET でも変えない。MCLK と RESET_N を共有するチップの間では、同じ SEQ が同じ時刻を表す（差は同期化による 1 MCLK 以内）。

### 1.2 ブロック

| マクロ | ブロック（モジュール） | 機能 |
|---|---|---|
| eeg_digital_top | SPI のスレーブ（eeg_spi_slave） | モード 0 の SPI を MCLK で再同期して受ける。フレームの解釈、CRC、サンプルの写しと取り出し（第 3 節） |
| | レジスタ（eeg_regs） | レジスタ、シャドウとアクティブ、W1C の旗、命令の保持、範囲と整合の検査（第 2 節） |
| | シーケンサ（eeg_seq） | 状態機械とタイマ。AFE_RST の駆動、反映の時刻、CIC のクリア、格納の許可（第 6 節） |
| | クロック生成（eeg_clkgen） | フレームのサイクル、チョッパ（CHOP、CHOP_OUT、CHOP_BLANK）、tick、CMP_STROBE、TH_CAPTURE、DAC_LOAD、DAC_CLK、CIC の入力の許可（第 4.1 節） |
| | CHOP1（eeg_chop1） | ADC の OTA1 のチョッパ（1〜16 kHz、切） |
| | CIC（eeg_cic3） | sinc³ の間引き、偶数への丸めと飽和（第 5.1 節） |
| | FIFO（eeg_fifo） | サンプルの待ち行列と最新値の写し（第 5.3 節、第 5.4 節） |
| | 過負荷の検出（eeg_ovl） | 量子化器の両端の符号の頻度による検出（第 5.2 節） |
| | RAW の出力（eeg_raw） | 生の符号の直列の出力と、時刻の信号の出力（第 5.5 節） |
| eeg_adc_dig | 符号（eeg_therm2bin） | 量子化器の温度計の出力 TH[30:0] の 1 の数を CODE とする（第 7 節） |
| | DWA（eeg_dwa × 2） | DAC1、DAC2 の素子の選択（第 7 節） |

### 1.3 端子

- 端子の名前、向き、幅は最終のネットリストから、接続先はコアのネットリスト（チップの LVS の比べる相手）から生成する。電源は DVDD と DVSS（マクロの VDD、VSS）。パッドリングとパッドの設定は変えない（PIN-01）。
- パッド（bi_24t）：MCLK、RESET_N、SCLK、CS_N、MOSI、MISO、DRDY_N、RAW_DATA、RAW_CLK の 9 個。RESET_N と CS_N のパッドは引き上げを、SCLK と MOSI のパッドは引き下げを持ち、MISO のパッドはどちらも持たない。DRDY_N、RAW_DATA、RAW_CLK のパッドは常に駆動する出力、MISO のパッドは MISO_OE で駆動する。

**表 1-1 eeg_digital_top（r15m13）の端子**

<!-- BEGIN GENERATED ports_dig -->
| 端子 | 向き | 幅 | 接続先（コアのネットリスト） | 働き |
|---|---|---|---|---|
| MCLK | 入力 | 1 | eeg_adc_dig、パッドリング（MCLK） | 主クロック 32.768 MHz。全てのフリップフロップと記憶はこの立ち上がりで動く（RST-05） |
| RESET_N | 入力 | 1 | パッドリング（RESET_N） | 全体のリセット。非同期で掛け、2 段で同期して解除する。出力の時刻の格子と SEQ の原点（第 9 節） |
| SCLK | 入力 | 1 | パッドリング（SCLK） | SPI のクロック（2 段で同期。第 3.1 節） |
| CS_N | 入力 | 1 | パッドリング（CS_N） | SPI のチップ選択（2 段で同期。チップごとに別の線） |
| MOSI | 入力 | 1 | パッドリング（MOSI） | SPI のデータ入力（2 段で同期） |
| MISO | 出力 | 1 | パッドリング（MISO） | SPI のデータ出力（全てのフレームの先頭バイトで STATUS を返す） |
| MISO_OE | 出力 | 1 | パッドリング（MISO_OE） | MISO の出力の許可。CS_N の Low の同期の 1〜2 MCLK あとに入り、CS_N の立ち上がりで組み合わせ回路により直ちに切れる |
| DRDY_N | 出力 | 1 | パッドリング（DRDY_N） | データの準備（第 3.3 節。常に駆動する出力で、チップごとに別の線） |
| RAW_DATA | 出力 | 1 | パッドリング（RAW_DATA） | 生の符号の出力（DEBUG.RAW_EN）か、DBG_SEL の時刻の信号（第 5.5 節） |
| RAW_CLK | 出力 | 1 | パッドリング（RAW_CLK） | RAW_DATA のクロック（8.192 MHz）か、DBG_SEL の時刻の信号（第 5.5 節） |
| CMP_STROBE | 出力 | 1 | ADC | 量子化器の比較器のストローブ（フレームのサイクル 0） |
| TH_CAPTURE | 出力 | 1 | eeg_adc_dig | TH の取り込みの許可（サイクル 1。eeg_adc_dig が e2 で取り込む） |
| DAC_LOAD | 出力 | 1 | eeg_adc_dig | SEL1／SEL2 の更新の許可（サイクル 2。e3 で変わる） |
| DAC_CLK | 出力 | 1 | ADC | DAC1 の素子のラッチのクロック（e4 で上がり、e5 で下がる） |
| DWA_EN | 出力 | 1 | eeg_adc_dig | DWA の有無（ADC_CFG.DWA_EN のアクティブの写し） |
| ADC_RST_N | 出力 | 1 | eeg_adc_dig | eeg_adc_dig のリセット（RESET_N のみによる。SOFT_RESET では掛けない） |
| CODE[4:0] | 入力 | 5 | eeg_adc_dig | 量子化器の符号 0〜31（eeg_adc_dig のレジスタの出力。e2 で変わる） |
| AFE_RST | 出力 | 1 | ADC、AFE のクロックドライバ | AFE のリセットスイッチと ADC の積分器のリセット。シーケンサのみが駆動する（ANA-02） |
| CHOP | 出力 | 1 | AFE のクロックドライバ | AFE の入力チョッパの相（128 kHz か 64 kHz。e0 の縁） |
| CHOP_OUT | 出力 | 1 | AFE のクロックドライバ | AFE の出力チョッパの相（CHOP_DLY ＝ 0 に固定。CHOP と同じ縁） |
| CHOP_BLANK | 出力 | 1 | AFE のクロックドライバ | 出力チョッパのブランキング（前のフレームのサイクル 31 から BLANK_LEN ＋ 1 サイクル）。ADC_ZERO の間は High |
| CHOP_EN | 出力 | 1 | AFE のクロックドライバ | チョッパの有効（TEST_CTRL.CHOP_STOP の反転。0 で入力と出力のチョッパを相 A に固定） |
| CHOP1 | 出力 | 1 | ADC | ADC の OTA1 のチョッパ（e16 の縁。ADC_CFG.CHOP1_RATE） |
| OFM[9:0] | 出力 | 10 | AFE | オフセット DAC の大きさ M（範囲 0 では 0） |
| OFS | 出力 | 1 | AFE | オフセット DAC の符号 S（範囲 0 では 0） |
| OFEN[3:0] | 出力 | 4 | AFE | オフセット DAC の群の選択（範囲 r で G0〜G(r−1) を入れる温度計の符号。第 2.4 節） |
| CPF_TRIM[3:0] | 出力 | 4 | AFE | 入力インピーダンスの補償容量のトリム |
| AFE_IBIAS[1:0] | 出力 | 2 | バイアス | AFE のバイアス電流（通常の動作は 3） |
| BTRIM_P[1:0] | 出力 | 2 | バイアス | PMOS カスコードのブースタの単位 |
| BTRIM_N[1:0] | 出力 | 2 | バイアス | NMOS カスコードのブースタの単位 |
| TEST_CFG[7:0] | 出力 | 8 | [4:0] 試験用マルチプレクサ；[5] ADC；[7:6] 未接続 | 試験の設定：[3:0] 節点の選択、[4] 試験用マルチプレクサを ATP へ、[5] ADC_ZERO、[7:6] DBG_SEL（マクロの中の選択で、外へは出ない） |
<!-- END GENERATED ports_dig -->

**表 1-2 eeg_adc_dig（f3）の端子**

<!-- BEGIN GENERATED ports_adig -->
| 端子 | 向き | 幅 | 接続先（コアのネットリスト） | 働き |
|---|---|---|---|---|
| MCLK | 入力 | 1 | eeg_digital_top、パッドリング（MCLK） | 主クロック（eeg_digital_top と同じ線） |
| RST_N | 入力 | 1 | eeg_digital_top | リセット（eeg_digital_top の ADC_RST_N。非同期で掛け、この中の 2 段で解除する） |
| TH_CAPTURE | 入力 | 1 | eeg_digital_top | TH の取り込みの許可（サイクル 1） |
| DAC_LOAD | 入力 | 1 | eeg_digital_top | SEL1／SEL2 の更新の許可（サイクル 2） |
| DWA_EN | 入力 | 1 | eeg_digital_top | DWA の有無（DAC_LOAD のサイクルで取る） |
| TH[30:0] | 入力 | 31 | ADC | 量子化器の温度計の出力（e0 のストローブのあと数 ns で確定し、e2 で取り込む。2 周期の経路） |
| CODE[4:0] | 出力 | 5 | eeg_digital_top | 符号 c ＝ TH の 1 の数（e2 で更新。リセットで 15） |
| SEL1[30:0] | 出力 | 31 | ADC | DAC1 の素子の選択（1 ＝ 正の基準。e3 で更新） |
| SEL2[30:0] | 出力 | 31 | ADC | DAC2 の素子の選択（1 ＝ 正の基準。SEL1 と別のポインタで、同じ規則） |
<!-- END GENERATED ports_adig -->

## 2. レジスタ

### 2.1 一覧

- アドレスは 7 ビット（0x00〜0x7F）。区画は、識別と状態 0x00〜0x0F、命令と試験の鍵 0x10〜0x1F、設定 0x20〜0x3F（シャドウ 0x20〜0x2F、そのアクティブの写し 0x30〜0x3F）、データの窓 0x40〜0x4F、タイマとインターフェース 0x50〜0x5F、試験 0x60〜0x7F（試験のレジスタ 0x60〜0x6F、その写し 0x70〜0x7F）とする。
- 未定義のアドレスへの書き込みと、読み出し専用のレジスタへの書き込みは、CRC の検査のあと書かずに ADDR_ERR とする。未定義のアドレスを先頭として読むと 0x00 を返し、そのフレームの中で ADDR_ERR を立てる。連続読み出しの途中で通る未定義のアドレス、データの窓、書き込み専用のレジスタは 0x00 を返し、エラーにしない。
- 1 つのフィールドは 1 つのレジスタに収め、8 ビットを超える値は連続したアドレスに上位から置く。未使用のビットは 0 を返し、その書き込みは無視する。
- シャドウとアクティブ：アナログに効く設定（反映の欄が一括反映のもの）は、シャドウ（書き込み先）とアクティブ（START、APPLY、APPLY_NR の tick で一括して写した値）の二重とする。アクティブはアドレス ＋ 0x10 で読める（読み出し専用）。端子の値は、アクティブから次の規則で決まる（`regmap.pins_from_active`）。
  - 範囲 0 では OFM と OFS を 0 とし、OFEN は範囲の温度計の符号とする（第 2.4 節）。
  - 範囲 1 以上では CHOP_BLANK の長さを 15 とする。
  - ADC_ZERO の間は CHOP_BLANK を High に保つ。
  - CHOP_EN は CHOP_STOP の反転とする。
- 試験の設定（TEST_MUX、TEST_CTRL）の切り替えも一括反映であり、START、APPLY、IDLE／WARMUP の APPLY_NR で反映し、AFE の動作中は APPLY の再整定を伴う（SEQ-10、TST-02）。
- 試験の鍵（REG-08）：0x60〜0x62 は、TEST_KEY に 0x3C を書いたあとだけ書ける。鍵なしの書き込みは ADDR_ERR として書かない。TEST_KEY に 0x00 を書くと施錠し、0x3C と 0x00 以外の値は施錠して CMD_ERR とする。施錠は書き込みを拒むのみで値を戻さない。反映していない試験のシャドウは次の反映で端子に出て、即時の DEBUG（RAW_EN、DBG_SEL）は施錠のあとも効き続ける。TEST_KEY は 0x00 と読め、施錠の状態は読めない。
- 既定値は、リセットの解除の直後の値であり、推奨の動作値とする（AFE_IBIAS 3、BOOST_TRIM 4/2、BLANK 7、CHOP_FAST 1、CHOP1 4 kHz、DWA_EN 1。REG-05）。STATUS の既定値は、リセット直後の値（ALERT ＝ 1、AFE_RST ＝ 1）を示す。

**表 2-1 レジスタ**

<!-- BEGIN GENERATED reg_summary -->
| アドレス | 名前 | 種別 | 試験の鍵 | 既定値 | 内容 |
|---|---|---|---|---|---|
| 0x00 | ID | RO | — | 0xE6 | 識別 |
| 0x01 | VERSION | RO | — | 0x11 | 版 |
| 0x02 | CAPS | RO | — | 0x18 | 機能 |
| 0x03 | STATUS | RO | — | 0xA1 | 状態（フレームの先頭バイトで MISO から返す値と同じ） |
| 0x04 | STATE | RO | — | 0x00 | シーケンサの状態 |
| 0x05 | FIFO_LEVEL | RO | — | 0x00 | FIFO の占有数 |
| 0x06 | ERR | W1C | — | 0x01 | エラー（W1C） |
| 0x07 | DFLAG | W1C | — | 0x00 | データのフラグ（W1C） |
| 0x08 | ALERT_MASK | RW | — | 0xFF | ALERT のマスク |
| 0x09 | ALERT_MASK_D | RW | — | 0x03 | ALERT のマスク（データ） |
| 0x0A | ODR_H | RO | — | 0x03 | 出力データレート |
| 0x0B | ODR_L | RO | — | 0xE8 | 出力データレート |
| 0x0C | FORMAT | RO | — | 0x05 | 形式 |
| 0x0D | CFG_GEN | RO | — | 0x00 | 設定の世代 |
| 0x0E | DROP_CNT | RO | — | 0x00 | 取りこぼしの数 |
| 0x10 | COMMAND | WO | — | — | 命令 |
| 0x11 | TEST_KEY | WO | — | — | 試験の鍵 |
| 0x20（写し 0x30） | OFF_M_H | RW | — | 0x00 | オフセット DAC（上位） |
| 0x21（写し 0x31） | OFF_M_L | RW | — | 0x00 | オフセット DAC（下位） |
| 0x22（写し 0x32） | OFF_CTRL | RW | — | 0x00 | オフセット DAC（符号と範囲） |
| 0x23（写し 0x33） | AFE_IBIAS | RW | — | 0x03 | AFE のバイアス |
| 0x24（写し 0x34） | CPF_TRIM | RW | — | 0x08 | 補償容量のトリム |
| 0x25（写し 0x35） | BOOST_TRIM | RW | — | 0x01 | ブースタのトリム（typical 4/2） |
| 0x26（写し 0x36） | CHOP_CFG | RW | — | 0x01 | AFE のチョッパ |
| 0x27（写し 0x37） | ADC_CFG | RW | — | 0x13 | ADC の設定 |
| 0x28（写し 0x38） | BLANK | RW | — | 0x07 | ブランキング |
| 0x40 | SAMPLE | RO | — | — | サンプル |
| 0x4F | LATEST | RO | — | 0x00 | 最新値 |
| 0x50 | T_WARM | RW | — | 0x05 | タイマ |
| 0x51 | T_ELEC | RW | — | 0x00 | タイマ |
| 0x52 | T_REC | RW | — | 0x20 | タイマ |
| 0x53 | T_PRE | RW | — | 0x03 | タイマ |
| 0x54 | T_RST | RW | — | 0x0D | タイマ |
| 0x55 | IF_CFG | RW | — | 0x00 | インターフェース |
| 0x60（写し 0x70） | TEST_MUX | RW | 要 | 0x00 | 試験用マルチプレクサ |
| 0x61（写し 0x71） | TEST_CTRL | RW | 要 | 0x00 | 試験の制御 |
| 0x62 | DEBUG | RW | 要 | 0x00 | デバッグの出力 |
<!-- END GENERATED reg_summary -->

### 2.2 フィールド

- 反映の欄の意味：
  - 一括反映：シャドウに書き、START、APPLY、APPLY_NR の tick でアクティブへ写す。
  - 即時：書いた時点で効く。アナログには効かない（DEBUG の DBG_SEL と RAW_EN は RAW のパッドのみに効く）。タイマは、その待ちの開始時に取り込む（第 4.2 節）。
  - 命令：次の tick で処理する。
  - W1C：1 を書いたビットを消す。同じサイクルの発生は消去に勝つ。
- 合法な値の外の書き込みは、書かずに RANGE_ERR とする（黙って値を変えない。REG-06）。BLANK_LEN ＝ 0、最小値の未満のタイマ、範囲 5〜7、CHOP1_RATE 6、7 がこれに当たる。AFE_IBIAS の 0〜2 は評価用で、拒否しない。

**表 2-2 フィールド**

<!-- BEGIN GENERATED reg_fields -->
| レジスタ | ビット | フィールド | 既定値 | 合法な値 | 反映 | アナログの端子 | 内容 |
|---|---|---|---|---|---|---|---|
| ID | [7:0] | ID | 230 | 230 | 読み出し専用 | — | チップの識別（0xE6） |
| VERSION | [7:0] | VERSION | 17 | 17 | 読み出し専用 | — | 制御の版（0x11 ＝ r15：0x10 に最新値の窓、設定の世代、取りこぼしの数を加えた版） |
| CAPS | [3:0] | FIFO_DEPTH | 8 | 4、8 | 読み出し専用 | — | FIFO の深さ（合成で決める。4 または 8） |
| CAPS | [4] | CRC | 1 | 1 | 読み出し専用 | — | CRC を持つ（1） |
| STATUS | [7] | MARK1 | 1 | 1 | 読み出し専用 | — | 固定の 1（MISO の無応答と区別） |
| STATUS | [6] | MARK0 | 0 | 0 | 読み出し専用 | — | 固定の 0 |
| STATUS | [5] | ALERT | 1 | 0、1 | 読み出し専用 | — | マスクしないエラー（ERR ∧ ALERT_MASK）かデータのフラグ（DFLAG ∧ ALERT_MASK_D）がある（リセット直後は RESET_FLAG で 1） |
| STATUS | [4] | CMD_PENDING | 0 | 0、1 | 読み出し専用 | — | 命令が tick での処理を待っている |
| STATUS | [3] | READY | 0 | 0、1 | 読み出し専用 | — | 状態が RUN |
| STATUS | [2] | DATA | 0 | 0、1 | 読み出し専用 | — | FIFO が空でない |
| STATUS | [1] | OVL_NOW | 0 | 0、1 | 読み出し専用 | — | 過負荷を検出中（直近 32 フレームに両端の符号が 4 個以上） |
| STATUS | [0] | AFE_RST | 1 | 0、1 | 読み出し専用 | — | AFE_RST の出力の現在値 |
| STATE | [3:0] | STATE | 0 | 0〜8 | 読み出し専用 | — | シーケンサの状態（0 IDLE、1 WARMUP、2 RECOVER、3 WAIT_E、4 ALIGN、5 FILL、6 RUN、7 PRE、8 PULSE） |
| FIFO_LEVEL | [3:0] | LEVEL | 0 | 0〜8 | 読み出し専用 | — | FIFO のサンプルの数 |
| ERR | [7] | CMD_ERR | 0 | 0、1 | W1C | — | 未定義の命令コード、または TEST_KEY への 0x3C と 0x00 以外の値 |
| ERR | [6] | STATE_ERR | 0 | 0、1 | W1C | — | その状態で受け付けない命令、未処理の命令への上書き、または未処理の命令がある間のシャドウとタイマへの書き込み（SOFT_RESET は常に受け付ける）、シーケンサの不正な状態の値（直ちに IDLE へ。NFR-05） |
| ERR | [5] | CFG_ERR | 0 | 0、1 | W1C | — | 整合しない設定（cfg_ok でない）での START、APPLY、APPLY_NR、または AFE の動作中の nr_ok でない APPLY_NR |
| ERR | [4] | RANGE_ERR | 0 | 0、1 | W1C | — | 範囲外の値の書き込み（書かない） |
| ERR | [3] | ADDR_ERR | 0 | 0、1 | W1C | — | 未定義のアドレス、読み出し専用への書き込み、鍵なしの試験のレジスタへの書き込み |
| ERR | [2] | CRC_ERR | 0 | 0、1 | W1C | — | 書き込みの CRC の不一致（書かない） |
| ERR | [1] | FRAME_ERR | 0 | 0、1 | W1C | — | バイトの途中の CS_N、不完全または過長な書き込み、完了したフレーム（書き込み、CRC 付きの読み出し、8 バイトのサンプル）のあとのビット、CRC 有効時の CRC のバイトのない読み出し（先頭バイトだけのフレームを除く）と 8 バイトでないサンプル、フレームの中（CS_N の立ち上がりの時点）の SPI の状態機械の不正な状態の値（何も確定しない。フレームの間の不正な値は次の CS_N の立ち下がりで先頭バイトの状態に戻り、旗は立たない。NFR-05） |
| ERR | [0] | RESET_FLAG | 1 | 0、1 | W1C | — | リセットが起きた（既定値 1） |
| DFLAG | [1] | OVL | 0 | 0、1 | W1C | — | FILL または RUN の間に、過負荷の検出の成り立つ両端の符号があった（検出の窓の尾だけでは立たない） |
| DFLAG | [0] | OVERRUN | 0 | 0、1 | W1C | — | FIFO が満杯でサンプルを捨てた |
| ALERT_MASK | [7:0] | ALERT_MASK | 255 | 0〜255 | 即時 | — | ERR のビットごとに ALERT に含める（1） |
| ALERT_MASK_D | [1:0] | ALERT_MASK_D | 3 | 0〜3 | 即時 | — | DFLAG のビットごとに ALERT に含める（1）。ホスト手順は 0x00 とする（要件 5.4 の手順 3） |
| ODR_H | [7:0] | ODR_H | 3 | 3 | 読み出し専用 | — | 出力データレート 1000 SPS の上位 |
| ODR_L | [7:0] | ODR_L | 232 | 232 | 読み出し専用 | — | 同下位 |
| FORMAT | [3:0] | QBITS | 5 | 5 | 読み出し専用 | — | 量子化器のビット数 |
| CFG_GEN | [7:0] | CFG_GEN | 0 | 0〜255 | 読み出し専用 | — | 設定の世代（START、APPLY、APPLY_NR がアクティブの写しを入れるごとに 1 進む。255 の次は 0。リセットで 0） |
| DROP_CNT | [7:0] | DROP_CNT | 0 | 0〜255 | 読み出し専用 | — | FIFO が満杯で失ったサンプルの数（255 で止まる。DFLAG の OVERRUN を 1 の書き込みで消すと 0。同じサイクルの取りこぼしは消去に勝ち 1。リセットで 0） |
| COMMAND | [7:0] | CMD | 0 | — | 命令 | — | 命令コード（第 2.3 節）。次の tick で処理 |
| TEST_KEY | [7:0] | KEY | 0 | — | 即時 | — | 0x3C で試験のレジスタを解錠、0x00 で施錠。その他の値は施錠し、CMD_ERR（書き込みの確定の時点で効く） |
| OFF_M_H | [1:0] | M_H | 0 | 0〜3 | 一括反映 | OFM[9:8] | オフセット DAC の大きさ M[9:8] |
| OFF_M_L | [7:0] | M_L | 0 | 0〜255 | 一括反映 | OFM[7:0] | M[7:0] |
| OFF_CTRL | [4] | SIGN | 0 | 0、1 | 一括反映 | OFS | 符号 S（打ち消す量は (1 − 2 S) × M × 公称 0.311 mV。実測の 1 段は増幅器の入力で約 0.301 mV） |
| OFF_CTRL | [2:0] | RANGE | 0 | 0〜4 | 一括反映 | OFEN[3:0] | 範囲（0 切、1〜4 で公称 ±39／79／159／318 mV（範囲 4 は実測で約 ±308 mV）。5〜7 は RANGE_ERR） |
| AFE_IBIAS | [1:0] | AFE_IBIAS | 3 | 0〜3 | 一括反映 | AFE_IBIAS[1:0] | AFE のバイアス電流（通常の動作は 3。0〜2 は評価用で性能を保証しない。書き込みは拒否しない） |
| CPF_TRIM | [3:0] | CPF_TRIM | 8 | 0〜15 | 一括反映 | CPF_TRIM[3:0] | 入力インピーダンスの補償容量のトリム |
| BOOST_TRIM | [5:4] | BTRIM_N | 0 | 0〜3 | 一括反映 | BTRIM_N[1:0] | NMOS カスコードのブースタ（00 ＝ 2 単位 … 11 ＝ 8 単位。既定 2） |
| BOOST_TRIM | [1:0] | BTRIM_P | 1 | 0〜3 | 一括反映 | BTRIM_P[1:0] | PMOS カスコードのブースタ（既定 01 ＝ 4 単位） |
| CHOP_CFG | [0] | CHOP_FAST | 1 | 0、1 | 一括反映 | CHOP／CHOP_OUT／CHOP_BLANK の速さ | AFE のチョッパ（1 ＝ 128 kHz、0 ＝ 64 kHz） |
| ADC_CFG | [4] | DWA_EN | 1 | 0、1 | 一括反映 | DWA_EN | DAC1／DAC2 の DWA |
| ADC_CFG | [2:0] | CHOP1_RATE | 3 | 0〜5 | 一括反映 | CHOP1 | OTA1 のチョッパ（0 切、1〜5 で 1／2／4／8／16 kHz。6、7 は RANGE_ERR） |
| BLANK | [3:0] | BLANK_LEN | 7 | 1〜15 | 一括反映 | CHOP_BLANK の幅 | 出力チョッパのブランキング（MCLK。0 は RANGE_ERR。範囲 1 以上では 15 として出す） |
| SAMPLE | [7:0] | SAMPLE | 0 | — | 読み出し専用 | — | サンプルの窓（先頭のアドレスとしてのみ。先頭バイトのあとの 7 バイト、フレームは 8 バイト。第 3.2 節、第 3.4 節） |
| LATEST | [7:0] | LATEST | 0 | — | 読み出し専用 | — | 最新値の窓（r15。先頭のアドレスとしてのみ。サンプルの窓と同じ 8 バイトの形式で、最後の出力のサンプル（FIFO が満杯で落ちたものを含む）を返し、取り出さない。START、APPLY、APPLY_NR、FLUSH、リセットで空の語に戻る） |
| T_WARM | [7:0] | T_WARM | 5 | 5〜255 | 即時 | — | WARMUP（ms） |
| T_ELEC | [7:0] | T_ELEC | 0 | 0〜255 | 即時 | — | WAIT_E（ms。0 で WAIT_E を通らない） |
| T_REC | [7:0] | T_REC | 32 | 29〜255 | 即時 | — | RECOVER（7.8125 µs 単位。既定 32 ＝ 250 µs） |
| T_PRE | [7:0] | T_PRE | 3 | 3〜255 | 即時 | — | PRE（7.8125 µs 単位。既定 3 ＝ 23.4 µs） |
| T_RST | [7:0] | T_RST | 13 | 13〜255 | 即時 | — | PULSE（7.8125 µs 単位。既定 13 ＝ 101.6 µs） |
| IF_CFG | [1] | DRDY_MODE | 0 | 0、1 | 即時 | — | DRDY_N（0 ＝ FIFO が空でない間 Low のレベル、1 ＝ 格納ごとに 128 MCLK（4 フレーム、3.906 µs）の Low のパルス。満杯で捨てた出力ではパルスなし） |
| IF_CFG | [0] | CRC_EN | 0 | 0、1 | 即時 | — | 書き込みと読み出しの CRC |
| TEST_MUX | [4] | ATP_EN | 0 | 0、1 | 一括反映 | TEST_CFG[4] | 試験用マルチプレクサを ATP へ |
| TEST_MUX | [3:0] | ATP_SEL | 0 | 0〜15 | 一括反映 | TEST_CFG[3:0] | 節点の選択（0 AVSS … 15 ADC O2N） |
| TEST_CTRL | [1] | CHOP_STOP | 0 | 0、1 | 一括反映 | CHOP_EN | 1 で CHOP_EN ＝ 0（入力と出力のチョッパを相 A に固定し、AFE はチョップされずに動く。CHOP、CHOP_OUT、CHOP_BLANK の端子は動き続ける：第 4.1 節、ANA-03） |
| TEST_CTRL | [0] | ADC_ZERO | 0 | 0、1 | 一括反映 | TEST_CFG[5] | ADC の入力の短絡と CHOP_BLANK の保持 |
| DEBUG | [2:1] | DBG_SEL | 0 | 0〜3 | 即時 | TEST_CFG[7:6] | RAW のパッドに時刻の信号（RAW_EN ＝ 0 のとき） |
| DEBUG | [0] | RAW_EN | 0 | 0、1 | 即時 | RAW_DATA／RAW_CLK | 生の符号の出力 |
<!-- END GENERATED reg_fields -->

### 2.3 命令コード

- 命令は COMMAND（0x10）へ書き、1 個まで保持して次の tick で処理する。未処理の命令の有無は STATUS の CMD_PENDING で示す。
- 未処理の命令がある間の、定義済みの命令（SOFT_RESET を除く）の書き込みは受け付けず、STATE_ERR とする。同じ間のシャドウ（一括反映の対象：0x20〜0x28、0x60、0x61）とタイマ（0x50〜0x54）への書き込みも、書かずに STATE_ERR とする（`regmap.guarded_addrs`。命令とその tick の間に書き込みが入らない）。
- SOFT_RESET は未処理の命令があっても受け付け、書き込みの確定（CS_N の立ち上がり）で直ちにリセットする。未定義のコードは、未処理の命令の有無によらず CMD_ERR とする。
- 受け付けない状態での命令は状態を変えず、STATE_ERR とする（IDLE の STOP は受け付けて何もしない）。
- IDLE と WARMUP の APPLY はパルスなしで、FIFO を空にしない。AFE の動作中（RECOVER〜RUN）の APPLY はパルス付きで、FIFO を空にする。
- 命令の tick で読むタイマは、START の T_WARM、APPLY の T_PRE、APPLY_NR の T_ELEC、WARMUP の APPLY と APPLY_NR の T_WARM（数え直し）である。ほかのタイマは、各待ちの始まり（その待ちの状態に入る縁）で読む。走っている待ちの長さは、書き込みで変わらない。ホストはタイマを IDLE か RUN でのみ書く。
- 命令のコードと試験の鍵は、互いに、また 0x00、0xFF と 2 ビット以上異なる（1 ビットの誤りで別の命令にならない）。

**表 2-3 命令**

<!-- BEGIN GENERATED commands -->
| 命令 | コード | 受け付ける状態（fsm_spec の状態遷移表） |
|---|---|---|
| START | 0x11 | IDLE |
| STOP | 0x22 | IDLE（何もしない）、WARMUP、RECOVER、WAIT_E、ALIGN、FILL、RUN、PRE、PULSE |
| APPLY | 0x33 | IDLE、WARMUP、RECOVER、WAIT_E、ALIGN、FILL、RUN |
| APPLY_NR | 0x44 | IDLE、WARMUP、RECOVER、WAIT_E、ALIGN、FILL、RUN |
| FLUSH | 0x55 | IDLE、WARMUP、RECOVER、WAIT_E、ALIGN、FILL、RUN、PRE、PULSE |
| SOFT_RESET | 0xA5 | 全て（未処理の命令があっても受け付け、CS_N の立ち上がりで直ちにリセット） |
| （試験の鍵） | 0x3C（TEST_KEY へ。0x00 で施錠、その他の値は施錠して CMD_ERR） | — |
<!-- END GENERATED commands -->

### 2.4 整合の条件

- cfg_ok（START、APPLY、APPLY_NR で検査。SEQ-08）：シャドウの M が、シャドウの範囲の上限以下であること。範囲 0（切）では M と S を見ない。不整合なら命令を受け付けず CFG_ERR とし、アクティブを変えない（範囲を下げたあとの M の超過を含む）。
- nr_ok（AFE の動作中の APPLY_NR で検査。SEQ-15）：シャドウとアクティブの違いが、符号付きの値 (1 − 2 S) × M の ±1 段以内であり、範囲とその他の一括反映の設定が全て同じであること。変化なし、M ＝ 0 の符号のみの変化、0 をまたぐ ±1 段（M 0 ↔ 1）、M[9:4] の変わる 1 段は受け付ける。符号だけの反転（＋1 → −1）は 2 段の変化であり、受け付けない。
- 範囲（`regmap.RANGE_MAX_M`、`ofen_of_range`。DAC の群は G0 ＝ M0〜M6、G1〜G3 ＝ M7〜M9）：

**表 2-4 オフセット DAC の範囲**

<!-- BEGIN GENERATED ranges -->
| 範囲（OFF_CTRL.RANGE） | M の上限 | OFEN[3:0] | 公称の打ち消す幅 | CHOP_BLANK の幅 |
|---|---|---|---|---|
| 0（切） | — （M と S を見ない。OFM、OFS は 0） | 0000 | — | BLANK_LEN |
| 1 | 127 | 0001 | ±39 mV | 15 MCLK |
| 2 | 255 | 0011 | ±79 mV | 15 MCLK |
| 3 | 511 | 0111 | ±159 mV | 15 MCLK |
| 4 | 1023 | 1111 | ±318 mV | 15 MCLK |
<!-- END GENERATED ranges -->

- 実測の 1 段は、増幅器の入力で約 0.301 mV（電極の抵抗 R_e では × (1 ＋ R_e ／ R_sc)、R_sc は約 5.6 kΩ。いずれも 128 kHz の評価値）であり、範囲 4 で打ち消せるのは約 ±308 mV である。

## 3. SPI

### 3.1 電気的な条件とタイミング

- モード 0（CPOL ＝ 0、CPHA ＝ 0）、MSB 先頭。MOSI は SCLK の立ち上がりで取り込み、MISO は立ち下がりのあとで変える（SPI-01）。
- SCLK は 2 MHz 以下。SCLK の High は 4 MCLK（122 ns）以上、SCLK の Low は 5 MCLK（153 ns）以上とする。MISO は SCLK の立ち下がりから、同期化と取り込み（最大 3 MCLK）とパッドの遅れ（約 15 ns）のあとに変わる。Low を 5 MCLK 以上とすることで、ホストの取り込みまでに 1 MCLK 以上の余裕が残る。
- CS_N の立ち下がりから最初の SCLK の立ち上がりまでは 5 MCLK（153 ns）以上（推奨 1 µs）。最後の SCLK の立ち下がりから CS_N の立ち上がりまでは 3 MCLK 以上。CS_N の High は 4 MCLK 以上。
- SOFT_RESET のフレームのあとは、CS_N の High を 1 µs 以上とする（SPI も 5 MCLK の間リセットされる）。RESET_N が Low の間と、High にしてから 10 MCLK 以上は、CS_N を High に保つ。守られない場合でも、リセットの解除のときに走っていたフレームは、その CS_N の立ち上がりまで無視する（MISO を駆動せず、何も確定しない。RST-01）。
- CS_N の変化と SCLK の変化は、同じ MCLK のサイクルに重ならない（上の条件で保証される。SPI-11）。CS_N はフレームの間 Low を保ち、跳ねを作らない。約 1 MCLK 以上の High は、フレームを二つに分ける。
- MISO_OE は、CS_N の Low の同期の 1〜2 MCLK あとに入り、CS_N の立ち上がりで組み合わせ回路により直ちに切れる。MISO_OE の入った最初の 1 MCLK は 0x00 を出すので、全てのフレームの始まりに約 30.5 ns の Low が現れる（ホストの最初の SCLK の縁には影響しない）。
- 他のチップのフレームの間は、このチップの CS_N は High のまま SCLK と MOSI が動く。CS_N を重ねず（Low の CS_N は常に一つ）、どのフレームも上の条件を守れば、他のチップのフレームはこのチップの状態、確定、取り出し、旗、MISO_OE を動かさない。

### 3.2 フレーム

- 先頭バイト（MOSI）：bit 7 ＝ R/W（1 ＝ 読み出し）、bit 6:0 ＝ アドレス（SPI-02）。
- 先頭バイトの間、MISO は STATUS（0x03 と同じ値）を返す（SPI-03）。値は、SPI が CS_N の立ち下がりを取ったサイクル（立ち下がりから 2〜3 MCLK）の値である。bit 7 ＝ 1、bit 6 ＝ 0 は固定で、MISO の無応答（0x00、0xFF）と区別できる。
- 書き込み：先頭バイト ＋ データ 1 バイト（CRC 有効時は ＋ CRC 1 バイト）の固定長（SPI-04）。
  - CS_N の立ち上がりで、長さが正しく CRC が一致する場合（CRC 無効時は長さのみ）に限り確定する。
  - 先頭バイトのあとの MISO は全て 0x00（CRC の位置を含む）。
  - 長さの誤りとバイトの途中の CS_N は FRAME_ERR、CRC の不一致は CRC_ERR とし、どちらも書かない。
- 読み出し（CRC 無効）：先頭バイトのあと、そのアドレスと次のアドレス以降のデータを続けて返す（自動加算。0x7F の次は 0x00）。バイトの区切りで止めた読み出しはエラーにしない。
- 読み出し（CRC 有効）：先頭バイト ＋ データ 1 バイト ＋ CRC 1 バイトの固定長。データのバイトのあと CRC の前で止めた読み出しは FRAME_ERR とする（先頭バイトだけのフレームは合法）。
- 読み出しのデータの各バイトは、そのバイトを MISO に載せるサイクル（先頭バイトか前のバイトの最後のビットのあとの SCLK の立ち下がりを同期したサイクル）のレジスタの値を写す。
- 読み出しとサンプルの先頭バイト以降の MOSI は 0x00 とする（0xFF で詰めない）。CRC 無効で読むときは 3 バイト以上とする（2 バイトの読み出しの R/W の化けは、0x00 の合法な書き込みとして確定しうる）。
- サンプル（SPI-07）：先頭のアドレス 0x40（先頭バイト 0xC0）で 8 バイト（STATUS、サンプルの状態、SEQ 2 バイト、DATA 3 バイト、CRC）。
  - FIFO の先頭（空なら空の語）は、SPI が先頭バイトの 8 番目の SCLK の立ち上がりを取ったサイクルの値を写す。
  - ちょうど 8 バイトの読み出しで、写した語が格納されたサンプルであり、その時点まで FIFO の先頭のままである場合に限り、CS_N の立ち上がりで FIFO から取り出す。
  - 短い読み出しでは取り出さず、読み直せる。CRC 有効時は、8 バイトでないサンプルの読み出しを FRAME_ERR とする。
  - 読み出しの途中に FLUSH、START、APPLY（パルス付き）で FIFO が空にされた語は、取り出さない。読み出しの途中に格納されたサンプルは、次の読み出しで得られる。
- 最新値：先頭のアドレス 0x4F（先頭バイト 0xCF）で、サンプルと同じ 8 バイトの形式（第 5.4 節）。FIFO から取り出さない。
- STATUS だけを見るには、定義済みのレジスタ（例：0x83、STATUS）の読み出しの、先頭バイトだけのフレームとする（エラーにならない）。先頭バイトの STATUS は CRC で守られないので、判断に使う値は CRC 付きの読み出しで読む（第 10 節）。
- クロックのない空のフレーム（CS_N の Low のみ）はエラーにしない。完了したフレーム（書き込み、CRC 付きの読み出し、8 バイトのサンプル）のあとのビットと、バイトの途中の CS_N の立ち上がりは FRAME_ERR とする。
- 8 バイトのサンプルの CRC が合わないときは、CS_N を上げる前に SCLK を 1 バイト分（8 回）余分に入れる。過長なフレームの FRAME_ERR となって取り出されず、同じサンプルを読み直せる。

### 3.3 DRDY_N

- レベル（IF_CFG.DRDY_MODE ＝ 0、既定）：FIFO が空でない間 Low（DAT-04）。最後のサンプルを取り出した読み出しの CS_N の立ち上がりの 4.25〜5.0 MCLK あと（端子ではパッドの遅れ約 15 ns を加える）に High に戻る。その間に読むと空の語が返る。その時刻が次の格納の直前なら、High は 1〜2 MCLK しか続かないか、現れない。ホストは縁でなくレベルで読む。
- パルス（DRDY_MODE ＝ 1）：格納の MCLK から 128 MCLK（4 フレーム、3.906 µs）の Low。FIFO の中身によらない。格納は 1 ms に 1 回であり、パルスは重ならない。満杯で捨てた出力ではパルスを出さない。
- DRDY_N のパッドは、どちらの設定でも 1 個のレジスタの出力である。SOFT_RESET の確定のサイクルでは High とする。確定の 2 MCLK 以上前の格納では 1 MCLK 以上の Low が出うるので、ホストは SOFT_RESET の確認まで DRDY_N を見ない。

### 3.4 サンプルの状態のバイト

- サンプルのフレームのバイトの順：STATUS、サンプルの状態、SEQ[15:8]、SEQ[7:0]、DATA[23:16]、DATA[15:8]、DATA[7:0]、CRC。上位のバイトが先で、DATA は 24 ビットの 2 の補数（DAT-06）。
- SEQ は 16 ビットで、RESET_N の解除からの出力の時刻の番号（DAT-03）。全ての状態で（SOFT_RESET の間も）加算し、START でも SOFT_RESET でも変えない。格納しない出力も数えるので、欠けた数が分かる。65,536 個（65.536 s）ごとに 0 に戻る。
- 空の FIFO の読み出しでは VALID ＝ 0、SEQ ＝ 0、DATA ＝ 0 で、CRC は正しい。空の語の OVERRUN は DFLAG.OVERRUN、OVL はその時点の OVL_NOW、CHANGED は 0、ERR はその時点の ALERT である（「その時点」は語を写すサイクル）。
- 格納したサンプルの OVERRUN と ERR は、格納のサイクル（FIFO に書く MCLK の縁で終わるサイクル）の値である。

**表 3-1 サンプルの状態のバイト**

<!-- BEGIN GENERATED sample_status -->
| ビット | 名前 | 内容 |
|---|---|---|
| 7 | VALID | 格納したサンプル（空の FIFO の読み出しでは 0） |
| 6 | OVERRUN | 格納の時点で DFLAG.OVERRUN が立っていた |
| 5 | OVL | この出力の窓（sinc³ の 3 ms：この出力と直前の 2 個の出力の間隔）のいずれかに、過負荷の検出の成り立つ両端の符号があった |
| 4 | CHANGED | APPLY_NR の反映をまたぐ窓と電極の整定（反映の直後の 3 ＋ T_ELEC 個。残りのほうが長ければその長さ。RUN を出ると残りは取り消す） |
| 3 | ERR | 格納の時点で ALERT が立っていた |
| 2 | 0 | 0 |
| 1 | 0 | 0 |
| 0 | 0 | 0 |
<!-- END GENERATED sample_status -->

### 3.5 CRC とエラーの旗

- CRC（SPI-05）：CRC-8、多項式 0x07、初期値 0、反転なし、最後の XOR なし（CRC-8/SMBUS）。IF_CFG.CRC_EN で有効とする（既定は無効）。範囲は次のとおり。
  - 書き込み：受け取った先頭バイトとデータ。
  - CRC 付きの読み出し：受け取った先頭バイトと送ったデータ。
  - サンプルと最新値：先頭バイト（0xC0、0xCF）とそのあとの 6 バイト。全て 0 の応答（駆動されない MISO など）は、CRC の合う空の語とならない。
- ERR（W1C。FLG-02）：CMD_ERR、STATE_ERR、CFG_ERR、RANGE_ERR、ADDR_ERR、CRC_ERR、FRAME_ERR、RESET_FLAG。RESET_FLAG の既定値は 1 で、どのリセットのあとも立つ（RST-03）。DFLAG（W1C）：OVL、OVERRUN。
- ALERT：(ERR ∧ ALERT_MASK) と (DFLAG ∧ ALERT_MASK_D) のいずれかが 0 でないこと（FLG-03）。STATUS の bit 5 と、格納するサンプルの状態の ERR に示す。ALERT のピンはない。
- 旗の立つ時刻：旗は源の信号のサイクルの終わりの縁で立ち、源と旗の間にレジスタを置かない。どの立ちも、同じサイクルの W1C に勝つ。
  - 書き込みの確定とその拒否（ADDR_ERR、STATE_ERR、RANGE_ERR、CMD_ERR）、フレームの終わりの FRAME_ERR と CRC_ERR：CS_N の端子の立ち上がりから 3〜4 MCLK。
  - 読み出しの先頭バイトの未定義のアドレスの ADDR_ERR：SPI が先頭バイトを取ったサイクルの終わりの縁の 2 MCLK あと。
  - シーケンサの拒む命令の STATE_ERR と CFG_ERR：その命令を取る tick の縁 e25（CMD_PENDING が 0 になる縁）。不正な状態の値の STATE_ERR は IDLE へ戻る縁。
  - DFLAG の OVERRUN：満杯の FIFO への格納の縁の 1 MCLK あと。OVL：FILL と RUN の過負荷の印のサイクルの終わりの縁。

### 3.6 SPI のトランザクションの状態機械

- `fsm_spec.py` の SPI の表（状態 11、イベント 4）。RTL は tb_spi のフレームの全てで、この表の参照モデルと照合されている（第 13 節）。

<!-- BEGIN GENERATED spi_mermaid -->
```mermaid
stateDiagram-v2
    %% SPI transaction (generated by gf180/tapeout/rtl/spec/fsm_spec.py; do not edit by hand)
    [*] --> IDLE
    IDLE
    state FRAME {
        [*] --> HDR
        HDR
        RREG
        RREG : RREG
        RREG : BYTE [!crc_en] / addr_inc, load_data
        RCRC
        RDONE
        RSMP
        RSMP : RSMP
        RSMP : BYTE [!last] / next_byte
        SDONE
        WDAT
        WCRC
        WDONE
        OVF
        RDONE --> OVF : BIT
        SDONE --> OVF : BIT
        WDONE --> OVF : BIT
        HDR --> RSMP : BYTE [rw & smp] / snapshot
        HDR --> RREG : BYTE [rw & !smp & addr_ok] / load_data<br/>BYTE [rw & !addr_ok] / ADDR_ERR, load_zero
        HDR --> WDAT : BYTE [!rw] / latch_addr
        RREG --> RCRC : BYTE [crc_en] / load_crc
        RCRC --> RDONE : BYTE
        RSMP --> SDONE : BYTE [last]
        WDAT --> WCRC : BYTE [crc_en] / latch_data
        WDAT --> WDONE : BYTE [!crc_en] / latch_data
        WCRC --> WDONE : BYTE / latch_crc
    }
    IDLE --> FRAME : CSF / load_status
    FRAME --> IDLE : CSR / commit, pop or error (see the table)
```
<!-- END GENERATED spi_mermaid -->

**表 3-2 SPI の状態**

<!-- BEGIN GENERATED spi_states -->
| 状態 | 意味 | 上位の状態 |
|---|---|---|
| IDLE | CS_N = 1。MISO は高インピーダンス | — |
| HDR | 先頭バイト。MOSI は R/W とアドレス、MISO は STATUS | FRAME |
| RREG | レジスタの読み出し（CRC 無効時はアドレスを自動加算して連続） | FRAME |
| RCRC | CRC 有効時、データ 1 バイトのあとの CRC | FRAME |
| RDONE | CRC 付きの読み出しの完了 | FRAME |
| RSMP | サンプルの窓の読み出し（先頭バイトのあとの 7 バイト：サンプルの状態、SEQ 2、DATA 3、CRC（先頭バイト 0xC0 と 6 バイトの CRC-8）。フレームは 8 バイト） | FRAME |
| SDONE | サンプルの 8 バイト（先頭バイトと 7 バイト）の完了（CS_N の立ち上がりで FIFO から取り出す） | FRAME |
| WDAT | 書き込みのデータ 1 バイト | FRAME |
| WCRC | CRC 有効時の CRC の受信 | FRAME |
| WDONE | 書き込みのフレームの完了（CS_N の立ち上がりで確定） | FRAME |
| OVF | 規定より長いフレーム。以後は無視し、MISO は 0 | FRAME |
<!-- END GENERATED spi_states -->

**表 3-3 SPI の状態遷移表**

<!-- BEGIN GENERATED spi_table -->
| 状態 ＼ イベント | CSF | BIT | BYTE | CSR |
|---|---|---|---|---|
| IDLE | load_status → HDR | 無視 | — | — |
| HDR | — | 無視 | ［rw and smp］ snapshot → RSMP<br>［rw and not smp and addr_ok］ load_data → RREG<br>［rw and not addr_ok］ ADDR_ERR, load_zero → RREG<br>［not rw］ latch_addr → WDAT | ［mid］ FRAME_ERR → IDLE<br>［not mid］ → IDLE |
| RREG | — | 無視 | ［crc_en］ load_crc → RCRC<br>［not crc_en］ addr_inc, load_data | ［mid］ FRAME_ERR → IDLE<br>［not mid］ → IDLE |
| RCRC | — | 無視 | → RDONE | FRAME_ERR → IDLE |
| RDONE | — | → OVF | — | → IDLE |
| RSMP | — | 無視 | ［not last］ next_byte<br>［last］ → SDONE | ［mid or crc_en］ FRAME_ERR → IDLE<br>［not mid and not crc_en］ → IDLE |
| SDONE | — | → OVF | — | ［head］ pop → IDLE<br>［not head］ → IDLE |
| WDAT | — | 無視 | ［crc_en］ latch_data → WCRC<br>［not crc_en］ latch_data → WDONE | FRAME_ERR → IDLE |
| WCRC | — | 無視 | latch_crc → WDONE | FRAME_ERR → IDLE |
| WDONE | — | → OVF | — | ［(crc_ok or not crc_en) and wr_ok and not busy］ commit → IDLE<br>［(crc_ok or not crc_en) and wr_ok and busy］ STATE_ERR → IDLE<br>［(crc_ok or not crc_en) and not wr_ok］ ADDR_ERR → IDLE<br>［crc_en and not crc_ok］ CRC_ERR → IDLE |
| OVF | — | 無視 | 無視 | FRAME_ERR → IDLE |
<!-- END GENERATED spi_table -->

**表 3-4 SPI のイベント**

<!-- BEGIN GENERATED spi_events -->
| イベント | 意味 |
|---|---|
| CSF | CS_N の立ち下がり |
| BIT | バイトを完了しない SCLK の立ち上がり |
| BYTE | バイトを完了する SCLK の立ち上がり（8 ビット目） |
| CSR | CS_N の立ち上がり |
<!-- END GENERATED spi_events -->

**表 3-5 SPI の条件**

<!-- BEGIN GENERATED spi_conds -->
| 条件 | 意味 |
|---|---|
| rw | 先頭バイトの R/W が 1（読み出し） |
| smp | アドレスがデータの窓（サンプルの窓 SAMPLE、または r15 の最新値の窓 LATEST） |
| addr_ok | アドレスが定義済み |
| crc_en | CRC が有効 |
| last | サンプルの最後のバイト（先頭バイトのあとの 7 バイト目、フレームの 8 バイト目） |
| mid | バイトの途中（CS_N の立ち上がりの時点で受信したビット数が 8 の倍数でない） |
| crc_ok | 受信した CRC のバイトが、受け取った先頭バイトとデータの CRC-8 と一致 |
| wr_ok | 書き込み可能なアドレス（定義済みで読み出し専用でなく、試験のレジスタなら解錠済み） |
| busy | 前の命令がまだ tick で処理されていない間の、命令レジスタへの定義済みの命令（SOFT_RESET を除く）、またはシャドウ（一括反映の対象）とタイマのレジスタへの書き込み（命令とその tick の間に書き込みが入らない） |
| head | 写した語が FIFO に格納されたサンプルで、写してから取り出しもフラッシュもなく、まだ先頭 |
<!-- END GENERATED spi_conds -->

**表 3-6 SPI の動作**

<!-- BEGIN GENERATED spi_actions -->
| 動作 | 意味 |
|---|---|
| load_status | STATUS を送信のシフトレジスタへ（その時点の値を写す） |
| snapshot | SAMPLE では FIFO の先頭（空なら空の語）を、LATEST では最後の出力の語（満杯で落ちたものを含む。なければ空の語）を写す |
| load_data | アドレスのデータを送信のシフトレジスタへ |
| load_zero | 0x00 を送信のシフトレジスタへ |
| addr_inc | アドレスに 1 を加える |
| load_crc | 受け取った先頭バイトと送ったデータのバイトの CRC-8 を送信のシフトレジスタへ |
| next_byte | サンプルの次のバイトを送信のシフトレジスタへ |
| latch_addr | アドレスを保持 |
| latch_data | データを保持 |
| latch_crc | CRC を保持 |
| commit | 書き込みを確定（値の範囲が不正なら RANGE_ERR として書かない。命令レジスタなら命令を次の tick に渡す。ただし SOFT_RESET は直ちにリセット、未定義のコードは CMD_ERR。TEST_KEY は鍵の値（`regmap.TEST_KEY`）で解錠、0x00 で施錠、その他の値は施錠して CMD_ERR） |
| pop | FIFO の先頭（送ったサンプル）を取り出す |
| FRAME_ERR | エラー FRAME_ERR を立てる |
| CRC_ERR | エラー CRC_ERR を立てる（書かない） |
| ADDR_ERR | エラー ADDR_ERR を立てる（書かない。読み出しは 0x00） |
| STATE_ERR | エラー STATE_ERR を立てる（前の命令が未処理のため、この命令、またはシャドウとタイマへの書き込みを受け付けない） |
<!-- END GENERATED spi_actions -->

## 4. タイミング

### 4.1 フレーム内の位置と tick

![1 フレーム](../gf180/tapeout/rtl_r15/spec/wave_frame.png)

**表 4-1 フレームの事象**（`fsm_spec.TIMING`、`busy_all`）

<!-- BEGIN GENERATED frame_events -->
| フレームのサイクル | 事象 |
|---|---|
| 0 | CMP_STROBE（比較器）、チョッパの縁（CHOP、CHOP_OUT。e0）。ブランキングはサイクル 0〜BLANK_LEN − 1（最長 15 で 0〜14） |
| 1 | TH の確定待ち |
| 2 | TH の取り込み（e2） |
| 3 | SEL1／SEL2（DAC2、e3）、CIC の入力 |
| 4 | DAC_CLK（DAC1、e4） |
| 5 | DAC_CLK の立ち下がり（e5） |
| 8 | CIC の出力（OUT） |
| 16 | CHOP1 の縁（e16） |
| 24 | tick（アナログへの出力は e25） |
| 31 | ブランキングの始まり（CHOP_BLANK は前のフレームのサイクル 31 から BLANK_LEN ＋ 1 サイクル） |
<!-- END GENERATED frame_events -->

- tick はフレームのサイクル 24 で、アナログへの出力（AFE_RST、オフセット DAC、トリム、試験の設定）は e25 で変わる。比較器（e0）、TH の取り込み（e2）、DAC の更新（e3〜e5）、CIC の出力（サイクル 8）、CHOP1 の縁（e16）、ブランキングの窓のいずれとも重ならない（`fsm_spec.py check`）。
- CIC の入力はサイクル 3、出力はサイクル 8。DAC_LOAD はサイクル 2 で、SEL1／SEL2 は e3 で変わり、DAC_CLK は e4 で上がる。ADC のループの遅れ（CMP_STROBE から DAC の新しい値まで）は 3/32 フレームである。
- チョッパの速さ、CHOP1 の速さ、BLANK の長さは、アクティブへの写しは e25 であるが、端子への効き目はそれぞれの区切り（次の 512 MCLK、次の 1,024 フレーム、次のブランキングのパルス）からである。

![チョッパの周期と tick](../gf180/tapeout/rtl_r15/spec/wave_chop.png)

**表 4-2 チョッパの速さと tick**

<!-- BEGIN GENERATED chop_rates -->
| CHOP_CFG.CHOP_FAST | チョッパ | 周期（フレーム） | tick のフレーム | 相 A の縁から（tick、出力 e25） | tick の間隔 |
|---|---|---|---|---|---|
| 1 | 128 kHz | 8 | 2 番目 | 56 MCLK、57 MCLK（半周期 128 MCLK の 0.438） | 7.8125 µs |
| 0 | 64 kHz | 16 | 4 番目 | 120 MCLK、121 MCLK（半周期 256 MCLK の 0.469） | 15.625 µs |
<!-- END GENERATED chop_rates -->

- tick はチョッパの 1 周期に 1 回、相 A の中ほどにある。1 ms はチョッパの周期の整数倍であり、CIC の出力の時刻は常に同じチョッパの位相にある。
- CHOP_EN ＝ 0（TEST_CTRL.CHOP_STOP ＝ 1）は、AFE のクロックドライバで入力と出力のチョッパを相 A に固定する。CDA は CHOP_BLANK の間のみ開き、CDB は開いたまま、OFPH は 1 のままで、オフセット DAC は電荷を入れず、入力の DC 経路も止まる。デジタルの側の CHOP、CHOP_OUT、CHOP_BLANK の端子と tick は止まらない（ANA-03）。この設定では AFE はチョップされずに動き、そのオフセットと 1/f 雑音が ADC の出力に現れる（試験用）。

### 4.2 シーケンサのタイマ

**表 4-3 タイマ**（`regmap.py` のフィールド、`fsm_spec.TIMING` のアナログの最小と最大、tick の格子への切り上げ）

<!-- BEGIN GENERATED timers -->
| タイマ | 単位 | 既定 | 最小の値 | アナログの最小 | 最大 | 既定の実際の長さ（128／64 kHz） |
|---|---|---|---|---|---|---|
| T_WARM | 1 ms | 5（5 ms） | 5（5 ms） | 5 ms | 255 ms | 5 ms／5 ms |
| T_ELEC | 1 ms | 0（WAIT_E を通らない） | 0 | — | 255 ms | — |
| T_REC | 7.8125 µs | 32（250.0 µs） | 29（226.6 µs） | 220.0 µs | 1.99 ms | 250.0 µs／250.0 µs |
| T_PRE | 7.8125 µs | 3（23.4 µs） | 3（23.4 µs） | 20.0 µs | 1.99 ms | 23.4 µs／31.3 µs |
| T_RST | 7.8125 µs | 13（101.6 µs） | 13（101.6 µs） | 100.0 µs | 1.99 ms | 101.6 µs／109.4 µs |
<!-- END GENERATED timers -->

- 値は、タイマの開始時（その待ちの状態に入る縁か、数え直し）に取り込む（SEQ-14）。満了は、満了のあとの最初の tick で処理する。最後の列は、速さが一定のときの長さである。
- APPLY が CHOP_FAST を変えると、速さは PRE の中で切り替わり、PRE の満了は新しい速さの tick で処理する。PRE の長さは、128 → 64 kHz で 8 T_PRE ＋ 2 か 8 T_PRE ＋ 10 フレーム（既定の 3 で 26 か 34 フレーム、25.4 か 33.2 µs）、64 → 128 kHz で 8 T_PRE ＋ 6 フレーム（30 フレーム、29.3 µs）であり、どれも 20 µs 以上である。
- 最小値の未満の書き込みは、書かずに RANGE_ERR とする。

### 4.3 起動と APPLY

![起動](../gf180/tapeout/rtl_r15/spec/wave_startup.png)

![APPLY](../gf180/tapeout/rtl_r15/spec/wave_apply.png)

- 図の状態の並び、AFE_RST、READY、FIFO、DRDY_N、アクティブの設定、CIC の線と時間の欄は、`wave.py fresh` が状態遷移表（第 6.3 節）とタイマの既定値に照合している。

### 4.4 SPI のフレーム

![SPI のフレーム](../gf180/tapeout/rtl_r15/spec/wave_spi.png)

- 図の各フレーム（書き込み、読み出し、サンプル、最新値）は、`fsm_spec` の SPI の表の歩みとサンプルのフレームの定義から生成する。

## 5. データの経路

### 5.1 CIC

- CIC（3 次の sinc、間引きの比 1,024（1 ms））。入力は量子化器の符号 CODE で、出力は偶数への丸めと飽和を経た 24 ビットの 2 の補数とする。
- 出力の時刻は、出力の格子（RESET_N の解除が原点）の上で 1 ms ごと、フレームのサイクル 8 にある。
- ALIGN では次の出力の時刻に CIC をクリアする（間引きの計数は止めない）。有効の判定はクリアのあと 2 個の出力を捨てる形とし、FILL はクリアのあとの 3 番目の出力（最初の有効な出力）を待って RUN に入る（SEQ-04）。
- sinc³ の窓は 3,070 入力（3R − 2）で、その出力と直前の 2 個の出力の間隔に含まれる。
- CIC の出力は、出力の時刻の格子が同じであれば、r13 とビット単位で一致する（DAT-06）。

### 5.2 過負荷の検出

<!-- BEGIN GENERATED ovl_rule -->
- 規則：量子化器の符号が両端（0 または 31）のフレームが、直近 32 フレームに 4 個以上あれば過負荷（OVL_NOW ＝ 1）とする（`regmap.OVL_RULE`）。
<!-- END GENERATED ovl_rule -->
- 印（hit）：両端の符号のフレームで、その符号を数えて規則が成り立つこと。検出の最初の 3 個の符号は印にならない。OVL_NOW は規則の今の状態であり、最後の両端の符号から最大 28 フレーム（窓 − 閾値）1 のまま残るが、その尾は印にならない。
- サンプルの状態の OVL：その出力の sinc³ の窓（この出力と直前の 2 個の出力の間隔）のいずれかに印がある。
- DFLAG.OVL（W1C）：FILL と RUN の間に印があった。FILL と RUN の外の過負荷は想定内であり、旗を立てない（SEQ-11）。過負荷で状態は変えず、自動の再試行はしない。
- 誤検出：フルスケールの行動モデルのコード列（s4 と s20、合計 2,460 万フレーム。チップのフルスケール、オフセット DAC の残差の最大、128 kHz と 900 Hz の妨害を含む）では符号は 3〜27 で、規則は一度も成り立たない（`regmap.py check` が毎回確かめる）。
- 検出：抽出した ADC のループの過負荷のラン（±2.5 V）で、過負荷の始まりから 0.6〜4.2 µs で検出し、過負荷の終わりから 90.5 µs（最後の両端の符号まで 63.1 µs と検出の尾 27.3 µs）で解除する。RECOVER の既定（250 µs）と最小（226.6 µs）は、ADC の過負荷からの戻りの最大 0.22 ms 以上である。

### 5.3 FIFO（同じサイクルの格納・取り出し・クリア）

- FIFO の深さは 8（CAPS.FIFO_DEPTH）。格納は、RUN の間と、FILL から RUN への遷移（最初の有効な出力）のみとする（DAT-01）。
- 同じ MCLK のサイクルでは、クリア → 取り出し → 格納の順に処理し、新しいサンプルを失わない（DAT-07）。
- 満杯の FIFO への格納（同じサイクルに取り出しもクリアもない場合）は新しいサンプルを捨て、DFLAG.OVERRUN を立て、DROP_CNT を 1 進める（DAT-05。DROP_CNT は 255 で止まり、OVERRUN の W1C で 0 に戻る）。
- FIFO を空にするのは、START、APPLY（パルス付き）、FLUSH の命令と、リセット（RESET_N、SOFT_RESET）のみとする（DAT-03）。IDLE と WARMUP の APPLY、APPLY_NR、STOP は空にしない。STOP のあとに残ったサンプルは、次の START まで読める。
- 取り出しは、SPI が写して送った語がその時点まで先頭のままの場合のみとする。写しの印は、格納されたサンプルの写しで立ち、クリアと取り出しで消える。
- CFG_GEN（0x0D）は、START、APPLY、APPLY_NR がアクティブの写しを入れるたびに 1 進む（255 の次は 0、リセットで 0）。ホストは命令の前後の差で、命令の実行を一度の読み出しで確かめられる。

### 5.4 最新値の窓（LATEST）

- LATEST（0x4F）は最後の出力の写しを返し、FIFO から取り出さない。最後の出力は、FIFO に格納したものと、満杯で落ちたものの両方を含む。
- START、APPLY、APPLY_NR、FLUSH、リセットで空の語（VALID ＝ 0）に戻る。APPLY と APPLY_NR では、同じサイクルの出力より空の語を優先する（その出力は古い設定のものである）。
- フレームと CRC はサンプルの窓と共通で、CRC は先頭バイト 0xCF から計算する。読み出し中に最新値が変わっても、写しは変わらない。設定の変わったあとの最初の出力は、状態の CHANGED で示す。
- 番地 0x4F は、読めるレジスタ（アクティブの写しを含む）のどれとも 1 ビット違いにならず、先頭バイトの SCLK の 1 回の滑りでも読めるレジスタから届かない（`regmap.py check`）。

### 5.5 RAW の出力と DEBUG

- DEBUG.RAW_EN ＝ 1：量子化器の符号を RAW_DATA に直列に出し、RAW_CLK（8.192 MHz）を出す。
- RAW_EN ＝ 0：DEBUG.DBG_SEL で時刻の信号を RAW のパッドに出す（TEST_CFG[7:6]。マクロの外へは出ない）。DBG_SEL 1 は RAW_CLK ＝ CMP_STROBE、RAW_DATA ＝ DAC_CLK、2 は CHOP と CHOP_OUT、3 は CHOP_BLANK と CHOP1。RAW の流れが止まり DBG_SEL ＝ 0 では、RAW_DATA ＝ RAW_CLK ＝ 0 とする。
- RAW_EN と DBG_SEL は即時のレジスタで、試験の鍵で守られ、SOFT_RESET で既定値に戻る（RAW の出力は止まる）。RAW_DATA と RAW_CLK のパッドは出力のみとする（PIN-03）。
- RAW の流れ（RAW_EN、DBG_SEL ＝ 0）による AFE への結合は、電極換算 ＋0.64 nV と評価した。DBG_SEL 1〜3 は時刻の確かめ用であり、性能は評価していない。測定の間は DBG_SEL ＝ 0 とする。

## 6. シーケンサ

### 6.1 状態と命令

- 状態：RESET、IDLE、WARMUP、RECOVER、WAIT_E、ALIGN、FILL、RUN、PRE、PULSE（表 6-1）。STATE（0x04）の符号は IDLE 0、WARMUP 1、RECOVER 2、WAIT_E 3、ALIGN 4、FILL 5、RUN 6、PRE 7、PULSE 8（SEQ-01）。
- START（IDLE で受け付ける）：一括反映ののち、次を経て RUN に入る（READY ＝ 1）。
  - WARMUP：AFE_RST ＝ 1 のまま、T_WARM でバイアスと VCM の整定を待つ（SEQ-02）。
  - RECOVER：AFE_RST を解除し、T_REC で ADC の過負荷からの戻りを待つ（SEQ-03）。
  - WAIT_E：T_ELEC ＞ 0 のときのみ、電極の整定を待つ。T_ELEC ＝ 0 では通らない。
  - ALIGN：次の出力の時刻を待ち、その時刻に CIC をクリアする。出力の時刻の格子は変えない。
  - FILL：最初の有効な出力を待つ。
- STOP：IDLE（AFE_RST ＝ 1）に戻る。IDLE の STOP は受け付けて何もしない。
- APPLY：
  - IDLE と WARMUP：パルスなしの一括反映のみ。WARMUP では T_WARM を最初から数え直す（SEQ-16）。
  - AFE の動作中（RECOVER〜RUN）：一括反映、FIFO を空にし、PRE（T_PRE）ののち AFE_RST のワンショット（PULSE、T_RST）を出し、RECOVER、（WAIT_E）、ALIGN、FILL を経て RUN に戻る（SEQ-05）。パルスの間もチョッパを止めない（ANA-05）。
  - PRE と PULSE の間の APPLY と APPLY_NR は、STATE_ERR とする。
- APPLY_NR：パルスなしの一括反映（SEQ-06）。
  - IDLE と WARMUP：APPLY と同じ（WARMUP では T_WARM を数え直す）。
  - AFE の動作中：nr_ok（±1 段以内）のみを受け付ける（第 2.4 節）。
  - RUN：RUN のまま反映し、直後の 3 ＋ T_ELEC 個の出力に CHANGED を付ける（sinc³ の窓が反映をまたぐ 3 個と、電極の整定の T_ELEC 個）。残っている印のほうが長ければ、その長さを保つ。RUN を出ると残りの印は取り消す。
  - RUN の前：T_ELEC ＞ 0 なら電極の整定を待ち直す（WAIT_E では数え直し、ALIGN と FILL からは WAIT_E へ）。T_ELEC ＝ 0 の FILL では ALIGN に戻り、CIC のクリアをやり直す。
- FLUSH：FIFO を空にするのみ。
- 設定の変更から AFE_RST の解除までは、必ず T_RST 以上ある。DAC を書いてから AFE_RST を上げるまでの 20 µs 以上は、PRE で保証する。
- 不正な状態の値は、IDLE、AFE_RST ＝ 1、STATE_ERR とする（NFR-05）。未処理の命令は取り消さず、次の tick に IDLE で処理する。
- リセットの解除のあと自動で WARMUP へ進む機能（AUTO_START、SEQ-12）は持たない。

### 6.2 同時の事象の規則

- tick はチョッパの 1 周期に 1 回、相 A の中ほどのフレームのサイクル 24 にある（第 4.1 節）。命令は CS_N の立ち上がりで確定し、次の tick で受け付ける。1 tick に届く命令は高々 1 個である。
- CIC の出力（OUT）はその出力のサイクル（サイクル 8）で処理し、tick と同じサイクルにはならない。

<!-- BEGIN GENERATED priority -->
- 同じ tick の事象の優先順位は、STOP ＞ START ＞ APPLY ＞ APPLY_NR ＞ FLUSH ＞ TMR（タイマの満了）（`fsm_spec.SEQ_PRIORITY`）。
<!-- END GENERATED priority -->
- 次の状態は、状態を変える事象のうち最も優先度の高いもので決める。STOP は常に優先する。
- 状態を変えない事象の動作（例：RUN での格納）は、常に実行する。優先順位で負けた遷移の動作は、エラーの旗と、SEQ の加算・出力の破棄のみ実行する。
- リセット（RESET_N、SOFT_RESET）は tick によらず直ちに RESET へ移り、そのサイクルのシーケンサの事象に勝つ。SOFT_RESET の確定のサイクルでは、シーケンサは tick と出力の時刻による状態の変化と制御の動作を取らない（その出力の時刻はデータの経路として数えて捨てる）。命令を取るはずの tick のサイクルに不正な状態の値があれば、その tick は IDLE への戻りのみで、命令はさらに次の tick で処理される。

### 6.3 状態遷移図と表

- 状態遷移表の全欄を RTL が実装し、仕様源の参照モデル（`fsm_spec.seq_tick`）と全ての事象で照合している（SEQ-09、VER-09）。

<!-- BEGIN GENERATED seq_mermaid -->
```mermaid
stateDiagram-v2
    %% sequencer (generated by gf180/tapeout/rtl/spec/fsm_spec.py; do not edit by hand)
    [*] --> RESET
    RESET
    IDLE
    IDLE : IDLE
    IDLE : APPLY, APPLY_NR [cfg_ok] / apply
    state ACTIVE {
        [*] --> WARMUP
        WARMUP
        WARMUP : WARMUP
        WARMUP : APPLY, APPLY_NR [cfg_ok] / apply, restart
        PRE
        PULSE
        state AFE_ON {
            [*] --> RECOVER
            RECOVER
            RECOVER : RECOVER
            RECOVER : APPLY_NR [cfg_ok & nr_ok] / apply
            WAIT_E
            WAIT_E : WAIT_E
            WAIT_E : APPLY_NR [cfg_ok & nr_ok] / apply, restart
            ALIGN
            ALIGN : ALIGN
            ALIGN : APPLY_NR [cfg_ok & nr_ok & t_elec0] / apply
            FILL
            RUN
            RUN : RUN
            RUN : APPLY_NR [cfg_ok & nr_ok] / apply, mark
            RUN : OUT / store
            RECOVER --> ALIGN : TMR(T_REC) [t_elec0]
            RECOVER --> WAIT_E : TMR(T_REC) [!t_elec0]
            WAIT_E --> ALIGN : TMR(T_ELEC)
            ALIGN --> WAIT_E : APPLY_NR [cfg_ok & nr_ok & !t_elec0] / apply
            ALIGN --> FILL : OUT / cic_clear
            FILL --> ALIGN : APPLY_NR [cfg_ok & nr_ok & t_elec0] / apply
            FILL --> WAIT_E : APPLY_NR [cfg_ok & nr_ok & !t_elec0] / apply
            FILL --> RUN : OUT [valid] / store
        }
        AFE_ON --> PRE : APPLY [cfg_ok] / apply, flush
        WARMUP --> AFE_ON : TMR(T_WARM)
        PRE --> PULSE : TMR(T_PRE)
        PULSE --> AFE_ON : TMR(T_RST)
    }
    ACTIVE --> IDLE : STOP
    RESET --> IDLE : REL
    IDLE --> ACTIVE : START [cfg_ok] / apply, flush
    note right of RESET
        RST (RESET_N = 0 or SOFT_RESET) from any state leads to RESET.
        In a state's box: its transitions that stay in the state
        (apply, restart, mark, store; from the table).
        Errors (CFG_ERR, STATE_ERR) and FLUSH: see the transition table.
    end note
```
<!-- END GENERATED seq_mermaid -->

**表 6-1 状態表**

<!-- BEGIN GENERATED seq_states -->
| 状態 | 意味 | STATE | AFE_RST | READY | タイマ | 上位の状態 |
|---|---|---|---|---|---|---|
| RESET | リセット中（RESET_N = 0、またはソフトウェアリセット）。全レジスタは既定値、SPI は応答しない | — | 1 | 0 | — | — |
| IDLE | 待機。設定をシャドウへ書く。変換の出力は捨てる | 0 | 1 | 0 | — | — |
| WARMUP | バイアスと VCM の整定を待つ | 1 | 1 | 0 | T_WARM | ACTIVE |
| RECOVER | AFE_RST の解除後、ADC が過負荷から戻るのを待つ | 2 | 0 | 0 | T_REC | AFE_ON ⊂ ACTIVE |
| WAIT_E | 電極の整定を待つ（T_ELEC > 0 のときのみ） | 3 | 0 | 0 | T_ELEC | AFE_ON ⊂ ACTIVE |
| ALIGN | 次の出力の時刻を待ち、その時刻に CIC をクリアする | 4 | 0 | 0 | — | AFE_ON ⊂ ACTIVE |
| FILL | CIC の充填。最初の有効な出力を待つ | 5 | 0 | 0 | — | AFE_ON ⊂ ACTIVE |
| RUN | 変換。有効な出力ごとに FIFO へ格納する | 6 | 0 | 1 | — | AFE_ON ⊂ ACTIVE |
| PRE | 一括反映の直後、AFE_RST の前の待ち | 7 | 0 | 0 | T_PRE | ACTIVE |
| PULSE | AFE_RST のワンショット | 8 | 1 | 0 | T_RST | ACTIVE |
<!-- END GENERATED seq_states -->

**表 6-2 状態遷移表**（欄は「［条件］動作 → 次の状態」。次の状態の記載がない欄は、状態を変えない）

<!-- BEGIN GENERATED seq_table -->
| 状態 ＼ イベント | RST | REL | STOP | START | APPLY | APPLY_NR | FLUSH | TMR | OUT |
|---|---|---|---|---|---|---|---|---|---|
| RESET | 無視 | → IDLE | 無視 | 無視 | 無視 | 無視 | 無視 | — | discard, seq_inc |
| IDLE | → RESET | — | 無視 | ［cfg_ok］ apply, flush → WARMUP<br>［not cfg_ok］ CFG_ERR | ［cfg_ok］ apply<br>［not cfg_ok］ CFG_ERR | ［cfg_ok］ apply<br>［not cfg_ok］ CFG_ERR | flush | — | discard, seq_inc |
| WARMUP | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, restart<br>［not cfg_ok］ CFG_ERR | ［cfg_ok］ apply, restart<br>［not cfg_ok］ CFG_ERR | flush | → RECOVER | discard, seq_inc |
| RECOVER | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, flush → PRE<br>［not cfg_ok］ CFG_ERR | ［cfg_ok and nr_ok］ apply<br>［not (cfg_ok and nr_ok)］ CFG_ERR | flush | ［t_elec0］ → ALIGN<br>［not t_elec0］ → WAIT_E | discard, seq_inc |
| WAIT_E | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, flush → PRE<br>［not cfg_ok］ CFG_ERR | ［cfg_ok and nr_ok］ apply, restart<br>［not (cfg_ok and nr_ok)］ CFG_ERR | flush | → ALIGN | discard, seq_inc |
| ALIGN | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, flush → PRE<br>［not cfg_ok］ CFG_ERR | ［cfg_ok and nr_ok and t_elec0］ apply<br>［cfg_ok and nr_ok and not t_elec0］ apply → WAIT_E<br>［not (cfg_ok and nr_ok)］ CFG_ERR | flush | — | cic_clear, discard, seq_inc → FILL |
| FILL | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, flush → PRE<br>［not cfg_ok］ CFG_ERR | ［cfg_ok and nr_ok and t_elec0］ apply → ALIGN<br>［cfg_ok and nr_ok and not t_elec0］ apply → WAIT_E<br>［not (cfg_ok and nr_ok)］ CFG_ERR | flush | — | ［valid］ store, seq_inc → RUN<br>［not valid］ discard, seq_inc |
| RUN | → RESET | — | → IDLE | STATE_ERR | ［cfg_ok］ apply, flush → PRE<br>［not cfg_ok］ CFG_ERR | ［cfg_ok and nr_ok］ apply, mark<br>［not (cfg_ok and nr_ok)］ CFG_ERR | flush | — | store, seq_inc |
| PRE | → RESET | — | → IDLE | STATE_ERR | STATE_ERR | STATE_ERR | flush | → PULSE | discard, seq_inc |
| PULSE | → RESET | — | → IDLE | STATE_ERR | STATE_ERR | STATE_ERR | flush | → RECOVER | discard, seq_inc |
<!-- END GENERATED seq_table -->

**表 6-3 イベント**

<!-- BEGIN GENERATED seq_events -->
| イベント | 意味 |
|---|---|
| RST | RESET_N = 0、または SOFT_RESET（どの時点でも。SOFT_RESET の確定のサイクルでは、tick と出力の時刻による状態の変化と制御の動作を取らない。その出力の時刻もデータの経路として数えて捨て、ALIGN の CIC のクリアは出力の時刻のサイクルの始まりの縁で済んでいる） |
| REL | リセットの解除 |
| STOP | 命令 STOP |
| START | 命令 START |
| APPLY | 命令 APPLY（AFE_RST のパルスを伴う一括反映） |
| APPLY_NR | 命令 APPLY_NR（パルスなしの一括反映） |
| FLUSH | 命令 FLUSH（FIFO を空にする） |
| TMR | その状態のタイマの満了 |
| OUT | CIC の出力の時刻（1 ms ごと） |
<!-- END GENERATED seq_events -->

**表 6-4 条件**

<!-- BEGIN GENERATED seq_conds -->
| 条件 | 意味 |
|---|---|
| cfg_ok | シャドウの設定が整合（オフセット DAC の M が、選んだ範囲の上限以下） |
| nr_ok | シャドウとアクティブの違いが、オフセット DAC の符号付きの値 (1 − 2 S) × M の ±1 段以内（変化なしと、M ＝ 0 の符号のみの変化を含む。範囲と、ほかの一括反映の設定は全て同じ） |
| t_elec0 | T_ELEC = 0 |
| valid | CIC の出力が有効（クリアのあと 3 個目以降） |
<!-- END GENERATED seq_conds -->

**表 6-5 動作**

<!-- BEGIN GENERATED seq_actions -->
| 動作 | 意味 |
|---|---|
| apply | シャドウからアクティブへ一括反映（オフセット DAC、トリム、チョッパ、BLANK、ADC の設定（DWA_EN）、試験の設定） |
| flush | FIFO を空にする |
| cic_clear | CIC をクリアする（出力の時刻に合わせて行うので、格子は変わらない） |
| store | 出力を FIFO へ格納する（DRDY）。満杯なら FIFO が新しいサンプルを捨てて OVERRUN を立てる（第 5.3 節、fifo_step） |
| discard | 出力を捨てる |
| seq_inc | SEQ に 1 を加える（SEQ は RESET_N の解除からの出力の時刻の番号。SOFT_RESET でも変えない） |
| mark | このあとの 3 ＋ T_ELEC 個の出力に CHANGED を付ける（反映をまたぐ sinc³ の窓 3 個と、電極の整定 T_ELEC（1 ms ＝ 出力 1 個の単位））。残っている印のほうが長ければ、その長さを保つ（前の 1 段の電極の整定が続いている）。RUN を出ると残りは取り消す（次の RUN はクリアした CIC から始まり、その窓は反映をまたがない） |
| CFG_ERR | エラー CFG_ERR を立てる（命令は実行しない） |
| STATE_ERR | エラー STATE_ERR を立てる（命令は実行しない） |
| restart | その状態のタイマを最初から数え直す（同じ tick のタイマの満了は取り消す） |
<!-- END GENERATED seq_actions -->

## 7. ADC 側のデジタル部（eeg_adc_dig）

- 配置：ADC の中央の帯の東の端、量子化器と DAC のスイッチの駆動回路の隣。31 本の TH と 62 本の SEL は ADC の中で完結し、5 ビットの CODE のみが eeg_digital_top へ渡る。eeg_digital_top と同じ MCLK で動き、フレームのストローブ（TH_CAPTURE、DAC_LOAD）を受ける。インターフェースは変えていない（NFR-03）。
- 時刻（e_n はフレームのサイクル n を始める MCLK の立ち上がり）：
  - e0：CMP_STROBE で量子化器が判定し、TH は数 ns で確定して次のストローブまで保持される。
  - e2（TH_CAPTURE ＝ サイクル 1 の終わり）：CODE ← TH の 1 の数（0〜31）。二つの DWA は k ＝ 31 − CODE を取り、次の選択を前もって計算する。
  - e3（DAC_LOAD ＝ サイクル 2 の終わり）：SEL1、SEL2 を更新し、ポインタを進める。DAC_CLK は e4 で上がる。
  - eeg_digital_top は CODE を、CIC の入力（サイクル 3）と RAW の直列の出力に使う。CODE はレジスタの出力で、e2 でのみ変わる。
- TH の時刻の前提：TH に同期化はない。TH は同じクロックの e0 のストローブに応じて出るので、e2 までの 2 周期の経路とする（SDC の 2 周期の指定）。TH はストローブから約 4 ns で確定し、e2 の 50 ns 以上前にある。
- DWA（eeg_dwa、素子 31 個）：k 個の素子を正の基準へ、残りを負の基準へつなぐ。
  - DWA_EN ＝ 1：ポインタ p から連続する k 個（p、p ＋ 1、…、p ＋ k − 1、mod 31）を選び、更新ごとに p ← (p ＋ k) mod 31 とする。
  - DWA_EN ＝ 0：温度計の選択（素子 0〜k − 1）とし、ポインタを保つ。
  - DWA_EN は DAC_LOAD のサイクルで取る。選択とポインタは更新のときのみ変わり、DAC のスイッチの駆動回路が見る変化はフレームに 1 回である。
  - SEL1 と SEL2 の二つの DWA は同じ入力と初期値を持ち、SEL2 は SEL1 と同一となる（DAC2 の独立の DWA は対象外。要件定義の E3）。
- リセット：ADC_RST_N（RESET_N のみによる）を非同期で掛け、この中の 2 段のフリップフロップで解除する。解除は最初の TH_CAPTURE の縁（フレーム 0 の e2）の 1 縁前である。リセットの状態は、ポインタ 0、選択は素子 0〜15（k ＝ 16）、CODE ＝ 15 であり、XSPICE の制御器の模型の初期値と一致する。
- SOFT_RESET の間も、eeg_adc_dig と時刻の端子は動作を続ける。AFE_RST ＝ 1 の間、変調器の積分器は 0 に保たれる。

## 8. アナログとの境目

- アナログへの制御の出力は全てレジスタの出力とする（CHOP_EN は 1 個のフリップフロップの反転、CHOP_BLANK はブランキングと ADC_ZERO のアクティブの写しの 2 個のフリップフロップの OR。ANA-01）。変化は tick の e25 に限る。例外は、リセットによる既定値への復帰と、シーケンサの不正な状態の値からの IDLE への復帰である（いずれも AFE_RST ＝ 1 と同時で、そのあと T_WARM 以上 1 のまま保たれる）。
- 一括反映の設定が端子に出るのは、START、APPLY、IDLE／WARMUP の APPLY_NR（いずれも AFE_RST ＝ 1 の間か、パルス付き）と、AFE の動作中の APPLY_NR（オフセット DAC の ±1 段のみ）である。
- 境目の全ての信号について、アナログ側の条件と本書の扱いを照合した（要件定義の第 4.10 節）。主な信号を表 8-1 に示す。

**表 8-1 アナログとの境目**

| 信号 | アナログ側の条件 | 本書の扱い |
|---|---|---|
| AFE_RST | DAC を書いてから 20 µs 以上あけて 100 µs。解除のあと ADC の戻りに 0.22 ms。解除は VCM の整定（外付け 10 nF で 5 ms）と AFE_IBIAS ＝ 3 のあと。上げてから 0.5 µs で ADC の入力は範囲内 | シーケンサのみが駆動（ANA-02）。T_PRE、T_RST、T_REC、T_WARM の最小値を書き込みの拒否で保証（第 4.2 節）。AFE_RST ＝ 1 の間は ADC の積分器も 0 に保たれる |
| OFM、OFS、OFEN | 範囲の上限を超える M は上位のビットが切り捨てられる。書くたびに AFE_RST のパルス。運転中の ±1 段は AFE_RST なしでよい（M[9:4] の変わる 1 段を含む） | シャドウとアクティブ、tick で一括反映。cfg_ok で範囲の超過を拒否し、パルスなしは ±1 段以内（第 2.4 節） |
| CHOP、CHOP_OUT | CHOP_DLY ＝ 0 のみ。入力チョッパの縁は CHOP の 6〜10 ns 後で、ブランキングの中 | CHOP_DLY を廃止（REG-06）。速さ（CHOP_FAST）の新しい値は、反映の tick のあとの最初の 512 MCLK の折り返しから |
| CHOP_BLANK | BLANK_LEN は 1 以上。オフセット DAC の使用時は 15。雑音の折り返しは 7 で約 1 %、15 で約 3.5 %（128 kHz） | 0 は RANGE_ERR。範囲 1 以上で自動で 15（REG-07） |
| CHOP_EN | 0 の間は入力の DC 経路が止まり、戻したあとは AFE_RST か待ちが要る | 試験の設定（CHOP_STOP）。通常は PULSE の間も 1（ANA-05） |
| CHOP1 | 速さは 1,024 フレームごとに取り込む。周期は 1 ms を割り切る | 区切りを出力の格子と一致させる（ANA-04）。旧い速さに残る CIC の重みは、切と入の切り替えで 2.3 × 10⁻⁹。縁（e16）は BLANK_LEN 15 のブランキングの明けの 1 MCLK あと |
| DWA_EN | 運転中の切り替えは直線性と雑音を変える | 一括反映（AFE_RST ＝ 1 の間か、パルス付きでのみ変わる） |
| CPF_TRIM、AFE_IBIAS、BTRIM_P／N | ダイごとの静的な値。AFE_IBIAS は通常の動作で 3（0〜2 は評価用）。BOOST_TRIM は typical 4/2 | 既定値は推奨値（REG-05）、一括反映 |
| TEST_CFG[5:0] | 選んだ節点にパッドの容量と漏れが付く。ADC_ZERO を戻したあとは AFE_RST か待ちが要る。ADC_ZERO と RAW の評価は AFE_RST ＝ 0 の状態で行う | 試験のレジスタ（鍵）。一括反映で再整定を伴う |
| CMP_STROBE、DAC_CLK、TH、SEL1／SEL2 | 判定は e2 の setup の前に確定。DAC1 は DAC_CLK の立ち上がりで SEL1 を取る | 変更なし（第 7 節）。tick は e0〜e5 を避ける |
| DRDY_N、MISO、RAW | パッドからの結合 | 読み出し（MISO）による AFE への結合は電極換算 ＋0.42 nV、RAW の流れは ＋0.64 nV。DRDY_N の格納による立ち下がりは常にチョッパの相 B にあり、結合は一定のオフセットに変わる（大きさは評価していない） |

## 9. リセット

- RESET_N（RST-01）：非同期で掛け、同期で解除する。MCLK を止めて RESET_N を掛けても、全ての制御の端子は直ちに既定値となる。全てのフリップフロップは、RESET_N の解除の連なりからの非同期のリセットを持つ。チップに POR はないので、電源の安定まで RESET_N を Low に保つ（第 11 節）。
- SOFT_RESET（命令コード 0xA5。SPI-09、RST-02）：書き込みの確定で直ちに、制御（レジスタ、シーケンサ、SPI、FIFO、旗、CHANGED、DRDY_N、RAW_EN と DBG_SEL）を RESET_N と同じ既定値に戻す。時刻とデータの経路（フレームとチョッパ、CHOP1、CIC、過負荷の検出、SEQ、RAW の生成の時刻、eeg_adc_dig の ADC_RST_N）は RESET_N からそのまま続け、複数チップの格子と SEQ をそろえたままにする。
- どのリセットのあとも RESET_FLAG ＝ 1、AFE_RST ＝ 1 となり、IDLE と WARMUP（T_WARM 以上）を経てから解除される。
- 既定値への復帰でも、チョッパの速さ、CHOP1 の速さ、BLANK の長さの端子への効き目は、それぞれの区切りからである。RESET_N が Low の間、CHOP、CHOP_OUT、CHOP_BLANK は 0、CHOP1 は 1 である。
- CHOP_STOP の試験のモードの間のリセットは、CHOP_EN を非同期に 1 へ戻す。チョッパの相 B では、両方のチョッパがブランキングなしに切り替わる。同じリセットで AFE_RST が 1 となり、データは START まで出ないので、試験のモードのみの無害な例外である。
- MCLK の停止は、ホストが STATUS の固定のビット列で検出する（2 個以上続くフレームの先頭バイト。RST-05）。検出したら RESET_N を Low にする（非同期の経路で、クロックなしに AFE_RST ＝ 1 となる）。

## 10. ホストの手順

模範のホスト手順の要点を示す。各規則の理由と、確かめた試験の全文は要件定義の第 5.4 節にある。Python のホストの模型（`gf180/tapeout/rtl_r15/tb/host_r15.py`）がこの手順を実装し、2 チップの板で確かめた（VER-06）。

### 10.1 共通の規則

- (a) フレームの確認：全てのフレームで、最初の MISO のバイトが STATUS の固定のビット（bit 7 ＝ 1、bit 6 ＝ 0）を持つこと、書き込みでは先頭バイトのあとの MISO が全て 0x00 であることを確かめる。満たさないフレームは届かなかったものとして扱う（サンプルは CRC が合えば使う）。読み出しの先頭バイト以降の MOSI は 0x00 とする。
- (b) CRC：手順 3 で有効にし、以後の全てのフレームを CRC で守る。
  - ID（0x00）、T_WARM（0x50）、TEST_MUX（0x60）の CRC 付きの読み出しは、2 回読んで一致を確かめる（先頭バイトの 1 ビットの化けがサンプルの窓に届くため）。
  - READY と AFE_RST は STATE（0x04）で、DATA は FIFO_LEVEL（0x05）で判断する（CRC 付きの STATUS の読み出しも、SCLK の 1 回の滑りで別の値が CRC を通りうるため）。
  - CMD_PENDING ＝ 0 は、命令の CS_N の立ち上がりから 17 フレーム以上たってから始めた、CRC の合う STATUS の読み出しで受け入れ、1 なら読み直す。
- (c) 同期の回復：次のいずれかでは、手順 9 のモードの判定ののち STATE と ERR を読み、化けであれば中断した手順を続け、そうでなければ手順 2〜5（と手順 7）を、必要なら SOFT_RESET か全てのチップに共通の RESET_N のあとにやり直す。
  - CRC 付きの読み出しの CRC の不一致が 2 回続く。
  - ALERT とともに RESET_FLAG が立つ。
  - RUN のはずの間に READY ＝ 0 か AFE_RST ＝ 1 となる。
  - ホストの起動時に RESET_FLAG ＝ 0（チップが動作したまま、ホストだけが起動した）。
  - 複数チップで、1 個のチップだけにリセットがかかった。
  - MCLK の停止を検出した。
  - RUN を待つ間に、STATE が期待の外にあるか、拒まれた命令で説明できない STATE_ERR がある。
- (d) 上限：全ての待ちとくり返しに上限を置く。CMD_PENDING の待ちは 17 フレームと CRC 付きの STATUS の読み出し 3 回分、RUN の待ちは最後に受け付けられた START、APPLY、APPLY_NR から T_WARM ＋ T_REC ＋ T_ELEC ＋ 5 ms、確かめのくり返しは 3 回、手順 5 の回は比べるチップごとに 10 回とする。超えたら RESET_N で既定値に戻し、手順 1 からやり直す。
- (e) ERR の持ち主：設定の書き込み、命令、SOFT_RESET の最初のフレームから、その確かめを終えるまでを一つの区切りとし、その間は手順 6 と手順 8 で ERR を書かない。区切りの外でも、処理したビットのみを書き戻す。

### 10.2 手順

1. 電源投入：電源の安定まで RESET_N を Low に保ち、そのあと High にする。その間と、High にしてから 10 MCLK 以上は、CS_N を High に保つ。
2. 確認：手順 9 のモードの判定を行う（起動時に CRC 有効と判定したら、SOFT_RESET で既定値に戻してやり直す）。ERR を 2 回の一致で読んで RESET_FLAG を確かめ、読んだ値を書き戻してクリアし、RESET_FLAG ＝ 0 を確かめる。最初の RESET_FLAG が 0 なら、チップはリセットされておらず、規則 (c) による。
3. 設定：
   - IF_CFG を 1 回書いて CRC を有効にし、IF_CFG の CRC 付きの読み出しで確かめる。
   - ID ＝ 0xE6 と VERSION ＝ 0x11 を、CRC 付きの 2 回の一致で確かめる。CAPS の FIFO_DEPTH を覚える。
   - T_ELEC を必ず書く。必要な設定（BOOST_TRIM、CHOP1、ALERT_MASK、ALERT_MASK_D ＝ 0x00、オフセット DAC など）をシャドウとタイマへ書く。既定値で足りる項目は書かない。
   - 書き終えたら、ERR にクリアのあとのビットがないこと、書いた全てのレジスタの CRC 付きの読み戻しが 2 回続けて一致することを確かめる。
   - 試験のレジスタ（0x60〜0x62）は、鍵、書き込み、2 回の一致の読み戻し、施錠、施錠の確かめ（TEST_CTRL への書き込みが ADDR_ERR となること）の括弧でのみ書く。反映した試験の設定を戻したときは、続けて APPLY を出す。
4. 命令（SOFT_RESET を除く）：
   - CMD_PENDING ＝ 1 の間は、次の命令と、シャドウとタイマへの書き込みを出さない。命令から ERR の確かめまでは、サンプルを読まない。
   - 命令の CS_N の立ち上がりから 17 フレーム以上たってから、CMD_PENDING ＝ 0 と ERR を CRC 付きで確かめ、クリアのあとに立ったビットがなければ実行済みとする。
   - そうでなければ効果（STATE、アクティブの写し）で実行の有無を決め、実行されていなければ原因を直して出し直す（CFG_ERR と STATE_ERR は、出し直しても同じ結果となる）。
5. START と格子の確かめ：
   - START（手順 4）ののち、STATE ＝ RUN を待つ。START は FIFO を空にするので、それより前の DRDY_N と FIFO の中身は使わない。
   - 複数チップでは、MCLK と RESET_N を共有し、CS_N と DRDY_N はチップごとに分ける。RUN に入ったら、各チップの格子を基準のチップと、番号（同じ出力の時刻の SEQ が等しいこと）と位相（DRDY_N の立ち下がりの差が、時刻付けの分解能と 2 MCLK の和以内）で比べる。異なれば、全てのチップに共通の RESET_N をかけてやり直す。
6. サンプルの読み出し：
   - レベルのモードでは DRDY_N が Low の間、パルスのモードではパルスごとに、サンプルを続けて読む（1 個ずつでは滞留が減らない）。
   - CRC が合い VALID ＝ 1 の語は取り出されているので使う。次のフレームの先頭バイトの ALERT と、ERR の FRAME_ERR で滑ったフレームを特定し、同じ SEQ の語はバイトごとに比べて再送を捨てる。
   - CRC が合い VALID ＝ 0 で、先頭バイトの STATUS が固定のビットを持ち DATA ＝ 0 なら、読むのをやめる。CRC が合わなければ、SCLK を 8 回足して読み直す。
   - OVL と CHANGED の付いたサンプルを除き、SEQ の欠番で捨てたサンプルと読み落としを知る。約 2 ms の間 DRDY_N の縁がなければ FIFO_LEVEL を読み、0 でなければ読み切る。
7. オフセットの探索：
   - 粗い探索：T_ELEC ＝ 0 とし、M、符号、範囲を書いて APPLY し、RUN のあとのサンプルの符号で M の向きを決める。
   - 仕上げ：電極の整定（約 5 R_e C_e。51 kΩ ∥ 47 nF で約 12 ms）を待ってから判断する。
   - 範囲：決めたオフセットを覆う最小の範囲に下げ、仕上げをやり直す（範囲が大きいほど雑音利得と雑音の折り返しが増える）。
   - 確定：決めた M と電極に合わせた T_ELEC を書いて APPLY する。
   - 運転中の 1 段の追従：APPLY_NR で、CHANGED の付かないサンプルの平均が 0.6 段を出たときのみ、前の 1 段の CHANGED のサンプルより後の、印のないサンプルを読んでから出す。範囲 0 と範囲の上端からは APPLY でやり直す。高抵抗の電極では追従しない。
   - これらの数は 128 kHz（CHOP_FAST ＝ 1）の評価の値である。
8. 異常時：ALERT を見て ERR を CRC 付きで読み、対処したビットを書き戻す。過負荷と取りこぼしは、サンプルの OVL、OVERRUN、SEQ の欠番で知り、DFLAG で確かめて書き戻す（OVERRUN への対処は FIFO を読み切ること）。説明できない STATE_ERR は規則 (c) による。
9. SOFT_RESET：
   - ERR をクリアしてから出し、CS_N を 1 µs 以上 High に保つ。確認が終わるまで DRDY_N を見ない。
   - モードの判定：IF_CFG の 3 バイトの読み出し（0xD5、0x00、0x00。CRC の有無によらず合法）で、2 バイト目の CRC_EN と 3 バイト目から CRC の有無を判定する。
   - 判定したモードの形式で ERR を読み、RESET_FLAG ＝ 1 なら実行済み。0 なら出し直す。
   - 実行済みなら、全ての設定（オフセット DAC と T_ELEC を含む）が既定値に戻っているので、手順 2〜5 をやり直す。
10. 停止と再開：停止は STOP、再開は START（手順 4、5）。STOP のあとの IDLE も AFE_RST ＝ 1 でチョッパが動いており、電極から見て約 5.4 kΩ の負荷となる（低電流の待機ではない）。

## 11. 基板への要件

- RESET_N：電源の安定まで Low に保つ（POR はない）。パッドは引き上げを持つので、基板は能動的に Low に駆動する。複数チップでは、一つの駆動元から全てのチップへ配り、全てのチップで同時の、単調な 1 回の立ち上がりで解除する（チップの間の到達の差は MCLK の 1 周期より十分小さいこと。RST-04）。
- MCLK と RESET_N を共有して、複数チップを同期する。SYNC と ALERT のピンはない（PIN-02）。
- CS_N と DRDY_N は、チップごとに別の線とする（全てのフレームの先頭バイトで STATUS を返し、DRDY_N のパッドは常に駆動するため）。
- MISO の線には、引き上げか保持（バスキーパ）を置く（PIN-04）。
- SPI のドライバは、MOSI を 0xFF で詰めない。CRC の合わないサンプルの読み直しには、CS_N をソフトウェアで制御する（DMA やハードウェアの CS ではこの方法を使えず、CRC の合わないサンプルは失われる）。
- VCM の外付けの容量は 10 nF とする（T_WARM の既定 5 ms の前提。増やす場合は、T_WARM をその時定数の約 5 倍以上にする）。
- 読み出しの時間：レベルのモードの定常の読み出しで扱えるチップの数は、SCLK 1 MHz で 15 個、2 MHz で 29 個（パルスのモードでは 7 個、14 個）である。手順 5 の格子の確かめを行える系は、RUN のチップの数 N が N・T8 ＋（3・T8 ＋ 2・T3）／（FIFO_DEPTH − 2）≦ 1 ms を満たすものに限る（T8、T3 は 8 バイトと 3 バイトのフレームの時間。レベルのモード）。多くのチップを並べる系はレベルのモードとする。

## 12. 実装と非機能

- eeg_digital_top（r15m13_20261128）：外形 440 × 900 µm（NFR-02）、9 トラックの 5 V のセル（gf180mcu_fd_sc_mcu9t5v0）、セル 16,235 個、使用率 84.2 %。3.3 V の 9 コーナーで setup ≥ ＋0.623 ns（max ss。フリップフロップのプリセットとクリアの弧を含む）、hold ≥ ＋0.165 ns（min ff）。slew、容量、ファンアウトの違反 0。DRC、LVS、アンテナ、XOR 0（NFR-01）。
- eeg_digital_top の電力（RUN の 1 ms のゲートの水準の VCD、tt）：20.80 mW、6.30 mA。うちクロックは 8.94 mW、フリップフロップは 1,172 個。
- eeg_adc_dig（f3）：外形 420 × 240 µm、7 トラックのセル。9 コーナーで setup と hold を満たす。
- 端子の名前と機能は r13 から変えず（NFR-08）、eeg_adc_dig とのインターフェースも変えない（NFR-03）。
- 出力：全てレジスタの出力とする（NFR-06）。例外は、CHOP_EN の反転、CHOP_BLANK の 2 個のフリップフロップの OR、MISO_OE の組み合わせ回路である。`check_outputs_registered.py`（yosys）が確かめる。通常の動作で、新たに連続して切り替わる出力は設けない（DRDY_N のパルスは 1 ms に 1 回。NFR-04）。
- 状態機械は安全側とする（NFR-05）。シーケンサの不正な状態の値は IDLE、AFE_RST ＝ 1、STATE_ERR とする。SPI の不正な状態の値は、フレームの中ではそのフレームを確定せず、CS_N の立ち上がりで FRAME_ERR を立てて IDLE へ戻り、フレームの間では次のフレームの先頭で戻る（旗なし）。状態のレジスタは合成で符号を変えない（fsm_encoding ＝ "none"）。
- チップ：DRC、穴埋めのあとの全 DRC、precheck（v1.8.1、`--slot 1x0p5 --cob`）、チップ全体の LVS（KLayout と Magic／Netgen）が通り、チップの STA（9 コーナー）と、長い制御線のトランジスタの水準の確かめ（TH の余裕 ＋6.1 ns）を満たす（VER-08）。

## 13. 適合の根拠

| 項目 | 方法 | 結果 | 記録 |
|---|---|---|---|
| 仕様源 | `fsm_spec.py`、`regmap.py`、`wave.py` の check、selftest、fresh | 違反 0。自己試験の誤りは全て検出 | 各台本、表 0-1 |
| 本書 | `final_spec.py` の fresh と selftest | 生成の部分は源と一致。自己試験の誤りは全て検出 | 本書 |
| RTL の試験 | `rtl_r15/run_tests_r14.sh` の 18 群。シーケンサは仕様源の参照モデルと全ての事象で、SPI は全てのフレームで、FIFO は全てのサイクルで照合（VER-01〜03、VER-09） | 全て合格 | 検証の記録 9.3 |
| 試験の強さ | 全変異の試験（RTL に誤りを 1 個ずつ入れた写し） | 変異 342 個を全て検出。10 群の基準は合格 | 9.3 |
| ゲートの水準 | r15m13 のネットリストを RTL と並走（遅延なしと、SDF の 3 コーナー。VER-05） | 7 本全て、全サイクルで一致（42,850,655 サイクルの全段を含む） | 9.4 |
| 波形 | シミュレーションの端子の波形を、仕様の波形図と自動で照合（`wave_sim_r15.py`） | 3 コーナーで 1,063 フレーム、174,243 項目の食い違い 0 | 9.5 |
| ADC 側との組 | eeg_digital_top と eeg_adc_dig の組（RTL、ネットリスト、遅延込み） | 6 本全て一致 | 9.8 |
| 通し試験 | 行動モデルのコード列 s4、s20 の全サンプルを黄金の CIC と照合（VER-04） | 24,500 サンプルがビット単位で一致（ゲートの水準でも s4 の 4,200 サンプル） | 9.9 |
| ホストの手順 | Python の模型で 2 チップの板を駆動（VER-06） | 36 項目が合格。模型の変異 7 個を全て検出 | 9.10 |
| 形式検証 | eqy（PDR）と、全てのレジスタを共有させた組み合わせ回路の比較（BDD） | 両方のマクロで、ネットリストが RTL と等しい | 9.11 |
| アナログとの照合 | 既定のタイマと tick の位相で、起動、オフセットの書き込み、電極に R・C のある場合のアナログのデッキ（VER-07） | チョッパの周期の平均は、解除の直後から ADC の範囲の内（ss ではブランキングの明けに瞬時の越えがあり、変調器はこれを許す。電極に R・C のある場合は、最後の解除から 2.41 ms で範囲に戻る） | 要件定義 VER-07 |
| チップ | DRC、LVS、precheck、STA、トランジスタの水準の確かめ（VER-08） | 全て通る | 9.6、9.7 |

## 14. 対象外と既知の制約

- 対象外：アナログのブロック、CIC のフィルタ特性、DAC2 の独立の DWA。
- 持たない機能：連続読み出しのモード（SPI-10）、AUTO_START（SEQ-12）、SYNC と ALERT のピン（PIN-02）。
- 64 kHz（CHOP_FAST ＝ 0）：オフセットの 1 段の大きさ（R_sc）、雑音の折り返し、tick の位相でのオフセットの 1 段の過渡は、トランジスタの水準で評価していない。手順 7 の数は 128 kHz の値であり、64 kHz で運転するなら求め直す。
- 単一ビットの化け（放射線など）：シーケンサと SPI の状態のレジスタの、正しい符号の間の化けは検出しない（AFE_RST が START や T_WARM なしに解除されうる。取り出しを旗なしに落とすか、加えうる）。ホストは SEQ の欠番、同じ SEQ の語の比べ、読み戻しで一部を捉える。耐性は要件としない。
- DRDY_N のパッドの結合による一定のオフセットの大きさは評価していない。DBG_SEL 1〜3 の間の性能は評価していない。
- STOP のあとの IDLE は、低電流の待機ではない（電極から見て約 5.4 kΩ）。
- ADC_ZERO の試験のモードの SOFT_RESET が、ブランキングの窓の始まりの 2 MCLK 前に確定すると、CHOP_BLANK に約 1 MCLK の Low が出うる（同じリセットで AFE_RST が 1 となり、データは START まで出ないので無害）。

## 付録 A 要件の ID と本書の節

| ID | 要旨 | 本書 |
|---|---|---|
| SEQ-01 | 状態と STATE の符号 | 6.1、6.3 |
| SEQ-02 | 起動の待ち T_WARM（既定 5 ms、5〜255 ms） | 4.2、6.1 |
| SEQ-03 | RECOVER（T_REC、既定 0.25 ms、最小 0.22 ms）と WAIT_E（T_ELEC） | 4.2、6.1 |
| SEQ-04 | ALIGN と FILL、出力の格子の保持 | 5.1、6.1 |
| SEQ-05 | AFE の動作中の APPLY（FIFO を空に、PRE、PULSE、再整定） | 6.1 |
| SEQ-06 | APPLY_NR と CHANGED | 6.1 |
| SEQ-07 | START と STOP、格子の原点 | 1.1、6.1 |
| SEQ-08 | cfg_ok | 2.4 |
| SEQ-09 | 状態遷移表の全欄、受け付けない命令の STATE_ERR | 2.3、6.3 |
| SEQ-10 | 試験の設定も APPLY を経由 | 2.1、8 |
| SEQ-11 | 過負荷で状態を変えない、OVL は FILL と RUN のみ | 5.2 |
| SEQ-12 | AUTO_START（持たない） | 6.1、14 |
| SEQ-13 | tick の位置、同時の事象、リセットの例外 | 4.1、6.2、9 |
| SEQ-14 | タイマの取り込みと最小値の拒否 | 4.2 |
| SEQ-15 | AFE の動作中の APPLY_NR は ±1 段のみ（nr_ok） | 2.4、6.1 |
| SEQ-16 | WARMUP の反映で T_WARM を数え直す | 6.1 |
| SPI-01 | モード 0、MSB 先頭、SCLK 2 MHz 以下、MCLK による再同期 | 3.1 |
| SPI-02 | 先頭バイトの R/W とアドレス | 3.2 |
| SPI-03 | 先頭バイトで STATUS、固定のビット | 3.2 |
| SPI-04 | 書き込みの固定長と確定の条件 | 3.2 |
| SPI-05 | CRC-8（既定は無効） | 3.5 |
| SPI-06 | 読み出し（CRC 無効の連続、CRC 有効の固定長） | 3.2 |
| SPI-07 | サンプルの 8 バイトのフレーム | 3.2、3.4 |
| SPI-08 | 未定義のアドレスと読み出し専用への書き込み | 2.1 |
| SPI-09 | SOFT_RESET（0xA5） | 2.3、9 |
| SPI-10 | 連続読み出しのモード（持たない） | 14 |
| SPI-11 | タイミングの条件、CS_N の跳ねなし | 3.1 |
| SPI-12 | 命令の保持と、守るレジスタ | 2.3 |
| REG-01 | アドレスの区画、固定の番地とビット | 2.1 |
| REG-02 | 命令のレジスタと W1C | 2.3、3.5 |
| REG-03 | シャドウとアクティブ | 2.1 |
| REG-04 | フィールドの配置 | 2.1 |
| REG-05 | 既定値は推奨の動作値 | 2.1 |
| REG-06 | 範囲外の書き込みの拒否、CHOP_DLY の廃止 | 2.2、8 |
| REG-07 | 範囲 1 以上で BLANK 15 | 2.4、8 |
| REG-08 | 試験の鍵 | 2.1 |
| DAT-01 | 格納は RUN と FILL から RUN への遷移のみ | 5.3 |
| DAT-02 | サンプルの状態のバイト | 3.4 |
| DAT-03 | SEQ、FIFO を空にする事象 | 3.4、5.3 |
| DAT-04 | DRDY_N のレベルとパルス | 3.3 |
| DAT-05 | FIFO の深さ、満杯で捨てて OVERRUN | 5.3 |
| DAT-06 | サンプルの形式、CIC の一致 | 3.4、5.1 |
| DAT-07 | 同じサイクルのクリア、取り出し、格納 | 5.3 |
| FLG-01 | STATUS | 2.2、3.2 |
| FLG-02 | ERR と DFLAG、旗の立つ時刻 | 3.5 |
| FLG-03 | ALERT のマスク | 3.5 |
| FLG-04 | 過負荷の検出の規則 | 5.2 |
| PIN-01 | パッドリングを変えない | 1.3 |
| PIN-02 | SYNC と ALERT のピンなし、CS_N と DRDY_N はチップごと | 11 |
| PIN-03 | RAW のパッドは出力のみ | 5.5 |
| PIN-04 | MISO の引き上げか保持（基板） | 11 |
| ANA-01 | アナログへの出力はレジスタの出力、変化は tick のみ | 8 |
| ANA-02 | AFE_RST はシーケンサのみが駆動 | 8 |
| ANA-03 | CHOP_EN の意味 | 4.1 |
| ANA-04 | CHOP1 の区切りと出力の格子 | 8 |
| ANA-05 | PULSE の間も CHOP_EN ＝ 1 | 6.1、8 |
| RST-01 | RESET_N の非同期の掛かりと同期の解除、解除のときのフレームの無視 | 3.1、9 |
| RST-02 | SOFT_RESET の範囲 | 9 |
| RST-03 | RESET_FLAG | 3.5、9 |
| RST-04 | RESET_N の基板の要件 | 11 |
| RST-05 | 単一のクロック、MCLK の停止の検出 | 1.1、9 |
| TST-01 | RAW、DBG_SEL、ADC_ZERO、試験用マルチプレクサ | 2.2、5.5 |
| TST-02 | 試験の設定は APPLY を経由 | 2.1 |
| NFR-01 | 9 コーナーの setup と hold、チップの STA | 12 |
| NFR-02 | 外形 440 × 900 µm | 12 |
| NFR-03 | eeg_adc_dig とのインターフェースを変えない | 7、12 |
| NFR-04 | 連続して切り替わる出力を設けない | 12 |
| NFR-05 | 安全側の状態機械 | 6.1、12 |
| NFR-06 | 出力のグリッチなし | 12 |
| NFR-07 | 検証の資産の流用 | 13 |
| NFR-08 | 端子の名前と機能 | 1.3、12 |
| VER-01〜VER-10 | 検証の要件 | 13 |

## 付録 B 用語

| 用語 | 意味 |
|---|---|
| フレーム、サイクル n、e_n | 1 フレームは 32 MCLK。サイクル n（0〜31）はフレームの中の MCLK の周期で、e_n はサイクル n を始める MCLK の立ち上がり |
| tick | シーケンサが命令とタイマの満了を処理するサイクル（チョッパの 1 周期に 1 回。第 4.1 節） |
| 出力の時刻 | CIC の出力の時刻（1 ms ごと、サイクル 8）。その番号が SEQ |
| シャドウ、アクティブ | 書き込み先の設定と、反映した設定（端子に出る値の元） |
| 一括反映 | START、APPLY、APPLY_NR の tick で、シャドウの全てをアクティブへ写すこと |
| 範囲、段 | オフセット DAC の範囲（OFF_CTRL.RANGE）と、M の 1 単位 |
| 両端の符号、印 | 量子化器の符号 0 と 31。過負荷の規則が成り立つ両端の符号のフレーム |
| W1C | 1 を書いたビットを消すレジスタ |
| AFE の動作中 | AFE_RST ＝ 0 の状態とその間の反映（RECOVER〜RUN） |
| 滑り | チップが SCLK を 1 回取りこぼすか、余分な縁を 1 回数えること |
