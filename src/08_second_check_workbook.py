"""Second, independent location check: a blank workbook with the same 60 records as the author's validation
(src/05_location_validation_workbook.py), for a second checker who reads the States from the articles.

Blind by design: the coded States, OpenAlex affiliations and the first checker's answers are never written to it.
The checker's columns are left empty here, and a workbook that holds entries is not overwritten.

Output: data_local/LOCATION_VALIDATION_for_second_checker.xlsx
Usage:  python -X utf8 -I src/08_second_check_workbook.py
"""
import csv
import os
from urllib.parse import quote_plus

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FIRST = os.path.join(REPO, "data_local", "LOCATION_VALIDATION_for_author.xlsx")
OUT = os.path.join(REPO, "data_local", "LOCATION_VALIDATION_for_second_checker.xlsx")
N = 60
COLS = [("No.", 5), ("Year", 7), ("Title", 48), ("Open article", 15), ("PubMed", 11),
        ("A. States of the authors' Indian institutions", 32), ("B. States named as study sites (title and abstract only)", 32),
        ("C. Other Indian places named in title or abstract without their State", 27), ("D. What did you open?", 18),
        ("E. Sure?", 10), ("F. Note", 32), ("Record key (do not edit)", 24)]
ENTRY = range(6, 12)                                                    # the checker's columns, F to K
OPENED = ["Full article", "Article web page", "PubMed or abstract only", "Could not open"]
SURE = ["Yes", "No"]

RULES = [
    ("h", "Second check of record locations"),
    ("p", "The study places each research record in Indian States in two ways: where its authors work, and where its samples or "
          "participants came from. This sheet lists 60 randomly chosen records. Please find both from the article itself."),
    ("h", "Work independently"),
    ("p", "Please finish the sheet before looking at the study's own location data, the first checker's sheet, or the validation "
          "results in the manuscript and supplement, and without discussing individual records with the first author. The value of a "
          "second check depends on this. The sheet does not show any existing answers."),
    ("h", "For each record"),
    ("p", "1. Open the article with the link. If there is no direct link, use the title search. If the full article is behind a paywall, "
          "the journal's web page or PubMed usually shows the affiliations and the abstract."),
    ("p", "2. Answer A: list the State or Union Territory of every Indian institution of every author, as printed on the article. "
          "Use the campus that is printed, not the head office of the organisation. If the State is not printed, work it out from the "
          "city. Leave out institutions in other countries. If no author has an Indian institution, write NONE."),
    ("p", "3. Answer B: list each State or Union Territory that is named in the title or abstract as a place where the samples, animals or "
          "participants came from. Do not use the methods section. If none is named, or only India as a whole, write NONE."),
    ("p", "4. Answer C: if the title or abstract names a study city, district or other place but not its State, write the place "
          "here as printed, and do not add its State to answer B. Otherwise leave answer C empty."),
    ("p", "5. Answers D and E: choose from the list. If you cannot settle a record, choose No in answer E and explain in answer F."),
    ("h", "How to write the States"),
    ("p", "Separate several States with a semicolon, and list each State once. Use the names on the 'State names' sheet. Jammu and Kashmir and Ladakh "
          "count as one unit, and so do Dadra and Nagar Haveli and Daman and Diu. Use the State the place is in today."),
    ("h", "Two made-up examples"),
    ("p", "Authors from a college in Mysuru and an institute in Pune; abstract says 'milk samples from Karnataka'. "
          "A: Karnataka; Maharashtra.  B: Karnataka.  C: empty."),
    ("p", "Authors from a university in Ludhiana and one in London; abstract says 'patients at a hospital in Amritsar' and names no State. "
          "A: Punjab.  B: NONE.  C: Amritsar."),
    ("h", "When you finish"),
    ("p", "Every row should have answers A, B, D and E filled. Unfilled cells are yellow. Fill in the three lines below, save the "
          "file and return it. Please do not change the record keys or the order of the rows."),
]


