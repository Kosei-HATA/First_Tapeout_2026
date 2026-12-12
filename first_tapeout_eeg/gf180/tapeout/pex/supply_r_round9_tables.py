#!/usr/bin/env python3
"""FGS audit, section 4.10 (B6, round 9): the report's tables (markdown) straight from the result files, so no number is
copied by hand.

usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_round9_tables.py gf180/tapeout/pex [section ...]
       sections: start startdc temp chop qtree pads (default: all)
"""
import json
import os
import sys

import numpy as np

PEX = sys.argv[1]
WANT = sys.argv[2:] or ["start", "startdc", "sb", "temp", "chop", "qtree", "pads", "em"]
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
          f"3.0 V での比は {rat['igp_3v0_ratio']}、2.7 V での比は {rat['igp_2v7_ratio']}、3.6 V での比は {rat['igp_3v6_ratio']}")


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
    tr = load("supply_r_start_sb", "supply_r_start.json")
    if tr:
        assert all(r["done"] for r in tr), [r["run"] for r in tr if not r["done"]]
        print(f"\nチップの段の起動の台（電源の立ち上がりからの過渡、−40 °C、立ち上げ 1 ms）：{len(tr)} 本、全て最後まで進んだ\n")
        print("| コーナー | 電源（V） | 網 | 起動の枝が離れる時刻（ms） | 終わりの SB（mV） | 基準の電流（µA）と網なしに対する比 | VBN（mV）と比 | VBN が 1 % 以内になる時刻（ms） | チップの AVDD の電流（mA） |")
        print("|---|---|---|---:|---:|---|---|---:|---:|")
        order = {"none": 0, "nominal": 1, "cold": 2, "high": 3}
        for r in sorted(tr, key=lambda r: (r["vdd"], CORNERS.index(r["corner"]), order[r["variant"]])):
            vs = r.get("vs_none", {})
            print(f"| {r['corner']} | {r['vdd']:g}{'（範囲の外）' if r['vdd'] > 3.47 else ''} | {NAME.get(r['variant'], '−40 °C の抵抗（高い側 × 0.78）')} | {r['t_sb_off_ms']:.3f} | {r['sb_end_mv']:.0f} | "
                  f"{r['i_gp_ua']:.2f}" + (f"、{vs['i_gp_ua']:.3f} 倍" if vs else "") + f" | {r['vbn_afe_mv']:.1f}" + (f"、{vs['vbn_afe_mv']:.4f} 倍" if vs else "")
                  + f" | {r['t_vbn_1pct_ms']:.3f} | {r['iavdd_ma']:.2f} |")
        q = [r for r in tr if r["vdd"] < 3.47]
        print(f"\nまとめ（3.465 V の {len(q)} 本）：終わりの SB の最大は "
              + "、".join(f"{NAME.get(b, '−40 °C の抵抗')} {max(r['sb_end_mv'] for r in q if r['variant'] == b):.0f} mV" for b in ("none", "nominal", "cold", "high") if any(r["variant"] == b for r in q))
              + f"。基準の電流が流れなかった本数 {sum(1 for r in tr if r['i_gp_ua'] < 5)}")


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
    print("| コーナー、温度 | バイアス | DVDD の木 | 容量 | 接地のビア（Ω）と接地の持ち上がり | 解法、最大の刻み | DVDD の電流：平均（µA）、ピーク（mA） | 群での DVDD の最低（V）：最も遠いラッチ、最も近いラッチ、ストローブの駆動 | 次のストローブの前（V） | "
          "ずれたしきい値（31 個のうち）、最大（mV） | 泡 | TH の遅れ（ns）：中央、最大 | 基準との差（ns）：中央、範囲 | 取り込み（61.0 ns）に対する最大の割合 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    BN = {"bench": "台の理想の電源", "none": "ブロック（網なし）", "nominal": "ブロック（標準の網）", "high": "ブロック（高い側の網）"}
    order = {"none": 0, "zero": 1, "nominal": 2, "high": 3, "hot": 4}
    for r in sorted(rows, key=lambda r: (r["ramp"] is not None, CORNERS.index(r["case"]), r["temp"], ["bench", "none", "nominal", "high"].index(r["bias"]), order[r["tree"]], r["cap"], r.get("avss_r", 0),
                                         r.get("solver") or "", r.get("tmax") or "")):
        dl = np.array([np.nan if x is None else x for x in r["delay_s"]], float) * 1e9
        ag = r.get("against")
        vm = r.get("vmin") or {}
        far = min((vm[k] for k in ("u0_latch", "u16_latch") if k in vm), default=None)
        near = min((vm[k] for k in ("u15_latch", "u30_latch") if k in vm), default=None)
        gnd = "—" if not r.get("avss_r") else f"{r['avss_r']:g}" + ("" if r.get("vgnd_max") is None else f"（平均 {r['vgnd_avg'] * 1e3:.2f} mV、最大 {r['vgnd_max'] * 1e3:.2f} mV）")
        num = ("sparse" if r.get("solver") == "sparse" else "KLU") + "、" + (r.get("tmax") or "2n").replace("n", " ns")
        print(f"| {r['case']}、{r['temp']:g} °C{'（ランプの一部）' if r['ramp'] else ''} | {BN[r['bias']]} | {NAME.get(r['tree'], r['tree']) if r['tree'] != 'zero' else '1 万分の 1'} | {'群' if r['cap'] == 'local' else 'ピン'} | {gnd} | {num} | "
              f"{r['idvdd_a'] * 1e6:.1f}、{r['idvdd_pk_a'] * 1e3:.2f} | " + ("—" if far is None else f"{far:.3f}、{near:.3f}、{vm['strobe']:.3f}") + f" | {'—' if r.get('vpre_u0') is None else format(r['vpre_u0'], '.4f')} | "
              + ("基準" if not ag else f"{ag['differing']}、{ag['max_mv']:.2f}") + f" | {r['bubble_strobes']} | {np.nanmedian(dl):.3f}、{np.nanmax(dl):.3f} | "
              + ("—" if not ag or not ag.get("delay_diff_ns") else f"{ag['delay_diff_ns']['median']:+.3f}、{ag['delay_diff_ns']['min']:+.3f}〜{ag['delay_diff_ns']['max']:+.3f}（{ag['same_strobe']} 個）")
              + f" | {r['delay_max_over_capture'] * 100:.1f} % |")
    allr = json.load(open(os.path.join(RUNS, "supply_r_qtree", "supply_r_qtree.json")))
    bad = [r for r in allr if not r["ok"]]
    if bad:
        print(f"\n最後まで進まなかった実行 {len(bad)} 本：" + "、".join(f"{r['case']}・バイアス {r['bias']}・木 {r['tree']}" + (f"・最大の刻み {r['tmax']}" if r.get("tmax") else "") + f"（{r['error']}、{r['seconds']} 秒）" for r in bad))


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
    {"start": start, "startdc": startdc, "sb": sb, "temp": temp, "chop": chop, "qtree": qtree, "pads": pads, "em": em}[w]()
