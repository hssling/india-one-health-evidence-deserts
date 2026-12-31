"""L1 validation after two readings (deviations D11 and D12): agreed States for the 60 sample records, and the accuracy
of the planned and the final location rules against them. Identifiers and States only.

Inputs : data_local/LOCATION_VALIDATION_for_author.xlsx (first check, codes in view),
         data_local/LOCATION_VALIDATION_second_reading.xlsx (second reading, codes hidden: filled by OpenAI Codex,
         reviewed and finalised by the second author), search/location_validation_settled.csv (differences, settled by a
         further AI-assisted check of the articles)
Outputs: search/location_validation_agreed.csv, search/location_validation_agreed_summary.json
Usage  : python -X utf8 -I src/09_validation_agreed.py
"""
import csv
import json
import os

from openpyxl import load_workbook
from scipy.stats import beta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = lambda *x: os.path.join(REPO, *x)                                                       # noqa: E731


def units(s):
    s = (s or "").strip()
    return frozenset() if s in ("", "NONE", "UNVERIFIED") else frozenset(x.strip() for x in s.split(";") if x.strip())


def text(s):
    return "; ".join(sorted(s)) or "NONE"


def acc(k, n):
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return {"correct": k, "pct": round(100 * k / n, 1), "ci95": [round(100 * lo, 1), round(100 * hi, 1)]}


def main():
    head, *rows = load_workbook(p("data_local", "LOCATION_VALIDATION_for_author.xlsx"))["validate"].iter_rows(values_only=True)
    first = [dict(zip(head, r)) for r in rows]
    ck = load_workbook(p("data_local", "LOCATION_VALIDATION_second_reading.xlsx"))["Check"]
    second = {ck.cell(r, 12).value: ck.cell(r, 6).value for r in range(2, 62)}
    with open(p("data", "record_locations.csv"), encoding="utf-8") as f:
        final = {r["dedup_key"]: units(r["l1_units"]) for r in csv.DictReader(f)}
    with open(p("search", "location_validation_settled.csv"), encoding="utf-8") as f:
        settled = {r["dedup_key"]: r for r in csv.DictReader(f)}
    out = []
    for i, r in enumerate(first, 1):
        k = r["dedup_key"]
        plan = units(r["coded_l1_units"])
        a = plan if r["l1_correct"] == "yes" else units(r["l1_correct_units"])
        b = units(second[k])
        differ = a != b or second[k] == "UNVERIFIED"
        assert differ == (k in settled), f"record {i}: settle it in location_validation_settled.csv"
        g = units(settled[k]["agreed_l1"]) if differ else a          # 'UNRESOLVED' equals no code: counted as wrong
        out.append({"no": i, "dedup_key": k, "l1_planned_rule": text(plan), "l1_final_rule": text(final[k]), "first_check": text(a),
                    "second_reading": second[k], "agreed_l1": text(g), "status": settled[k]["status"] if differ else "readings agree",
                    "planned_correct": plan == g, "final_correct": final[k] == g})
    with open(p("search", "location_validation_agreed.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0]))
        w.writeheader()
        w.writerows(out)
    n = len(out)
    S = {"sample": n, "readings_agree": sum(r["status"] == "readings agree" for r in out),
         "open": [r["no"] for r in out if r["status"] == "open"],
         "unresolved": [r["no"] for r in out if r["status"] == "unresolved"],
         "first_check_accepted_wrong_code": sum(units(r["first_check"]) == units(r["l1_planned_rule"]) and not r["planned_correct"] for r in out),
         "l1_planned_rule": acc(sum(r["planned_correct"] for r in out), n), "l1_final_rule_optimistic": acc(sum(r["final_correct"] for r in out), n)}
    json.dump(S, open(p("search", "location_validation_agreed_summary.json"), "w"), indent=1)
    print(json.dumps(S))
    print("planned wrong:", [r["no"] for r in out if not r["planned_correct"]], "| final wrong:", [r["no"] for r in out if not r["final_correct"]])


if __name__ == "__main__":
    main()
