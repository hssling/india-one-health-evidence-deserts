"""Author verification workbook for the update search (docs/SEARCH_STRATEGY.md, step 3).

Rows: every record the first screen proposed to include, and a seeded random 20% of those it proposed to exclude.
The author fills author_decision (include / exclude), author_code (E1-E5 when excluding) and, if wanted, author_note.
The author's decision is final. This script never fills the author columns, protects against spreadsheet formula
injection, and refuses to overwrite a workbook in which any author column has been filled.

Inputs : data_local/update/new_gate_passing.csv, data_local/update/screen/first_screen_batch_*.csv
Outputs: data_local/UPDATE_SCREENING_for_author.xlsx
         search/update_first_screen.csv   (decisions and reasons, no abstracts)

Usage:  python -X utf8 -I src/02_verification_workbook.py
"""
import glob
import os
import random

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UPD = os.path.join(REPO, "data_local", "update")
OUT = os.path.join(REPO, "data_local", "UPDATE_SCREENING_for_author.xlsx")
SEED = 20261129
AUTHOR_COLS = ["author_decision", "author_code", "author_note"]


def safe(v):
    """Stop text that starts with = + - @ from being read as a spreadsheet formula."""
    s = "" if pd.isna(v) else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def guard():
    if os.path.exists(OUT):
        old = pd.read_excel(OUT, dtype=str, keep_default_na=False).fillna("")
        if any((old.get(c, pd.Series(dtype=str, keep_default_na=False)).str.strip() != "").any() for c in AUTHOR_COLS):
            raise SystemExit(f"{OUT} already holds author decisions; not overwritten")


def main():
    guard()
    recs = pd.read_csv(os.path.join(UPD, "new_gate_passing.csv"), dtype=str, keep_default_na=False).fillna("")
    fs = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in sorted(glob.glob(os.path.join(UPD, "screen", "first_screen_batch_*.csv")))]).fillna("")
    fs["decision"] = fs["decision"].str.strip().str.lower()
    assert set(fs["decision"]) <= {"include", "exclude"}, set(fs["decision"])
    assert fs["dedup_key"].is_unique and set(fs["dedup_key"]) == set(recs["dedup_key"]), "first screen does not cover every record once"
    fs.to_csv(os.path.join(REPO, "search", "update_first_screen.csv"), index=False)
    m = recs.merge(fs, on="dedup_key")
    inc = m[m["decision"] == "include"]
    exc = m[m["decision"] == "exclude"]
    k = round(0.2 * len(exc))
    sample = exc.loc[sorted(random.Random(SEED).sample(list(exc.index), k))]
    fl = pd.read_csv(os.path.join(UPD, "screen", "flags.csv"), dtype=str, keep_default_na=False) if os.path.exists(os.path.join(UPD, "screen", "flags.csv"))         else pd.DataFrame(columns=["dedup_key", "ai_flag"])
    flagged_exc = exc[exc["dedup_key"].isin(fl["dedup_key"]) & ~exc.index.isin(sample.index)]
    wb = pd.concat([inc.assign(why_in_workbook="proposed include"),
                    sample.assign(why_in_workbook="random 20% of proposed excludes"),
                    flagged_exc.assign(why_in_workbook="borderline exclude flagged by the screener (not in agreement sample)")])
    wb = wb.merge(fl, on="dedup_key", how="left").fillna({"ai_flag": ""})
    wb = wb.assign(**{c: "" for c in AUTHOR_COLS})
    cols = ["dedup_key", "why_in_workbook", "decision", "code", "reason", "ai_flag"] + AUTHOR_COLS + ["year", "journal", "doi", "pmid", "title", "abstract"]
    wb = wb[cols].rename(columns={"decision": "ai_decision", "code": "ai_code", "reason": "ai_reason"})
    wb = wb.apply(lambda c: c.map(safe))
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        wb.to_excel(xw, index=False, sheet_name="verify")
        pd.DataFrame({"Instructions": [
            "Fill author_decision (include or exclude) for every row; your decision is final.",
            "When excluding, give author_code: E1 setting, E2 concept, E3 scope, E4 source type, E5 duplicate (parent review Table S1).",
            "Uncertain on title and abstract: include (inclusive rule).",
            f"Rows: all {len(inc)} proposed includes, a seeded random {k} of {len(exc)} proposed excludes (seed {SEED}; agreement "
            f"and kappa use these), and {len(flagged_exc)} further borderline excludes the screener flagged for your attention.",
            "ai_flag: the screener's note where it was unsure; please look at these rows with particular care.",
        ]}).to_excel(xw, index=False, sheet_name="README")
    print(f"first screen: {len(inc)} include, {len(exc)} exclude; workbook rows {len(wb)} "
          f"({len(inc)} includes + {k} random excludes + {len(flagged_exc)} flagged excludes; {int((wb['ai_flag'] != '').sum())} flagged) -> {OUT}")


if __name__ == "__main__":
    main()