def main():
    if os.path.exists(OUT):
        old = load_workbook(OUT)
        if any(old["Check"].cell(r, c).value not in (None, "") for r in range(2, N + 2) for c in ENTRY) \
                or any(old["Instructions"].cell(r, 2).value for r in range(1, 40) if old["Instructions"].cell(r, 1).value in SIGN):
            raise SystemExit(f"{OUT} already holds entries; not overwritten")
    ws = load_workbook(FIRST, read_only=True)["validate"]
    head, *rows = ws.iter_rows(values_only=True)
    first = [dict(zip(head, r)) for r in rows]
    recs = [{k: str(r[k] or "").strip() for k in ("dedup_key", "link", "year", "title")} for r in first]    # nothing else is read on
    with open(os.path.join(REPO, "data", "record_locations.csv"), encoding="utf-8") as f:
        pmid = {r["dedup_key"]: r["pmid"] for r in csv.DictReader(f)}
    assert len(recs) == N == len({r["dedup_key"] for r in recs}) and all(r["dedup_key"] in pmid for r in recs)
    with open(os.path.join(REPO, "data", "state_units.csv"), encoding="utf-8") as f:
        units = sorted({r["unit"] for r in csv.DictReader(f)})

    font, thin = "Arial", Side(style="thin", color="BFBFBF")
    wrap = Alignment(wrap_text=True, vertical="top")
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    ins.column_dimensions["A"].width, ins.column_dimensions["B"].width = 34, 76
    row = 0
    for kind, text in RULES:
        row += 1
        ins.merge_cells(start_row=row, end_row=row, start_column=1, end_column=2)
        c = ins.cell(row, 1, text)
        c.font = Font(name=font, size=14 if row == 1 else 11, bold=kind == "h")
        c.alignment = wrap
        ins.row_dimensions[row].height = (22 if row == 1 else 19) if kind == "h" else 15 * (len(text) // 108 + 1) + 4
    for label in SIGN:
        row += 1
        ins.cell(row, 1, label).font = Font(name=font, size=11, bold=True)
        ins.cell(row, 2).border = Border(bottom=thin)
        ins.row_dimensions[row].height = 22
    row += 1
    ins.cell(row, 1, "Rows complete").font = Font(name=font, size=11, bold=True)
    done = "*".join(f'(LEN(TRIM(Check!{c}2:{c}{N + 1}))>0)' for c in "FGIJ")
    ins.cell(row, 2, f'=SUMPRODUCT({done})&" of {N}"').font = Font(name=font, size=11)

    ck = wb.create_sheet("Check")
    for j, (name, width) in enumerate(COLS, 1):
        c = ck.cell(1, j, name)
        c.font, c.fill = Font(name=font, size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ck.column_dimensions[c.column_letter].width = width
    ck.row_dimensions[1].height = 54
    for i, r in enumerate(recs, 1):
        url = r["link"] or "https://scholar.google.com/scholar?q=" + quote_plus(r["title"])
        vals = [i, int(r["year"]) if r["year"].isdigit() else r["year"], r["title"], "Open article" if r["link"] else "Search by title",
                "PubMed" if pmid[r["dedup_key"]] else None] + [None] * len(ENTRY) + [r["dedup_key"]]
        for j, v in enumerate(vals, 1):
            c = ck.cell(i + 1, j, v)
            if isinstance(v, str):
                c.data_type = "s"                                       # a title starting with '=' stays text
            c.font = Font(name=font, size=8 if j == len(COLS) else 10, color="7F7F7F" if j == len(COLS) else "000000")
            c.alignment, c.border = wrap, Border(bottom=thin, right=thin)
        for j, u in ((4, url), (5, f"https://pubmed.ncbi.nlm.nih.gov/{pmid[r['dedup_key']]}/" if vals[4] else None)):
            if u:
                ck.cell(i + 1, j).hyperlink = u
                ck.cell(i + 1, j).font = Font(name=font, size=10, color="0563C1", underline="single")
        ck.row_dimensions[i + 1].height = max(42, 13.5 * (len(r["title"]) // 44 + 1) + 4, 11 * (len(r["dedup_key"]) // 24 + 1) + 4)
    for col, options in (("I", OPENED), ("J", SURE)):
        dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True)
        dv.error, dv.errorTitle = "Please choose from the list.", "Not on the list"
        dv.showErrorMessage = True
        ck.add_data_validation(dv)
        dv.add(f"{col}2:{col}{N + 1}")
    for rng in (f"F2:G{N + 1}", f"I2:J{N + 1}"):
        ck.conditional_formatting.add(rng, FormulaRule(formula=[f"LEN(TRIM({rng.split(':')[0]}))=0"],
                                                       fill=PatternFill("solid", bgColor="FFF2CC")))
    ck.freeze_panes = "D2"

    st = wb.create_sheet("State names")
    st.column_dimensions["A"].width = 46
    for i, u in enumerate(["State or Union Territory"] + units, 1):
        st.cell(i, 1, u).font = Font(name=font, size=11, bold=i == 1)
    for s in (ins, ck):
        s.page_setup.orientation = "portrait" if s is ins else "landscape"
        s.page_setup.paperSize, s.page_setup.fitToWidth, s.page_setup.fitToHeight = 9, 1, 0
        s.sheet_properties.pageSetUpPr.fitToPage = True
    ck.print_title_rows = "1:1"
    wb.save(OUT)
    print(f"{N} records, {len(units)} units -> {OUT}")


SIGN = ["Checker's name", "Date started", "Date finished"]

if __name__ == "__main__":
    main()
