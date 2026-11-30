#!/usr/bin/env python3
"""The final digital spec of the 15th chip: the generated blocks of
documentation/gf180_digital_final_spec_r15_20261130.md (11/30, the one-volume edition the user asked for).

The blocks come from
- the spec sources of this folder: regmap.py and fsm_spec.py give the same tables their own documents carry (the
  requirements and the detailed spec r15), less the audit-round notes; fsm_spec.TIMING, regmap's fields and
  RANGE_MAX_M, OVL_RULE and SEQ_PRIORITY give the timing, timer, range, overload and priority blocks;
- the final netlists of the two digital macros (eeg_digital_top r15m13, eeg_adc_dig f3): ports, direction and width;
- the core netlist the chip's LVS compares with (gf180/tapeout/chip/eeg_core.spice): where each port goes.

usage: final_spec.py gen | fresh | selftest
  gen       writes the generated blocks into the document
  fresh     the blocks equal what the sources give now; every block marker is there once and in order and no other;
            every netlist port has a description here and no description is left over; the numbers the hand-written
            text quotes (QUOTES) equal the sources; no audit-round note is left in the document
  selftest  plausible errors put in on purpose must each be detected by the message written for them
"""
import collections
import hashlib
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fsm_spec as FS  # noqa: E402
import regmap as RM  # noqa: E402

REPO = FS.REPO
TAPEOUT = os.path.join(REPO, "gf180", "tapeout")
DOC = os.path.join(REPO, "documentation", "gf180_digital_final_spec_r15_20261130.md")
CORE = os.path.join(TAPEOUT, "chip", "eeg_core.spice")
MACROS = {
    "eeg_digital_top": dict(nl=os.path.join(TAPEOUT, "layout", "gds", "r15", "eeg_digital_top.nl.v"),
                            cdl=os.path.join(TAPEOUT, "layout", "gds", "r15", "eeg_digital_top.cdl"), inst="XDIG"),
    "eeg_adc_dig": dict(nl=os.path.join(TAPEOUT, "layout", "gds", "eeg_adc_dig.nl.v"),
                        cdl=os.path.join(TAPEOUT, "layout", "gds", "eeg_adc_dig.cdl"), inst="XADIG"),
}
SOURCES = [
    ("gf180/tapeout/rtl_r15/spec/regmap.py", "レジスタ表、命令、サンプルの状態、整合の条件、範囲の上限、過負荷の規則"),
    ("gf180/tapeout/rtl_r15/spec/fsm_spec.py", "シーケンサ、SPI のトランザクション、FIFO の状態遷移表、フレームの時刻、タイマ、SPI の時間"),
    ("gf180/tapeout/rtl_r15/spec/wave.py", "タイミング図（WaveDrom、`wave_*.png`）"),
    ("gf180/tapeout/layout/gds/r15/eeg_digital_top.nl.v", "eeg_digital_top（r15m13）の最終のネットリスト：端子の名前、向き、幅"),
    ("gf180/tapeout/layout/gds/eeg_adc_dig.nl.v", "eeg_adc_dig（f3）の最終のネットリスト：端子の名前、向き、幅"),
    ("gf180/tapeout/chip/eeg_core.spice", "コアのネットリスト（チップの LVS の比べる相手）：端子の接続先"),
]

# the blocks the core netlist connects the digital ports to (subckt -> the name the spec uses)
BLOCK = {"eeg_afe_clk": "AFE のクロックドライバ", "eeg_adc": "ADC", "eeg_afe": "AFE", "eeg_bias": "バイアス",
         "eeg_testmux": "試験用マルチプレクサ", "eeg_ref": "基準電圧", "eeg_adc_dig": "eeg_adc_dig",
         "eeg_digital_top": "eeg_digital_top"}

