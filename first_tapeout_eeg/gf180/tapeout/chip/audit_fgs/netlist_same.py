"""Audit of an outside GDS (12/10, FGS): are two extracted layout netlists the same circuit?

Input: two flat SPICE netlists written by KLayout's LVS deck just before its compare (run_lvs_k309_retry.sh:
chip_top_dump.cir), one from our r15 and one from FGS. The writer adds each device's position, so the devices can be
paired by (model, x, y) without a graph matcher. The two netlists are the same circuit if

  1. every device of one has a partner at the same position with the same model and the same parameters,
  2. the nets of paired devices' terminals pair up one-to-one over the whole netlist (a MOS transistor's source and
     drain, and a resistor's two ends, may be swapped: the extraction orders them by geometry),
  3. the top-level pins (named after our labels) sit on paired nets under the same names.

A device that the deck combined from several (a resistor of strips in series) is reported at the position of one of
its members, and which one depends on the order of the shapes. Such a device finds no partner by position; it is then
paired with a leftover device of the same model and parameters whose terminals sit on nets that steps 1-3 have
already paired with its own. That pairing is checked against the net pairs, not assumed.

This is a proof of equality, not a heuristic: the pairing is fixed by the positions, and every terminal is checked.

usage: python -I netlist_same.py A.cir B.cir [OUT.json]
       python -I netlist_same.py selftest A.cir         (three planted differences must each be found)
"""
import json
import re
import sys

NET_COUNT = {"M": 4, "D": 2}


def read(path):
    """-> (pins [(name, net)], devices {key: (kind, model, nets tuple, params str)})"""
    pins_n, devs, pos, sub = [], {}, None, None
    lines = []
    for ln in open(path):
        ln = ln.rstrip("\n")
        if ln.startswith("+"):
            lines[-1] += " " + ln[1:].strip()
        else:
            lines.append(ln)
    for ln in lines:
        if ln.startswith("* pin "):
            pins_n.append(ln[6:].strip())
        elif ln.startswith("* device instance "):
            m = re.match(r"\* device instance \S+ (\S+) \*(\S+) (-?[\d.]+),(-?[\d.]+) (\S+)", ln)
            assert m, ln
            pos = (m.group(5), m.group(3), m.group(4), m.group(1), m.group(2))
        elif ln.upper().startswith(".SUBCKT"):
            sub = ln.split()[2:]
        elif ln[:1] in "MRCD" and "$" in ln[:2]:
            t = ln.split()
            kind = t[0][0]
            if kind in NET_COUNT:
                n = NET_COUNT[kind]
                nets, model, par = t[1:1 + n], t[1 + n], t[2 + n:]
            else:                               # R, C: nets, value, model, parameters
                i = next(i for i, x in enumerate(t[1:], 1) if not re.fullmatch(r"[-+\d.eE]+", x))
                nets, model, par = t[1:i - 1], t[i], [t[i - 1]] + t[i + 1:]
            assert pos is not None and pos[0] == model, (ln, pos)
            assert pos not in devs, ("two devices at one position", pos)
            devs[pos] = (kind, model, tuple(nets), " ".join(par))
            pos = None
    assert sub is not None and len(sub) == len(pins_n), (len(sub or []), len(pins_n))
    return list(zip(pins_n, sub)), devs


def orders(kind, nets):
    """The terminal orders that are the same device."""
    if kind == "M":
        return [nets, (nets[2], nets[1], nets[0], nets[3])]
    if kind == "R":
        return [nets, (nets[1], nets[0]) + tuple(nets[2:])]
    return [nets]


def mos_par(par, swapped):
    if not swapped:
        return par
    d = dict(x.split("=") for x in par.split())
    for a, b in (("AS", "AD"), ("PS", "PD")):
        if a in d and b in d:
            d[a], d[b] = d[b], d[a]
    return " ".join(f"{k}={d[k]}" for k in [x.split("=")[0] for x in par.split()])


