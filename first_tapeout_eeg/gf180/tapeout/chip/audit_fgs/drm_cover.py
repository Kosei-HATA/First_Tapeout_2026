#!/usr/bin/env python3
"""Audit of an outside GDS (12/11, FGS): which rules of the foundry's design manual were really evaluated on FGS.

B3 (latch-up) showed that a rule can be a "Rule" in the manual and absent from the public DRC. This script asks the
same question for the whole manual. It reads

  * the manual's pages (public documentation of the PDK, fetched as HTML into a folder of their own: data only),
    chapters 7 to 14: every row of every rule table, with its number, text and kind (rule or guideline), and the
    manual's own list of rules its runset does not code (Appendix B);
  * the result databases of the checks that were run on FGS (the organizers' precheck 1.8.2: main deck, antenna,
    density; our run of the CUP deck): a rule counts as evaluated if a category of its name is in a database,
    whatever its count;
  * the layers present in FGS (xor_flat.json), to say whether a rule's subject exists in this chip at all.

Output: per rule {page, id, kind, in Appendix B, evaluated by, applies}, the lists per class, and the deck
categories that match no manual rule (a check of the name mapping).

Self-test: rules known to be evaluated must be found; taking a category out of the databases must move its rule to
the not-evaluated list; every table page must yield rules.

The density deck writes a category only when a rule fails, so its rules are taken from the "Executing rule" lines
of its log.

usage: gf180/tools/venv310/bin/python -I drm_cover.py DRM_HTML_DIR MAIN.lyrdb ANTENNA.lyrdb DENSITY.lyrdb DENSITY.log CUP.lyrdb XOR_FLAT.json OUT.json
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

# pages whose tables hold rules or guidelines with numbers (chapters 7 to 14)
SKIP = {"drm_02", "drm_04_1", "drm_04_3", "drm_04_4", "drm_07", "drm_12_2", "drm_14_2", "drm_15", "drm_16"}
GUIDE_PAGES = {"drm_09_2", "drm_09_4_3", "drm_09_4_5", "drm_10_6_2", "drm_13_3", "drm_14_4_1", "drm_14_4_3", "drm_14_4_4"}
# a rule family's subject: the layer (PDK layer table) that must be present for the rule to have anything to check
NEEDS = {"DN": "12/0", "NAT": "5/0", "Y": "86/17", "EE": "88/17", "SK": "241/0", "O": "173/5", "EF": "80/5",
         "MDN": "226/0", "MDP": "226/0", "S": "108/5", "BJT": "127/5", "LVS_BJT": "118/5", "HRES": "62/0",
         "MIM": "option A", "MIMTM": "75/0", "TM": "183/0", "PM": "13/17", "MT30": "30k top metal", "ESD": "24/0",
         "MC": "11/17", "SB": "49/0", "DV": "55/0", "LPW": "204/0", "GR": "167/5", "PAD": "37/0", "CUP": "37/0",
         "LVESD": "24/5", "HVNESD": "24/5", "HVPESD": "24/5", "COLVESD": "24/5", "COHVNESD": "24/5",
         "COHVPESD": "24/5", "PRES": "110/5", "LRES": "110/5", "DE": "111/5"}
RULE_DNWELL = {"LU.1": "12/0", "LU.2": "12/0", "LU.5": "5/0", "DF.15a": "12/0", "DF.15b": "12/0", "ANT.7": "53/0",
               "ANT.13": "82/0", "MSLOT.6": "metal slot marks", "MSLOT.10": "metal slot marks", "GR.5": "solder bump",
               "LPW.4": "well resistors", "NW.7": "well resistors"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.main = 0
        self.title = None
        self.tables = []
        self.cur = self.row = self.cell = self.head = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("article", "main") or (tag == "div" and a.get("role") == "main"):
            self.main += 1
        if not self.main:
            return
        if tag == "h1":
            self.head = ""
        if tag == "table":
            self.cur = []
        if tag == "tr" and self.cur is not None:
            self.row = []
        if tag in ("td", "th") and self.row is not None:
            self.cell = ""

    def handle_endtag(self, tag):
        if not self.main:
            return
        if tag == "h1" and self.head is not None:
            if self.title is None:
                self.title = re.sub(r"\s+", " ", self.head).strip().rstrip("¶").strip()
            self.head = None
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", self.cell).strip())
            self.cell = None
        if tag == "tr" and self.row is not None:
            self.cur.append(self.row)
            self.row = None
        if tag == "table" and self.cur is not None:
            self.tables.append(self.cur)
            self.cur = None
        if tag in ("article", "main"):
            self.main -= 1

    def handle_data(self, d):
        if not self.main:
            return
        if self.head is not None:
            self.head += d
        if self.cell is not None:
            self.cell += d


def norm(raw):
    """A table's rule number as written -> a plain id ('LVESD.3 (a)' -> 'LVESD.3a', 'R.9 (1)*' -> 'GR.9')."""
    s = raw.replace("*", "").strip()
    s = re.sub(r"\s+LDMOS$", "", s).strip()
    m = re.match(r"^(.*?)\s*\(([a-z])\)$", s)                     # trailing (a) is part of the number
    if m:
        s = m.group(1) + m.group(2)
    s = re.sub(r"\s*\(\d\)$", "", s)                              # trailing (1) is a footnote mark
    s = s.replace(" ", "").replace("G_", "G.")
    if s == "R.9":
        s = "GR.9"
    return s


