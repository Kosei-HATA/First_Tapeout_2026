#!/usr/bin/env python3
"""Current limits by junction temperature for the audit's supply-current items B2 and B6 (FGS audit, 12/12, round 9).

Until round 9 the audit compared every current with the technology LEF's DC values (Metal1-Metal4 0.67 mA/um, a via
0.18 mA), at every temperature. Those two numbers are the 125 C column of the foundry design manual's tables (GF180MCU
design manual 14.2, Electro-migration: Table 14.3, maximum line current density per drawn width; Table 14.4, maximum
contact / via current; unidirectional = a steady or always same-sign current). The manual gives three columns

    85 C     110 C    125 C
    2.09     1.0      0.67    mA/um   Metal1 to the metal below the top one, unidirectional
    3.77     1.8      1.21    mA/um   top metal, 9 kA thick, unidirectional
    0.58     0.28     0.18    mA      per via (Via1-Via5) or COMP contact, unidirectional

states their aim (T0.1 > 100,000 hours at 85 C junction temperature) and a formula for other temperatures below 110 C
with the same reliability,  I = I0 * [exp(Ea / k * (1 / T - 1 / T0))] ** (1 / n),  I0 the 110 C value, T0 = 110 C,
k = 8.62e-5 eV/K, Ea = 0.7 eV and n = 2 (both called assumed values there). The formula reproduces the 85 C and
125 C columns from the 110 C one (selftest).

This script
  - checks that the technology LEF's values are the manual's 125 C column,
  - gives the limits at a junction temperature (the table at 85 / 110 / 125 C, the formula elsewhere; "cap": the 85 C
    column for anything colder, i.e. no extrapolation below the table),
  - B2: every pad case of supply_share.py's result against the pad cell's eight 2.54 um Metal2 bars at the junction
    temperature (= the case's temperature, and that plus a self-heating allowance), and the junction temperature at
    which the case's current would be the limit,
  - B6: the single-via / 0.38 um-wire places with their currents from the benches (OTA1's supply current, the AFE
    boosters' trunk and row currents, by temperature and resistance case) and from the design values scaled with the
    bias block's reference current (bias block, quantizer), the same way.
The junction temperature is not known (no thermal resistance of the chip-on-board assembly is on record): results are
given for junction = ambient and ambient + DT (default 15 K; the chip dissipates 0.07 to 0.15 W).

Usage: gf180/tools/venv310/bin/python -I gf180/tapeout/chip/audit_fgs/em_limits.py run SUPPLY_SHARE_BENCH.json PEX_RUNS OUT.json [--dt 15]
       gf180/tools/venv310/bin/python -I gf180/tapeout/chip/audit_fgs/em_limits.py selftest
"""
import glob
import json
import math
import os
import re
import sys

# GF180MCU design manual 14.2 (gf180mcu-pdk docs/physical_verification/design_manual: drm_14_2 and its two tables), read 12/12
T_COLS = (85.0, 110.0, 125.0)
TABLE = {"metal": (2.09, 1.0, 0.67),      # mA/um drawn width, Metal1 to the metal below the top one, unidirectional
         "top9k": (3.77, 1.8, 1.21),      # mA/um, top metal 9 kA
         "via": (0.58, 0.28, 0.18)}       # mA per via / COMP contact, unidirectional
EA, N_EXP, KB, T0 = 0.7, 2.0, 8.62e-5, 110.0
PAD_BARS, PAD_BAR_UM = 8, 2.54            # the pad cell's Metal2 bars (supply_check.PAD_LIMIT)
W_THIN = 0.38                             # um, the narrow wires of B6
CORNERS = ("typical", "ss", "ff", "fs", "sf")
TLEF = os.path.expanduser("~/.ciel/ciel/gf180mcu/versions/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/techlef/"
                          "gf180mcu_fd_sc_mcu7t5v0__nom.tlef")


def factor(tj, ea=EA, n=N_EXP):
    """the manual's formula: the limit at tj (C) over the limit at 110 C"""
    return math.exp(ea / KB * (1 / (tj + 273.15) - 1 / (T0 + 273.15))) ** (1 / n)


