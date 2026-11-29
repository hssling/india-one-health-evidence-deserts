"""Burden layer H (human): projected population on 1 July 2021, from the Report of the Technical Group on Population
Projections, 2011-2036 (National Commission on Population, MoHFW; report dated November 2019, released July 2020),
Table 11. Source PDF: data_raw/burden/tg_projections.pdf (nhm.gov.in/New_Updates_2018/Report_Population_Projection_2019.pdf).
Parsed from pdftotext -layout output; every page header is matched to fixed column order, and the State sum is
checked against the printed India total. Output: data/burden/population_2021.csv (thousands).
"""
import os
import re
import subprocess

import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(REPO, "data_raw", "burden", "tg_projections.pdf")
TXT = SRC.replace(".pdf", ".txt")
# column order on each page of Table 11 (1 July), as printed
PAGES = [["INDIA", "Jammu and Kashmir", "Himachal Pradesh"], ["Punjab", "Haryana", "Delhi"],
         ["Rajasthan", "Uttar Pradesh", "Bihar"], ["Assam", "West Bengal", "Jharkhand"],
         ["Odisha", "Chhattisgarh", "Madhya Pradesh"], ["Gujarat", "Maharashtra", "Andhra Pradesh"],
         ["Karnataka", "Kerala", "Tamil Nadu"], ["Chandigarh", "Uttarakhand", "Sikkim"],
         ["Arunachal Pradesh", "Nagaland", "Manipur"], ["Mizoram", "Tripura", "Meghalaya"],
         ["Daman and Diu", "Dadra and Nagar Haveli", "Goa"], ["Lakshadweep", "Puducherry", "Andaman and Nicobar Islands"],
         ["Telangana", "Ladakh"]]


def main():
    if not os.path.exists(TXT):
        subprocess.run(["pdftotext", "-layout", SRC, TXT], check=True)
    L = open(TXT, encoding="utf-8", errors="ignore").read().split("\n")
    starts = [i for i, l in enumerate(L) if "Projected Total Population by Sex as on 1st July" in l]
    assert len(starts) == len(PAGES), (len(starts), len(PAGES))
    val = {}
    for s, names in zip(starts, PAGES):
        row = next(l for l in L[s:s + 45] if l.strip().startswith("2021 "))
        nums = [int(x.replace(",", "")) for x in row.split()[1:]]
        assert len(nums) == 3 * len(names), (names, nums)
        for k, n in enumerate(names):
            persons, male, female = nums[3 * k:3 * k + 3]
            assert abs(persons - male - female) <= 2, (n, persons, male, female)     # rounding in thousands
            val[n] = persons
    india = val.pop("INDIA")
    tot = sum(val.values())
    assert abs(tot - india) / india < 0.001, (tot, india)
    units = pd.read_csv(os.path.join(REPO, "data", "state_units.csv")).set_index("name")["unit"].to_dict()
    df = pd.DataFrame({"name": list(val), "pop_2021_thousands": list(val.values())})
    df["unit"] = df["name"].map(units)
    assert df["unit"].notna().all(), df[df["unit"].isna()]
    out = df.groupby("unit", as_index=False)["pop_2021_thousands"].sum()
    assert len(out) == 35
    out.to_csv(os.path.join(REPO, "data", "burden", "population_2021.csv"), index=False)
    print(f"35 units; State sum {tot:,} vs India {india:,} thousand")


if __name__ == "__main__":
    main()
