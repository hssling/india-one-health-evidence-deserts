"""Burden layers A (animal) and F (food) from Basic Animal Husbandry Statistics 2023 (DAHD; data_raw/burden/bahs2023.pdf).

A  20th Livestock Census 2019 State counts as reprinted in BAHS 2023 Table 47 (the census All India Report PDF is
   image-only; administrative note N3). Livestock units with the plan's FAO South Asia coefficients: cattle 0.5,
   buffalo 0.5, sheep 0.1, goats 0.1, pigs 0.2, poultry 0.01. Table 47 is printed rotated; cells are placed by word
   coordinates against the column headers.
F  2022-23 State estimates of milk (Table 2, '000 tonnes), eggs (Table 20, lakh numbers) and meat (Table 29, '000
   tonnes); the food share of a unit is the mean of its three production shares.
Every column is checked against the printed All India total. Units: 35 (data/state_units.csv; D1).
Outputs: data/burden/livestock_2019.csv, data/burden/production_2022_23.csv
"""
import collections
import os
import re

import fitz
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PDF = os.path.join(REPO, "data_raw", "burden", "bahs2023.pdf")
LU = {"cattle": 0.5, "buffalo": 0.5, "sheep": 0.1, "goats": 0.1, "pigs": 0.2, "poultry": 0.01}
ALIAS = {"A & N Islands": "Andaman and Nicobar Islands", "A&N Islands": "Andaman and Nicobar Islands",
         "D&N Haveli": "Dadra and Nagar Haveli", "Daman & Diu": "Daman and Diu", "Jammu And Kashmir": "Jammu and Kashmir",
         "Jammu & Kashmir": "Jammu and Kashmir", "Dadra & Nagar Haveli": "Dadra and Nagar Haveli",
         "Dadra and Nagar Haveli and Daman & Diu": "Dadra and Nagar Haveli and Daman and Diu",
         "DNH and DD": "Dadra and Nagar Haveli and Daman and Diu", "DNH & DD": "Dadra and Nagar Haveli and Daman and Diu",
         "Dadra & Nagar Haveli and Daman & Diu": "Dadra and Nagar Haveli and Daman and Diu",
         "Daman & Diu and D&N Haveli": "Dadra and Nagar Haveli and Daman and Diu"}
NUM = re.compile(r"^-?[\d,]+(\.\d+)?$")


def page_with(doc, title):
    pg = [i for i in range(doc.page_count) if title in doc[i].get_text()]
    return doc[pg[-1]]                                   # last hit: the table itself, not the contents list


def unit_map():
    u = pd.read_csv(os.path.join(REPO, "data", "state_units.csv")).set_index("name")["unit"].to_dict()
    def f(n):
        n = re.sub(r"[*#@$†‡]+", "", n).strip()                  # footnote markers
        return u.get(ALIAS.get(n, n))
    return f


def livestock(doc):
    p = page_with(doc, "Table 47: Total Number of Livestock and Poultry")
    cols = {"sno": 708, "state": 658, "cattle": 597, "buffalo": 551, "sheep": 510, "goats": 467, "pigs": 425,
            "horses": 385, "mules": 339, "donkeys": 302, "camel": 264, "yaks": 231, "mithun": 198, "total_livestock": 155,
            "poultry": 105}
    rows = collections.defaultdict(list)
    for w in p.get_text("words"):
        xc = (w[0] + w[2]) / 2
        if xc > 100:
            rows[round(xc)].append(w)
    merged = []
    for k in sorted(rows):
        if merged and k - merged[-1][0] <= 5:
            merged[-1][1].extend(rows[k])
        else:
            merged.append([k, list(rows[k])])
    recs = []
    for _, ws in merged:
        cell = collections.defaultdict(list)
        namew = []
        for w in ws:
            yc = (w[1] + w[3]) / 2
            if 620 < yc < 735 and not NUM.match(w[4]):     # name words straddle the S.No. and State columns;
                namew.append((-w[1], w[4]))                # the running page header sits above y = 735
                continue
            cell[min(cols, key=lambda c: abs(cols[c] - yc))].append((-w[1], w[4]))
        txt = {c: [t for _, t in sorted(v)] for c, v in cell.items()}
        name = " ".join(t for _, t in sorted(namew))
        if not name or not all(any(NUM.match(t) for t in txt.get(c, [])) for c in LU):
            continue
        r = {"name": name}
        for c in LU:
            r[c] = int(next(t for t in txt[c] if NUM.match(t)).replace(",", ""))
        recs.append(r)
    df = pd.DataFrame(recs)
    if os.environ.get("B4_DEBUG"):
        print(len(df), df[["name", "cattle"]].to_string())
    india = df[df["name"].str.contains("India")].iloc[0]
    df = df[~df["name"].str.contains("India")]
    for c in LU:
        assert abs(df[c].sum() - india[c]) <= 0.001 * india[c], (c, df[c].sum(), india[c])
    return df


