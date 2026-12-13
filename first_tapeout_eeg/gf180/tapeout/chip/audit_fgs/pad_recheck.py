#!/usr/bin/env python3
"""Audit of an outside GDS (12/13, FGS): the pads once more, for plain mistakes, read from the layout itself.

Why a second look: the full-chip LVS (report 4.1) compares the layout with our own schematic, under pad names that our
own LVS input puts on the pads (taken from our pad table). A mistake made the same way in the table, the schematic and
the layout (a pad of the wrong kind, a control pin tied the wrong way, two names swapped, a pad wired to the wrong pin
of a block) would pass it. FGS.gds itself carries no signal names: its pad ring has the template's labels only
(analog_PAD[i], bidir_PAD[i], clk_PAD, rst_n_PAD, VDD, VSS) and the blocks none. This script reads FGS.gds with its own
metal-only extraction and names nets only from sources that are not our pad table:

  layout   the 72 pad cells (kind from the cell name, as pad_order.py), the 60 um openings on layer 37/0, the template
           label in each opening, and the net of the opening and of every pin rectangle of the PDK LEF of the cell.
           Conductors: Metal1..5 and Via1..4 (drawn, datatype 0); Via4 on FuseTop joins Metal5 to the MIM top plate,
           not Metal4. A tie through a well, the substrate or a device does not count.
  macro    the digital macro's pins from its own LEF (LibreLane: the RTL's port names and directions), probed in the
           same extraction at the macro's place in FGS
  blocks   the cells each pad net reaches (subcircuit pins of the extraction: afe_top, adc_top, eeg_bias, eeg_ref, ...)

and puts each pad next to: the outside final spec v1.1 (appendix B: pad, cell, centre, net, direction and setting;
the list of unused pads), our pad table (pad_coordinates.csv), the default CoB board's fingers (board_map.json: GND
and VDD nets), the outside team's provisional board table (CoB_Run2_provisional.md), our top-level CDL (pad instances
and their ties; the CDL calls the ring's DVSS "AVSS"), the PDK's models for what each level of IE, OE, PU, PD, CS, SL
does (Verilog model and liberty: all active high; SL=1 slow slew, CS=1 Schmitt input) and the RTL top's port directions.

Checks per pad (an "issue" is any disagreement): kind, template instance and centre in every source; the signal name in
every source; dvdd/dvss openings on one ring net each; every cell's DVDD/DVSS/VDD/VSS pins on the ring nets; the
bidirectional cells' ties (IE, OE, PU, PD, CS, SL, A) against the CDL and the spec's setting; the core side of every
digital pad on the macro pin of its own name (Y of inputs, A and OE of outputs) with the macro LEF's and the RTL's
direction; no pad net shared by two names, no name on two nets; every used analog pad net reaching its block, every
unused pad net reaching no block; the macro's ten pad pins each reached by exactly one pad pin.

Block pins (--blocks=DIR, our block layouts afe_top, adc_top, eeg_bias, eeg_ref, eeg_testmux): FGS's blocks carry no
labels, ours do. Each label of ours counts where the block's metal on the label's layer in a 6 um window around it is
the same in both layouts (XOR empty), and is probed in FGS's extraction at the block's place. The block pins on every
pad net (and on the Y, A, OE nets of the digital pads) must equal the ports the CDL's instances (XAFE, XADC, XADIG,
XBIAS, XREF, XTM) put on that net, for the names our layouts label; the CDL calls both grounds AVSS, so the AVSS pads'
net and the ring's DVSS are compared as one. A label that is no port of its block must resolve through the CDL to the
pad's net (afe_top's <pin>_P / <pin>_N are the pins of the offset DACs eeg_afe_offdac_p / _n).

Self-test (--selftest, a second extraction): two layout plants (a Metal5 bridge between two unused pads, fingers 38
and 39; a Metal2 bar across the MOSI cell's OE and Y pins, finger 31), six document plants (spec VREFP_PAD and
VREFN_PAD swapped; CDL CS_N pull-up and pull-down swapped; RTL MOSI made an output; board finger 6 made GND; the
outside board table's finger 65 made ELN; the CDL's VCM without the test mux) and, with --blocks, three block plants
(the CDL's eeg_ref pad ports swapped; the test mux's ATP pin moved onto the VCM pad net; the CDL's offset DAC (P)
VCM pin moved to PH): each must give issues (beyond those of the unplanted run) at its own fingers and nowhere else.

usage: gf180/tools/venv310/bin/python -I pad_recheck.py FGS.gds IO_LEF_DIR MACRO.lef CDL SPEC_TXT PAD_CSV \
           BOARD_MAP.json COB_MD RTL.sv OUT.json [--blocks=BLOCK_GDS_DIR] [--selftest]
"""
import copy
import csv
import json
import re
import sys
import time

import klayout.db as kdb

L = dict(m1=(34, 0), via1=(35, 0), m2=(36, 0), via2=(38, 0), m3=(42, 0), via3=(40, 0), m4=(46, 0), via4=(41, 0), m5=(81, 0),
         fuse=(75, 0))
PADL = (37, 0)
LABEL = (81, 10)
LEFL = {"Metal1": "m1", "Metal2": "m2", "Metal3": "m3", "Metal4": "m4", "Metal5": "m5"}
LEFCELL = {"bi": "bi_24t", "asig": "asig_5p0", "dvdd": "dvdd", "dvss": "dvss"}
PADPIN = {"bi": "PAD", "asig": "ASIG5V", "dvdd": "DVDD", "dvss": "DVSS"}
CTRL = ("IE", "OE", "PU", "PD", "CS", "SL", "A")
PADSIG = ("MCLK", "RESET_N", "SCLK", "CS_N", "MOSI", "MISO", "MISO_OE", "DRDY_N", "RAW_DATA", "RAW_CLK")
EXPECT_BLOCK = {"ELP": "afe_top", "ELN": "afe_top", "VREFP": "eeg_ref", "VREFN": "eeg_ref", "VCM": "eeg_bias",
                "ATP": "eeg_testmux", "AVDD": "afe_top", "AVSS": "afe_top"}
