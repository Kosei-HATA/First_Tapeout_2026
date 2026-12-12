#!/usr/bin/env python3
"""FGS audit, section 4.10 (B6, round 9): the report's tables (markdown) straight from the result files, so no number is
copied by hand.

usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_round9_tables.py gf180/tapeout/pex [section ...]
       sections: start startdc temp chop qtree pads (default: all)
"""
import json
import os
import re
import sys

import numpy as np

PEX = sys.argv[1]
WANT = sys.argv[2:] or ["start", "startdc", "sb", "sbtr", "sbprobe", "sbmc", "temp", "chop", "qtree", "qdelay", "qlater", "pads", "em"]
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
    sets = (("base", "コーナー × 電源（1 ms、27 °C）"), ("ramp", "立ち上げの長さ"), ("temp", "温度"), ("hot", "85 °C、高い側 × 1.2"), ("coldramp", "−40 °C、100 ms"), ("mc", "Monte Carlo"))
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
        elif s == "mc":
            for var in ("none", "nominal", "high"):
                q = [r for r in rs if r["variant"] == var]
                print(f"| {label} | PDK の統計の模型（プロセスと素子ごとのばらつき）、3.3 V、27 °C、1 ms（{len(q)} 個） | {NAME[var]} | {rng((r['t_sb_off_ms'] for r in q), '{:.3f}')}、{rng((r['avdd_at_sb_off'] for r in q))} | "
                      f"{rng((r['i_gp_ua'] for r in q))}、{rng((r['i_gp_overshoot'] for r in q), '{:.3f}')} 倍 | {rng((r['t_vbn_1pct_ms'] for r in q), '{:.3f}')} | —（同じ種でも同じ個体ではない） | "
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
    allr = json.load(open(os.path.join(RUNS, "supply_r_start", "dc_sweep.json")))
    print(f"\nバイアスのブロックだけの DC の掃引（AVDD 3.6 → 0.6 V と逆向き、25 mV 刻み）：{len(allr)} 本、失敗 {sum(1 for r in allr if not r['ok'])}\n")
    print("| コーナー | 温度（°C） | 3.3 V での基準の電流（µA）：網なし／標準／高い側 | 電流が 3.3 V の値の半分に届く AVDD（V）：同 | 3.0 V での比：同 | 2.7 V での比：同 | 下りと上りの差の最大（3.3 V の値に対する割合）：同 |")
    print("|---|---|---|---|---|---|---|")
    by = {(r["corner"], r["temp"], r["bias"]): r for r in rows}
    for c in CORNERS:
        for t in sorted({r["temp"] for r in rows}):
            g = [by.get((c, t, b)) for b in ("none", "nominal", "high")]
            if not any(g):
                continue
            f = lambda k, fmt: "／".join("—" if r is None else format(r[k], fmt) for r in g)  # noqa: E731
            print(f"| {c} | {t:g} | {f('igp_3v3_ua', '.2f')} | {f('avdd_half_v', '.3f')} | {f('igp_3v0_ratio', '.4f')} | {f('igp_2v7_ratio', '.4f')} | "
                  + "／".join("—" if r is None else f"{r['updown_max_rel'] * 100:.4f} %" for r in g) + " |")
    half = {b: rng((r["avdd_half_v"] for r in rows if r["bias"] == b), "{:.3f}") for b in ("none", "nominal", "high")}
    rat = {k: rng((r[k] for r in rows), "{:.3f}") for k in ("igp_3v0_ratio", "igp_2v7_ratio", "igp_3v6_ratio")}
    print(f"\nまとめ：電流が 3.3 V の値の半分に届く AVDD は、網なし {half['none']} V、標準 {half['nominal']} V、高い側 {half['high']} V。"
          f"下りと上りの差の最大は {max(r['updown_max_rel'] for r in rows) * 100:.4f} %。"
          f"3.0 V での比は {rat['igp_3v0_ratio']}、2.7 V での比は {rat['igp_2v7_ratio']}、3.6 V での比は {rat['igp_3v6_ratio']}（上の端の値は、起動の節点が持ち上がる 1 本の値。4.10.10 節）")


# ---------------------------------------------------------------------------------- the start-up node at high AVDD
def sb_rows():
    """every DC sweep's row with the start-up node's readings, read again from the csv tables (the archived folder's
    sweeps were written before those readings existed; supply_r_start_sb holds the later sweeps)"""
    sys.path.insert(0, PEX)
    import supply_r_start as SS
    rows = []
    for name in ("supply_r_start", "supply_r_start_sb"):
        d = os.path.join(RUNS, name, "dc")
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.startswith("."):                 # the external drive (exFAT) keeps ._ files beside the folders
                continue
            c, t, b = f.split("_")
            dn, up = (os.path.join(d, f, x) for x in ("down.csv", "up.csv"))
            if os.path.exists(dn) and os.path.exists(up):
                rows.append(dict(corner=c, temp=float(t), bias=b, **SS.dc_row(np.loadtxt(dn), np.loadtxt(up))))
    return rows, SS.SB_KNEE


def sb():
    rows, knee = sb_rows()
    by = {(r["corner"], r["temp"], r["bias"]): r for r in rows}
    temps = sorted({r["temp"] for r in rows})
    print(f"\n起動の節点（SB）の電位（バイアスのブロックだけの DC の掃引 {len(rows)} 本から。ブロックが動いている間、SB は低い）\n")
    print("| コーナー | 温度（°C） | AVDD 3.135 V での SB（mV）：網なし／標準／高い側 | 3.3 V：同 | 3.465 V（電源の範囲の上の端）：同 | 3.6 V（範囲の外）：同 | "
          f"SB が {knee:g} V を超える最も低い AVDD（高い側） | 基準の電流の、直線（2.0〜3.3 V）からのずれ：3.465 V／3.6 V（高い側） |")
    print("|---|---|---|---|---|---|---|---|")
    for c in CORNERS:
        for t in temps:
            g = [by.get((c, t, b)) for b in ("none", "nominal", "high")]
            if not all(g):
                continue
            f = lambda k: "／".join(f"{r[k]:.0f}" for r in g)  # noqa: E731
            h = g[2]
            print(f"| {c} | {t:g} | {f('sb_3v135_mv')} | {f('sb_3v3_mv')} | {f('sb_3v465_mv')} | {f('sb_3v6_mv')} | "
                  f"{'3.6 V までにない' if h['sb_knee_v'] is None else format(h['sb_knee_v'], '.3f') + ' V'} | {h['igp_dev_3v465'] * 100:+.2f} %／{h['igp_dev_3v6'] * 100:+.2f} % |")
    cold = [r for r in rows if r["bias"] == "cold"]
    if cold:
        print("\n−40 °C の抵抗（高い側の 0.78 倍。金属の温度の係数による値）での同じ値\n")
        print(f"| コーナー | 3.135 V での SB（mV） | 3.3 V | 3.465 V | 3.6 V | SB が {knee:g} V を超える最も低い AVDD | 基準の電流のずれ：3.465 V／3.6 V |")
        print("|---|---:|---:|---:|---:|---|---|")
        for c in CORNERS:
            r = by.get((c, -40.0, "cold"))
            if r:
                print(f"| {c} | {r['sb_3v135_mv']:.0f} | {r['sb_3v3_mv']:.0f} | {r['sb_3v465_mv']:.0f} | {r['sb_3v6_mv']:.0f} | "
                      f"{'3.6 V までにない' if r['sb_knee_v'] is None else format(r['sb_knee_v'], '.3f') + ' V'} | {r['igp_dev_3v465'] * 100:+.2f} %／{r['igp_dev_3v6'] * 100:+.2f} % |")
    top = lambda b, t=None: max((r["sb_3v465_mv"], r["corner"], r["temp"]) for r in rows if r["bias"] == b and (t is None or r["temp"] == t))  # noqa: E731
    print("\nまとめ：電源の範囲の上の端（3.465 V）での SB の最大は、" + "、".join(
        f"{NAME.get(b, '−40 °C の抵抗')} {top(b)[0]:.0f} mV（{top(b)[1]}、{top(b)[2]:g} °C）" for b in ("none", "nominal", "high", "cold") if any(r["bias"] == b for r in rows))
          + f"。27 °C 以上での最大は {max(r['sb_3v465_mv'] for r in rows if r['temp'] >= 27):.0f} mV。"
          f"3.6 V までに SB が {knee:g} V を超える掃引：" + ("、".join(f"{r['corner']}・{r['temp']:g} °C・{NAME.get(r['bias'], '−40 °C の抵抗')}（{r['sb_knee_v']:.3f} V から）"
                                                       for r in sorted(rows, key=lambda r: r["sb_knee_v"] or 9) if r["sb_knee_v"] is not None) or "なし")
          + f"。基準の電流の直線からのずれは、3.465 V で {rng((r['igp_dev_3v465'] * 100 for r in rows), '{:+.2f}')} %、3.6 V で {rng((r['igp_dev_3v6'] * 100 for r in rows), '{:+.2f}')} %")


cname = lambda b: NAME.get(b, "−40 °C の抵抗（高い側 × 0.78）")  # noqa: E731


def sbtr():
    """the power-on transients on the chip's deck at -40 C (sets coldtop, overtop, coldtopmc)"""
    # the report lists a folder under every set that holds its condition (ff, 3.465 V, -40 C is also in the temp set)
    tr = [r for r in load("supply_r_start_sb", "supply_r_start.json") if r["set"] in ("coldtop", "overtop", "coldtopmc")]
    assert len({r["run"] for r in tr}) == len(tr)
    if tr:
        assert all(r["done"] for r in tr), [r["run"] for r in tr if not r["done"]]
        cr, mc = [r for r in tr if r.get("mc") is None], [r for r in tr if r.get("mc") is not None]
        print(f"\nチップの段の起動の台（電源の立ち上がりからの過渡、−40 °C、立ち上げ 1 ms）：コーナーの {len(cr)} 本と Monte Carlo の {len(mc)} 本、全て最後まで進んだ\n")
        print("| コーナー | 電源（V） | 網 | 起動の枝が離れる時刻（ms） | 終わりの SB（mV） | 基準の電流（µA）と網なしに対する比 | VBN（mV）と比 | VBN が 1 % 以内になる時刻（ms） | チップの AVDD の電流（mA） |")
        print("|---|---|---|---:|---:|---|---|---:|---:|")
        order = {"none": 0, "nominal": 1, "cold": 2, "high": 3}
        for r in sorted(cr, key=lambda r: (r["vdd"], CORNERS.index(r["corner"]), order[r["variant"]])):
            vs = r.get("vs_none", {})
            print(f"| {r['corner']} | {r['vdd']:g}{'（範囲の外）' if r['vdd'] > 3.47 else ''} | {cname(r['variant'])} | {r['t_sb_off_ms']:.3f} | {r['sb_end_mv']:.0f} | "
                  f"{r['i_gp_ua']:.2f}" + (f"、{vs['i_gp_ua']:.3f} 倍" if vs else "") + f" | {r['vbn_afe_mv']:.1f}" + (f"、{vs['vbn_afe_mv']:.4f} 倍" if vs else "")
                  + f" | {r['t_vbn_1pct_ms']:.3f} | {r['iavdd_ma']:.2f} |")
        q = [r for r in cr if r["vdd"] < 3.47]
        print(f"\nまとめ（3.465 V の {len(q)} 本）：終わりの SB の最大は "
              + "、".join(f"{cname(b)} {max(r['sb_end_mv'] for r in q if r['variant'] == b):.0f} mV" for b in ("none", "nominal", "cold", "high") if any(r["variant"] == b for r in q))
              + f"。基準の電流が流れなかった本数 {sum(1 for r in tr if r['i_gp_ua'] < 5)}")
        if mc:
            print(f"\nMonte Carlo（typical のまわりの製造ばらつきと素子ごとの不整合、−40 °C、3.465 V、{len({r['mc'] for r in mc})} 個 × 網ごと）\n")
            print("| 網 | 本数 | 起動の枝が離れる時刻（ms） | 終わりの SB（mV）：最小〜最大 | 基準の電流（µA） | VBN が 1 % 以内になる時刻（ms） | 基準の電流が流れなかった本数 |")
            print("|---|---:|---|---|---|---|---:|")
            for b in ("none", "nominal", "high"):
                g = [r for r in mc if r["variant"] == b]
                if g:
                    print(f"| {cname(b)} | {len(g)} | {rng((r['t_sb_off_ms'] for r in g), '{:.3f}')} | {rng((r['sb_end_mv'] for r in g), '{:.0f}')} | {rng((r['i_gp_ua'] for r in g), '{:.2f}')} | "
                          f"{rng((r['t_vbn_1pct_ms'] for r in g), '{:.3f}')} | {sum(1 for r in g if r['i_gp_ua'] < 5)} |")


def sbprobe():
    """the levels around the start-up pull-down XSU2, and the two sides of the start-up node as single devices"""
    pdir = os.path.join(RUNS, "supply_r_start_sb", "sbprobe")
    names = sorted(x for x in os.listdir(pdir) if x.startswith("sbprobe_") and x.endswith(".json")) if os.path.isdir(pdir) else []
    key = lambda f: (f.split("_")[1], float(f.split("_")[2][:-5]))  # noqa: E731
    devs = {}
    for f in names:
        q = os.path.join(pdir, "sbdev_" + f[len("sbprobe_"):])
        if os.path.exists(q):
            devs[key(f)] = json.load(open(q))
    worst = min(devs, key=lambda k: devs[k]["xsu2_ua"]["none"] / devs[k]["pullup_ua"]["3.465"]) if devs else None
    for f in names:
        if worst is not None and key(f) != worst:
            continue
        pr = json.load(open(os.path.join(pdir, f)))
        print(f"\n原因の確認（{pr[0]['corner']}、{pr[0]['temp']:g} °C。バイアスのブロックだけの DC。XSU2：起動の節点を引き下げる NMOS、ゲートは G1。"
              f"書き換えた網表で、XSU2 のソースは接地の群 {next(r['xsu2_node'] for r in pr if r['bias'] != 'none')}、G1 を作るダイオード（XMN1）のソースは群 {next(r['g1_diode_node'] for r in pr if r['bias'] != 'none')}）\n")
        print("| 網 | AVDD（V） | XSU2 のソースの電位（mV） | G1 のダイオードのソースの電位（mV） | G1（mV） | XSU2 のゲート・ソース間の電圧（mV） | SB（mV） | 基準の電流（µA） |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in pr:
            print(f"| {cname(r['bias'])} | {r['avdd']:.3f} | {r['xsu2_source_mv']:.2f} | {r['g1_diode_source_mv']:.2f} | {r['g1_mv']:.1f} | {r['xsu2_vgs_mv']:.1f} | {r['sb_mv']:.0f} | {r['igp_ua']:.2f} |")
        dv = devs.get(key(f))
        if dv:
            up, dn = dv["pullup_ua"], dv["xsu2_ua"]
            print(f"\n素子だけの確認（{dv['corner']}、{dv['temp']:g} °C。回路図の素子と PDK の模型。診断）：引き上げ（PMOS W1/L50 の 2 個直列）の電流は "
                  + "、".join(f"AVDD {v} V で {i:.2f} µA" for v, i in up.items())
                  + "。XSU2（W10/L1）が飽和で流せる電流は、上の表の 3.465 V でのゲートとソースの電位で、"
                  + "、".join(f"{cname(b)} {i:.2f} µA（引き上げの {i / up['3.465']:.2f} 倍）" for b, i in dn.items())
                  + f"。網なしの値は、3.6 V の引き上げに対して {dn['none'] / up['3.6']:.2f} 倍")
    if devs:
        order = ("none", "nominal", "cold", "high")
        print(f"\n引き下げの余裕（XSU2 が飽和で流せる電流 ÷ 引き上げの電流。AVDD 3.465 V。素子だけの確認、{len(devs)} 条件。1 倍を下回ると、SB は低く保てない）\n")
        print("| コーナー | 温度（°C） | 基準の電流（µA、網なし） | 引き上げの電流（µA） | XSU2 が流せる電流（µA）：網なし／標準／高い側 | 余裕（倍）：網なし／標準／高い側 | −40 °C の抵抗での余裕（倍） | XSU2 のソースの降下（mV）：標準／高い側 |")
        print("|---|---:|---:|---:|---|---|---:|---|")
        for c in CORNERS:
            for t in sorted({k[1] for k in devs}):
                dv = devs.get((c, t))
                if not dv:
                    continue
                pr = {r["bias"]: r for r in json.load(open(os.path.join(pdir, f"sbprobe_{c}_{t:g}.json"))) if abs(r["avdd"] - 3.465) < 1e-6}
                up, dn = dv["pullup_ua"]["3.465"], dv["xsu2_ua"]
                print(f"| {c} | {t:g} | {pr['none']['igp_ua']:.2f} | {up:.2f} | " + "／".join(f"{dn[b]:.2f}" for b in ("none", "nominal", "high")) + " | "
                      + "／".join(f"{dn[b] / up:.2f}" for b in ("none", "nominal", "high")) + f" | {format(dn['cold'] / up, '.2f') if 'cold' in dn else '—'} | "
                      + "／".join(f"{pr[b]['xsu2_source_mv']:.1f}" for b in ("nominal", "high")) + " |")
        low = lambda b, tsel: min(((dv["xsu2_ua"][b] / dv["pullup_ua"]["3.465"], k) for k, dv in devs.items() if b in dv["xsu2_ua"] and tsel(k[1])), default=None)  # noqa: E731
        txt = []
        for b in order:
            x = low(b, lambda t: True)
            if x:
                txt.append(f"{cname(b)} {x[0]:.2f} 倍（{x[1][0]}、{x[1][1]:g} °C）")
        warm = [low(b, lambda t: t >= 27) for b in ("none", "nominal", "high")]
        print("\nまとめ：余裕の最小は、" + "、".join(txt) + "。27 °C 以上での最小は、"
              + "、".join(f"{cname(b)} {x[0]:.2f} 倍（{x[1][0]}、{x[1][1]:g} °C）" for b, x in zip(("none", "nominal", "high"), warm) if x))


def sbmc():
    """Monte Carlo of the start-up node with the bias block alone"""
    import supply_r_start as SS
    knee = SS.SB_KNEE
    mdir = os.path.join(RUNS, "supply_r_start_sb", "sbmc")
    files = [x for x in os.listdir(mdir) if x.endswith(".json") and (x.startswith("sbmc_") or x.startswith("sbmm_"))] if os.path.isdir(mdir) else []
    for f in sorted(files, key=lambda x: (x.startswith("sbmm_"), float(x[:-5].split("_")[-1]))):
        rows_ = json.load(open(os.path.join(mdir, f)))
        bad = [r for r in rows_ if not r["ok"]]
        mr = [r for r in rows_ if r["ok"]]
        t, c = mr[0]["temp"], mr[0].get("corner")
        kind = "typical のまわりの製造ばらつきと、素子ごとの不整合（PDK の統計の模型）" if c is None else f"{c} のコーナーの模型に、素子ごとの不整合だけを重ねた場合"
        print(f"\n起動の節点の Monte Carlo（{t:g} °C。{kind}。バイアスのブロックだけの DC、AVDD 3.6 → 3.0 V。{len({r['seed'] for r in mr})} 個 × 網ごと。"
              f"解けなかった実行 {len(bad)} 本）\n")
        print(f"| 網 | 個数 | 3.3 V での SB（mV）：中央／最大 | 3.465 V（電源の範囲の上の端）：中央／最大 | 3.6 V（範囲の外）：中央／最大 | SB が {knee:g} V を超える個数：3.3 V まで／3.465 V まで／3.6 V まで | "
              "基準の電流の比 3.465 V／3.3 V：最小〜最大 | 3.6 V／3.3 V：最小〜最大 |")
        print("|---|---:|---|---|---|---|---|---|")
        for b in ("none", "nominal", "cold", "high", "hot"):
            g = [r for r in mr if r["bias"] == b]
            if not g:
                continue
            md = lambda k: f"{np.median([r[k] for r in g]):.0f}／{max(r[k] for r in g):.0f}"  # noqa: E731
            nk = lambda v: sum(1 for r in g if r["sb_knee_v"] is not None and r["sb_knee_v"] <= v + 1e-9)  # noqa: E731
            print(f"| {cname(b)} | {len(g)} | {md('sb_3.3_mv')} | {md('sb_3.465_mv')} | {md('sb_3.6_mv')} | {nk(3.3)}／{nk(3.465)}／{nk(3.6)} | "
                  f"{rng((r['igp_3v465_over_3v3'] for r in g), '{:.4f}')} | {rng((r['igp_3v6_over_3v3'] for r in g), '{:.4f}')} |")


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
    long = {n: r for n, r in res.items() if r.get("tstop", 0) > 1e-3 and "end" in r}
    print(f"\nチョッパを動かした AFE の過渡（診断の台、コーナーごとのチップの台のバイアス、27 °C、1.5 ms）：{len(long)} 本\n")
    print("| コーナー | 幹の抵抗とバイアスの網 | VBN／VBCM／AFE の電源（V） | BLN／BLP（µA） | 落ち着いた後の方形波の振幅（mV） | 網なしとの差（mV） | 二つの位相の保持の値（mV） | 出力の平均（mV） | "
          "ブランキングの外のリップル（mV p-p） | 網なしとの差（mV） | AFE の電流（mA） |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    base = {r.get("corner", "typical"): r for r in long.values() if r["r"] == "none"}
    for n, r in sorted(long.items(), key=lambda x: (CORNERS.index(x[1].get("corner", "typical")), ["none", "zero", "nominal", "high"].index(x[1]["r"]))):
        e, c = r["end"], r.get("corner", "typical")
        b = base.get(c) if r["r"] != "none" else None
        print(f"| {c} | {NAME.get(r['r'], r['r'])} | {r['vbn']:.4f}／{r['vbcm']:.4f}／{r['vdd']:.4f} | {r['bln_ua']:.2f}／{r['blp_ua']:.2f} | {e['square'] * 1e3:+.4f} | "
              + ("—" if b is None else f"{(e['square'] - b['end']['square']) * 1e3:+.4f}") + f" | {e['phase_a'] * 1e3:+.4f}／{e['phase_b'] * 1e3:+.4f} | {e['mean'] * 1e3:+.4f} | {r['pp_all'] * 1e3:.3f} | "
              + ("—" if b is None else f"{(r['pp_all'] - b['pp_all']) * 1e3:+.3f}") + f" | {r['idd_ma']:.3f} |")
    short = {n: r for n, r in res.items() if n not in long}
    if short:
        print("\n点検（200 µs の実行。抵抗を 1 万分の 1 にした網と、網なし）\n")
        for n, r in sorted(short.items()):
            print(f"- {r.get('corner', 'typical')}、{NAME.get(r['r'], '1 万分の 1' if r['r'] == 'zero' else r['r'])}：平均 {r['mean'] * 1e3:+.5f} mV、方形波 {r['square'] * 1e3:+.5f} mV、リップル {r['pp'] * 1e3:.4f} mV p-p、AFE の電流 {r['idd_ma']:.4f} mA")


# ---------------------------------------------------------------------------------- quantizer
UPPER = [0.019, 0.051]         # V: the upper part of the ramp (supply_r_qtree.py --ramp 0.019 0.051): the comparators U22 to U30 alone, every time below 100 us


def qtree():
    rows = [r for r in load("supply_r_qtree", "supply_r_qtree.json") if r["ramp"] != UPPER]      # the upper-ramp runs: qdelay()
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
    print("| コーナー、温度 | バイアス | DVDD の木 | 容量 | 接地のビア（Ω）と接地の持ち上がり | 解法、最大の刻み | DVDD の電流：平均（µA）、ピーク（mA。最初のストローブでの値） | 実行の全体での DVDD の最低（V。最も低い群では、どの実行でも最初のストローブでの値）：読んだ 4 個の比較器（U0、U15、U16、U30）のラッチの群のうち最も低い群、最も高い群、ストローブの駆動の所 | 次のストローブの前（V） | "
          "ずれたしきい値（31 個のうち）、最大（mV） | 泡 | TH の遅れ（ns。この実行の読み。U22〜U30 は 1 ns 刻み）：中央、最大 | 基準との差（ns。同）：中央、範囲 | 取り込み（61.0 ns）に対する最大の割合（同） |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    BN = {"bench": "台の理想の電源", "none": "ブロック（網なし）", "nominal": "ブロック（標準の網）", "high": "ブロック（高い側の網）"}
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    for r in sorted(rows, key=lambda r: (r["ramp"] is not None, CORNERS.index(r["case"]), r["temp"], ["bench", "none", "nominal", "high"].index(r["bias"]), order[r["tree"]], r["cap"], r.get("avss_r", 0),
                                         r.get("solver") or "", r.get("tmax") or "")):
        dl = np.array([np.nan if x is None else x for x in r["delay_s"]], float) * 1e9
        ag = r.get("against")
        vm = r.get("vmin") or {}
        lat = {k[:-6].upper(): vm[k] for k in ("u0_latch", "u15_latch", "u16_latch", "u30_latch") if k in vm}
        far = min(lat.values(), default=None)
        near = max(lat.values(), default=None)
        lo = "" if not lat else min(lat, key=lat.get)
        hi = "" if not lat else max(lat, key=lat.get)
        assert not lat or len(lat) == 4, lat
        gnd = "—" if not r.get("avss_r") else f"{r['avss_r']:g}" + ("" if r.get("vgnd_max") is None else f"（平均 {r['vgnd_avg'] * 1e3:.2f} mV、最大 {r['vgnd_max'] * 1e3:.2f} mV）")
        num = ("sparse" if r.get("solver") == "sparse" else "KLU") + "、" + (r.get("tmax") or "2n").replace("n", " ns") + ("、終了の時刻 +1 ns" if r.get("pad_end") else "")
        part = "" if not r["ramp"] else f"（ランプの一部 {r['ramp'][0] * 1e3:g}〜{r['ramp'][1] * 1e3:g} mV）".replace("-", "−")
        print(f"| {r['case']}、{r['temp']:g} °C{part} | {BN[r['bias']]} | {NAME.get(r['tree'], r['tree']) if r['tree'] != 'zero' else '1 万分の 1'} | {'群' if r['cap'] == 'local' else 'ピン'} | {gnd} | {num} | "
              f"{r['idvdd_a'] * 1e6:.1f}、{r['idvdd_pk_a'] * 1e3:.2f} | " + ("—" if far is None or r["tree"] == "zero" else f"{far:.3f}（{lo}）、{near:.3f}（{hi}）、{vm['strobe']:.3f}") + f" | {'—' if r.get('vpre_u0') is None else format(r['vpre_u0'], '.4f')} | "
              + ("基準" if not ag else f"{ag['differing']}、{ag['max_mv']:.2f}") + f" | {r['bubble_strobes']} | {np.nanmedian(dl):.3f}、{np.nanmax(dl):.3f} | "
              + ("—" if not ag or not ag.get("delay_diff_ns") else f"{ag['delay_diff_ns']['median']:+.3f}、{ag['delay_diff_ns']['min']:+.3f}〜{ag['delay_diff_ns']['max']:+.3f}（{ag['same_strobe']} 個）")
              + f" | {r['delay_max_over_capture'] * 100:.1f} % |")
    allr = json.load(open(os.path.join(RUNS, "supply_r_qtree", "supply_r_qtree.json")))
    bad = [r for r in allr if not r["ok"]]

    def stop_of(r):
        """where the run stopped, from its log and its deck"""
        d = os.path.join(RUNS, "supply_r_qtree", r["job"])
        try:
            log, deck = open(os.path.join(d, "run.log")).read(), open(os.path.join(d, "tb.spice")).read()
        except OSError:
            return r["error"]
        tstop = float(re.search(r"^tran \S+ (\S+) 0 ", deck, re.M).group(1))
        if "initial timepoint" in log:
            return "過渡の最初の点で中断"
        m = re.search(r"Timestep too small; time = (\S+), timestep", log)
        if not m:                    # the first runs' logs on disk do not hold the line; they stopped within seconds ("initial timepoint", seen on the screen)
            return "過渡の最初の点で中断" if r["seconds"] < 60 else r["error"]
        t = float(m.group(1))
        if t < 1e-8:
            return "過渡の最初の点で中断"
        return f"実行の最後の時刻（{t * 1e6:.2f} µs）で中断" if abs(t - tstop) <= 2e-6 * tstop else f"途中の {t * 1e6:.1f} µs（全体は {tstop * 1e6:.1f} µs）で中断"
    if bad:
        print(f"\n最後まで進まなかった実行 {len(bad)} 本（どれも ngspice の「Timestep too small」）：" + "、".join(
            f"{r['case']}・バイアス {r['bias']}・木 {r['tree']}" + (f"・接地のビア {r['avss_r']:g} Ω" if r.get("avss_r") else "") + (f"・最大の刻み {r['tmax']}" if r.get("tmax") else "")
            + (f"・ランプ {r['ramp'][0] * 1e3:g}〜{r['ramp'][1] * 1e3:g} mV" if r.get("ramp") else "")
            + f"（{'sparse' if r.get('solver') == 'sparse' else 'KLU'}、{stop_of(r)}、{r['seconds']} 秒）" for r in bad))
        assert all("Timestep too small" in str(r["error"]) for r in bad), [r["error"] for r in bad]


def qdelay():
    """The TH delays with the comparators that decide late in the full ramp read again on the upper part of the ramp.
    ngspice prints a measured time with 6 digits: 0.1 ns below 100 us, 1 ns from 100 us on. In the full ramp (146.6 us)
    U22 to U30 decide after 100 us; in the upper part alone (39 us) every time is below 100 us."""
    allr = [r for r in load("supply_r_qtree", "supply_r_qtree.json")]
    up = [r for r in allr if r["ramp"] == UPPER]
    if not up:
        print("\n(ランプの上の部分の実行がない)")
        return
    ident = lambda r: (r["case"], r["temp"], r["bias"], r["tree"], r["cap"], r.get("avss_r") or 0)  # noqa: E731
    num = lambda r: (r.get("tmax"), r.get("solver"))                                                 # noqa: E731
    arr = lambda r, k: np.array([np.nan if x is None else x for x in r[k]], float)                   # noqa: E731
    full = {}
    for r in allr:
        if r["ramp"] is None:
            full.setdefault(ident(r), []).append(r)
    def base_of(r, pool):
        c = [x for x in pool if x["case"] == r["case"] and x["temp"] == r["temp"] and x["bias"] == "bench" and x["tree"] == "none" and x["cap"] == "local" and not x.get("avss_r")]
        c = [x for x in c if num(x) == num(r)] or [x for x in c if num(x) == (None, None)] or c      # the same step and solver where there is one
        return None if not c or c[0] is r else c[0]
    BN = {"bench": "台の理想の電源", "none": "ブロック（網なし）", "nominal": "ブロック（標準の網）", "high": "ブロック（高い側の網）"}
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    print(f"\n判定の遅れの読み直し（ランプの上の部分 {UPPER[0] * 1e3:g}〜{UPPER[1] * 1e3:g} mV だけの実行 {len(up)} 本。U22〜U30 の遅れを 0.1 ns 刻みで読む。"
          "31 個の値は、U0〜U21 を全体のランプの実行から、U22〜U30 をこの実行から取ったもの）\n")
    print("| コーナー、温度 | バイアス | DVDD の木 | 容量 | 接地のビア（Ω） | 解法、最大の刻み | U22〜U30 のしきい値の、全体のランプの実行との差の最大（mV。1 刻みは 0.2 mV） | U22〜U30 の遅れ（ns）：中央、最大 | 同じ 9 個の、全体のランプでの読み（1 ns 刻み）：最大 | "
          "31 個の遅れ（ns）：中央、最大 | 取り込み（61.0 ns）に対する最大の割合 | 基準との差（31 個、同じストローブ。ns）：中央、範囲 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    worst = []
    for r in sorted(up, key=lambda r: (CORNERS.index(r["case"]), r["temp"], ["bench", "none", "nominal", "high"].index(r["bias"]), order[r["tree"]], r["cap"], r.get("avss_r") or 0)):
        f = [x for x in full.get(ident(r), []) if num(x) == num(r)] or full.get(ident(r), [])
        assert len(f) == 1, (r["job"], [x["job"] for x in f])
        f = f[0]
        thr, thf = arr(r, "thr_v"), arr(f, "thr_v")
        late = np.isfinite(thr)
        assert list(np.nonzero(late)[0]) == list(range(22, 31)), (r["job"], np.nonzero(late)[0])
        dthr = float(np.max(np.abs(thr[late] - thf[late]))) * 1e3
        assert dthr < 0.2 + 1e-6, (r["job"], dthr)          # the two ramps' grids differ by a fraction of a step: the same threshold within one step
        du, df = arr(r, "delay_s") * 1e9, arr(f, "delay_s") * 1e9
        d31 = np.where(late, du, df)
        assert np.all(np.isfinite(d31)), r["job"]
        cap = f["capture_s"] * 1e9
        # the difference against the baseline at the same strobe: U0 to U21 from the full runs, U22 to U30 from the upper runs
        bu, bf = base_of(r, up), base_of(f, [x for v in full.values() for x in v])
        if bu is not None and bf is not None:
            eu = np.array(r["strobe_index"], float) == np.array(bu["strobe_index"], float)
            ef = np.array(f["strobe_index"], float) == np.array(bf["strobe_index"], float)
            dd = np.concatenate([(du - arr(bu, "delay_s") * 1e9)[late & eu], (df - arr(bf, "delay_s") * 1e9)[~late & ef]])
            diff = f"{np.median(dd):+.2f}、{dd.min():+.2f}〜{dd.max():+.2f}（{len(dd)} 個）"
        else:
            diff = "基準"
        num_s = ("sparse" if r.get("solver") == "sparse" else "KLU") + "、" + (r.get("tmax") or "2n").replace("n", " ns") + ("、終了の時刻 +1 ns" if r.get("pad_end") else "")
        gv = format(r["avss_r"], "g") if r.get("avss_r") else "—"
        print(f"| {r['case']}、{r['temp']:g} °C | {BN[r['bias']]} | {NAME.get(r['tree'], r['tree'])} | {'—' if r['tree'] == 'none' else '群' if r['cap'] == 'local' else 'ピン'} | {gv} | {num_s} | {dthr:.2f} | "
              f"{np.median(du[late]):.2f}、{du[late].max():.2f} | {df[late].max():.2f} | {np.median(d31):.2f}、{d31.max():.2f} | {d31.max() / cap * 100:.1f} % | {diff} |")
        worst.append((d31.max(), d31.max() / cap, r["case"], r["temp"], r["bias"], r["tree"], float(np.max(np.abs(du[late] - df[late]))), r["tree"] != "none" or r["bias"] != "bench" or bool(r.get("avss_r"))))
    w = max(worst)
    wn = max(x for x in worst if x[7])
    print(f"\nまとめ：31 個の遅れの最大は {w[0]:.2f} ns（{w[2]}、{w[3]:g} °C、バイアス {BN[w[4]]}、木 {NAME.get(w[5], w[5])}。取り込みの {w[1] * 100:.1f} %）、"
          f"網か抵抗を入れた実行では {wn[0]:.2f} ns（{wn[2]}、{wn[3]:g} °C、バイアス {BN[wn[4]]}、木 {NAME.get(wn[5], wn[5])}。{wn[1] * 100:.1f} %）。"
          f"U22〜U30 の、上の部分の実行の読みと全体のランプの読み（1 ns 刻み）の差は、最大 {max(x[6] for x in worst):.2f} ns")


def qlater():
    """The first strobe of a run against the later ones (supply_r_qtree.py later). A job's lowest DVDD and its current peak
    are minima over the whole run; the run starts from the DC operating point and its first strobe draws the most."""
    d = os.path.join(RUNS, "supply_r_qtree", "later")
    rows, r8 = [], []
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        f, j = os.path.join(d, n, "res.json"), os.path.join(RUNS, "supply_r_qtree", n, "res.json")
        if os.path.exists(f) and os.path.exists(j):
            r, job = json.load(open(f)), json.load(open(j))
            if r["ok"] and job["ok"]:          # a job that stopped at its last time point has a twin with the later stop time
                rows.append((r, job))
        elif os.path.exists(f):
            r = json.load(open(f))
            m = re.fullmatch(r"quant_typical_bench_rq(\d+)", n)
            if r["ok"] and r.get("root") and m:          # round 8's runs: one resistor in series with the quantizer's whole DVDD
                r8.append((int(m.group(1)), r))
    if not rows:
        print("\n(最初のストローブと後のストローブを分けた実行がない)")
        return
    BN = {"bench": "台の理想の電源", "none": "ブロック（網なし）", "nominal": "ブロック（標準の網）", "high": "ブロック（高い側の網）"}
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    key = lambda x: (0 if x[1]["ramp"] else 1, CORNERS.index(x[1]["case"]), x[1]["temp"], ["bench", "none", "nominal", "high"].index(x[1]["bias"]), order[x[1]["tree"]], x[1]["cap"], x[1].get("avss_r") or 0)  # noqa: E731
    n = rows[0][0]["strobes"]
    assert all(r["strobes"] == n for r, _ in rows)
    print(f"\n最初のストローブと、2 回目以降のストローブ（各実行の網表と台をそのまま使い、始めの {n} 回のストローブだけを流して、窓ごとに読む。{len(rows)} 本。"
          "「実行の全体」は、4.10.6 節の表の実行が読んだ値）\n")
    print("| コーナー、温度 | バイアス | DVDD の木 | 容量 | 接地のビア（Ω） | ランプ | ピンの電流のピーク（mA）：最初、2 回目以降 | U16 のラッチの群の DVDD の最低（V）：最初、2 回目以降 | "
          "U15 のラッチの群（V）：最初、2 回目以降 | ストローブの駆動の所（V）：最初、2 回目以降 | 2 回目以降の U16 の、ストローブごとの最低の幅（V） | 2 回目以降で判定が変わるストローブ | "
          "実行の全体の値と、最初のストローブの値の差：ピーク（mA）、U16（mV） |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    ratios, dips = [], []
    for r, j in sorted(rows, key=key):
        gv = format(j["avss_r"], "g") if j.get("avss_r") else "—"
        ramp = f"{j['ramp'][0] * 1e3:g}〜{j['ramp'][1] * 1e3:g} mV" if j["ramp"] else "全体（−60 mV から）"
        vf, vl = r["vfirst"], r["vlater"]
        cell = lambda k: f"{vf[k]:.3f}、{vl[k]:.3f}" if k in vf else "—"                                                    # noqa: E731
        fr = r.get("u16_latch_frames_v")
        dj = f"{(j['idvdd_pk_a'] - r['ipk_first_a']) * 1e3:+.2f}" + ("" if "u16_latch" not in vf else f"、{(j['vmin']['u16_latch'] - vf['u16_latch']) * 1e3:+.1f}")
        print(f"| {j['case']}、{j['temp']:g} °C | {BN[j['bias']]} | {NAME.get(j['tree'], j['tree'])} | {'—' if j['tree'] == 'none' else '群' if j['cap'] == 'local' else 'ピン'} | {gv} | {ramp} | "
              f"{r['ipk_first_a'] * 1e3:.2f}、{r['ipk_later_a'] * 1e3:.2f} | {cell('u16_latch')} | {cell('u15_latch')} | {cell('strobe')} | "
              f"{'—' if not fr else f'{fr[0]:.3f}〜{fr[1]:.3f}'} | {r['changes_later']} 回 | {dj} |")
        ratios.append(r["ipk_first_a"] / r["ipk_later_a"])
        if "u16_latch" in vf:
            dips.append(((3.3 - vf["u16_latch"]) / (3.3 - vl["u16_latch"]), vl["u16_latch"], j["case"], j["temp"], j["bias"], j["tree"]))
    lo = min(dips, key=lambda x: x[1])
    if r8:
        print("\n4.9.9 節の台（量子化器の DVDD の全体に抵抗 1 本、typical。同じ読み方）：" + "、".join(
            f"{ohm} Ω で、最初のストローブ {r['vfirst']['dq']:.3f} V・ピーク {r['ipk_first_a'] * 1e3:.2f} mA、2 回目以降 {r['vlater']['dq']:.3f} V・{r['ipk_later_a'] * 1e3:.2f} mA" for ohm, r in sorted(r8)))
    print(f"\nまとめ：最初のストローブの電流のピークは、2 回目以降の {min(ratios):.2f}〜{max(ratios):.2f} 倍。U16 のラッチの群での降下（3.3 V からの下がり）は、最初のストローブで 2 回目以降の "
          f"{min(x[0] for x in dips):.2f}〜{max(x[0] for x in dips):.2f} 倍。2 回目以降の最低は {lo[1]:.3f} V（{lo[2]}、{lo[3]:g} °C、バイアス {BN[lo[4]]}、木 {NAME.get(lo[5], lo[5])}）")


# ---------------------------------------------------------------------------------- supply pads (B2)
def pads():
    """supply_share.py's result for supply_r_bias.py padbench's cases (the blocks' currents straight from the benches)"""
    p = os.path.join(PEX, "..", "layout", "runs", "audit_fgs_20261209", "supply_share_bench.json")
    if not os.path.exists(p):
        print("\n(supply_share_bench.json がない)")
        return
    res = json.load(open(p))
    lim = res["pad_limit_ma"]
    cs = list(res["cases"].values())
    big = lambda o: max(o["AVDD"]["max_pad_ma"], o["AVSS"]["max_pad_ma"])  # noqa: E731
    cell = lambda o: "—" if o is None else f"{o['AVDD']['total_ma']:.2f}、{big(o):.2f}（{big(o) / lim * 100:.0f} %）"  # noqa: E731

    def one(**kw):
        q = [o for o in cs if all(o["tags"].get(k) == v for k, v in kw.items())]
        assert len(q) <= 1, kw
        return q[0] if q else None
    nets = [n for n in ("no networks", "nominal", "high", "hot") if any(o["tags"].get("network") == n and o["tags"].get("source") == "bench" for o in cs)]
    jn = {"no networks": "網なし", "nominal": "標準", "high": "高い側", "hot": "高い側 × 1.2（85 °C のみ）"}
    print(f"\n文書のトリムでのブロックの電流と、最大のパッドの電流（上限 {lim:.2f} mA は、接合温度 125 °C の列の値）。チップの台（基板の AVDD 3.40 V、AFE_IBIAS 3）と OTA1 の台から。"
          "AVDD と AVSS の大きいほうを記す。\n")
    print("| 温度 | コーナー（BLN／BLP の単位） | 網なしのブロックの電流（mA）：AFE、ADC（うち OTA1）、バイアス | "
          + " | ".join(f"{jn[n]}：合計（mA）、最大のパッド（mA、上限に対する割合）" for n in nets) + " |")
    print("|---|---|---|" + "---|" * len(nets))
    over = []
    for t in (-40.0, 0.0, 27.0, 85.0):
        for c in CORNERS:
            o = one(source="bench", corner=c, temp=t, network="no networks")
            if o is None:
                continue
            b = o["AVDD"]["block_ma"]
            ota = float(o["note"].split("(OTA1 ")[1].split(")")[0])
            print(f"| {t:g} °C | {c}（{o['tags']['trims'][0]}／{o['tags']['trims'][1]}） | {b['AFE']:.2f}、{b['ADC']:.2f}（{ota:.2f}）、{b['BIAS']:.2f} | "
                  + " | ".join(cell(one(source="bench", corner=c, temp=t, network=n)) for n in nets) + " |")
            over += [(t, c, n) for n in nets if (x := one(source="bench", corner=c, temp=t, network=n)) is not None and big(x) > lim]
    print(f"\n125 °C の列の値（{lim:.2f} mA）を超える場合：{len(over)} 個（" + "、".join(f"{c} {t:g} °C {jn[n].split('（')[0]}" for t, c, n in over) + "）。")
    print("\nリセットの状態（AFE_IBIAS 3、BLN 4 単位、BLP 2 単位。どのコーナーでも同じ設定）での値。起動の台（電源の立ち上がりからの過渡の終わりの値）から。"
          "ADC は、台が置く 4.7 mA の代わりに、上と同じ求め方の値を使う。\n")
    print("| 温度 | コーナー、レギュレータの電圧 | ブロックの電流（mA）：AFE、ADC、バイアス | 合計（mA） | 最大のパッド（mA、上限に対する割合） |")
    print("|---|---|---|---|---|")
    for o in sorted((o for o in cs if o["tags"].get("source") == "power-on"), key=lambda o: (o["tags"]["temp"], CORNERS.index(o["tags"]["corner"]), o["tags"]["vdd"])):
        t, b = o["tags"], o["AVDD"]["block_ma"]
        if t["temp"] == 27.0 and t["vdd"] != (3.465 if t["corner"] == "ff" else 3.3):
            continue                                                   # 27 C: one row per corner (the regulator voltage moves the total by 0.5 % or less)
        print(f"| {t['temp']:g} °C | {t['corner']}、{t['vdd']:.3f} V | {b['AFE']:.2f}、{b['ADC']:.2f}、{b['BIAS']:.2f} | {o['AVDD']['total_ma']:.2f} | {big(o):.2f}（{big(o) / lim * 100:.0f} %） |")
    # the pads one by one for the three cases the text quotes
    print("\nパッドごとの電流（mA）。\n")
    print("| 場合 | AVDD analog[0]／[12]／[7] | AVSS analog[13]／[1]／[6] |")
    print("|---|---|---|")
    for lab, kw in (("typical、27 °C、網なし", dict(source="bench", corner="typical", temp=27.0, network="no networks")),
                    ("ff、27 °C、網なし（BLN 8 単位）", dict(source="bench", corner="ff", temp=27.0, network="no networks")),
                    ("typical、85 °C、網なし", dict(source="bench", corner="typical", temp=85.0, network="no networks")),
                    ("ff、85 °C、網なし（BLN 8 単位）", dict(source="bench", corner="ff", temp=85.0, network="no networks"))):
        o = one(**kw)
        if o is not None:
            print(f"| {lab} | " + "／".join(f"{o['AVDD']['pad_ma'][g]:.2f}" for g in ("analog[0]", "analog[12]", "analog[7]")) + " | "
                  + "／".join(f"{o['AVSS']['pad_ma'][g]:.2f}" for g in ("analog[13]", "analog[1]", "analog[6]")) + " |")
    # what the earlier sections' "ff, 85 C" column becomes: the record's total against the benches' totals
    rec = 33.0
    f27, f85, t85 = (one(source="bench", corner=c, temp=t, network="no networks")["AVDD"]["total_ma"] for c, t in (("ff", 27.0), ("ff", 85.0), ("typical", 85.0)))
    print(f"\n記録の合計 {rec:.1f} mA に対する台の合計の比：typical の 85 °C {t85 / rec:.3f}、ff の 27 °C {f27 / rec:.3f}、ff の 85 °C {f85 / rec:.3f}。"
          f"typical の 27 °C（記録 27.18 mA）に対しては {t85 / 27.18:.3f}、{f27 / 27.18:.3f}、{f85 / 27.18:.3f}。")


# ---------------------------------------------------------------------------------- current limits by junction temperature
def em():
    """em_limits.py's result: the design manual's limits by junction temperature against the B2 and B6 currents"""
    p = os.path.join(PEX, "..", "layout", "runs", "audit_fgs_20261209", "em_limits.json")
    if not os.path.exists(p):
        print("\n(em_limits.json がない)")
        return
    res = json.load(open(p))
    dt = res["dt_k"]
    print("\n接合温度ごとの上限（一方向の電流）。85、110、125 °C は設計マニュアルの表の値、ほかはマニュアルの式（110 °C の値から）の値。\n")
    print("| 接合温度 | Metal1〜Metal4（mA/µm） | ビア 1 個（mA） | 幅 0.38 µm の配線（mA） | パッドのセルの帯 8 本（8 × 2.54 µm。mA） | 110 °C の値に対する倍率 | 出所 |")
    print("|---|---:|---:|---:|---:|---:|---|")
    for x in res["limits"]:
        src = "表" if x["tj"] in (85.0, 110.0, 125.0) else "式（表の範囲の外）" if x["tj"] < 85.0 else "式"
        print(f"| {x['tj']:g} °C | {x['metal_ma_um']:.2f} | {x['via_ma']:.2f} | {x['wire_038_ma']:.2f} | {x['pad_ma']:.1f} | {x['factor']:.2f} | {src} |")
    # B2
    jn = {"no networks": "網なし", "nominal": "標準", "high": "高い側", "hot": "高い側 × 1.2"}
    pads_ = [q for q in res["pads"] if q["source"] == "bench"]
    print(f"\n電源のパッドの電流（B2。4.10.8 節の場合、網なし、文書のトリム）と、接合温度での上限。接合温度が 85 °C より低い場合は、85 °C の列の値（42.5 mA）を使う（式で延ばさない）。"
          f"「+{dt:g} K」は、接合温度を周囲の温度より {dt:g} K 高く置いた場合である。\n")
    print(f"| 周囲の温度 | コーナー | 最大のパッドの電流（mA） | 125 °C の値（13.61 mA）に対して | 接合温度 = 周囲の温度での上限に対して | 接合温度 = 周囲 + {dt:g} K での上限に対して | 電流が上限と等しくなる接合温度 | 周囲の温度からの余裕 |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for t in (27.0, 85.0):
        for c in CORNERS:
            q = [x for x in pads_ if x["temp"] == t and x["corner"] == c and x["network"] == "no networks"]
            if not q:
                continue
            x = q[0]
            print(f"| {t:g} °C | {c} | {x['pad_ma']:.2f} | {x['vs_125'] * 100:.0f} % | {x['tj_ta']['ratio_cap'] * 100:.0f} %（上限 {x['tj_ta']['limit_cap_ma']:.1f} mA） | "
                  f"{x['tj_dt']['ratio_cap'] * 100:.0f} %（{x['tj_dt']['limit_cap_ma']:.1f} mA） | {x['t_limit_c']:.0f} °C | {x['t_limit_c'] - t:.0f} K |")
    allp = res["pads"]
    worst = max(allp, key=lambda x: x["tj_ta"]["ratio_cap"])
    worstd = max(allp, key=lambda x: x["tj_dt"]["ratio_cap"])
    low = min(allp, key=lambda x: x["t_limit_c"] - x["temp"])
    print(f"\n全 {len(allp)} 個の場合（電源の網を入れた場合とリセットの状態を含む）：接合温度 = 周囲の温度での最大は {worst['tj_ta']['ratio_cap'] * 100:.0f} %"
          f"（{worst['corner']}、{worst['temp']:g} °C、{jn.get(worst['network'], worst['network'])}）、周囲 + {dt:g} K での最大は {worstd['tj_dt']['ratio_cap'] * 100:.0f} %。"
          f"電流が上限と等しくなる接合温度の最小は {min(x['t_limit_c'] for x in allp):.0f} °C、周囲の温度からの余裕の最小は {low['t_limit_c'] - low['temp']:.0f} K"
          f"（{low['corner']}、{low['temp']:g} °C、{jn.get(low['network'], low['network'])}）。上限を超える場合は {sum(x['tj_dt']['ratio_cap'] > 1 for x in allp)} 個。")
    # B6
    pl = res["places"]
    names = []
    for x in pl:
        if x["place"] not in names:
            names.append(x["place"])
    JP = {"OTA1 AVDD / AVSS Via3": "OTA1 の AVDD と AVSS の Via3（1 個）", "OTA1 0.38 um Metal4 wire behind it": "OTA1 の Via3 の先の幅 0.38 µm の Metal4 の配線",
          "AFE AVDD booster trunk (0.38 um Metal3)": "AFE のブースターの AVDD の幹（幅 0.38 µm の Metal3）", "AFE AVSS booster trunk (0.38 um Metal3)": "AFE のブースターの AVSS の幹（幅 0.38 µm の Metal3）",
          "AFE PMOS booster row Via2": "AFE の PMOS のブースターの行の Via2（1 個）", "AFE NMOS booster row Via2": "AFE の NMOS のブースターの行の Via2（1 個）",
          "bias block AVDD Via3 (14 mirror strips)": "バイアスのブロックの AVDD の Via3（14 本の帯）", "bias block 0.38 um Metal4 wire behind it": "バイアスのブロックの AVDD の Via3 の先の幅 0.38 µm の Metal4 の配線",
          "bias block AVSS Via3 (NT, NA1 diodes)": "バイアスのブロックの AVSS の Via3（NT、NA1 のダイオード）", "bias block AVSS Via3 (ND, BLP, R0)": "バイアスのブロックの AVSS の Via3（ND、BLP、R0）",
          "quantizer load-ground Via3": "量子化器の負荷の抵抗の接地の Via3（設計値を量子化器のバイアスの電流の比で動かした値）"}

    SHORT = {"OTA1 AVDD / AVSS Via3": "OTA1 の Via3", "OTA1 0.38 um Metal4 wire behind it": "OTA1 の配線", "AFE AVDD booster trunk (0.38 um Metal3)": "AFE の AVDD の幹",
             "AFE AVSS booster trunk (0.38 um Metal3)": "AFE の AVSS の幹", "AFE PMOS booster row Via2": "PMOS のブースターの行の Via2", "AFE NMOS booster row Via2": "NMOS のブースターの行の Via2",
             "bias block AVDD Via3 (14 mirror strips)": "バイアスの AVDD の Via3", "bias block 0.38 um Metal4 wire behind it": "バイアスの AVDD の配線",
             "bias block AVSS Via3 (NT, NA1 diodes)": "バイアスの AVSS の Via3（NT、NA1）", "bias block AVSS Via3 (ND, BLP, R0)": "バイアスの AVSS の Via3（ND、BLP、R0）",
             "quantizer load-ground Via3": "量子化器の接地の Via3"}

    def get(name, t, net):
        q = [x for x in pl if x["place"] == name and x["temp"] == t and x["network"] == net]
        return q[0] if q else None
    r2 = lambda v, f="{:.2f}": f.format(v[0]) + "〜" + f.format(v[1])  # noqa: E731
    over = {}
    for t in (27.0, 85.0):
        tjd = t + dt
        print(f"\n1 個のビアと細い配線の箇所（B6）、周囲の温度 {t:g} °C。電流は 5 コーナー（OTA1 は AVDD 3 点）の範囲で、網なし／標準の抵抗の網の順。"
              f"倍率は上限に対する電流の比（1 を超えると上限を超える）。\n")
        print(f"| 箇所 | 電流（mA）：網なし／標準 | 125 °C の値に対して（これまでの節の基準）：網なし／標準 | 85 °C の列に対して：網なし／標準 | "
              f"接合温度 {t:g} °C での上限に対して（{'式' if t < 85 else '表'}）：網なし／標準 | 接合温度 {tjd:g} °C での上限に対して（式）：網なし／標準 | "
              f"最大の電流が上限と等しくなる接合温度：網なし／標準 |")
        print("|---|---|---|---|---|---|---|")
        for n in names:
            a, b = get(n, t, "none"), get(n, t, "nominal")
            if a is None:
                continue
            two = lambda f: f(a) + ("／" + f(b) if b is not None else "")  # noqa: E731
            w = 0.38 if a["kind"] == "metal" else 1.0
            l85 = (2.09 * w) if a["kind"] == "metal" else 0.58
            print(f"| {JP[n]} | " + two(lambda x: f"{x['i_min_ma']:.2f}〜{x['i_max_ma']:.2f}") + " | " + two(lambda x: r2(x["vs_125"], "{:.1f}")) + " | "
                  + two(lambda x: f"{x['i_min_ma'] / l85:.2f}〜{x['i_max_ma'] / l85:.2f}") + " | " + two(lambda x: r2(x["tj_ta"]["ratio"])) + " | " + two(lambda x: r2(x["tj_dt"]["ratio"])) + " | "
                  + two(lambda x: f"{x['t_limit_c'][0]:.0f} °C") + " |")
            for net, x in (("none", a), ("nominal", b)):
                if x is not None:
                    over.setdefault((t, net), []).append((SHORT.get(n, JP[n].split("（")[0]), x["tj_ta"]["ratio"][1], x["tj_dt"]["ratio"][1]))
    print()
    for (t, net), v in over.items():
        o1 = [n for n, a, b in v if a > 1]
        o2 = [n for n, a, b in v if b > 1 and a <= 1]
        print(f"- 周囲の温度 {t:g} °C、{'網なし' if net == 'none' else '標準の網'}：接合温度 = 周囲の温度で上限を超える箇所は {len(o1)} か所"
              + (f"（{'、'.join(o1)}）" if o1 else "") + f"、周囲 + {dt:g} K で加わる箇所は {len(o2)} か所" + (f"（{'、'.join(o2)}）" if o2 else "") + "。")
    # the cold points and the high networks: one line
    for t in (-40.0, 0.0):
        q = [x for x in pl if x["temp"] == t and x["network"] == "none"]
        if q:
            m = max(q, key=lambda x: x["vs_cap"][1])
            print(f"- 周囲の温度 {t:g} °C（網なし）：85 °C の列の値に対する最大は {m['vs_cap'][1]:.1f} 倍（{SHORT[m['place']]}）、式の値に対する最大は "
                  f"{max(x['tj_ta']['ratio'][1] for x in q):.3f} 倍。")
    # the values the earlier sections quote, against the limit at each junction temperature
    sys.path.insert(0, os.path.join(PEX, "..", "chip", "audit_fgs"))
    import em_limits as EM
    quoted = (("OTA1 の Via3（設計値、typical、27 °C）", "via", 1.0, 3.33), ("OTA1 の Via3 の先の幅 0.38 µm の配線（同）", "metal", 0.38, 3.33),
              ("AFE のブースターの AVDD の幹（設計値）", "metal", 0.38, 2.31), ("AFE のブースターの AVSS の幹（設計値）", "metal", 0.38, 2.38),
              ("AFE のブースターの幹（ブーストの設定が最大）", "metal", 0.38, 6.75), ("バイアスのブロックの AVDD の Via3（typical）", "via", 1.0, 0.784),
              ("バイアスのブロックの AVSS の Via3（NT、NA1。typical）", "via", 1.0, 0.471), ("量子化器の負荷の抵抗の接地の Via3（設計値）", "via", 1.0, 0.305),
              ("電源のパッド（typical、27 °C）", "metal", EM.PAD_BARS * EM.PAD_BAR_UM, 10.64), ("電源のパッド（ff、27 °C、文書のトリム）", "metal", EM.PAD_BARS * EM.PAD_BAR_UM, 14.01),
              ("電源のパッド（typical、85 °C）", "metal", EM.PAD_BARS * EM.PAD_BAR_UM, 13.20), ("電源のパッド（ff、85 °C、文書のトリム）", "metal", EM.PAD_BARS * EM.PAD_BAR_UM, 17.46))
    tjs = (125.0, 110.0, 85.0, 60.0, 42.0, 27.0)
    print("\nこれまでの節が記した主な値の、接合温度ごとの上限に対する倍率（電流 ÷ 上限。1 を超えると上限を超える）。125 °C の列が、これまでの節の「LEF の値に対する倍率」である。"
          "60 °C 以下は式の値（表の範囲の外）。\n")
    print("| 箇所 | 電流（mA） | " + " | ".join(f"{t:g} °C" + ("（これまでの基準）" if t == 125.0 else "") for t in tjs) + " | 電流が上限と等しくなる接合温度 |")
    print("|---|---:|" + "---:|" * (len(tjs) + 1))
    for name, kind, w, i in quoted:
        print(f"| {name} | {i:.3f} | " + " | ".join(f"{i / (w * EM.limit(kind, t)):.2f}" if i / (w * EM.limit(kind, t)) < 9.95 else f"{i / (w * EM.limit(kind, t)):.1f}" for t in tjs)
              + f" | {EM.t_limit(i, kind, w):.0f} °C |")
    m = res["manual"]
    print(f"\n自己試験の値：式が表の 85 °C と 125 °C の列を再現する差の最大 {m['formula_vs_table_max'] * 100:.1f} %。tech LEF の値は 125 °C の列と"
          + ("一致。" if res["lef"]["equals_125c_column"] else "一致しない。"))


for w in WANT:
    {"start": start, "startdc": startdc, "sb": sb, "sbtr": sbtr, "sbprobe": sbprobe, "sbmc": sbmc, "temp": temp, "chop": chop, "qtree": qtree, "qdelay": qdelay, "qlater": qlater, "pads": pads, "em": em}[w]()
