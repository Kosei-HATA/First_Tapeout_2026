#!/usr/bin/env python3
"""FGS audit, section 4.9 (B6, bias block networks): the report's tables (markdown) straight from the result files, so no number is copied by hand.

usage: gf180/tools/venv310/bin/python gf180/tapeout/pex/supply_r_bias_tables.py gf180/tapeout/pex [section ...]     sections: mirror ota1 ota1mc afe afemc max mixed (default: all)
"""
import json
import os
import sys

import numpy as np

PEX = sys.argv[1]
WANT = sys.argv[2:] or ["mirror", "ota1", "ota1mc", "afe", "afemc", "max", "mixed"]
B = os.path.join(PEX, "runs", "supply_r_bias")
ROWS = [r for r in json.load(open(os.path.join(B, "supply_r_bias.json"))) if r["ok"]]
SUM = json.load(open(os.path.join(B, "supply_r_bias_summary.json")))
VIA, WIRE = 0.18, 0.255          # tech LEF DC values (mA): one via, a 0.38 um wire


def sel(**kw):
    out = []
    for r in ROWS:
        if all((r.get(k) in v) if isinstance(v, (tuple, list, set)) else (r.get(k) == v) for k, v in kw.items()):
            out.append(r)
    return out


def one(**kw):
    q = sel(**kw)
    assert len(q) == 1, (kw, len(q))
    return q[0]


def rng(v, f="{:.2f}", unit=""):
    v = list(v)
    return f"{f.format(min(v))}〜{f.format(max(v))}{unit}"


def is_ota(r):
    return r["job"].startswith("ota1_")


def is_afe(r):
    return r["job"].startswith("afe_")


def mirror():
    print("### mirror (typical, 27 C, 3.3 V, OTA1 bench, chip state)")
    names = ("gp", "nt", "tc", "bln", "nd", "na1", "na2", "iq")
    w = SUM["dd"]["mirror_typical_chip"]["without"]
    print("| 量 | 網なし | " + " | ".join(f"{side} {m}" for side in ("dd", "ss", "ds") for m in ("nominal", "high_gbulk")) + " |")
    for n in names:
        cells = []
        for side in ("dd", "ss", "ds"):
            for m in ("nominal", "high_gbulk"):
                d = SUM[side].get("mirror_typical_chip", {}).get(m)
                cells.append(f"{d['ratio'][n]:.3f}" if d else "-")
        print(f"| {n} | {w['current_ua'][n]:.2f} µA | " + " | ".join(cells) + " |")
    for key, lab, f in (("ota1_iss_ratio", "OTA1 Iss ratio", "{:.3f}"), ("via_a_ma", "via A mA", "{:.3f}"), ("via_b_ma", "via B mA", "{:.4f}"), ("blp_sink_ua", "BLP sink uA", "{:.2f}")):
        cells = []
        for side in ("dd", "ss", "ds"):
            for m in ("nominal", "high_gbulk"):
                d = SUM[side].get("mirror_typical_chip", {}).get(m)
                cells.append(f.format(d[key]) if d and key in d else "-")
        print(f"| {lab} | {f.format(w[key]) if key in w else '1'} | " + " | ".join(cells) + " |")
    for side in ("dd", "ss", "ds"):
        for m in ("nominal", "nominal_gbulk", "high", "high_gbulk"):
            d = SUM[side].get("mirror_typical_chip", {}).get(m)
            if d:
                print(side, m, "below VDD mV:", {k: round(v, 2) for k, v in d["source_below_vdd_mv"].items()})
                print(side, m, "above VSS mV:", {k: round(v, 2) for k, v in d["source_above_vss_mv"].items()})
                if "avss_first_order_mv_hand_ngspice" in d:
                    print(side, m, "hand vs ngspice:", {k: [round(x, 3) for x in v] for k, v in d["avss_first_order_mv_hand_ngspice"].items()})
    for m in ("zero", "zero_gbulk"):
        for side in ("dd", "ds"):
            d = SUM[side].get("mirror_typical_chip", {}).get(m)
            if d:
                print(side, m, "ratio range", rng(d["ratio"].values(), "{:.6f}"), "iss ratio", d.get("ota1_iss_ratio"))


