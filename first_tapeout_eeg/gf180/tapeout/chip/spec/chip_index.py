#!/usr/bin/env python3
"""The index of the final chip's design: the generated blocks of documentation/README.md (12/3; the user asked for
an index of everything the final chip, r15, involves, with absolute GitHub links).

Every link is an absolute GitHub link of branch eeg/dev (blob for a file, tree for a folder). The tables are this
script's lists; what the script checks is that the lists are true to the repository:
- every linked path is tracked in git (so the link works once pushed), a blob link is a file and a tree link a folder;
- every section link's anchor is an anchor of the target document (GitHub's heading slugs, computed here; the rule
  was compared with GitHub's rendered pages of the two final specs, 95 of 95 headings, on 12/3);
- every document of documentation/ is classified here, and every tracked file of the final design's folders is
  covered by an entry (its own or its folder's), so nothing is left out of the index;
- the two digital macros' RTL lists are read from their LibreLane configurations;
- the documents hold no link other than an absolute GitHub link.

usage: chip_index.py gen | fresh | selftest | online
  online  after a push: every section link against the anchors of GitHub's own rendered pages (gh api)
"""
import contextlib
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))          # the project folder (first_tapeout_eeg)
GH = "https://github.com/Kosei-HATA/First_Tapeout_2026"
BRANCH = "eeg/dev"
PROJ = "first_tapeout_eeg"
DOC = os.path.join(REPO, "documentation", "README.md")
ROOT_README = os.path.join(REPO, "README.md")
INDEX = "documentation/README.md"

D = "documentation/"
T = "gf180/tapeout/"
CS = D + "gf180_chip_final_spec_r15_20261201.md"
DS = D + "gf180_digital_final_spec_r15_20261130.md"
TR = D + "gf180_tapeout_tracker.md"
EV = D + "gf180_realistic_eval_20261028.md"
ASM = D + "gf180_chip_assembly_20261023.md"
DV = D + "gf180_digital_verification_20261024.md"
VC = D + "gf180_verification_coverage_20261029.md"
VIZ = D + "gf180_viz_20261024.md"
IO = D + "gf180_input_output_20261112.md"
ED = D + "gf180_electrode_dc_20261022.md"
PEXD = D + "gf180_pex_20261023.md"
LF = D + "gf180_layout_flow_20261023.md"
REQ15 = D + "gf180_digital_control_requirements_r15_20261127.md"
GDS = T + "chip/gds/chip_top_fill_r15_20261128.gds.gz"

GEN_KEYS = ("ident", "start", "topics", "blocks", "docs", "netlists", "digital", "layout", "chipdata", "sim", "pex",
            "digtest", "specs", "figures", "figscripts", "runs", "weekly", "other")


# ------------------------------------------------------------------ repository
def tracked():
    """the tracked files of the project, relative to the project folder"""
    out = subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True, text=True, check=True).stdout
    return set(out.split("\n")) - {""}


TRACKED = tracked          # the self-test swaps it


class Ctx:
    """one generation: the tracked files, the folders they imply and the problems found on the way"""

    def __init__(self):
        self.files = TRACKED()
        self.dirs = set()
        for f in self.files:
            parts = f.split("/")
            for i in range(1, len(parts)):
                self.dirs.add("/".join(parts[:i]))
        self.probs = []
        self.used = set()            # every path an entry links

    def url(self, rel):
        rel = rel.rstrip("/")
        if rel in self.files:
            kind = "blob"
        elif rel in self.dirs:
            kind = "tree"
        else:
            self.probs.append(f"{rel}: a linked path that is not tracked in git")
            kind = "blob"
        self.used.add(rel)
        return f"{GH}/{kind}/{BRANCH}/{PROJ}/{urllib.parse.quote(rel)}"

    def link(self, rel, text=None):
        rel = rel.rstrip("/")
        name = rel[len(T):] if rel.startswith(T) else rel[len(D):] if rel.startswith(D) else rel   # shown without
        name += "/" if rel in self.dirs else ""                                # the gf180/tapeout/ or documentation/ head
        return f"[{text or '`' + name + '`'}]({self.url(rel)})"

    def sec(self, rel, prefix, text):
        """a link to the heading of the document rel that starts with prefix"""
        u = self.url(rel)
        hit = [a for h, a in anchors(os.path.join(REPO, rel)) if h.startswith(prefix)]
        if len(hit) != 1:
            self.probs.append(f"{rel}: {len(hit)} headings start with {prefix!r}")
            return f"[{text}]({u})"
        return f"[{text}]({u}#{urllib.parse.quote(hit[0], safe='-_')})"


def slug(heading):
    """GitHub's anchor of a heading: lower case, letters / marks / numbers / hyphen / underscore kept, spaces to
    hyphens (compared with the rendered pages of the two final specs on 12/3: 95 of 95 the same)"""
    out = []
    for ch in heading.strip().lower():
        if ch in "-_ " or unicodedata.category(ch)[0] in "LMN":
            out.append(ch)
    return "".join(out).replace(" ", "-")


def anchors(path):
    """[(heading text, anchor)] of a Markdown file, a repeated anchor numbered as GitHub does (-1, -2, ...)"""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return []
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    seen, out = {}, []
    for m in re.finditer(r"^#{1,6} (.+)$", text, re.M):
        s = slug(m.group(1))
        k = seen.get(s, 0)
        seen[s] = k + 1
        out.append((m.group(1).strip(), s if k == 0 else f"{s}-{k}"))
    return out


def title(rel):
    try:
        for ln in open(os.path.join(REPO, rel), encoding="utf-8"):
            if ln.startswith("# "):
                return ln[2:].strip()
    except OSError:
        pass
    return "（見出しなし）"


# ------------------------------------------------------------------ the lists
# the documents of documentation/: class and what one uses it for. Every *.md of the folder needs one entry.
CLASSES = [("A", "最終仕様（まずここを読む）"), ("B", "今も参照する記録（最終のチップまで更新している）"),
           ("C", "設計の覚え書き（10/21〜26 の時点の値。最終の値は仕様書）"), ("D", "デジタル制御の経過の記録"),
           ("E", "対象外（旧い検討、SKY130 版）")]