CDL_CELL = {"eeg_afe": "afe_top", "eeg_adc": "adc_top", "eeg_adc_dig": "adc_top"}   # schematic cell -> layout cell
CHECK_BLOCKS = ("ELP", "ELN", "VREFP", "VREFN", "VCM", "ATP", "AVDD")   # pad nets whose blocks the CDL names apart
BLOCKS = {"afe_top": "afe_top.gds", "adc_top": "adc_top.gds", "eeg_bias": "eeg_bias.gds", "eeg_ref": "eeg_ref.gds",
          "eeg_testmux": "eeg_testmux.gds"}                    # our block layouts (their pin labels; FGS has none)
LABL = {34: "m1", 36: "m2", 42: "m3", 46: "m4", 81: "m5"}       # label layer (x/10) -> conductor
CDL_X = {"XAFE": "afe_top", "XADC": "adc_top", "XADIG": "adc_top", "XBIAS": "eeg_bias", "XREF": "eeg_ref", "XTM": "eeg_testmux"}
PORT_ALIAS = {("afe_top", "VDD"): "AVDD", ("afe_top", "VSS"): "AVSS"}   # CDL port -> label name in the block layout
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f} s]", *a, flush=True)


def kind_of(name):
    return "dvdd" if ("dvdd" in name or name.startswith("FG2E_b5a0")) else "dvss" if "dvss" in name else \
        "asig" if "asig" in name else "bi" if "bi_" in name else None


def lef_pins(path):
    t = open(path).read()
    pins = {}
    for m in re.finditer(r"^[ \t]*PIN (\S+)[ \t]*$(.*?)^[ \t]*END \1[ \t]*$", t, re.S | re.M):
        name, body = m.group(1), m.group(2)
        d = re.search(r"DIRECTION (\w+)", body)
        rects, layer = [], None
        for ln in body.split("\n"):
            w = ln.split()
            if not w:
                continue
            if w[0] == "LAYER":
                layer = LEFL.get(w[1])
            elif w[0] == "RECT" and layer:
                rects.append((layer,) + tuple(float(v) for v in w[1:5]))
        pins[name] = dict(dir=d.group(1) if d else None, rects=rects)
    n_pin = len(re.findall(r"^[ \t]*PIN \S+[ \t]*$", t, re.M))
    assert len(pins) == n_pin, (path, len(pins), n_pin)
    return pins


# ------------------------------------------------------------------ layout
def extract(ly, top):
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    l2n.threads = 4
    R = {}
    for n, ld in L.items():
        li = ly.find_layer(*ld)
        R[n] = l2n.make_polygon_layer(li, n) if li is not None else l2n.make_layer(n)
    R["via4m"] = R["via4"] - R["fuse"]
    R["via4c"] = R["via4"] & R["fuse"]
    for n in ("via4m", "via4c"):
        l2n.register(R[n], n)
    for n in ("m1", "m2", "m3", "m4", "m5", "fuse"):
        l2n.connect(R[n])
    for a, b in (("m1", "via1"), ("via1", "m2"), ("m2", "via2"), ("via2", "m3"), ("m3", "via3"), ("via3", "m4"),
                 ("m4", "via4m"), ("via4m", "m5"), ("fuse", "via4c"), ("via4c", "m5")):
        l2n.connect(R[a], R[b])
    l2n.extract_netlist()
    return l2n, R


class Prober:
    def __init__(self, l2n, R):
        self.l2n, self.R, self.nets = l2n, R, {}

    def key(self, layer, p):
        path = []
        net = self.l2n.probe_net(self.R[layer], p, path)
        if net is None:
            return None
        if any(s is None for s in path):
            k = (net.circuit().name, net.cluster_id, ("at", round(p.x, 3), round(p.y, 3)))
        else:
            k = (net.circuit().name, net.cluster_id, tuple(s.id() for s in path))
        self.nets[k] = net
        return k

    def blocks(self, k):
        """cells the net reaches below the circuit it lives in (its subcircuit pins)"""
        net = self.nets.get(k)
        if net is None:
            return []
        return sorted({sp.subcircuit().circuit_ref().name for sp in net.each_subcircuit_pin()})


def openings(ly, top):
    li = ly.find_layer(*PADL)
    reg = kdb.Region(top.begin_shapes_rec(li))
    reg.merge()
    out = []
    for p in reg.each():
        b = p.bbox()
        if p.is_box() and abs(b.width() * ly.dbu - 60) < 0.01 and abs(b.height() * ly.dbu - 60) < 0.01:
            out.append(kdb.DBox(b.left * ly.dbu, b.bottom * ly.dbu, b.right * ly.dbu, b.top * ly.dbu))
    return out


def pad_cells(ly, top):
    pr = [i for i in top.each_inst() if i.cell.name == "padring"]
    assert len(pr) == 1, "one padring instance"
    tpr = pr[0].dcplx_trans
    out = []
    for inst in pr[0].cell.each_inst():
        k = kind_of(inst.cell.name)
        if k is None:
            continue
        bb = inst.cell.dbbox()
        assert abs(bb.left) < 0.5 and abs(bb.bottom) < 0.5 and abs(bb.right - 75) < 0.5 and abs(bb.top - 350) < 0.5, (inst.cell.name, bb)
        out.append(dict(kind=k, cell=inst.cell.name, t=tpr * inst.dcplx_trans))
    return out


def side_of(c, die):
    if c.y < 200:
        return "S"
    if c.y > die.top - 200:
        return "N"
    if c.x < 200:
        return "W"
    if c.x > die.right - 200:
        return "E"
    raise ValueError(c)


def finger_order(rows):
    by = {s: [r for r in rows if r["side"] == s] for s in "SENW"}
    order = sorted(by["S"], key=lambda r: r["x"]) + sorted(by["E"], key=lambda r: r["y"]) + \
        sorted(by["N"], key=lambda r: -r["x"]) + sorted(by["W"], key=lambda r: -r["y"])
    for i, r in enumerate(order, 1):
        r["finger"] = i
    return order


