#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): ESD discharge paths between the bonded pads, from the extracted netlists.

The question is the topology, not a level: for every ordered pair of pads (a positive zap on A, B grounded), is there
a path made of protection elements only, and what is it made of? No HBM or CDM voltage, no transient, no voltage
build-up along the rails is computed here.

Inputs
  DUMP.cir    the flat layout netlist KLayout's LVS deck writes before its compare (run_lvs_k309_retry.sh), read with
              netlist_same.read(): every device has a position. The deck does not extract the n+/p-substrate diodes
              (diode_nd2ps_06v0) of the PDK's IO cells, so this netlist holds only the upper ESD diodes.
  MAGIC.spice the flat netlist Magic extracts from the same GDS for the Netgen LVS (run_netgen.sh): it holds both
              diode kinds, finger by finger, on the top-level net names. All diodes are taken from this file; the
              upper diodes are cross-checked against DUMP.cir (same area per pad net).
  PADS.json   the 72 pad cells (pad_order.py: side, centre, kind), BOARD_MAP.json their signals (board_map.py).
  CONNECT.log (optional) prep.py's supply check on the GDS: the pad groups per metal net.

Both extractions (and our LVS schematic) hold ONE ground net, named AVSS: the pad ring's DVSS and the analog AVSS are
separate nets in metal and meet through the p-substrate only. The graph splits it again:
  DVSS  the pad ring's ground (every device inside the ring band, the anode of every n+/p-sub diode of the IO cells)
  AVSS  the pad net of the three AVSS pads (analog pad cells) and the analog core's ground
  one link "substrate" between them (no metal, no diode; its resistance is not computed and is counted separately).

Elements (edges, in the direction a positive current can take)
  ring   forward ESD diodes of the pad cells (Magic), the junctions of the bidirectional pads' output drivers
         (pfet_06v0_dss: pad -> n-well on DVDD; nfet_06v0_dss: DVSS -> pad), the RC-triggered power clamps
         (nfet_06v0, W = 4000 um, between DVDD and DVSS, gate on the trigger: DVDD -> DVSS when it turns on, and its
         drain junction DVSS -> DVDD)
  sub    the substrate link DVSS <-> AVSS
  core   not protection elements, but junctions that conduct in the same direction: the source/drain junctions of
         core MOS on a pad net or one resistor behind it (pad -> its n-well; ground -> pad; a resistor is followed
         only up to RES_MAX_OHM), and the n-well/substrate junctions of the two supplies (AVSS -> AVDD, DVSS -> DVDD)

Three searches per ordered pair (fewest clamps, then fewest diodes): "ring" (ring elements, metal only), "sub" (ring
elements and the substrate link), "all" (with the core junctions). A pair without a "ring"/"sub" path is a finding;
a pair whose "all" path is shorter than or as short as its "sub" path and uses a core junction is listed: there the
core conducts before, or together with, the pad ring.

Also written: gates of core MOS on pad nets (directly, and one resistor behind, with the secondary diodes there), nets
that cross between the AVDD and the DVDD domain (source/drain of one domain, gates of the other), MOS channels that
bridge two pad nets, what lies directly between two supplies, the distance of each pad to the nearest clamp along the
ring, and self-tests (removed clamps, a removed upper diode, the lower diodes removed, a pad without a lower diode,
two control pairs).

A net one resistor behind a pad is written "behind <pad>", so that a result holds no net numbers of the extraction
and two results (FGS, r15) can be compared section by section.

usage: gf180/tools/venv310/bin/python -I esd_paths.py DUMP.cir MAGIC.spice PADS.json BOARD_MAP.json OUT.json [CONNECT.log]
       gf180/tools/venv310/bin/python -I esd_paths.py same A.json B.json      (are two results the same? "inputs" left out)