DOCS = {
    "gf180_chip_final_spec_r15_20261201.md": ("A", "チップ全体とアナログ部の最終仕様。パッド、電源、各ブロック、性能、基板とホストへの要件、検証、制約"),
    "gf180_digital_final_spec_r15_20261130.md": ("A", "デジタル部の最終仕様。レジスタ、SPI、タイミング、シーケンサ、ホストの手順"),
    "gf180_tapeout_tracker.md": ("B", "作業管理表。項目ごとの状況、決定、ユーザーへの依頼（F）、リスク"),
    "gf180_chip_assembly_20261023.md": ("B", "チップの組み立ての記録。回ごとの変更、DRC／LVS、precheck、XOR"),
    "gf180_realistic_eval_20261028.md": ("B", "実際に近い条件での性能の記録。雑音、起動、ENOB、CMRR、PSRR、通し、デジタル側の結合"),
    "gf180_digital_verification_20261024.md": ("B", "デジタルの検証の記録。試験、ゲートレベル、チップの STA、変異の試験（第 9 節が 15 回目）"),
    "gf180_verification_coverage_20261029.md": ("B", "成り立つべきことと検査の対応表、穴の一覧（アナログの行は 11/19 まで）"),
    "gf180_viz_20261024.md": ("B", "図の説明（図の番号、読み方、台本）。図は 12 回目のものが中心"),
    "gf180_input_output_20261112.md": ("B", "電極の入力と DATA の対応（傾き、周波数、例の表）。12 回目の値"),
    "gf180_pex_20261023.md": ("B", "重要ブロックの PEX の確認の記録（寄生、配線抵抗、道具と流れ）"),
    "gf180_layout_flow_20261023.md": ("B", "レイアウトの進め方（道具、PDK の版、確かめた規則、生成器）"),
    "gf180_fgs_audit_20261210.md": ("B", "外部の提出候補 FGS と統合仕様書 v1.1 の監査（12/10）。r15 との差、パッドの変更とその電気的な影響、主催者の公開の要件、当方の検査の結果、追加の分析（全層の XOR、既定の基板との照合、電気的な規則、電源の配線の電流密度、入力の側のパッド、ボンドパッドの積層の比較、既定の基板でのワイヤ、層の密度、ラッチアップの規則（タップまでの距離、パッドに直結する拡散。B3）、規則書の全ての行と検査の突き合わせ、検査に入っていない規則の実測、ESD の放電経路の構成（B4）、押し込んだ電流の分担、最新の precheck 1.8.3 との差とその実行（Magic の DRC に残るスロットの規則の指摘。B5）、主催者の流れが検査する図形、ダミーの規則の直接の実行、ワイヤの欠けと結合、金属だけの接続、アンテナ比の余裕、1 個だけのビアと浮いた金属、ブロックの中の電源が 1 個のビアと細い配線を通る箇所（B6）、ダイへの光、B6 の配線の抵抗を入れたシミュレーション）、判定"),
    "gf180_verification_plan_20261021.md": ("C", "検証の進め方（L1〜L4 の段階）"),
    "gf180_gate1_20261023.md": ("C", "判断ゲート 1 の判断材料（利得配分、面積、DWA、電極オフセットの仕様）"),
    "gf180_area_estimate_20261021.md": ("C", "面積の見積もり（判断ゲート 1）"),
    "gf180_floorplan_20261022.md": ("C", "フロアプランとパッドの割り当ての初版、パッドリングの試作"),
    "gf180_afe_noise_20261022.md": ("C", "AFE の構成を決めた検討（雑音、歪み、ブランキング）"),
    "gf180_afe_clk_20261022.md": ("C", "AFE のクロックドライバの設計"),
    "gf180_afe_d6_fix_20261024.md": ("C", "PEX で見つかった AFE 側の直し"),
    "gf180_electrode_dc_20261022.md": ("C", "電極の DC オフセット対策（オフセット DAC）の検討と設計、使い方、追記"),
    "gf180_large_resistors_20261022.md": ("C", "大きな抵抗の扱い（DAC2 の電流源化など）"),
    "gf180_ota1_chopper_20261022.md": ("C", "ADC の OTA1 のチョッパの設計"),
    "gf180_quantizer_20261022.md": ("C", "量子化器の設計と確認"),
    "gf180_dac1_ref_20261022.md": ("C", "DAC1 と基準電圧の経路の設計"),
    "gf180_adc_d6_fix_20261023.md": ("C", "PEX で見つかった ADC 側の直し"),
    "gf180_test_decap_20261022.md": ("C", "評価用機能とデカップリングの計画"),
    "gf180_digital_control_requirements_r15_20261127.md": ("D", "15 回目の要件定義（決定と監査の経過つき）。ホストの手順の全文は第 5.4 節"),
    "gf180_digital_control_spec_r15_20261127.md": ("D", "15 回目の詳細仕様（経過つき）"),
    "gf180_digital_control_requirements_20261119.md": ("D", "14 回目までの要件定義"),
    "gf180_digital_control_spec_20261119.md": ("D", "14 回目までの詳細仕様"),
    "gf180_digital_control_audit_20261120.md": ("D", "デジタル制御の監査の記録（第 1〜48 回）"),
    "gf180_digital_control_review_20261119.md": ("D", "デジタル制御の見直し（11/19 の問題の一覧とたたき台）"),
    "gf180_digital_spi_proposal_20261008.md": ("E", "SPI の旧い案（10/8）"),
    "gf180_interface_req.md": ("E", "外部インターフェースの最初の要件（9/17）"),
    "gf180_e2e_integration.md": ("E", "旧い構成（SC の ADC）の統合の計画"),
    "gf180_feasibility.md": ("E", "GF180 への移植の検討（旧い構成）"),
    "afe_lownoise_study.md": ("E", "AFE の低雑音化の検討（9 月）"),
    "enob18_study.md": ("E", "18 bit の検討（9 月）"),
    "enob18_port_plan.md": ("E", "18 bit の移植の計画（10 月初め）"),
    "final_report_draft.md": ("E", "SKY130 版の報告書の下書き"),
    "rev2_integration.md": ("E", "SKY130 rev2 の統合"),
    "xlsx_matrix_results.md": ("E", "旧い検討の表の結果"),
}

# 1. where to start: (what, link maker)
START = [
    ("チップ全体とアナログ部の最終仕様", lambda c: c.link(CS, "gf180_chip_final_spec_r15_20261201.md"), "パッド、電源、ブロック、性能、要件、検証、制約"),
    ("デジタル部の最終仕様", lambda c: c.link(DS, "gf180_digital_final_spec_r15_20261130.md"), "レジスタ、SPI、タイミング、シーケンサ、ホストの手順"),
    ("作業管理表", lambda c: c.link(TR, "gf180_tapeout_tracker.md"), "今の状況、決定の経過、ユーザーへの依頼"),
    ("提出する GDS", lambda c: c.link(GDS) + "、" + c.link(T + "chip/gds/README.md", "版の一覧と sha256"), "15 回目の組み直し（11/28）"),
]

# 2. by question: (question, [(document, heading prefix, link text) ...], note)
TOPICS = [
    ("どのチップが最終版か、版ごとに何を変えたか", [(CS, "0.1 ", "チップ仕様 0.1"), (CS, "付録 A", "チップ仕様 付録 A"), (ASM, "組み直し（11/28", "組み立ての記録 11/28")], ""),
    ("全体の構成、ブロック図、主な仕様", [(CS, "1.1 ", "チップ仕様 1.1"), (CS, "1.2 ", "1.2"), (CS, "1.3 ", "1.3"), (DS, "1.2 ", "デジタル仕様 1.2")], ""),
    ("パッドの並び、向き、働き", [(CS, "2.1 ", "チップ仕様 2.1"), (DS, "1.3 ", "デジタル仕様 1.3")], "座標はダイの座標"),
    ("電源の電圧、電流、入れる順序", [(CS, "3.1 ", "チップ仕様 3.1"), (CS, "10. ", "10")], "AVDD はダイごとに合わせる"),
    ("基準電圧と VCM（外付けの値と容量）", [(CS, "3.2 ", "チップ仕様 3.2"), (CS, "3.3 ", "3.3"), (CS, "10. ", "10")], ""),
    ("クロックとフレームの中の時刻", [(CS, "3.4 ", "チップ仕様 3.4"), (DS, "1.1 ", "デジタル仕様 1.1"), (DS, "4.1 ", "4.1")], ""),
    ("基板に要るもの（レギュレータの雑音、電極、配線）", [(CS, "10. ", "チップ仕様 10"), (DS, "11. ", "デジタル仕様 11")], ""),
    ("起動からデータを読むまでのホストの手順", [(DS, "10. ", "デジタル仕様 10"), (CS, "11. ", "チップ仕様 11"), (REQ15, "5.4", "要件定義 5.4（全文）")], ""),
    ("レジスタの一覧、フィールド、命令", [(DS, "2.1 ", "デジタル仕様 2.1"), (DS, "2.2 ", "2.2"), (DS, "2.3 ", "2.3"), (DS, "2.4 ", "2.4")], ""),
    ("SPI のフレーム、時間、CRC、DRDY_N", [(DS, "3. ", "デジタル仕様 3"), (DS, "4.4 ", "4.4")], ""),
    ("DATA の意味（電極の電圧との対応、周波数特性）", [(CS, "1.2 ", "チップ仕様 1.2"), (IO, "要点", "入出力の対応")], "PF-11〜PF-13。入出力の対応は 12 回目の値"),
    ("雑音、ENOB、歪み、AVDD の窓", [(CS, "1.2 ", "チップ仕様 1.2"), (CS, "4.5 ", "4.5"), (EV, "雑音（", "評価の記録 雑音"), (EV, "フルスケールの正弦波での ENOB", "ENOB")], ""),
    ("CMRR、PSRR、入力インピーダンス", [(CS, "9. ", "チップ仕様 9"), (CS, "4.5 ", "4.5"), (EV, "同相の除去", "評価の記録 CMRR"), (EV, "電源の除去", "PSRR")], "13 回目の AFE で回し直した値"),
    ("起動と電源投入のふるまい", [(CS, "9. ", "チップ仕様 9"), (CS, "7.3 ", "7.3"), (DS, "4.3 ", "デジタル仕様 4.3"), (EV, "立ち上がり（", "評価の記録 立ち上がり")], ""),
    ("電極の DC オフセットの打ち消し（範囲、手順、限界）", [(CS, "5. ", "チップ仕様 5"), (DS, "2.4 ", "デジタル仕様 2.4"), (DS, "10.2 ", "10.2"), (ED, "使い方", "覚え書き 使い方")], "限界は LM-01〜LM-06"),
    ("AFE の回路、素子、調整", [(CS, "4. ", "チップ仕様 4")], ""),
    ("ADC の回路、素子、性能", [(CS, "6. ", "チップ仕様 6"), (DS, "7. ", "デジタル仕様 7")], ""),
    ("バイアスと調整（AFE_IBIAS、BOOST_TRIM）", [(CS, "7. ", "チップ仕様 7"), (CS, "4.4 ", "4.4")], ""),
    ("試験用の出力（ATP、RAW）", [(CS, "8. ", "チップ仕様 8"), (DS, "5.5 ", "デジタル仕様 5.5")], ""),
    ("シーケンサ、状態遷移、タイマ", [(DS, "6. ", "デジタル仕様 6"), (DS, "4.2 ", "4.2")], ""),
    ("データの経路（CIC、過負荷の検出、FIFO、最新値）", [(DS, "5. ", "デジタル仕様 5")], ""),
    ("アナログとデジタルの境目の信号", [(DS, "8. ", "デジタル仕様 8"), (CS, "1.1 ", "チップ仕様 1.1（図）")], ""),
    ("リセット", [(DS, "9. ", "デジタル仕様 9")], ""),
    ("検証の結果（DRC、LVS、precheck、STA）", [(CS, "12. ", "チップ仕様 12"), (ASM, "組み直し（11/28", "組み立ての記録 11/28"), (DV, "9. ", "デジタルの検証 9")], ""),
    ("デジタルの検証（試験、変異、ゲートレベル）", [(DS, "13. ", "デジタル仕様 13"), (DV, "9. ", "デジタルの検証 9")], ""),
    ("既知の制約と未決", [(CS, "13. ", "チップ仕様 13"), (DS, "14. ", "デジタル仕様 14"), (VC, "穴の一覧", "検査の対応表 穴の一覧")], ""),
    ("図（性能、レイアウト、波形）", [(VIZ, "図の決まり", "図の説明"), (INDEX, "7. ", "本書 7")], ""),
    ("設計データの場所と作り直し方", [(INDEX, "5. ", "本書 5"), (INDEX, "6. ", "本書 6"), (LF, "道具と PDK", "レイアウトの進め方")], ""),
]