def limit(kind, tj, cap=False):
    """mA/um (metal) or mA (via) at junction temperature tj: the table at its three temperatures, the formula elsewhere;
    cap: nothing above the 85 C column"""
    if cap and tj < T_COLS[0]:
        return TABLE[kind][0]
    for t, v in zip(T_COLS, TABLE[kind]):
        if abs(tj - t) < 1e-9:
            return v
    return TABLE[kind][1] * factor(tj)


def t_limit(i_ma, kind, width=1.0):
    """junction temperature (C) at which i_ma is the limit of kind (width in um for a wire); by the formula"""
    x = i_ma / (TABLE[kind][1] * width)
    return 1 / (1 / (T0 + 273.15) + N_EXP * KB / EA * math.log(x)) - 273.15


def lef_values(path):
    """{layer: DCCURRENTDENSITY AVERAGE} of a technology LEF"""
    out, layer = {}, None
    for line in open(path):
        m = re.match(r"\s*LAYER\s+(\S+)", line)
        if m:
            layer = m.group(1)
        m = re.match(r"\s*DCCURRENTDENSITY\s+AVERAGE\s+([\d.]+)", line)
        if m and layer:
            out[layer] = float(m.group(1))
    return out


def check_lef(vals):
    """the LEF's routing metals below the top and its vias carry the manual's 125 C values; returns the complaints"""
    bad = []
    metals = {k: v for k, v in vals.items() if re.fullmatch(r"Metal[1-4]", k)}
    vias = {k: v for k, v in vals.items() if re.fullmatch(r"Via[1-4]", k)}
    if len(metals) != 4 or len(vias) != 4:
        bad.append(f"layers found: {sorted(metals)} {sorted(vias)}")
    bad += [f"{k}: {v} mA/um, manual 125 C {TABLE['metal'][2]}" for k, v in metals.items() if abs(v - TABLE["metal"][2]) > 1e-9]
    bad += [f"{k}: {v} mA, manual 125 C {TABLE['via'][2]}" for k, v in vias.items() if abs(v - TABLE["via"][2]) > 1e-9]
    return bad


def reproduces(ea=EA, n=N_EXP, tol=0.05):
    """the formula gives the table's 85 C and 125 C columns from the 110 C one within tol; returns the largest deviation"""
    worst = 0.0
    for kind, (a, b, c) in TABLE.items():
        for t, v in ((85.0, a), (125.0, c)):
            worst = max(worst, abs(b * factor(t, ea, n) / v - 1))
    return worst, worst <= tol


# ---------------------------------------------------------------------------------- B2
def pads(share, dt):
    res = json.load(open(share))
    out = []
    for name, o in res["cases"].items():
        tg = o.get("tags", {})
        if "temp" not in tg:
            continue
        i = max(o["AVDD"]["max_pad_ma"], o["AVSS"]["max_pad_ma"])
        ta = float(tg["temp"])
        w = PAD_BARS * PAD_BAR_UM
        row = dict(case=name, corner=tg["corner"], temp=ta, network=tg["network"], source=tg["source"], trims=tg.get("trims"), total_ma=o["AVDD"]["total_ma"], pad_ma=i,
                   power_w=o["AVDD"]["total_ma"] * 1e-3 * float(tg.get("vdd") or 3.3), vs_125=i / (w * TABLE["metal"][2]),
                   t_limit_c=t_limit(i, "metal", w))
        for key, tj in (("tj_ta", ta), ("tj_dt", ta + dt)):
            row[key] = dict(tj=tj, limit_ma=w * limit("metal", tj), ratio=i / (w * limit("metal", tj)), limit_cap_ma=w * limit("metal", tj, cap=True),
                            ratio_cap=i / (w * limit("metal", tj, cap=True)))
        out.append(row)
    return out


# ---------------------------------------------------------------------------------- B6
V4 = (("none", "none", "local"), ("nominal", "nominal", "local"), ("high", "high", "global"), ("hot", "hot", "global"))     # bias networks, OTA1 / trunk networks, bulks


