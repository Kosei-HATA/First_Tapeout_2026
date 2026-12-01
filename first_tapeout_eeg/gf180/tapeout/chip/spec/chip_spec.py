#!/usr/bin/env python3
"""The final spec of the whole chip and its analog part, 15th chip (r15): the generated blocks of
documentation/gf180_chip_final_spec_r15_20261201.md (12/1, the one-volume edition the user asked for; the digital
part has its own volume, gf180_digital_final_spec_r15_20261130.md, made by rtl_r15/spec/final_spec.py).

The blocks come from
- the chip netlist the full-chip LVS compares with (gf180/tapeout/chip/eeg_chip.spice), the pad ring's geometry
  (gf180/tapeout/chip/padring/pad_geometry.json) and the PDK's IO-cell CDL (pin order): the pad table;
- the core netlist (gf180/tapeout/chip/eeg_core.spice): the blocks, their connections, the decoupling and the
  block diagram;
- the analog blocks' netlists (the LVS references): their pins and their key devices;
- the records (documentation/*.md): every performance figure, requirement, limitation and verification result is
  a row of this script with the words of its record it rests on (QUOTE); the row's numbers must appear in those
  words, and the words must still be in the record (the line is found anew at each run).

usage: chip_spec.py gen | fresh | selftest
  gen       writes the generated blocks into the document
  fresh     the blocks equal what the sources give now; every block marker is there once and in order and no other;
            every pin of the blocks has a description and none is left over; every record row's words are still in
            its record and carry the row's numbers; the numbers the hand-written text quotes equal their sources
  selftest  plausible errors put in on purpose must each be detected by the message written for them
"""
import collections
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
TAPEOUT = os.path.join(REPO, "gf180", "tapeout")
sys.path.insert(0, os.path.join(TAPEOUT, "rtl_r15", "spec"))
import final_spec as DSPEC  # noqa: E402  (the digital volume: the macros' netlists and its helpers)

DOC = os.path.join(REPO, "documentation", "gf180_chip_final_spec_r15_20261201.md")
CORE = os.path.join(TAPEOUT, "chip", "eeg_core.spice")
CHIP = os.path.join(TAPEOUT, "chip", "eeg_chip.spice")
PADS = os.path.join(TAPEOUT, "chip", "padring", "pad_geometry.json")
LAYLIB = os.path.join(TAPEOUT, "layout", "gf180lay.py")     # its PDK = "..." names the PDK the chip was built with


def io_cdl_path():
    m = re.search(r'^PDK = "([^"]+)"', open(LAYLIB, encoding="utf-8").read(), re.M)
    if not m:
        raise ValueError(f"no PDK = \"...\" in {LAYLIB}")
    return os.path.join(m.group(1), "libs.ref", "gf180mcu_fd_io", "cdl", "gf180mcu_fd_io.cdl")


# the analog blocks: subckt -> (instance in the core, netlist, the name the spec uses, the section)
ANALOG = {
    "eeg_afe": ("XAFE", "gf180/tapeout/afe/eeg_afe.spice", "AFE", "4"),
    "eeg_afe_clk": ("XACLK", "gf180/tapeout/afe/eeg_afe_clk.spice", "AFE のクロックドライバ", "4.6"),
    "eeg_adc": ("XADC", "gf180/tapeout/adc/eeg_adc.spice", "ADC", "6"),
    "eeg_ref": ("XREF", "gf180/tapeout/adc/eeg_ref.spice", "基準電圧の経路", "3.2"),
    "eeg_bias": ("XBIAS", "gf180/tapeout/bias/eeg_bias.spice", "バイアス", "7"),
    "eeg_testmux": ("XTM", "gf180/tapeout/test/eeg_testmux.spice", "試験用マルチプレクサ", "8"),
}
DIGITAL = {
    "eeg_digital_top": ("XDIG", "デジタル制御（eeg_digital_top r15m13）", "デジタル仕様"),
    "eeg_adc_dig": ("XADIG", "ADC 側のデジタル部（eeg_adc_dig f3）", "デジタル仕様 第 7 節"),
}
# the netlists the ADC's subckt reads (its sub-blocks), for the device table
ADC_PARTS = ["gf180/tapeout/adc/eeg_adc.spice", "gf180/tapeout/adc/eeg_adc_otas.spice",
             "gf180/tapeout/adc/eeg_dac1.spice", "gf180/tapeout/adc/eeg_dac2.spice",
             "gf180/tapeout/adc/eeg_quantizer.spice", "gf180/tapeout/adc/eeg_adc_clk.spice"]
SUPPLIES = ("AVDD", "AVSS", "DVDD", "DVSS")

# every generated block in the document's order; the record tables (RECORDS) are among them
GEN_KEYS = ("sources", "diagram", "perf_sum", "blocks", "pads", "supply", "ports_ref", "dev_ref", "decap", "ports_afe",
            "dev_afe", "perf_afe", "ports_aclk", "offdac", "ports_adc", "dev_adc", "perf_adc", "ports_bias", "bias",
            "ports_tm", "testmux", "perf_chip", "board", "host", "verif", "limits", "history")
OVERRIDE = {}         # a repo-relative path -> another file (the self-test's mutated copies)


def rp(rel):
    """a repo-relative path, or the copy the self-test put in its place"""
    return OVERRIDE.get(rel, os.path.join(REPO, rel))