def is_id(s):
    if s in ("GRID", "OFFGRID", "ACUTE"):
        return True
    return bool(re.match(r"^[A-Za-z][A-Za-z0-9_.]*\.[0-9A-Za-z_]+$", s)) and not s.lower().startswith("note")


def manual(src):
    """Every numbered row of the rule tables: list of dicts; and Appendix B's ids."""
    rules, appb, pages = [], [], {}
    for f in sorted(os.listdir(src)):
        if not f.endswith(".html"):
            continue
        key = f[:-5]
        p = Page()
        p.feed(open(os.path.join(src, f), encoding="utf-8", errors="replace").read())
        pages[key] = p.title
        if key == "drm_16":
            for r in p.tables[0][1:] if p.tables else []:
                if len(r) >= 2:
                    appb.append((r[0].replace("*", "").strip() if r[0].strip("* ") else r[1], r[-1]))
            # the page's first column is a bullet; ids are in the second
            appb = [(r[1].strip(), r[2] if len(r) > 2 else "") for r in p.tables[0] if len(r) >= 2]
            continue
        if key in SKIP:
            continue
        n0 = len(rules)
        for t in p.tables:
            for r in t[1:]:
                if not r or not r[0]:
                    continue
                first = r[0]
                if first == "Guideline" and key.startswith("drm_10_4"):
                    first = "G.MIM" if key == "drm_10_4_1" else "G.MIMTM"
                rid = norm(first)
                if not is_id(rid):
                    continue
                if key == "drm_10_13" and rid == "NW.2b":
                    rid = "Y.NW.2b"
                text = r[1] if len(r) > 1 else ""
                kind = "guideline" if (key in GUIDE_PAGES or rid.startswith("G.") or any("uideline" in c for c in r)
                                       or rid in ("LU.7", "LU.8", "LU.9", "LU.10", "IO.0")) else "rule"
                rules.append({"page": key, "section": p.title, "id": rid, "text": text[:240], "kind": kind,
                              "star": "*" in r[0]})
        pages[key] = (p.title, len(rules) - n0, len(p.tables))
    return rules, appb, pages


def expand(rid):
    """Names a deck would use for a manual rule (Mn -> M1..M4, Vn -> V1..V4, per-level slot and dummy rules)."""
    m = re.match(r"^(Mn|Vn|MSLOT|DM)\.(.+)$", rid)
    if not m:
        return [rid]
    fam, rest = m.groups()
    if fam == "Mn":
        return [f"M{i}.{rest}" for i in (1, 2, 3, 4, 5)]       # the density deck names Metal5's coverage M5.4
    if fam == "Vn":
        return [f"V{i}.{rest}" for i in (1, 2, 3, 4)]
    return [f"{fam}{i}.{rest}" for i in (1, 2, 3, 4, 5)]


def categories(path):
    s = open(path, encoding="utf-8", errors="replace").read()
    return re.findall(r"<category>\s*<name>([^<]+)</name>", s)


def matches(name, cat):
    """A deck category is the manual rule if the names agree, the category possibly carrying a suffix that is not
    a digit (DF.13 <- DF.13_LV, NP.3b <- NP.3bi, V1.3 <- V1.3a, HRES.12 <- HRES.12a)."""
    a, b = name.lower(), cat.lower()
    if b == a:
        return True
    if b.startswith(a) and not b[len(a)].isdigit() and b[len(a)] != ".":
        return True
    return False


def family(rid):
    f = rid.split(".")[0]
    return {"M1": "Mn", "Vn": "Vn"}.get(f, f)