def measure(ly, top, iolef, mlef):
    die = top.dbbox()
    l2n, R = extract(ly, top)
    log("extracted")
    pr = Prober(l2n, R)
    ops = openings(ly, top)
    assert len(ops) == 72, len(ops)
    # template labels of the pad ring
    labels = []
    padring = ly.cell("padring")
    tpr = [i for i in top.each_inst() if i.cell.name == "padring"][0].dcplx_trans
    li = ly.find_layer(*LABEL)
    for s in padring.shapes(li).each(kdb.Shapes.STexts):
        p = tpr * kdb.DPoint(s.text.x * ly.dbu, s.text.y * ly.dbu)
        labels.append((s.text.string, p))
    rows = []
    for pc in pad_cells(ly, top):
        t = pc["t"]
        c = t * kdb.DPoint(37.5, 32.0)            # the PAD pin's centre (LEF RECT 7.5 2 67.5 62)
        op = [b for b in ops if b.contains(c)]
        assert len(op) == 1, ("opening", pc["cell"], c)
        oc = op[0].center()
        assert abs(oc.x - c.x) < 0.01 and abs(oc.y - c.y) < 0.01, (pc["cell"], oc, c)
        lab = [n for n, p in labels if op[0].contains(p)]
        pins = {}
        for pin, d in iolef[pc["kind"]].items():
            keys = []
            for (layer, x1, y1, x2, y2) in d["rects"]:
                keys.append(pr.key(layer, t * kdb.DPoint((x1 + x2) / 2, (y1 + y2) / 2)))
            pins[pin] = keys
        rows.append(dict(kind=pc["kind"], cell=pc["cell"], x=round(oc.x, 2), y=round(oc.y, 2), side=side_of(oc, die),
                         label=lab, open_key=pr.key("m5", oc), pins=pins))
    finger_order(rows)
    # the macro
    mi = [i for i in top.each_inst() if i.cell.name == "eeg_digital_top"]
    assert len(mi) == 1
    tm = mi[0].dcplx_trans
    macro = {}
    for pin, d in mlef.items():
        ks = [pr.key(layer, tm * kdb.DPoint((x1 + x2) / 2, (y1 + y2) / 2)) for (layer, x1, y1, x2, y2) in d["rects"][:6]]
        macro[pin] = dict(dir=d["dir"], keys=ks)
    return rows, macro, pr


def majority(keys):
    ks = [k for k in keys if k is not None]
    if not ks:
        return None, 0
    best = max(set(ks), key=ks.count)
    return best, len(set(ks))


def layout_view(rows, macro, pr):
    """per finger: kind, template instance, the pad net's class, the cell's ties and core-side names"""
    dv = {r["open_key"] for r in rows if r["kind"] == "dvdd"}
    ds = {r["open_key"] for r in rows if r["kind"] == "dvss"}
    ring = dict(DVDD=dv.pop() if len(dv) == 1 else None, DVSS=ds.pop() if len(ds) == 1 else None)
    vdd = {majority(r["pins"]["VDD"])[0] for r in rows if "VDD" in r["pins"]}
    vss = {majority(r["pins"]["VSS"])[0] for r in rows if "VSS" in r["pins"]}
    ring["VDD"] = vdd.pop() if len(vdd) == 1 else None
    ring["VSS"] = vss.pop() if len(vss) == 1 else None
    mpin = {}
    for name, d in macro.items():
        k, n = majority(d["keys"])
        if k is not None:
            mpin.setdefault(k, []).append(name)
    padkey = {}
    for r in rows:
        padkey.setdefault(r["open_key"], []).append(r["finger"])

    def val(k):
        if k is None:
            return "no metal"
        if k in (ring["DVDD"], ring["VDD"]):
            return 1
        if k in (ring["DVSS"], ring["VSS"]):
            return 0
        if k in mpin:
            return "/".join(sorted(mpin[k]))
        return "local" if k[0] != "chip_top" else "core:" + ",".join(pr.blocks(k))

    out = []
    for r in rows:
        tl = r["label"][0] if len(r["label"]) == 1 else "?" + "|".join(r["label"])
        v = dict(finger=r["finger"], side=r["side"], x=r["x"], y=r["y"], kind=r["kind"], cell=r["cell"], template=tl)
        supp = {}
        for p in ("DVDD", "DVSS", "VDD", "VSS"):
            if p in r["pins"] and p != PADPIN[r["kind"]]:
                k, n = majority(r["pins"][p])
                supp[p] = ("DVDD" if k == ring["DVDD"] else "DVSS" if k == ring["DVSS"] else "VDD" if k == ring["VDD"]
                           else "VSS" if k == ring["VSS"] else "other") + ("" if n == 1 else f" ({n} nets)")
        v["supplies"] = supp
        ok = r["open_key"]
        v["pad_net_fingers"] = sorted(padkey[ok])
        v["pad_net_blocks"] = pr.blocks(ok)
        v["pad_net_macro"] = sorted(mpin.get(ok, []))
        v["_k"] = dict(pad=ok)
        if r["kind"] == "bi":
            v["ties"] = {p: val(majority(r["pins"][p])[0]) for p in CTRL}
            v["Y"] = val(majority(r["pins"]["Y"])[0])
            v["Y_blocks"] = pr.blocks(majority(r["pins"]["Y"])[0])
            v["A_blocks"] = pr.blocks(majority(r["pins"]["A"])[0])
            v["OE_blocks"] = pr.blocks(majority(r["pins"]["OE"])[0])
            v["_k"].update({p: majority(r["pins"][p])[0] for p in ("Y", "A", "OE")})
        out.append(v)
    return out, ring, mpin


# ------------------------------------------------------------------ documents
def inst_from_template(t):
    m = re.match(r"(analog|bidir)_PAD\[(\d+)\]$", t)
    if m:
        return f"{m.group(1)}[{m.group(2)}]"
    return {"clk_PAD": "clk_pad", "rst_n_PAD": "rst_n_pad"}.get(t, t)


def inst_from_cdl(x):
    m = re.match(r"XPAD_(.+)_(\d+)$", x)
    return f"{m.group(1)}[{m.group(2)}]" if m else x[len("XPAD_"):]


def norm(s):
    if s is None:
        return None
    s = re.sub(r"\s*\((\d+|ring)\)$", "", s.strip())
    if s in ("unused", "未確認", "") or s.startswith("NC_"):
        return None
    return s[:-4] if s.endswith("_PAD") else s