# 3. by block: (block, [(label, [path or (doc, prefix, text)] ...)])
BLOCKS = [
    ("AFE（eeg_afe）", [
        ("仕様", [(CS, "4. ", "チップ仕様 4")]),
        ("ネットリスト", [T + "afe/eeg_afe.spice", T + "afe/make_afe_netlist.py"]),
        ("レイアウトの台本", [T + "layout/afe_lay.py", T + "layout/afecore_lay.py", T + "layout/afetg_lay.py", T + "layout/mim_arrays_lay.py"]),
        ("LVS の包みと GDS", [T + "layout/lvs/afe_top.spice", T + "layout/lvs/afe_tgin.spice", T + "layout/gds/afe_tgin.gds", T + "layout/gds/eeg_cin.gds"]),
        ("確認と評価の台本", [T + "sim/afe", T + "pex/pex_afe.py", T + "pex/afe_chip_noise.py", T + "pex/afe_startup.py", T + "pex/cmrr.py", T + "pex/psrr.py"]),
        ("設計の覚え書き", [D + "gf180_afe_noise_20261022.md", D + "gf180_afe_d6_fix_20261024.md"]),
    ]),
    ("AFE のクロックドライバ（eeg_afe_clk）", [
        ("仕様", [(CS, "4.6 ", "チップ仕様 4.6")]),
        ("ネットリスト", [T + "afe/eeg_afe_clk.spice"]),
        ("レイアウトの台本と GDS", [T + "layout/clkdrv_lay.py", T + "layout/gds/eeg_afe_clk.gds"]),
        ("確認の台本", [T + "sim/afe/clk_check.py", T + "sim/afe/supply_check.py", T + "digital/chip_sta/drive_check.py"]),
        ("設計の覚え書き", [D + "gf180_afe_clk_20261022.md", D + "gf180_test_decap_20261022.md"]),
    ]),
    ("オフセット DAC（eeg_afe の中）", [
        ("仕様", [(CS, "5. ", "チップ仕様 5"), (DS, "2.4 ", "デジタル仕様 2.4")]),
        ("ネットリスト", [T + "afe/eeg_afe.spice"]),
        ("レイアウトの台本、LVS の包み、GDS", [T + "layout/offdac_lay.py", T + "layout/lvs/offdac_p.spice", T + "layout/lvs/offdac_n.spice", T + "layout/gds/offdac_p.gds", T + "layout/gds/offdac_n.gds"]),
        ("確認と評価の台本", [T + "sim/afe/afe_offset.py", T + "pex/afe_saturation.py", T + "pex/afe_nr_step.py"]),
        ("設計の覚え書き", [D + "gf180_electrode_dc_20261022.md"]),
    ]),
    ("ADC（eeg_adc）", [
        ("仕様", [(CS, "6. ", "チップ仕様 6")]),
        ("ネットリスト", [T + "adc/eeg_adc.spice", T + "adc/eeg_adc_otas.spice", T + "adc/eeg_dac1.spice", T + "adc/eeg_dac2.spice", T + "adc/eeg_quantizer.spice", T + "adc/eeg_adc_clk.spice"]),
        ("レイアウトの台本", [T + "layout/adc_lay.py", T + "layout/ota_lay.py", T + "layout/rdac1_lay.py", T + "layout/dac2_lay.py", T + "layout/quant_lay.py", T + "layout/clkdrv_lay.py", T + "layout/mim_arrays_lay.py"]),
        ("LVS の包み", [T + "layout/lvs/adc_top.spice", T + "layout/lvs/adc_rdac.spice"]),
        ("GDS（部分）", [T + "layout/gds/adc_rdac.gds", T + "layout/gds/eeg_dac2.gds", T + "layout/gds/eeg_quantizer.gds", T + "layout/gds/eeg_adc_clk.gds", T + "layout/gds/gf180_inside_cascode_ota.gds", T + "layout/gds/gf180_ct_ota_tel16_cmfb.gds", T + "layout/gds/eeg_c1.gds", T + "layout/gds/eeg_c2.gds"]),
        ("確認と評価の台本", [T + "sim/adc_loop", T + "sim/dac1", T + "sim/quantizer", T + "pex/pex_adc.py", T + "pex/adc_block_mc.py", T + "pex/adc_beh_mc.py", T + "pex/enob_sine.py"]),
        ("設計の覚え書き", [D + "gf180_ota1_chopper_20261022.md", D + "gf180_quantizer_20261022.md", D + "gf180_dac1_ref_20261022.md", D + "gf180_adc_d6_fix_20261023.md", D + "gf180_large_resistors_20261022.md"]),
    ]),
    ("基準電圧の経路（eeg_ref）", [
        ("仕様", [(CS, "3.2 ", "チップ仕様 3.2")]),
        ("ネットリスト", [T + "adc/eeg_ref.spice"]),
        ("レイアウトの台本と GDS", [T + "layout/eeg_ref_lay.py", T + "layout/gds/eeg_ref.gds"]),
        ("確認の台本", [T + "sim/ref/ref_check.py", T + "sim/ref/ref_behav.py"]),
        ("設計の覚え書き", [D + "gf180_dac1_ref_20261022.md"]),
    ]),
    ("バイアス（eeg_bias）", [
        ("仕様", [(CS, "7. ", "チップ仕様 7")]),
        ("ネットリスト", [T + "bias/eeg_bias.spice"]),
        ("レイアウトの台本と GDS", [T + "layout/bias_lay.py", T + "layout/gds/eeg_bias.gds"]),
        ("確認の台本", [T + "sim/bias/bias_check.py", T + "pex/pex_chipnets.py"]),
    ]),
    ("試験用マルチプレクサ（eeg_testmux）", [
        ("仕様", [(CS, "8. ", "チップ仕様 8")]),
        ("ネットリスト", [T + "test/eeg_testmux.spice"]),
        ("レイアウトの台本と GDS", [T + "layout/testmux_lay.py", T + "layout/gds/eeg_testmux.gds"]),
        ("確認の台本", [T + "sim/test/testmux_check.py"]),
        ("設計の覚え書き", [D + "gf180_test_decap_20261022.md"]),
    ]),
    ("デジタル制御（eeg_digital_top、マクロ r15m13）", [
        ("仕様", [(DS, "0. ", "デジタル仕様")]),
        ("RTL と仕様源", [T + "rtl_r15", T + "rtl_r15/spec"]),
        ("マクロ（LibreLane の設定と出力）", [T + "digital/eeg_digital_top_r15", T + "layout/gds/r15"]),
        ("試験", [T + "rtl_r15/run_tests_r14.sh", T + "rtl_r15/tb", T + "digital/gl_r15", T + "digital/chip_sta"]),
        ("記録", [(DV, "9. ", "デジタルの検証 9"), D + "gf180_digital_control_requirements_r15_20261127.md", D + "gf180_digital_control_spec_r15_20261127.md"]),
    ]),
    ("ADC 側のデジタル部（eeg_adc_dig、マクロ f3）", [
        ("仕様", [(DS, "7. ", "デジタル仕様 7")]),
        ("RTL", [T + "rtl/eeg_adc_dig.sv", T + "rtl/eeg_therm2bin.sv", T + "rtl/eeg_dwa.sv"]),
        ("マクロ（LibreLane の設定と出力）", [T + "digital/eeg_adc_dig", T + "layout/gds/eeg_adc_dig.gds", T + "layout/gds/eeg_adc_dig.nl.v", T + "layout/gds/eeg_adc_dig.cdl", T + "layout/gds/eeg_adc_dig.lef"]),
        ("試験", [T + "digital/gl_r15/run_sys_r15.sh", T + "digital/chip_sta/strobe_check.py", T + "digital/chip_sta/dac1_brk_check.py"]),
    ]),
    ("コア（eeg_core）とチップ（chip_top、パッドリング）", [
        ("仕様", [(CS, "1.3 ", "チップ仕様 1.3"), (CS, "2. ", "2"), (CS, "12. ", "12")]),
        ("ネットリスト", [T + "chip/eeg_core.spice", T + "chip/make_core_netlist.py", T + "chip/eeg_chip.spice"]),
        ("組み立ての台本", [T + "layout/chip_lay.py", T + "layout/assemble.py", T + "layout/digrev.py", T + "chip/padring"]),
        ("GDS と precheck", [T + "chip/gds", T + "chip/precheck"]),
        ("記録", [D + "gf180_chip_assembly_20261023.md", D + "gf180_floorplan_20261022.md"]),
    ]),
]

