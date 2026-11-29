"""Location validation workbook (analysis plan section 3, Validation): a seeded random sample of 60 records for the
author to check L1 (research-performing States, from affiliations) and L2 (study-site States, from title and abstract)
against the article itself. The author's columns are never filled here; the workbook is not overwritten once filled.

Output: data_local/LOCATION_VALIDATION_for_author.xlsx
Usage:  python -X utf8 -I src/05_location_validation_workbook.py
"""
import json
import os
import random

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LOC = os.path.join(REPO, "data_local", "locations")
OUT = os.path.join(REPO, "data_local", "LOCATION_VALIDATION_for_author.xlsx")
SEED, N = 20261130, 60
AUTHOR = ["l1_correct", "l1_correct_units", "l2_correct", "l2_correct_units", "author_note"]


def safe(v):
    s = "" if pd.isna(v) else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def main():
    if os.path.exists(OUT):
        old = pd.read_excel(OUT, sheet_name="validate", dtype=str, keep_default_na=False).fillna("")
        if any((old[c].str.strip() != "").any() for c in AUTHOR if c in old):
            raise SystemExit(f"{OUT} already holds author entries; not overwritten")
    L = pd.read_csv(os.path.join(LOC, "record_locations.csv"), dtype=str, keep_default_na=False).fillna("")
    works = json.load(open(os.path.join(LOC, "works.json")))
    inst = json.load(open(os.path.join(LOC, "institutions.json")))
    titles = pd.concat([pd.read_excel(os.path.join(REPO, "data_raw", "JHSR_Data_File_S1.xlsx"), sheet_name="S1f_evidence_map",
                                      header=1, dtype=str, keep_default_na=False)[["dedup_key", "title"]],
                        pd.read_csv(os.path.join(REPO, "data_local", "update", "charted_update.csv"), dtype=str, keep_default_na=False)[["dedup_key", "title"]]])
    L = L.merge(titles.drop_duplicates("dedup_key"), on="dedup_key", how="left")
    idx = sorted(random.Random(SEED).sample(range(len(L)), N))
    rows = []
    for _, r in L.iloc[idx].iterrows():
        w = works.get("doi:" + r["doi"].lower()) if r["doi"] else works.get("pmid:" + r["pmid"]) if r["pmid"] else None
        affs = []
        for a in (w or {}).get("authorships") or []:
            for i in a.get("institutions", []):
                g = (inst.get(i["id"]) or {}).get("geo") or {}
                affs.append(f"{i.get('display_name', '')} [{i.get('country_code', '')}{', ' + g.get('region', '') if g.get('region') else ''}]")
        rows.append({"dedup_key": r["dedup_key"], "link": ("https://doi.org/" + r["doi"]) if r["doi"] else
                     ("https://pubmed.ncbi.nlm.nih.gov/" + r["pmid"]) if r["pmid"] else "", "year": r["year"],
                     "title": r["title"], "coded_l1_units": r["l1_units"], "l1_status": r["l1_status"],
                     "coded_l2_units": r["l2_units"], "l2_status": r["l2_status"],
                     "openalex_affiliations": "; ".join(dict.fromkeys(affs)), **{c: "" for c in AUTHOR}})
    df = pd.DataFrame(rows).apply(lambda c: c.map(safe))
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        df.to_excel(xw, index=False, sheet_name="validate")
        pd.DataFrame({"Instructions": [
            f"A seeded random sample of {N} records (seed {SEED}) from all {len(L)} records.",
            "L1 = the States or Union Territories of the authors' Indian institutions, as printed on the article. "
            "l1_correct: yes / no (no if any State is missing or wrong; 'yes' also when the coding correctly says no Indian institution).",
            "If no, give the correct set in l1_correct_units (separate with ;).",
            "L2 = the States or UTs where samples or participants came from, named in the title or abstract. l2_correct: yes / no; "
            "judge against the title and abstract only (that is the rule); if the methods name a State the abstract does not, note it.",
            "Analysis units: 35 (Jammu and Kashmir with Ladakh as one unit).",
        ]}).to_excel(xw, index=False, sheet_name="README")
    print(f"{N} records -> {OUT}")


if __name__ == "__main__":
    main()