def compare(a, b):
    pa, da = a
    pb, db = b
    out = {"devices": [len(da), len(db)], "only_in_a": len(set(da) - set(db)), "only_in_b": len(set(db) - set(da))}
    fwd, back, bad, undecided = {}, {}, [], []

    def bind(x, y):
        if fwd.setdefault(x, y) != y or back.setdefault(y, x) != x:
            return False
        return True

    for (n1, x), (n2, y) in zip(pa, pb):
        if n1 != n2 or not bind(x, y):
            bad.append(("pin", n1, n2))
    if len(pa) != len(pb):
        bad.append(("pin count", len(pa), len(pb)))
    for k in sorted(set(da) & set(db)):
        ka, ma, na, para = da[k]
        kb, mb, nb, parb = db[k]
        if len(na) != len(nb):
            bad.append(("terminals", k))
            continue
        cands = [(i, o) for i, o in enumerate(orders(kb, nb))
                 if (mos_par(parb, i == 1) if kb == "M" else parb) == para]
        if not cands:
            bad.append(("parameters", k, para, parb))
            continue
        if len(cands) == 1 or cands[0][1] == cands[1][1]:
            if not all(bind(x, y) for x, y in zip(na, cands[0][1])):
                bad.append(("nets", k, na, nb))
        else:
            undecided.append((k, na, [o for i, o in cands]))
    # devices whose two terminal orders both fit their parameters: take the order that agrees with the pairs so far
    progress = True
    while undecided and progress:
        progress, rest = False, []
        for k, na, os_ in undecided:
            fit = [o for o in os_ if all(fwd.get(x, y) == y and back.get(y, x) == x for x, y in zip(na, o))]
            known = [o for o in fit if any(x in fwd or y in back for x, y in zip(na, o))]
            if not fit:
                bad.append(("nets", k, na, os_[0]))
                progress = True
            elif len(fit) == 1 or known:
                for x, y in zip(na, (known or fit)[0]):
                    bind(x, y)
                progress = True
            else:
                rest.append((k, na, os_))
        undecided = rest
    for k, na, os_ in undecided:              # isolated symmetric devices: either order is the same circuit
        for x, y in zip(na, os_[0]):
            if not bind(x, y):
                bad.append(("nets", k, na, os_[0]))
    # leftovers (no partner at the same position): pair by model, parameters and already paired nets
    left_a, left_b, by_nets = sorted(set(da) - set(db)), sorted(set(db) - set(da)), 0
    for k in list(left_a):
        ka, ma, na, para = da[k]
        for q in left_b:
            kb, mb, nb, parb = db[q]
            if (ka, ma) != (kb, mb) or len(na) != len(nb):
                continue
            fit = [o for i, o in enumerate(orders(kb, nb))
                   if (mos_par(parb, i == 1) if kb == "M" else parb) == para
                   and all(fwd.get(x) == y and back.get(y) == x for x, y in zip(na, o))]
            if fit:
                left_a.remove(k)
                left_b.remove(q)
                by_nets += 1
                break
    out.update(paired_by_position=len(set(da) & set(db)), paired_by_nets=by_nets, only_in_a=len(left_a),
               only_in_b=len(left_b), unpaired_devices=[str(da[k])[:160] for k in left_a[:4]] +
               [str(db[k])[:160] for k in left_b[:4]])
    nets_a = {n for d in da.values() for n in d[2]} | {n for _, n in pa}
    nets_b = {n for d in db.values() for n in d[2]} | {n for _, n in pb}
    out.update(nets=[len(nets_a), len(nets_b)], paired_nets=len(fwd), pins=[len(pa), len(pb)],
               unpaired_a=len(nets_a - set(fwd)), unpaired_b=len(nets_b - set(back)),
               differences=len(bad), first_differences=[str(x)[:200] for x in bad[:8]])
    out["same"] = (not bad and not out["only_in_a"] and not out["only_in_b"] and not out["unpaired_a"]
                   and not out["unpaired_b"] and len(nets_a) == len(nets_b))
    return out


def selftest(path):
    a = read(path)
    ok = compare(a, a)["same"]
    print("identical input:", "same" if ok else "DIFFERENT (wrong)")
    k0 = next(k for k in sorted(a[1]) if a[1][k][0] == "R")
    d = dict(a[1])
    d[(k0[0], k0[1], str(float(k0[2]) + 2.0)) + k0[3:]] = d.pop(k0)
    r = compare(a, (a[0], d))
    ok = ok and r["same"] and r["paired_by_nets"] == 1
    print("a combined resistor reported at another member's position:", "same" if r["same"] else "DIFFERENT (wrong)")
    found = 0
    keys = sorted(a[1])
    mos = [k for k in keys if a[1][k][0] == "M" and len(set(a[1][k][2])) == 4]
    for name, edit in (("a gate moved to another net", lambda d: d.__setitem__(mos[10], (d[mos[10]][0], d[mos[10]][1], d[mos[10]][2][:1] + (d[mos[11]][2][1] + "x",) + d[mos[10]][2][2:], d[mos[10]][3]))),
                       ("a device removed", lambda d: d.pop(keys[1000])),
                       ("a width changed", lambda d: d.__setitem__(mos[20], d[mos[20]][:3] + (d[mos[20]][3].replace("W=", "W=9"),)))):
        d = dict(a[1])
        edit(d)
        r = compare(a, (a[0], d))
        print(f"{name}: {'found' if not r['same'] else 'MISSED'}")
        found += not r["same"]
    return 0 if ok and found == 3 else 1


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        sys.exit(selftest(sys.argv[2]))
    r = compare(read(sys.argv[1]), read(sys.argv[2]))
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if len(sys.argv) > 3:
        json.dump(r, open(sys.argv[3], "w"), indent=1)
    print("NETLIST_SAME:", "the two layout netlists are the same circuit" if r["same"] else "DIFFERENT")
    sys.exit(0 if r["same"] else 1)