# what each pin does: (direction, meaning); a key BASE* stands for the pins BASE0, BASE1, ...; every pin needs one
# entry and nothing else. No numbers here: the numbers are in the device tables (netlists) and the record tables.
PORT_DESC = {
    "eeg_ref": {
        "VREFP_PAD": ("入力", "外付けの基準電圧の正側（パッド）。直列の抵抗を経て VREFP へ"),
        "VREFN_PAD": ("入力", "外付けの基準電圧の負側（パッド）。直列の抵抗を経て VREFN へ"),
        "VREFP": ("出力", "濾波した VREFP。DAC1、量子化器のラダー、バイアスの VCM の分圧、試験用マルチプレクサへ"),
        "VREFN": ("出力", "濾波した VREFN。行き先は VREFP と同じ"),
        "VSS": ("電源", "AVSS。対地の容量と抵抗の基板"),
    },
    "eeg_afe_clk": {
        "CHOP": ("入力", "入力チョッパの相（High で相 A）"),
        "CHOP_OUT": ("入力", "出力チョッパの相"),
        "CHOP_BLANK": ("入力", "出力チョッパのブランキング（High の間は出力チョッパの両相を開く）"),
        "CHOP_EN": ("入力", "チョッパの有効（Low の間は両チョッパを相 A に留める）"),
        "AFE_RST": ("入力", "AFE のリセット（High で INP／INN のリセットスイッチを閉じる）"),
        "CIA": ("出力", "入力チョッパの相 A（NMOS のゲート）。CIB と重ならない"),
        "NCIA": ("出力", "入力チョッパの相 A の反転（PMOS のゲート）"),
        "CIB": ("出力", "入力チョッパの相 B（NMOS のゲート）"),
        "NCIB": ("出力", "入力チョッパの相 B の反転（PMOS のゲート）"),
        "CDA": ("出力", "出力チョッパの相 A（ブランキングの間は Low）"),
        "NCDA": ("出力", "出力チョッパの相 A の反転"),
        "CDB": ("出力", "出力チョッパの相 B（ブランキングの間は Low）"),
        "NCDB": ("出力", "出力チョッパの相 B の反転"),
        "OFPH": ("出力", "オフセット DAC の相。CIA の立ち上がりでセット、CIB の立ち上がりでリセット（SR ラッチ）"),
        "RST": ("出力", "AFE_RST を緩衝した、INP／INN のリセットスイッチの駆動"),
        "VDD": ("電源", "AVDD_CLK：AVDD のパッドから直列の抵抗と専用の容量で分けたクロックドライバの電源"),
        "VSS": ("電源", "AVSS_CLK：同じく分けたグラウンド。ドライバの基板の接続もこちら"),
    },
    "eeg_afe": {
        "ELP": ("入力", "電極の入力の正側。入力チョッパ（TG）を経て Cin へ"),
        "ELN": ("入力", "電極の入力の負側"),
        "OUTP": ("出力", "出力チョッパと保持の容量のあとの出力の正側。ADC の入力と試験用マルチプレクサへ"),
        "OUTN": ("出力", "出力の負側"),
        "VCM": ("入力", "コモンモードの基準。CMFB の基準、使わないオフセット DAC の群と Cpf のトリムの切り離した容量の置き場"),
        "VBN": ("入力", "NMOS のテールのゲート"),
        "VBCM": ("入力", "CMFB のテールのゲート"),
        "BLP": ("入力", "NMOS カスコードのブースタの基準（電流は BTRIM_N）"),
        "BLN": ("入力", "PMOS カスコードのブースタの基準（電流は BTRIM_P）"),
        "RST": ("入力", "リセット。High の間 INP と ONI、INN と OPI をつなぐ"),
        "CIA": ("入力", "入力チョッパの相 A（NMOS のゲート）"),
        "NCIA": ("入力", "入力チョッパの相 A の反転（PMOS のゲート）"),
        "CIB": ("入力", "入力チョッパの相 B"),
        "NCIB": ("入力", "入力チョッパの相 B の反転"),
        "CDA": ("入力", "出力チョッパの相 A。DC 経路のスイッチも駆動する"),
        "NCDA": ("入力", "出力チョッパの相 A の反転"),
        "CDB": ("入力", "出力チョッパの相 B。DC 経路のスイッチも駆動する"),
        "NCDB": ("入力", "出力チョッパの相 B の反転"),
        "OFPH": ("入力", "オフセット DAC の相"),
        "OFS": ("入力", "オフセット DAC の符号（OFF_CTRL.SIGN）"),
        "OFM*": ("入力", "オフセット DAC の大きさ M（OFF_M_H と OFF_M_L）"),
        "OFEN*": ("入力", "オフセット DAC の群の有効（OFF_CTRL.RANGE の温度計の符号）"),
        "CPF*": ("入力", "補償容量 Cpf のトリム（CPF_TRIM）"),
        "VDD": ("電源", "AVDD"),
        "VSS": ("電源", "AVSS"),
    },
    "eeg_adc": {
        "INP": ("入力", "ADC の入力の正側（AFE の OUTP）"),
        "INN": ("入力", "ADC の入力の負側（AFE の OUTN）"),
        "CHOP1": ("入力", "OTA1 のチョッパの相（ADC の中のドライバ eeg_adc_clk を経る）"),
        "DAC_CLK": ("入力", "DAC1 の素子のラッチのクロック。立ち上がりで SEL1 を取る（共通ブレーク駆動）"),
        "CMP_STROBE": ("入力", "量子化器の比較器のストローブ（High の間に判定）"),
        "RST": ("入力", "積分器のリセット（AFE_RST）。High の間 C1 と C2 を短絡する"),
        "ADC_ZERO": ("入力", "入力の短絡（INP と INN の間の TG。TEST_CTRL.ADC_ZERO）"),
        "SEL1_*": ("入力", "DAC1 の素子の選択（eeg_adc_dig の DWA から。High で正の向き）"),
        "SEL2_*": ("入力", "DAC2 の単位の選択（SEL1 と同じ値）"),
        "TH*": ("出力", "量子化器の比較器の出力（温度計の符号）。eeg_adc_dig が取り込む"),
        "VREFP": ("入力", "濾波した基準電圧の正側（DAC1 と量子化器のラダー）"),
        "VREFN": ("入力", "濾波した基準電圧の負側"),
        "VCM": ("入力", "コモンモードの基準"),
        "VBN1": ("入力", "OTA のテールのゲート"),
        "VNC1": ("入力", "OTA の NMOS カスコードのゲート"),
        "VPC1": ("入力", "OTA の PMOS カスコードのゲート"),
        "VBCM1": ("入力", "OTA の CMFB のテールのゲート"),
        "VBPC2": ("入力", "DAC2 の PMOS カスコードのゲート"),
        "VBNC2": ("入力", "DAC2 の NMOS カスコードのゲート"),
        "IDP": ("入力", "DAC2 の電流の基準（P 側の写しの元）"),
        "IDN": ("入力", "DAC2 の電流の基準（N 側の写しの元）"),
        "IQ": ("入力", "量子化器のバイアス電流"),
        "O2P": ("出力", "第 2 段の積分器の出力の正側（試験用マルチプレクサへ）"),
        "O2N": ("出力", "第 2 段の積分器の出力の負側"),
        "AVDD": ("電源", "AVDD"),
        "AVSS": ("電源", "AVSS。量子化器のラッチのグラウンドもこちら"),
        "DVDD": ("電源", "DVDD。量子化器のラッチとストローブの緩衝（TH の電源）"),
        "DVSS": ("電源", "DVSS。端子の並びのために残す（中では使わない）"),
    },
    "eeg_bias": {
        "VBN": ("出力", "AFE の NMOS テールのゲート（単位の数は AFE_IBIAS）"),
        "VBCM": ("出力", "AFE の CMFB のテールのゲート"),
        "BLP": ("出力", "AFE の NMOS カスコードのブースタの基準（BTRIM_N）"),
        "BLN": ("出力", "AFE の PMOS カスコードのブースタの基準（BTRIM_P）"),
        "VBN1": ("出力", "ADC の OTA のテールのゲート"),
        "VBCM1": ("出力", "ADC の OTA の CMFB のテールのゲート"),
        "VNC1": ("出力", "ADC の OTA の NMOS カスコードのゲート"),
        "VPC1": ("出力", "ADC の OTA の PMOS カスコードのゲート"),
        "VBPC2": ("出力", "DAC2 の PMOS カスコードのゲート"),
        "VBNC2": ("出力", "DAC2 の NMOS カスコードのゲート"),
        "IDP": ("出力", "DAC2 の電流の基準（P 側）"),
        "IDN": ("出力", "DAC2 の電流の基準（N 側）"),
        "IQ": ("出力", "量子化器のバイアス電流"),
        "ITST": ("出力", "基準電流の 1 単位の写し（試験用マルチプレクサへ）"),
        "VCM": ("出力", "VREFP と VREFN の中点（ポリ抵抗の分圧）。VCM のパッドで外付けの容量につなぐ"),
        "VREFP": ("入力", "濾波した VREFP（VCM の分圧の上端）"),
        "VREFN": ("入力", "濾波した VREFN（VCM の分圧の下端）"),
        "IB*": ("入力", "AFE のテールの電流の選択（AFE_IBIAS）"),
        "BP*": ("入力", "PMOS カスコードのブースタの単位（BTRIM_P）"),
        "BN*": ("入力", "NMOS カスコードのブースタの単位（BTRIM_N）"),
        "VDD": ("電源", "AVDD"),
        "VSS": ("電源", "AVSS"),
    },
    "eeg_testmux": {
        "ATP": ("出力", "選んだ節点を ATP のパッドへ出す（選ばないときは開く）"),
        "TC*": ("入力", "選択（TC[3:0]）と有効（TC[4]）。デジタル制御の TEST_CFG[4:0]"),
        "VCM": ("入力", "コモンモードの電圧"),
        "VREFP": ("入力", "濾波したあとの VREFP"),
        "VREFN": ("入力", "濾波したあとの VREFN"),
        "VBN": ("入力", "AFE のテールのゲート"),
        "VBCM": ("入力", "AFE の CMFB のテールのゲート"),
        "VBN1": ("入力", "ADC の OTA のテールのゲート"),
        "VNC1": ("入力", "ADC の NMOS カスコードのゲート"),
        "VPC1": ("入力", "ADC の PMOS カスコードのゲート"),
        "VBPC2": ("入力", "DAC2 の PMOS カスコードのゲート"),
        "VBNC2": ("入力", "DAC2 の NMOS カスコードのゲート"),
        "ITST": ("入力", "基準電流の 1 単位の写し。選ぶと ATP へ流し出す（ATP を外で受ける）"),
        "AOP": ("入力", "AFE の出力 OUTP（デバッグ用）"),
        "AON": ("入力", "AFE の出力 OUTN（デバッグ用）"),
        "O2P": ("入力", "ADC の第 2 段の出力の正側（デバッグ用）"),
        "O2N": ("入力", "ADC の第 2 段の出力の負側（デバッグ用）"),
        "AVDD": ("電源", "AVDD"),
        "AVSS": ("電源", "AVSS。経路の確かめ（コード 0）でも選ぶ"),
    },
}