def bench_rows(runs):
    """{temperature: rows} of the OTA1 bench and the chip bench with the bias block in the chip's state (figs_more9.temp_rows)"""
    def load(p):
        return [r for r in json.load(open(p)) if r["ok"]] if os.path.exists(p) else []
    out = {-40.0: load(os.path.join(runs, "supply_r_cold_m40", "supply_r_bias.json")), 0.0: load(os.path.join(runs, "supply_r_cold_0", "supply_r_bias.json")),
           85.0: load(os.path.join(runs, "supply_r_hot_85", "supply_r_bias.json")), 27.0: []}
    for r in load(os.path.join(runs, "supply_r_bias", "supply_r_bias.json")):
        if r.get("bias_state") == "chip" and r["case"] in CORNERS and r.get("swap") is False and r.get("bias_sides") in ("ds", "none"):
            if r["job"].startswith("ota1_") and r.get("temp") in (27.0, 85.0):
                out[r["temp"]].append(r)
            if r["job"].startswith("afe_") and r.get("trims") == "map" and r.get("afe_temp") in (None, 27.0):
                out[27.0].append(r)
    return out


def pick(rows, kind, var):
    b, r_, bulk = var
    seen = {}
    for r in rows:
        if r["job"].startswith(kind + "_") and r["bias_r"] == b and r["r"] == r_ and r["bias_bulk"] == bulk and r["case"] in CORNERS and (kind == "ota1" or r.get("trims") == "map"):
            seen[r["job"] + "|" + r.get("variant", "")] = r
    return list(seen.values())


VA = ("gp", "g1", "nt", "ta", "tb", "tc", "nc", "bln", "bna", "bnb", "bnc", "nd", "nda", "ndb", "ndc", "na1", "na2")
TD, TS = ("i_x429", "i_x430", "i_x431", "i_x433", "i_x432"), ("i_x419", "i_x420", "i_x421", "i_x422", "i_x423")
# (name, kind, width um or None, the current of a bench row in mA, bench)
BENCH_PLACES = (
    ("OTA1 AVDD / AVSS Via3", "via", None, lambda r: r["idd"] * 1e3, "ota1"),
    ("OTA1 0.38 um Metal4 wire behind it", "metal", W_THIN, lambda r: r["idd"] * 1e3, "ota1"),
    ("AFE AVDD booster trunk (0.38 um Metal3)", "metal", W_THIN, lambda r: sum(abs(r[k]) for k in TD) * 1e3, "afe"),
    ("AFE AVSS booster trunk (0.38 um Metal3)", "metal", W_THIN, lambda r: sum(abs(r[k]) for k in TS) * 1e3, "afe"),
    ("AFE PMOS booster row Via2", "via", None, lambda r: max(abs(r["i_x429"]), abs(r["i_x430"])) * 1e3, "afe"),
    ("AFE NMOS booster row Via2", "via", None, lambda r: (abs(r["i_x421"]) + abs(r["i_x422"])) * 1e3, "afe"),
    # the bias block's vias, as supply_r_bias_tables.py sums them (report 4.9.5): the chip bench's rows at the documented trims
    ("bias block AVDD Via3 (14 mirror strips)", "via", None, lambda r: sum(r["ib_" + n] for n in VA) * 1e3, "afe"),
    ("bias block 0.38 um Metal4 wire behind it", "metal", W_THIN, lambda r: sum(r["ib_" + n] for n in VA) * 1e3, "afe"),
    ("bias block AVSS Via3 (NT, NA1 diodes)", "via", None, lambda r: (r["ib_nt"] + r["ib_ta"] + r["ib_tb"] + r["ib_tc"] + r["ib_na1"]) * 1e3, "afe"),
    ("bias block AVSS Via3 (ND, BLP, R0)", "via", None, lambda r: (r["ib_nd"] + r["ib_nda"] + r["ib_ndb"] + r["ib_ndc"] + r["i_x432"] + r["ib_gp"]) * 1e3, "afe"),
)
# a design value at typical, 27 C (report 4.9.10), scaled with the quantizer's bias current (IQ) of the OTA1 bench's rows
DESIGN_PLACES = (
    ("quantizer load-ground Via3", "via", None, 0.305, "ib_iq"),
)


def place_row(name, kind, width, cur, ta, dt):
    """cur: list of mA"""
    w = width or 1.0
    lo, hi = min(cur), max(cur)
    r = dict(place=name, kind=kind, temp=ta, n=len(cur), i_min_ma=lo, i_max_ma=hi, vs_125=[lo / (w * TABLE[kind][2]), hi / (w * TABLE[kind][2])],
             vs_cap=[lo / (w * limit(kind, ta, cap=True)), hi / (w * limit(kind, ta, cap=True))], limit_cap_ma=w * limit(kind, ta, cap=True),
             t_limit_c=[t_limit(hi, kind, w), t_limit(lo, kind, w)])
    for key, tj in (("tj_ta", ta), ("tj_dt", ta + dt)):
        r[key] = dict(tj=tj, limit_ma=w * limit(kind, tj), ratio=[lo / (w * limit(kind, tj)), hi / (w * limit(kind, tj))])
    return r


