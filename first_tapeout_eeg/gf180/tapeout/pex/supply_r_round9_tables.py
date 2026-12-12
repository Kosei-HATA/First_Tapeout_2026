#!/usr/bin/env python3
"""FGS audit, section 4.10 (B6, round 9): the report's tables (markdown) straight from the result files, so no number is
copied by hand.

usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_round9_tables.py gf180/tapeout/pex [section ...]
       sections: start startdc temp chop qtree (default: all)
"""
import json
import os
import sys

import numpy as np

PEX = sys.argv[1]
WANT = sys.argv[2:] or ["start", "startdc", "temp", "chop", "qtree"]
RUNS = os.path.join(PEX, "runs")
CORNERS = ("typical", "ss", "ff", "fs", "sf")
V3 = (("none", "none", "local"), ("nominal", "nominal", "local"), ("high", "high", "global"))      # bias networks, OTA1 / trunk networks, bulks
HOTV = ("hot", "hot", "global")
NAME = {"none": "網なし", "nominal": "標準", "high": "高い側", "hot": "高い側 × 1.2"}


def rng(v, f="{:.2f}", unit=""):
    v = [x for x in v if x is not None and np.isfinite(x)]
    return f"{f.format(min(v))}〜{f.format(max(v))}{unit}" if v else "—"


def load(name, file="supply_r_bias.json"):
    p = os.path.join(RUNS, name, file)
    return [r for r in json.load(open(p)) if r.get("ok", True)] if os.path.exists(p) else []