OV = (("cnone", "none"), ("cds_nominal", "none"), ("cds_nominal", "nominal"), ("cds_nominal_gbulk", "nominal"), ("cds_high", "high"), ("cds_high_gbulk", "high"), ("cds_high_gbulk", "none"))
OVH = ("網なし", "バイアスの網のみ（標準）", "バイアス + OTA1（標準、配線に従う）", "同（標準、パッドの側）", "同（高い側、配線に従う）", "同（高い側、パッドの側）", "バイアスの網のみ（高い側、パッドの側）")


def ota1():
    print("### OTA1 typical 27 C 3.3 V phase A")
    cols = []
    for v, r in OV:
        q = [x for x in sel(variant=v, r=r, case="typical", phase="A", temp=27.0, avdd=3.3) if is_ota(x)]
        assert len(q) == 1, (v, r, len(q))
        cols.append(q[0])
    b = cols[0]
    print("| 量 | " + " | ".join(OVH) + " |")
    print("|---|" + "---|" * len(OVH))
    rowsdef = (("OTA1 の電源の電流（1 個の Via3 を通る電流）", lambda x: f"{x['idd'] * 1e3:.3f} mA" + ("" if x is b else f"（{x['idd'] / b['idd']:.3f} 倍）")),
               ("入力対の gm", lambda x: f"{x['gmp'] * 1e3:.2f} mS"),
               ("段の負荷を付けた DC の利得", lambda x: f"{x['A_dc_db']:.2f} dB"),
               ("積分器のループの単位利得の周波数", lambda x: f"{x['T_ugf_hz'] / 1e6:.1f} MHz"),
               ("位相余裕", lambda x: f"{x['PM_deg']:.1f}°"),
               ("利得余裕", lambda x: f"{x['GM_db']:.1f} dB"),
               ("テールのソースの電位（パッドの側の AVSS から）", lambda x: f"{x['vs_tail'] * 1e3:+.1f} mV" if x["r"] != "none" else "0"),
               ("負荷のソースの電位（パッドの側の AVDD から）", lambda x: f"{(x['vs_load'] - x['avdd']) * 1e3:+.1f} mV" if x["r"] != "none" else "0"),
               ("テールのゲートのバイアス VBN1", lambda x: f"{x['vbn1_v'] * 1e3:.1f} mV"),
               ("Via3 の電流 ÷ tech LEF の DC の値（0.18 mA）", lambda x: f"{x['idd'] * 1e3 / VIA:.1f} 倍"),
               ("幅 0.38 µm の配線の電流 ÷ 同（0.255 mA）", lambda x: f"{x['idd'] * 1e3 / WIRE:.1f} 倍"))
    for lab, f in rowsdef:
        print(f"| {lab} | " + " | ".join(f(x) for x in cols) + " |")
    print()
    print("### OTA1 corners (60 points each)")
    print("| 量 | " + " | ".join(OVH) + " |")
    print("|---|" + "---|" * len(OVH))
    sets = []
    for v, r in OV:
        q = [x for x in sel(variant=v, r=r) if is_ota(x) and not x["case"].startswith("mc")]
        assert len(q) == 60, (v, r, len(q))
        sets.append({(x["case"], x["phase"], x["temp"], x["avdd"]): x for x in q})
    base = sets[0]
    ratio = lambda s, k: [s[i][k] / base[i][k] for i in s]  # noqa: E731
    defs = (("OTA1 の電源の電流（mA）", lambda s: rng((x["idd"] * 1e3 for x in s.values()))),
            ("同、網なしに対する比", lambda s: "1" if s is base else rng(ratio(s, "idd"), "{:.3f}")),
            ("入力対の gm の比", lambda s: "1" if s is base else rng(ratio(s, "gmp"), "{:.3f}")),
            ("DC の利得（dB）", lambda s: rng((x["A_dc_db"] for x in s.values()))),
            ("同、変化（dB）", lambda s: "0" if s is base else rng((s[i]["A_dc_db"] - base[i]["A_dc_db"] for i in s), "{:+.2f}")),
            ("単位利得の周波数（MHz）", lambda s: rng((x["T_ugf_hz"] / 1e6 for x in s.values()), "{:.1f}")),
            ("同、比", lambda s: "1" if s is base else rng(ratio(s, "T_ugf_hz"), "{:.3f}")),
            ("位相余裕（°）", lambda s: rng((x["PM_deg"] for x in s.values()), "{:.1f}")),
            ("利得余裕（dB）", lambda s: rng((x["GM_db"] for x in s.values()), "{:.1f}")),
            ("雑音の比", lambda s: "1" if s is base else rng(ratio(s, "nin4k"), "{:.4f}")),
            ("テールのドレインの電位の最小（V）", lambda s: f"{min(x['tail'] for x in s.values()):.3f}"),
            ("Via3 の電流 ÷ tech LEF の DC の値", lambda s: rng((x["idd"] * 1e3 / VIA for x in s.values()), "{:.1f}", " 倍")),
            ("オフセットの大きさの最大（V）", lambda s: f"{max(abs(x['vos_v']) for x in s.values()):.2e}"),
            ("位相 A と B の電流の差の最大（相対）", lambda s: f"{max(abs(s[(c, 'A', t, v)]['idd'] / s[(c, 'B', t, v)]['idd'] - 1) for (c, p, t, v) in s if p == 'A'):.1e}"))
    for lab, f in defs:
        print(f"| {lab} | " + " | ".join(f(s) for s in sets) + " |")
    # the bias currents on this bench per variant (r none rows)
    print()
    for v in ("cds_nominal", "cds_nominal_gbulk", "cds_high", "cds_high_gbulk"):
        s = {(x["case"], x["phase"], x["temp"], x["avdd"]): x for x in sel(variant=v, r="none") if is_ota(x) and not x["case"].startswith("mc")}
        out = {}
        for n in ("gp", "nt", "na1", "na2", "iq"):
            out[n] = rng((s[i]["ib_" + n] / base[i]["ib_" + n] for i in s), "{:.3f}")
        out["r0 gnd mV"] = rng((x["vsn_r0"] * 1e3 for x in s.values()))
        out["na1 gnd mV"] = rng((x["vsn_na1"] * 1e3 for x in s.values()))
        out["na1 below vdd mV"] = rng((x["vsb_na1"] * 1e3 for x in s.values()))
        out["gp below vdd mV"] = rng((x["vsb_gp"] * 1e3 for x in s.values()))
        out["via A mA"] = rng((sum(x["ib_" + n] for n in ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2")) * 1e3 for x in s.values()), "{:.3f}")
        out["vbn1 change mV"] = rng(((s[i]["vbn1_v"] - base[i]["vbn1_v"]) * 1e3 for i in s), "{:+.2f}")
        print(v, out)
    s0 = base
    print("without: via A mA", rng((sum(x["ib_" + n] for n in ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2")) * 1e3 for x in s0.values()), "{:.3f}"),
          "iq uA", rng((x["ib_iq"] * 1e6 for x in s0.values())))


def ms(v, f="{:.3f}"):
    v = np.array(list(v), float)
    return f"{f.format(v.mean())} ± {f.format(v.std(ddof=1))}（{f.format(v.min())}〜{f.format(v.max())}）"


def ota1mc():
    print("### OTA1 Monte Carlo (50 dies, 27 C, 3.3 V, phase A)")
    cols = []
    for v, r in (("cnone", "none"), ("cds_nominal", "none"), ("cds_nominal", "nominal"), ("cds_high_gbulk", "none"), ("cds_high_gbulk", "high")):
        q = {x["case"]: x for x in sel(variant=v, r=r, phase="A") if is_ota(x) and x["case"].startswith("mc")}
        print(v, r, len(q))
        cols.append(q)
    if any(len(c) != 50 for c in cols):
        print("  (incomplete)")
        return
    b = cols[0]
    print("| 量 | 網なし | バイアスの網のみ（標準） | バイアス + OTA1（標準） | バイアスの網のみ（高い側、パッドの側） | バイアス + OTA1（高い側、パッドの側） |")
    print("|---|---|---|---|---|---|")
    for lab, f, fmt in (("OTA1 の電源の電流（mA）", lambda x: x["idd"] * 1e3, "{:.3f}"), ("DC の利得（dB）", lambda x: x["A_dc_db"], "{:.2f}"),
                        ("単位利得の周波数（MHz）", lambda x: x["T_ugf_hz"] / 1e6, "{:.1f}"), ("位相余裕（°）", lambda x: x["PM_deg"], "{:.1f}"),
                        ("利得余裕（dB）", lambda x: x["GM_db"], "{:.2f}"), ("入力換算のオフセット（µV）", lambda x: x["vos_v"] * 1e6, "{:.1f}"),
                        ("基準の電流 GP（µA）", lambda x: x["ib_gp"] * 1e6, "{:.2f}"), ("量子化器の IQ（µA）", lambda x: x["ib_iq"] * 1e6, "{:.2f}")):
        print(f"| {lab} | " + " | ".join(ms((f(x) for x in c.values()), fmt) for c in cols) + " |")
    print("| 同じダイの網なしに対する電流の比 | 1 | " + " | ".join(ms((c[k]["idd"] / b[k]["idd"] for k in c), "{:.4f}") for c in cols[1:]) + " |")
    print("| 同、基準の電流 GP の比 | 1 | " + " | ".join(ms((c[k]["ib_gp"] / b[k]["ib_gp"] for k in c), "{:.4f}") for c in cols[1:]) + " |")
    print("| 同、IQ の比 | 1 | " + " | ".join(ms((c[k]["ib_iq"] / b[k]["ib_iq"] for k in c), "{:.4f}") for c in cols[1:]) + " |")


AV = (("cnone", "none"), ("cds_nominal", "none"), ("cds_nominal", "nominal"), ("cds_nominal_gbulk", "nominal"), ("cds_high", "high"), ("cds_high_gbulk", "high"), ("cds_high_gbulk", "none"))


def afe_sets(variants, trims="map", cases=("typical", "ss", "ff", "fs", "sf"), n=20):
    sets = []
    for v, r in variants:
        q = [x for x in sel(variant=v, r=r, trims=trims) if is_afe(x) and x["case"] in cases and not x.get("swap")]
        if trims == "map":
            q = [x for x in q if x["afe_ibias"] == 3]
        assert len(q) == n, (v, r, len(q))
        sets.append({(x["case"], x["phase"], x["avdd_board"]): x for x in q})
    return sets


def afe_block(sets, heads):
    base = sets[0]
    print("| コーナー | 基板の AVDD | 雑音（nVrms） | 利得 | PMOS 入力対の余裕（mV） | NMOS 入力対の余裕（mV） | 位相を固定した台の出力の差（µV） | BLN（µA） | BLP（µA） |")
    print("|---|---|---|---|---|---|---|---|---|")
    keys = sorted({(c, v) for (c, p, v) in base}, key=lambda t: (["typical", "ss", "ff", "fs", "sf"].index(t[0]), t[1]))
    for c, v in keys:
        k = (c, "A", v)
        print(f"| {c} | {v:.2f} V | " + "／".join(f"{s[k]['noise_total_nv']:.3f}" for s in sets) + " | " + "／".join(f"{s[k]['gain']:.2f}" for s in sets) + " | "
              + "／".join(f"{s[k]['margin_p'] * 1e3:.0f}" for s in sets) + " | " + "／".join(f"{s[k]['margin_n'] * 1e3:.0f}" for s in sets) + " | "
              + "／".join(f"{s[k]['vos'] * 1e6:.0f}" for s in sets) + " | " + "／".join(f"{s[k]['i_x423'] * 1e6:.1f}" for s in sets) + " | "
              + "／".join(f"{s[k]['i_x432'] * 1e6:.1f}" for s in sets) + " |")
    print("order:", "／".join(heads))
    for s, h in zip(sets[1:], heads[1:]):
        d = dict(noise_ratio=rng((s[i]["noise_total_nv"] / base[i]["noise_total_nv"] for i in s), "{:.3f}"),
                 noise_nv=rng((x["noise_total_nv"] for x in s.values()), "{:.3f}"),
                 gain_ratio=rng((s[i]["gain"] / base[i]["gain"] for i in s), "{:.4f}"),
                 margin_p_change=rng(((s[i]["margin_p"] - base[i]["margin_p"]) * 1e3 for i in s), "{:+.0f}"),
                 margin_n_change=rng(((s[i]["margin_n"] - base[i]["margin_n"]) * 1e3 for i in s), "{:+.0f}"),
                 margin_min=f"{min(min(x['margin_p'], x['margin_n']) for x in s.values()) * 1e3:.1f}",
                 margin_min_at=min(s.items(), key=lambda t: min(t[1]["margin_p"], t[1]["margin_n"]))[0],
                 idd_ratio=rng((s[i]["idd"] / base[i]["idd"] for i in s), "{:.3f}"),
                 bln_ratio=rng((s[i]["i_x423"] / base[i]["i_x423"] for i in s), "{:.3f}"),
                 blp_ratio=rng((s[i]["i_x432"] / base[i]["i_x432"] for i in s), "{:.3f}"),
                 gp_ratio=rng((s[i]["ib_gp"] / base[i]["ib_gp"] for i in s), "{:.3f}"),
                 tail_ratio=rng((s[i]["iafe"] / base[i]["iafe"] for i in s), "{:.3f}") if "iafe" in next(iter(s.values())) else "-",
                 vbn_change_mv=rng(((s[i]["vbn"] - base[i]["vbn"]) * 1e3 for i in s), "{:+.1f}"),
                 vos_abs_uv=rng((abs(x["vos"]) * 1e6 for x in s.values()), "{:.0f}"),
                 phase_noise_diff=f"{max(abs(s[(c, 'A', v)]['noise_total_nv'] - s[(c, 'B', v)]['noise_total_nv']) for (c, p, v) in s if p == 'A'):.4f}",
                 phase_vos_sum_uv=f"{max(abs(s[(c, 'A', v)]['vos'] + s[(c, 'B', v)]['vos']) for (c, p, v) in s if p == 'A') * 1e6:.2f}")
        print(h, d)
    print("without:", dict(noise_nv=rng((x["noise_total_nv"] for x in base.values()), "{:.3f}"), margin_min=f"{min(min(x['margin_p'], x['margin_n']) for x in base.values()) * 1e3:.1f}",
                           idd_ma=rng((x["idd"] * 1e3 for x in base.values())), vos_abs_uv=rng((abs(x["vos"]) * 1e6 for x in base.values()), "{:.2f}")))


def afe():
    print("### AFE chip bench, documented trims (20 points each)")
    heads = ("網なし", "バイアスのみ標準", "バイアス+幹 標準", "同 標準・パッドの側", "同 高い側", "同 高い側・パッドの側", "バイアスのみ 高い側・パッドの側")
    allsets = afe_sets(AV)
    afe_block(allsets, heads)
    print()
    print("### AFE, the table of the report: 網なし／標準・配線に従う／標準・パッドの側／高い側・配線に従う／高い側・パッドの側")
    sets = [allsets[i] for i in (0, 2, 3, 4, 5)]
    print("| コーナー（トリム BLN／BLP） | 基板の AVDD | 入力換算の雑音（nVrms） | 利得 | PMOS 入力対の VDS − VDSAT（mV） | NMOS 入力対の VDS − VDSAT（mV） | 位相を固定した台の出力の差（µV） | チップの AVDD の電流（mA） |")
    print("|---|---|---|---|---|---|---|---|")
    keys = sorted({(c, v) for (c, p, v) in sets[0]}, key=lambda t: (["typical", "ss", "ff", "fs", "sf"].index(t[0]), t[1]))
    for c, v in keys:
        k = (c, "A", v)
        x = sets[0][k]
        print(f"| {c}（{x['bln_units']}／{x['blp_units']}） | {v:.2f} V | " + "／".join(f"{q[k]['noise_total_nv']:.3f}" for q in sets) + " | " + "／".join(f"{q[k]['gain']:.2f}" for q in sets) + " | "
              + "／".join(f"{q[k]['margin_p'] * 1e3:.0f}" for q in sets) + " | " + "／".join(f"{q[k]['margin_n'] * 1e3:.0f}" for q in sets) + " | "
              + "／".join(f"{q[k]['vos'] * 1e6:.0f}" for q in sets) + " | " + "／".join(f"{q[k]['idd'] * 1e3:.2f}" for q in sets) + " |")
    print()
    print("### AFE currents through the bias block's vias (chip bench, documented trims; none / nominal / high-gbulk complete)")
    sets = afe_sets((("cnone", "none"), ("cds_nominal", "nominal"), ("cds_high_gbulk", "high")))
    VA = ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2")
    print("| コーナー | トリム | AVDD の Via3 A と細い配線（mA） | ÷ 0.18 mA | ÷ 0.255 mA | AVSS の Via3（NT・NA1）（mA） | ÷ 0.18 | AVSS の Via3（ND・BLP・R0）（mA） | ÷ 0.18 | Via3 B（IQ・ITST）（mA） |")
    for c in ("typical", "ss", "ff", "fs", "sf"):
        k = (c, "A", 3.4)
        va = [sum(s[k]["ib_" + n] for n in VA) * 1e3 for s in sets]
        nl1 = [(s[k]["ib_nt"] + s[k]["ib_ta"] + s[k]["ib_tb"] + s[k]["ib_tc"] + s[k]["ib_na1"]) * 1e3 for s in sets]
        nl2 = [(s[k]["ib_nd"] + s[k]["ib_nda"] + s[k]["ib_ndb"] + s[k]["ib_ndc"] + s[k]["i_x432"] + s[k]["ib_gp"]) * 1e3 for s in sets]
        vb = [(s[k]["ib_iq"] + s[k]["ib_itst"]) * 1e3 for s in sets]
        x = sets[0][k]
        print(f"| {c} | {x['bln_units']}／{x['blp_units']} | " + "／".join(f"{y:.3f}" for y in va) + f" | {va[0] / VIA:.1f} 倍 | {va[0] / WIRE:.1f} 倍 | " + "／".join(f"{y:.3f}" for y in nl1)
              + f" | {nl1[0] / VIA:.1f} 倍 | " + "／".join(f"{y:.3f}" for y in nl2) + f" | {nl2[0] / VIA:.1f} 倍 | " + "／".join(f"{y:.4f}" for y in vb) + " |")
    for s, h in zip(sets, ("none", "nominal", "high_g")):
        print(h, "levels mV:", {n: rng((x.get("vsb_" + n, 0) * 1e3 for x in s.values()), "{:.1f}") for n in ("gp", "nt", "bln", "na1", "na2", "iq")},
              {n: rng((x.get("vsn_" + n, 0) * 1e3 for x in s.values()), "{:.1f}") for n in ("nt", "na1", "nd", "blp", "r0", "nc", "g1", "rdiv")})


def afemc():
    print("### AFE Monte Carlo (20 dies, typical trims, 3.40 V, phase A)")
    cols = []
    for v, r in (("cnone", "none"), ("cds_nominal", "none"), ("cds_nominal", "nominal"), ("cds_high_gbulk", "none"), ("cds_high_gbulk", "high")):
        q = {x["case"]: x for x in sel(variant=v, r=r, phase="A", trims="map") if is_afe(x) and x["case"].startswith("mc")}
        print(v, r, len(q))
        cols.append(q)
    if any(len(c) != 20 for c in cols):
        print("  (incomplete)")
        return
    print("| 量 | 網なし | バイアスの網のみ（標準） | バイアス + 幹（標準） | バイアスの網のみ（高い側、パッドの側） | バイアス + 幹（高い側、パッドの側） |")
    print("|---|---|---|---|---|---|")
    for lab, f, fmt in (("入力換算の雑音（nVrms）", lambda x: x["noise_total_nv"], "{:.3f}"), ("利得", lambda x: x["gain"], "{:.1f}"),
                        ("PMOS の入力対の VDS − VDSAT（mV）", lambda x: x["margin_p"] * 1e3, "{:.0f}"), ("NMOS の入力対の VDS − VDSAT（mV）", lambda x: x["margin_n"] * 1e3, "{:.0f}"),
                        ("位相を固定した台の出力の差（µV）", lambda x: x["vos"] * 1e6, "{:.1f}"), ("AFE の電源の電流（mA）", lambda x: x["idd"] * 1e3, "{:.2f}"),
                        ("BLN（µA）", lambda x: x["i_x423"] * 1e6, "{:.1f}"), ("基準の電流 GP（µA）", lambda x: x["ib_gp"] * 1e6, "{:.2f}")):
        print(f"| {lab} | " + " | ".join(ms((f(x) for x in c.values()), fmt) for c in cols) + " |")
    b = cols[0]
    print("| 同じダイの網なしに対する雑音の比 | 1 | " + " | ".join(ms((c[k]["noise_total_nv"] / b[k]["noise_total_nv"] for k in c), "{:.4f}") for c in cols[1:]) + " |")
    print("smallest margin per column:", [f"{min(min(x['margin_p'], x['margin_n']) for x in c.values()) * 1e3:.1f}" for c in cols])


def maxtrim():
    print("### largest trims (8/8): AFE chip bench 3.40 V and OTA1")
    try:
        sets = afe_sets((("mnone", "none"), ("mds_nominal", "none"), ("mds_nominal", "nominal"), ("mds_nominal_gbulk", "nominal"), ("mds_high", "high"), ("mds_high_gbulk", "high")), trims="max", n=10)
    except AssertionError as e:
        print("  (incomplete)", e)
        return
    afe_block(sets, ("網なし", "バイアスのみ標準", "バイアス+幹 標準", "同 標準・パッドの側", "同 高い側", "同 高い側・パッドの側"))
    VA = ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2")
    for s, h in zip(sets, ("none", "bias nominal", "complete nominal", "complete nominal g", "complete high", "complete high g")):
        print(h, "via A mA", rng((sum(x["ib_" + n] for n in VA) * 1e3 for x in s.values()), "{:.3f}"),
              "nl2a mA", rng(((x["ib_nd"] + x["ib_nda"] + x["ib_ndb"] + x["ib_ndc"] + x["i_x432"] + x["ib_gp"]) * 1e3 for x in s.values()), "{:.3f}"),
              "nl1 mA", rng(((x["ib_nt"] + x["ib_ta"] + x["ib_tb"] + x["ib_tc"] + x["ib_na1"]) * 1e3 for x in s.values()), "{:.3f}"),
              "r0 gnd mV", rng((x.get("vsn_r0", 0) * 1e3 for x in s.values())), "na2 below vdd mV", rng((x.get("vsb_na2", 0) * 1e3 for x in s.values()), "{:.1f}"))
    # OTA1 at the largest trims
    b = {x["case"]: x for x in sel(variant="mnone", r="none", phase="A", temp=27.0, avdd=3.3) if is_ota(x)}
    for v, r in (("mds_nominal", "none"), ("mds_nominal", "nominal"), ("mds_nominal_gbulk", "nominal"), ("mds_high", "high"), ("mds_high_gbulk", "high"), ("mds_high_gbulk", "none")):
        q = {x["case"]: x for x in sel(variant=v, r=r, phase="A", temp=27.0, avdd=3.3) if is_ota(x)}
        if len(q) != 5 or len(b) != 5:
            print("  OTA1", v, r, "(incomplete)", len(q), len(b))
            continue
        print("OTA1", v, r, "iss ratio", rng((q[c]["idd"] / b[c]["idd"] for c in q), "{:.3f}"), "iss mA", rng((x["idd"] * 1e3 for x in q.values()), "{:.3f}"),
              "ugf ratio", rng((q[c]["T_ugf_hz"] / b[c]["T_ugf_hz"] for c in q), "{:.3f}"), "ugf min MHz", f"{min(x['T_ugf_hz'] for x in q.values()) / 1e6:.1f}",
              "a0 min", f"{min(x['A_dc_db'] for x in q.values()):.2f}", "pm", rng((x["PM_deg"] for x in q.values()), "{:.1f}"), "gp ratio", rng((q[c]["ib_gp"] / b[c]["ib_gp"] for c in q), "{:.3f}"))


def mixed():
    print("### AFE with unequal resistances (documented trims, 20 points each)")
    try:
        sets = afe_sets((("cnone", "none"), ("cds_high_gbulk", "nominal"), ("cds_nominal", "high")))
    except AssertionError as e:
        print("  (incomplete)", e)
        return
    afe_block(sets, ("網なし", "バイアス高い側・パッドの側 + 幹 標準", "バイアス標準 + 幹 高い側"))


def trunks():
    """the booster trunks' root currents (supply_r.py's sums) with the bias block's networks"""
    TD, TS = ("i_x429", "i_x430", "i_x431", "i_x433", "i_x432"), ("i_x419", "i_x420", "i_x421", "i_x422", "i_x423")
    names = ("網なし", "標準・配線に従う", "標準・パッドの側", "高い側・配線に従う", "高い側・パッドの側")
    sets = [afe_sets(AV)[i] for i in (0, 2, 3, 4, 5)]
    print("### booster trunks' root currents (mA), chip bench, documented trims, 3.40 V: " + "／".join(names))
    print("| コーナー（トリム） | AVDD の側の幹（mA） | 金属の値（0.255 mA）に対して | AVSS の側の幹（mA） | 金属の値に対して | PMOS のブースターの段の Via2（mA。大きい方） | ビアの値（0.18 mA）に対して | NMOS のブースターの段の Via2（mA） | ビアの値に対して |")
    print("|---|---|---|---|---|---|---|---|---|")
    allv = {k: [] for k in ("td", "ts", "pb", "nb")}
    for c in ("typical", "ss", "ff", "fs", "sf"):
        k = (c, "A", 3.4)
        td = [sum(abs(s[k][n]) for n in TD) * 1e3 for s in sets]
        ts = [sum(abs(s[k][n]) for n in TS) * 1e3 for s in sets]
        pb = [max(abs(s[k]["i_x429"]), abs(s[k]["i_x430"])) * 1e3 for s in sets]
        nb = [(abs(s[k]["i_x421"]) + abs(s[k]["i_x422"])) * 1e3 for s in sets]
        x = sets[0][k]
        f = lambda v, d: "／".join(f"{y:.{d}f}" for y in v)  # noqa: E731
        print(f"| {c}（{x['bln_units']}／{x['blp_units']}） | {f(td, 2)} | {f([y / WIRE for y in td], 1)} 倍 | {f(ts, 2)} | {f([y / WIRE for y in ts], 1)} 倍 | {f(pb, 3)} | {f([y / VIA for y in pb], 1)} 倍 | {f(nb, 3)} | {f([y / VIA for y in nb], 1)} 倍 |")
        for kk, v in (("td", td), ("ts", ts), ("pb", pb), ("nb", nb)):
            allv[kk].append(v)
    import numpy as _np
    for kk, lim in (("td", WIRE), ("ts", WIRE), ("pb", VIA), ("nb", VIA)):
        a = _np.array(allv[kk])
        print(kk, "none", f"{a[:, 0].min():.2f}〜{a[:, 0].max():.2f} mA ({a[:, 0].min() / lim:.1f}〜{a[:, 0].max() / lim:.1f} x)", "with networks", f"{a[:, 1:].min():.2f}〜{a[:, 1:].max():.2f} mA ({a[:, 1:].min() / lim:.1f}〜{a[:, 1:].max() / lim:.1f} x)")


for w in WANT:
    dict(mirror=mirror, ota1=ota1, ota1mc=ota1mc, afe=afe, afemc=afemc, max=maxtrim, mixed=mixed, trunks=trunks)[w]()
    print()
