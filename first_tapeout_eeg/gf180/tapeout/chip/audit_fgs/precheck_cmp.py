#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): two precheck runs of the same GDS side by side (1.8.2 and 1.8.3).

Reads the two run folders of the organizers' precheck (LibreLane step folders) and writes one JSON:

  steps      the step folders in order, and each step's run time
  metrics    final/metrics.json (the counts the flow's checkers read)
  result     "passed" if the flow reached its last step and wrote final/, else the last step reached
  warnings   the non-empty lines of warning.log and error.log
  magic      Magic's DRC report: boxes per rule text
  klayout    the KLayout DRC report: rules evaluated, rules with violations
  versions   Magic, Ruby and LibreLane as the logs and resolved.json give them; with IMAGES.json also
             the versions read from the two images (KLayout, Netgen, PDK commit), which the logs do not hold

With CHECKED.gds (the layout the flow checks, step 05 of the new run) the boxes of Magic's slot rules are
matched against the places measured on that layout in the same reading (no exemption): a place is a
connected piece of the union of all 30 x 30 um squares that fit into the merged metal of one level.
Every Magic box must lie inside one place and every place must hold at least one box.
NEW_RULES.json (new_rules_183.py) gives the kind of each place (pad, MIM capacitor, other) for the summary;
WIRE_GEOM.json only passes the pad centres on to the figure.

usage: python -I precheck_cmp.py RUN_OLD RUN_NEW OUT.json
                                 [NEW_RULES.json WIRE_GEOM.json DIE_W_UM DIE_H_UM [CHECKED.gds [IMAGES.json]]]
       (CHECKED.gds needs klayout.db)
"""
import json
import os
import re
import sys

LEVELS = {"MSLOT1.1": ("Metal1", 34), "MSLOT2.1": ("Metal2", 36), "MSLOT3.1": ("Metal3", 42), "MSLOT4.1": ("Metal4", 46), "MSLOTMT.1": ("Metal5", 81)}
LIMIT_UM = 30.0
TOL_UM = 0.011      # Magic reports limit + one internal unit (5 nm) as the short side


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def magic_report(path):
    txt = read(path)
    by, boxes, rule = {}, {}, None
    lines = txt.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip() and set(ln.strip()) == {"-"} and i + 2 < len(lines) and lines[i + 2].strip() and set(lines[i + 2].strip()) == {"-"}:
            rule = lines[i + 1].strip()
            by.setdefault(rule, 0)
            boxes.setdefault(rule, [])
            i += 3
            continue
        m = re.match(r"\s*(-?[\d.]+)um\s+(-?[\d.]+)um\s+(-?[\d.]+)um\s+(-?[\d.]+)um", ln)
        if m and rule:
            by[rule] += 1
            boxes[rule].append([float(v) for v in m.groups()])
        i += 1
    count = re.search(r"\[INFO\] COUNT:\s*(\d+)", txt)
    return dict(exists=os.path.exists(path), bytes=len(txt), count_line=int(count.group(1)) if count else None, total=sum(by.values()),
                by_rule=sorted(by.items(), key=lambda kv: -kv[1]), boxes=boxes)


def run(path):
    steps = sorted(d for d in os.listdir(path) if re.match(r"\d\d-", d))
    rt = {s: read(os.path.join(path, s, "runtime.txt")).strip() for s in steps}
    metrics = {}
    mp = os.path.join(path, "final", "metrics.json")
    if os.path.exists(mp):
        metrics = json.load(open(mp))
    flow = read(os.path.join(path, "flow.log"))
    out = dict(path=path, steps=steps, runtime=rt, metrics=metrics, result="passed" if os.path.isdir(os.path.join(path, "final")) and metrics else f"stopped at {steps[-1] if steps else '-'}",
               warnings=[ln for ln in read(os.path.join(path, "warning.log")).split("\n") if ln.strip()],
               errors=[ln for ln in read(os.path.join(path, "error.log")).split("\n") if ln.strip()])
    out["flow_lines"] = [ln.strip()[:240] for ln in flow.split("\n") if re.search(r"DRC|clear|error|warning|violat", ln, re.I)][:60]
    mag = [s for s in steps if s.endswith("magic-drc")]
    out["magic"] = magic_report(os.path.join(path, mag[0], "reports", "drc.magic.rpt")) if mag else dict(total=None, by_rule=[], boxes={})
    kl = [s for s in steps if s.endswith("klayout-drc")]
    out["klayout"] = dict(rules=0, with_violations={})
    if kl:
        jp = os.path.join(path, kl[0], "reports", "drc.klayout.json")
        if os.path.exists(jp):
            d = json.load(open(jp))
            out["klayout"] = dict(rules=len(d), with_violations={k: v for k, v in d.items() if v}, total=sum(d.values()),
                                  slot_rules={k: v for k, v in d.items() if re.match(r"MSLOT\d\.1$", k)})
    v = {}
    if mag:
        log = read(os.path.join(path, mag[0], "magic-drc.log"))
        m = re.search(r"Magic (\d+\.\d+) revision (\d+)", log)
        if m:
            v["magic"] = f"{m.group(1)}.{m.group(2)}"
        m = re.search(r"DRC style is now \"([^\"]+)\"", log)
        if m:
            v["magic_drc_style"] = m.group(1)
    for s in steps:
        for f in os.listdir(os.path.join(path, s)):
            if f.endswith(".log") and "klayout" in f:
                m = re.search(r"Ruby [Vv]ersion[^:]*: ([\d.]+)", read(os.path.join(path, s, f)))
                if m:
                    v["klayout_ruby"] = m.group(1)
    rp = os.path.join(path, "resolved.json")
    if os.path.exists(rp):
        r = json.load(open(rp))
        v["librelane"] = (r.get("meta") or {}).get("librelane_version", "")
        v["pdk_name"] = r.get("PDK", "")
    out["versions"] = v
    return out


def places(gds, top="chip_top"):
    import klayout.db as kdb
    ly = kdb.Layout()
    ly.read(gds)
    cell = ly.cell(top)
    dbu = ly.dbu
    h = int(round(LIMIT_UM / 2 / dbu))
    out = {}
    for name, layer in LEVELS.values():
        r = kdb.Region()
        for dt in (0, 4):
            li = ly.find_layer(layer, dt)
            if li is not None:
                r += kdb.Region(cell.begin_shapes_rec(li))
        r.merge()
        w = r.sized(0, -h, 2).sized(-h, 0, 2).sized(0, h, 2).sized(h, 0, 2)
        w.merge()
        out[name] = [[p.bbox().left * dbu, p.bbox().bottom * dbu, p.bbox().right * dbu, p.bbox().top * dbu, round(p.area() * dbu * dbu, 1)] for p in w.each()]
    return out


def match(boxes_by_rule, measured, gds, top="chip_top"):
    """Every distinct Magic box inside one measured place (exactly: inside the place's polygon), every place hit."""
    import klayout.db as kdb
    ly = kdb.Layout()
    ly.read(gds)
    cell = ly.cell(top)
    dbu = ly.dbu
    h = int(round(LIMIT_UM / 2 / dbu))
    res = {}
    for rule, boxes in boxes_by_rule.items():
        key = next((k for k in LEVELS if k in rule), None)
        if key is None:
            continue
        name, layer = LEVELS[key]
        r = kdb.Region()
        for dt in (0, 4):
            li = ly.find_layer(layer, dt)
            if li is not None:
                r += kdb.Region(cell.begin_shapes_rec(li))
        r.merge()
        w = r.sized(0, -h, 2).sized(-h, 0, 2).sized(0, h, 2).sized(h, 0, 2)
        w.merge()
        distinct = sorted(set(tuple(b) for b in boxes))
        tol = int(round(TOL_UM / dbu))
        grown = w.sized(tol)
        br = kdb.Region()
        for b in distinct:
            br.insert(kdb.Box(int(round(b[0] / dbu)), int(round(b[1] / dbu)), int(round(b[2] / dbu)), int(round(b[3] / dbu))))
        n_out = (br - grown).merged().count()
        hit = w.interacting(br.merged())
        short = sorted(set(round(min(b[2] - b[0], b[3] - b[1]), 3) for b in distinct))
        res[name] = dict(rule=rule, magic_boxes=len(boxes), magic_distinct_boxes=len(distinct), magic_box_short_side_um=[short[0], short[-1]] if short else [],
                         magic_merged_pieces=br.merged().count(), measured_places=w.count(), places_with_a_box=hit.count(),
                         places_without_a_box=w.count() - hit.count(), box_area_outside_places_um2=round((br - grown).area() * dbu * dbu, 3), pieces_outside=n_out,
                         measured_area_um2=round(w.area() * dbu * dbu, 1), magic_area_um2=round(br.merged().area() * dbu * dbu, 1))
    for name, _ in LEVELS.values():
        res.setdefault(name, dict(rule=None, magic_boxes=0, magic_distinct_boxes=0, measured_places=len(measured.get(name, [])), places_with_a_box=0,
                                  places_without_a_box=len(measured.get(name, [])), box_area_outside_places_um2=0.0, pieces_outside=0))
    ok = all(v["places_without_a_box"] == 0 and v["pieces_outside"] == 0 for v in res.values())
    return res, ok


def main():
    old, new, outpath = sys.argv[1:4]
    res = dict(old=run(old), new=run(new))
    extra = sys.argv[4:]
    if len(extra) >= 4:
        rules = json.load(open(extra[0]))
        geom = dict(json.load(open(extra[1]))["geometry"])
        w, h = float(extra[2]), float(extra[3])
        res["pads_um"] = [[round(w / 2 + x * 1e3, 2), round(h / 2 + y * 1e3, 2)] for x, y, _ in geom["pads"]]
        slot = {r: b for r, b in res["new"]["magic"]["boxes"].items() if any(k in r for k in LEVELS)}
        res["new"]["magic"]["slot_rules"] = {r: len(b) for r, b in slot.items()}
        res["magic_slot_boxes"] = sum(len(b) for b in slot.values())
        res["magic_other_boxes"] = res["new"]["magic"]["total"] - res["magic_slot_boxes"]
        res["magic_other_rules"] = {r: n for r, n in res["new"]["magic"]["by_rule"] if r not in slot and n}
        res["measured_magic_places_submitted"] = {n: row["magic_places"] for n, row in rules["layers"].items()}
        res["measured_by_kind_submitted"] = {n: row.get("magic_by_kind", {}) for n, row in rules["layers"].items()}
        if len(extra) >= 5:
            measured = places(extra[4])
            res["measured_places_checked_layout"] = {n: len(v) for n, v in measured.items()}
            res["match"], res["match_ok"] = match(slot, measured, extra[4])
        if len(extra) >= 6:
            img = json.load(open(extra[5]))
            for tag in ("old", "new"):
                res[tag]["versions"].update(img.get(tag, {}))
    for r in (res["old"], res["new"]):
        r["magic"].pop("boxes", None)
    json.dump(res, open(outpath, "w"), indent=1)
    for tag in ("old", "new"):
        r = res[tag]
        print(f"{tag}: {r['result']}; steps {len(r['steps'])}; metrics {r['metrics']}; warnings {len(r['warnings'])}; errors {len(r['errors'])}")
        for ln in r["warnings"][:6] + r["errors"][:6]:
            print("     ", ln[:200])
        print(f"   Magic DRC: {r['magic']['total']} boxes (COUNT line {r['magic'].get('count_line')}); by rule: {r['magic']['by_rule'][:12]}")
        print(f"   KLayout DRC: {r['klayout'].get('rules')} rules, with violations {r['klayout'].get('with_violations')}, slot rules {r['klayout'].get('slot_rules')}")
        print(f"   versions: {r['versions']}")
    print("steps equal:", res["old"]["steps"] == res["new"]["steps"])
    if "magic_slot_boxes" in res:
        print("Magic slot-rule boxes:", res["magic_slot_boxes"], "| other Magic boxes:", res["magic_other_boxes"], res.get("magic_other_rules"))
        print("measured places on the submitted file (Magic's reading):", res["measured_magic_places_submitted"])
    if "match" in res:
        print("measured places on the checked layout:", res["measured_places_checked_layout"])
        for n, v in res["match"].items():
            print(f"   {n}: {v}")
        print("MATCH", "ok" if res["match_ok"] else "DIFFERS")


if __name__ == "__main__":
    main()