def read_docs(cdl, spec, csvf, board, cob, rtl):
    D = {}
    # CDL
    lines = []
    for ln in open(cdl):
        ln = ln.rstrip("\n")
        if ln.startswith("+") and lines:
            lines[-1] += " " + ln[1:]
        else:
            lines.append(ln)
    hdr = {ln.split()[1]: ln.split()[2:] for ln in lines if ln.split() and ln.split()[0].lower() == ".subckt"}
    sub, inst = None, {}
    for ln in lines:
        w = ln.split()
        if not w:
            continue
        if w[0].lower() == ".subckt":
            sub = w[1]
        elif w[0].lower() == ".ends":
            sub = None
        elif sub == "chip_top" and w[0].startswith("XPAD_") and w[-1] in ["gf180mcu_fd_io__" + c for c in LEFCELL.values()]:
            kind = [k for k, c in LEFCELL.items() if w[-1] == "gf180mcu_fd_io__" + c][0]
            assert len(hdr[w[-1]]) == len(w) - 2, w
            inst[inst_from_cdl(w[0])] = dict(kind=kind, nets=dict(zip(hdr[w[-1]], w[1:-1])))
    assert len(inst) == 72, len(inst)
    D["cdl"] = inst
    cb, sub = {}, None
    for ln in lines:
        w = ln.split()
        if not w:
            continue
        if w[0].lower() == ".subckt":
            sub = w[1]
        elif w[0].lower() == ".ends":
            sub = None
        elif sub == "chip_top" and w[0][0] in "Xx" and not w[0].startswith("XPAD_") and w[-1] in hdr:
            for n in w[1:-1]:
                cb.setdefault(n, set()).add(CDL_CELL.get(w[-1], w[-1]))
    D["cdl_blocks"] = cb
    D["cdl_x"] = []
    for ln in lines:
        w = ln.split()
        if w and w[0] in CDL_X and w[-1] in hdr:
            assert len(hdr[w[-1]]) == len(w) - 2, w[0]
            D["cdl_x"].append((CDL_X[w[0]], dict(zip(hdr[w[-1]], w[1:-1]))))
    assert len(D["cdl_x"]) == len(CDL_X), [c for c, _ in D["cdl_x"]]
    D["cdl_sub"], sub = {}, None
    for ln in lines:
        w = ln.split()
        if not w:
            continue
        if w[0].lower() == ".subckt":
            sub = w[1]
            D["cdl_sub"][sub] = dict(ports=w[2:], insts=[])
        elif w[0].lower() == ".ends":
            sub = None
        elif sub and w[0][0] in "Xx":
            D["cdl_sub"][sub]["insts"].append(w)
    # spec v1.1, appendix B
    sp = {}
    for ln in open(spec, encoding="utf-8"):
        m = re.match(r"^\| (西|北|東|南) (\d+) \| (\S+) \| (\S+) \| \(([\d.]+), ([\d.]+)\) \| (\S+) \| (.+?) \|\s*$", ln)
        if m:
            sp[m.group(3)] = dict(cell=m.group(4), x=float(m.group(5)), y=float(m.group(6)), net=m.group(7), setting=m.group(8))
    t = open(spec, encoding="utf-8").read()
    m = re.search(r"未使用は北\d+箇所（analog\[(\d+)〜(\d+)\]）と南\d+箇所（clk_pad、rst_n_pad、analog\[(\d+)〜(\d+)\]）", t)
    unused = {"clk_pad", "rst_n_pad"} | {f"analog[{i}]" for i in range(int(m.group(1)), int(m.group(2)) + 1)} | \
        {f"analog[{i}]" for i in range(int(m.group(3)), int(m.group(4)) + 1)}
    D["spec"], D["spec_unused"] = sp, unused
    D["spec_macro"] = {mm.group(1): mm.group(2) for mm in re.finditer(r"^\| (\w+) \| (入力|出力) \| 1 \| [^|]*パッドリング", t, re.M)}
    # our pad table
    D["csv"] = {r["inst"]: dict(cell=r["cell"], signal=r["signal"], x=float(r["bond_x_um"]), y=float(r["bond_y_um"]))
                for r in csv.DictReader(open(csvf))}
    # default board (finger, net)
    D["board"] = {r[0]: dict(net=r[2], fn=r[3]) for r in json.load(open(board))}
    # the outside team's provisional board table
    cb = {}
    for ln in open(cob, encoding="utf-8"):
        mm = re.match(r"^\| U102\.(\d+) \| (\w+) \| `([^`]+)` \| [^|]+ \| (\S+) \| (\S+) \|", ln)
        if mm:
            cb[int(mm.group(1))] = dict(side=mm.group(2), net=mm.group(3), signal=mm.group(4))
    D["cob"] = cb
    # RTL top's directions
    src = open(rtl).read()
    hdr_rtl = src[src.find("module eeg_digital_top"):src.find(");", src.find("module eeg_digital_top"))]
    D["rtl"] = {mm.group(2): mm.group(1) for mm in re.finditer(r"\b(input|output)\s+logic\s*(?:\[[^\]]*\]\s*)?(\w+)", hdr_rtl)}
    return D


SETTING_KEYS = dict(PU="引き上げ", PD="引き下げ", CS="シュミット", SL="スルー制限")


def spec_ties(sp_net, setting):
    """the ties of a bidirectional cell that the spec's setting text asks for (None: don't care)"""
    name = norm(sp_net)
    if setting.startswith("入力"):
        t = dict(IE=1, OE=0, A=0, PU=int(SETTING_KEYS["PU"] in setting), PD=int(SETTING_KEYS["PD"] in setting),
                 CS=int(SETTING_KEYS["CS"] in setting), SL=None)
        return t, name, None
    if setting.startswith("出力"):
        oe = "MISO_OE" if "MISO_OE" in setting else 1
        t = dict(IE=0, OE=oe, A=name, PU=0, PD=0, CS=None, SL=int(SETTING_KEYS["SL"] in setting))
        return t, None, name
    raise ValueError(setting)