# 5 and 6. the files of the final design: (path, what it is). A folder entry covers the files under it.
NETLISTS = [
    (T + "afe/eeg_afe.spice", "AFE（入力チョッパ、Cin、増幅器、オフセット DAC、出力チョッパ）"),
    (T + "afe/eeg_afe_clk.spice", "AFE のクロックドライバ"),
    (T + "afe/make_afe_netlist.py", "AFE のネットリストを作る台本（素子の値と MIM の模型はここ）"),
    (T + "adc/eeg_adc.spice", "ADC の最上位（RIN、C1、R21、C2、リセット、ADC_ZERO）"),
    (T + "adc/eeg_adc_otas.spice", "OTA1（チョッパ付き）と OTA2"),
    (T + "adc/eeg_dac1.spice", "DAC1（抵抗、共通ブレーク駆動）"),
    (T + "adc/eeg_dac2.spice", "DAC2（電流）"),
    (T + "adc/eeg_quantizer.spice", "量子化器（比較器 31 個とラダー）"),
    (T + "adc/eeg_adc_clk.spice", "OTA1 のチョッパのドライバ"),
    (T + "adc/eeg_ref.spice", "基準電圧のフィルタ"),
    (T + "bias/eeg_bias.spice", "バイアス"),
    (T + "test/eeg_testmux.spice", "試験用マルチプレクサ"),
    (T + "chip/eeg_core.spice", "コア（全ブロックの接続。コアの LVS の比べる相手）"),
    (T + "chip/eeg_chip.spice", "チップ全体（パッドリング込み。チップの LVS の比べる相手）"),
    (T + "chip/make_core_netlist.py", "コアのネットリストを作る台本"),
]
DIGITAL = [
    (T + "rtl_r15/eeg_digital_top.sv", "デジタル制御の最上位"),
    (T + "rtl_r15/eeg_seq.sv", "シーケンサ"),
    (T + "rtl_r15/eeg_regs.sv", "レジスタ"),
    (T + "rtl_r15/eeg_spi_slave.sv", "SPI"),
    (T + "rtl_r15/eeg_fifo.sv", "FIFO"),
    (T + "rtl_r15/eeg_ovl.sv", "過負荷の検出"),
    (T + "rtl_r15/eeg_cic3.sv", "CIC"),
    (T + "rtl_r15/eeg_clkgen.sv", "クロックとフレームの生成"),
    (T + "rtl/eeg_chop1.sv", "CHOP1 の生成（r15 のマクロも使う）"),
    (T + "rtl/eeg_rnd_sat.sv", "丸めと飽和（r15 のマクロも使う）"),
    (T + "rtl/eeg_raw.sv", "RAW の出力（r15 のマクロも使う）"),
    (T + "rtl/eeg_adc_dig.sv", "ADC 側のデジタル部の最上位"),
    (T + "rtl/eeg_therm2bin.sv", "TH から符号へ"),
    (T + "rtl/eeg_dwa.sv", "DWA"),
    (T + "rtl_r15/spec/regmap.py", "仕様源：レジスタ表（RTL の定義と文書の表を生成）"),
    (T + "rtl_r15/spec/fsm_spec.py", "仕様源：状態遷移表、フレームの時刻、タイマ"),
    (T + "rtl_r15/spec/wave.py", "仕様源：タイミング図"),
    (T + "rtl_r15/spec", "仕様源から生成した定義、状態遷移図、タイミング図"),
    (T + "digital/eeg_digital_top_r15", "eeg_digital_top の LibreLane の設定、マクロの作り方と入れ方（README）"),
    (T + "digital/eeg_adc_dig", "eeg_adc_dig の LibreLane の設定"),
    (T + "digital/pnl2cdl.py", "マクロのネットリストをチップの LVS 用の CDL にする"),
    (T + "digital/README_rerun_20261119.md", "マクロの作り直しの手順の覚え書き"),
    (T + "layout/gds/r15", "r15m13 のマクロ（GDS、LEF、ネットリスト、CDL、sha256）"),
    (T + "rtl/model", "ADC のループの行動モデルと CIC の基準の模型（試験の入力を作る）"),
]
LAYOUT = [
    (T + "layout/gf180lay.py", "共通の道具（PDK のセルの配置、DRC／LVS の実行、CDL の書き出し、PDK の場所）"),
    (T + "layout/fets.py", "3.3 V 素子の生成（MOS のフィンガ、基板の接続）"),
    (T + "layout/analog.py", "アナログのセル（ガード付きの MOS の列、ポリ抵抗）"),
    (T + "layout/logic.py", "アナログブロックの中の論理セル"),
    (T + "layout/blocks.py", "ブロックの組み立ての補助（セルの行、端子、電源の帯）"),
    (T + "layout/netblock.py", "ネットリストから論理のブロックを配置配線する"),
    (T + "layout/route.py", "格子の配線器"),
    (T + "layout/assemble.py", "完成したブロックの GDS の組み立て"),
    (T + "layout/mim_arrays_lay.py", "MIM の容量の配列（Cin、C1、C2 など）"),
    (T + "layout/afe_lay.py", "AFE（afe_top）"),
    (T + "layout/afecore_lay.py", "AFE の増幅器のコア（13 回目の加算点の交互の配線を含む）"),
    (T + "layout/afetg_lay.py", "AFE の入力チョッパの TG"),
    (T + "layout/offdac_lay.py", "オフセット DAC"),
    (T + "layout/clkdrv_lay.py", "クロックドライバ（eeg_afe_clk、eeg_adc_clk）"),
    (T + "layout/adc_lay.py", "ADC（adc_top）"),
    (T + "layout/ota_lay.py", "ADC の OTA1、OTA2"),
    (T + "layout/rdac1_lay.py", "RIN、DAC1、R21 の抵抗（adc_rdac）"),
    (T + "layout/dac2_lay.py", "DAC2"),
    (T + "layout/quant_lay.py", "量子化器"),
    (T + "layout/eeg_ref_lay.py", "基準電圧のフィルタ"),
    (T + "layout/bias_lay.py", "バイアス"),
    (T + "layout/testmux_lay.py", "試験用マルチプレクサ"),
    (T + "layout/chip_lay.py", "チップの最上位（パッドリング、配置と配線、穴埋め、DRC／LVS、チップのネットリスト）"),
    (T + "layout/digrev.py", "チップが使うデジタル制御のマクロの版の選択（EEG_DIG_REV）"),
    (T + "layout/chip_xor.py", "二つのチップの GDS の層ごとの XOR"),
    (T + "layout/crossings.py", "敏感な網と切り替わる線の交差の洗い出し"),
    (T + "layout/lvsdiag.py", "KLayout の LVS のデータベースの要約"),
    (T + "layout/render.py", "GDS を PDK の色で画像にする"),
    (T + "layout/lvs", "レイアウトのブロックの LVS 用の包みのネットリスト"),
    (T + "layout/shims", "LVS のデッキの設定（深い階層）と層の対応"),
    (T + "layout/gds", "ブロックの GDS と、デジタルのマクロの GDS、LEF、ネットリスト（r15/ が今のマクロ、r14/ は前のマクロ）"),
]
CHIPDATA = [
    (GDS, "提出する GDS（15 回目の組み直し、穴埋めのあと）"),
    (T + "chip/gds", "版ごとの GDS（r6〜r15）と README（sha256、作り方）"),
    (T + "chip/padring", "パッドリング（パッドの座標と形、GDS）"),
    (T + "chip/precheck/run_precheck.sh", "wafer.space の precheck の実行（--slot 1x0p5 --cob）"),
    (T + "chip/precheck/magic_check.py", "precheck と同じ Magic DRC の単独の実行"),
    (T + "chip/precheck/magic_drc.tcl", "その Magic の台本"),
    (T + "chip/precheck/cup_check.py", "CUP（パッドの下の回路の規則）の確認"),
    (T + "chip/audit_fgs", "外部の提出候補 FGS（12/10）の監査の台本（r15 とのセルごとの突き合わせ、パッドの寸法、当方の検査に通す準備、パッドのセルの網と抽出したネットリストの同一性の確認、マクロとパッドの間の網、ボンドパッドの抵抗・電流密度・容量、全層の平坦な XOR、GDS の記録の点検、テンプレートと既定の基板との照合、抽出したネットリストの電気的な規則、電源の配線の電流密度、入力の側のパッド、開口の下の層と 3 種のパッドの積層、既定の基板でのワイヤ、層の密度の余裕、タップまでの距離、パッドに直結する拡散、規則書の行と検査の突き合わせ、検査に入っていない規則の実測、抵抗の上の金属、ESD の放電経路、押し込んだ電流の分担、precheck の二つの版の比較と 1.8.3 の実行、スロットの規則の三つの読み方と Magic の試験、流れの出力との差、ダミーの規則の集計、台本が読まない層、ワイヤの欠けと結合、金属だけの接続、アンテナ比の独立な計算と台本との照合、1 個だけのビアと浮いた金属、パッドの網が頼る 1 個のビア、電源の最小カットと電圧降下、金属の覆いと光、B6 の電源の抵抗の網の書き出し、図）"),
]
SIM = [
    (T + "sim/afe/afe_noise.py", "AFE の雑音（静止した相の解析と高調波の和）"),
    (T + "sim/afe/afe_bias_noise.py", "実際のバイアス回路での AFE の雑音"),
    (T + "sim/afe/afe_blank_noise.py", "出力チョッパのブランキングによる雑音の折り返し"),
    (T + "sim/afe/afe_chop_gain.py", "チョッパ動作の過渡の利得"),
    (T + "sim/afe/afe_chop_distortion.py", "チョッパ動作での歪み"),
    (T + "sim/afe/afe_distortion.py", "静止した相の静的な歪み"),
    (T + "sim/afe/afe_margin_map.py", "角、電源、BOOST_TRIM、AFE_IBIAS ごとの飽和の余裕"),
    (T + "sim/afe/afe_offset.py", "電極のオフセットの打ち消し（オフセット DAC）"),
    (T + "sim/afe/clk_check.py", "AFE のクロックドライバの時刻"),
    (T + "sim/afe/supply_check.py", "AFE のクロックドライバの電源"),
    (T + "sim/adc_loop/adc_deck.py", "トランジスタの ADC のループのデッキ"),
    (T + "sim/adc_loop/make_deck.py", "ADC のループの作業用のデッキ"),
    (T + "sim/adc_loop/analyze_tone.py", "ループの高調波の解析"),
    (T + "sim/adc_loop/adc_headroom.py", "ADC の入力の余裕（行動モデル）"),
    (T + "sim/adc_loop/aclk_check.py", "OTA1 のチョッパのドライバの時刻"),
    (T + "sim/adc_loop/chop1_fold.py", "OTA1 のチョッパの縁による帯域内の誤差"),
    (T + "sim/adc_loop/ota1_edge.py", "OTA1 のチョッパの 1 回の縁の電荷の誤差"),
    (T + "sim/adc_loop/ota1_noise.py", "OTA1 の雑音"),
    (T + "sim/adc_loop/otas_ideal.spice", "理想の OTA の模型"),
    (T + "sim/adc_loop/quantizer_ideal.spice", "理想の量子化器の模型"),
    (T + "sim/dac1/dac1_check.py", "DAC1 の確認"),
    (T + "sim/dac1/eld_mixed.py", "DAC1 と DAC2 の遅れの違うループ（行動モデル）"),
    (T + "sim/dac1/ppolyf_u_study.py", "RIN と DAC1 を ppolyf_u にする検討（11 回目の変更の元）"),
    (T + "sim/quantizer/qcmp_check.py", "比較器 1 個の確認"),
    (T + "sim/quantizer/quantizer_check.py", "量子化器の全体の確認"),
    (T + "sim/quantizer/quantizer_spec.py", "量子化器への要求（行動モデルから）"),
    (T + "sim/ref/ref_check.py", "基準電圧のフィルタの確認"),
    (T + "sim/ref/ref_behav.py", "基準電圧の経路の行動モデルの確認"),
    (T + "sim/bias/bias_check.py", "バイアスの単体の確認"),
    (T + "sim/test/testmux_check.py", "試験用マルチプレクサの DC の確認"),
    (T + "sim/e2e/e2e_deck.py", "短い窓のトランジスタの E2E のデッキ"),
    (T + "sim/e2e/tr_window.py", "短い窓の確認"),
    (T + "sim/mim_mm.spice", "MIM のずれの模型"),
    (T + "sim/moscap_lin.spice", "MOS 容量の線形の模型"),
]
PEX = [
    (T + "pex/pex.py", "重要ブロックの寄生容量の抽出"),
    (T + "pex/pex_afe.py", "寄生の有無での AFE"),
    (T + "pex/pex_adc.py", "寄生の有無での ADC のループ"),
    (T + "pex/pex_benches.py", "寄生の有無での DAC1 と OTA1 のチョッパ"),
    (T + "pex/pex_e2e.py", "寄生込みの短い窓の E2E"),
    (T + "pex/plot_e2e.py", "その図と表"),
    (T + "pex/pex_rin.py", "電極の信号の経路の配線抵抗"),
    (T + "pex/pex_chipwin.py", "チップの配線の数本の網の容量（窓の中）"),
    (T + "pex/pex_chipnets.py", "チップの水準の模型（抽出したバイアス、基準、配線）"),
    (T + "pex/supply_check.py", "GDS のみからの電源の接続の確認"),
    (T + "pex/viz_data.py", "ボード線図とスミスチャートのデータ"),
    (T + "pex/afe_startup.py", "電源投入からの AFE の起動（実際の条件の台の基本）"),
    (T + "pex/startup_probe.py", "起動のランの探りの回し直し"),
    (T + "pex/afe_chip_noise.py", "チップの動作点での AFE の雑音"),
    (T + "pex/afe_dcpath.py", "チョッパの相ごとの出力と DC 経路"),
    (T + "pex/afe_trim_start.py", "ブースタのトリムを書いた解除"),
    (T + "pex/afe_saturation.py", "電極のオフセットのある最初の電源投入"),
    (T + "pex/afe_nr_step.py", "AFE_RST なしのオフセット DAC の 1 段（APPLY_NR）"),
    (T + "pex/powerup_checks.py", "角、AVDD ±5 %、電源の立ち上がりの速さでの電源投入"),
    (T + "pex/cmrr.py", "同相の除去（CMRR）"),
    (T + "pex/psrr.py", "電源の除去（PSRR）"),
    (T + "pex/psrr_diag.py", "PSRR の診断（変換の出どころ）"),
    (T + "pex/e2e_startup.py", "電源投入から CIC までの通し"),
    (T + "pex/digital_noise.py", "デジタル側の電源の雑音とアナログへの結合"),
    (T + "pex/enob_sine.py", "正弦波の ENOB（抽出したブロックの鎖）"),
    (T + "pex/adc_block_mc.py", "ADC の重要ブロックのモンテカルロ（抽出）"),
    (T + "pex/adc_beh_mc.py", "ばらつきを入れた ADC の帯域内の SNDR（行動モデル）"),
    (T + "pex/adc_loop_mc.py", "ばらつきを入れたトランジスタのループ"),
    (T + "pex/adc_flicker.py", "ポリ抵抗の 1/f 雑音"),
    (T + "pex/adc_overload.py", "ADC の過負荷からの戻り（抽出）"),
    (T + "pex/adc_overload_beh.py", "同（行動モデル、ダイと状態のばらつき）"),
    (T + "pex/ota_static.py", "OTA の静的な伝達"),
    (T + "pex/ota_distortion.py", "OTA による ADC の歪み"),
    (T + "pex/supply_r.py", "ブロックの中の電源の配線とビアの抵抗（B6）を入れた OTA1、AFE のブースター、ADC のループ（FGS の監査、12/12）"),
    (T + "pex/supply_r_bias.py", "バイアスのブロックの電源の網（B6）を入れた OTA1 と AFE、電源のパッドの電流の場合の表（FGS の監査、12/12）"),
    (T + "pex/supply_r_bias_tables.py", "supply_r_bias.py の結果のファイルから、FGS の監査の報告書の 4.9 節の表を書き出す（12/12）"),
    (T + "pex/ota1_bw.py", "OTA1 の帯域を入れた ADC のループの模型と、その模型でのサイン波の試験（FGS の監査、12/12）"),
    (T + "pex/supply_r_chop.py", "ブースターの幹の抵抗を入れた、チョッパを動かした AFE の過渡（リップル。FGS の監査、12/12）"),
    (T + "pex/supply_r_quant.py", "量子化器の DVDD に抵抗を入れた静的なしきい値と、バイアスのブロックが出す DAC2 の基準と量子化器のバイアスの電流の DC の実行（FGS の監査、12/12）"),
    (T + "pex/supply_r_start.py", "電源の網（B6）を入れた、電源の立ち上がりからの起動の過渡と、バイアスのブロックの DC の掃引（FGS の監査、12/12）"),
    (T + "pex/supply_r_qtree.py", "量子化器の DVDD の網（B6）を入れた静的なしきい値の台（しきい値、泡、比較器ごとの DVDD、判定の遅れ。FGS の監査、12/12）"),
    (T + "pex/supply_r_round9_tables.py", "FGS の監査の報告書の 4.10 節の表を、結果のファイルから書き出す（12/12）"),
    (T + "pex/adc_spike", "VER-07 の診断（ss のブランキング明けのスパイクと ADC）"),
]
DIGTEST = [
    (T + "rtl_r15/run_tests_r14.sh", "仕様の検査と全ての RTL の試験（spec の群に本書と二冊の仕様書の照合を含む）"),
    (T + "rtl_r15/run_e2e_r15.sh", "符号の流れの通し（VER-04）"),
    (T + "rtl_r15/run_host_r15.sh", "ホストの模型と 2 個のチップ（VER-06）"),
    (T + "rtl_r15/run_fullmut_r15.sh", "全変異の試験"),
    (T + "rtl_r15/run_fullmut_r14.sh", "同（r14 由来の群）"),
    (T + "rtl_r15/tb", "試験台、照合の台本、変異の台本、ホストの模型"),
    (T + "digital/gl_r15", "ゲートレベル（並走、SDF、ADC との組、波形と仕様の図の照合、等価性の証明 eqy/）"),
    (T + "digital/chip_sta", "チップの配線を含めた STA と、トランジスタの水準の確かめ（TH、DAC1、長い線、クロストーク）"),
    (T + "digital/power", "マクロの電力と、縁ごとの電流の形（電源の雑音のデッキの入力）"),
]
SPECS = [
    (T + "chip/spec/chip_spec.py", "チップ仕様の表と図の生成と照合"),
    (T + "chip/spec/chip_records.py", "チップ仕様の性能、要件、制約の行と、拠る記録の文"),
    (T + "chip/spec/chip_index.py", "本書の生成と照合"),
    (T + "rtl_r15/spec/final_spec.py", "デジタル仕様の表と図の生成と照合"),
]
# 7. figures: folder -> what
FIGURES = [
    (D + "figures/gf180/fgs_20261210", "外部の提出候補 FGS の監査（12/10）：r15 との差、変えたパッドと規則、パッドの電気的な影響、追加の分析（全層の XOR、電流密度、ワイヤ、密度、タップまでの距離、規則書と検査の突き合わせ、ESD の経路と電流の分担、precheck 1.8.3 とスロットの規則、ワイヤと金属だけの接続、主催者の流れが検査する図形、アンテナ比と光、1 個のビアに頼る電源、その抵抗を入れた OTA1・AFE のブースター・ADC のループ）"),
    (D + "figures/gf180/r15_20261128", "15 回目：図 44（CMRR、13 回目の AFE）、59〜62（マクロの波形、通し、ホストの模型）"),
    (D + "figures/gf180/r14_20261124", "14 回目：図 53〜58（マクロ、XOR、チップの STA、トランジスタの確かめ、デジタル側の雑音）"),
    (D + "figures/gf180/r13_20261119", "13 回目：図 46（PSRR）、48〜52（クロックの線、APPLY_NR、VER-07）"),
    (D + "figures/gf180/r12_20261113", "12 回目：図 1〜47 のひとそろい（viz/）、レイアウト（layout/）、寄生込みの E2E（e2e_pex/）"),
    (D + "figures/README.md", "図の置き場所の決まりと、版ごとのフォルダの一覧"),
    (D + "figures/gf180", "それ以前の版と計画の図（plan_*、r0〜r10）"),
]
# the figure scripts: (script, figures, what)
FIGSCRIPTS = [
    ("figs.py", "1〜24 ほか", "配置と配線、層ごとの配線などの静的な図"),
    ("figs_perf.py", "25〜33 ほか", "性能の図（起動、雑音、E2E、入力と DATA の対応）"),
    ("layout_views.py", "—", "KLayout で描いたレイアウトの図"),
    ("extract.py", "—", "図のためのレイアウトのデータの取り出し"),
    ("vizstyle.py", "—", "図の共通の見た目"),
    ("crossings_fig.py", "34", "敏感な網の下の切り替わる線"),
    ("enob_fig.py", "35", "正弦波の ENOB"),
    ("ota_fig.py", "36", "OTA による ADC の歪み"),
    ("powerup_fig.py", "37", "角と電源の立ち上がりでの電源投入"),
    ("corner_start_fig.py", "38", "角での AFE の解除"),
    ("saturation_fig.py", "39", "オフセットのある最初の電源投入"),
    ("overload_fig.py", "40", "ADC の過負荷からの戻り"),
    ("afe_window_fig.py", "41", "AFE の AVDD の窓"),
    ("afe_noise_avdd_fig.py", "42", "AFE の雑音と AVDD、BOOST_TRIM"),
    ("margin_fig.py", "43", "PDK にない係数への余裕"),
    ("cmrr_fig.py", "44", "CMRR と電極の不釣り合い"),
    ("electrode_start_fig.py", "45", "抵抗と容量のある電極での最初の電源投入"),
    ("psrr_fig.py", "46", "PSRR"),
    ("psrr_diag_fig.py", "47", "PSRR の変換の出どころ"),
    ("clocklines_fig.py", "48", "敏感な網の近くのクロックとデータの線"),
    ("nrstep_fig.py", "49", "AFE_RST なしのオフセット DAC の 1 段"),
    ("ver07_fig.py", "50", "VER-07（アナログのデッキ）"),
    ("ver07_spike_fig.py", "51", "VER-07 の診断（ブランキング明けのスパイク）"),
    ("ver07_chop1_fig.py", "52", "VER-07 の診断（CHOP1 の縁）"),
    ("r14_macro_fig.py", "53", "r14 のマクロ"),
    ("r14_xor_fig.py", "54", "14 回目と 13 回目の XOR"),
    ("r14_chip_sta_fig.py", "55", "チップの STA"),
    ("r14_transistor_fig.py", "56", "長い線のトランジスタの確かめ"),
    ("r14_digital_noise_fig.py", "57", "デジタル側の雑音"),
    ("r14_adc_sys_fig.py", "58", "eeg_adc_dig とマクロの組"),
    ("r15_waveform_fig.py", "59、60", "r15 のマクロの端子の波形と仕様の図"),
    ("r15_e2e_fig.py", "61", "r15 の RTL と符号の流れの通し"),
    ("r15_host_fig.py", "62", "ホストの模型と 2 個のチップ"),
]
# 10. not part of the final chip: (path, what)
OTHER = [
    (T + "rtl", "13 回目までのデジタル。eeg_adc_dig の RTL と共用の 3 ファイル（5.2）のほかは今のチップで使わない"),
    (T + "rtl_r14", "14 回目のデジタル（r15 の元）"),
    (T + "digital/eeg_digital_top", "13 回目までのマクロの設定"),
    (T + "digital/eeg_digital_top_r14", "14 回目のマクロの設定と試行"),
    (T + "digital/gl_r14", "14 回目のゲートレベル（r15 の台の生成元）"),
    (T + "import_20261021", "独立環境（Codex）の 10/20〜21 の候補の取り込み（設計の起点）"),
    (T + "viz/data", "図の表示用のデータ（版ごと：data、data_r9、data_r10、data_r12、data_r13）"),
    (T + "viz/data_r9", "同"), (T + "viz/data_r10", "同"), (T + "viz/data_r12", "同"), (T + "viz/data_r13", "同"),
    ("gf180/Test-2-4-delivery_20261112", "後輩の設計（Test-2-4）の納品物。11/12 に比べた"),
    ("gf180/Test-2-4-delivery_20261112.md", "その説明"),
    ("gf180/behavioral", "移植の検討のころの行動モデル"),
    ("gf180/sim", "移植の検討のころの回路（旧い構成）"),
    ("gf180/pex", "PEX の能力の実証（9 月）"),
    ("gf180/klayout", "同、レイアウトの試し"),
    ("gf180/gds", "同、GDS"),
    ("gf180/area_by_function.py", "面積の見積もりの図（判断ゲート 1）"),
    ("gf180/floorplan_half_height.py", "フロアプランの初版の図"),
    ("gf180/size_estimate.py", "面積の見積もりの台本（判断ゲート 1）"),
    ("gf180/size_estimate_ccia_ct.py", "同（今の構成）"),
    ("gf180/tools/archive", "終わったランを外付けの SSD へ移す台本と、移したものの一覧"),
    ("GDSII", "SKY130 版"), ("source", "SKY130 版の試行"), ("submission", "SKY130 版（caravel）"), ("scripts", "SKY130 版の台本"),
    ("share", "ngspice の参照の組"), ("tools", "Magic の導入"), ("Presentations", "発表の資料"),
]
# the folders whose every tracked file must be covered by an entry above (its own or a folder's)
COVER = [T + "afe", T + "adc", T + "bias", T + "test", T + "chip", T + "layout", T + "sim", T + "pex", T + "digital",
         T + "rtl", T + "rtl_r14", T + "rtl_r15", T + "import_20261021", T + "viz", "gf180"]