def places(runs, dt):
    rows = bench_rows(runs)
    out = []
    ref = {}
    for ta in sorted(rows):
        for var in V4:
            q = {"ota1": pick(rows[ta], "ota1", var), "afe": pick(rows[ta], "afe", var)}
            for name, kind, width, f, bench in BENCH_PLACES:
                if q[bench]:
                    out.append(dict(place_row(name, kind, width, [f(r) for r in q[bench]], ta, dt), network=var[0], source=bench + " bench"))
            if var[0] == "none" and q["ota1"]:
                ref[ta] = q["ota1"]
    t27 = [r for r in ref[27.0] if r["case"] == "typical"]
    base = {k: sum(r[k] for r in t27 if r["avdd"] == 3.3) / len([r for r in t27 if r["avdd"] == 3.3]) for k in ("ib_gp", "ib_iq")}
    for ta in sorted(ref):
        for name, kind, width, i0, key in DESIGN_PLACES:
            out.append(dict(place_row(name, kind, width, [i0 * r[key] / base[key] for r in ref[ta]], ta, dt), network="none", source=f"design value x {key} ratio"))
    return out


def run(share, runs, outp, dt):
    lef = lef_values(TLEF)
    bad = check_lef(lef)
    dev, ok = reproduces()
    tj = (27.0, 40.0, 60.0, 85.0, 100.0, 110.0, 125.0)
    res = dict(manual=dict(columns_c=T_COLS, table=TABLE, ea_ev=EA, n=N_EXP, k_ev_per_k=KB, t0_c=T0, formula_vs_table_max=dev),
               lef=dict(path=os.path.relpath(TLEF, os.path.expanduser("~")), values=lef, equals_125c_column=not bad, complaints=bad),
               limits=[dict(tj=t, metal_ma_um=limit("metal", t), via_ma=limit("via", t), wire_038_ma=W_THIN * limit("metal", t), pad_ma=PAD_BARS * PAD_BAR_UM * limit("metal", t),
                            factor=factor(t)) for t in tj],
               dt_k=dt, pads=pads(share, dt), places=places(runs, dt))
    res["ok"] = ok and not bad
    json.dump(res, open(outp, "w"), indent=1)
    print(f"LEF values equal the manual's 125 C column: {not bad}" + ("" if not bad else f" {bad}") + f"; the formula gives the 85 C and 125 C columns within {dev * 100:.1f} %")
    for x in res["limits"]:
        print(f"  Tj {x['tj']:5.1f} C: metal {x['metal_ma_um']:6.2f} mA/um, via {x['via_ma']:5.2f} mA, 0.38 um wire {x['wire_038_ma']:5.2f} mA, pad {x['pad_ma']:6.1f} mA (x {x['factor']:.2f} of 110 C)")
    b = [p for p in res["pads"] if p["source"] == "bench" and p["network"] == "no networks"]
    for p in sorted(b, key=lambda p: -p["pad_ma"])[:6]:
        print(f"  pad {p['corner']:7s} {p['temp']:+4.0f} C: {p['pad_ma']:5.2f} mA = {p['vs_125'] * 100:3.0f} % of the 125 C value, {p['tj_ta']['ratio_cap'] * 100:3.0f} % at Tj = Ta, "
              f"{p['tj_dt']['ratio_cap'] * 100:3.0f} % at Ta + {dt:g} K; the limit at Tj {p['t_limit_c']:.0f} C")
    print(f"  largest pad ratio at Tj = Ta: {max(p['tj_ta']['ratio_cap'] for p in res['pads']) * 100:.0f} %, at Ta + {dt:g} K: {max(p['tj_dt']['ratio_cap'] for p in res['pads']) * 100:.0f} %; "
          f"lowest junction temperature at which a case reaches the limit: {min(p['t_limit_c'] for p in res['pads']):.1f} C")
    for x in res["places"]:
        if x["network"] in ("none", "nominal") and x["temp"] in (27.0, 85.0) and "--all" in sys.argv:
            print(f"  {x['place']:42s} {x['temp']:+4.0f} C {x['network']:7s}: {x['i_min_ma']:.3f}-{x['i_max_ma']:.3f} mA = x {x['vs_125'][0]:.1f}-{x['vs_125'][1]:.1f} of the 125 C value, "
                  f"x {x['tj_ta']['ratio'][0]:.2f}-{x['tj_ta']['ratio'][1]:.2f} at Tj = Ta, x {x['tj_dt']['ratio'][0]:.2f}-{x['tj_dt']['ratio'][1]:.2f} at Ta + {dt:g} K; limit at Tj {x['t_limit_c'][0]:.0f}-{x['t_limit_c'][1]:.0f} C")
    print("EM_LIMITS", "ok" if res["ok"] else "FAILED", outp)
    return 0 if res["ok"] else 1