def compare(view, ring, mpin, macro, D):
    issues = []

    def bad(f, what):
        issues.append((f, what))

    if None in (ring["DVDD"], ring["DVSS"]):
        bad(0, f"ring nets not single: {ring}")
    byinst = {}
    names_on = {}
    for v in view:
        f = v["finger"]
        inst = inst_from_template(v["template"])
        if v["template"] in ("VDD", "VSS"):
            cands = [i for i, c in D["csv"].items() if abs(c["x"] - v["x"]) < 0.5 and abs(c["y"] - v["y"]) < 0.5]
            inst = cands[0] if len(cands) == 1 else "?"
            if (v["template"] == "VDD") != (v["kind"] == "dvdd"):
                bad(f, f"template label {v['template']} on a {v['kind']} cell")
        v["inst"] = inst
        byinst[inst] = v
        # our table
        c = D["csv"].get(inst)
        if c is None:
            bad(f, f"{inst} not in our pad table")
            continue
        if abs(c["x"] - v["x"]) > 0.5 or abs(c["y"] - v["y"]) > 0.5:
            bad(f, f"our table puts {inst} at ({c['x']}, {c['y']}), the layout at ({v['x']}, {v['y']})")
        if LEFCELL[v["kind"]] != c["cell"].replace("gf180mcu_fd_io__", ""):
            bad(f, f"our table: cell {c['cell']}, layout {v['kind']}")
        sig = norm(c["signal"])
        if v["kind"] == "dvdd":
            sig_l = "DVDD"
        elif v["kind"] == "dvss":
            sig_l = "DVSS"
        else:
            sig_l = sig
        v["signal"] = sig_l
        if sig_l is not None:
            names_on.setdefault(sig_l, set()).add(tuple(v["pad_net_fingers"]))
        # the spec
        s = D["spec"].get(inst)
        if inst in D["spec_unused"]:
            if s is not None:
                bad(f, f"spec lists {inst} both as used and unused")
            if sig is not None:
                bad(f, f"spec: {inst} unused, our table: {sig}")
        elif s is None:
            bad(f, f"spec has no row for {inst}")
        else:
            if abs(s["x"] - v["x"]) > 0.5 or abs(s["y"] - v["y"]) > 0.5:
                bad(f, f"spec centre ({s['x']}, {s['y']}) vs layout ({v['x']}, {v['y']})")
            if s["cell"] != LEFCELL[v["kind"]]:
                bad(f, f"spec cell {s['cell']} vs layout {v['kind']}")
            if norm(s["net"]) != sig_l:
                bad(f, f"spec net {s['net']} vs our table / layout {sig_l}")
        # the CDL
        k = D["cdl"].get(inst)
        if k is None:
            bad(f, f"CDL has no instance for {inst}")
        else:
            if k["kind"] != v["kind"]:
                bad(f, f"CDL cell {k['kind']} vs layout {v['kind']}")
            pn = k["nets"][PADPIN[v["kind"]]]
            pn = "DVSS" if v["kind"] == "dvss" and pn == "AVSS" else pn
            if norm(pn) != sig_l:
                bad(f, f"CDL pad net {pn} vs {sig_l}")
            if v["kind"] == "bi":
                cv = {p: (1 if k["nets"][p] == "DVDD" else 0 if k["nets"][p] == "AVSS" else k["nets"][p]) for p in CTRL}
                for p in CTRL:
                    if cv[p] != v["ties"][p]:
                        bad(f, f"{p}: CDL {cv[p]}, layout {v['ties'][p]}")
        # boards
        b = D["board"].get(f)
        if b is None or ((b["net"] == "GND") != (v["kind"] == "dvss")) or (("VDD" in b["fn"]) != (v["kind"] == "dvdd")):
            bad(f, f"default board finger {f}: {b} vs {v['kind']}")
        cb = D["cob"].get(f)
        if cb is None or norm(cb["signal"]) != sig_l:
            bad(f, f"outside board table finger {f}: {cb and cb['signal']} vs {sig_l}")
        # supplies of the cell
        exp = dict(DVDD="DVDD", DVSS="DVSS", VDD=("VDD", "DVDD"), VSS=("VSS", "DVSS"))
        for p, cls in v["supplies"].items():
            if cls not in (exp[p] if isinstance(exp[p], tuple) else (exp[p],)):
                bad(f, f"cell pin {p} on {cls}")
        if v["kind"] == "dvdd" and v["pad_net_fingers"] != sorted(x["finger"] for x in view if x["kind"] == "dvdd"):
            bad(f, "dvdd opening not on the one DVDD ring net")
        if v["kind"] == "dvss" and v["pad_net_fingers"] != sorted(x["finger"] for x in view if x["kind"] == "dvss"):
            bad(f, "dvss opening not on the one DVSS ring net")
        # analog pads
        if v["kind"] == "asig":
            if sig_l is None:
                if v["pad_net_fingers"] != [f] or [x for x in v["pad_net_blocks"] if x not in ("padring", v["cell"])] or v["pad_net_macro"]:
                    bad(f, f"unused pad net reaches {v['pad_net_fingers']} {v['pad_net_blocks']} {v['pad_net_macro']}")
            else:
                want = EXPECT_BLOCK.get(sig_l)
                if want and want not in v["pad_net_blocks"]:
                    bad(f, f"{sig_l} pad net does not reach {want}: {v['pad_net_blocks']}")
                if v["pad_net_macro"]:
                    bad(f, f"analog pad net on macro pins {v['pad_net_macro']}")
                if sig_l in CHECK_BLOCKS:
                    lay = set(v["pad_net_blocks"]) - {"padring", "chip_decap"}
                    sch = D["cdl_blocks"].get(k["nets"]["ASIG5V"] if k else None, set())
                    if lay != sch:
                        bad(f, f"{sig_l}: blocks in the layout {sorted(lay)}, in the CDL {sorted(sch)}")
        # digital pads
        if v["kind"] == "bi":
            if s is None:
                continue
            want, yname, aname = spec_ties(s["net"], s["setting"])
            for p, w in want.items():
                if w is not None and v["ties"][p] != w:
                    bad(f, f"{p}: spec asks {w}, layout {v['ties'][p]}")
            if yname is not None:
                if v["Y"] != yname:
                    bad(f, f"Y reaches {v['Y']}, the spec's input is {yname}")
                if macro.get(yname, {}).get("dir") != "INPUT" or D["rtl"].get(yname) != "input" or D["spec_macro"].get(yname) != "入力":
                    bad(f, f"{yname}: macro LEF {macro.get(yname, {}).get('dir')}, RTL {D['rtl'].get(yname)}, spec {D['spec_macro'].get(yname)}")
            else:
                if v["Y"] not in ("local", "no metal"):
                    bad(f, f"output pad's Y reaches {v['Y']}")
            for pin, nm in (("Y", yname), ("A", aname), ("OE", v["ties"]["OE"])):
                if isinstance(nm, str):
                    lay = set(v[pin + "_blocks"]) - {"padring"}
                    sch = D["cdl_blocks"].get(nm, set())
                    if lay != sch:
                        bad(f, f"{pin} net {nm}: blocks in the layout {sorted(lay)}, in the CDL {sorted(sch)}")
            for nm in [x for x in (aname, v["ties"]["OE"]) if isinstance(x, str)]:
                if macro.get(nm, {}).get("dir") != "OUTPUT" or D["rtl"].get(nm) != "output" or D["spec_macro"].get(nm) != "出力":
                    bad(f, f"{nm}: macro LEF {macro.get(nm, {}).get('dir')}, RTL {D['rtl'].get(nm)}, spec {D['spec_macro'].get(nm)}")
    # names and nets
    for nm, nets in names_on.items():
        if len(nets) != 1:
            bad(min(min(n) for n in nets), f"{nm} on {len(nets)} nets: {sorted(nets)}")
    for v in view:
        names = {x["signal"] for x in view if x["finger"] in v["pad_net_fingers"]}
        if len(names) > 1:
            bad(v["finger"], f"one net under names {sorted(map(str, names))}")
    # the macro's pad pins
    used = {}
    for v in view:
        if v["kind"] == "bi":
            for p in ("A", "OE"):
                if isinstance(v["ties"][p], str):
                    used.setdefault(v["ties"][p], []).append(v["finger"])
            if v["Y"] not in ("local", "no metal") and not isinstance(v["Y"], int):
                used.setdefault(v["Y"], []).append(v["finger"])
    for nm in PADSIG:
        if len(used.get(nm, [])) != 1:
            bad(0, f"macro pin {nm} reached by pad pins at fingers {used.get(nm, [])}")
    for nm in used:
        if nm not in PADSIG:
            bad(used[nm][0], f"pad pin on macro pin {nm}")
    return issues