RUNS = [
    ("`gf180/tapeout/layout/runs/chip_top_r15/`", "15 回目の組み立ての出力（GDS、DRC、LVS、precheck、XOR のログ）"),
    ("`gf180/tapeout/pex/runs/`", "抽出と評価のラン（起動、CMRR、PSRR、通し、デジタル側の雑音など）"),
    ("`gf180/tapeout/digital/eeg_digital_top_r15/runs/r15m13_20261128/`", "マクロ r15m13 の LibreLane のラン"),
    ("`gf180/tapeout/rtl_r15/build/`", "RTL の試験と変異の試験の出力"),
    ("`/Volumes/mukigani/first_tapeout_archive/`", "終わったランを移した外付けの SSD（元の場所にはリンクが残る）"),
]


# ------------------------------------------------------------------ blocks of the document
def macro_rtl(c, cfg):
    """the RTL files a LibreLane configuration names (VERILOG_FILES), as project paths"""
    path = os.path.join(REPO, cfg)
    out, inside = [], False
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
    except OSError:
        c.probs.append(f"{cfg}: unreadable")
        return out
    for ln in lines:
        if ln.startswith("VERILOG_FILES:"):
            inside = True
        elif inside and ln.startswith("- dir::"):
            out.append(os.path.normpath(os.path.join(os.path.dirname(cfg), ln[len("- dir::"):].strip())))
        elif inside:
            break
    if not out:
        c.probs.append(f"{cfg}: no VERILOG_FILES")
    return out


