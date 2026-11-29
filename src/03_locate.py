"""Locate every record: L1 research-performing State(s) from OpenAlex affiliations, L2 study-site State(s) from the
parent review's name-matching rule (analysis plan section 3). Coding only: no distribution is tabulated here.

Records: the parent evidence map's Indian records (Data File S1, sheet S1f_evidence_map) plus, when present, the
update records the author included (data_local/update/charted_update.csv, written by src/04 after verification).

L1  For each record's OpenAlex work, every authorship institution with country IN is placed in a State from the
    institution's geo.region and mapped to the 35 analysis units (data/state_units.csv). Fractional weight: 1 divided
    equally among the record's distinct units. Also kept: the unit of the first author with an Indian institution
    (sensitivity analysis) and flags for foreign-only and unlocated records.
L2  The parent review's 'states' field (exact name match in title and abstract), mapped to units; more than five
    units counts as multi-State and is kept out of State shares.

Outputs (data_local/locations/): works.json (OpenAlex cache), institutions.json, record_locations.csv
Usage:  python -X utf8 -I src/03_locate.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LOC = os.path.join(REPO, "data_local", "locations")
PARENT = os.path.join(REPO, "data_raw", "JHSR_Data_File_S1.xlsx")
UPDATE = os.path.join(REPO, "data_local", "update", "charted_update.csv")
sys.path.insert(0, HERE)
from oa_keys import KeyRing, open_url  # noqa: E402
import l1_fallback as fb  # noqa: E402  deviations D2 and D3
JHSR_INCLUDED = r"D:/AI Book and Content Writer/One_Health_Nutrition_AMR_Manuscript/jhsr/search/included_records.csv"  # parent abstracts (local)

KEYS = KeyRing()
UA = {"User-Agent": "india-one-health-evidence-deserts/0.1 (locations)"}


def oa(url):
    """GET an OpenAlex URL with the current key; rotate keys on a budget refusal; retry truncated bodies."""
    for k in range(8):
        try:
            body = open_url(url, UA, KEYS)                 # key only to api.openalex.org, never on redirects
            return json.loads(body)
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].lower()
            if e.code == 429 and b"budget" in msg and KEYS.rotate():
                print("  " + KEYS.status())
                continue
            if e.code in (429, 503) and k < 7:
                time.sleep(10 * (k + 1))
                continue
            raise
        except (json.JSONDecodeError, urllib.error.URLError, TimeoutError):
            time.sleep(3 * (k + 1))
    raise SystemExit("OpenAlex request failed repeatedly: " + url[:100])


def records():
    m = pd.read_excel(PARENT, sheet_name="S1f_evidence_map", header=1, dtype=str, keep_default_na=False).fillna("")
    m = m[m["setting"] == "India"].assign(source="parent")
    if os.path.exists(UPDATE):
        u = pd.read_csv(UPDATE, dtype=str, keep_default_na=False).fillna("").assign(source="update")
        m = pd.concat([m, u[[c for c in m.columns if c in u.columns]]], ignore_index=True)
    return m


def fetch_works(R):
    path = os.path.join(LOC, "works.json")
    works = json.load(open(path)) if os.path.exists(path) else {}
    sel = "&select=id,doi,ids,authorships,publication_year&per-page=50"
    dois = sorted({d.lower() for d in R["doi"] if d and "doi:" + d.lower() not in works})
    for i in range(0, len(dois), 50):
        j = oa("https://api.openalex.org/works?filter=doi:" + urllib.parse.quote("|".join(dois[i:i + 50]), safe="|:/") + sel)
        for w in j["results"]:
            works["doi:" + (w.get("doi") or "").replace("https://doi.org/", "").lower()] = w
        time.sleep(0.2)
    pm = sorted({p for d, p in zip(R["doi"], R["pmid"]) if p and not d and "pmid:" + p not in works})
    for i in range(0, len(pm), 50):
        j = oa("https://api.openalex.org/works?filter=pmid:" + "|".join(pm[i:i + 50]) + sel)
        for w in j["results"]:
            works["pmid:" + str((w.get("ids") or {}).get("pmid", "")).rsplit("/", 1)[-1]] = w
        time.sleep(0.2)
    json.dump(works, open(path, "w"))
    return works


def fetch_institutions(ids):
    path = os.path.join(LOC, "institutions.json")
    inst = json.load(open(path)) if os.path.exists(path) else {}
    todo = sorted(i for i in ids if i not in inst)
    for k in range(0, len(todo), 50):
        j = oa("https://api.openalex.org/institutions?per-page=50&select=id,display_name,geo,type&filter=openalex_id:"
               + "|".join(t.rsplit("/", 1)[-1] for t in todo[k:k + 50]))
        for x in j["results"]:
            inst[x["id"]] = x
        time.sleep(0.2)
    json.dump(inst, open(path, "w"))
    return inst


def main():
    os.makedirs(LOC, exist_ok=True)
    R = records()
    units = pd.read_csv(os.path.join(REPO, "data", "state_units.csv")).set_index("name")["unit"].to_dict()
    works = fetch_works(R)

    def work_of(r):
        w = works.get("doi:" + r["doi"].lower()) if r["doi"] else works.get("pmid:" + r["pmid"]) if r["pmid"] else None
        return w or works.get("title:" + r["dedup_key"]) or None

    # D2(a): records not in OpenAlex by DOI/PMID are looked up by title (cached, including misses)
    for _, r in R.iterrows():
        if not work_of(r) and ("title:" + r["dedup_key"]) not in works:
            works["title:" + r["dedup_key"]] = fb.title_lookup(r.get("title", ""), r["year"], oa) or {}
            time.sleep(0.2)
    json.dump(works, open(os.path.join(LOC, "works.json"), "w"))
    ind_ids = {i["id"] for w in works.values() for a in (w.get("authorships") or []) for i in a.get("institutions", [])
               if i.get("country_code") == "IN"}
    inst = fetch_institutions(ind_ids)
    M = fb.Matcher(os.path.join(REPO, "data", "state_units.csv"), os.path.join(REPO, "data", "city_units.csv"))

    # D2(b): PubMed affiliations for records without an Indian institution in OpenAlex (cached)
    def has_in(w):
        return any(i.get("country_code") == "IN" for a in (w or {}).get("authorships") or [] for i in a.get("institutions", []))
    pa_path = os.path.join(LOC, "pubmed_affiliations.json")
    pub = json.load(open(pa_path)) if os.path.exists(pa_path) else {}
    need = sorted({r["pmid"] or str(((work_of(r) or {}).get("ids") or {}).get("pmid", "")).rsplit("/", 1)[-1]
                   for _, r in R.iterrows() if not has_in(work_of(r))} - set(pub) - {""})

    def ncbi_post(url, fields):
        req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(), headers=UA)   # no key to NCBI
        return urllib.request.urlopen(req, timeout=120).read().decode("utf-8", "replace")
    if need:
        got = fb.pubmed_affiliations(need, ncbi_post)
        pub.update({p_: got.get(p_, []) for p_ in need})
        json.dump(pub, open(pa_path, "w"))

    # D3: L2 recomputed from title and abstract with the parent rule after masking 'New Delhi metallo'
    sys.path.insert(0, os.path.join(REPO, "search", "jhsr_code"))
    import importlib.util as _iu
    _sp = _iu.spec_from_file_location("chart", os.path.join(REPO, "search", "jhsr_code", "chart.py"))
    chart = _iu.module_from_spec(_sp)
    _sp.loader.exec_module(chart)
    abst = pd.concat([pd.read_csv(JHSR_INCLUDED, dtype=str, encoding="utf-8-sig", keep_default_na=False)[["dedup_key", "title", "abstract"]],
                      pd.read_csv(os.path.join(REPO, "data_local", "update", "new_gate_passing.csv"), dtype=str, keep_default_na=False)[["dedup_key", "title", "abstract"]]]
                     ).fillna("").drop_duplicates("dedup_key").set_index("dedup_key")
    l2_changed = []
    campus_fix = []
    unmapped = set()
    rows = []
    for _, r in R.iterrows():
        w = work_of(r)
        l1, first, any_inst, foreign = [], "", False, False
        if w:
            for a in w.get("authorships") or []:
                ins_in = [i for i in a.get("institutions", []) if i.get("country_code") == "IN"]
                raw_hit = M.units_in_affiliation(" ; ".join(a.get("raw_affiliation_strings") or []))
                for i in a.get("institutions", []):
                    any_inst = True
                    if i.get("country_code") != "IN":
                        foreign = True
                        continue
                    reg = ((inst.get(i["id"]) or {}).get("geo") or {}).get("region") or ""
                    u = units.get(reg)
                    if not u:
                        unmapped.add(reg)
                        continue
                    # D7: OpenAlex places multi-campus bodies at headquarters; when a single-institution authorship's
                    # own affiliation text names exactly one other State/UT (or mapped city), use that place
                    if len(ins_in) == 1 and len(raw_hit) == 1 and raw_hit[0] != u:
                        u = raw_hit[0]
                        campus_fix.append(r["dedup_key"])
                    l1.append(u)
                    first = first or u
        l1u = sorted(set(l1))
        method = "institution" if l1u else ""
        if not l1u:                                       # D2(b): affiliation text, OpenAlex raw strings then PubMed
            pm = r["pmid"] or str(((w or {}).get("ids") or {}).get("pmid", "")).rsplit("/", 1)[-1]
            affs = fb.raw_affiliations(w) + pub.get(pm, [])
            hits = [M.units_in_affiliation(a) for a in affs]
            if r["year"] and int(r["year"]) <= 2014:          # pre-bifurcation Andhra Pradesh (plan s3) on affiliation text
                hits = [fb.split_old_andhra(a, h) if "Andhra Pradesh" in h else h for a, h in zip(affs, hits)]
            l1u = sorted({u for h in hits for u in h})
            first = next((h[0] for h in hits if h), "")
            if l1u:
                method = "affiliation_text"
            elif affs and not any(M.is_indian(a) for a in affs):
                foreign = True
        old_l2 = sorted({units.get(s.strip(), "?" + s.strip()) for s in r["states"].split(";") if s.strip()})
        if r["dedup_key"] in abst.index:
            t = abst.loc[r["dedup_key"]]
            l2u = fb.l2_units(t["title"] + ". " + t["abstract"], chart, units)
            if "Andhra Pradesh" in l2u and r["year"] and int(r["year"]) <= 2014:   # plan s3: pre-bifurcation Andhra Pradesh
                l2u = fb.split_old_andhra(t["title"] + ". " + t["abstract"], l2u)
            if l2u != old_l2:
                l2_changed.append((r["dedup_key"], "; ".join(old_l2), "; ".join(l2u)))
        else:
            l2u = old_l2
        rows.append({"dedup_key": r["dedup_key"], "source": r["source"], "doi": r["doi"], "pmid": r["pmid"],
                     "year": r["year"], "era": r["era"], "arms": r["arms"], "compartments": r["compartments"],
                     "amr_linked": "yes" if ("ZA" in r["arms"] or "NA" in r["arms"]) else "no",
                     "openalex_matched": "yes" if w else "no",
                     "l1_units": "; ".join(l1u), "l1_n": len(l1u), "l1_first_unit": first, "l1_method": method,
                     "l1_status": "located" if l1u else ("foreign_only" if foreign else ("no_institution" if w else "not_in_openalex")),
                     "l2_units": "; ".join(l2u), "l2_n": len(l2u),
                     "l2_status": "none" if not l2u else ("multi_state" if len(l2u) > 5 else "located")})
    out = pd.DataFrame(rows)
    bad = sorted(x for x in set("; ".join(out["l2_units"]).split("; ")) if x.startswith("?"))
    if unmapped - {""} or bad:
        raise SystemExit(f"names without a unit - add them to data/state_units.csv: L1 {sorted(unmapped - {''})} L2 {bad}")
    out.to_csv(os.path.join(LOC, "record_locations.csv"), index=False)
    pd.DataFrame(l2_changed, columns=["dedup_key", "l2_parent_rule", "l2_after_D3"]).to_csv(os.path.join(LOC, "l2_changed_by_D3.csv"), index=False)
    print(f"L2 changed by D3 masking: {len(l2_changed)} records; L1 by method: {out['l1_method'].value_counts().to_dict()}; "
          f"D7 campus placements: {len(campus_fix)} authorships in {len(set(campus_fix))} records")
    pd.Series(sorted(set(campus_fix)), name="dedup_key").to_csv(os.path.join(LOC, "d7_campus_records.csv"), index=False)
    print(f"records {len(out)} | OpenAlex matched {(out.openalex_matched == 'yes').sum()} | "
          f"L1 located {(out.l1_status == 'located').sum()} | L2 located {(out.l2_status == 'located').sum()} | {KEYS.status()}")


if __name__ == "__main__":
    main()