# ------------------------------------------------------------------ block pins
def block_pins(ly, top, pr, bdir):
    """the pin labels of our block layouts, put on FGS's blocks: a label counts only where the block's metal in a 6 um
    window around it is the same in both layouts (XOR empty); returns net key -> {"cell:name"}"""
    out, labels, stats = {}, {}, {}
    for cell, fn in BLOCKS.items():
        inst = [i for i in top.each_inst() if i.cell.name == cell]
        assert len(inst) == 1, cell
        t, fcell = inst[0].dcplx_trans, inst[0].cell
        bl = kdb.Layout()
        bl.read(f"{bdir}/{fn}")
        bc = bl.cell(cell)
        assert bc is not None and abs(bl.dbu - ly.dbu) < 1e-12, (cell, bl.dbu)
        st = dict(labels=0, same=0, xor_differs=[], no_metal=[], no_net=[])
        names = set()
        for li in bl.layer_indexes():
            info = bl.get_info(li)
            if info.datatype != 10 or info.layer not in LABL:
                continue
            bli, fli = bl.find_layer(info.layer, 0), ly.find_layer(info.layer, 0)
            for sh in bc.shapes(li).each(kdb.Shapes.STexts):
                st["labels"] += 1
                x, y = sh.text.x, sh.text.y
                wb = kdb.Box(x - 3000, y - 3000, x + 3000, y + 3000)
                ra = kdb.Region(bc.begin_shapes_rec_touching(bli, wb)) & kdb.Region(wb) if bli is not None else kdb.Region()
                rb = kdb.Region(fcell.begin_shapes_rec_touching(fli, wb)) & kdb.Region(wb)
                if not (ra ^ rb).is_empty():
                    st["xor_differs"].append(sh.text.string)
                    continue
                if not ra.interacting(kdb.Region(kdb.Box(x - 1, y - 1, x + 1, y + 1))).count():
                    st["no_metal"].append(sh.text.string)
                    continue
                k = pr.key(LABL[info.layer], t * kdb.DPoint(x * ly.dbu, y * ly.dbu))
                if k is None:
                    st["no_net"].append(sh.text.string)
                    continue
                st["same"] += 1
                out.setdefault(k, set()).add(f"{cell}:{sh.text.string}")
                names.add(sh.text.string)
        labels[cell] = names
        stats[cell] = st
    return out, labels, stats


def resolve_internal(cell, name, D):
    """the top-level CDL net of a block label that is no port of the block (None: not resolved). afe_top labels its
    offset DACs' pins <pin>_P / <pin>_N (eeg_afe_offdac_p / _n): follow them down the CDL and back up"""
    m = re.match(r"(.+)_(P|N)$", name)
    if cell != "afe_top" or not m:
        return None
    base, side = m.groups()
    mm = re.match(r"OF(M|EN)(\d+)$", base)
    port = {"VCM": "VCM", "OFS": "S", "OFPH": "PH"}.get(base) or (mm.group(1) + mm.group(2) if mm else None)
    off = D["cdl_sub"]["eeg_afe_offdac"]
    inst = [w for w in off["insts"] if w[0] == ("XOP" if side == "P" else "XON")][0]
    n1 = dict(zip(D["cdl_sub"][inst[-1]]["ports"], inst[1:-1])).get(port)
    xoff = [w for w in D["cdl_sub"]["eeg_afe"]["insts"] if w[-1] == "eeg_afe_offdac"][0]
    n2 = dict(zip(off["ports"], xoff[1:-1])).get(n1)
    return dict([x for x in D["cdl_x"] if x[0] == "afe_top"][0][1]).get(n2)