# ------------------------------------------------------------------ netlists
def joined(path):
    out = []
    for ln in open(path, encoding="utf-8").read().split("\n"):
        if ln.startswith("+") and out:
            out[-1] += " " + ln[1:]
        else:
            out.append(ln)
    return out


def subckt_pins(path, name):
    for ln in joined(path):
        s = ln.split()
        if len(s) > 1 and s[0].lower() == ".subckt" and s[1] == name:
            return [t for t in s[2:] if "=" not in t]
    raise ValueError(f"no .subckt {name} in {path}")


def instances(path, name):
    """{instance: (subckt or model, [nets], {param: value})} of the subckt name"""
    inst, inside, ports = {}, False, None
    for ln in joined(path):
        s = ln.split()
        if not s:
            continue
        if s[0].lower() == ".subckt":
            inside = s[1] == name
            if inside:
                ports = [t for t in s[2:] if "=" not in t]
        elif s[0].lower() == ".ends":
            inside = False
        elif inside and s[0][0] in "XxMmCcRr":
            tk = [t for t in s if "=" not in t]
            par = dict(t.split("=", 1) for t in s if "=" in t)
            inst[tk[0]] = (tk[-1], tk[1:-1], par)
    if ports is None:
        raise ValueError(f"no .subckt {name} in {path}")
    return ports, inst


def core():
    return instances(CORE, "eeg_core")


def digital_dirs():
    """{(instance, pin of the CDL): 'input' / 'output' / ...} of the two digital macros"""
    out = {}
    for mod, (inst, _, _) in DIGITAL.items():
        info = DSPEC.MACROS[mod]
        d = {p[0]: p[1] for p in DSPEC.nl_ports(info["nl"])}
        for pin in DSPEC.cdl_pins(info["cdl"], mod):
            base = re.sub(r"\[\d+\]$", "", pin)
            out[(inst, pin)] = d.get(base, "inout" if base in SUPPLIES else "?")
    return out


def net_users():
    """{net: [(instance, subckt, pin, direction)]} of the core (blocks only; passives as 'passive')"""
    _, inst = core()
    ddir = digital_dirs()
    users = collections.defaultdict(list)
    for n, (sub, nets, _) in inst.items():
        if sub in ANALOG:
            pins = subckt_pins(rp(ANALOG[sub][1]), sub)
            desc = PORT_DESC.get(sub, {})
            dirs = [desc[desc_key(desc, p)][0] if desc_key(desc, p) else "?" for p in pins]
        elif sub in DIGITAL:
            pins = DSPEC.cdl_pins(DSPEC.MACROS[sub]["cdl"], sub)
            dirs = [{"input": "入力", "output": "出力"}.get(ddir[(n, p)], "電源") for p in pins]
        else:
            pins, dirs = [f"#{i}" for i in range(len(nets))], ["受動"] * len(nets)
        for p, x, d in zip(pins, nets, dirs):
            users[x].append((n, sub, p, d))
    return users


# ------------------------------------------------------------------ pads
def pads():
    """[(side, order, name, cell, bond x, bond y, {pin: net})] of the chip netlist's pad cells, in ring order"""
    geo = json.load(open(PADS, encoding="utf-8"))
    io = re.sub(r"\n\+", " ", open(io_cdl_path(), encoding="utf-8").read())
    order = {c: p.split() for c, p in re.findall(r"^\.SUBCKT (\S+) (.*?)\s*$", io, re.M)}
    lines = {}
    for ln in joined(CHIP):
        s = ln.split()
        if s and s[0].startswith("XPAD_"):
            lines[s[0][5:]] = (s[-1], s[1:-1])
    out, seen = [], set()
    for p in geo["pads"]:
        name = p["inst"].replace("\\", "")
        name = name[:-4] if name.endswith(".pad") else name
        flat = re.sub(r"\W", "_", name).strip("_")
        if flat not in lines:
            raise ValueError(f"pad {name}: no XPAD_{flat} in {CHIP}")
        cell, nets = lines[flat]
        if cell != p["cell"]:
            raise ValueError(f"pad {name}: {cell} in the netlist, {p['cell']} in the geometry")
        pins = order[cell]
        if len(pins) != len(nets):
            raise ValueError(f"pad {name}: {len(nets)} nets for the {len(pins)} pins of {cell}")
        seen.add(flat)
        x, y = p.get("bond_center") or p["cell_center"]
        out.append([p["side"], 0, name, cell.replace("gf180mcu_fd_io__", ""), x, y, dict(zip(pins, nets))])
    extra = sorted(set(lines) - seen)
    if extra:
        raise ValueError(f"pad cells of the netlist without geometry: {extra}")
    # ring order: west top to bottom, north west to east, east top to bottom, south west to east
    key = {"west": lambda r: -r[5], "north": lambda r: r[4], "east": lambda r: -r[5], "south": lambda r: r[4]}
    ring = []
    for side in ("west", "north", "east", "south", "corner"):
        rows = [r for r in out if r[0] == side]
        rows.sort(key=key.get(side, lambda r: (r[4], r[5])))
        for i, r in enumerate(rows, 1):
            r[1] = i
        ring += rows
    return ring


SIDE = {"west": "西", "north": "北", "east": "東", "south": "南", "corner": "角"}
# net -> what the pad is for (the used signal and supply pads); every used net needs one and nothing else
PAD_DESC = {
    "AVDD": "アナログの電源。AFE、ADC、バイアス、基準電圧の経路、試験用マルチプレクサ、AFE のクロックドライバ（専用の濾波を経る）。パッドは全て一つの網",
    "AVSS": "アナログのグラウンド。パッドは全て一つの網",
    "DVDD": "デジタルの電源と IO リング（全てのパッドセルの DVDD と VDD）",
    "DVSS": "デジタルのグラウンドと IO リング（全てのパッドセルの DVSS と VSS）",
    "ELP": "電極の入力の正側。隣り合う二つのパッドを並列にして配線の抵抗を下げる",
    "ELN": "電極の入力の負側。ELP と同じく二つのパッドを並列",
    "ATP": "試験用マルチプレクサの出力（第 8 節）",
    "VCM": "コモンモードの電圧。外付けの容量をつなぐ（第 3.3 節）",
    "VREFP_PAD": "外付けの基準電圧の正側（第 3.2 節）",
    "VREFN_PAD": "外付けの基準電圧の負側（第 3.2 節）",
    "MCLK_PAD": "主クロック（デジタル仕様 第 1.1 節）",
    "RESET_N_PAD": "全体のリセット、Low で有効（デジタル仕様 第 9 節）",
    "SCLK_PAD": "SPI のクロック（デジタル仕様 第 3 節）",
    "CS_N_PAD": "SPI の選択、Low で有効",
    "MOSI_PAD": "SPI のデータ入力",
    "MISO_PAD": "SPI のデータ出力。CS_N が High の間は高インピーダンス",
    "DRDY_N_PAD": "データの準備の通知、Low で有効（デジタル仕様 第 3.3 節）",
    "RAW_DATA_PAD": "生コードの流れのデータ（評価用、デジタル仕様 第 5.5 節）",
    "RAW_CLK_PAD": "生コードの流れのクロック（評価用）",
}


def bidir_setting(pins):
    """the direction and pad settings a bi_24t cell's ties give"""
    t = {k: pins[k] for k in ("IE", "OE", "PU", "PD", "CS", "SL")}
    lvl = {"DVDD": 1, "DVSS": 0}
    if lvl.get(t["IE"]) == 1 and lvl.get(t["OE"]) == 0:
        d = "入力"
    elif lvl.get(t["IE"]) == 0 and lvl.get(t["OE"]) == 1:
        d = "出力"
    elif lvl.get(t["IE"]) == 0 and t["OE"] not in lvl:
        d = f"出力（{t['OE']} で駆動、0 で高インピーダンス）"
    else:
        d = f"IE {t['IE']}、OE {t['OE']}"
    extra = []
    if lvl.get(t["PU"]) == 1:
        extra.append("引き上げ")
    if lvl.get(t["PD"]) == 1:
        extra.append("引き下げ")
    if lvl.get(t["CS"]) == 1:
        extra.append("シュミット入力")
    if lvl.get(t["SL"]) == 1:
        extra.append("スルー制限")
    core_pin = pins["Y"] if d == "入力" else pins["A"]
    return d, extra, core_pin