def cover(rules, appb, cats, layers):
    ant = set()
    for c in cats["antenna"]:
        ant.update(re.findall(r"ANT\.\d+", c))
    pool = [(c, k) for k in ("main", "density", "cup") for c in cats[k]
            if not c.endswith(("_ACUTE", "_OFFGRID"))]
    used = set()
    appb_ids = [a for a, _ in appb]
    for r in rules:
        hit = []
        for nm in expand(r["id"]):
            for c, k in pool:
                if matches(nm, c):
                    hit.append(c)
                    used.add(c)
        if r["id"].startswith("ANT."):
            base = re.match(r"ANT\.\d+", r["id"]).group(0)
            if base in ant:
                hit.append("antenna:" + base)
        if r["id"] in ("GRID", "OFFGRID", "ACUTE"):
            hit = [c for c in cats["main"] if c.endswith("_" + r["id"])][:1] or ([c for c in cats["main"] if c.endswith("_OFFGRID")][:1] if r["id"] == "GRID" else [])
        r["evaluated_by"] = sorted(set(hit))
        fam = family(r["id"])
        b = r["id"].replace("Mn.", "Mn.").replace("Vn.", "Vn.")
        r["appendix_b"] = any(a == b or (a.startswith(b) and not a[len(b):][:1].isdigit() and len(a) > len(b))
                              or (a.rstrip("abc-") == b) for a in appb_ids) or r["star"]
        need = RULE_DNWELL.get(r["id"]) or NEEDS.get(fam)
        if need is None:
            r["applies"], r["needs"] = True, None
        else:
            r["applies"], r["needs"] = (need in layers), need
    unused = sorted(c for c, _ in pool if c not in used)
    return unused


def summarise(rules):
    out = {"rules": len(rules), "evaluated": 0, "not_evaluated": 0, "by_class": {}}
    for r in rules:
        if r["evaluated_by"]:
            out["evaluated"] += 1
            continue
        out["not_evaluated"] += 1
        cls = ("guideline" if r["kind"] == "guideline" else "rule") + (", subject absent" if not r["applies"] else ", subject present")
        out["by_class"].setdefault(cls, []).append(r["id"])
    return out


def selftest(rules, appb, cats, layers):
    import copy
    res = {}
    base = {r["id"]: bool(r["evaluated_by"]) for r in rules}
    res["known_evaluated"] = all(base.get(k) for k in ("DF.4a", "Vn.2b", "Mn.1", "MIMTM.8a", "ANT.2", "CO.6", "NP.3b", "MSLOT.1"))
    res["known_not_evaluated"] = not any(base.get(k) for k in ("LU.3", "LU.4", "IO.1", "IO.3", "PAD.4", "PL.10"))
    c2 = copy.deepcopy(cats)
    c2["main"] = [c for c in c2["main"] if not c.startswith("NW.3")]
    r2 = copy.deepcopy(rules)
    cover(r2, appb, c2, layers)
    res["mutation_removed_NW.3"] = (not {r["id"]: bool(r["evaluated_by"]) for r in r2}["NW.3"]) and base["NW.3"]
    l2 = set(layers) | {"12/0"}
    r3 = copy.deepcopy(rules)
    cover(r3, appb, cats, l2)
    res["mutation_added_dnwell"] = {r["id"]: r["applies"] for r in r3}["LU.1"] and not {r["id"]: r["applies"] for r in rules}["LU.1"]
    return res


def main():
    src, f_main, f_ant, f_den, f_denlog, f_cup, f_xor, out = sys.argv[1:9]
    rules, appb, pages = manual(src)
    den = categories(f_den) + re.findall(r"Executing rule (\S+)", open(f_denlog, encoding="utf-8", errors="replace").read())
    cats = {"main": categories(f_main), "antenna": categories(f_ant), "density": sorted(set(den)), "cup": categories(f_cup)}
    layers = set(json.load(open(f_xor))["layers"].keys())
    unused = cover(rules, appb, cats, layers)
    st = selftest(rules, appb, cats, layers)
    summ = summarise(rules)
    empty = [k for k, v in pages.items() if isinstance(v, tuple) and v[1] == 0 and v[2] > 0 and k not in SKIP]
    res = {"pages": {k: (v if isinstance(v, str) or v is None else {"title": v[0], "rules": v[1]}) for k, v in pages.items()},
           "categories": {k: len(v) for k, v in cats.items()}, "layers": sorted(layers), "summary": summ,
           "rules": rules, "appendix_b": appb, "deck_categories_without_manual_rule": unused,
           "table_pages_without_rules": empty, "selftest": st}
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"manual rows with a number: {summ['rules']}; evaluated on FGS: {summ['evaluated']}; not evaluated: {summ['not_evaluated']}")
    for cls, ids in sorted(summ["by_class"].items()):
        print(f"\n[{cls}] {len(ids)}\n  " + " ".join(ids))
    print(f"\ndeck categories without a manual rule ({len(unused)}):\n  " + " ".join(unused))
    print("\ntable pages that gave no rule:", empty)
    print("Appendix B rows:", len(appb))
    print("selftest:", st, "ALL DETECTED" if all(st.values()) else "FAILED")


if __name__ == "__main__":
    main()
