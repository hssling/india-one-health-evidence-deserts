"""Secondary human burden measures from NFHS-5 (2019-21) microdata (deviations D4, D5). State aggregates only; the
microdata are never redistributed (DHS Program terms).

KR (children's recode), living children under five (b5 = 1, b19 < 60), weight v005:
  diarrhoea        h11 in (1, 2)                    diarrhoea in the past two weeks
  diarrhoea_abx    diarrhoea and (h15 = 1 or h15b = 1)   given antibiotic pill/syrup or injection
PR (household recode), de facto members (hv103 = 1), weight hv005: share aged under five (hv105 < 5).
Counts = weighted prevalence x under-five population, where under-five population = projected 1 July 2021 population
(data/burden/population_2021.csv) x NFHS-5 under-five share (D5). Jammu and Kashmir (1) and Ladakh (37) are combined
as one unit (D1); NFHS-5 already reports Dadra and Nagar Haveli and Daman and Diu as one State (25).

Usage:  python -X utf8 -I src/burden/b2_nfhs5.py --workdir C:/nfhs_work   (IAKR7EFL.DTA and IAPR7EFL.DTA unpacked there)
Output: data/burden/nfhs5_state.csv
"""
import argparse
import os

import pandas as pd
import pyreadstat

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAMES = {1: "Jammu and Kashmir and Ladakh", 37: "Jammu and Kashmir and Ladakh", 2: "Himachal Pradesh", 3: "Punjab",
         4: "Chandigarh", 5: "Uttarakhand", 6: "Haryana", 7: "Delhi", 8: "Rajasthan", 9: "Uttar Pradesh", 10: "Bihar",
         11: "Sikkim", 12: "Arunachal Pradesh", 13: "Nagaland", 14: "Manipur", 15: "Mizoram", 16: "Tripura",
         17: "Meghalaya", 18: "Assam", 19: "West Bengal", 20: "Jharkhand", 21: "Odisha", 22: "Chhattisgarh",
         23: "Madhya Pradesh", 24: "Gujarat", 25: "Dadra and Nagar Haveli and Daman and Diu", 27: "Maharashtra",
         28: "Andhra Pradesh", 29: "Karnataka", 30: "Goa", 31: "Lakshadweep", 32: "Kerala", 33: "Tamil Nadu",
         34: "Puducherry", 35: "Andaman and Nicobar Islands", 36: "Telangana"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default="C:/nfhs_work")
    a = ap.parse_args()
    kr, _ = pyreadstat.read_dta(os.path.join(a.workdir, "IAKR7EFL.DTA"),
                                usecols=["v024", "v005", "b5", "b19", "h11", "h15", "h15b"])
    kr = kr[(kr["b5"] == 1) & (kr["b19"] < 60)].copy()
    kr["unit"] = kr["v024"].astype(int).map(NAMES)
    assert kr["unit"].notna().all()
    kr["w"] = kr["v005"] / 1e6
    kr["diar"] = kr["h11"].isin([1, 2]).astype(float)
    kr["abx"] = (kr["diar"] == 1) & ((kr["h15"] == 1) | (kr["h15b"] == 1))
    g = kr.groupby("unit")
    k = pd.DataFrame({"kr_children_n": g.size(),
                      "diarrhoea_prev": g.apply(lambda d: (d["w"] * d["diar"]).sum() / d["w"].sum(), include_groups=False),
                      "diarrhoea_abx_prev": g.apply(lambda d: (d["w"] * d["abx"]).sum() / d["w"].sum(), include_groups=False)})
    pr, _ = pyreadstat.read_dta(os.path.join(a.workdir, "IAPR7EFL.DTA"), usecols=["hv024", "hv005", "hv103", "hv105"])
    pr = pr[pr["hv103"] == 1].copy()
    pr["unit"] = pr["hv024"].astype(int).map(NAMES)
    assert pr["unit"].notna().all()
    pr["w"] = pr["hv005"] / 1e6
    pr["u5"] = (pr["hv105"] < 5).astype(float)
    u5 = pr.groupby("unit").apply(lambda d: (d["w"] * d["u5"]).sum() / d["w"].sum(), include_groups=False).rename("u5_share")
    pop = pd.read_csv(os.path.join(REPO, "data", "burden", "population_2021.csv")).set_index("unit")["pop_2021_thousands"]
    out = k.join(u5).join(pop, how="outer")
    assert len(out) == 35 and out.notna().all().all(), out[out.isna().any(axis=1)]
    out["u5_pop_thousands"] = out["pop_2021_thousands"] * out["u5_share"]
    out["diarrhoea_count_thousands"] = out["diarrhoea_prev"] * out["u5_pop_thousands"]
    out["diarrhoea_abx_count_thousands"] = out["diarrhoea_abx_prev"] * out["u5_pop_thousands"]
    out.drop(columns="pop_2021_thousands").reset_index().rename(columns={"index": "unit"}).round(6).to_csv(
        os.path.join(REPO, "data", "burden", "nfhs5_state.csv"), index=False)
    print(f"35 units; children {int(out['kr_children_n'].sum()):,}; India under-five population "
          f"{out['u5_pop_thousands'].sum() / 1000:.1f} million (NFHS-5 shares x 2021 projection)")


if __name__ == "__main__":
    main()