def table(c, rows, head=("ファイル", "中身")):
    out = [f"| {head[0]} | {head[1]} |", "|---|---|"]
    out += [f"| {c.link(p)} | {what} |" for p, what in rows]
    return "\n".join(out)


def ref(c, x):
    return c.sec(*x) if isinstance(x, tuple) else c.link(x)


def blocks():
    c = Ctx()
    b = {}
    gz = os.path.join(REPO, GDS)
    try:
        h = hashlib.sha256(open(gz, "rb").read()).hexdigest()
        size = os.path.getsize(gz)
    except OSError:
        h, size = "?", 0
        c.probs.append(f"{GDS}: unreadable")
    b["ident"] = "\n".join([
        f"- 最終版は 15 回目のチップ（r15）の 11/28 の組み直し。提出する GDS は {c.link(GDS)}（{size:,} バイト、sha256 `{h}`）。",
        f"- アナログ部は 13 回目の AFE と 12 回目までのその他のブロック、デジタル制御はマクロ r15m13、ADC 側のデジタル部はマクロ f3（{c.sec(CS, '付録 A', '版の経過')}）。",
    ])
    b["start"] = "\n".join(["| 見るもの | 場所 | 中身 |", "|---|---|---|"] + [f"| {a} | {f(c)} | {w} |" for a, f, w in START])
    rows = ["| 知りたいこと | 見る場所 | 補足 |", "|---|---|---|"]
    label = {CS: "チップ仕様 ", DS: "デジタル仕様 "}
    for q, refs, note in TOPICS:                      # a bare section number gets its document's name
        full = [(d, p, label.get(d, "") + t if re.fullmatch(r"[\d.]+", t) else t) for d, p, t in refs]
        rows.append(f"| {q} | {'、'.join(c.sec(*r) for r in full)} | {note} |")
    b["topics"] = "\n".join(rows)
    out = []
    for name, items in BLOCKS:
        out.append(f"**{name}**")
        out.append("")
        for label, refs in items:
            out.append(f"- {label}：{'、'.join(ref(c, r) for r in refs)}")
        out.append("")
    b["blocks"] = "\n".join(out).rstrip("\n")
    # the documents by class
    docs = sorted(f[len(D):] for f in c.files if f.startswith(D) and f.count("/") == 1 and f.endswith(".md") and f != INDEX)
    for x in docs:
        if x not in DOCS:
            c.probs.append(f"{D}{x}: a document that the index does not classify (DOCS)")
    for x in DOCS:
        if x not in docs:
            c.probs.append(f"{D}{x}: classified in DOCS, but no such document")
    out = []
    for key, name in CLASSES:
        out += [f"**{name}**", "", "| 文書 | 題 | 使いどころ |", "|---|---|---|"]
        for x in docs:
            if DOCS.get(x, ("?",))[0] == key:
                out.append(f"| {c.link(D + x)} | {title(D + x)} | {DOCS[x][1]} |")
        out.append("")
    b["docs"] = "\n".join(out).rstrip("\n")
    b["netlists"] = table(c, NETLISTS)
    # the macros' RTL as their LibreLane configurations name it
    listed = {p for p, _ in DIGITAL}
    for cfg in (T + "digital/eeg_digital_top_r15/config.yaml", T + "digital/eeg_adc_dig/config.yaml"):
        for f in macro_rtl(c, cfg):
            if f not in listed:
                c.probs.append(f"{f}: RTL of {cfg} that the digital list does not name")
    b["digital"] = table(c, DIGITAL)
    b["layout"] = table(c, LAYOUT)
    b["chipdata"] = table(c, CHIPDATA)
    b["sim"] = table(c, SIM, ("台本", "確かめるもの"))
    b["pex"] = table(c, PEX, ("台本", "確かめるもの"))
    b["digtest"] = table(c, DIGTEST, ("場所", "中身"))
    b["specs"] = table(c, SPECS, ("台本", "中身"))
    b["figures"] = table(c, FIGURES, ("場所", "中身"))
    viz = sorted(f for f in c.files if f.startswith(T + "viz/") and f.count("/") == 3)
    named = {T + "viz/" + s for s, _, _ in FIGSCRIPTS}
    for f in viz:
        if f not in named:
            c.probs.append(f"{f}: a figure script that the index does not name (FIGSCRIPTS)")
    b["figscripts"] = "\n".join(["| 図の番号 | 台本 | 図の中身 |", "|---|---|---|"] +
                                [f"| {n} | {c.link(T + 'viz/' + s)} | {w} |" for s, n, w in FIGSCRIPTS])
    b["runs"] = "\n".join(["| 場所（git の外） | 中身 |", "|---|---|"] + [f"| {p} | {w} |" for p, w in RUNS])
    wr = sorted(f for f in c.files if f.startswith(D + "weekly_reports/") and f.endswith(".md"))
    b["weekly"] = "、".join(c.link(f, os.path.basename(f)[3:-3]) for f in wr) + "。" if wr else "（なし）"
    b["other"] = table(c, OTHER, ("場所", "中身"))
    # nothing of the final design's folders is left out
    covered = sorted(c.used, key=len)
    for f in sorted(c.files):
        if os.path.basename(f).startswith(".") or "/venv" in f or "/." in f:
            continue
        if not any(f == d or f.startswith(d + "/") for d in COVER):
            continue
        if not any(f == u or f.startswith(u + "/") for u in covered):
            c.probs.append(f"{f}: a file of the design's folders that no entry of the index covers")
    return b, c


