"""
Stage 2 preparation: deterministic eligibility checks on the records that passed the three
automated gates, plus the reading sheets used for record-by-record eligibility assessment.

Deterministic checks (applied before any reading):
  S2_source_type   publication types outside the protocol's eligible set: preprints, theses and
                   dissertations, conference abstracts and papers, editorials, books and book
                   chapters, errata and retraction notices. The protocol admits peer-reviewed
                   journal literature and named policy/surveillance documents only.
  S2_duplicate     second and later versions of the same work that survived identifier-based
                   deduplication because the versions carried different identifiers (preprint
                   and journal version, conference abstract and full article, DOI-less copy).
                   Detected by normalized-title similarity >= 0.90 within the gate-passing set;
                   the journal version with an abstract is kept. Every proposed pair is listed
                   in search/stage2_duplicate_pairs.csv for checking.

Outputs:
  search/stage2_deterministic.csv   dedup_key, s2_rule, s2_detail  (one row per gate-passing record)
  search/stage2_duplicate_pairs.csv kept_key, dropped_key, similarity, titles
  build/stage2_reading/batch_XX.txt compact reading sheets for records not removed above

Usage:  python stage2_prepare.py
"""
import csv
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SEARCH = os.path.join(ROOT, "search")
READ_DIR = os.path.join(ROOT, "build", "stage2_reading")

INELIGIBLE_PTYPE = {
    "preprint": "preprint",
    "dissertation": "thesis or dissertation",
    "conference-abstract": "conference abstract",
    "conference-paper": "conference paper",
    "editorial": "editorial",
    "book": "book",
    "book-chapter": "book chapter",
    "erratum": "erratum",
    "retraction": "retraction notice",
    "letter": None,          # letters may report data; assessed by reading
}
ERRATUM_RX = re.compile(r"^(erratum|correction to|corrigendum|retraction|retracted)\b", re.I)
PREPRINT_DOI_RX = re.compile(r"^10\.(21203/rs|1101/|20944/preprints|22541/au|31219/osf|"
                             r"2139/ssrn|17605/osf|36227/techrxiv)", re.I)


# Title pairs that clear the similarity threshold but are different works, checked by reading.
DISCRIMINATING = {"typhi", "paratyphi"}


def norm_title(t):
    t = re.sub(r"<[^>]+>", "", t or "").lower()
    t = re.sub(r"^\s*(a\d+|\d+)\s+", "", t)       # leading abstract numbers ("775 An ...")
    return re.sub(r"[^a-z0-9 ]", "", t).strip()


def source_type_rule(r):
    pt = (r.get("ptype") or "").strip().lower()
    if pt in INELIGIBLE_PTYPE and INELIGIBLE_PTYPE[pt]:
        return INELIGIBLE_PTYPE[pt]
    if ERRATUM_RX.search(r.get("title") or "") or "erratum" in pt or "retraction" in pt:
        return "erratum or retraction notice"
    if PREPRINT_DOI_RX.search(r.get("doi") or ""):
        return "preprint"
    return None


def quality(r):
    """Rank versions of the same work: journal article with abstract and PMID first."""
    pt = (r.get("ptype") or "").lower()
    return (0 if source_type_rule(r) is None else 1,
            0 if r.get("pmid") else 1,
            -len(r.get("abstract") or ""),
            0 if "journal article" in pt or pt == "article" else 1)


def find_duplicates(rows):
    keyed = sorted(((norm_title(r["title"]), i) for i, r in enumerate(rows)), key=lambda x: x[0])
    groups, parent = [], list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    # Compare each title with its neighbors in sorted order and with titles sharing a prefix;
    # a window of 6 catches versions whose titles differ only in punctuation or a subtitle.
    pairs = []
    for a in range(len(keyed)):
        for b in range(a + 1, min(a + 7, len(keyed))):
            ta, ia = keyed[a]
            tb, ib = keyed[b]
            if not ta or not tb or len(ta) < 25:
                continue
            s = difflib.SequenceMatcher(None, ta, tb).ratio()
            if s >= 0.90 and DISCRIMINATING & (set(ta.split()) ^ set(tb.split())):
                continue
            if s >= 0.90:
                ya, yb = rows[ia].get("year") or "0", rows[ib].get("year") or "0"
                if abs(int(ya or 0) - int(yb or 0)) <= 3:
                    pairs.append((ia, ib, s))
                    parent[root(ib)] = root(ia)
    clusters = {}
    for i in range(len(rows)):
        clusters.setdefault(root(i), []).append(i)
    out = []
    for members in clusters.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda i: quality(rows[i]))
        keep = members[0]
        for d in members[1:]:
            sim = max((s for a, b, s in pairs if {a, b} == {keep, d}), default=None)
            if sim is None:
                sim = difflib.SequenceMatcher(None, norm_title(rows[keep]["title"]),
                                              norm_title(rows[d]["title"])).ratio()
            out.append((keep, d, sim))
    return out