def block_check(view, bp, labels, D):
    """the block pins on each pad net against the CDL's instance ports (only names our block layouts label); labels
    that are no port of their block must resolve through the CDL to the same top-level net"""
    req, ports_of = {}, {}
    for cell, ports in D["cdl_x"]:
        for p, n in ports.items():
            nm = PORT_ALIAS.get((cell, p), p)
            ports_of.setdefault(cell, set()).add(nm)
            if nm in labels[cell]:
                req.setdefault(n, set()).add(f"{cell}:{nm}")
    issues, resolved = [], []
    gnd = set()

    def split(got, net, f):
        out = set()
        for x in got:
            cell, nm = x.split(":", 1)
            if nm in ports_of[cell]:
                out.add(x)
            else:
                r = resolve_internal(cell, nm, D)
                resolved.append((f, x, r))
                if r != net:
                    issues.append((f, f"label {x} (no port of {cell}) on the {net} net; the CDL puts it on {r}"))
        return out
    for v in view:
        k = D["cdl"].get(v["inst"])
        if v["kind"] in ("asig", "dvdd"):
            if v["signal"] is None:
                if bp.get(v["_k"]["pad"]):
                    issues.append((v["finger"], f"unused pad net on block pins {sorted(bp[v['_k']['pad']])}"))
                continue
            name = k["nets"][PADPIN[v["kind"]]]
            got = split(bp.get(v["_k"]["pad"], set()), name, v["finger"])
            if name == "AVSS":
                gnd |= got
                continue
            if got != req.get(name, set()):
                issues.append((v["finger"], f"{name}: block pins in the layout {sorted(got)}, CDL {sorted(req.get(name, set()))}"))
        elif v["kind"] == "dvss":
            gnd |= split(bp.get(v["_k"]["pad"], set()), "AVSS", v["finger"])
        elif v["kind"] == "bi":
            for pin in ("Y", "A", "OE"):
                nm = v["ties"][pin] if pin != "Y" else v["Y"]
                if isinstance(nm, str) and nm not in ("local", "no metal") and not nm.startswith("core:"):
                    got = split(bp.get(v["_k"][pin], set()), nm, v["finger"])
                    if got != req.get(nm, set()):
                        issues.append((v["finger"], f"{pin} net {nm}: block pins {sorted(got)}, CDL {sorted(req.get(nm, set()))}"))
    # the CDL calls both grounds AVSS (the ring's DVSS and the AVSS pads): compare their union
    if gnd != req.get("AVSS", set()):
        f0 = min(v["finger"] for v in view if v["kind"] == "dvss" or v["signal"] == "AVSS")
        issues.append((f0, f"grounds: block pins {sorted(gnd)}, CDL AVSS {sorted(req.get('AVSS', set()))}"))
    return issues, dict(req=req, resolved=sorted(set(resolved), key=str))


# ------------------------------------------------------------------ main
def main(a):
    gds, lefdir, mlef_path, cdl, spec, csvf, board, cob, rtl, out = a[:10]
    selftest = "--selftest" in a
    bdir = next((x.split("=", 1)[1] for x in a if x.startswith("--blocks=")), None)
    iolef = {k: lef_pins(f"{lefdir}/gf180mcu_fd_io__{c}.lef") for k, c in LEFCELL.items()}
    mlef = lef_pins(mlef_path)
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.cell("chip_top")
    log("read", gds)
    rows, macro, pr = measure(ly, top, iolef, mlef)
    view, ring, mpin = layout_view(rows, macro, pr)
    D = read_docs(cdl, spec, csvf, board, cob, rtl)
    issues = compare(view, ring, mpin, macro, D)
    bres = None
    if bdir:
        bp, blabels, bstats = block_pins(ly, top, pr, bdir)
        biss, breq = block_check(view, bp, blabels, D)
        issues += biss
        for v in view:
            v["block_pins"] = sorted(bp.get(v["_k"]["pad"], set()))
            if v["kind"] == "bi":
                v["block_pins_core"] = {p: sorted(bp.get(v["_k"][p], set())) for p in ("Y", "A", "OE")}
        bres = dict(stats=bstats, required={n: sorted(x) for n, x in breq["req"].items()}, resolved=breq["resolved"])
        print("block labels resolved through the CDL:", breq["resolved"])
        print("block labels:", {c: (s["labels"], s["same"], len(s["xor_differs"]), len(s["no_metal"]), len(s["no_net"])) for c, s in bstats.items()})
    for v in sorted(view, key=lambda v: v["finger"]):
        extra = ""
        if v["kind"] == "bi":
            extra = " ties " + " ".join(f"{p}={v['ties'][p]}" for p in CTRL) + f" Y={v['Y']} Y_blocks={v['Y_blocks']}"
        print(f"{v['finger']:2d} {v['side']} ({v['x']:7.1f},{v['y']:7.1f}) {v['kind']:4s} {v['template']:15s} {v['inst']:13s} "
              f"{str(v['signal']):10s} net_fingers={v['pad_net_fingers']} blocks={v['pad_net_blocks']} sup={v['supplies']}{extra}"
              + (f" block_pins={v['block_pins']}" + (f" core={v['block_pins_core']}" if v['kind'] == 'bi' else "") if bdir else ""))
    mac_sup = {p: ("DVDD" if majority(macro[p]["keys"])[0] == ring["DVDD"] else "DVSS" if majority(macro[p]["keys"])[0] == ring["DVSS"]
                   else "other:" + ",".join(pr.blocks(majority(macro[p]["keys"])[0])) + f" pads {[v['finger'] for v in view if v['pad_net_fingers'] and majority(macro[p]['keys'])[0] == [r for r in rows if r['finger'] == v['finger']][0]['open_key']]}")
               for p in ("VDD", "VSS")}
    print("ring: VDD rail is the DVDD ring:", ring["VDD"] == ring["DVDD"], "| VSS rail is the DVSS ring:", ring["VSS"] == ring["DVSS"])
    print("macro supplies:", mac_sup)
    print("issues:", len(issues))
    for f, w in issues:
        print("  ", f, w)
    res = dict(view=view, ring_vdd_is_dvdd=ring["VDD"] == ring["DVDD"], ring_vss_is_dvss=ring["VSS"] == ring["DVSS"],
               macro_supplies=mac_sup, issues=issues, blocks=bres,
               boxes={i.cell.name: [round(v, 2) for v in (i.dbbox().left, i.dbbox().bottom, i.dbbox().right, i.dbbox().top)]
                      for i in top.each_inst() if i.cell.name in tuple(BLOCKS) + ("eeg_digital_top",)},
               die=[round(v, 2) for v in (top.dbbox().left, top.dbbox().bottom, top.dbbox().right, top.dbbox().top)])
    if selftest:
        res["selftest"] = run_selftest(ly, top, iolef, mlef, view, ring, mpin, macro, D, rows,
                                       (bp, blabels) if bdir else None, issues)
        print("self-test:", res["selftest"])
    for v in view:
        v.pop("_k", None)
    json.dump(res, open(out, "w"), indent=1, default=str)
    log("wrote", out)
    if issues or (selftest and not res["selftest"]["ok"]):
        sys.exit(1)