# what each port does (the order is the table's); every netlist port needs one entry and nothing else
PORT_DESC = {
    "eeg_digital_top": {
        "MCLK": "主クロック 32.768 MHz。全てのフリップフロップと記憶はこの立ち上がりで動く（RST-05）",
        "RESET_N": "全体のリセット。非同期で掛け、2 段で同期して解除する。出力の時刻の格子と SEQ の原点（第 9 節）",
        "SCLK": "SPI のクロック（2 段で同期。第 3.1 節）",
        "CS_N": "SPI のチップ選択（2 段で同期。チップごとに別の線）",
        "MOSI": "SPI のデータ入力（2 段で同期）",
        "MISO": "SPI のデータ出力（全てのフレームの先頭バイトで STATUS を返す）",
        "MISO_OE": "MISO の出力の許可。CS_N の Low の同期の 1〜2 MCLK あとに入り、CS_N の立ち上がりで組み合わせ回路により直ちに切れる",
        "DRDY_N": "データの準備（第 3.3 節。常に駆動する出力で、チップごとに別の線）",
        "RAW_DATA": "生の符号の出力（DEBUG.RAW_EN）か、DBG_SEL の時刻の信号（第 5.5 節）",
        "RAW_CLK": "RAW_DATA のクロック（8.192 MHz）か、DBG_SEL の時刻の信号（第 5.5 節）",
        "CMP_STROBE": "量子化器の比較器のストローブ（フレームのサイクル 0）",
        "TH_CAPTURE": "TH の取り込みの許可（サイクル 1。eeg_adc_dig が e2 で取り込む）",
        "DAC_LOAD": "SEL1／SEL2 の更新の許可（サイクル 2。e3 で変わる）",
        "DAC_CLK": "DAC1 の素子のラッチのクロック（e4 で上がり、e5 で下がる）",
        "DWA_EN": "DWA の有無（ADC_CFG.DWA_EN のアクティブの写し）",
        "ADC_RST_N": "eeg_adc_dig のリセット（RESET_N のみによる。SOFT_RESET では掛けない）",
        "CODE": "量子化器の符号 0〜31（eeg_adc_dig のレジスタの出力。e2 で変わる）",
        "AFE_RST": "AFE のリセットスイッチと ADC の積分器のリセット。シーケンサのみが駆動する（ANA-02）",
        "CHOP": "AFE の入力チョッパの相（128 kHz か 64 kHz。e0 の縁）",
        "CHOP_OUT": "AFE の出力チョッパの相（CHOP_DLY ＝ 0 に固定。CHOP と同じ縁）",
        "CHOP_BLANK": "出力チョッパのブランキング（前のフレームのサイクル 31 から BLANK_LEN ＋ 1 サイクル）。ADC_ZERO の間は High",
        "CHOP_EN": "チョッパの有効（TEST_CTRL.CHOP_STOP の反転。0 で入力と出力のチョッパを相 A に固定）",
        "CHOP1": "ADC の OTA1 のチョッパ（e16 の縁。ADC_CFG.CHOP1_RATE）",
        "OFM": "オフセット DAC の大きさ M（範囲 0 では 0）",
        "OFS": "オフセット DAC の符号 S（範囲 0 では 0）",
        "OFEN": "オフセット DAC の群の選択（範囲 r で G0〜G(r−1) を入れる温度計の符号。第 2.4 節）",
        "CPF_TRIM": "入力インピーダンスの補償容量のトリム",
        "AFE_IBIAS": "AFE のバイアス電流（通常の動作は 3）",
        "BTRIM_P": "PMOS カスコードのブースタの単位",
        "BTRIM_N": "NMOS カスコードのブースタの単位",
        "TEST_CFG": "試験の設定：[3:0] 節点の選択、[4] 試験用マルチプレクサを ATP へ、[5] ADC_ZERO、[7:6] DBG_SEL（マクロの中の選択で、外へは出ない）",
    },
    "eeg_adc_dig": {
        "MCLK": "主クロック（eeg_digital_top と同じ線）",
        "RST_N": "リセット（eeg_digital_top の ADC_RST_N。非同期で掛け、この中の 2 段で解除する）",
        "TH_CAPTURE": "TH の取り込みの許可（サイクル 1）",
        "DAC_LOAD": "SEL1／SEL2 の更新の許可（サイクル 2）",
        "DWA_EN": "DWA の有無（DAC_LOAD のサイクルで取る）",
        "TH": "量子化器の温度計の出力（e0 のストローブのあと数 ns で確定し、e2 で取り込む。2 周期の経路）",
        "CODE": "符号 c ＝ TH の 1 の数（e2 で更新。リセットで 15）",
        "SEL1": "DAC1 の素子の選択（1 ＝ 正の基準。e3 で更新）",
        "SEL2": "DAC2 の素子の選択（1 ＝ 正の基準。SEL1 と別のポインタで、同じ規則）",
    },
}

