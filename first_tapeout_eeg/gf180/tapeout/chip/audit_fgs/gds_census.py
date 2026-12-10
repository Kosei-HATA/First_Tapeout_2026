#!/usr/bin/env python3
"""Audit of an outside GDS (12/10, FGS): census of the GDS stream at the level of its records, without a layout
library: file length and what follows ENDLIB, library name, structures (duplicates, references to missing ones,
those not reached from chip_top, name lengths and characters), element kinds, path types and widths,
magnifications, angles, the largest XY record, property records. For comparing a file with a reference one.

usage: gf180/tools/venv310/bin/python -I gds_census.py A.gds [B.gds ...] > census.json
"""
import struct, sys, json, hashlib, collections
def census(path):
    d = open(path, "rb").read()
    out = dict(bytes=len(d), sha256=hashlib.sha256(d).hexdigest())
    c = collections.Counter(); i = 0; n = len(d)
    names, refs, cur = [], collections.Counter(), None
    pathtypes, mags, angles, strans = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    maxxy = 0; widths = collections.Counter(); props = 0; texttypes = collections.Counter(); lib = None; el = None
    children = collections.defaultdict(set)
    while i < n:
        ln, rt, dt = struct.unpack(">HBB", d[i:i+4])
        if ln < 4: out["bad_record_at"] = i; break
        body = d[i+4:i+ln]
        c[rt] += 1
        if rt == 0x02: lib = body.rstrip(b"\0").decode("latin1")
        elif rt == 0x06: cur = body.rstrip(b"\0").decode("latin1"); names.append(cur)
        elif rt in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x2D): el = rt
        elif rt == 0x12:
            r = body.rstrip(b"\0").decode("latin1"); refs[r] += 1; children[cur].add(r)
        elif rt == 0x21: pathtypes[struct.unpack(">h", body)[0]] += 1
        elif rt == 0x0F and el == 0x09: widths[struct.unpack(">i", body)[0]] += 1
        elif rt == 0x1A: strans[struct.unpack(">H", body)[0]] += 1
        elif rt == 0x1B:
            m, = struct.unpack(">Q", body); s = -1 if m >> 63 else 1; e = ((m >> 56) & 0x7f) - 64; f = (m & ((1 << 56) - 1)) / float(1 << 56)
            mags[round(s * f * 16.0 ** e, 6)] += 1
        elif rt == 0x1C:
            m, = struct.unpack(">Q", body); s = -1 if m >> 63 else 1; e = ((m >> 56) & 0x7f) - 64; f = (m & ((1 << 56) - 1)) / float(1 << 56)
            angles[round(s * f * 16.0 ** e, 6)] += 1
        elif rt == 0x10: maxxy = max(maxxy, len(body) // 8)
        elif rt in (0x2B, 0x2C): props += 1
        elif rt == 0x04: out["endlib_at"] = i; out["trailing_bytes"] = n - (i + ln); out["trailing_nonzero"] = any(d[i+ln:]); i += ln; break
        i += ln
    K = {0x08: "BOUNDARY", 0x09: "PATH", 0x0A: "SREF", 0x0B: "AREF", 0x0C: "TEXT", 0x2D: "BOX", 0x15: "NODE"}
    out.update(libname=lib, cells=len(names), duplicate_names=[k for k, v in collections.Counter(names).items() if v > 1],
               elements={K.get(k, hex(k)): v for k, v in c.items() if k in K}, pathtypes=dict(pathtypes), path_widths_odd=sum(v for k, v in widths.items() if k % 10),
               path_widths=len(widths), strans=dict(strans), mags=dict(mags), angles=dict(angles), max_xy_points=maxxy, property_records=props,
               longest_name=max(names, key=len), longest_name_len=max(map(len, names)), bad_chars=sorted({ch for nm in names for ch in nm if not (ch.isalnum() or ch in "_$")}),
               unreferenced=sorted(set(names) - set(refs)), missing_refs=sorted(set(refs) - set(names)))
    # reachable from chip_top
    seen, st = set(), ["chip_top"]
    while st:
        x = st.pop()
        if x in seen: continue
        seen.add(x); st += list(children.get(x, ()))
    out["not_reached_from_chip_top"] = sorted(set(names) - seen)
    return out
if __name__ == "__main__":
    res = {p.split("/")[-1]: census(p) for p in sys.argv[1:]}
    print(json.dumps(res, indent=1))