"""
import heapq
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import erc_netlist as erc  # noqa: E402
import netlist_same as ns  # noqa: E402

RING_UM = 376.0            # IO cells: 350 um deep, 26 um from the die edge
HALF_CELL = 37.6           # half the width of an IO cell (75 um)
CLAMP_W = 1000.0           # a clamp is an nfet_06v0 wider than this between DVDD and the ring ground
RES_MAX_OHM = 1000.0       # a resistor on a pad net is followed only below this value (a 100 kohm divider carries no discharge)
UNITS = {"": 1.0, "U": 1.0, "P": 1.0, "u": 1.0, "p": 1.0, "n": 1e3, "N": 1e3, "m": 1e3, "M": 1e3, "f": 1e-3, "F": 1e-3}


def par(s):
    """'L=0.7U W=4000U AS=1076P' -> {'L': 0.7, 'W': 4000.0, 'AS': 1076.0} (um, um2)"""
    out = {}
    for x in s.split():
        if "=" in x:
            k, v = x.split("=", 1)
            m = re.fullmatch(r"([-+\d.eE]+?)([A-Za-z]?)", v)
            if m:
                out[k.upper()] = float(m.group(1)) * UNITS[m.group(2)]
    return out


def magic_area_um2(s):
    m = re.fullmatch(r"([-+\d.eE]+?)([a-z]?)", s)
    return float(m.group(1)) * {"": 1e12, "p": 1.0, "n": 1e3, "u": 1e6, "f": 1e-3}[m.group(2)]


def read_magic(path):
    """-> diodes [(anode, cathode, model, area_um2)], resistors [(model, net a, net b)]"""
    lines = []
    for ln in open(path):
        ln = ln.rstrip("\n")
        if ln.startswith("+"):
            lines[-1] += " " + ln[1:].strip()
        else:
            lines.append(ln)
    diodes, res = [], []
    for ln in lines:
        if ln[:1] == "D":
            t = ln.split()
            p = dict(x.split("=") for x in t[4:])
            diodes.append((t[1], t[2], t[3], magic_area_um2(p["area"])))
        elif ln[:1] == "X":
            toks = [x for x in ln.split()[1:] if "=" not in x]
            if toks[-1].startswith("ppolyf"):
                res.append((toks[-1], toks[0], toks[1]))
    return diodes, res


def pad_table(pads, board):
    """The 72 pads in finger order with their graph node; board_map.py's order (S west to east, E south to north,
    N east to west, W north to south)."""
    order = sorted([p for p in pads if p["side"] == "S"], key=lambda p: p["x"]) + \
        sorted([p for p in pads if p["side"] == "E"], key=lambda p: p["y"]) + \
        sorted([p for p in pads if p["side"] == "N"], key=lambda p: -p["x"]) + \
        sorted([p for p in pads if p["side"] == "W"], key=lambda p: -p["y"])
    assert len(order) == len(board) == 72
    out = []
    for p, b in zip(order, board):
        finger, side, _, _, kind, sig, inst = b[:7]
        assert (side, kind) == (p["side"], p["kind"]), (b, p)
        s = sig.split(" (")[0]
        if s == "unused":
            node = "NC_" + inst.replace("[", "_").replace("]", "")
        elif kind == "bi":
            node = s + "_PAD"
        elif s in ("VREFP", "VREFN"):
            node = s + "_PAD"
        else:
            node = s                                  # DVDD, DVSS, AVDD, AVSS, ELP, ELN, VCM, ATP
        out.append(dict(finger=finger, side=side, x=p["x"], y=p["y"], kind=kind, signal=sig, inst=inst, node=node))
    return out


def pad_class(node):
    if node in ("DVDD", "DVSS", "AVDD", "AVSS"):
        return node
    if node.startswith("NC_"):
        return "unused"
    if node in ("ELP", "ELN"):
        return "electrode input"
    if node in ("VCM", "ATP", "VREFP_PAD", "VREFN_PAD"):
        return "other analog"
    return "digital"


class Chip:
    """The netlists as a graph of elements."""

    def __init__(self, pins, devs, magic, pads):
        self.pins, self.devs, self.pads = pins, devs, pads
        self.magic_diodes, self.magic_res = magic
        self.pin_of = {}
        for nm, net in pins:
            self.pin_of.setdefault(net, nm)
        self.net = dict(pins)
        self.G, self.DVDD, self.AVDD = self.net["AVSS"], self.net["DVDD"], self.net["AVDD"]
        self.W = max(p["x"] for p in pads if p["side"] == "E") + min(p["y"] for p in pads if p["side"] == "S")
        self.H = max(p["y"] for p in pads if p["side"] == "N") + min(p["x"] for p in pads if p["side"] == "W")
        self.conn = defaultdict(list)
        for key, (kind, model, nets, _) in devs.items():
            terms = {"M": "DGSB", "D": "AK"}.get(kind, "12W")
            for t, n in zip(terms, nets):
                self.conn[n].append((key, kind, model, t))
        self.pad_nodes = sorted({p["node"] for p in pads})
        # a net one resistor behind a signal pad is named after that pad (the smallest resistor decides), so that the
        # result does not carry the extraction's net numbers
        best = {}
        for pad in self.pad_nodes:
            if pad in self.net and pad not in ("DVDD", "AVDD", "AVSS"):
                for key, kind, model, t in self.conn[self.net[pad]]:
                    if kind == "R" and t in "12":
                        o = self._other(key, self.net[pad])
                        ohm = float(devs[key][3].split()[0])
                        if o not in self.pin_of and (o not in best or (ohm, pad) < best[o]):
                            best[o] = (ohm, pad)
        self.alias = {o: f"behind {pad}" for o, (ohm, pad) in best.items()}
        self._domains()

    # --- places -------------------------------------------------------------------------------------------------
    def xy(self, key):
        return float(key[1]), float(key[2])

    def in_ring(self, key):
        x, y = self.xy(key)
        return x < RING_UM or x > self.W - RING_UM or y < RING_UM or y > self.H - RING_UM

    def cell_of(self, key):
        """-> ('cor', name) | ('pad', index) | ('ring', None) for a device in the ring band"""
        x, y = self.xy(key)
        cx, cy = x < RING_UM or x > self.W - RING_UM, y < RING_UM or y > self.H - RING_UM
        if cx and cy:
            return "cor", ("S" if y < RING_UM else "N") + ("W" if x < RING_UM else "E")
        for i, p in enumerate(self.pads):
            if p["side"] in "NS":
                if cy and (p["side"] == "S") == (y < RING_UM) and abs(x - p["x"]) <= HALF_CELL:
                    return "pad", i
            elif cx and (p["side"] == "W") == (x < RING_UM) and abs(y - p["y"]) <= HALF_CELL:
                return "pad", i
        return "ring", None

    def _domains(self):
        """Every MOS gets the supply of the nearest PMOS whose n-well is AVDD or DVDD ('A' or 'D'); a PMOS in such a
        well has its own. Devices in the ring band are 'D'."""
        from scipy.spatial import cKDTree
        pts, lab = [], []
        for key, (kind, model, nets, _) in self.devs.items():
            if kind == "M" and model.startswith("pfet") and nets[3] in (self.AVDD, self.DVDD):
                pts.append(self.xy(key))
                lab.append("A" if nets[3] == self.AVDD else "D")
        tree = cKDTree(pts)
        keys = [k for k, v in self.devs.items() if v[0] == "M"]
        dist, idx = tree.query([self.xy(k) for k in keys])
        self.domain, far = {}, 0.0
        for k, d, i in zip(keys, dist, idx):
            self.domain[k] = "D" if self.in_ring(k) else lab[i]
            if not self.in_ring(k):
                far = max(far, float(d))
        self.domain_stats = dict(labelled_pmos=dict(Counter(lab)), mos=dict(Counter(self.domain.values())),
                                 largest_distance_to_a_labelled_pmos_um=round(far, 2))

    # --- names --------------------------------------------------------------------------------------------------
    def name(self, net):
        return self.pin_of.get(net) or self.alias.get(net) or "n" + net

    def node(self, net, key=None, pad_terminal=False):
        """Graph node of a net of DUMP.cir as seen from device `key`: the ground splits into DVSS and AVSS."""
        if net == self.G:
            if pad_terminal:
                return "AVSS"
            if key is None or self.in_ring(key):
                return "DVSS"
            return "AVSS" if self.domain.get(key, "A") == "A" else "DVSS"
        return self.name(net)

    # --- elements -----------------------------------------------------------------------------------------------
    def elements(self):
        """-> list of dict(a, b, kind, where, what, ...); kind: diode | clamp | sub | res"""
        el, info = [], {}
        # 1. diodes, from Magic. An internal node of a bidirectional pad is found again in DUMP.cir through the pad's
        #    series resistor.
        behind = {}                                    # Magic internal net -> DUMP.cir net
        m_other = defaultdict(set)
        for model, a, b in self.magic_res:
            for x, y in ((a, b), (b, a)):
                if x in self.net and x.endswith("_PAD"):
                    m_other[x].add(y)
        for padnet, others in m_other.items():
            mine = {self._other(key, self.net[padnet]) for key, kind, _, _ in self.conn[self.net[padnet]]
                    if kind == "R" and self.in_ring(key)}
            if len(others) == 1 and len(mine) == 1:
                behind[next(iter(others))] = next(iter(mine))
        info["bidirectional_pads_internal_node_found"] = len(behind)

        def mnode(name, model, area, anode):
            if name == "AVSS":                         # the one ground net of the extraction
                if model.startswith("diode_nd2ps"):
                    return "DVSS" if anode else "AVSS"            # anode: the ring's substrate; cathode: an AVSS pad
                if anode:
                    return "AVSS" if abs(area - 150.0) < 1e-6 else "DVSS"   # an AVSS pad's upper diode | a small p+ in the ring
                return "DVSS"
            if name in behind:
                return self.name(behind[name])
            return name if name in self.net else "magic:" + name

        tally = Counter()
        for a, k, model, area in self.magic_diodes:
            assert "06v0" in model, model
            na, nk = mnode(a, model, area, True), mnode(k, model, area, False)
            tally[(model, na if not na.startswith("NC_") else "NC", nk if not nk.startswith("NC_") else "NC", area)] += 1
            if na == nk:
                continue
            el.append(dict(a=na, b=nk, kind="diode", where="ring", what=model, area=area))
        info["magic_diodes"] = [dict(model=m, anode=a, cathode=k, finger_um2=ar, fingers=n) for (m, a, k, ar), n in sorted(tally.items())]
        # 2. clamps, from DUMP.cir
        clamps = []
        for key, (kind, model, nets, p) in self.devs.items():
            if kind == "M" and model == "nfet_06v0" and {nets[0], nets[2]} == {self.DVDD, self.G} and par(p).get("W", 0) >= CLAMP_W:
                assert self.in_ring(key) and nets[1] not in self.pin_of, (key, nets)
                clamps.append(key)
                el.append(dict(a="DVDD", b="DVSS", kind="clamp", where="ring", what="nfet_06v0 clamp", w=par(p)["W"], at=self.xy(key)))
                el.append(dict(a="DVSS", b="DVDD", kind="diode", where="ring", what="clamp drain junction", area=par(p)["AD"]))
        info["clamps"] = len(clamps)
        self.clamp_keys = clamps
        # 3. MOS junctions on the signal pad nets and one resistor behind them
        def junctions(netid, pad, via=None):
            for key, kind, model, t in self.conn[netid]:
                if kind != "M" or t not in "DS":
                    continue
                _, _, nets, p = self.devs[key]
                ring = self.in_ring(key)
                area = par(p).get("AD" if t == "D" else "AS", 0.0)
                here = self.name(netid)
                if model.startswith("pfet"):
                    a, b = here, self.node(nets[3], key)
                else:
                    a, b = self.node(nets[3], key), here
                if a == b:
                    continue
                el.append(dict(a=a, b=b, kind="diode", where="ring" if ring else "core", what=model + " junction", area=area, pad=pad, via=via))
        for pad in self.pad_nodes:
            if pad in ("DVDD", "DVSS", "AVDD", "AVSS"):
                continue
            n = self.net[pad]
            junctions(n, pad)
            for key, kind, model, t in self.conn[n]:
                if kind == "R" and t in "12":
                    o = self._other(key, n)
                    if o in (self.G, self.DVDD, self.AVDD):
                        continue
                    ohm = float(self.devs[key][3].split()[0])
                    on = self.name(o)
                    if ohm > RES_MAX_OHM:
                        info.setdefault("resistors_not_followed", []).append(dict(pad=pad, model=model, ohm=ohm, to=on))
                        continue
                    for x, y in ((pad, on), (on, pad)):
                        el.append(dict(a=x, b=y, kind="res", where="ring" if self.in_ring(key) else "core", what=model, ohm=ohm))
                    junctions(o, pad, via=f"{model} {ohm:g} ohm")
        # 4. the substrate and the wells
        el.append(dict(a="DVSS", b="AVSS", kind="sub", where="substrate", what="p-substrate"))
        el.append(dict(a="AVSS", b="DVSS", kind="sub", where="substrate", what="p-substrate"))
        wells = Counter(self.pin_of.get(v[2][3]) for v in self.devs.values() if v[0] == "M" and v[1].startswith("pfet") and v[2][3] in (self.AVDD, self.DVDD))
        el.append(dict(a="AVSS", b="AVDD", kind="diode", where="core", what="n-well/substrate junction", pmos_in_wells=wells["AVDD"]))
        el.append(dict(a="DVSS", b="DVDD", kind="diode", where="core", what="n-well/substrate junction", pmos_in_wells=wells["DVDD"]))
        return el, info

    def _other(self, key, net):
        nets = self.devs[key][2]
        return nets[1] if nets[0] == net else nets[0]


VARIANTS = {"ring": lambda e: e["where"] == "ring" and e["kind"] in ("diode", "clamp"),
            "sub": lambda e: e["where"] in ("ring", "substrate") and e["kind"] in ("diode", "clamp", "sub"),
            "all": lambda e: True}
WEIGHT = {"clamp": 1e6, "diode": 1e3, "res": 30.0, "sub": 1.0}


def graph(el, variant):
    adj = defaultdict(list)
    for e in el:
        if VARIANTS[variant](e):
            w = WEIGHT[e["kind"]] - (0.25 if e["where"] == "core" else 0.0)      # a tie goes to the core path, so that it shows
            adj[e["a"]].append((e["b"], w, e))
    return adj


def cheapest(adj, src):
    """Dijkstra from src -> {node: (cost, [elements])}; among equal edges between two nodes the first is kept."""
    best, heap, n = {src: (0.0, [])}, [(0.0, 0, src)], 0
    done = set()
    while heap:
        c, _, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, w, e in adj.get(u, ()):
            if v not in best or c + w < best[v][0] - 1e-9:
                best[v] = (c + w, best[u][1] + [e])
                n += 1
                heapq.heappush(heap, (c + w, n, v))
    return best


def comp(path):
    """(clamps, diodes, substrate links, resistors, core elements) of a path"""
    k = Counter(e["kind"] for e in path)
    return [k["clamp"], k["diode"], k["sub"], k["res"], sum(1 for e in path if e["where"] == "core")]


def text(path, src):
    out = [src]
    for e in path:
        tag = {"clamp": "clamp", "sub": "substrate", "res": f"R {e.get('ohm', 0):g} ohm"}.get(e["kind"], e["what"])
        out.append(f"-[{tag}{', core' if e['where'] == 'core' else ''}]-> {e['b']}")
    return " ".join(out)


def pairs(el, nodes):
    """-> {variant: {(a, b): path or None}} over the ordered pairs of pad nodes"""
    out = {}
    for v in VARIANTS:
        adj = graph(el, v)
        t = {}
        for a in nodes:
            best = cheapest(adj, a)
            for b in nodes:
                if a != b:
                    t[(a, b)] = best[b][1] if b in best else None
        out[v] = t
    return out


def analyse(chip):
    el, info = chip.elements()
    nodes = chip.pad_nodes
    count = Counter(p["node"] for p in chip.pads)
    table = pairs(el, nodes)
    res = dict(elements=info, pads=len(chip.pads), pad_nodes=len(nodes), pads_per_node={n: c for n, c in count.items() if c > 1})
    # the pair table, compact: [ring c, d | sub c, d, s | all c, d, s, r, core]; null where there is no path
    compact, no_path, core_first = {}, [], []
    by_class = defaultdict(lambda: defaultdict(Counter))
    examples = {}
    same_net = sum(c * (c - 1) for c in count.values())
    for a in nodes:
        for b in nodes:
            if a == b:
                continue
            n_pairs = count[a] * count[b]
            r, s, al = table["ring"][(a, b)], table["sub"][(a, b)], table["all"][(a, b)]
            cr, cs, ca = (comp(p) if p is not None else None for p in (r, s, al))
            compact[f"{a}>{b}"] = [cr[:2] if cr else None, cs[:3] if cs else None, ca]
            cls = (pad_class(a), pad_class(b))
            for v, c in (("ring", cr), ("sub", cs), ("all", ca)):
                key = "no path" if c is None else f"{c[0]} clamp, {c[1]} diode" + (f", {c[2]} substrate" if c[2] else "") + \
                    (f", {c[3]} resistor" if c[3] else "") + (f", {c[4]} core" if c[4] else "")
                by_class[" -> ".join(cls)][v][key] += n_pairs
                examples.setdefault((cls, v, key), text({"ring": r, "sub": s, "all": al}[v], a) if c is not None else f"{a} -> {b}: none")
            if cr is None or cs is None:
                no_path.append(dict(a=a, b=b, pad_pairs=n_pairs, ring=cr is not None, sub=cs is not None))
            cj = sorted({e["what"] for e in al if e["where"] == "core" and e["kind"] == "diode"}) if al else []
            if cj and (cs is None or (ca[0], ca[1]) <= (cs[0], cs[1])):
                rel = "shorter" if cs is None or (ca[0], ca[1]) < (cs[0], cs[1]) else \
                    "as short, and without the substrate link" if ca[2] < cs[2] else "as short"
                core_first.append(dict(a=a, b=b, pad_pairs=n_pairs, sub=cs[:3] if cs else None, all=ca, relation=rel, core_junctions=cj,
                                       sub_path=text(s, a) if s else None, all_path=text(al, a)))
    res["ordered_pad_pairs"] = dict(total=len(chip.pads) * (len(chip.pads) - 1), same_net=same_net,
                                    between_nets=sum(count[a] * count[b] for a in nodes for b in nodes if a != b))
    res["by_class"] = {k: {v: dict(c) for v, c in d.items()} for k, d in sorted(by_class.items())}
    res["examples"] = [dict(classes=" -> ".join(c), search=v, composition=k, path=t) for (c, v, k), t in sorted(examples.items())]
    res["pairs_without_a_protection_path"] = no_path
    res["pairs_where_a_core_junction_is_as_short_or_shorter"] = core_first
    summ = Counter()
    for d in core_first:
        summ[(pad_class(d["a"]) + " -> " + pad_class(d["b"]), d["relation"], ", ".join(d["core_junctions"]))] += d["pad_pairs"]
    res["core_junction_summary"] = [dict(classes=c, relation=r, core_junctions=j, pad_pairs=n) for (c, r, j), n in sorted(summ.items())]
    res["pair_table"] = compact
    res["worst"] = {v: max((comp(p)[:3] for p in table[v].values() if p is not None), default=None) for v in ("ring", "sub")}
    return res, el, table


# --- lists around the paths -------------------------------------------------------------------------------------
def gates(chip):
    """Core and ring MOS gates on the pad nets: directly, and one resistor behind (with the diodes there)."""
    out = {}
    sec = defaultdict(Counter)                       # Magic: secondary diodes on a bidirectional pad's internal node
    m_other = defaultdict(set)
    for model, a, b in chip.magic_res:
        for x, y in ((a, b), (b, a)):
            if x in chip.net:
                m_other[x].add(y)
    for a, k, model, area in chip.magic_diodes:
        for padnet, others in m_other.items():
            if a in others or k in others:
                sec[padnet][f"{model} {'to DVDD' if a in others else 'from the ring ground'}, {area:g} um2"] += 1

    def tally(netid):
        t = defaultdict(lambda: [0, 0.0, 1e9])
        for key, kind, model, term in chip.conn[netid]:
            if kind == "M" and term == "G":
                p = par(chip.devs[key][3])
                k = f"{model}, {'ring' if chip.in_ring(key) else 'core'}"
                t[k][0] += 1
                t[k][1] += p["W"] * p["L"]
                t[k][2] = min(t[k][2], p["W"] * p["L"])
        return {k: dict(devices=v[0], gate_area_um2=round(v[1], 3), smallest_um2=round(v[2], 3)) for k, v in t.items()}

    def plates(netid):
        t = defaultdict(lambda: [0, 0.0])
        for key, kind, model, term in chip.conn[netid]:
            if kind == "C" and term in "12":
                k = f"{model}, {'ring' if chip.in_ring(key) else 'core'}, other plate on {chip.name(chip._other(key, netid))}"
                t[k][0] += 1
                t[k][1] += par(chip.devs[key][3]).get("A", 0.0)
        return {k: dict(devices=v[0], area_um2=round(v[1], 1)) for k, v in t.items()}

    for pad in chip.pad_nodes:
        if pad in ("DVDD", "DVSS", "AVDD", "AVSS"):
            continue
        n = chip.net[pad]
        d = dict(direct=tally(n), capacitor_plates=plates(n), behind_a_resistor=[])
        for key, kind, model, term in chip.conn[n]:
            if kind == "R" and term in "12":
                o = chip._other(key, n)
                if o in (chip.G, chip.DVDD, chip.AVDD):
                    continue
                g = tally(o)
                dio = Counter(f"{m} {'anode' if t == 'A' else 'cathode'} (DUMP.cir)" for _, k2, m, t in chip.conn[o] if k2 == "D")
                d["behind_a_resistor"].append(dict(resistor=model, ohm=float(chip.devs[key][3].split()[0]), where="ring" if chip.in_ring(key) else "core",
                                                   net=chip.name(o), gates=g, capacitor_plates=plates(o), diodes_there=dict(dio),
                                                   secondary_diodes_magic=dict(sec[pad]) if chip.in_ring(key) else {}))
        if d["direct"] or d["capacitor_plates"] or any(x["gates"] or x["capacitor_plates"] for x in d["behind_a_resistor"]):
            out[pad] = d
    return out


def cross_domain(chip):
    """Nets with the source/drain of one supply domain and gates of the other (supplies, ground and pad nets left out)."""
    skip = {chip.G, chip.DVDD, chip.AVDD} | {chip.net[p] for p in chip.pad_nodes if p in chip.net}
    res = {"A drives D gates": [], "D drives A gates": []}
    for n, lst in chip.conn.items():
        if n in skip:
            continue
        sd = {chip.domain[k] for k, kind, _, t in lst if kind == "M" and t in "DS"}
        gt = defaultdict(list)
        for k, kind, model, t in lst:
            if kind == "M" and t == "G":
                gt[chip.domain[k]].append((k, model))
        for drv, rcv, name in (("A", "D", "A drives D gates"), ("D", "A", "D drives A gates")):
            if sd == {drv} and gt.get(rcv):
                res[name].append((n, gt[rcv]))
    out = {}
    for name, lst in res.items():
        by = defaultdict(lambda: [0, 0.0, 1e9])
        for n, gl in lst:
            for k, model in gl:
                p = par(chip.devs[k][3])
                by[model][0] += 1
                by[model][1] += p["W"] * p["L"]
                by[model][2] = min(by[model][2], p["W"] * p["L"])
        out[name] = dict(nets=len(lst), receiving_gates={m: dict(devices=v[0], gate_area_um2=round(v[1], 2), smallest_um2=round(v[2], 3)) for m, v in by.items()},
                         named=sorted(chip.pin_of[n] for n, _ in lst if n in chip.pin_of))
    wells = {chip.AVDD: "A", chip.DVDD: "D"}
    strict = Counter()
    for n, lst in chip.conn.items():
        if n in skip:
            continue
        pm = [(t, wells[chip.devs[k][2][3]]) for k, kind, model, t in lst if kind == "M" and model.startswith("pfet") and chip.devs[k][2][3] in wells]
        sd, gt = {d for t, d in pm if t in "DS"}, {d for t, d in pm if t == "G"}
        for drv, rcv in (("A", "D"), ("D", "A")):
            if sd == {drv} and rcv in gt:
                strict[f"{drv} drives {rcv} gates"] += 1
    out["by_pmos_wells_alone"] = dict(strict)
    mixed = sum(1 for n, lst in chip.conn.items() if n not in skip and len({chip.domain[k] for k, kind, _, t in lst if kind == "M" and t in "DS"}) == 2)
    out["nets_with_source_drain_of_both_domains"] = mixed
    out["domain_assignment"] = chip.domain_stats
    return out


def bridges(chip):
    """Pad nets joined by one MOS channel, or by two in series through one net (not through a supply or the ground)."""
    stop = {chip.G, chip.DVDD, chip.AVDD}
    pads = {chip.net[p]: p for p in chip.pad_nodes if p in chip.net and p not in ("AVDD", "AVSS", "DVDD")}
    reach = {}                                       # pad net -> {other net: [device keys]}
    for n0 in pads:
        r = defaultdict(list)
        for key, kind, model, t in chip.conn[n0]:
            if kind == "M" and t in "DS":
                nets = chip.devs[key][2]
                o = nets[2] if t == "D" else nets[0]
                if o not in stop and o != n0:
                    r[o].append(key)
        reach[n0] = r

    def summ(keys):
        t = defaultdict(lambda: [0, 0.0, None])
        for k in keys:
            d = chip.devs[k]
            p = par(d[3])
            name = f"{d[1]}, {'ring' if chip.in_ring(k) else 'core'}"
            t[name][0] += 1
            t[name][1] += p["W"]
            t[name][2] = p["L"]
        return {m: dict(devices=v[0], width_um=round(v[1], 2), length_um=v[2]) for m, v in t.items()}
    out = []
    names = sorted(pads, key=lambda n: pads[n])
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            direct = reach[a].get(b, [])
            mids = [m for m in reach[a] if m in reach[b] and m not in pads]
            if direct or mids:
                out.append(dict(a=pads[a], b=pads[b], one_channel=summ(direct), two_channels_through=len(mids),
                                first_leg=summ([k for m in mids for k in reach[a][m]]), second_leg=summ([k for m in mids for k in reach[b][m]])))
    return out


def between_supplies(chip):
    """What lies directly between two supply nets: capacitors, and MOS with the gate on one and source, drain or bulk on the other."""
    names = {chip.AVDD: "AVDD", chip.DVDD: "DVDD", chip.G: "ground"}
    out = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for key, (kind, model, nets, p) in chip.devs.items():
        if kind == "C" and nets[0] in names and nets[1] in names and nets[0] != nets[1]:
            k = " - ".join(sorted((names[nets[0]], names[nets[1]])))
            out[k][model + " (capacitor)"][0] += 1
            out[k][model + " (capacitor)"][1] += par(p).get("A", 0.0)
        elif kind == "M" and nets[1] in names:
            others = {n for n in (nets[0], nets[2], nets[3]) if n in names and n != nets[1]}
            for o in others:
                k = " - ".join(sorted((names[nets[1]], names[o])))
                pp = par(p)
                out[k][model + " (gate oxide)"][0] += 1
                out[k][model + " (gate oxide)"][1] += pp["W"] * pp["L"]
    return {k: {m: dict(devices=v[0], area_um2=round(v[1], 1)) for m, v in d.items()} for k, d in out.items()}


def ring_census(chip, el):
    """What was recognised, per kind of pad cell (so that the search is not run on nothing)."""
    per = defaultdict(Counter)
    for key, (kind, model, nets, p) in chip.devs.items():
        if chip.in_ring(key):
            c = chip.cell_of(key)
            name = "corner" if c[0] == "cor" else chip.pads[c[1]]["kind"] if c[0] == "pad" else "between cells"
            per[name][f"{kind}:{model}"] += 1
            if key in chip.clamp_keys:
                per[name]["clamp"] += 1
    cells = Counter(p["kind"] for p in chip.pads)
    cells["corner"] = 4
    up, dn = Counter(), Counter()
    for a, k, model, area in chip.magic_diodes:
        if abs(area - 150.0) < 1e-6:
            if model.startswith("diode_pd2nw"):
                up[a] += area
            else:
                dn[k] += area
    count = Counter(p["node"] for p in chip.pads if p["kind"] == "asig")
    # the AVSS pads: both diodes sit on the one ground net of the extraction
    asig_ok = sum(c for n, c in count.items() if abs(up[n] / c - 600.0) < 1e-6 and abs(dn[n] / c - 600.0) < 1e-6)
    drivers = Counter()
    for pad in chip.pad_nodes:
        if pad_class(pad) == "digital":
            for key, kind, model, t in chip.conn[chip.net[pad]]:
                if kind == "M" and t in "DS" and chip.in_ring(key):
                    drivers[(pad, model)] += 1
    # the upper diodes of DUMP.cir against Magic's, per pad net
    k_up = Counter()
    for key, (kind, model, nets, p) in chip.devs.items():
        if kind == "D" and nets[1] == chip.DVDD and nets[0] not in (chip.G, chip.DVDD) and chip.pin_of.get(nets[0]) in chip.pad_nodes:
            k_up[chip.pin_of[nets[0]]] += par(p)["A"]
    agree = sum(1 for n in k_up if abs(k_up[n] - up[n]) < 0.5)
    # the pad table against the netlist: a diode found at a pad's position must sit on that pad's net
    checked = wrong = 0
    for key, (kind, model, nets, p) in chip.devs.items():
        if kind == "D" and chip.in_ring(key) and nets[0] != chip.G and nets[0] in chip.pin_of and par(p)["A"] >= 600:
            c = chip.cell_of(key)
            if c[0] == "pad":
                checked += 1
                wrong += chip.pads[c[1]]["node"] != chip.pin_of[nets[0]]
    guard = sum(1 for a, k, model, area in chip.magic_diodes if model.startswith("diode_nd2ps") and abs(area - 40.0) < 1e-6 and k == "DVDD")
    second = Counter(model for a, k, model, area in chip.magic_diodes if abs(area - 20.0) < 1e-6)
    return dict(guard_diode_fingers_ring_ground_to_dvdd=f"{guard} found, 4 x {cells['asig'] + cells['dvdd'] + cells['dvss']} cells = {4 * (cells['asig'] + cells['dvdd'] + cells['dvss'])} expected",
                secondary_diode_fingers_of_the_digital_pads={m: f"{n} found, 2 x {cells['bi']} = {2 * cells['bi']} expected" for m, n in second.items()},
                cells=dict(cells), devices_per_cell_kind={k: {m: n / cells[k] if k in cells else n for m, n in sorted(v.items())} for k, v in per.items()},
                clamps_per_cell_kind={k: v["clamp"] for k, v in per.items() if v["clamp"]},
                analog_pads_with_600um2_up_and_down=f"{asig_ok} of {cells['asig']}",
                digital_pad_drivers_on_pad={m: sorted(Counter(n for (p, mm), n in drivers.items() if mm == m).items()) for m in sorted({m for _, m in drivers})},
                upper_diodes_dump_vs_magic=f"{agree} of {len(k_up)} pad nets with the same area",
                pad_table_vs_diode_positions=f"{checked} checked, {wrong} on another net",
                diodes_in_the_core=sum(1 for k, v in chip.devs.items() if v[0] == "D" and not chip.in_ring(k)))


def clamp_distance(chip):
    """Distance of each pad along the ring (the rectangle through the cell centres) to the nearest cell with a clamp."""
    x0, y0, x1, y1 = 201.0, 201.0, chip.W - 201.0, chip.H - 201.0
    per = 2 * ((x1 - x0) + (y1 - y0))

    def s(x, y, side):
        if side == "S":
            return x - x0
        if side == "E":
            return (x1 - x0) + (y - y0)
        if side == "N":
            return (x1 - x0) + (y1 - y0) + (x1 - x)
        return 2 * (x1 - x0) + (y1 - y0) + (y1 - y)
    cl = [s(p["x"], p["y"], p["side"]) for p in chip.pads if p["kind"] in ("dvdd", "dvss")] + [0.0, x1 - x0, (x1 - x0) + (y1 - y0), 2 * (x1 - x0) + (y1 - y0)]
    rows = []
    for p in chip.pads:
        if p["kind"] in ("dvdd", "dvss"):
            continue
        sp = s(p["x"], p["y"], p["side"])
        d = min(min(abs(sp - c), per - abs(sp - c)) for c in cl)
        rows.append((round(d, 1), p["finger"], p["node"]))
    rows.sort(reverse=True)
    return dict(cells_with_a_clamp=len(cl), largest_um=rows[0][0], pads_at_the_largest=[dict(finger=f, node=n) for d, f, n in rows if d == rows[0][0]],
                histogram_um=dict(sorted(Counter(d for d, _, _ in rows).items())))


# --- self-tests -------------------------------------------------------------------------------------------------
def selftest(chip, el, table):
    nodes = chip.pad_nodes
    out = []

    def c(t, a, b, v="ring"):
        p = t[v][(a, b)]
        return comp(p)[:3] if p is not None else None

    nc = next(n for n in nodes if n.startswith("NC_"))
    dig = "CS_N_PAD"
    # controls with a known answer
    for a, b, v, want in ((dig, "DVSS", "ring", [1, 1, 0]), ("DVSS", dig, "ring", [0, 1, 0]), (nc, "DVSS", "ring", [1, 1, 0]),
                          ("DVSS", nc, "ring", [0, 1, 0]), ("DVDD", "DVSS", "ring", [1, 0, 0]), ("DVSS", "DVDD", "ring", [0, 1, 0]),
                          ("AVDD", "DVDD", "ring", [0, 1, 0]), ("AVSS", "DVSS", "sub", [0, 0, 1])):
        got = c(table, a, b, v)
        out.append(dict(test=f"control {a} -> {b} ({v})", expected=want, got=got, ok=got == want))
    # 1. no clamps
    t1 = pairs([e for e in el if e["kind"] != "clamp"], nodes)
    used = [k for k, p in table["ring"].items() if p is not None and any(e["kind"] == "clamp" for e in p)]
    changed = sum(1 for k in used if t1["ring"][k] is None or comp(t1["ring"][k])[:2] != comp(table["ring"][k])[:2])
    out.append(dict(test="clamps removed: DVDD -> DVSS", expected=None, got=c(t1, "DVDD", "DVSS"), ok=c(t1, "DVDD", "DVSS") is None))
    out.append(dict(test="clamps removed: pairs that used a clamp change", expected=len(used), got=changed, ok=changed == len(used) > 0))
    # 2. one pad's upper diode
    t2 = pairs([e for e in el if not (e["a"] == "ELP" and e["what"].startswith("diode_pd2nw"))], nodes)
    lost = sum(1 for b in nodes if b != "ELP" and t2["ring"][("ELP", b)] is None and table["ring"][("ELP", b)] is not None)
    out.append(dict(test="ELP's upper diode removed: its positive-zap paths in the ring", expected=len(nodes) - 1, got=lost, ok=lost == len(nodes) - 1))
    out.append(dict(test="ELP's upper diode removed: ELP -> DVSS with the core junctions", expected="a path through the core", got=c(t2, "ELP", "DVSS", "all"),
                    ok=t2["all"][("ELP", "DVSS")] is not None and any(e["where"] == "core" for e in t2["all"][("ELP", "DVSS")])))
    # 3. without the lower diodes (what DUMP.cir alone would give)
    t3 = pairs([e for e in el if not e["what"].startswith("diode_nd2ps")], nodes)
    out.append(dict(test=f"lower diodes removed: DVSS -> {nc}", expected=None, got=c(t3, "DVSS", nc), ok=c(t3, "DVSS", nc) is None))
    # 4. a pad that has no lower diode
    t4 = pairs([e for e in el if not (e["b"] == nc and e["what"].startswith("diode_nd2ps"))], nodes)
    lost = sum(1 for a in nodes if a != nc and t4["sub"][(a, nc)] is None)
    out.append(dict(test=f"{nc} without its lower diode: pairs that end on it", expected=len(nodes) - 1, got=lost, ok=lost == len(nodes) - 1))
    return out


def supply_metal(path):
    out = {}
    if path and os.path.exists(path):
        for ln in open(path):
            m = re.match(r"== (\w+): (\d+) pads on (\d+) net\(s\): (\S+):", ln)
            if m:
                out[m.group(1)] = dict(pads=int(m.group(2)), metal_nets=int(m.group(3)), net=m.group(4))
    return out


def same(a, b):
    ja, jb = json.load(open(a)), json.load(open(b))
    keys = sorted((set(ja) | set(jb)) - {"inputs"})
    diff = [k for k in keys if ja.get(k) != jb.get(k)]
    print("same" if not diff else "different", "| sections:", len(keys), "| differing:", diff)
    return not diff


def main():
    if sys.argv[1] == "same":
        sys.exit(0 if same(sys.argv[2], sys.argv[3]) else 1)
    dump, magic, padsj, boardj, outj = sys.argv[1:6]
    pins, devs = ns.read(dump)
    chip = Chip(pins, devs, read_magic(magic), pad_table(json.load(open(padsj)), json.load(open(boardj))))
    res, el, table = analyse(chip)
    res["inputs"] = dict(dump=dump, magic=magic, pads=padsj, board_map=boardj)
    res["ground"] = dict(ground_nets_in_the_extraction=1, pin="AVSS", dvss_pin_in_the_extraction="DVSS" in chip.net,
                         nmos_bulk_nets=len({v[2][3] for v in devs.values() if v[0] == "M" and v[1].startswith("nfet")}),
                         metal=supply_metal(sys.argv[6] if len(sys.argv) > 6 else None))
    res["census"] = ring_census(chip, el)
    res["clamp_total_width_um"] = sum(e["w"] for e in el if e["kind"] == "clamp")
    res["clamp_parameters"] = dict(Counter(devs[k][3] for k in chip.clamp_keys))
    nd = [d for d in chip.magic_diodes if d[2].startswith("diode_nd2ps")]
    res["lower_diodes_magic"] = dict(devices=len(nd), anode_on_the_ground_net=sum(1 for d in nd if d[0] == "AVSS"),
                                     cathodes={k: n for k, n in Counter("NC pads" if d[1].startswith("NC_") else "internal node of a digital pad" if "/" in d[1] else d[1] for d in nd).items()})
    res["clamp_distance"] = clamp_distance(chip)
    res["gates_on_pad_nets"] = gates(chip)
    e7 = erc.check(pins, devs)["pad_nets"]
    mine = {p: sum(v["devices"] for v in d["direct"].values()) for p, d in res["gates_on_pad_nets"].items()}
    theirs = {p: sum(n for k, n in c.items() if k.startswith("M:") and k.endswith(":G")) for p, c in e7.items()}
    res["gates_vs_erc_netlist_item_7"] = dict(pads_with_direct_gates=sorted(p for p, n in theirs.items() if n), agree=all(mine.get(p, 0) == n for p, n in theirs.items()))
    res["cross_domain"] = cross_domain(chip)
    res["channel_bridges_between_pads"] = bridges(chip)
    res["between_supplies"] = between_supplies(chip)
    res["core_junctions_on_pads"] = sorted(
        ({"pad": k[0], "from": k[1], "to": k[2], "what": k[3], "via": k[4], "junctions": n, "area_um2": round(a, 1)}
         for k, (n, a) in _tally(el).items()), key=lambda d: (d["pad"], d["what"]))
    st = selftest(chip, el, table)
    res["selftest"] = st
    json.dump(res, open(outj, "w"), indent=1)

    print("pads", res["pads"], "| pad nets", res["pad_nodes"], "| several pads on one net:", res["pads_per_node"])
    print("ordered pad pairs:", res["ordered_pad_pairs"])
    print("ground:", res["ground"])
    print("census:")
    for k, v in res["census"].items():
        print("   ", k, v)
    print("elements:", {k: v for k, v in res["elements"].items() if k != "magic_diodes"}, "| clamp width in all", res["clamp_total_width_um"], "um")
    print("clamp parameters:", res["clamp_parameters"])
    print("lower diodes (Magic):", res["lower_diodes_magic"])
    for d in res["elements"]["magic_diodes"]:
        print("    diodes", d)
    print("paths by class (pad pairs):")
    for k, d in res["by_class"].items():
        print("   ", k)
        for v in ("ring", "sub", "all"):
            print("        ", v, d[v])
    print("worst composition [clamps, diodes, substrate]:", res["worst"])
    print("pairs without a protection path:", len(res["pairs_without_a_protection_path"]), res["pairs_without_a_protection_path"][:10])
    cf = res["pairs_where_a_core_junction_is_as_short_or_shorter"]
    print("pairs where a core junction is as short or shorter:", len(cf), "net pairs,", sum(d["pad_pairs"] for d in cf), "pad pairs")
    seen = set()
    for d in cf:
        k = (pad_class(d["a"]), pad_class(d["b"]), d["relation"], tuple(d["all"]))
        if k not in seen:
            seen.add(k)
            n = sum(x["pad_pairs"] for x in cf if (pad_class(x["a"]), pad_class(x["b"]), x["relation"], tuple(x["all"])) == k)
            print("    ", f"{k[0]} -> {k[1]} ({n} pad pairs):", d["relation"], "|", d["all_path"], "| ring+substrate:", d["sub_path"])
    print("core junctions on pad nets:")
    for d in res["core_junctions_on_pads"]:
        print("    ", d)
    print("gates on pad nets (agrees with erc_netlist item 7:", res["gates_vs_erc_netlist_item_7"], ")")
    for p, d in res["gates_on_pad_nets"].items():
        print("    ", p, "direct", d["direct"], "| capacitor plates", d["capacitor_plates"])
        for b in d["behind_a_resistor"]:
            print("         behind", b)
    print("cross-domain nets:", json.dumps(res["cross_domain"], indent=1))
    print("channel bridges between pad nets:", len(res["channel_bridges_between_pads"]))
    for d in res["channel_bridges_between_pads"][:40]:
        print("    ", d)
    print("between supplies:", json.dumps(res["between_supplies"], indent=1))
    print("clamp distance:", res["clamp_distance"])
    print("self-test:", sum(1 for t in st if t["ok"]), "of", len(st), "pass")
    for t in st:
        print("    ", "ok  " if t["ok"] else "FAIL", t["test"], "| expected", t["expected"], "| got", t["got"])
    print("ESD_PATHS_DONE", outj)
    if not all(t["ok"] for t in st):
        sys.exit(1)


def _tally(el):
    t = defaultdict(lambda: [0, 0.0])
    for e in el:
        if e["kind"] == "diode" and e["where"] == "core" and "pad" in e:
            k = (e["pad"], e["a"], e["b"], e["what"], e.get("via"))
            t[k][0] += 1
            t[k][1] += e.get("area", 0.0)
    return t


if __name__ == "__main__":
    main()
