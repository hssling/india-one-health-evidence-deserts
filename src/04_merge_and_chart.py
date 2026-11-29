"""Merge the author's verification decisions, report screening agreement, and chart the included update records with
the parent review's charting code, unchanged (search/jhsr_code/chart.py, chart_record).

Final decision: the author's where the record was in the workbook; otherwise the first-screen exclusion stands.
Agreement and Cohen's kappa are computed on the rows the plan specifies (all proposed includes and the seeded random
20% of proposed excludes); the extra flagged borderline excludes are reported separately. The one-sided 95% upper
bound on the share of eligible records among unchecked exclusions uses the random sample (exact binomial).

Outputs: data_local/update/charted_update.csv (with titles; read by src/03_locate.py)
         search/update_included.csv          (identifiers and charted codes; no abstracts)
         search/update_screening_summary.json
Usage:  python -X utf8 -I src/04_merge_and_chart.py
"""
import importlib.util
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UPD = os.path.join(REPO, "data_local", "update")
JC = os.path.join(REPO, "search", "jhsr_code")
sys.path.insert(0, JC)
spec = importlib.util.spec_from_file_location("chart", os.path.join(JC, "chart.py"))
chart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chart)


def kappa(a, b):
    po = (a == b).mean()
    pe = sum((a == v).mean() * (b == v).mean() for v in set(a) | set(b))
    return po, (po - pe) / (1 - pe)


def main():
    w = pd.read_excel(os.path.join(REPO, "data_local", "UPDATE_SCREENING_for_author.xlsx"), sheet_name="verify", dtype=str, keep_default_na=False).fillna("")
    w["author_decision"] = w["author_decision"].str.strip().str.lower()
    w["author_code"] = w["author_code"].str.strip().str.upper()
    assert set(w["author_decision"]) <= {"include", "exclude"} and (w["author_decision"] != "").all(), "workbook incomplete"
    assert ((w["author_decision"] == "include") | (w["author_code"].isin(["E1", "E2", "E3", "E4", "E5"]))).all()
    agr = w[w["why_in_workbook"].isin(["proposed include", "random 20% of proposed excludes"])]
    po, k = kappa(agr["ai_decision"].str.strip().str.lower(), agr["author_decision"])
    rnd = w[w["why_in_workbook"] == "random 20% of proposed excludes"]
    missed = int((rnd["author_decision"] == "include").sum())
    n = len(rnd)
    # exact one-sided 95% upper bound (Clopper-Pearson)
    from scipy.stats import beta
    ub = 1.0 if missed == n else float(beta.ppf(0.95, missed + 1, n - missed))
    fs = pd.read_csv(os.path.join(REPO, "search", "update_first_screen.csv"), dtype=str, keep_default_na=False).fillna("")
    summ = {
        "gate_passing": len(fs), "first_screen_include": int((fs["decision"].str.lower() == "include").sum()),
        "first_screen_exclude": int((fs["decision"].str.lower() == "exclude").sum()),
        "workbook_rows": len(w), "author_include": int((w["author_decision"] == "include").sum()),
        "author_exclude_by_code": w.loc[w["author_decision"] == "exclude", "author_code"].value_counts().to_dict(),
        "agreement_rows": len(agr), "percent_agreement": round(100 * po, 1), "cohen_kappa": round(k, 2),
        "proposed_includes_overturned": int(((w["ai_decision"] == "include") & (w["author_decision"] == "exclude")).sum()),
        "random_exclude_sample": n, "random_excludes_overturned": missed,
        "missed_eligible_upper95_one_sided": round(ub, 3),
        "flagged_borderline_excludes": int((w["why_in_workbook"].str.startswith("borderline")).sum()),
        "flagged_borderline_overturned": int(((w["why_in_workbook"].str.startswith("borderline")) & (w["author_decision"] == "include")).sum()),
    }
    inc_keys = set(w.loc[w["author_decision"] == "include", "dedup_key"])
    recs = pd.read_csv(os.path.join(UPD, "new_gate_passing.csv"), dtype=str, keep_default_na=False).fillna("")
    inc = recs[recs["dedup_key"].isin(inc_keys)]
    assert len(inc) == len(inc_keys)
    charted = pd.DataFrame([chart.chart_record(r, False) for r in inc.to_dict("records")])
    charted.to_csv(os.path.join(UPD, "charted_update.csv"), index=False)
    charted.drop(columns=["title"]).to_csv(os.path.join(REPO, "search", "update_included.csv"), index=False)
    summ["included_update_records"] = len(charted)
    summ["included_amr_linked"] = int(charted["arms"].str.contains("ZA|NA").sum())
    json.dump(summ, open(os.path.join(REPO, "search", "update_screening_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