def production(doc, title, label):
    p = page_with(doc, title)
    W = p.get_text("words")
    xcol = max((w for w in W if w[4].startswith("2022-23")), key=lambda w: w[1])        # column header (not the title)
    xc = (xcol[0] + xcol[2]) / 2
    rows = collections.defaultdict(list)
    for w in W:
        if w[1] > xcol[3]:
            rows[round((w[1] + w[3]) / 2 / 3)].append(w)
    recs = []
    for _, ws in sorted(rows.items()):
        ws = sorted(ws, key=lambda w: w[0])
        name = " ".join(w[4] for w in ws if (w[0] + w[2]) / 2 < 200 and not NUM.match(w[4]))
        vals = [w for w in ws if NUM.match(w[4]) and (w[0] + w[2]) / 2 > 200]
        if not vals:
            continue
        if not name or name.startswith("D&N") or name == "and":       # a name printed on two lines sits beside the numbers
            near = [w[4] for w in W if (w[0] + w[2]) / 2 < 200 and not NUM.match(w[4])
                    and abs((w[1] + w[3]) / 2 - (vals[0][1] + vals[0][3]) / 2) < 14]
            name = " ".join(near) or name
        v = min(vals, key=lambda w: abs((w[0] + w[2]) / 2 - xc))
        if abs((v[0] + v[2]) / 2 - xc) > 25:
            continue
        recs.append({"name": name.strip(), label: float(v[4].replace(",", ""))})
    df = pd.DataFrame(recs)
    india = df[df["name"].str.contains("India")]
    assert len(india) == 1, (label, df.tail())
    tot = india.iloc[0][label]
    df = df[~df["name"].str.contains("India")]
    assert abs(df[label].sum() - tot) <= 0.002 * tot, (label, df[label].sum(), tot)
    return df


def main():
    doc = fitz.open(PDF)
    um = unit_map()
    L = livestock(doc)
    L["unit"] = L["name"].map(um)
    assert L["unit"].notna().all(), L[L["unit"].isna()]["name"].tolist()
    L = L.groupby("unit", as_index=False)[list(LU)].sum()
    assert len(L) == 35, len(L)
    L["livestock_units"] = sum(L[c] * k for c, k in LU.items())
    L.to_csv(os.path.join(REPO, "data", "burden", "livestock_2019.csv"), index=False)
    parts = [production(doc, "Table 2: State-wise Estimates of Milk Production During 2016-17 to 2022-23", "milk_000t"),
             production(doc, "Table 20: State-wise Estimates of Egg Production", "eggs_lakh"),
             production(doc, "Table 29: State-wise Estimates of Meat Production During 2016-17", "meat_000t")]
    P = None
    for d in parts:
        d["unit"] = d["name"].map(um)
        assert d["unit"].notna().all(), d[d["unit"].isna()]["name"].tolist()
        d = d.groupby("unit", as_index=False).sum(numeric_only=True)
        assert len(d) == 35, (list(d.columns), len(d))                          # no small UT may drop out silently
        P = d if P is None else P.merge(d, on="unit", how="outer")
    P = P.fillna(0.0)
    P.to_csv(os.path.join(REPO, "data", "burden", "production_2022_23.csv"), index=False)
    print(f"livestock: {len(L)} units, {L['livestock_units'].sum() / 1e6:.1f} million LU | production: {len(P)} units; "
          f"milk {P['milk_000t'].sum() / 1000:.1f} Mt, eggs {P['eggs_lakh'].sum() / 10000:.1f} billion, meat {P['meat_000t'].sum() / 1000:.2f} Mt")


if __name__ == "__main__":
    main()