# ------------------------------------------------------------------ document
def marker_problems(doc):
    probs = []
    for k in sorted(set(re.findall(r"<!-- (?:BEGIN|END) GENERATED (\S+) -->", doc)) - set(GEN_KEYS)):
        probs.append(f"a marker of {k!r}, which this script does not write")
    for k in GEN_KEYS:
        a, e = f"<!-- BEGIN GENERATED {k} -->", f"<!-- END GENERATED {k} -->"
        na, ne = doc.count(a), doc.count(e)
        if na != 1 or ne != 1 or doc.index(a) > doc.index(e):
            probs.append(f"{k}: {na} BEGIN and {ne} END markers")
    order = [k for k in re.findall(r"<!-- BEGIN GENERATED (\S+) -->", doc) if k in GEN_KEYS]
    if order != [k for k in GEN_KEYS if k in order]:
        probs.append("generated blocks out of the order of GEN_KEYS")
    return probs


LINK = re.compile(r"\]\(([^)\s]+)\)")


def link_problems(name, text, c):
    """every link of a document: an absolute GitHub link of this branch to a tracked path, its anchor a real one"""
    probs = []
    base = f"{GH}/"
    for u in LINK.findall(text):
        m = re.fullmatch(re.escape(base) + r"(blob|tree)/" + re.escape(BRANCH) + "/" + PROJ + r"/([^#]*)(?:#(.*))?", u)
        if not m:
            probs.append(f"{name}: a link that is no absolute GitHub link of {BRANCH}: {u}")
            continue
        kind, rel, frag = m.group(1), urllib.parse.unquote(m.group(2)).rstrip("/"), m.group(3)
        if kind == "blob" and rel not in c.files:
            probs.append(f"{name}: a blob link to {rel}, which is no tracked file")
        if kind == "tree" and rel not in c.dirs:
            probs.append(f"{name}: a tree link to {rel}, which is no folder of tracked files")
        if frag is not None:
            have = {a for _, a in anchors(os.path.join(REPO, rel))}
            if rel == INDEX:
                have |= {a for _, a in anchors(DOC)}
            if urllib.parse.unquote(frag) not in have:
                probs.append(f"{name}: no heading of {rel} has the anchor #{urllib.parse.unquote(frag)}")
    return probs