def pad_table():
    rows = ["| 辺 | 順 | パッド | セル | 接点の中心（µm） | 網 | 向きと設定 | 働き |", "|---|---|---|---|---|---|---|---|"]
    probs, nc = [], collections.defaultdict(list)
    used = set()
    for side, k, name, cell, x, y, pins in pads():
        if cell == "cor":
            continue
        if cell == "asig_5p0":
            net, setting = pins["ASIG5V"], "アナログ（asig_5p0）"
        elif cell == "bi_24t":
            d, extra, cp = bidir_setting(pins)
            net, setting = pins["PAD"], "、".join([d] + extra) + f"。コア側 {cp}"
        else:
            net, setting = {"dvdd": "DVDD", "dvss": "DVSS"}[cell], "電源セル（IO リングとコア）"
        if net.startswith("NC_"):
            nc[side].append(name)
            continue
        used.add(net)
        desc = PAD_DESC.get(net)
        if desc is None:
            probs.append(f"pad {name}: its net {net} has no description (PAD_DESC)")
            desc = "（説明なし）"
        rows.append(f"| {SIDE[side]} | {k} | {name} | {cell} | ({x:g}, {y:g}) | {net} | {setting} | {desc} |")
    for x in sorted(set(PAD_DESC) - used):
        probs.append(f"PAD_DESC: {x} is the net of no pad")
    rows.append("")
    parts = []
    for side in ("west", "north", "east", "south"):
        if nc[side]:
            parts.append(f"{SIDE[side]}辺 {len(nc[side])} 個（{compress(nc[side])}）")
    rows.append("使わないパッド（asig_5p0、それぞれ自身の網 NC_* のまま）：" + "、".join(parts) + "。")
    cnt = collections.Counter(c for _, _, _, c, *_ in pads())
    rows.append("")
    rows.append("セルの数：" + "、".join(f"{c} {n} 個" for c, n in sorted(cnt.items())) + f"（計 {sum(cnt.values())} 個）。")
    return "\n".join(rows), probs


def compress(names):
    """analog[14], analog[15], ... -> analog[14〜16]"""
    groups = collections.OrderedDict()
    for n in names:
        m = re.match(r"(.*)\[(\d+)\]$", n)
        if m:
            groups.setdefault(m.group(1), []).append(int(m.group(2)))
        else:
            groups.setdefault(n, [])
    out = []
    for base, idx in groups.items():
        if not idx:
            out.append(base)
            continue
        idx = sorted(idx)
        runs, start, prev = [], idx[0], idx[0]
        for i in idx[1:] + [None]:
            if i is not None and i == prev + 1:
                prev = i
                continue
            runs.append(f"{start}" if start == prev else f"{start}〜{prev}")
            if i is not None:
                start = prev = i
        out.append(f"{base}[{'、'.join(runs)}]")
    return "、".join(out)


# ------------------------------------------------------------------ blocks, ports, decoupling, diagram
def block_table():
    _, inst = core()
    rows = ["| インスタンス | サブ回路 | ブロック | ネットリスト | 本書の節 |", "|---|---|---|---|---|"]
    probs = []
    for n, (sub, nets, _) in inst.items():
        if sub in ANALOG:
            i, path, name, sec = ANALOG[sub]
            rows.append(f"| {n} | {sub} | {name} | `{path}` | 第 {sec} 節 |")
            if i != n:
                probs.append(f"{sub}: instance {n} in the core, {i} here")
        elif sub in DIGITAL:
            i, name, where = DIGITAL[sub]
            rows.append(f"| {n} | {sub} | {name} | `{os.path.relpath(DSPEC.MACROS[sub]['nl'], REPO)}` | {where} |")
            if i != n:
                probs.append(f"{sub}: instance {n} in the core, {i} here")
    for sub, (i, *_) in ANALOG.items():
        if i not in inst:
            probs.append(f"{sub}: no instance {i} in the core")
    return "\n".join(rows), probs


def desc_key(desc, pin):
    """the PORT_DESC key of a pin: its own name, or a bus key 'BASE*' (BASE followed by digits)"""
    if pin in desc:
        return pin
    for k in desc:
        if k.endswith("*") and re.fullmatch(re.escape(k[:-1]) + r"\d+", pin):
            return k
    return None


def port_table(sub):
    inst_name, path, _, _ = ANALOG[sub]
    pins = subckt_pins(rp(path), sub)
    cports, inst = core()
    probs = []
    if inst_name not in inst:
        return "", [f"{sub}: no instance {inst_name} in the core"]
    s, nets, _ = inst[inst_name]
    if s != sub:
        probs.append(f"{inst_name} is a {s}, not {sub}")
    if len(nets) != len(pins):
        probs.append(f"{inst_name}: {len(nets)} nets for the {len(pins)} pins of {sub}")
    users = net_users()
    desc = PORT_DESC.get(sub, {})
    keys = [desc_key(desc, x) for x in pins]
    for x, k in zip(pins, keys):
        if k is None:
            probs.append(f"{sub}.{x}: a pin of the netlist without a description (PORT_DESC)")
    for k in desc:
        if k not in keys:
            probs.append(f"{sub}.{k}: a description of no pin of the netlist")
    rows = ["| 端子 | 向き | コアの網 | つながる先 | 働き |", "|---|---|---|---|---|"]
    groups = []
    for pin, net, k in zip(pins, nets, keys):
        peers = sorted({ANALOG[u[1]][2] if u[1] in ANALOG else DIGITAL[u[1]][1] if u[1] in DIGITAL else
                        "デカップリング・抵抗" for u in users[net] if u[0] != inst_name})
        if net in cports:
            peers.append("パッド")
        peers = "、".join(peers) if peers else "—"
        if groups and k is not None and k.endswith("*") and groups[-1][0] == k and groups[-1][3] == peers:
            groups[-1][1].append(pin)
            groups[-1][2].append(net)
        else:
            groups.append([k, [pin], [net], peers])
    for k, ps, ns, peers in groups:
        d, what = desc.get(k, ("?", "（説明なし）")) if k else ("?", "（説明なし）")
        label = ps[0] if len(ps) == 1 else f"{ps[0]}〜{ps[-1]}（{len(ps)} 本）"
        nlabel = ns[0] if len(ns) == 1 else f"{ns[0]}〜{ns[-1]}"
        rows.append(f"| {label} | {d} | {nlabel} | {peers} | {what} |")
    return "\n".join(rows), probs


def decap_table():
    _, inst = core()
    groups = collections.OrderedDict()
    for n, (sub, nets, par) in inst.items():
        if not sub.startswith("cap_"):
            continue
        prefix = re.sub(r"\d+$", "", n)
        key = (prefix, sub, tuple(nets), par.get("c_length"), par.get("c_width"))
        groups[key] = groups.get(key, 0) + 1
    rows = ["| インスタンス | 素子 | 端子の網 | 1 個の大きさ（L × W） | 個数 | 面積の和 |", "|---|---|---|---|---|---|"]
    for (prefix, sub, nets, cl, cw), k in groups.items():
        lv, wv = float(cl.rstrip("u")), float(cw.rstrip("u"))
        rows.append(f"| {prefix}0〜{prefix}{k - 1} | {sub} | {' － '.join(nets)} | {lv:g} × {wv:g} µm | {k} | "
                    f"{k * lv * wv:,.0f} µm² |")
    return "\n".join(rows), []


def tree(paths):
    """{subckt: [(instance, subckt or model, [nets], {param: value})]} of the netlists"""
    out, cur = {}, None
    for path in paths:
        for ln in joined(rp(path)):
            s = ln.split()
            if not s:
                continue
            if s[0].lower() == ".subckt":
                cur = s[1]
                out[cur] = []
            elif s[0].lower() == ".ends":
                cur = None
            elif cur and s[0][0] in "XxMmCcRr":
                tk = [t for t in s if "=" not in t]
                par = {k.lower(): v for k, v in (t.split("=", 1) for t in s if "=" in t)}
                out[cur].append((tk[0], tk[-1], tk[1:-1], par))
    return out