GEN_KEYS = ("sources", "ports_dig", "ports_adig", "reg_summary", "reg_fields", "commands", "ranges", "sample_status",
            "spi_mermaid", "spi_states", "spi_table", "spi_events", "spi_conds", "spi_actions", "frame_events",
            "chop_rates", "timers", "ovl_rule", "priority", "seq_mermaid", "seq_states", "seq_table", "seq_events",
            "seq_conds", "seq_actions")
NOMINAL_STEP_MV = 0.311          # the offset DAC's nominal step (the electrode-DC design; regmap.check uses the same)
ROUND = re.compile(r"第 ?\d+ ?回")   # an audit-round note


def _mclk(n):
    return n / FS.MCLK


def _half_up(x, nd):
    """x rounded half up to nd decimals (format() rounds 31.25 to 31.2)"""
    import decimal
    q = decimal.Decimal(1).scaleb(-nd)
    return float(decimal.Decimal(repr(x)).quantize(q, rounding=decimal.ROUND_HALF_UP))


def quotes():
    """(pattern, the value the sources give, what it is): the numbers the hand-written text quotes"""
    T = FS.TIMING
    caps = next(f for *_, f in RM.all_fields() if f["name"] == "FIFO_DEPTH")
    ver = next(f for *_, f in RM.all_fields() if f["name"] == "VERSION")
    idf = next(f for *_, f in RM.all_fields() if f["name"] == "ID")
    return [
        (r"MCLK（(\S+) MHz）", f"{FS.MCLK / 1e6:g}", "MCLK"),
        (r"1 フレーム ＝ (\d+) MCLK", str(FS.FRAME), "the frame"),
        (r"1 ms ＝ (\S+) フレーム", f"{T['decimation']:,}", "the decimation"),
        (r"間引きの比 (\S+)（", f"{T['decimation']:,}", "the decimation"),
        (r"CIC（(\d+) 次", str(T["cic_order"]), "the CIC's order"),
        (r"SCLK は (\d+) MHz 以下", f"{T['spi_sclk_max'] / 1e6:g}", "SCLK's limit"),
        (r"SCLK の High は (\d+) MCLK", str(T["spi_high_min_mclk"]), "SCLK's High"),
        (r"SCLK の Low は (\d+) MCLK", str(T["spi_low_min_mclk"]), "SCLK's Low"),
        (r"最初の SCLK の立ち上がりまでは (\d+) MCLK", str(T["spi_tcss_min_mclk"]), "CS_N to SCLK"),
        (r"tick はフレームのサイクル (\d+)", str(T["tick_cycle"]), "the tick's cycle"),
        (r"CIC の入力はサイクル (\d+)", str(T["cic_in_cycle"]), "the CIC's input cycle"),
        (r"DAC_LOAD はサイクル (\d+)", str(T["dac_load_cycle"]), "the DAC load cycle"),
        (r"VERSION ＝ 0x([0-9A-F]{2})", f"{ver['reset']:02X}", "VERSION"),
        (r"ID ＝ 0x([0-9A-F]{2})", f"{idf['reset']:02X}", "ID"),
        (r"FIFO の深さは (\d+)", str(caps["reset"]), "the FIFO depth"),
    ]