def domain_hits(text):
    """First matched core term per domain, so a reader can see what carried a record through."""
    from screen import CORE_RX
    out = []
    for d, tag in (("NUT", "N"), ("ZOO_INF", "Z"), ("ZOO_PROD", "P"), ("AMR", "A")):
        m = CORE_RX[d].search(text)
        if m:
            out.append("%s:%s" % (tag, m.group(0).lower()[:18]))
    return " ".join(out)


def india_snippet(text):
    m = re.search(r"[^.]{0,90}\b(India|Indian)\b[^.]{0,60}", text)
    return re.sub(r"\s+", " ", m.group(0)).strip() if m else ""


def main():
    rows = list(csv.DictReader(open(os.path.join(SEARCH, "screening_workbook.csv"),
                                    encoding="utf-8-sig")))
    pool = {r["dedup_key"]: r for r in csv.DictReader(
        open(os.path.join(SEARCH, "pool_dedup.csv"), encoding="utf-8"))}

    rule = {}
    for r in rows:
        st = source_type_rule(r)
        if st:
            rule[r["dedup_key"]] = ("S2_source_type", st)

    dup_rows = []
    for keep, drop, sim in find_duplicates(rows):
        k, d = rows[keep], rows[drop]
        dup_rows.append({"kept_key": k["dedup_key"], "dropped_key": d["dedup_key"],
                         "similarity": "%.3f" % sim, "kept_title": k["title"],
                         "dropped_title": d["title"], "kept_ptype": k["ptype"],
                         "dropped_ptype": d["ptype"]})
        if d["dedup_key"] not in rule:
            rule[d["dedup_key"]] = ("S2_duplicate", "version of " + k["dedup_key"])

    with open(os.path.join(SEARCH, "stage2_duplicate_pairs.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dup_rows[0].keys()) if dup_rows else ["kept_key"])
        w.writeheader()
        w.writerows(dup_rows)

    with open(os.path.join(SEARCH, "stage2_deterministic.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dedup_key", "s2_rule", "s2_detail"])
        for r in rows:
            a, b = rule.get(r["dedup_key"], ("", ""))
            w.writerow([r["dedup_key"], a, b])

    # Reading sheets for everything not removed deterministically.
    os.makedirs(READ_DIR, exist_ok=True)
    for f in os.listdir(READ_DIR):
        os.remove(os.path.join(READ_DIR, f))
    to_read = [r for r in rows if r["dedup_key"] not in rule]
    size = 150
    for b in range(0, len(to_read), size):
        lines = []
        for j, r in enumerate(to_read[b:b + size]):
            text = (r["title"] or "") + ". " + re.sub(r"<[^>]+>", "", r["abstract"] or "")
            mech = "P5_mechanism" in pool[r["dedup_key"]]["queries"]
            lines.append("%d|%s|%s|%s|%s%s" % (
                b + j, r["title"][:200], (r["journal"] or "")[:35], domain_hits(text),
                "MECH|" if mech else "", india_snippet(text)[:130]))
        open(os.path.join(READ_DIR, "batch_%02d.txt" % (b // size)), "w",
             encoding="utf-8").write("\n".join(lines) + "\n")
    with open(os.path.join(READ_DIR, "index.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx", "dedup_key"])
        for i, r in enumerate(to_read):
            w.writerow([i, r["dedup_key"]])

    n_st = sum(1 for v in rule.values() if v[0] == "S2_source_type")
    n_du = sum(1 for v in rule.values() if v[0] == "S2_duplicate")
    print("gate-passing records          :", len(rows))
    print("  ineligible source type      :", n_st)
    print("  duplicate versions          :", n_du)
    print("  carried to reading          :", len(to_read))


if __name__ == "__main__":
    main()