def multiplicity(t, top, sub):
    """how many instances of sub the hierarchy under top holds (m= counted)"""
    if top == sub:
        return 1
    n = 0
    for _, child, _, par in t.get(top, []):
        if child in t:
            n += int(float(par.get("m", "1"))) * multiplicity(t, child, sub)
    return n


def um(v):
    v = v.strip().lower()
    return float(v[:-1]) if v.endswith("u") else float(v) * 1e6


# the key devices of a block: (what, the subckt they sit in, a regex of their instance names, a note); the rows show
# what the netlist holds (model, size, count in the whole block), and for MIM capacitors the model's capacitance
# (area and perimeter terms, mim_model()) and for poly resistors the squares
DEVICES = {
    "dev_ref": ("eeg_ref", [ANALOG["eeg_ref"][1]], [
        ("直列の抵抗 R_f", "eeg_ref", r"XRF[PN]", "パッドと VREFP、VREFN の間"),
        ("VREFP–VREFN の容量 C_d", "eeg_ref", r"XCD\d", ""),
        ("対地の容量 C_g", "eeg_ref", r"XCG[PN]\d", "各基準から AVSS へ"),
    ]),
    "dev_afe": ("eeg_afe", [ANALOG["eeg_afe"][1]], [
        ("入力の容量 Cin", "eeg_cin", r"XC\d+", "片側に一つ（XCINP、XCINN）"),
        ("帰還の容量 Cf", "eeg_afe", r"XCFB[PN]", "INP–ONI、INN–OPI"),
        ("補償容量 Cpf の固定の分", "eeg_afe", r"XCPF[PN]", "WP–OPI、WN–ONI"),
        ("Cpf のトリムの容量、ビット 0", "eeg_afe_cpftrim", r"XCT[PN]0[AB]", "最小の容量 2 個の直列（片側）"),
        ("Cpf のトリムの容量、ビット 1〜3", "eeg_afe_cpftrim", r"XCT[PN][1-3]", "2 進の重み"),
        ("入力チョッパの TG", "eeg_afe_input_tg", r"X[NP]", "TG 4 個（XIP_A、XIN_A、XIP_B、XIN_B）"),
        ("入力対", "eeg_afe_core", r"X[NP]_[PN]", "NMOS と PMOS の相補の対"),
        ("テール", "eeg_afe_core", r"X[NP]T", ""),
        ("カスコード", "eeg_afe_core", r"X[NP]C_[PN]", ""),
        ("カスコードのブースタ", "eeg_afe_core", r"XG[NP]C[PN][BL]", "B は増幅、L は負荷"),
        ("CMFB の補償の容量", "eeg_afe_amp", r"XCC[PN]", ""),
        ("出力チョッパの TG", "eeg_afe_output_tg", r"X[NP]", "TG 4 個"),
        ("リセットのスイッチ", "eeg_afe", r"XRST[PN]", ""),
        ("DC 経路の容量", "eeg_afe", r"XCSC[PN]2?", "スイッチト・キャパシタ（相の入れ替わる 2 本ずつ）"),
        ("DC 経路のスイッチ", "eeg_afe", r"XSC[PN]\d", ""),
        ("保持の容量", "eeg_afe", r"XCHOLD[PN]_\d", "ブランキングの間 OUTP、OUTN を保つ"),
        ("オフセット DAC の容量、ビット 0〜8（P 側、N 側も同じ）", "eeg_afe_offdac_p", r"XCOFP\d", "2 進の重み"),
        ("オフセット DAC の容量、ビット 9（P 側、N 側も同じ）", "eeg_afe_offdac_p", r"XCOFP9_\d", "2 個の並列"),
    ]),
    "dev_adc": ("eeg_adc", ADC_PARTS, [
        ("入力抵抗 RIN の帯", "eeg_adc", r"XRIN[PN][AB]", "片側 16 本の並列を 2 段の直列"),
        ("積分の容量 C1（主）", "eeg_c1a", r"XC\d+", "片側"),
        ("積分の容量 C1（追加）", "eeg_c1x", r"XC\d+", "片側"),
        ("R21 の帯", "eeg_adc", r"XR21[PN]\d", "片側 3 本の並列を 3 段の直列"),
        ("積分の容量 C2", "eeg_c2", r"XC\d+", "片側"),
        ("OTA1 の入力チョッパの TG", "chop_tg", r"X[NP]", ""),
        ("OTA1 の入力対", "gf180_ct_core_currentchop", r"Xin_[pn]", ""),
        ("OTA2 の入力対", "gf180_ct_telescopic_tel16_core", r"Xin_[pn]", ""),
        ("OTA2 の補償の容量", "gf180_ct_ota_tel16_cmfb", r"XCCOMP_[PN]", ""),
        ("DAC1 の帯", "eeg_dac1_cell", r"XR[PN][AB]\d", "素子ごとに VRP 側と VRN 側の 600 kΩ"),
        ("DAC2 の電流源", "eeg_dac2_unit", r"X[PN]S", ""),
        ("量子化器の前置増幅器の入力対", "eeg_qcmp", r"X[AB][12]", ""),
        ("量子化器の前置増幅器の負荷", "eeg_qcmp", r"XRL[PN]", ""),
        ("量子化器のラダーの単位", "eeg_qladder", r"XR\d+", "VREFP から VREFN まで"),
        ("ADC_ZERO の TG", "eeg_adc_zero", r"X[NP]", ""),
    ]),
}
AFE_GEN = "gf180/tapeout/afe/make_afe_netlist.py"     # its MIM_CA, MIM_CP: the ngspice model's MIM


def mim_model():
    """(fF/µm², fF/µm) of cap_mim_2f0ff, as the AFE's netlist generator states the model"""
    m = re.search(r"^MIM_CA, MIM_CP = ([0-9.e+-]+), ([0-9.e+-]+)", open(rp(AFE_GEN), encoding="utf-8").read(), re.M)
    if not m:
        raise ValueError(f"no MIM_CA, MIM_CP in {AFE_GEN}")
    return float(m.group(1)) * 1e3, float(m.group(2)) * 1e9


def device_table(key):
    top, paths, rows_spec = DEVICES[key]
    t = tree(paths)
    probs = []
    rows = ["| 素子 | インスタンス（サブ回路） | 型 | 大きさ | ブロック全体の個数 | 目安 | 注 |", "|---|---|---|---|---|---|---|"]
    for what, sub, pat, note in rows_spec:
        if sub not in t:
            probs.append(f"{key}: no subckt {sub} in the netlists")
            continue
        mult = multiplicity(t, top, sub)
        if mult == 0:
            probs.append(f"{key}: {sub} is not inside {top}")
        hits = [d for d in t[sub] if re.fullmatch(pat, d[0])]
        if not hits:
            probs.append(f"{key}: no instance {pat} in {sub}")
            continue
        groups = collections.OrderedDict()
        for name, model, nets, par in hits:
            if model in t:                                  # a subckt instance: its own devices are listed apart
                size = "サブ回路"
            elif "c_length" in par:
                size = f"{um(par['c_length']):g} × {um(par['c_width']):g} µm"
            elif "r_length" in par:
                size = f"L {um(par['r_length']):g} µm、W {um(par['r_width']):g} µm"
            elif "w" in par:
                size = f"W {um(par['w']):g} µm、L {um(par['l']):g} µm" + (f"、nf {par['nf']}" if par.get("nf", "1") != "1" else "")
            else:
                size = "—"
            k = (model, size)
            groups.setdefault(k, [[], 0, par, collections.Counter()])
            groups[k][0].append(name)
            groups[k][1] += int(float(par.get("m", "1")))
            groups[k][3][tuple(sorted(nets[:2]))] += int(float(par.get("m", "1")))
        for (model, size), (names, m, par, between) in groups.items():
            n = m * mult
            est = ""
            parallel = len(between) == 1 and m > 1          # all of them between the same two nets
            if model.startswith("cap_mim") and "c_length" in par:
                ca, cp = mim_model()
                lv, wv = um(par["c_length"]), um(par["c_width"])
                c = (ca * lv * wv + cp * 2 * (lv + wv)) * (m if parallel else 1)
                v = f"{c / 1000:.3g} pF" if c >= 1000 else f"{c:.3g} fF"
                est = f"{v}（並列 {m} 個の和）" if parallel else f"{v}（1 個）"
            elif model.startswith("ppolyf") and "r_length" in par:
                est = f"{um(par['r_length']) / um(par['r_width']):.4g} □（1 個）"
            label = "、".join(names) if len(names) <= 3 else f"{names[0]}〜{names[-1]}（{len(names)} 個）"
            rows.append(f"| {what} | {label}（{sub}） | {model} | {size} | {n} | {est} | {note} |")
    return "\n".join(rows), probs