# ------------------------------------------------------------------ netlists
def nl_ports(path):
    """[(name, direction, msb, lsb)] of the port declarations of a flat Verilog netlist"""
    out = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            m = re.match(r"\s*(input|output|inout)\s+(?:\[(\d+):(\d+)\]\s*)?(\w+)\s*;", ln)
            if m:
                out.append((m.group(4), m.group(1), None if m.group(2) is None else int(m.group(2)),
                            None if m.group(3) is None else int(m.group(3))))
    return out


def _joined(path):
    out = []
    for ln in open(path, encoding="utf-8").read().split("\n"):
        if ln.startswith("+") and out:
            out[-1] += " " + ln[1:]
        else:
            out.append(ln)
    return out


def cdl_pins(path, module):
    for ln in _joined(path):
        s = ln.split()
        if len(s) > 2 and s[0].upper() == ".SUBCKT" and s[1] == module:
            return s[2:]
    raise ValueError(f"no .SUBCKT {module} in {path}")


def core():
    """(the core's ports, {instance: (subckt, [nets])}) of the subckt eeg_core"""
    ports, inst, inside = None, {}, False
    for ln in _joined(CORE):
        s = ln.split()
        if not s:
            continue
        if s[0].lower() == ".subckt":
            inside = s[1] == "eeg_core"
            if inside:
                ports = s[2:]
        elif s[0].lower() == ".ends":
            inside = False
        elif inside and s[0][0] in "Xx":
            tk = [t for t in s if "=" not in t]
            inst[tk[0]] = (tk[-1], tk[1:-1])
    if ports is None:
        raise ValueError(f"no .subckt eeg_core in {CORE}")
    return ports, inst


def port_table(module):
    info = MACROS[module]
    ports = nl_ports(info["nl"])
    pins = cdl_pins(info["cdl"], module)
    cports, inst = core()
    sub, nets = inst[info["inst"]]
    probs = []
    if sub != module:
        probs.append(f"{info['inst']} is a {sub}, not {module}")
    if len(pins) != len(nets):
        probs.append(f"{info['inst']}: {len(nets)} nets for the {len(pins)} pins of {module}")
    net_of = dict(zip(pins, nets))
    users = collections.defaultdict(set)
    for n, (s, ns) in inst.items():
        for x in ns:
            users[x].add((n, s))

    def peers(pin):
        net = net_of.get(pin)
        if net is None:
            probs.append(f"{module}.{pin}: not a pin of the CDL")
            return ()
        p = set()
        for n, s in users[net]:
            if n == info["inst"]:
                continue
            if s not in BLOCK:
                probs.append(f"{module}.{pin}: net {net} reaches {n} ({s}), which BLOCK does not name")
                continue
            p.add(BLOCK[s])
        if net in cports:
            p.add(f"パッドリング（{net}）")
        return tuple(sorted(p))

    desc = PORT_DESC[module]
    names = [p[0] for p in ports]
    for x in sorted(set(names) - set(desc)):
        probs.append(f"{module}.{x}: a port of the netlist without a description (PORT_DESC)")
    for x in sorted(set(desc) - set(names)):
        probs.append(f"{module}.{x}: a description of no netlist port")
    by = {p[0]: p for p in ports}
    rows = ["| 端子 | 向き | 幅 | 接続先（コアのネットリスト） | 働き |", "|---|---|---|---|---|"]
    for name in [x for x in desc if x in by] + [x for x in names if x not in desc]:
        _, d, msb, lsb = by[name]
        if msb is None:
            label, groups = name, [(None, None, peers(name))]
        else:
            label, groups = f"{name}[{msb}:{lsb}]", []
            for i in range(lsb, msb + 1):
                p = peers(f"{name}[{i}]")
                if groups and groups[-1][2] == p:
                    groups[-1] = (groups[-1][0], i, p)
                else:
                    groups.append((i, i, p))
        parts = []
        for lo, hi, p in groups:
            where = "、".join(p) if p else "未接続"
            if lo is None or len(groups) == 1:
                parts.append(where)
            else:
                parts.append(f"[{hi}:{lo}] {where}" if hi != lo else f"[{lo}] {where}")
        width = 1 if msb is None else msb - lsb + 1
        rows.append(f"| {label} | {'入力' if d == 'input' else '出力' if d == 'output' else d} | {width} | "
                    f"{'；'.join(parts)} | {desc.get(name, '（説明なし）')} |")
    return "\n".join(rows), probs