def generate(write=True):
    try:
        doc = open(DOC, encoding="utf-8").read()
    except OSError as ex:
        print(f"unreadable: {ex}")
        return None
    probs = marker_problems(doc)
    b, c = blocks()
    probs += c.probs
    if probs:
        for x in probs:
            print("PROBLEM  " + x)
        return None
    for k in GEN_KEYS:
        a, e = f"<!-- BEGIN GENERATED {k} -->", f"<!-- END GENERATED {k} -->"
        i, j = doc.index(a) + len(a), doc.index(e)
        doc = doc[:i] + "\n" + b[k] + "\n" + doc[j:]
    if write:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(doc)
        print("wrote the generated blocks of", os.path.relpath(DOC, REPO))
    return doc


def fresh():
    want = generate(write=False)
    if want is None:
        print("STALE or broken (see the problems above)")
        return 1
    doc = open(DOC, encoding="utf-8").read()
    c = Ctx()
    probs = link_problems("documentation/README.md", want, c)
    try:
        probs += link_problems("README.md", open(ROOT_README, encoding="utf-8").read(), c)
    except OSError:
        probs.append("README.md: the project's README is unreadable")
    if doc != want:
        probs.append("generated blocks out of date (run chip_index.py gen)")
    for x in probs:
        print("PROBLEM  " + x)
    print("index up to date" if not probs else f"STALE: {len(probs)} problems")
    return 1 if probs else 0


def online():
    """After a push: every section link of the index against GitHub's own rendering of the target (the anchors of
    the rendered page, through gh api). Needs the network and gh; not part of fresh."""
    import html
    doc = open(DOC, encoding="utf-8").read()
    want = {}
    for u in LINK.findall(doc):
        m = re.fullmatch(re.escape(f"{GH}/blob/{BRANCH}/{PROJ}/") + r"([^#]*)#(.*)", u)
        if m:
            want.setdefault(urllib.parse.unquote(m.group(1)), set()).add(urllib.parse.unquote(m.group(2)))
    bad = 0
    for rel, frags in sorted(want.items()):
        r = subprocess.run(["gh", "api", f"repos/Kosei-HATA/First_Tapeout_2026/contents/{PROJ}/{urllib.parse.quote(rel)}?ref={BRANCH}",
                            "-H", "Accept: application/vnd.github.html"], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"PROBLEM  {rel}: GitHub did not return the page ({r.stderr.strip()[:80]})")
            bad += 1
            continue
        have = {urllib.parse.unquote(html.unescape(x)) for x in re.findall(r'href="#([^"]+)"', r.stdout)}
        miss = sorted(frags - have)
        for x in miss:
            print(f"PROBLEM  {rel}: GitHub's page has no anchor #{x}")
        bad += len(miss)
        print(f"{rel}: {len(frags) - len(miss)} of {len(frags)} anchors are on GitHub's page")
    print("every section link lands on a heading" if not bad else f"{bad} problems")
    return 1 if bad else 0


# ------------------------------------------------------------------ self-test
def selftest():
    """Each mutation is a plausible error of the index or of the repository under it and must be detected by the
    message written for it."""
    g = globals()
    names = ("DOC", "ROOT_README", "TRACKED", "DOCS", "PEX", "TOPICS")
    keep = {k: g[k] for k in names}
    tmp = tempfile.mkdtemp()
    base = open(DOC, encoding="utf-8").read()
    root = open(ROOT_README, encoding="utf-8").read()
    real = tracked()

    def put(name, text):
        p = os.path.join(tmp, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def doc_with(text):
        g["DOC"] = put("README.md", text)

    def files_with(edit):
        s = edit(set(real))
        g["TRACKED"] = lambda: s

    first = LINK.search(base).group(1)
    muts = [
        ("a hand edit inside a generated block", lambda: doc_with(base.replace("| 知りたいこと | 見る場所 | 補足 |", "| 知りたいこと | 場所 | 補足 |", 1)),
         "generated blocks out of date"),
        ("a block's END marker lost", lambda: doc_with(base.replace("<!-- END GENERATED weekly -->", "", 1)), "weekly: 1 BEGIN and 0 END"),
        ("a relative link in the index", lambda: doc_with(base.replace("## 1. ", "見よ：[仕様書](gf180_chip_final_spec_r15_20261201.md)\n\n## 1. ", 1)),
         "a link that is no absolute GitHub link"),
        ("a relative link in the project's README", lambda: g.__setitem__("ROOT_README", put("root.md", root + "\n[索引](documentation/README.md)\n")),
         "README.md: a link that is no absolute GitHub link"),
        ("a link to another branch", lambda: doc_with(base.replace("## 1. ", f"見よ：[x]({first.replace('/eeg/dev/', '/main/', 1)})\n\n## 1. ", 1)),
         "a link that is no absolute GitHub link"),
        ("a linked file removed from git", lambda: files_with(lambda s: s - {T + "pex/cmrr.py"}), "pex/cmrr.py: a linked path that is not tracked"),
        ("a new document that the index does not classify", lambda: files_with(lambda s: s | {D + "gf180_new_note_20261204.md"}),
         "a document that the index does not classify"),
        ("a classified document that is gone", lambda: g.__setitem__("DOCS", {**keep["DOCS"], "gf180_gone.md": ("C", "x")}), "no such document"),
        ("a new script that no entry covers", lambda: files_with(lambda s: s | {T + "pex/new_bench.py"}),
         "pex/new_bench.py: a file of the design's folders that no entry of the index covers"),
        ("a new figure script", lambda: files_with(lambda s: s | {T + "viz/new_fig.py"}), "a figure script that the index does not name"),
        ("an entry dropped from the index", lambda: g.__setitem__("PEX", [r for r in keep["PEX"] if not r[0].endswith("/psrr_diag.py")]),
         "pex/psrr_diag.py: a file of the design's folders that no entry of the index covers"),
        ("a section link to a heading that is not there", lambda: g.__setitem__("TOPICS", keep["TOPICS"] + [("x", [(CS, "99. ", "チップ仕様 99")], "")]),
         "0 headings start with '99. '"),
        ("a wrong anchor written by hand", lambda: doc_with(base.replace("## 1. ", f"見よ：[x]({GH}/blob/{BRANCH}/{PROJ}/{CS}#no-such-heading)\n\n## 1. ", 1)),
         "has the anchor #no-such-heading"),
        ("a blob link to a folder", lambda: doc_with(base.replace("## 1. ", f"見よ：[x]({GH}/blob/{BRANCH}/{PROJ}/{T}pex)\n\n## 1. ", 1)),
         "which is no tracked file"),
        ("RTL of a macro that the index does not name", lambda: _drop_digital(g),
         "that the digital list does not name"),
    ]
    missed = 0
    keep_digital = g["DIGITAL"]
    for name, mutate, msg in muts:
        for k, v in keep.items():
            g[k] = v
        g["DIGITAL"] = keep_digital
        mutate()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                rc = fresh()
            except Exception as ex:                    # a crash is no detection
                rc, out = 0, io.StringIO(f"crash {ex!r}")
        det = rc != 0 and msg in out.getvalue()
        missed += not det
        print(f"{'detected' if det else 'MISSED  '} {name}")
        if not det:
            print("   " + out.getvalue().strip().replace("\n", "\n   ")[:500])
    for k, v in keep.items():
        g[k] = v
    g["DIGITAL"] = keep_digital
    shutil.rmtree(tmp)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        base_rc = fresh()
    print(f"{len(muts) - missed} of {len(muts)} mutations detected by their messages; unmutated: "
          f"{'clean' if base_rc == 0 else 'NOT clean'}")
    return 0 if not missed and base_rc == 0 else 1


def _drop_digital(g):
    g["DIGITAL"] = [r for r in g["DIGITAL"] if not r[0].endswith("/eeg_dwa.sv")]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fresh"
    if cmd == "gen":
        sys.exit(0 if generate(write=True) is not None else 1)
    if cmd == "fresh":
        sys.exit(fresh())
    if cmd == "selftest":
        sys.exit(selftest())
    if cmd == "online":
        sys.exit(online())
    print(__doc__)
    sys.exit(2)