def testmux_table():
    """the code of each selectable node, read from the multiplexer's netlist: the inverters give TCBi = not TCi; a
    select line Sk is a NOR of five lines, TCi (wants TCi = 0) or TCBi (wants TCi = 1); a transmission gate whose
    gate is Sk joins a node to ATP, directly or through a middle node that an NMOS grounds while Sk is off (a T
    switch); a gate on SBk (the inverse) is what the node does while not selected"""
    sub = "eeg_testmux"
    path = rp(ANALOG[sub][1])
    pins, inst = instances(path, sub)
    probs = []
    inv = {}
    for n, (s, nets, _) in inst.items():
        if s == "eeg_tm_inv" and re.fullmatch(r"TC\d", nets[1]):
            inv[nets[0]] = nets[1]
    sel = {}
    for n, (s, nets, _) in inst.items():
        if s != "eeg_tm_nor5":
            continue
        want = {}
        for x in nets[1:6]:
            if re.fullmatch(r"TC\d", x):
                want[x] = 0
            elif x in inv:
                want[inv[x]] = 1
            else:
                probs.append(f"{n}: an input {x} that is no TC line")
        sel[nets[0]] = want
    inverse = {}
    for n, (s, nets, _) in inst.items():
        if s == "eeg_tm_inv" and nets[1] in sel:
            inverse[nets[0]] = nets[1]
    tgs = [(n, nets) for n, (s, nets, _) in inst.items() if s == "eeg_tm_tg"]
    ground = {nets[0] for n, (s, nets, _) in inst.items() if s.startswith("nfet") and nets[2] == "AVSS"}
    _, cinst = core()
    cnets = dict(zip(pins, cinst[ANALOG[sub][0]][1])) if ANALOG[sub][0] in cinst else {}
    desc = PORT_DESC.get(sub, {})
    rows = ["| TC[4:0] | TEST_CFG[4:0] | 節点（端子） | コアの網 | つなぎ方 | 選ばないとき | 働き |",
            "|---|---|---|---|---|---|---|"]
    out = []
    for s_line, want in sel.items():
        on = [nets for n, nets in tgs if nets[2] == s_line]
        off = [nets for n, nets in tgs if nets[2] in inverse and inverse[nets[2]] == s_line]
        node, how = None, None
        for a, b, *_ in on:
            if b == "ATP" and a in pins:
                node, how = a, "TG"
        if node is None:
            mids = {b: a for a, b, *_ in on if a in pins}
            for a, b, *_ in on:
                if b == "ATP" and a in mids:
                    node = mids[a]
                    how = "T スイッチ（中点を AVSS へ）" if a in ground else "TG 2 段"
        if node is None:
            probs.append(f"select line {s_line}: no switch joins a node to ATP")
            continue
        rest = "、".join(f"{a} を {b} へ" for a, b, *_ in off) or "開く"
        code = sum(1 << int(k[2:]) for k, v in want.items() if v)
        if sorted(want) != [f"TC{i}" for i in range(5)]:
            probs.append(f"select line {s_line}: it decodes {sorted(want)}, not TC0..TC4")
        bits = "".join(str(want.get(f"TC{i}", "?")) for i in range(4, -1, -1))
        out.append((code, f"| {bits} | 0x{code:02X} | {node} | {cnets.get(node, '?')} | {how} | {rest} | "
                          f"{desc.get(node, ('', '（説明なし）'))[1]} |"))
    codes = [c for c, _ in out]
    if len(set(codes)) != len(codes):
        probs.append(f"two select lines share a code: {sorted(codes)}")
    rows += [r for _, r in sorted(out)]
    free = sorted(set(range(32)) - set(codes))
    rows.append("")
    rows.append(f"TC[4] ＝ 0 の {sum(1 for c in free if c < 16)} 通り（0x00〜0x0F）では全てのスイッチが開く。")
    return "\n".join(rows), probs


def short(nets):
    """CODE0..CODE4 -> CODE×5, SEL1_0..SEL1_30 -> SEL1×31; a name alone in its group stays as it is"""
    groups = collections.OrderedDict()
    for n in nets:
        m = re.match(r"(.*\D)(\d+)$", n)
        groups.setdefault(("bus", m.group(1)) if m else ("net", n), []).append(n)
    out = []
    for (kind, b), v in groups.items():
        out += v if len(v) == 1 else [f"{b.rstrip('_')}×{len(v)}"]
    return ", ".join(out)


NODE = {"XAFE": "AFE", "XACLK": "AFE のクロックドライバ", "XADC": "ADC", "XADIG": "eeg_adc_dig",
        "XDIG": "eeg_digital_top", "XBIAS": "バイアス", "XREF": "基準電圧の経路", "XTM": "試験用マルチプレクサ"}
PAD_NODE = {"ELP": "PE", "ELN": "PE", "VREFP_PAD": "PR", "VREFN_PAD": "PR", "VCM": "PV", "ATP": "PT"}
PAD_NODE_NAME = {"PE": "電極 ELP／ELN", "PR": "基準 VREFP／VREFN", "PV": "VCM（外付けの容量）", "PT": "ATP（試験）",
                 "PD": "デジタルのパッド（MCLK、RESET_N、SPI、DRDY_N、RAW）"}


def diagram():
    """Mermaid: the blocks of the core and the signal nets between them (supplies left out), arrows from the
    pin the descriptions call an output"""
    users = net_users()
    cports, _ = core()
    edges = collections.OrderedDict()
    probs = []
    for net, us in users.items():
        if net in SUPPLIES or net.startswith("AVDD_CLK") or net.startswith("AVSS_CLK"):
            continue
        blocks = [u for u in us if u[0] in NODE]
        ends = [(u[0], u[3]) for u in blocks]
        if net in cports:
            ends.append((PAD_NODE.get(net, "PD"), "パッド"))
        if len(ends) < 2:
            continue
        drivers = [e for e in ends if e[1] == "出力"]
        if len(drivers) == 1:
            src = drivers[0][0]
            for dst, _ in ends:
                if dst != src:
                    edges.setdefault((src, dst, "-->"), []).append(net)
        else:
            if net in cports and not drivers:
                src = PAD_NODE.get(net, "PD")
                for dst, _ in ends:
                    if dst != src:
                        edges.setdefault((src, dst, "-->"), []).append(net)
            else:
                if len(drivers) > 1:
                    probs.append(f"net {net}: {len(drivers)} outputs drive it ({[d[0] for d in drivers]})")
                a = [e[0] for e in ends]
                for i in range(len(a)):
                    for j in range(i + 1, len(a)):
                        edges.setdefault((a[i], a[j], "---"), []).append(net)
    lines = ["```mermaid", "flowchart LR"]
    used = sorted({x for k in edges for x in k[:2]})
    for n in used:
        label = NODE.get(n) or PAD_NODE_NAME.get(n)
        shape = f'{n}(["{label}"])' if n in PAD_NODE_NAME else f'{n}["{label}"]'
        lines.append(f"  {shape}")
    for (a, b, arrow), nets in edges.items():
        lines.append(f'  {a} {arrow}|"{short(nets)}"| {b}')
    lines.append("```")
    return "\n".join(lines), probs


# ------------------------------------------------------------------ records
# the rows of the tables that rest on records: chip_records.py (Row: id item value cond src quote)
sys.path.insert(0, HERE)
from chip_records import RECORDS, Row  # noqa: E402,F401

NUM = re.compile(r"\d+(?:[.,]\d+)*")
SHORT_SRC = lambda p: os.path.basename(p).replace("gf180_", "").replace(".md", "")  # noqa: E731


