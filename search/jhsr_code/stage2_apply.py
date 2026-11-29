"""
Stage 2: title-and-abstract eligibility assessment of every record that passed the automated gates.

Inputs
  search/screening_workbook.csv       the 1,916 gate-passing records
  search/stage2_deterministic.csv     source-type and duplicate decisions (stage2_prepare.py)
  search/stage2_reading_decisions.csv record-level exclusions from reading (dedup_key, code);
                                      records not listed were judged eligible
  search/rescue_decisions.csv         gate exclusions re-read after the exclusion audit
                                      (targeted re-screen and audit-confirmed records); those
                                      judged eligible are added to the map
  search/stage2_eligibility.csv       (if present) the authors' verification columns, which are
                                      carried forward so that rerunning never erases them

Outputs
  search/stage2_eligibility.csv       one row per gate-passing record: decision, reason, and the
                                      two authors' verification columns (verify_A, verify_B,
                                      final_decision). A final_decision entered by the authors
                                      overrides the first-pass decision.
  search/included_records.csv         the records included in the evidence map
  search/stage2_counts.csv            flow counts for Figure 1

Usage:  python stage2_apply.py
"""
import collections
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SEARCH = os.path.abspath(os.path.join(HERE, "..", "search"))

REASON = {
    "S2_source_type": "ineligible source type (preprint, thesis, conference abstract or paper, "
                      "editorial, book or chapter, erratum)",
    "S2_duplicate": "duplicate version of an included record",
    "E1": "not an Indian setting (or, for the mechanism arm, not a low- or middle-income setting)",
    "E2": "no substantive link between at least two of the three domains",
    "E3": "outside the review's subject field",
    "E4": "ineligible source type identified on reading",
    "E5": "duplicate identified on reading",
}
FLOW_LABEL = {
    "S2_source_type": "source_type", "E4": "source_type",
    "S2_duplicate": "duplicate", "E5": "duplicate",
    "E1": "not_india", "E2": "no_two_domain_link", "E3": "off_topic",
}


def main():
    wb = list(csv.DictReader(open(os.path.join(SEARCH, "screening_workbook.csv"),
                                  encoding="utf-8-sig")))
    det = {r["dedup_key"]: r for r in csv.DictReader(
        open(os.path.join(SEARCH, "stage2_deterministic.csv"), encoding="utf-8"))}
    reading = {r["dedup_key"]: r["code"] for r in csv.DictReader(
        open(os.path.join(SEARCH, "stage2_reading_decisions.csv"), encoding="utf-8"))}
    prior = {}
    path = os.path.join(SEARCH, "stage2_eligibility.csv")
    if os.path.exists(path):
        prior = {r["dedup_key"]: r for r in csv.DictReader(open(path, encoding="utf-8-sig"))}

    out, included, flow = [], [], collections.Counter()
    for r in wb:
        k = r["dedup_key"]
        rule = det.get(k, {}).get("s2_rule") or reading.get(k) or ""
        detail = det.get(k, {}).get("s2_detail", "")
        first = "exclude" if rule else "include"
        p = prior.get(k, {})
        final = (p.get("final_decision") or "").strip().lower() or first
        if final not in ("include", "exclude"):
            raise SystemExit("final_decision for %s must be include or exclude, got %r" % (k, final))
        reason_code = rule if final == "exclude" else ""
        if final == "exclude" and not reason_code:
            reason_code = (p.get("final_reason") or "E2").strip()
        out.append({
            "dedup_key": k, "pmid": r["pmid"], "doi": r["doi"], "year": r["year"],
            "journal": r["journal"], "title": r["title"],
            "first_pass_decision": first, "reason_code": rule,
            "reason": REASON.get(rule, ""), "detail": detail,
            "verify_A": p.get("verify_A", ""), "verify_B": p.get("verify_B", ""),
            "final_decision": p.get("final_decision", ""),
            "final_reason": p.get("final_reason", ""),
        })
        if final == "include":
            included.append(r)
        else:
            flow[FLOW_LABEL.get(reason_code, "no_two_domain_link")] += 1

    # Records recovered from the gate exclusions (exclusion audit and targeted re-screen).
    pool = {r["dedup_key"]: r for r in csv.DictReader(
        open(os.path.join(SEARCH, "pool_dedup.csv"), encoding="utf-8"))}
    rescued = []
    rpath = os.path.join(SEARCH, "rescue_decisions.csv")
    if os.path.exists(rpath):
        for r in csv.DictReader(open(rpath, encoding="utf-8-sig")):
            if r["decision"] != "include" or r["dedup_key"] in {x["dedup_key"] for x in wb}:
                continue
            p = dict(pool[r["dedup_key"]])
            row = {c: p.get(c, "") for c in wb[0].keys()}
            row["nexus_links"] = ""
            row["screen_note"] = "recovered from gate exclusion (%s)" % r["route"]
            rescued.append(row)
            out.append({
                "dedup_key": p["dedup_key"], "pmid": p["pmid"], "doi": p["doi"],
                "year": p["year"], "journal": p["journal"], "title": p["title"],
                "first_pass_decision": "include", "reason_code": "",
                "reason": "", "detail": "recovered: " + r["route"],
                "verify_A": prior.get(p["dedup_key"], {}).get("verify_A", ""),
                "verify_B": prior.get(p["dedup_key"], {}).get("verify_B", ""),
                "final_decision": prior.get(p["dedup_key"], {}).get("final_decision", ""),
                "final_reason": prior.get(p["dedup_key"], {}).get("final_reason", ""),
            })
    included += rescued

    cols = list(out[0].keys())
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    with open(os.path.join(SEARCH, "included_records.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(wb[0].keys()))
        w.writeheader()
        w.writerows(included)
    with open(os.path.join(SEARCH, "stage2_counts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["stage", "n"])
        w.writerow(["assessed_at_stage2", len(wb)])
        for k in ("duplicate", "source_type", "not_india", "no_two_domain_link", "off_topic"):
            w.writerow(["excluded_" + k, flow[k]])
        w.writerow(["recovered_from_gate_exclusions", len(rescued)])
        w.writerow(["included", len(included)])

    print("assessed at stage 2 :", len(wb))
    for k, v in sorted(flow.items()):
        print("  excluded %-20s %d" % (k, v))
    print("recovered from gates:", len(rescued))
    print("included            :", len(included))
    pending = sum(1 for o in out if not (o["verify_A"] and o["verify_B"]))
    if pending:
        print("NOTE: %d records await the authors' verification (verify_A / verify_B)." % pending)


if __name__ == "__main__":
    main()