# ------------------------------------------------------------------ blocks
def strip_rounds(text):
    """the audit-round notes out of a block of the earlier documents: inside each full-width parenthesis, the
    sentences that name a round (第 N 回); a parenthesis left empty goes"""
    def one(m):                                  # a kept parenthesis is sealed (\x01 \x02, its 。 as \x03) so that an
        parts = [p for p in m.group(1).split("。") if p and not ROUND.search(p)]       # outer one does not split it
        return "\x01" + "\x03".join(parts) + "\x02" if parts else ""
    while True:
        new = re.sub(r"（([^（）]*)）", one, text)
        if new == text:
            break
        text = new
    return text.replace("\x01", "（").replace("\x02", "）").replace("\x03", "。")


def _blocks_of(doc_text, keys):
    out = {}
    for k in keys:
        m = re.search(rf"<!-- BEGIN GENERATED {k} -->\n(.*?)\n<!-- END GENERATED {k} -->", doc_text, re.S)
        out[k] = strip_rounds(m.group(1))
    return out


def sha8(rel):
    with open(os.path.join(REPO, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:8]


def blocks():
    """{key: text} of every generated block, and the problems found on the way"""
    probs = []
    fs = FS.generate(write=False)
    rm = RM.generate(write=False)
    if not isinstance(fs, dict) or not isinstance(rm, dict):
        return None, ["fsm_spec.py or regmap.py does not generate (run their check)"]
    b = {}
    b.update(_blocks_of(fs[FS.DOC], ("seq_mermaid", "seq_states", "seq_table", "seq_events", "seq_conds",
                                     "seq_actions", "spi_mermaid", "spi_states", "spi_table", "spi_events",
                                     "spi_conds", "spi_actions")))
    b.update(_blocks_of(rm[RM.DOC], ("reg_summary", "reg_fields", "commands", "sample_status")))
    rows = ["| 源 | 本書に生成するもの | sha256（先頭 8 桁） |", "|---|---|---|"]
    for rel, what in SOURCES:
        rows.append(f"| `{rel}` | {what} | {sha8(rel)} |")
    rows.append(f"| `gf180/tapeout/rtl_r15/spec/final_spec.py` | 本書の生成と検査（`gen`、`fresh`、`selftest`） | — |")
    b["sources"] = "\n".join(rows) + (f"\n\n検査の項目：`regmap.py check` {len(RM.CHECKS)} 項目、"
                                      f"`fsm_spec.py check` {len(FS.CHECKS)} 項目。")
    for key, module in (("ports_dig", "eeg_digital_top"), ("ports_adig", "eeg_adc_dig")):
        b[key], p = port_table(module)
        probs += p
    # offset DAC ranges (regmap: RANGE_MAX_M, ofen_of_range, BLANK_WITH_DAC)
    rows = ["| 範囲（OFF_CTRL.RANGE） | M の上限 | OFEN[3:0] | 公称の打ち消す幅 | CHOP_BLANK の幅 |", "|---|---|---|---|---|"]
    for r in sorted(RM.RANGE_MAX_M):
        ofen = format(RM.ofen_of_range(r), "04b")
        if r == 0:
            rows.append(f"| 0（切） | — （M と S を見ない。OFM、OFS は 0） | {ofen} | — | BLANK_LEN |")
        else:
            mx = RM.RANGE_MAX_M[r]
            rows.append(f"| {r} | {mx} | {ofen} | ±{round(mx * NOMINAL_STEP_MV)} mV | {RM.BLANK_WITH_DAC} MCLK |")
    b["ranges"] = "\n".join(rows)
    # frame events (fsm_spec.TIMING, busy_all)
    T = FS.TIMING
    ev = collections.defaultdict(list)
    for c, what in sorted(FS.busy_all().items()):
        ev[c].append(what)
    ev[T["cic_in_cycle"]].append("CIC の入力")
    ev[T["tick_cycle"]].append(f"tick（アナログへの出力は e{T['tick_cycle'] + 1}）")
    ev[31].append("ブランキングの始まり（CHOP_BLANK は前のフレームのサイクル 31 から BLANK_LEN ＋ 1 サイクル）")
    ev[0].append(f"チョッパの縁（CHOP、CHOP_OUT。e0）。ブランキングはサイクル 0〜BLANK_LEN − 1（最長 {T['blank_max']} で 0〜{T['blank_max'] - 1}）")
    rows = ["| フレームのサイクル | 事象 |", "|---|---|"]
    for c in sorted(ev):
        rows.append(f"| {c} | {'、'.join(ev[c])} |")
    b["frame_events"] = "\n".join(rows)
    # chopper rates and the tick
    rows = ["| CHOP_CFG.CHOP_FAST | チョッパ | 周期（フレーム） | tick のフレーム | 相 A の縁から（tick、出力 e25） | tick の間隔 |",
            "|---|---|---|---|---|---|"]
    for fast, key in ((1, "128k"), (0, "64k")):
        r = T["rates"][key]
        per = r["period_frames"]
        f_khz = FS.MCLK / (per * FS.FRAME) / 1e3
        tick = r["tick_frame"] * FS.FRAME + T["tick_cycle"]
        half = per * FS.FRAME // 2
        rows.append(f"| {fast} | {f_khz:g} kHz | {per} | {r['tick_frame'] + 1} 番目 | {tick} MCLK、{tick + 1} MCLK（半周期 {half} MCLK の "
                    f"{_half_up(tick / half, 3):.3f}） | {_mclk(per * FS.FRAME) * 1e6:g} µs |")
    b["chop_rates"] = "\n".join(rows)
    # timers (regmap's fields, fsm_spec.TIMING's analog minimum and maximum, both tick grids)
    frame_s = _mclk(FS.FRAME)
    rows = ["| タイマ | 単位 | 既定 | 最小の値 | アナログの最小 | 最大 | 既定の実際の長さ（128／64 kHz） |", "|---|---|---|---|---|---|---|"]

    def t(s):
        return f"{s * 1e3:.3g} ms" if s >= 1e-3 - 1e-12 else f"{_half_up(s * 1e6, 1):.1f} µs"
    for tn in ("T_WARM", "T_ELEC", "T_REC", "T_PRE", "T_RST"):
        f = next(f for *_, f in RM.all_fields() if f["name"] == tn)
        mn, _nom, mx = T["timers"][tn]
        u = round(mx / max(f["legal"]) / frame_s)                     # frames per step: 1024 (1 ms) or 8 (7.8125 us)
        unit = "1 ms" if u == 1024 else f"{u * frame_s * 1e6:g} µs"
        act = []
        for key in ("128k", "64k"):
            per = T["rates"][key]["period_frames"]
            act.append(-(-(f["reset"] * u) // per) * per * frame_s)    # the expiry waits for a tick (integers: exact)
        dflt = f"{f['reset']}（{t(f['reset'] * u * frame_s)}）" if f["reset"] else "0（WAIT_E を通らない）"
        lo = min(f["legal"])
        rows.append(f"| {tn} | {unit} | {dflt} | {f'{lo}（{t(lo * u * frame_s)}）' if lo else '0'} | {t(mn) if mn else '—'} | "
                    f"{t(mx)} | " + ("—" if not f["reset"] else "／".join(t(a) for a in act)) + " |")
    b["timers"] = "\n".join(rows)
    o = RM.OVL_RULE
    b["ovl_rule"] = (f"- 規則：量子化器の符号が両端（{o['codes'][0]} または {o['codes'][1]}）のフレームが、直近 {o['window']} "
                     f"フレームに {o['threshold']} 個以上あれば過負荷（OVL_NOW ＝ 1）とする（`regmap.OVL_RULE`）。")
    b["priority"] = ("- 同じ tick の事象の優先順位は、" + " ＞ ".join(FS.SEQ_PRIORITY).replace("TMR", "TMR（タイマの満了）")
                     + "（`fsm_spec.SEQ_PRIORITY`）。")
    if set(b) != set(GEN_KEYS):
        probs.append(f"the blocks {sorted(b)} differ from GEN_KEYS")
    return b, probs


# ------------------------------------------------------------------ document
def marker_problems(doc):
    probs = []
    for k in sorted(set(re.findall(r"<!-- (?:BEGIN|END) GENERATED (\S+) -->", doc)) - set(GEN_KEYS)):
        probs.append(f"a marker of {k!r}, which this script does not write")
    pos = -1
    for k in GEN_KEYS:
        a, e = f"<!-- BEGIN GENERATED {k} -->", f"<!-- END GENERATED {k} -->"
        na, ne = doc.count(a), doc.count(e)
        if na != 1 or ne != 1 or doc.index(a) > doc.index(e):
            probs.append(f"{k}: {na} BEGIN and {ne} END markers" + (" (END first)" if na == ne == 1 else ""))
        elif doc.index(a) < pos:
            probs.append(f"{k}: out of the order of GEN_KEYS")
        else:
            pos = doc.index(e)
    return probs


def hand_text(doc):
    return re.sub(r"<!-- BEGIN GENERATED (\S+) -->.*?<!-- END GENERATED \1 -->", "", doc, flags=re.S)


def generate(write=True):
    """the document with its blocks filled ({path: text}), or writes it"""
    try:
        doc = open(DOC, encoding="utf-8").read()
    except OSError as ex:
        print(f"unreadable: {ex}")
        return None
    probs = marker_problems(doc)
    b, p = blocks()
    probs += p
    if b is None or probs:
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


def quote_problems(doc):
    probs = []
    text = hand_text(doc)
    for pat, want, what in quotes():
        got = re.findall(pat, text)
        if not got:
            probs.append(f"{what}: the text quotes it nowhere ({pat})")
        elif any(g != want for g in got):
            probs.append(f"{what}: the text quotes {sorted(set(got))}, the sources give {want} ({pat})")
    if ROUND.search(doc):
        probs.append(f"an audit-round note left in the document: {ROUND.search(doc).group(0)!r}")
    return probs


def fresh():
    want = generate(write=False)
    if want is None:
        print("STALE or broken (see the problems above)")
        return 1
    doc = open(DOC, encoding="utf-8").read()
    probs = quote_problems(want)
    if doc != want:
        probs.append("generated blocks out of date (run final_spec.py gen)")
    for x in probs:
        print("PROBLEM  " + x)
    print("final spec up to date" if not probs else f"STALE: {len(probs)} problems")
    return 1 if probs else 0


# ------------------------------------------------------------------ self-test
def selftest():
    """Each mutation is a plausible error of the document or its sources and must be detected by its message."""
    g = globals()
    keep = {k: g[k] for k in ("DOC", "CORE", "MACROS", "PORT_DESC", "quotes")}
    tmp = tempfile.mkdtemp()
    base = open(DOC, encoding="utf-8").read()

    def doc_with(text):
        p = os.path.join(tmp, "doc.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        g["DOC"] = p

    def core_with(edit):
        p = os.path.join(tmp, "core.spice")
        with open(p, "w", encoding="utf-8") as f:
            f.write(edit(open(keep["CORE"], encoding="utf-8").read()))
        g["CORE"] = p

    def nl_with(extra):
        p = os.path.join(tmp, "dig.nl.v")
        shutil.copy(keep["MACROS"]["eeg_digital_top"]["nl"], p)
        with open(p, "a", encoding="utf-8") as f:
            f.write(extra)
        g["MACROS"] = {**keep["MACROS"], "eeg_digital_top": {**keep["MACROS"]["eeg_digital_top"], "nl": p}}

    def desc_without(name):
        g["PORT_DESC"] = {**keep["PORT_DESC"], "eeg_digital_top": {k: v for k, v in keep["PORT_DESC"]["eeg_digital_top"].items() if k != name}}

    def desc_with(name):
        g["PORT_DESC"] = {**keep["PORT_DESC"], "eeg_digital_top": {**keep["PORT_DESC"]["eeg_digital_top"], name: "x"}}

    def swap_chop(text):
        line = next(ln for ln in text.split("\n") if ln.startswith("XDIG "))
        return text.replace(line, line.replace(" CHOP CHOP1 ", " CHOP1 CHOP ", 1), 1)

    muts = [
        ("a hand edit inside a generated block", lambda: doc_with(base.replace("| 0x00 | ID |", "| 0x00 | ID2 |", 1)), "generated blocks out of date"),
        ("a block's END marker lost", lambda: doc_with(base.replace("<!-- END GENERATED timers -->", "", 1)), "timers: 1 BEGIN and 0 END"),
        ("a block doubled", lambda: doc_with(base + "\n<!-- BEGIN GENERATED ranges -->\n<!-- END GENERATED ranges -->\n"), "ranges: 2 BEGIN and 2 END"),
        ("a marker no generator writes", lambda: doc_with(base + "\n<!-- BEGIN GENERATED reg_old -->\n手で書いた表\n<!-- END GENERATED reg_old -->\n"), "a marker of 'reg_old'"),
        ("two blocks out of order", lambda: doc_with(base.replace("<!-- BEGIN GENERATED sources -->", "\x00").replace(
            "<!-- END GENERATED sources -->", "\x01").replace("<!-- BEGIN GENERATED ports_dig -->", "<!-- BEGIN GENERATED sources -->").replace(
            "<!-- END GENERATED ports_dig -->", "<!-- END GENERATED sources -->").replace("\x00", "<!-- BEGIN GENERATED ports_dig -->").replace(
            "\x01", "<!-- END GENERATED ports_dig -->")), "out of the order of GEN_KEYS"),
        ("a port without a description", lambda: desc_without("CHOP1"), "a port of the netlist without a description"),
        ("a description of no port", lambda: desc_with("SYNC"), "a description of no netlist port"),
        ("a new port in the netlist", lambda: nl_with("\n input SYNC;\n"), "a port of the netlist without a description"),
        ("two nets swapped in the core netlist", lambda: core_with(swap_chop), "generated blocks out of date"),
        ("a block the core connects to without a name", lambda: core_with(lambda t: t.replace(" eeg_afe_clk", " eeg_afe_clk2", 1)),
         "which BLOCK does not name"),
        ("a wrong SCLK limit in the text", lambda: doc_with(base.replace("SCLK は 2 MHz 以下", "SCLK は 4 MHz 以下", 1)), "SCLK's limit: the text quotes"),
        ("a wrong FIFO depth in the text", lambda: doc_with(base.replace("FIFO の深さは 8", "FIFO の深さは 4", 1)), "the FIFO depth: the text quotes"),
        ("a stale VERSION in the text", lambda: doc_with(base.replace("VERSION ＝ 0x11", "VERSION ＝ 0x10", 1)), "VERSION: the text quotes"),
        ("a quoted number dropped from the text", lambda: doc_with(base.replace("tick はフレームのサイクル 24", "tick は相 A の中ほど")), "the tick's cycle: the text quotes it nowhere"),
        ("an audit-round note left in the text", lambda: doc_with(base.replace("## 1. ", "（第 9 回）\n\n## 1. ", 1)), "an audit-round note left"),
    ]
    missed = 0
    import contextlib
    import io
    for name, put, msg in muts:
        for k, v in keep.items():
            g[k] = v
        put()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                rc = fresh()
            except Exception as ex:                    # a crash is no detection
                rc, out = 0, io.StringIO(f"crash {ex!r}")
        det = rc != 0 and msg in out.getvalue()
        missed += not det
        print(f"{'detected' if det else 'MISSED  '} {name}")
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