def numbers(text):
    """the numbers of a text, each as a float where it is one (1,541,526 -> 1541526.0; 0.30.9 stays a string)"""
    out = set()
    for t in NUM.findall(text):
        u = t.replace(",", "")
        try:
            out.add(float(u))
        except ValueError:
            out.add(u)
    return out


def find_quote(src, quote):
    """the line numbers of the record src that hold quote (whitespace as written)"""
    path = rp(src)
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    return [i for i, ln in enumerate(text.split("\n"), 1) if quote in ln]


HEADS = {"history": ("版", "変更", "日付")}       # the column names of a record table (default: 項目、値、条件)


def record_table(key):
    h = HEADS.get(key, ("項目", "値", "条件"))
    rows = [f"| ID | {h[0]} | {h[1]} | {h[2]} | 出典 |", "|---|---|---|---|---|"]
    probs = []
    for r in RECORDS[key]:
        hit = find_quote(r.src, r.quote)
        if hit is None:
            probs.append(f"{r.id}: its record {r.src} is unreadable")
            where = "?"
        elif not hit:
            probs.append(f"{r.id}: the words it rests on are not in {r.src}: {r.quote!r}")
            where = "?"
        else:
            where = f"{SHORT_SRC(r.src)} L{hit[0]}"
        have = numbers(r.quote)
        for n in sorted(numbers(r.value) - have, key=str):
            probs.append(f"{r.id}: the value's number {n:g} is not in the words it rests on" if isinstance(n, float)
                         else f"{r.id}: the value's number {n} is not in the words it rests on")
        rows.append(f"| {r.id} | {r.item} | {r.value} | {r.cond} | {where} |")
    return "\n".join(rows), probs


# ------------------------------------------------------------------ blocks of the document
def sha8(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:8]


def sources_table():
    rows = ["| ファイル | 中身 | sha256 の頭 8 桁 |", "|---|---|---|"]
    items = [(CHIP, "チップのネットリスト（全体の LVS の比べる相手）：パッドのセルと網"),
             (PADS, "パッドリングの形：パッドの辺と位置"),
             (io_cdl_path(), "PDK の IO セルの CDL：端子の並び"),
             (CORE, "コアのネットリスト：ブロック、接続、デカップリング")]
    for sub, (_, path, name, _) in ANALOG.items():
        items.append((os.path.join(REPO, path), f"{name}（{sub}）のネットリスト：端子と素子"))
    for p in ADC_PARTS[1:]:
        items.append((os.path.join(REPO, p), "ADC の部分回路のネットリスト：素子"))
    recs = sorted({r.src for rows in RECORDS.values() for r in rows})
    listed = {p: i for i, (p, _) in enumerate(items)}
    for s in recs:
        if rp(s) in listed:
            i = listed[rp(s)]
            items[i] = (items[i][0], items[i][1] + "。表の行の出典（注記）")
        else:
            items.append((rp(s), "記録：表の行の出典"))
    probs = []
    for path, what in items:
        shown = os.path.relpath(path, REPO) if path.startswith(REPO) else "PDK の " + os.path.basename(path)
        try:
            h = sha8(path)
        except OSError:
            h = "?"
            probs.append(f"{shown}: a source that is unreadable")
        rows.append(f"| `{shown}` | {what} | {h} |")
    return "\n".join(rows), probs


def builders():
    """{block key: a function giving (text, problems)}"""
    out = {"sources": sources_table, "diagram": diagram, "blocks": block_table, "pads": pad_table,
           "decap": decap_table, "testmux": testmux_table}
    for k, sub in (("ports_ref", "eeg_ref"), ("ports_afe", "eeg_afe"), ("ports_aclk", "eeg_afe_clk"),
                   ("ports_adc", "eeg_adc"), ("ports_bias", "eeg_bias"), ("ports_tm", "eeg_testmux")):
        out[k] = (lambda s: lambda: port_table(s))(sub)
    for k in DEVICES:
        out[k] = (lambda x: lambda: device_table(x))(k)
    for k in RECORDS:
        out[k] = (lambda x: lambda: record_table(x))(k)
    return out


def blocks():
    b, probs = {}, []
    make = builders()
    for k in GEN_KEYS:
        if k not in make:
            probs.append(f"{k}: a block of GEN_KEYS that nothing builds")
            continue
        b[k], p = make[k]()
        probs += p
    for k in sorted(set(make) - set(GEN_KEYS)):
        probs.append(f"{k}: a table not placed in GEN_KEYS")
    return b, probs


# ------------------------------------------------------------------ document
def gen_keys():
    return GEN_KEYS


def marker_problems(doc):
    probs = []
    keys = gen_keys()
    for k in sorted(set(re.findall(r"<!-- (?:BEGIN|END) GENERATED (\S+) -->", doc)) - set(keys)):
        probs.append(f"a marker of {k!r}, which this script does not write")
    pos = -1
    for k in keys:
        a, e = f"<!-- BEGIN GENERATED {k} -->", f"<!-- END GENERATED {k} -->"
        na, ne = doc.count(a), doc.count(e)
        if na != 1 or ne != 1 or doc.index(a) > doc.index(e):
            probs.append(f"{k}: {na} BEGIN and {ne} END markers" + (" (END first)" if na == ne == 1 else ""))
        else:
            pos = max(pos, doc.index(e))
    order = [k for k in re.findall(r"<!-- BEGIN GENERATED (\S+) -->", doc) if k in keys]
    if order != [k for k in keys if k in order]:
        probs.append("generated blocks out of the order of GEN_KEYS")
    return probs


def hand_text(doc):
    return re.sub(r"<!-- BEGIN GENERATED (\S+) -->.*?<!-- END GENERATED \1 -->", "", doc, flags=re.S)


def generate(write=True):
    try:
        doc = open(DOC, encoding="utf-8").read()
    except OSError as ex:
        print(f"unreadable: {ex}")
        return None
    probs = marker_problems(doc)
    try:
        b, p = blocks()
    except (ValueError, OSError, KeyError) as ex:
        b, p = None, [f"a source could not be read: {ex}"]
    probs += p
    if b is None or probs:
        for x in probs:
            print("PROBLEM  " + x)
        return None
    for k in gen_keys():
        a, e = f"<!-- BEGIN GENERATED {k} -->", f"<!-- END GENERATED {k} -->"
        i, j = doc.index(a) + len(a), doc.index(e)
        doc = doc[:i] + "\n" + b[k] + "\n" + doc[j:]
    if write:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(doc)
        print("wrote the generated blocks of", os.path.relpath(DOC, REPO))
    return doc


def pad_counts():
    """{net: number of pad cells on it} and the number of unused analog pads, from the chip netlist"""
    nets, unused = collections.Counter(), 0
    for side, k, name, cell, x, y, pins in pads():
        net = pins.get("ASIG5V") or pins.get("PAD")
        if cell == "asig_5p0" and net.startswith("NC_"):
            unused += 1
        elif net:
            nets[net] += 1
    return nets, unused


def decap_counts():
    _, inst = core()
    c = collections.Counter()
    for n, (sub, nets, _) in inst.items():
        if sub.startswith("cap_"):
            c[tuple(nets)] += 1
    return c


def same(*xs):
    return str(xs[0]) if len(set(xs)) == 1 else "／".join(str(x) for x in xs)


def quotes():
    """(pattern with one group, the value the netlists give, what it is): the numbers the hand-written text quotes"""
    nets, unused = pad_counts()
    dc = decap_counts()
    return [
        (r"それぞれ (\S+) 個のパッドが一つの網", same(nets["AVDD"], nets["AVSS"]), "the AVDD / AVSS pads"),
        (r"隣り合う (\S+) 個のパッドを並列", same(nets["ELP"], nets["ELN"]), "the electrode pads"),
        (r"使わない asig_5p0 の (\S+) 個", str(unused), "the unused analog pads"),
        (r"AVDD–AVSS に (\S+) 個", str(dc[("AVDD", "AVSS")]), "the AVDD-AVSS decoupling units"),
        (r"DVDD–DVSS に (\S+) 個", str(dc[("DVDD", "DVSS")]), "the DVDD-DVSS decoupling units"),
    ]


QUOTES = quotes        # the self-test swaps it


