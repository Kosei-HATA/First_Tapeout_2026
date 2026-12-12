# GF180 EEG チップ：最終版（15 回目、r15）の設計の索引

最終版のチップの設計に関わる文書、設計データ、検証の台本、図の場所の索引（2026-12-03）。

- リンクは全て GitHub の絶対リンク（ブランチ eeg/dev の最新）。
- 引き方は三通り：知りたいことから（第 2 節）、ブロックから（第 3 節）、種類から（第 4〜8 節）。
- 最終版に関わらないもの（旧い検討、SKY130 版、前の版のデジタル）は第 10 節にまとめた。
- 本書の表は `gf180/tapeout/chip/spec/chip_index.py` が生成する。リンク先が git にあること、節のアンカーが実在すること、文書と設計のフォルダのファイルに載せ漏れがないことを `fresh` で照合する。

## 0. 最終版のチップ

<!-- BEGIN GENERATED ident -->
- 最終版は 15 回目のチップ（r15）の 11/28 の組み直し。提出する GDS は [`chip/gds/chip_top_fill_r15_20261128.gds.gz`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds/chip_top_fill_r15_20261128.gds.gz)（42,323,691 バイト、sha256 `3a8aa2d92d04a628193138325ed016145b734605238d2a4004c8f651fd7c222c`）。
- アナログ部は 13 回目の AFE と 12 回目までのその他のブロック、デジタル制御はマクロ r15m13、ADC 側のデジタル部はマクロ f3（[版の経過](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#%E4%BB%98%E9%8C%B2-a-%E7%89%88%E3%81%AE%E7%B5%8C%E9%81%8E)）。
<!-- END GENERATED ident -->

## 1. 最初に読むもの

<!-- BEGIN GENERATED start -->
| 見るもの | 場所 | 中身 |
|---|---|---|
| チップ全体とアナログ部の最終仕様 | [gf180_chip_final_spec_r15_20261201.md](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md) | パッド、電源、ブロック、性能、要件、検証、制約 |
| デジタル部の最終仕様 | [gf180_digital_final_spec_r15_20261130.md](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md) | レジスタ、SPI、タイミング、シーケンサ、ホストの手順 |
| 作業管理表 | [gf180_tapeout_tracker.md](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_tapeout_tracker.md) | 今の状況、決定の経過、ユーザーへの依頼 |
| 提出する GDS | [`chip/gds/chip_top_fill_r15_20261128.gds.gz`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds/chip_top_fill_r15_20261128.gds.gz)、[版の一覧と sha256](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds/README.md) | 15 回目の組み直し（11/28） |
<!-- END GENERATED start -->

## 2. 知りたいことから引く

<!-- BEGIN GENERATED topics -->
| 知りたいこと | 見る場所 | 補足 |
|---|---|---|
| どのチップが最終版か、版ごとに何を変えたか | [チップ仕様 0.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#01-%E5%AF%BE%E8%B1%A1%E3%81%A8%E7%AF%84%E5%9B%B2)、[チップ仕様 付録 A](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#%E4%BB%98%E9%8C%B2-a-%E7%89%88%E3%81%AE%E7%B5%8C%E9%81%8E)、[組み立ての記録 11/28](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_assembly_20261023.md#%E7%B5%84%E3%81%BF%E7%9B%B4%E3%81%97112815-%E5%9B%9E%E7%9B%AE%E3%81%AE%E7%B5%84%E3%81%BF%E7%9B%B4%E3%81%97%E3%83%9E%E3%82%AF%E3%83%AD-r15m13) |  |
| 全体の構成、ブロック図、主な仕様 | [チップ仕様 1.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#11-%E7%94%A8%E9%80%94%E3%81%A8%E4%BF%A1%E5%8F%B7%E3%81%AE%E6%B5%81%E3%82%8C)、[チップ仕様 1.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#12-%E4%B8%BB%E3%81%AA%E4%BB%95%E6%A7%98)、[チップ仕様 1.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#13-%E3%83%96%E3%83%AD%E3%83%83%E3%82%AF)、[デジタル仕様 1.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#12-%E3%83%96%E3%83%AD%E3%83%83%E3%82%AF) |  |
| パッドの並び、向き、働き | [チップ仕様 2.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#21-%E3%83%91%E3%83%83%E3%83%89%E3%81%AE%E4%B8%80%E8%A6%A7)、[デジタル仕様 1.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#13-%E7%AB%AF%E5%AD%90) | 座標はダイの座標 |
| 電源の電圧、電流、入れる順序 | [チップ仕様 3.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#31-%E9%9B%BB%E6%BA%90%E3%81%A8%E3%82%B0%E3%83%A9%E3%82%A6%E3%83%B3%E3%83%89)、[チップ仕様 10](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#10-%E5%9F%BA%E6%9D%BF%E3%81%B8%E3%81%AE%E8%A6%81%E4%BB%B6) | AVDD はダイごとに合わせる |
| 基準電圧と VCM（外付けの値と容量） | [チップ仕様 3.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#32-%E5%9F%BA%E6%BA%96%E9%9B%BB%E5%9C%A7%E3%81%AE%E7%B5%8C%E8%B7%AF)、[チップ仕様 3.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#33-vcm)、[チップ仕様 10](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#10-%E5%9F%BA%E6%9D%BF%E3%81%B8%E3%81%AE%E8%A6%81%E4%BB%B6) |  |
| クロックとフレームの中の時刻 | [チップ仕様 3.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#34-%E3%82%AF%E3%83%AD%E3%83%83%E3%82%AF)、[デジタル仕様 1.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#11-%E3%82%AF%E3%83%AD%E3%83%83%E3%82%AF%E3%81%A8%E3%83%95%E3%83%AC%E3%83%BC%E3%83%A0)、[デジタル仕様 4.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#41-%E3%83%95%E3%83%AC%E3%83%BC%E3%83%A0%E5%86%85%E3%81%AE%E4%BD%8D%E7%BD%AE%E3%81%A8-tick) |  |
| 基板に要るもの（レギュレータの雑音、電極、配線） | [チップ仕様 10](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#10-%E5%9F%BA%E6%9D%BF%E3%81%B8%E3%81%AE%E8%A6%81%E4%BB%B6)、[デジタル仕様 11](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#11-%E5%9F%BA%E6%9D%BF%E3%81%B8%E3%81%AE%E8%A6%81%E4%BB%B6) |  |
| 起動からデータを読むまでのホストの手順 | [デジタル仕様 10](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#10-%E3%83%9B%E3%82%B9%E3%83%88%E3%81%AE%E6%89%8B%E9%A0%86)、[チップ仕様 11](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#11-%E3%83%9B%E3%82%B9%E3%83%88%E3%81%B8%E3%81%AE%E8%A6%81%E4%BB%B6%E3%82%A2%E3%83%8A%E3%83%AD%E3%82%B0%E5%81%B4)、[要件定義 5.4（全文）](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_requirements_r15_20261127.md#54-%E6%A8%A1%E7%AF%84%E3%81%AE%E3%83%9B%E3%82%B9%E3%83%88%E6%89%8B%E9%A0%86) |  |
| レジスタの一覧、フィールド、命令 | [デジタル仕様 2.1](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#21-%E4%B8%80%E8%A6%A7)、[デジタル仕様 2.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#22-%E3%83%95%E3%82%A3%E3%83%BC%E3%83%AB%E3%83%89)、[デジタル仕様 2.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#23-%E5%91%BD%E4%BB%A4%E3%82%B3%E3%83%BC%E3%83%89)、[デジタル仕様 2.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#24-%E6%95%B4%E5%90%88%E3%81%AE%E6%9D%A1%E4%BB%B6) |  |
| SPI のフレーム、時間、CRC、DRDY_N | [デジタル仕様 3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#3-spi)、[デジタル仕様 4.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#44-spi-%E3%81%AE%E3%83%95%E3%83%AC%E3%83%BC%E3%83%A0) |  |
| DATA の意味（電極の電圧との対応、周波数特性） | [チップ仕様 1.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#12-%E4%B8%BB%E3%81%AA%E4%BB%95%E6%A7%98)、[入出力の対応](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_input_output_20261112.md#%E8%A6%81%E7%82%B9) | PF-11〜PF-13。入出力の対応は 12 回目の値 |
| 雑音、ENOB、歪み、AVDD の窓 | [チップ仕様 1.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#12-%E4%B8%BB%E3%81%AA%E4%BB%95%E6%A7%98)、[チップ仕様 4.5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#45-%E6%80%A7%E8%83%BD)、[評価の記録 雑音](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md#%E9%9B%91%E9%9F%B3%E3%83%81%E3%83%83%E3%83%97%E3%81%AE%E5%AE%9F%E9%9A%9B%E3%81%AE%E5%8B%95%E4%BD%9C%E7%82%B905100-hz%E9%9B%BB%E6%A5%B5%E6%8F%9B%E7%AE%97)、[ENOB](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md#%E3%83%95%E3%83%AB%E3%82%B9%E3%82%B1%E3%83%BC%E3%83%AB%E3%81%AE%E6%AD%A3%E5%BC%A6%E6%B3%A2%E3%81%A7%E3%81%AE-enob1114%E5%9B%B3-35enob_sinepy) |  |
| CMRR、PSRR、入力インピーダンス | [チップ仕様 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#9-%E3%83%81%E3%83%83%E3%83%97%E3%81%A8%E3%81%97%E3%81%A6%E3%81%AE%E6%80%A7%E8%83%BD)、[チップ仕様 4.5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#45-%E6%80%A7%E8%83%BD)、[評価の記録 CMRR](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md#%E5%90%8C%E7%9B%B8%E3%81%AE%E9%99%A4%E5%8E%BBcmrr%E3%81%A8%E9%9B%BB%E6%A5%B5%E3%81%AE%E4%B8%8D%E9%87%A3%E3%82%8A%E5%90%88%E3%81%84111718cmrrpy%E5%9B%B3-44)、[PSRR](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md#%E9%9B%BB%E6%BA%90%E3%81%AE%E9%99%A4%E5%8E%BBpsrr%E3%81%A8%E3%83%AC%E3%82%AE%E3%83%A5%E3%83%AC%E3%83%BC%E3%82%BF%E3%81%B8%E3%81%AE%E8%A6%81%E6%B1%82111819psrrpy%E5%9B%B3-46) | 13 回目の AFE で回し直した値 |
| 起動と電源投入のふるまい | [チップ仕様 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#9-%E3%83%81%E3%83%83%E3%83%97%E3%81%A8%E3%81%97%E3%81%A6%E3%81%AE%E6%80%A7%E8%83%BD)、[チップ仕様 7.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#73-%E8%AA%BF%E6%95%B4%E3%81%A8%E6%80%A7%E8%83%BD)、[デジタル仕様 4.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#43-%E8%B5%B7%E5%8B%95%E3%81%A8-apply)、[評価の記録 立ち上がり](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md#%E7%AB%8B%E3%81%A1%E4%B8%8A%E3%81%8C%E3%82%8A%E9%9B%BB%E6%A5%B5-0-vvcm-%E3%81%AE%E5%AE%B9%E9%87%8F-10-nf) |  |
| 電極の DC オフセットの打ち消し（範囲、手順、限界） | [チップ仕様 5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#5-%E9%9B%BB%E6%A5%B5%E3%81%AE-dc-%E3%82%AA%E3%83%95%E3%82%BB%E3%83%83%E3%83%88%E3%81%AE%E6%89%93%E3%81%A1%E6%B6%88%E3%81%97)、[デジタル仕様 2.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#24-%E6%95%B4%E5%90%88%E3%81%AE%E6%9D%A1%E4%BB%B6)、[デジタル仕様 10.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#102-%E6%89%8B%E9%A0%86)、[覚え書き 使い方](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_electrode_dc_20261022.md#%E4%BD%BF%E3%81%84%E6%96%B9%E3%83%9B%E3%82%B9%E3%83%88) | 限界は LM-01〜LM-06 |
| AFE の回路、素子、調整 | [チップ仕様 4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#4-afe) |  |
| ADC の回路、素子、性能 | [チップ仕様 6](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#6-adc)、[デジタル仕様 7](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#7-adc-%E5%81%B4%E3%81%AE%E3%83%87%E3%82%B8%E3%82%BF%E3%83%AB%E9%83%A8eeg_adc_dig) |  |
| バイアスと調整（AFE_IBIAS、BOOST_TRIM） | [チップ仕様 7](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#7-%E3%83%90%E3%82%A4%E3%82%A2%E3%82%B9)、[チップ仕様 4.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#44-%E5%88%B6%E5%BE%A1%E3%81%A8%E8%AA%BF%E6%95%B4) |  |
| 試験用の出力（ATP、RAW） | [チップ仕様 8](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#8-%E8%A9%A6%E9%A8%93%E7%94%A8%E3%83%9E%E3%83%AB%E3%83%81%E3%83%97%E3%83%AC%E3%82%AF%E3%82%B5)、[デジタル仕様 5.5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#55-raw-%E3%81%AE%E5%87%BA%E5%8A%9B%E3%81%A8-debug) |  |
| シーケンサ、状態遷移、タイマ | [デジタル仕様 6](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#6-%E3%82%B7%E3%83%BC%E3%82%B1%E3%83%B3%E3%82%B5)、[デジタル仕様 4.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#42-%E3%82%B7%E3%83%BC%E3%82%B1%E3%83%B3%E3%82%B5%E3%81%AE%E3%82%BF%E3%82%A4%E3%83%9E) |  |
| データの経路（CIC、過負荷の検出、FIFO、最新値） | [デジタル仕様 5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#5-%E3%83%87%E3%83%BC%E3%82%BF%E3%81%AE%E7%B5%8C%E8%B7%AF) |  |
| アナログとデジタルの境目の信号 | [デジタル仕様 8](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#8-%E3%82%A2%E3%83%8A%E3%83%AD%E3%82%B0%E3%81%A8%E3%81%AE%E5%A2%83%E7%9B%AE)、[チップ仕様 1.1（図）](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#11-%E7%94%A8%E9%80%94%E3%81%A8%E4%BF%A1%E5%8F%B7%E3%81%AE%E6%B5%81%E3%82%8C) |  |
| リセット | [デジタル仕様 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#9-%E3%83%AA%E3%82%BB%E3%83%83%E3%83%88) |  |
| 検証の結果（DRC、LVS、precheck、STA） | [チップ仕様 12](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#12-%E5%AE%9F%E8%A3%85%E3%81%A8%E6%A4%9C%E8%A8%BC)、[組み立ての記録 11/28](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_assembly_20261023.md#%E7%B5%84%E3%81%BF%E7%9B%B4%E3%81%97112815-%E5%9B%9E%E7%9B%AE%E3%81%AE%E7%B5%84%E3%81%BF%E7%9B%B4%E3%81%97%E3%83%9E%E3%82%AF%E3%83%AD-r15m13)、[デジタルの検証 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_verification_20261024.md#9-r15-%E3%81%AE%E3%83%9E%E3%82%AF%E3%83%AD%E3%81%A8-15-%E5%9B%9E%E7%9B%AE%E3%81%AE%E3%83%81%E3%83%83%E3%83%97112728%E8%A6%81%E4%BB%B6-ver-05ver-08) |  |
| デジタルの検証（試験、変異、ゲートレベル） | [デジタル仕様 13](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#13-%E9%81%A9%E5%90%88%E3%81%AE%E6%A0%B9%E6%8B%A0)、[デジタルの検証 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_verification_20261024.md#9-r15-%E3%81%AE%E3%83%9E%E3%82%AF%E3%83%AD%E3%81%A8-15-%E5%9B%9E%E7%9B%AE%E3%81%AE%E3%83%81%E3%83%83%E3%83%97112728%E8%A6%81%E4%BB%B6-ver-05ver-08) |  |
| 既知の制約と未決 | [チップ仕様 13](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#13-%E6%97%A2%E7%9F%A5%E3%81%AE%E5%88%B6%E7%B4%84%E3%81%A8%E6%9C%AA%E6%B1%BA)、[デジタル仕様 14](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#14-%E5%AF%BE%E8%B1%A1%E5%A4%96%E3%81%A8%E6%97%A2%E7%9F%A5%E3%81%AE%E5%88%B6%E7%B4%84)、[検査の対応表 穴の一覧](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_verification_coverage_20261029.md#%E7%A9%B4%E3%81%AE%E4%B8%80%E8%A6%A7%E3%81%A8%E6%AC%A1%E3%81%AE%E6%89%8B%E5%84%AA%E5%85%88%E3%81%AE%E9%A0%86) |  |
| 図（性能、レイアウト、波形） | [図の説明](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_viz_20261024.md#%E5%9B%B3%E3%81%AE%E6%B1%BA%E3%81%BE%E3%82%8A)、[本書 7](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/README.md#7-%E5%9B%B3) |  |
| 設計データの場所と作り直し方 | [本書 5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/README.md#5-%E8%A8%AD%E8%A8%88%E3%83%87%E3%83%BC%E3%82%BF)、[本書 6](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/README.md#6-%E6%A4%9C%E8%A8%BC%E3%81%A8%E8%A9%95%E4%BE%A1%E3%81%AE%E5%8F%B0%E6%9C%AC)、[レイアウトの進め方](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_layout_flow_20261023.md#%E9%81%93%E5%85%B7%E3%81%A8-pdk) |  |
<!-- END GENERATED topics -->

## 3. ブロックから引く

<!-- BEGIN GENERATED blocks -->
**AFE（eeg_afe）**

- 仕様：[チップ仕様 4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#4-afe)
- ネットリスト：[`afe/eeg_afe.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/eeg_afe.spice)、[`afe/make_afe_netlist.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/make_afe_netlist.py)
- レイアウトの台本：[`layout/afe_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afe_lay.py)、[`layout/afecore_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afecore_lay.py)、[`layout/afetg_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afetg_lay.py)、[`layout/mim_arrays_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/mim_arrays_lay.py)
- LVS の包みと GDS：[`layout/lvs/afe_top.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/afe_top.spice)、[`layout/lvs/afe_tgin.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/afe_tgin.spice)、[`layout/gds/afe_tgin.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/afe_tgin.gds)、[`layout/gds/eeg_cin.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_cin.gds)
- 確認と評価の台本：[`sim/afe/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe)、[`pex/pex_afe.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_afe.py)、[`pex/afe_chip_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_chip_noise.py)、[`pex/afe_startup.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_startup.py)、[`pex/cmrr.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/cmrr.py)、[`pex/psrr.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/psrr.py)
- 設計の覚え書き：[`gf180_afe_noise_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_noise_20261022.md)、[`gf180_afe_d6_fix_20261024.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_d6_fix_20261024.md)

**AFE のクロックドライバ（eeg_afe_clk）**

- 仕様：[チップ仕様 4.6](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#46-afe-%E3%81%AE%E3%82%AF%E3%83%AD%E3%83%83%E3%82%AF%E3%83%89%E3%83%A9%E3%82%A4%E3%83%90)
- ネットリスト：[`afe/eeg_afe_clk.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/eeg_afe_clk.spice)
- レイアウトの台本と GDS：[`layout/clkdrv_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/clkdrv_lay.py)、[`layout/gds/eeg_afe_clk.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_afe_clk.gds)
- 確認の台本：[`sim/afe/clk_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/clk_check.py)、[`sim/afe/supply_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/supply_check.py)、[`digital/chip_sta/drive_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/chip_sta/drive_check.py)
- 設計の覚え書き：[`gf180_afe_clk_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_clk_20261022.md)、[`gf180_test_decap_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_test_decap_20261022.md)

**オフセット DAC（eeg_afe の中）**

- 仕様：[チップ仕様 5](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#5-%E9%9B%BB%E6%A5%B5%E3%81%AE-dc-%E3%82%AA%E3%83%95%E3%82%BB%E3%83%83%E3%83%88%E3%81%AE%E6%89%93%E3%81%A1%E6%B6%88%E3%81%97)、[デジタル仕様 2.4](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#24-%E6%95%B4%E5%90%88%E3%81%AE%E6%9D%A1%E4%BB%B6)
- ネットリスト：[`afe/eeg_afe.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/eeg_afe.spice)
- レイアウトの台本、LVS の包み、GDS：[`layout/offdac_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/offdac_lay.py)、[`layout/lvs/offdac_p.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/offdac_p.spice)、[`layout/lvs/offdac_n.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/offdac_n.spice)、[`layout/gds/offdac_p.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/offdac_p.gds)、[`layout/gds/offdac_n.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/offdac_n.gds)
- 確認と評価の台本：[`sim/afe/afe_offset.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_offset.py)、[`pex/afe_saturation.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_saturation.py)、[`pex/afe_nr_step.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_nr_step.py)
- 設計の覚え書き：[`gf180_electrode_dc_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_electrode_dc_20261022.md)

**ADC（eeg_adc）**

- 仕様：[チップ仕様 6](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#6-adc)
- ネットリスト：[`adc/eeg_adc.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc.spice)、[`adc/eeg_adc_otas.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc_otas.spice)、[`adc/eeg_dac1.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_dac1.spice)、[`adc/eeg_dac2.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_dac2.spice)、[`adc/eeg_quantizer.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_quantizer.spice)、[`adc/eeg_adc_clk.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc_clk.spice)
- レイアウトの台本：[`layout/adc_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/adc_lay.py)、[`layout/ota_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/ota_lay.py)、[`layout/rdac1_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/rdac1_lay.py)、[`layout/dac2_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/dac2_lay.py)、[`layout/quant_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/quant_lay.py)、[`layout/clkdrv_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/clkdrv_lay.py)、[`layout/mim_arrays_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/mim_arrays_lay.py)
- LVS の包み：[`layout/lvs/adc_top.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/adc_top.spice)、[`layout/lvs/adc_rdac.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs/adc_rdac.spice)
- GDS（部分）：[`layout/gds/adc_rdac.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/adc_rdac.gds)、[`layout/gds/eeg_dac2.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_dac2.gds)、[`layout/gds/eeg_quantizer.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_quantizer.gds)、[`layout/gds/eeg_adc_clk.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_adc_clk.gds)、[`layout/gds/gf180_inside_cascode_ota.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/gf180_inside_cascode_ota.gds)、[`layout/gds/gf180_ct_ota_tel16_cmfb.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/gf180_ct_ota_tel16_cmfb.gds)、[`layout/gds/eeg_c1.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_c1.gds)、[`layout/gds/eeg_c2.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_c2.gds)
- 確認と評価の台本：[`sim/adc_loop/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop)、[`sim/dac1/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/dac1)、[`sim/quantizer/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/quantizer)、[`pex/pex_adc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_adc.py)、[`pex/adc_block_mc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_block_mc.py)、[`pex/adc_beh_mc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_beh_mc.py)、[`pex/enob_sine.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/enob_sine.py)
- 設計の覚え書き：[`gf180_ota1_chopper_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_ota1_chopper_20261022.md)、[`gf180_quantizer_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_quantizer_20261022.md)、[`gf180_dac1_ref_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_dac1_ref_20261022.md)、[`gf180_adc_d6_fix_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_adc_d6_fix_20261023.md)、[`gf180_large_resistors_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_large_resistors_20261022.md)

**基準電圧の経路（eeg_ref）**

- 仕様：[チップ仕様 3.2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#32-%E5%9F%BA%E6%BA%96%E9%9B%BB%E5%9C%A7%E3%81%AE%E7%B5%8C%E8%B7%AF)
- ネットリスト：[`adc/eeg_ref.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_ref.spice)
- レイアウトの台本と GDS：[`layout/eeg_ref_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/eeg_ref_lay.py)、[`layout/gds/eeg_ref.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_ref.gds)
- 確認の台本：[`sim/ref/ref_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/ref/ref_check.py)、[`sim/ref/ref_behav.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/ref/ref_behav.py)
- 設計の覚え書き：[`gf180_dac1_ref_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_dac1_ref_20261022.md)

**バイアス（eeg_bias）**

- 仕様：[チップ仕様 7](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#7-%E3%83%90%E3%82%A4%E3%82%A2%E3%82%B9)
- ネットリスト：[`bias/eeg_bias.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/bias/eeg_bias.spice)
- レイアウトの台本と GDS：[`layout/bias_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/bias_lay.py)、[`layout/gds/eeg_bias.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_bias.gds)
- 確認の台本：[`sim/bias/bias_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/bias/bias_check.py)、[`pex/pex_chipnets.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_chipnets.py)

**試験用マルチプレクサ（eeg_testmux）**

- 仕様：[チップ仕様 8](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#8-%E8%A9%A6%E9%A8%93%E7%94%A8%E3%83%9E%E3%83%AB%E3%83%81%E3%83%97%E3%83%AC%E3%82%AF%E3%82%B5)
- ネットリスト：[`test/eeg_testmux.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/test/eeg_testmux.spice)
- レイアウトの台本と GDS：[`layout/testmux_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/testmux_lay.py)、[`layout/gds/eeg_testmux.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_testmux.gds)
- 確認の台本：[`sim/test/testmux_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/test/testmux_check.py)
- 設計の覚え書き：[`gf180_test_decap_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_test_decap_20261022.md)

**デジタル制御（eeg_digital_top、マクロ r15m13）**

- 仕様：[デジタル仕様](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#0-%E6%9C%AC%E6%9B%B8%E3%81%AE%E4%BD%8D%E7%BD%AE%E4%BB%98%E3%81%91)
- RTL と仕様源：[`rtl_r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15)、[`rtl_r15/spec/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec)
- マクロ（LibreLane の設定と出力）：[`digital/eeg_digital_top_r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_digital_top_r15)、[`layout/gds/r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/r15)
- 試験：[`rtl_r15/run_tests_r14.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_tests_r14.sh)、[`rtl_r15/tb/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/tb)、[`digital/gl_r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/gl_r15)、[`digital/chip_sta/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/chip_sta)
- 記録：[デジタルの検証 9](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_verification_20261024.md#9-r15-%E3%81%AE%E3%83%9E%E3%82%AF%E3%83%AD%E3%81%A8-15-%E5%9B%9E%E7%9B%AE%E3%81%AE%E3%83%81%E3%83%83%E3%83%97112728%E8%A6%81%E4%BB%B6-ver-05ver-08)、[`gf180_digital_control_requirements_r15_20261127.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_requirements_r15_20261127.md)、[`gf180_digital_control_spec_r15_20261127.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_spec_r15_20261127.md)

**ADC 側のデジタル部（eeg_adc_dig、マクロ f3）**

- 仕様：[デジタル仕様 7](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md#7-adc-%E5%81%B4%E3%81%AE%E3%83%87%E3%82%B8%E3%82%BF%E3%83%AB%E9%83%A8eeg_adc_dig)
- RTL：[`rtl/eeg_adc_dig.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_adc_dig.sv)、[`rtl/eeg_therm2bin.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_therm2bin.sv)、[`rtl/eeg_dwa.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_dwa.sv)
- マクロ（LibreLane の設定と出力）：[`digital/eeg_adc_dig/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_adc_dig)、[`layout/gds/eeg_adc_dig.gds`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_adc_dig.gds)、[`layout/gds/eeg_adc_dig.nl.v`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_adc_dig.nl.v)、[`layout/gds/eeg_adc_dig.cdl`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_adc_dig.cdl)、[`layout/gds/eeg_adc_dig.lef`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/eeg_adc_dig.lef)
- 試験：[`digital/gl_r15/run_sys_r15.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/gl_r15/run_sys_r15.sh)、[`digital/chip_sta/strobe_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/chip_sta/strobe_check.py)、[`digital/chip_sta/dac1_brk_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/chip_sta/dac1_brk_check.py)

**コア（eeg_core）とチップ（chip_top、パッドリング）**

- 仕様：[チップ仕様 1.3](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#13-%E3%83%96%E3%83%AD%E3%83%83%E3%82%AF)、[2](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#2-%E3%83%91%E3%83%83%E3%83%89)、[12](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md#12-%E5%AE%9F%E8%A3%85%E3%81%A8%E6%A4%9C%E8%A8%BC)
- ネットリスト：[`chip/eeg_core.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/eeg_core.spice)、[`chip/make_core_netlist.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/make_core_netlist.py)、[`chip/eeg_chip.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/eeg_chip.spice)
- 組み立ての台本：[`layout/chip_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/chip_lay.py)、[`layout/assemble.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/assemble.py)、[`layout/digrev.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/digrev.py)、[`chip/padring/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/padring)
- GDS と precheck：[`chip/gds/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds)、[`chip/precheck/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/precheck)
- 記録：[`gf180_chip_assembly_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_assembly_20261023.md)、[`gf180_floorplan_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_floorplan_20261022.md)
<!-- END GENERATED blocks -->

## 4. 文書の一覧

- 最終の値は二冊の最終仕様にある。設計の覚え書きは当時の値のまま残した記録で、値が食い違うときは最終仕様を正とする。

<!-- BEGIN GENERATED docs -->
**最終仕様（まずここを読む）**

| 文書 | 題 | 使いどころ |
|---|---|---|
| [`gf180_chip_final_spec_r15_20261201.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_final_spec_r15_20261201.md) | GF180 EEG チップ 15 回目（r15）：チップ全体とアナログ部の最終仕様（2026-12-01） | チップ全体とアナログ部の最終仕様。パッド、電源、各ブロック、性能、基板とホストへの要件、検証、制約 |
| [`gf180_digital_final_spec_r15_20261130.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_final_spec_r15_20261130.md) | デジタル部の最終仕様（15 回目のチップ：eeg_digital_top r15m13、eeg_adc_dig f3） | デジタル部の最終仕様。レジスタ、SPI、タイミング、シーケンサ、ホストの手順 |

**今も参照する記録（最終のチップまで更新している）**

| 文書 | 題 | 使いどころ |
|---|---|---|
| [`gf180_chip_assembly_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_chip_assembly_20261023.md) | GF180 チップの組み立て（E6／E7、2026-10-23） | チップの組み立ての記録。回ごとの変更、DRC／LVS、precheck、XOR |
| [`gf180_digital_verification_20261024.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_verification_20261024.md) | デジタルブロックの検証（C2）とマクロの STA（C3）（2026-10-24） | デジタルの検証の記録。試験、ゲートレベル、チップの STA、変異の試験（第 9 節が 15 回目） |
| [`gf180_fgs_audit_20261210.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_fgs_audit_20261210.md) | GF180 EEG：外部の提出候補 FGS と統合仕様書 v1.1 の監査（2026-12-10） | 外部の提出候補 FGS と統合仕様書 v1.1 の監査（12/10）。r15 との差、パッドの変更とその電気的な影響、主催者の公開の要件、当方の検査の結果、追加の分析（全層の XOR、既定の基板との照合、電気的な規則、電源の配線の電流密度、入力の側のパッド、ボンドパッドの積層の比較、既定の基板でのワイヤ、層の密度、ラッチアップの規則（タップまでの距離、パッドに直結する拡散。B3）、規則書の全ての行と検査の突き合わせ、検査に入っていない規則の実測、ESD の放電経路の構成（B4）、押し込んだ電流の分担、最新の precheck 1.8.3 との差とその実行（Magic の DRC に残るスロットの規則の指摘。B5）、主催者の流れが検査する図形、ダミーの規則の直接の実行、ワイヤの欠けと結合、金属だけの接続、アンテナ比の余裕、1 個だけのビアと浮いた金属、ブロックの中の電源が 1 個のビアと細い配線を通る箇所（B6）、ダイへの光、B6 の配線の抵抗を入れたシミュレーション）、判定 |
| [`gf180_input_output_20261112.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_input_output_20261112.md) | GF180 EEG チップ：電極の入力と DATA の対応（2026-11-12） | 電極の入力と DATA の対応（傾き、周波数、例の表）。12 回目の値 |
| [`gf180_layout_flow_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_layout_flow_20261023.md) | レイアウトの進め方（2026-10-23） | レイアウトの進め方（道具、PDK の版、確かめた規則、生成器） |
| [`gf180_pex_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_pex_20261023.md) | 重要ブロックの PEX 確認（D6、2026-10-23） | 重要ブロックの PEX の確認の記録（寄生、配線抵抗、道具と流れ） |
| [`gf180_realistic_eval_20261028.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_realistic_eval_20261028.md) | 実際に近い条件での立ち上がりと性能（管理表 D7、10/27〜） | 実際に近い条件での性能の記録。雑音、起動、ENOB、CMRR、PSRR、通し、デジタル側の結合 |
| [`gf180_tapeout_tracker.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_tapeout_tracker.md) | GF180 今回 rev の作業管理表（GDS 提出 12/16） | 作業管理表。項目ごとの状況、決定、ユーザーへの依頼（F）、リスク |
| [`gf180_verification_coverage_20261029.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_verification_coverage_20261029.md) | チップが動くために成り立つべきことと、それを見ている検査（10/29） | 成り立つべきことと検査の対応表、穴の一覧（アナログの行は 11/19 まで） |
| [`gf180_viz_20261024.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_viz_20261024.md) | GF180 EEG チップの可視化（2026-10-24、最終のレイアウト） | 図の説明（図の番号、読み方、台本）。図は 12 回目のものが中心 |

**設計の覚え書き（10/21〜26 の時点の値。最終の値は仕様書）**

| 文書 | 題 | 使いどころ |
|---|---|---|
| [`gf180_adc_d6_fix_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_adc_d6_fix_20261023.md) | ADC のレイアウトの直し：DAC1 の偶成分と量子化器の入力の結合（D6 の 6、7、2026-10-23） | PEX で見つかった ADC 側の直し |
| [`gf180_afe_clk_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_clk_20261022.md) | AFE のクロックドライバ（B8 の AFE 側）（2026-10-22） | AFE のクロックドライバの設計 |
| [`gf180_afe_d6_fix_20261024.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_d6_fix_20261024.md) | AFE のレイアウトの直し：入力の信号経路の配線抵抗、DC 経路のスイッチの結合、INP と出力の結合（D6、2026-10-24） | PEX で見つかった AFE 側の直し |
| [`gf180_afe_noise_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_afe_noise_20261022.md) | AFE（CCIA）のチョッパ動作時の雑音と歪み、今回 rev の AFE 構成（2026-10-22） | AFE の構成を決めた検討（雑音、歪み、ブランキング） |
| [`gf180_area_estimate_20261021.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_area_estimate_20261021.md) | GF180 面積見積もり（判断ゲート 1、2026-10-21） | 面積の見積もり（判断ゲート 1） |
| [`gf180_dac1_ref_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_dac1_ref_20261022.md) | DAC1 と基準電圧の経路（B3、B6）（2026-10-22） | DAC1 と基準電圧の経路の設計 |
| [`gf180_electrode_dc_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_electrode_dc_20261022.md) | 電極 DC オフセット対策（B7）の検討と設計（2026-10-22） | 電極の DC オフセット対策（オフセット DAC）の検討と設計、使い方、追記 |
| [`gf180_floorplan_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_floorplan_20261022.md) | GF180 フロアプラン（Half Height、2026-10-22） | フロアプランとパッドの割り当ての初版、パッドリングの試作 |
| [`gf180_gate1_20261023.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_gate1_20261023.md) | 判断ゲート 1（10/31）の判断材料（2026-10-23） | 判断ゲート 1 の判断材料（利得配分、面積、DWA、電極オフセットの仕様） |
| [`gf180_large_resistors_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_large_resistors_20261022.md) | 大きな抵抗の扱い（2026-10-22） | 大きな抵抗の扱い（DAC2 の電流源化など） |
| [`gf180_ota1_chopper_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_ota1_chopper_20261022.md) | ADC の OTA1 のチョッパ（2026-10-22） | ADC の OTA1 のチョッパの設計 |
| [`gf180_quantizer_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_quantizer_20261022.md) | 量子化器（B4）の設計と確認（2026-10-22） | 量子化器の設計と確認 |
| [`gf180_test_decap_20261022.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_test_decap_20261022.md) | 評価用機能（A5）とデカップリングの計画（2026-10-22） | 評価用機能とデカップリングの計画 |
| [`gf180_verification_plan_20261021.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_verification_plan_20261021.md) | GF180 今回 rev の検証計画（GDS 提出 12/16 まで） | 検証の進め方（L1〜L4 の段階） |

**デジタル制御の経過の記録**

| 文書 | 題 | 使いどころ |
|---|---|---|
| [`gf180_digital_control_audit_20261120.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_audit_20261120.md) | デジタル制御（r14）の監査（11/20） | デジタル制御の監査の記録（第 1〜48 回） |
| [`gf180_digital_control_requirements_20261119.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_requirements_20261119.md) | デジタル制御（SPI・レジスタ・起動とデータ開始）の要件定義（案）（2026-11-19） | 14 回目までの要件定義 |
| [`gf180_digital_control_requirements_r15_20261127.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_requirements_r15_20261127.md) | デジタル制御（SPI・レジスタ・起動とデータ開始）の要件定義（案）（r15、2026-11-19、11/27 に r15 の追加） | 15 回目の要件定義（決定と監査の経過つき）。ホストの手順の全文は第 5.4 節 |
| [`gf180_digital_control_review_20261119.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_review_20261119.md) | デジタル制御（SPI・レジスタ・起動手順）の見直し：現状の状態遷移と問題点（2026-11-19） | デジタル制御の見直し（11/19 の問題の一覧とたたき台） |
| [`gf180_digital_control_spec_20261119.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_spec_20261119.md) | デジタル制御の詳細仕様（レジスタ、SPI、シーケンサ、タイミング）（2026-11-19） | 14 回目までの詳細仕様 |
| [`gf180_digital_control_spec_r15_20261127.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_control_spec_r15_20261127.md) | デジタル制御の詳細仕様（レジスタ、SPI、シーケンサ、タイミング）（r15、2026-11-19、11/27 に r15 の追加） | 15 回目の詳細仕様（経過つき） |

**対象外（旧い検討、SKY130 版）**

| 文書 | 題 | 使いどころ |
|---|---|---|
| [`afe_lownoise_study.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/afe_lownoise_study.md) | AFE low-noise study (afe_ln) | AFE の低雑音化の検討（9 月） |
| [`enob18_port_plan.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/enob18_port_plan.md) | ENOB18 移植計画（行為探索の結果に基づく、フェーズ 2） | 18 bit の移植の計画（10 月初め） |
| [`enob18_study.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/enob18_study.md) | ENOB-18 Sigma-Delta ADC study (sdm3) | 18 bit の検討（9 月） |
| [`final_report_draft.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/final_report_draft.md) | EEG AFE SoC 最終技術報告書（骨格・執筆中） | SKY130 版の報告書の下書き |
| [`gf180_digital_spi_proposal_20261008.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_digital_spi_proposal_20261008.md) | GF180 ADCを外部MCUへ接続するデジタル回路案 | SPI の旧い案（10/8） |
| [`gf180_e2e_integration.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_e2e_integration.md) | GF180 E2E 統合・パッドフレーム計画 | 旧い構成（SC の ADC）の統合の計画 |
| [`gf180_feasibility.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_feasibility.md) | GF180MCU 移植可能性検討（wafer.space Run 3 向けフィージビリティ） | GF180 への移植の検討（旧い構成） |
| [`gf180_interface_req.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/gf180_interface_req.md) | GF180 (wafer.space) 版 外部インターフェース要件 | 外部インターフェースの最初の要件（9/17） |
| [`rev2_integration.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/rev2_integration.md) | rev2 macro integration: LN-AFE (RLOAD 20Meg) + sdm3 ADC | SKY130 rev2 の統合 |
| [`xlsx_matrix_results.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/xlsx_matrix_results.md) | test.xlsx simulation results (chopped AFE, TT, f_chop=1 kHz, schematic-level) | 旧い検討の表の結果 |
<!-- END GENERATED docs -->

## 5. 設計データ

### 5.1 アナログのネットリスト（LVS の比べる相手）

<!-- BEGIN GENERATED netlists -->
| ファイル | 中身 |
|---|---|
| [`afe/eeg_afe.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/eeg_afe.spice) | AFE（入力チョッパ、Cin、増幅器、オフセット DAC、出力チョッパ） |
| [`afe/eeg_afe_clk.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/eeg_afe_clk.spice) | AFE のクロックドライバ |
| [`afe/make_afe_netlist.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/afe/make_afe_netlist.py) | AFE のネットリストを作る台本（素子の値と MIM の模型はここ） |
| [`adc/eeg_adc.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc.spice) | ADC の最上位（RIN、C1、R21、C2、リセット、ADC_ZERO） |
| [`adc/eeg_adc_otas.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc_otas.spice) | OTA1（チョッパ付き）と OTA2 |
| [`adc/eeg_dac1.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_dac1.spice) | DAC1（抵抗、共通ブレーク駆動） |
| [`adc/eeg_dac2.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_dac2.spice) | DAC2（電流） |
| [`adc/eeg_quantizer.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_quantizer.spice) | 量子化器（比較器 31 個とラダー） |
| [`adc/eeg_adc_clk.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_adc_clk.spice) | OTA1 のチョッパのドライバ |
| [`adc/eeg_ref.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/adc/eeg_ref.spice) | 基準電圧のフィルタ |
| [`bias/eeg_bias.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/bias/eeg_bias.spice) | バイアス |
| [`test/eeg_testmux.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/test/eeg_testmux.spice) | 試験用マルチプレクサ |
| [`chip/eeg_core.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/eeg_core.spice) | コア（全ブロックの接続。コアの LVS の比べる相手） |
| [`chip/eeg_chip.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/eeg_chip.spice) | チップ全体（パッドリング込み。チップの LVS の比べる相手） |
| [`chip/make_core_netlist.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/make_core_netlist.py) | コアのネットリストを作る台本 |
<!-- END GENERATED netlists -->

### 5.2 デジタル（RTL、仕様源、マクロ）

- 二つのマクロが読む RTL は、それぞれの LibreLane の設定（`config.yaml` の VERILOG_FILES）と照合している。

<!-- BEGIN GENERATED digital -->
| ファイル | 中身 |
|---|---|
| [`rtl_r15/eeg_digital_top.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_digital_top.sv) | デジタル制御の最上位 |
| [`rtl_r15/eeg_seq.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_seq.sv) | シーケンサ |
| [`rtl_r15/eeg_regs.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_regs.sv) | レジスタ |
| [`rtl_r15/eeg_spi_slave.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_spi_slave.sv) | SPI |
| [`rtl_r15/eeg_fifo.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_fifo.sv) | FIFO |
| [`rtl_r15/eeg_ovl.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_ovl.sv) | 過負荷の検出 |
| [`rtl_r15/eeg_cic3.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_cic3.sv) | CIC |
| [`rtl_r15/eeg_clkgen.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/eeg_clkgen.sv) | クロックとフレームの生成 |
| [`rtl/eeg_chop1.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_chop1.sv) | CHOP1 の生成（r15 のマクロも使う） |
| [`rtl/eeg_rnd_sat.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_rnd_sat.sv) | 丸めと飽和（r15 のマクロも使う） |
| [`rtl/eeg_raw.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_raw.sv) | RAW の出力（r15 のマクロも使う） |
| [`rtl/eeg_adc_dig.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_adc_dig.sv) | ADC 側のデジタル部の最上位 |
| [`rtl/eeg_therm2bin.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_therm2bin.sv) | TH から符号へ |
| [`rtl/eeg_dwa.sv`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/eeg_dwa.sv) | DWA |
| [`rtl_r15/spec/regmap.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec/regmap.py) | 仕様源：レジスタ表（RTL の定義と文書の表を生成） |
| [`rtl_r15/spec/fsm_spec.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec/fsm_spec.py) | 仕様源：状態遷移表、フレームの時刻、タイマ |
| [`rtl_r15/spec/wave.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec/wave.py) | 仕様源：タイミング図 |
| [`rtl_r15/spec/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec) | 仕様源から生成した定義、状態遷移図、タイミング図 |
| [`digital/eeg_digital_top_r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_digital_top_r15) | eeg_digital_top の LibreLane の設定、マクロの作り方と入れ方（README） |
| [`digital/eeg_adc_dig/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_adc_dig) | eeg_adc_dig の LibreLane の設定 |
| [`digital/pnl2cdl.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/pnl2cdl.py) | マクロのネットリストをチップの LVS 用の CDL にする |
| [`digital/README_rerun_20261119.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/README_rerun_20261119.md) | マクロの作り直しの手順の覚え書き |
| [`layout/gds/r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds/r15) | r15m13 のマクロ（GDS、LEF、ネットリスト、CDL、sha256） |
| [`rtl/model/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl/model) | ADC のループの行動モデルと CIC の基準の模型（試験の入力を作る） |
<!-- END GENERATED digital -->

### 5.3 レイアウトの台本

- レイアウトは全て Python の台本から生成する（道具と PDK の版は「レイアウトの進め方」の文書）。

<!-- BEGIN GENERATED layout -->
| ファイル | 中身 |
|---|---|
| [`layout/gf180lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gf180lay.py) | 共通の道具（PDK のセルの配置、DRC／LVS の実行、CDL の書き出し、PDK の場所） |
| [`layout/fets.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/fets.py) | 3.3 V 素子の生成（MOS のフィンガ、基板の接続） |
| [`layout/analog.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/analog.py) | アナログのセル（ガード付きの MOS の列、ポリ抵抗） |
| [`layout/logic.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/logic.py) | アナログブロックの中の論理セル |
| [`layout/blocks.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/blocks.py) | ブロックの組み立ての補助（セルの行、端子、電源の帯） |
| [`layout/netblock.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/netblock.py) | ネットリストから論理のブロックを配置配線する |
| [`layout/route.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/route.py) | 格子の配線器 |
| [`layout/assemble.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/assemble.py) | 完成したブロックの GDS の組み立て |
| [`layout/mim_arrays_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/mim_arrays_lay.py) | MIM の容量の配列（Cin、C1、C2 など） |
| [`layout/afe_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afe_lay.py) | AFE（afe_top） |
| [`layout/afecore_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afecore_lay.py) | AFE の増幅器のコア（13 回目の加算点の交互の配線を含む） |
| [`layout/afetg_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/afetg_lay.py) | AFE の入力チョッパの TG |
| [`layout/offdac_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/offdac_lay.py) | オフセット DAC |
| [`layout/clkdrv_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/clkdrv_lay.py) | クロックドライバ（eeg_afe_clk、eeg_adc_clk） |
| [`layout/adc_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/adc_lay.py) | ADC（adc_top） |
| [`layout/ota_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/ota_lay.py) | ADC の OTA1、OTA2 |
| [`layout/rdac1_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/rdac1_lay.py) | RIN、DAC1、R21 の抵抗（adc_rdac） |
| [`layout/dac2_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/dac2_lay.py) | DAC2 |
| [`layout/quant_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/quant_lay.py) | 量子化器 |
| [`layout/eeg_ref_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/eeg_ref_lay.py) | 基準電圧のフィルタ |
| [`layout/bias_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/bias_lay.py) | バイアス |
| [`layout/testmux_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/testmux_lay.py) | 試験用マルチプレクサ |
| [`layout/chip_lay.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/chip_lay.py) | チップの最上位（パッドリング、配置と配線、穴埋め、DRC／LVS、チップのネットリスト） |
| [`layout/digrev.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/digrev.py) | チップが使うデジタル制御のマクロの版の選択（EEG_DIG_REV） |
| [`layout/chip_xor.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/chip_xor.py) | 二つのチップの GDS の層ごとの XOR |
| [`layout/crossings.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/crossings.py) | 敏感な網と切り替わる線の交差の洗い出し |
| [`layout/lvsdiag.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvsdiag.py) | KLayout の LVS のデータベースの要約 |
| [`layout/render.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/render.py) | GDS を PDK の色で画像にする |
| [`layout/lvs/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/lvs) | レイアウトのブロックの LVS 用の包みのネットリスト |
| [`layout/shims/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/shims) | LVS のデッキの設定（深い階層）と層の対応 |
| [`layout/gds/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/layout/gds) | ブロックの GDS と、デジタルのマクロの GDS、LEF、ネットリスト（r15/ が今のマクロ、r14/ は前のマクロ） |
<!-- END GENERATED layout -->

### 5.4 チップの GDS、パッドリング、precheck

<!-- BEGIN GENERATED chipdata -->
| ファイル | 中身 |
|---|---|
| [`chip/gds/chip_top_fill_r15_20261128.gds.gz`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds/chip_top_fill_r15_20261128.gds.gz) | 提出する GDS（15 回目の組み直し、穴埋めのあと） |
| [`chip/gds/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/gds) | 版ごとの GDS（r6〜r15）と README（sha256、作り方） |
| [`chip/padring/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/padring) | パッドリング（パッドの座標と形、GDS） |
| [`chip/precheck/run_precheck.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/precheck/run_precheck.sh) | wafer.space の precheck の実行（--slot 1x0p5 --cob） |
| [`chip/precheck/magic_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/precheck/magic_check.py) | precheck と同じ Magic DRC の単独の実行 |
| [`chip/precheck/magic_drc.tcl`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/precheck/magic_drc.tcl) | その Magic の台本 |
| [`chip/precheck/cup_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/precheck/cup_check.py) | CUP（パッドの下の回路の規則）の確認 |
| [`chip/audit_fgs/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/audit_fgs) | 外部の提出候補 FGS（12/10）の監査の台本（r15 とのセルごとの突き合わせ、パッドの寸法、当方の検査に通す準備、パッドのセルの網と抽出したネットリストの同一性の確認、マクロとパッドの間の網、ボンドパッドの抵抗・電流密度・容量、全層の平坦な XOR、GDS の記録の点検、テンプレートと既定の基板との照合、抽出したネットリストの電気的な規則、電源の配線の電流密度、入力の側のパッド、開口の下の層と 3 種のパッドの積層、既定の基板でのワイヤ、層の密度の余裕、タップまでの距離、パッドに直結する拡散、規則書の行と検査の突き合わせ、検査に入っていない規則の実測、抵抗の上の金属、ESD の放電経路、押し込んだ電流の分担、precheck の二つの版の比較と 1.8.3 の実行、スロットの規則の三つの読み方と Magic の試験、流れの出力との差、ダミーの規則の集計、台本が読まない層、ワイヤの欠けと結合、金属だけの接続、アンテナ比の独立な計算と台本との照合、1 個だけのビアと浮いた金属、パッドの網が頼る 1 個のビア、電源の最小カットと電圧降下、金属の覆いと光、B6 の電源の抵抗の網の書き出し、図） |
<!-- END GENERATED chipdata -->

## 6. 検証と評価の台本

### 6.1 ブロックの確認（回路図の水準、`sim/`）

<!-- BEGIN GENERATED sim -->
| 台本 | 確かめるもの |
|---|---|
| [`sim/afe/afe_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_noise.py) | AFE の雑音（静止した相の解析と高調波の和） |
| [`sim/afe/afe_bias_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_bias_noise.py) | 実際のバイアス回路での AFE の雑音 |
| [`sim/afe/afe_blank_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_blank_noise.py) | 出力チョッパのブランキングによる雑音の折り返し |
| [`sim/afe/afe_chop_gain.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_chop_gain.py) | チョッパ動作の過渡の利得 |
| [`sim/afe/afe_chop_distortion.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_chop_distortion.py) | チョッパ動作での歪み |
| [`sim/afe/afe_distortion.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_distortion.py) | 静止した相の静的な歪み |
| [`sim/afe/afe_margin_map.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_margin_map.py) | 角、電源、BOOST_TRIM、AFE_IBIAS ごとの飽和の余裕 |
| [`sim/afe/afe_offset.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/afe_offset.py) | 電極のオフセットの打ち消し（オフセット DAC） |
| [`sim/afe/clk_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/clk_check.py) | AFE のクロックドライバの時刻 |
| [`sim/afe/supply_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/afe/supply_check.py) | AFE のクロックドライバの電源 |
| [`sim/adc_loop/adc_deck.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/adc_deck.py) | トランジスタの ADC のループのデッキ |
| [`sim/adc_loop/make_deck.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/make_deck.py) | ADC のループの作業用のデッキ |
| [`sim/adc_loop/analyze_tone.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/analyze_tone.py) | ループの高調波の解析 |
| [`sim/adc_loop/adc_headroom.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/adc_headroom.py) | ADC の入力の余裕（行動モデル） |
| [`sim/adc_loop/aclk_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/aclk_check.py) | OTA1 のチョッパのドライバの時刻 |
| [`sim/adc_loop/chop1_fold.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/chop1_fold.py) | OTA1 のチョッパの縁による帯域内の誤差 |
| [`sim/adc_loop/ota1_edge.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/ota1_edge.py) | OTA1 のチョッパの 1 回の縁の電荷の誤差 |
| [`sim/adc_loop/ota1_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/ota1_noise.py) | OTA1 の雑音 |
| [`sim/adc_loop/otas_ideal.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/otas_ideal.spice) | 理想の OTA の模型 |
| [`sim/adc_loop/quantizer_ideal.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/adc_loop/quantizer_ideal.spice) | 理想の量子化器の模型 |
| [`sim/dac1/dac1_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/dac1/dac1_check.py) | DAC1 の確認 |
| [`sim/dac1/eld_mixed.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/dac1/eld_mixed.py) | DAC1 と DAC2 の遅れの違うループ（行動モデル） |
| [`sim/dac1/ppolyf_u_study.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/dac1/ppolyf_u_study.py) | RIN と DAC1 を ppolyf_u にする検討（11 回目の変更の元） |
| [`sim/quantizer/qcmp_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/quantizer/qcmp_check.py) | 比較器 1 個の確認 |
| [`sim/quantizer/quantizer_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/quantizer/quantizer_check.py) | 量子化器の全体の確認 |
| [`sim/quantizer/quantizer_spec.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/quantizer/quantizer_spec.py) | 量子化器への要求（行動モデルから） |
| [`sim/ref/ref_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/ref/ref_check.py) | 基準電圧のフィルタの確認 |
| [`sim/ref/ref_behav.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/ref/ref_behav.py) | 基準電圧の経路の行動モデルの確認 |
| [`sim/bias/bias_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/bias/bias_check.py) | バイアスの単体の確認 |
| [`sim/test/testmux_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/test/testmux_check.py) | 試験用マルチプレクサの DC の確認 |
| [`sim/e2e/e2e_deck.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/e2e/e2e_deck.py) | 短い窓のトランジスタの E2E のデッキ |
| [`sim/e2e/tr_window.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/e2e/tr_window.py) | 短い窓の確認 |
| [`sim/mim_mm.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/mim_mm.spice) | MIM のずれの模型 |
| [`sim/moscap_lin.spice`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/sim/moscap_lin.spice) | MOS 容量の線形の模型 |
<!-- END GENERATED sim -->

### 6.2 抽出とチップの水準の評価（`pex/`）

<!-- BEGIN GENERATED pex -->
| 台本 | 確かめるもの |
|---|---|
| [`pex/pex.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex.py) | 重要ブロックの寄生容量の抽出 |
| [`pex/pex_afe.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_afe.py) | 寄生の有無での AFE |
| [`pex/pex_adc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_adc.py) | 寄生の有無での ADC のループ |
| [`pex/pex_benches.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_benches.py) | 寄生の有無での DAC1 と OTA1 のチョッパ |
| [`pex/pex_e2e.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_e2e.py) | 寄生込みの短い窓の E2E |
| [`pex/plot_e2e.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/plot_e2e.py) | その図と表 |
| [`pex/pex_rin.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_rin.py) | 電極の信号の経路の配線抵抗 |
| [`pex/pex_chipwin.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_chipwin.py) | チップの配線の数本の網の容量（窓の中） |
| [`pex/pex_chipnets.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/pex_chipnets.py) | チップの水準の模型（抽出したバイアス、基準、配線） |
| [`pex/supply_check.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_check.py) | GDS のみからの電源の接続の確認 |
| [`pex/viz_data.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/viz_data.py) | ボード線図とスミスチャートのデータ |
| [`pex/afe_startup.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_startup.py) | 電源投入からの AFE の起動（実際の条件の台の基本） |
| [`pex/startup_probe.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/startup_probe.py) | 起動のランの探りの回し直し |
| [`pex/afe_chip_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_chip_noise.py) | チップの動作点での AFE の雑音 |
| [`pex/afe_dcpath.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_dcpath.py) | チョッパの相ごとの出力と DC 経路 |
| [`pex/afe_trim_start.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_trim_start.py) | ブースタのトリムを書いた解除 |
| [`pex/afe_saturation.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_saturation.py) | 電極のオフセットのある最初の電源投入 |
| [`pex/afe_nr_step.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/afe_nr_step.py) | AFE_RST なしのオフセット DAC の 1 段（APPLY_NR） |
| [`pex/powerup_checks.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/powerup_checks.py) | 角、AVDD ±5 %、電源の立ち上がりの速さでの電源投入 |
| [`pex/cmrr.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/cmrr.py) | 同相の除去（CMRR） |
| [`pex/psrr.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/psrr.py) | 電源の除去（PSRR） |
| [`pex/psrr_diag.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/psrr_diag.py) | PSRR の診断（変換の出どころ） |
| [`pex/e2e_startup.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/e2e_startup.py) | 電源投入から CIC までの通し |
| [`pex/digital_noise.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/digital_noise.py) | デジタル側の電源の雑音とアナログへの結合 |
| [`pex/enob_sine.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/enob_sine.py) | 正弦波の ENOB（抽出したブロックの鎖） |
| [`pex/adc_block_mc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_block_mc.py) | ADC の重要ブロックのモンテカルロ（抽出） |
| [`pex/adc_beh_mc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_beh_mc.py) | ばらつきを入れた ADC の帯域内の SNDR（行動モデル） |
| [`pex/adc_loop_mc.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_loop_mc.py) | ばらつきを入れたトランジスタのループ |
| [`pex/adc_flicker.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_flicker.py) | ポリ抵抗の 1/f 雑音 |
| [`pex/adc_overload.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_overload.py) | ADC の過負荷からの戻り（抽出） |
| [`pex/adc_overload_beh.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_overload_beh.py) | 同（行動モデル、ダイと状態のばらつき） |
| [`pex/ota_static.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/ota_static.py) | OTA の静的な伝達 |
| [`pex/ota_distortion.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/ota_distortion.py) | OTA による ADC の歪み |
| [`pex/supply_r.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r.py) | ブロックの中の電源の配線とビアの抵抗（B6）を入れた OTA1、AFE のブースター、ADC のループ（FGS の監査、12/12） |
| [`pex/supply_r_bias.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_bias.py) | バイアスのブロックの電源の網（B6）を入れた OTA1 と AFE、電源のパッドの電流の場合の表（FGS の監査、12/12） |
| [`pex/supply_r_bias_tables.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_bias_tables.py) | supply_r_bias.py の結果のファイルから、FGS の監査の報告書の 4.9 節の表を書き出す（12/12） |
| [`pex/ota1_bw.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/ota1_bw.py) | OTA1 の帯域を入れた ADC のループの模型と、その模型でのサイン波の試験（FGS の監査、12/12） |
| [`pex/supply_r_chop.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_chop.py) | ブースターの幹の抵抗を入れた、チョッパを動かした AFE の過渡（リップル。FGS の監査、12/12） |
| [`pex/supply_r_quant.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_quant.py) | 量子化器の DVDD に抵抗を入れた静的なしきい値と、バイアスのブロックが出す DAC2 の基準と量子化器のバイアスの電流の DC の実行（FGS の監査、12/12） |
| [`pex/supply_r_start.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_start.py) | 電源の網（B6）を入れた、電源の立ち上がりからの起動の過渡と、バイアスのブロックの DC の掃引（FGS の監査、12/12） |
| [`pex/supply_r_qtree.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_qtree.py) | 量子化器の DVDD の網（B6）を入れた静的なしきい値の台（しきい値、泡、比較器ごとの DVDD、判定の遅れ。FGS の監査、12/12） |
| [`pex/supply_r_round9_tables.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/supply_r_round9_tables.py) | FGS の監査の報告書の 4.10 節の表を、結果のファイルから書き出す（12/12） |
| [`pex/adc_spike/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/pex/adc_spike) | VER-07 の診断（ss のブランキング明けのスパイクと ADC） |
<!-- END GENERATED pex -->

### 6.3 デジタルの試験

<!-- BEGIN GENERATED digtest -->
| 場所 | 中身 |
|---|---|
| [`rtl_r15/run_tests_r14.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_tests_r14.sh) | 仕様の検査と全ての RTL の試験（spec の群に本書と二冊の仕様書の照合を含む） |
| [`rtl_r15/run_e2e_r15.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_e2e_r15.sh) | 符号の流れの通し（VER-04） |
| [`rtl_r15/run_host_r15.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_host_r15.sh) | ホストの模型と 2 個のチップ（VER-06） |
| [`rtl_r15/run_fullmut_r15.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_fullmut_r15.sh) | 全変異の試験 |
| [`rtl_r15/run_fullmut_r14.sh`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/run_fullmut_r14.sh) | 同（r14 由来の群） |
| [`rtl_r15/tb/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/tb) | 試験台、照合の台本、変異の台本、ホストの模型 |
| [`digital/gl_r15/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/gl_r15) | ゲートレベル（並走、SDF、ADC との組、波形と仕様の図の照合、等価性の証明 eqy/） |
| [`digital/chip_sta/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/chip_sta) | チップの配線を含めた STA と、トランジスタの水準の確かめ（TH、DAC1、長い線、クロストーク） |
| [`digital/power/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/power) | マクロの電力と、縁ごとの電流の形（電源の雑音のデッキの入力） |
<!-- END GENERATED digtest -->

### 6.4 仕様書と本書の生成と照合

<!-- BEGIN GENERATED specs -->
| 台本 | 中身 |
|---|---|
| [`chip/spec/chip_spec.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/spec/chip_spec.py) | チップ仕様の表と図の生成と照合 |
| [`chip/spec/chip_records.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/spec/chip_records.py) | チップ仕様の性能、要件、制約の行と、拠る記録の文 |
| [`chip/spec/chip_index.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/chip/spec/chip_index.py) | 本書の生成と照合 |
| [`rtl_r15/spec/final_spec.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r15/spec/final_spec.py) | デジタル仕様の表と図の生成と照合 |
<!-- END GENERATED specs -->

## 7. 図

### 7.1 図の場所（版ごと）

<!-- BEGIN GENERATED figures -->
| 場所 | 中身 |
|---|---|
| [`figures/gf180/fgs_20261210/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180/fgs_20261210) | 外部の提出候補 FGS の監査（12/10）：r15 との差、変えたパッドと規則、パッドの電気的な影響、追加の分析（全層の XOR、電流密度、ワイヤ、密度、タップまでの距離、規則書と検査の突き合わせ、ESD の経路と電流の分担、precheck 1.8.3 とスロットの規則、ワイヤと金属だけの接続、主催者の流れが検査する図形、アンテナ比と光、1 個のビアに頼る電源、その抵抗を入れた OTA1・AFE のブースター・ADC のループ） |
| [`figures/gf180/r15_20261128/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180/r15_20261128) | 15 回目：図 44（CMRR、13 回目の AFE）、59〜62（マクロの波形、通し、ホストの模型） |
| [`figures/gf180/r14_20261124/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180/r14_20261124) | 14 回目：図 53〜58（マクロ、XOR、チップの STA、トランジスタの確かめ、デジタル側の雑音） |
| [`figures/gf180/r13_20261119/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180/r13_20261119) | 13 回目：図 46（PSRR）、48〜52（クロックの線、APPLY_NR、VER-07） |
| [`figures/gf180/r12_20261113/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180/r12_20261113) | 12 回目：図 1〜47 のひとそろい（viz/）、レイアウト（layout/）、寄生込みの E2E（e2e_pex/） |
| [`figures/README.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/figures/README.md) | 図の置き場所の決まりと、版ごとのフォルダの一覧 |
| [`figures/gf180/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/documentation/figures/gf180) | それ以前の版と計画の図（plan_*、r0〜r10） |
<!-- END GENERATED figures -->

### 7.2 図を描く台本（`gf180/tapeout/viz/`）

- 図の番号と読み方は「図の説明」の文書（第 4 節）にある。

<!-- BEGIN GENERATED figscripts -->
| 図の番号 | 台本 | 図の中身 |
|---|---|---|
| 1〜24 ほか | [`viz/figs.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/figs.py) | 配置と配線、層ごとの配線などの静的な図 |
| 25〜33 ほか | [`viz/figs_perf.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/figs_perf.py) | 性能の図（起動、雑音、E2E、入力と DATA の対応） |
| — | [`viz/layout_views.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/layout_views.py) | KLayout で描いたレイアウトの図 |
| — | [`viz/extract.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/extract.py) | 図のためのレイアウトのデータの取り出し |
| — | [`viz/vizstyle.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/vizstyle.py) | 図の共通の見た目 |
| 34 | [`viz/crossings_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/crossings_fig.py) | 敏感な網の下の切り替わる線 |
| 35 | [`viz/enob_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/enob_fig.py) | 正弦波の ENOB |
| 36 | [`viz/ota_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/ota_fig.py) | OTA による ADC の歪み |
| 37 | [`viz/powerup_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/powerup_fig.py) | 角と電源の立ち上がりでの電源投入 |
| 38 | [`viz/corner_start_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/corner_start_fig.py) | 角での AFE の解除 |
| 39 | [`viz/saturation_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/saturation_fig.py) | オフセットのある最初の電源投入 |
| 40 | [`viz/overload_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/overload_fig.py) | ADC の過負荷からの戻り |
| 41 | [`viz/afe_window_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/afe_window_fig.py) | AFE の AVDD の窓 |
| 42 | [`viz/afe_noise_avdd_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/afe_noise_avdd_fig.py) | AFE の雑音と AVDD、BOOST_TRIM |
| 43 | [`viz/margin_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/margin_fig.py) | PDK にない係数への余裕 |
| 44 | [`viz/cmrr_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/cmrr_fig.py) | CMRR と電極の不釣り合い |
| 45 | [`viz/electrode_start_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/electrode_start_fig.py) | 抵抗と容量のある電極での最初の電源投入 |
| 46 | [`viz/psrr_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/psrr_fig.py) | PSRR |
| 47 | [`viz/psrr_diag_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/psrr_diag_fig.py) | PSRR の変換の出どころ |
| 48 | [`viz/clocklines_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/clocklines_fig.py) | 敏感な網の近くのクロックとデータの線 |
| 49 | [`viz/nrstep_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/nrstep_fig.py) | AFE_RST なしのオフセット DAC の 1 段 |
| 50 | [`viz/ver07_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/ver07_fig.py) | VER-07（アナログのデッキ） |
| 51 | [`viz/ver07_spike_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/ver07_spike_fig.py) | VER-07 の診断（ブランキング明けのスパイク） |
| 52 | [`viz/ver07_chop1_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/ver07_chop1_fig.py) | VER-07 の診断（CHOP1 の縁） |
| 53 | [`viz/r14_macro_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_macro_fig.py) | r14 のマクロ |
| 54 | [`viz/r14_xor_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_xor_fig.py) | 14 回目と 13 回目の XOR |
| 55 | [`viz/r14_chip_sta_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_chip_sta_fig.py) | チップの STA |
| 56 | [`viz/r14_transistor_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_transistor_fig.py) | 長い線のトランジスタの確かめ |
| 57 | [`viz/r14_digital_noise_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_digital_noise_fig.py) | デジタル側の雑音 |
| 58 | [`viz/r14_adc_sys_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r14_adc_sys_fig.py) | eeg_adc_dig とマクロの組 |
| 59、60 | [`viz/r15_waveform_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r15_waveform_fig.py) | r15 のマクロの端子の波形と仕様の図 |
| 61 | [`viz/r15_e2e_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r15_e2e_fig.py) | r15 の RTL と符号の流れの通し |
| 62 | [`viz/r15_host_fig.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/r15_host_fig.py) | ホストの模型と 2 個のチップ |
<!-- END GENERATED figscripts -->

## 8. ランの出力の場所（git の外）

- シミュレーションと組み立ての出力は git に入れていない。終わったランは外付けの SSD へ移し、元の場所にリンクを残す（台本と一覧は第 10 節の `gf180/tools/archive/`）。

<!-- BEGIN GENERATED runs -->
| 場所（git の外） | 中身 |
|---|---|
| `gf180/tapeout/layout/runs/chip_top_r15/` | 15 回目の組み立ての出力（GDS、DRC、LVS、precheck、XOR のログ） |
| `gf180/tapeout/pex/runs/` | 抽出と評価のラン（起動、CMRR、PSRR、通し、デジタル側の雑音など） |
| `gf180/tapeout/digital/eeg_digital_top_r15/runs/r15m13_20261128/` | マクロ r15m13 の LibreLane のラン |
| `gf180/tapeout/rtl_r15/build/` | RTL の試験と変異の試験の出力 |
| `/Volumes/mukigani/first_tapeout_archive/` | 終わったランを移した外付けの SSD（元の場所にはリンクが残る） |
<!-- END GENERATED runs -->

## 9. 週報

<!-- BEGIN GENERATED weekly -->
[2026-0715-0724](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0715-0724.md)、[2026-0725-0731](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0725-0731.md)、[2026-0801-0806](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0801-0806.md)、[2026-0807-0820](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0807-0820.md)、[2026-0821-0902](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0821-0902.md)、[2026-0902-0905](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0902-0905.md)、[2026-0906-0910](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0906-0910.md)、[2026-0911-1001](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-0911-1001.md)、[2026-1002-1008](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1002-1008.md)、[2026-1009-1014](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1009-1014.md)、[2026-1015-1022](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1015-1022.md)、[2026-1023-1029](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1023-1029.md)、[2026-1030-1105](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1030-1105.md)、[2026-1106-1112](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1106-1112.md)、[2026-1113-1119](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1113-1119.md)、[2026-1120-1126](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1120-1126.md)、[2026-1127-1203](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1127-1203.md)、[2026-1204-1210](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/documentation/weekly_reports/wr_2026-1204-1210.md)。
<!-- END GENERATED weekly -->

## 10. 最終版に関わらないもの

<!-- BEGIN GENERATED other -->
| 場所 | 中身 |
|---|---|
| [`rtl/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl) | 13 回目までのデジタル。eeg_adc_dig の RTL と共用の 3 ファイル（5.2）のほかは今のチップで使わない |
| [`rtl_r14/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/rtl_r14) | 14 回目のデジタル（r15 の元） |
| [`digital/eeg_digital_top/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_digital_top) | 13 回目までのマクロの設定 |
| [`digital/eeg_digital_top_r14/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/eeg_digital_top_r14) | 14 回目のマクロの設定と試行 |
| [`digital/gl_r14/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/digital/gl_r14) | 14 回目のゲートレベル（r15 の台の生成元） |
| [`import_20261021/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/import_20261021) | 独立環境（Codex）の 10/20〜21 の候補の取り込み（設計の起点） |
| [`viz/data/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/data) | 図の表示用のデータ（版ごと：data、data_r9、data_r10、data_r12、data_r13） |
| [`viz/data_r9/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/data_r9) | 同 |
| [`viz/data_r10/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/data_r10) | 同 |
| [`viz/data_r12/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/data_r12) | 同 |
| [`viz/data_r13/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tapeout/viz/data_r13) | 同 |
| [`gf180/Test-2-4-delivery_20261112/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/Test-2-4-delivery_20261112) | 後輩の設計（Test-2-4）の納品物。11/12 に比べた |
| [`gf180/Test-2-4-delivery_20261112.md`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/Test-2-4-delivery_20261112.md) | その説明 |
| [`gf180/behavioral/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/behavioral) | 移植の検討のころの行動モデル |
| [`gf180/sim/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/sim) | 移植の検討のころの回路（旧い構成） |
| [`gf180/pex/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/pex) | PEX の能力の実証（9 月） |
| [`gf180/klayout/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/klayout) | 同、レイアウトの試し |
| [`gf180/gds/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/gds) | 同、GDS |
| [`gf180/area_by_function.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/area_by_function.py) | 面積の見積もりの図（判断ゲート 1） |
| [`gf180/floorplan_half_height.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/floorplan_half_height.py) | フロアプランの初版の図 |
| [`gf180/size_estimate.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/size_estimate.py) | 面積の見積もりの台本（判断ゲート 1） |
| [`gf180/size_estimate_ccia_ct.py`](https://github.com/Kosei-HATA/First_Tapeout_2026/blob/eeg/dev/first_tapeout_eeg/gf180/size_estimate_ccia_ct.py) | 同（今の構成） |
| [`gf180/tools/archive/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/gf180/tools/archive) | 終わったランを外付けの SSD へ移す台本と、移したものの一覧 |
| [`GDSII/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/GDSII) | SKY130 版 |
| [`source/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/source) | SKY130 版の試行 |
| [`submission/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/submission) | SKY130 版（caravel） |
| [`scripts/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/scripts) | SKY130 版の台本 |
| [`share/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/share) | ngspice の参照の組 |
| [`tools/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/tools) | Magic の導入 |
| [`Presentations/`](https://github.com/Kosei-HATA/First_Tapeout_2026/tree/eeg/dev/first_tapeout_eeg/Presentations) | 発表の資料 |
<!-- END GENERATED other -->