def run_selftest(ly, top, iolef, mlef, view, ring, mpin, macro, D, rows, blk=None, base=()):
    """each plant must give issues (beyond those of the unplanted run) at its own fingers and nowhere else"""
    st = {}
    b0 = {(f, w) for f, w in base}
    fingers_of = lambda iss: sorted({f for f, w in iss if (f, w) not in b0})
    fl0 = {v["inst"]: v["finger"] for v in view}
    if blk is not None:
        bp, blabels = blk
        Db = copy.deepcopy(D)
        for cell, ports in Db["cdl_x"]:
            if cell == "eeg_ref":
                ports["VREFP_PAD"], ports["VREFN_PAD"] = ports["VREFN_PAD"], ports["VREFP_PAD"]
        got = fingers_of(block_check(view, bp, blabels, Db)[0])
        want = sorted([fl0["analog[10]"], fl0["analog[11]"]])
        st["CDL eeg_ref pads swapped"] = dict(fingers=got, want=want, ok=got == want)
        bp2 = copy.deepcopy(bp)
        ka = [v["_k"]["pad"] for v in view if v["inst"] == "analog[8]"][0]
        kv = [v["_k"]["pad"] for v in view if v["inst"] == "analog[9]"][0]
        bp2[ka].discard("eeg_testmux:ATP")
        bp2[kv].add("eeg_testmux:ATP")
        got = fingers_of(block_check(view, bp2, blabels, D)[0])
        want = sorted([fl0["analog[8]"], fl0["analog[9]"]])
        st["test mux ATP pin on the VCM pad net"] = dict(fingers=got, want=want, ok=got == want)
        Dc = copy.deepcopy(D)
        xop = [w for w in Dc["cdl_sub"]["eeg_afe_offdac"]["insts"] if w[0] == "XOP"][0]
        assert xop[2] == "VCM", xop[:4]
        xop[2] = "PH"
        got = fingers_of(block_check(view, bp, blabels, Dc)[0])
        want = [fl0["analog[9]"]]
        st["CDL offset DAC (P) VCM pin moved to PH"] = dict(fingers=got, want=want, ok=got == want)
    # document plants
    D1 = copy.deepcopy(D)
    D1["spec"]["analog[10]"]["net"], D1["spec"]["analog[11]"]["net"] = D1["spec"]["analog[11]"]["net"], D1["spec"]["analog[10]"]["net"]
    D2 = copy.deepcopy(D)
    n = D2["cdl"]["bidir[3]"]["nets"]
    n["PU"], n["PD"] = n["PD"], n["PU"]
    D3 = copy.deepcopy(D)
    D3["rtl"]["MOSI"] = "output"
    D4 = copy.deepcopy(D)
    D4["board"][6]["net"] = "GND"
    D5 = copy.deepcopy(D)
    D5["cob"][65]["signal"] = "ELN"
    D6 = copy.deepcopy(D)
    D6["cdl_blocks"]["VCM"].discard("eeg_testmux")
    fl = {v["inst"]: v["finger"] for v in view}
    for name, Dx, want in (("spec VREFP/VREFN swapped", D1, [fl["analog[10]"], fl["analog[11]"]]),
                           ("CDL CS_N pull swapped", D2, [fl["bidir[3]"]]), ("RTL MOSI output", D3, [fl["bidir[4]"]]),
                           ("board finger 6 GND", D4, [6]), ("outside table finger 65 ELN", D5, [65]),
                           ("CDL VCM without the test mux", D6, [fl["analog[9]"]])):
        got = fingers_of(compare(copy.deepcopy(view), ring, mpin, macro, Dx))
        st[name] = dict(fingers=got, want=sorted(want), ok=got == sorted(want))
    # layout plants
    dbu = ly.dbu
    byf = {r["finger"]: r for r in rows}
    t38, t39, t31 = byf[38], byf[39], byf[31]
    li5 = ly.find_layer(*L["m5"])
    li2 = ly.find_layer(*L["m2"])
    a, b = kdb.DPoint(t38["x"], t38["y"]), kdb.DPoint(t39["x"], t39["y"])
    box5 = kdb.DBox(min(a.x, b.x), a.y - 10, max(a.x, b.x), a.y + 10)
    top.shapes(li5).insert(kdb.Box(round(box5.left / dbu), round(box5.bottom / dbu), round(box5.right / dbu), round(box5.top / dbu)))
    pcs = [pc for pc in pad_cells(ly, top) if abs((pc["t"] * kdb.DPoint(37.5, 32)).x - t31["x"]) < 0.01 and abs((pc["t"] * kdb.DPoint(37.5, 32)).y - t31["y"]) < 0.01]
    assert len(pcs) == 1
    bar = kdb.DBox(70.13, 345.0, 71.24, 349.5).transformed(pcs[0]["t"])
    top.shapes(li2).insert(kdb.Box(round(bar.left / dbu), round(bar.bottom / dbu), round(bar.right / dbu), round(bar.top / dbu)))
    log("self-test: plants placed, extracting again")
    rows2, macro2, pr2 = measure(ly, top, iolef, mlef)
    view2, ring2, mpin2 = layout_view(rows2, macro2, pr2)
    iss = compare(view2, ring2, mpin2, macro2, D)
    got = fingers_of(iss)
    st["layout plants (bridge 38-39, MOSI OE-Y bar 31)"] = dict(fingers=got, want=[0, 31, 38, 39], issues=iss,
                                                                 ok=got == [0, 31, 38, 39])
    st["ok"] = all(x["ok"] for x in st.values() if isinstance(x, dict))
    return st


if __name__ == "__main__":
    main(sys.argv[1:])