def quote_problems(doc):
    probs = []
    text = hand_text(doc)
    for pat, want, what in QUOTES():
        got = re.findall(pat, text)
        if not got:
            probs.append(f"{what}: the text quotes it nowhere ({pat})")
        elif any(g != want for g in got):
            probs.append(f"{what}: the text quotes {sorted(set(got))}, the sources give {want} ({pat})")
    return probs


def fresh():
    want = generate(write=False)
    if want is None:
        print("STALE or broken (see the problems above)")
        return 1
    doc = open(DOC, encoding="utf-8").read()
    probs = quote_problems(want)
    if doc != want:
        probs.append("generated blocks out of date (run chip_spec.py gen)")
    for x in probs:
        print("PROBLEM  " + x)
    print("chip spec up to date" if not probs else f"STALE: {len(probs)} problems")
    return 1 if probs else 0


# ------------------------------------------------------------------ self-test
def selftest():
    """Each mutation is a plausible error of the document, of this script's tables or of a source, and must be
    detected by the message written for it."""
    g = globals()
    names = ("DOC", "CORE", "CHIP", "PADS", "PORT_DESC", "RECORDS", "QUOTES", "OVERRIDE")
    keep = {k: g[k] for k in names}
    tmp = tempfile.mkdtemp()
    base = open(DOC, encoding="utf-8").read()

    def put(name, text):
        p = os.path.join(tmp, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def doc_with(text):
        g["DOC"] = put("doc.md", text)

    def abs_with(var, edit):                       # CORE, CHIP or PADS: a mutated copy
        g[var] = put(os.path.basename(keep[var]), edit(open(keep[var], encoding="utf-8").read()))

    def rel_with(rel, edit):                       # a repo-relative source: a mutated copy
        g["OVERRIDE"] = {**keep["OVERRIDE"], rel: put(os.path.basename(rel), edit(open(rp(rel), encoding="utf-8").read()))}

    def desc_edit(sub, f):
        g["PORT_DESC"] = {**keep["PORT_DESC"], sub: f(dict(keep["PORT_DESC"][sub]))}

    def line_edit(text, start, old, new):
        line = next(ln for ln in text.split("\n") if ln.startswith(start))
        return text.replace(line, line.replace(old, new, 1), 1)

    def first_row(key):
        return RECORDS[key][0]

    def row_edit(key, **kw):
        rows = list(keep["RECORDS"][key])
        rows[0] = rows[0]._replace(**kw)
        g["RECORDS"] = {**keep["RECORDS"], key: rows}

    def record_edit():
        r = first_row("perf_afe")
        num = NUM.findall(r.value)[0]
        rel_with(r.src, lambda t: t.replace(r.quote, r.quote.replace(num, num + "9", 1)))

    def quote_wrong():
        pat, want, what = keep["QUOTES"]()[0]
        m = re.search(pat, hand_text(base))
        doc_with(base.replace(m.group(0), m.group(0).replace(want, want + "9", 1), 1))

    def quote_dropped():
        pat, want, what = keep["QUOTES"]()[0]
        doc_with(re.sub(pat, "（削除）", base))

    def swap_blocks(a, b):
        t = base
        for x, y in ((f"<!-- BEGIN GENERATED {a} -->", "\x00"), (f"<!-- END GENERATED {a} -->", "\x01"),
                     (f"<!-- BEGIN GENERATED {b} -->", f"<!-- BEGIN GENERATED {a} -->"),
                     (f"<!-- END GENERATED {b} -->", f"<!-- END GENERATED {a} -->"),
                     ("\x00", f"<!-- BEGIN GENERATED {b} -->"), ("\x01", f"<!-- END GENERATED {b} -->")):
            t = t.replace(x, y)
        doc_with(t)

    ref = ANALOG["eeg_ref"][1]
    tm = ANALOG["eeg_testmux"][1]
    afe = ANALOG["eeg_afe"][1]
    muts = [
        ("a hand edit inside a generated block", lambda: doc_with(base.replace("| XAFE | eeg_afe |", "| XAFE | eeg_afe2 |", 1)),
         "generated blocks out of date"),
        ("a block's END marker lost", lambda: doc_with(base.replace("<!-- END GENERATED decap -->", "", 1)),
         "decap: 1 BEGIN and 0 END"),
        ("a marker no generator writes", lambda: doc_with(base + "\n<!-- BEGIN GENERATED old_table -->\nx\n<!-- END GENERATED old_table -->\n"),
         "a marker of 'old_table'"),
        ("two blocks out of order", lambda: swap_blocks("blocks", "pads"), "out of the order of GEN_KEYS"),
        ("a pin without a description", lambda: desc_edit("eeg_ref", lambda d: {k: v for k, v in d.items() if k != "VREFP"}),
         "a pin of the netlist without a description"),
        ("a description of no pin", lambda: desc_edit("eeg_ref", lambda d: {**d, "VMID": ("出力", "x")}),
         "a description of no pin of the netlist"),
        ("a new pin in a block's netlist", lambda: rel_with(ref, lambda t: t.replace(".subckt eeg_ref VREFP_PAD", ".subckt eeg_ref VMID VREFP_PAD", 1)),
         "a pin of the netlist without a description"),
        ("two nets swapped in the core netlist", lambda: abs_with("CORE", lambda t: line_edit(t, "XREF ", "VREFP VREFN", "VREFN VREFP")),
         "generated blocks out of date"),
        ("a pad moved off its net in the chip netlist", lambda: abs_with("CHIP", lambda t: line_edit(t, "XPAD_analog_9 ", " VCM ", " NC_analog_9 ")),
         "PAD_DESC: VCM is the net of no pad"),
        ("a pad's pull-up dropped", lambda: abs_with("CHIP", lambda t: line_edit(t, "XPAD_bidir_1 ", "DVSS DVDD DVDD", "DVSS DVSS DVDD")),
         "generated blocks out of date"),
        ("a pad cell without geometry", lambda: abs_with("CHIP", lambda t: t.replace("XPAD_bidir_8 ", "XPAD_bidir_9 DVSS DVSS DVDD DVSS DVSS DVDD X_PAD DVSS DVSS DVDD DVDD DVSS NC gf180mcu_fd_io__bi_24t\nXPAD_bidir_8 ", 1)),
         "without geometry"),
        ("a decoupling capacitor removed", lambda: abs_with("CORE", lambda t: t.replace(next(ln for ln in t.split("\n") if ln.startswith("XDCA0 ")) + "\n", "", 1)),
         "generated blocks out of date"),
        ("a select line of the multiplexer rewired", lambda: rel_with(tm, lambda t: line_edit(t, "XD5 ", "TCB0", "TC0")),
         "two select lines share a code"),
        ("the input capacitor resized in the AFE netlist", lambda: rel_with(afe, lambda t: t.replace("c_length=99.7u c_width=99.7u", "c_length=90u c_width=90u")),
         "generated blocks out of date"),
        ("a record's words changed in the record", record_edit, "the words it rests on are not in"),
        ("a row's number not in its words", lambda: row_edit("perf_afe", value=first_row("perf_afe").value + "（99.97）"),
         "the value's number 99.97 is not in the words"),
        ("a row's record unreadable", lambda: row_edit("perf_afe", src="documentation/no_such_record.md"), "is unreadable"),
        ("a wrong number in the hand text", quote_wrong, "the text quotes"),
        ("a quoted number dropped from the text", quote_dropped, "the text quotes it nowhere"),
    ]
    missed = 0
    for name, mutate, msg in muts:
        for k, v in keep.items():
            g[k] = v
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
            print("   " + out.getvalue().strip().replace("\n", "\n   ")[:600])
    for k, v in keep.items():
        g[k] = v
    shutil.rmtree(tmp)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        base_rc = fresh()
    print(f"{len(muts) - missed} of {len(muts)} mutations detected by their messages; unmutated: "
          f"{'clean' if base_rc == 0 else 'NOT clean'}")
    return 0 if not missed and base_rc == 0 else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fresh"
    if cmd == "gen":
        sys.exit(0 if generate(write=True) is not None else 1)
    if cmd == "fresh":
        sys.exit(fresh())
    if cmd == "selftest":
        sys.exit(selftest())
    print(__doc__)
    sys.exit(2)