# ---------------------------------------------------------------------------------- power-on
def start():
    rows = load("supply_r_start", "supply_r_start.json")
    assert rows and all(r["done"] for r in rows), [r["run"] for r in rows if not r["done"]]
    print(f"\n起動の過渡：{len(rows)} 本、全て最後まで進んだ。起動の枝（SB）が残った本数 {sum(1 for r in rows if r['sb_end_mv'] > 100)}、基準の電流が流れなかった本数 {sum(1 for r in rows if r['i_gp_ua'] < 5)}\n")
    print("| 組 | 条件 | 網 | 起動の枝が離れる時刻（ms）と電源（V） | 基準の電流（µA）、行き過ぎ | VBN が 1 % 以内になる時刻（ms） | 網なしとの差（ms） | チップの AVDD の電流（mA） |")
    print("|---|---|---|---|---|---|---|---|")
    sets = (("base", "コーナー × 電源（1 ms、27 °C）"), ("ramp", "立ち上げの長さ"), ("temp", "温度"), ("hot", "85 °C、高い側 × 1.2"), ("coldramp", "−40 °C、100 ms"))
    for s, label in sets:
        rs = [r for r in rows if r["set"] == s]
        if not rs:
            continue
        if s == "base":
            for var in ("none", "nominal", "high"):
                q = [r for r in rs if r["variant"] == var]
                d = [r["vs_none"]["d_t_vbn_1pct_ms"] for r in q if "vs_none" in r]
                print(f"| {label} | 5 コーナー × 3.135／3.3／3.465 V（{len(q)} 本） | {NAME[var]} | {rng((r['t_sb_off_ms'] for r in q), '{:.3f}')}、{rng((r['avdd_at_sb_off'] for r in q))} | "
                      f"{rng((r['i_gp_ua'] for r in q))}、{rng((r['i_gp_overshoot'] for r in q), '{:.3f}')} 倍 | {rng((r['t_vbn_1pct_ms'] for r in q), '{:.3f}')} | {rng(d, '{:+.3f}') if d else '—'} | "
                      f"{rng((r['iavdd_ma'] for r in q))} |")
        elif s in ("temp", "hot"):
            for temp in sorted({r["temp"] for r in rs}):
                for var in ("none", "nominal", "high", "hot"):
                    q = [r for r in rs if r["variant"] == var and r["temp"] == temp]
                    if not q:
                        continue
                    d = [r["vs_none"]["d_t_vbn_1pct_ms"] for r in q if "vs_none" in r]
                    print(f"| {label} | {temp:g} °C、1 ms：typical 3.3 V、ss／fs／sf 3.135 V、ff 3.465 V（{len(q)} 本） | {NAME[var]} | {rng((r['t_sb_off_ms'] for r in q), '{:.3f}')}、{rng((r['avdd_at_sb_off'] for r in q))} | "
                          f"{rng((r['i_gp_ua'] for r in q))}、{rng((r['i_gp_overshoot'] for r in q), '{:.3f}')} 倍 | {rng((r['t_vbn_1pct_ms'] for r in q), '{:.3f}')} | {rng(d, '{:+.3f}') if d else '—'} | "
                          f"{rng((r['iavdd_ma'] for r in q))} |")
        else:
            for r in rs:
                cond = f"{r['corner']}、{r['vdd']:g} V、{r['temp']:g} °C、{r['tramp'] * 1e3:g} ms"
                d = r.get("vs_none", {}).get("d_t_vbn_1pct_ms")
                print(f"| {label} | {cond} | {NAME[r['variant']]} | {r['t_sb_off_ms']:.3f}、{r['avdd_at_sb_off']:.2f} | {r['i_gp_ua']:.2f}、{r['i_gp_overshoot']:.3f} 倍 | {r['t_vbn_1pct_ms']:.3f} | "
                      f"{'—' if d is None else format(d, '+.3f')} | {r['iavdd_ma']:.2f} |")
    print("\n終わりの値の、網なしの実行に対する比（同じ組、コーナー、電源、温度、立ち上げ。GP から ND は、バイアスのブロックのミラーの出力のドレインの電流で、"
          "NMOS のダイオードやブロックの外へ渡す電流である。NMOS のミラーを通った後のテールの電流ではない）\n")
    print("| 網 | 温度（°C） | 本数 | 基準（GP） | AFE のテールのダイオードへ（NT） | OTA1 のテールのダイオードへ（NA1） | OTA2 へ（NA2） | 量子化器へ（IQ） | ブースターへ（BLN） | DAC2 のダイオードへ（ND） | チップの AVDD の電流 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for var in ("nominal", "high", "hot"):
        for temp in sorted({r["temp"] for r in rows}):
            q = [r["vs_none"] for r in rows if r["variant"] == var and r["temp"] == temp and "vs_none" in r]
            if q:
                print(f"| {NAME[var]} | {temp:g} | {len(q)} | " + " | ".join(rng((x[k] for x in q), "{:.3f}") for k in ("i_gp_ua", "i_nt_ua", "i_na1_ua", "i_na2_ua", "i_iq_ua", "i_bln_ua", "i_nd_ua", "iavdd_ma")) + " |")
    z = [r for r in rows if r["variant"] == "zero"]
    for r in z:
        b = next(x for x in rows if x["set"] == "base" and x["variant"] == "none" and x["corner"] == r["corner"] and x["vdd"] == r["vdd"])
        print(f"\n点検（抵抗を 1 万分の 1 にした網、{r['corner']}、{r['vdd']:g} V）：基準の電流 {r['i_gp_ua']:.4f} µA（網なし {b['i_gp_ua']:.4f}）、VBN {r['vbn_afe_mv']:.3f} mV（{b['vbn_afe_mv']:.3f}）、"
              f"AVDD の電流 {r['iavdd_ma']:.4f} mA（{b['iavdd_ma']:.4f}）、VBN の 1 % の時刻 {r['t_vbn_1pct_ms']:.3f} ms（{b['t_vbn_1pct_ms']:.3f}）")


def startdc():
    rows = load("supply_r_start", "dc_sweep.json")
    if not rows:
        print("\n(dc_sweep.json がない)")
        return
    print(f"\nバイアスのブロックだけの DC の掃引（AVDD 3.6 → 0.6 V と逆向き、25 mV 刻み）：{len(rows)} 本、失敗 {sum(1 for r in rows if not r['ok'])}\n")
    print("| コーナー | 温度（°C） | 網 | 3.3 V での基準の電流（µA） | 電流が 3.3 V の値の半分に届く AVDD（V） | 3.0 V／2.7 V／3.6 V での比 | 下りと上りの差の最大（3.3 V の値に対する割合） |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        if r["ok"]:
            print(f"| {r['corner']} | {r['temp']:g} | {NAME[r['bias']]} | {r['igp_3v3_ua']:.2f} | {r['avdd_half_v']:.3f} | {r['igp_3v0_ratio']:.4f}／{r['igp_2v7_ratio']:.4f}／{r['igp_3v6_ratio']:.4f} | "
                  f"{r['updown_max_rel'] * 100:.4f} %（{r['updown_at_v']:.3f} V） |")
    ok = [r for r in rows if r["ok"]]
    print(f"\nまとめ：半分に届く AVDD {rng((r['avdd_half_v'] for r in ok))} V、下りと上りの差の最大 {max(r['updown_max_rel'] for r in ok) * 100:.4f} %")


# ---------------------------------------------------------------------------------- temperature
def temp_rows():
    """{temperature: rows} of the corner runs with the bias block in the chip's state: round 9's folders and round 8's file"""
    out = {}
    for t, name in ((-40.0, "supply_r_cold_m40"), (0.0, "supply_r_cold_0"), (85.0, "supply_r_hot_85")):
        out.setdefault(t, []).extend(load(name))
    for r in load("supply_r_bias"):
        if r.get("bias_state") == "chip" and r["case"] in CORNERS and r.get("swap") is False and r.get("bias_sides") in ("ds", "none"):
            if r["job"].startswith("ota1_") and r.get("temp") in (27.0, 85.0):
                out.setdefault(r["temp"], []).append(r)
            if r["job"].startswith("afe_") and r.get("trims") == "map" and r.get("afe_temp") in (None, 27.0):
                out.setdefault(27.0, []).append(r)
    return out


def pick(rows, kind, var):
    b, r_, bulk = var
    q = [r for r in rows if r["job"].startswith(kind + "_") and r["bias_r"] == b and r["r"] == r_ and r["bias_bulk"] == bulk and r["case"] in CORNERS
         and (kind == "ota1" or r.get("trims") == "map")]
    seen = {}
    for r in q:                                             # the same job in two files: once
        seen[r["job"] + "|" + r.get("variant", "")] = r
    return list(seen.values())


def key(r):
    return (r["case"], r["phase"], r.get("avdd", r.get("avdd_board")))


def temp():
    T = temp_rows()
    print("\nOTA1（台、チップの状態のバイアス、5 コーナー × AVDD 3.135／3.3／3.465 V × 位相 2）\n")
    print("| 温度（°C） | 網 | 本数 | 電流（mA） | 網なしとの比 | DC の利得（dB） | ループの単位利得の周波数（MHz） | 位相余裕（°） | 利得余裕（dB） |")
    print("|---|---|---|---|---|---|---|---|---|")
    for t in sorted(T):
        base = {key(r): r for r in pick(T[t], "ota1", V3[0])}
        for var in V3 + (HOTV,):
            q = pick(T[t], "ota1", var)
            if not q:
                continue
            ratio = [r["idd"] / base[key(r)]["idd"] for r in q if key(r) in base]
            print(f"| {t:g} | {NAME[var[0]]} | {len(q)} | {rng((r['idd'] * 1e3 for r in q), '{:.3f}')} | {rng(ratio, '{:.3f}') if var[0] != 'none' else '—'} | {rng((r['A_dc_db'] for r in q))} | "
                  f"{rng((r['T_ugf_hz'] / 1e6 for r in q), '{:.1f}')} | {rng((r['PM_deg'] for r in q), '{:.1f}')} | {rng((r['GM_db'] for r in q), '{:.1f}')} |")
    print("\nAFE（チップの台、文書のコーナーごとのトリム、基板の AVDD 3.40／3.45 V、位相 2）\n")
    print("| 温度（°C） | 網 | 本数 | 雑音（nVrms） | 網なしとの比 | 利得 | 網なしとの比 | 入力対の VDS − VDSAT の最小（mV） | AFE の電流（mA） | 基準の電流（µA） |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for t in sorted(T):
        base = {key(r): r for r in pick(T[t], "afe", V3[0])}
        for var in V3 + (HOTV,):
            q = pick(T[t], "afe", var)
            if not q:
                continue
            nr = [r["noise_total_nv"] / base[key(r)]["noise_total_nv"] for r in q if key(r) in base]
            gr = [r["gain"] / base[key(r)]["gain"] for r in q if key(r) in base]
            mg = [min(r["margin_p"], r["margin_n"]) * 1e3 for r in q]
            worst = min(q, key=lambda r: min(r["margin_p"], r["margin_n"]))
            print(f"| {t:g} | {NAME[var[0]]} | {len(q)} | {rng((r['noise_total_nv'] for r in q), '{:.3f}')} | {rng(nr, '{:.3f}') if var[0] != 'none' else '—'} | {rng((r['gain'] for r in q))} | "
                  f"{rng(gr, '{:.4f}') if var[0] != 'none' else '—'} | {min(mg):.1f}（{worst['case']}、{worst.get('avdd_board')} V） | {rng((r['iafe'] * 1e3 for r in q))} | {rng((r['ib_gp'] * 1e6 for r in q))} |")
    print("\nコーナーごとの AFE の入力対の余裕の最小（mV）と雑音（nVrms、位相と基板の AVDD の範囲）\n")
    print("| 温度（°C） | 網 | " + " | ".join(CORNERS) + " |")
    print("|---|---|" + "---|" * len(CORNERS))
    for t in sorted(T):
        for var in V3 + (HOTV,):
            q = pick(T[t], "afe", var)
            if q:
                cells = []
                for c in CORNERS:
                    qc = [r for r in q if r["case"] == c]
                    cells.append(f"{min(min(r['margin_p'], r['margin_n']) for r in qc) * 1e3:.1f}、{rng((r['noise_total_nv'] for r in qc), '{:.2f}')}" if qc else "—")
                print(f"| {t:g} | {NAME[var[0]]} | " + " | ".join(cells) + " |")


# ---------------------------------------------------------------------------------- chopper
def chop():
    d = os.path.join(RUNS, "supply_r_chop_corner")
    res = {}
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        f = os.path.join(d, n, "res.json")
        if os.path.exists(f):
            r = json.load(open(f))
            if r["ok"]:
                res[n] = r
    if not res:
        print("\n(supply_r_chop_corner に結果がない)")
        return
    print(f"\nチョッパを動かした AFE の過渡（診断の台、コーナーごとのチップの台のバイアス、27 °C）：{len(res)} 本\n")
    print("| コーナー | 幹の抵抗、バイアス | 長さ（ms） | VBN／VBCM（V） | 利得 | 落ち着いた後の方形波の振幅（mV） | 二つの位相の保持の値（mV） | 平均（mV） | ブランキングの外のリップル（mV p-p） | AFE の電流（mA） |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for n, r in sorted(res.items(), key=lambda x: (CORNERS.index(x[1].get("corner", "typical")), x[1]["r"] != "none", x[1]["r"], x[1].get("tstop", 0))):
        e = r.get("end") or {}
        print(f"| {r.get('corner', 'typical')} | {NAME.get(r['r'], r['r'])}、{r['bias']} | {r.get('tstop', 0) * 1e3:g} | {r.get('vbn', float('nan')):.4f}／{r.get('vbcm', float('nan')):.4f} | {r.get('gain', float('nan')):.2f} | "
              f"{e.get('square', float('nan')) * 1e3:+.3f} | {e.get('phase_a', float('nan')) * 1e3:+.3f}／{e.get('phase_b', float('nan')) * 1e3:+.3f} | {e.get('mean', float('nan')) * 1e3:+.4f} | "
              f"{r.get('pp_all', float('nan')) * 1e3:.2f} | {r.get('idd', float('nan')) * 1e3:.2f} |")


# ---------------------------------------------------------------------------------- quantizer
def qtree():
    rows = load("supply_r_qtree", "supply_r_qtree.json")
    lad = json.load(open(os.path.join(PEX, "..", "layout", "runs", "audit_fgs_20261209", "supply_ladder_quant.json")))
    p = lad["places"]["DVDD quantizer"]
    print("\n量子化器の DVDD の網（supply_ladder_quant.json）\n")
    print("| 部分 | 層、幅、長さ | 接続の数 | 接続の間の合計（□） |")
    print("|---|---|---|---|")
    import collections
    kinds = collections.Counter((w["kind"], w["layer"], w["width_um"], w["length_um"], w["taps"], w["squares_between_taps"]) for w in p["wires"])
    for (kind, layer, w, ln, taps, sq), n in sorted(kinds.items(), key=lambda x: -x[0][3]):
        print(f"| {n} 本 | {layer}、{w:g} µm（外形）、{ln:g} µm | {taps} | {sq:g} |")
    print(f"\n抵抗 {len(p['resistors'])} 個、節点 {len(p['all_nodes'])} 個、Via3 の先の p+ のコンタクト {p['source_contacts_total']} 個、n-well のタップ {p['tap_contacts_total']} 個。比較器 1 個の群：ラッチのセル "
          f"{p['units'][0]['near']['contacts']} 個（{p['group_fingers_max']['near']}）、論理のセル {p['units'][0]['far']['contacts']} 個（{p['group_fingers_max']['far']}）\n")
    print("| 抵抗の値 | ピンから群までの経路の抵抗（Ω）：最小〜最大 | 全ての比較器が同じ電流のときの、全電流あたりの降下（Ω）：最小〜最大 |")
    print("|---|---|---|")
    for tag, s in lad["summary"].items():
        print(f"| {NAME[tag]}（ビア {s['rvia_ohm']:g} Ω、{s['rsq_ohm']:g} Ω/□） | {s['path_ohm_range'][0]:.1f}〜{s['path_ohm_range'][1]:.1f} | {s['equal_current_ohm_range'][0]:.1f}〜{s['equal_current_ohm_range'][1]:.1f} |")
    if not rows:
        print("\n(supply_r_qtree.json がない)")
        return
    print(f"\n静的なしきい値の台（木を入れた網表）：{len(rows)} 本\n")
    print("| コーナー、温度 | バイアス | DVDD の木 | 容量 | 接地のビア（Ω） | DVDD の電流：平均（µA）、ピーク（mA） | 群での DVDD の最低（V）：最も遠いラッチ、最も近いラッチ、ストローブの駆動 | 次のストローブの前（V） | "
          "ずれたしきい値（31 個のうち）、最大（mV） | 泡 | TH の遅れ（ns）：中央、最大 | 基準との差（ns）：中央、範囲 | 取り込み（61.0 ns）に対する最大の割合 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    for r in sorted(rows, key=lambda r: (r["ramp"] is not None, CORNERS.index(r["case"]), r["temp"], ["bench", "none", "nominal", "high"].index(r["bias"]), order[r["tree"]], r["cap"], r.get("avss_r", 0))):
        dl = np.array([np.nan if x is None else x for x in r["delay_s"]], float) * 1e9
        ag = r.get("against")
        vm = r.get("vmin") or {}
        far = min((vm[k] for k in ("u0_latch", "u16_latch") if k in vm), default=None)
        near = min((vm[k] for k in ("u15_latch", "u30_latch") if k in vm), default=None)
        print(f"| {r['case']}、{r['temp']:g} °C{'（ランプの一部）' if r['ramp'] else ''} | {r['bias']} | {NAME.get(r['tree'], r['tree']) if r['tree'] != 'zero' else '1 万分の 1'} | {'群' if r['cap'] == 'local' else 'ピン'} | {r.get('avss_r') or '—'} | "
              f"{r['idvdd_a'] * 1e6:.1f}、{r['idvdd_pk_a'] * 1e3:.2f} | " + ("—" if far is None else f"{far:.3f}、{near:.3f}、{vm['strobe']:.3f}") + f" | {'—' if r.get('vpre_u0') is None else format(r['vpre_u0'], '.4f')} | "
              + ("基準" if not ag else f"{ag['differing']}、{ag['max_mv']:.2f}") + f" | {r['bubble_strobes']} | {np.nanmedian(dl):.3f}、{np.nanmax(dl):.3f} | "
              + ("—" if not ag or not ag.get("delay_diff_ns") else f"{ag['delay_diff_ns']['median']:+.3f}、{ag['delay_diff_ns']['min']:+.3f}〜{ag['delay_diff_ns']['max']:+.3f}（{ag['same_strobe']} 個）")
              + f" | {r['delay_max_over_capture'] * 100:.1f} % |")


for w in WANT:
    {"start": start, "startdc": startdc, "temp": temp, "chop": chop, "qtree": qtree}[w]()