def selftest():
    ok = True
    dev, good = reproduces()
    ok &= good and dev < 0.05
    print(f"   the formula against the table's 85 C and 125 C columns: largest deviation {dev * 100:.1f} % ->", "ok" if good else "FAILED")
    d2, g2 = reproduces(ea=0.5)
    d3, g3 = reproduces(n=1.0)
    ok &= not g2 and not g3
    print(f"   a wrong activation energy (0.5 eV: {d2 * 100:.0f} %) and a wrong exponent (n = 1: {d3 * 100:.0f} %) are told apart:", "ok" if not g2 and not g3 else "FAILED")
    # hand values: 85 C from 110 C: exp(0.7 / 8.62e-5 / 2 * (1 / 358.15 - 1 / 383.15)) = exp(0.7397) = 2.095
    h = abs(factor(85.0) - 2.095) < 2e-3 and abs(factor(125.0) - 0.6709) < 1e-3 and abs(factor(110.0) - 1) < 1e-12
    t = t_limit(0.28 * factor(40.0), "via")
    w = t_limit(0.38 * 1.0 * factor(60.0), "metal", 0.38)
    inv = abs(t - 40.0) < 1e-6 and abs(w - 60.0) < 1e-6
    capd = limit("via", 27.0, cap=True) == 0.58 and limit("via", 27.0) > 5 and limit("via", 85.0) == 0.58 and limit("metal", 125.0) == 0.67 and limit("via", 100.0, cap=True) == limit("via", 100.0)
    ok &= h and inv and capd
    print("   hand values of the factor, the inverse and the cap:", "ok" if h and inv and capd else "FAILED")
    lef = dict(Metal1=0.67, Metal2=0.67, Metal3=0.67, Metal4=0.67, Metal5=1.21, Via1=0.18, Via2=0.18, Via3=0.18, Via4=0.18)
    c0 = check_lef(lef)
    c1 = check_lef(dict(lef, Metal3=1.0))
    c2 = check_lef({k: v for k, v in lef.items() if k != "Via2"})
    ok &= not c0 and len(c1) == 1 and len(c2) == 1
    print("   LEF check: the 125 C column passes, a 110 C value and a missing layer are named:", "ok" if not c0 and len(c1) == 1 and len(c2) == 1 else "FAILED")
    r = place_row("x", "via", None, [0.29, 0.58], 85.0, 25.0)
    pr = abs(r["tj_ta"]["ratio"][1] - 1.0) < 1e-9 and abs(r["tj_dt"]["ratio"][1] - 0.58 / 0.28) < 1e-9 and abs(r["vs_125"][0] - 0.29 / 0.18) < 1e-9 and abs(r["t_limit_c"][1] - t_limit(0.29, "via")) < 1e-9
    ok &= pr
    print("   a place's ratios at the table's temperatures:", "ok" if pr else "FAILED")
    if os.path.exists(TLEF):
        bad = check_lef(lef_values(TLEF))
        ok &= not bad
        print("   the PDK's technology LEF:", "ok" if not bad else f"FAILED {bad}")
    print("SELFTEST", "ok" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "selftest":
        sys.exit(selftest())
    if len(sys.argv) >= 5 and sys.argv[1] == "run":
        dt = float(sys.argv[sys.argv.index("--dt") + 1]) if "--dt" in sys.argv else 15.0
        sys.exit(run(sys.argv[2], sys.argv[3], sys.argv[4], dt))
    print(__doc__)
    sys.exit(2)
