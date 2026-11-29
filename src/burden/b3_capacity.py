"""Research capacity covariate (analysis plan section 4; deviation D6): works published 2010-2026 with at least one
author at an institution in each unit, from OpenAlex.

All Indian institutions are listed with their OpenAlex region; per unit, institutions are sorted by works count and
queried in OR-filters of up to 100 IDs (the OpenAlex limit) with publication_year 2010-2026; meta.count gives works
with at least one author at any institution in the chunk, so works are counted once within a chunk. A work linking
institutions in two chunks of the same unit is counted twice (D6); the per-institution sum (an upper bound) is kept
for comparison.
Output: data/burden/capacity_openalex.csv
"""
import json
import os
import sys
import time

import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "src"))
from oa_keys import KeyRing, open_url  # noqa: E402

K = KeyRing()
UA = {"User-Agent": "india-one-health-evidence-deserts/0.1 (capacity)"}
CACHE = os.path.join(REPO, "data_local", "capacity")


def get(url):
    for k in range(6):
        try:
            return json.loads(open_url(url, UA, K))
        except Exception as e:                                    # noqa: BLE001
            if "429" in str(e) and K.rotate():
                continue
            time.sleep(5 * (k + 1))
    raise SystemExit("OpenAlex failed: " + url[:100])


def main():
    os.makedirs(CACHE, exist_ok=True)
    ip = os.path.join(CACHE, "institutions_IN.json")
    if os.path.exists(ip):
        inst = json.load(open(ip))
    else:
        inst, cur = [], "*"
        while cur:
            j = get("https://api.openalex.org/institutions?filter=country_code:IN&per-page=200&select=id,display_name,geo,works_count&cursor=" + cur)
            inst += j["results"]
            cur = j["meta"].get("next_cursor")
        json.dump(inst, open(ip, "w"))
    units = pd.read_csv(os.path.join(REPO, "data", "state_units.csv")).set_index("name")["unit"].to_dict()
    df = pd.DataFrame([{"id": i["id"].rsplit("/", 1)[-1], "region": (i.get("geo") or {}).get("region") or "",
                        "works_all_years": i.get("works_count") or 0} for i in inst])
    df["unit"] = df["region"].map(units)
    print(f"institutions {len(df)}; without a mapped region {df['unit'].isna().sum()} (left out)")
    rows = []
    for u, g in df.dropna(subset=["unit"]).groupby("unit"):
        g = g.sort_values("works_all_years", ascending=False)
        ids = list(g["id"])
        total, chunks = 0, 0
        for c in range(0, len(ids), 100):
            j = get("https://api.openalex.org/works?per-page=1&filter=publication_year:2010-2026,authorships.institutions.id:"
                    + "|".join(ids[c:c + 100]))
            total += j["meta"]["count"]
            chunks += 1
            time.sleep(0.15)
        rows.append({"unit": u, "institutions": len(ids), "chunks": chunks, "works_2010_2026": total,
                     "works_all_years_sum_upper": int(g["works_all_years"].sum())})
    out = pd.DataFrame(rows)
    units35 = set(pd.read_csv(os.path.join(REPO, "data", "burden", "population_2021.csv"))["unit"])
    missing = units35 - set(out["unit"])
    for m in sorted(missing):                                     # a unit with no OpenAlex institution has zero capacity
        out = pd.concat([out, pd.DataFrame([{"unit": m, "institutions": 0, "chunks": 0, "works_2010_2026": 0,
                                             "works_all_years_sum_upper": 0}])])
    out.sort_values("unit").to_csv(os.path.join(REPO, "data", "burden", "capacity_openalex.csv"), index=False)
    print(f"{len(out)} units; units with no institution: {sorted(missing) or 'none'}; {K.status()}")


if __name__ == "__main__":
    main()
