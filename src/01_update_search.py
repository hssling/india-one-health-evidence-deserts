"""Update search: re-run the parent review's Indian queries and keep the records it did not have.

Uses the parent review's own public code, unchanged (search/jhsr_code/, verbatim from
github.com/hssling/nutrition-amr-evidence-map-code): its fetch functions for PubMed, Europe PMC and OpenAlex, its
concept blocks, its three automated gates and its deterministic source-type rule. Only the contact address sent to the
APIs is blanked (no personal address is sent), and responses are cached locally.

Steps (docs/SEARCH_STRATEGY.md):
  1. run P1-P4, E1-E4, O1-O4 with the parent review's year limits (2010-2026); P5 and AGRIS are not run
  2. deduplicate across databases with the parent review's rule (DOI, then PMID, then normalised title)
  3. NEW = not in the parent pool (Data File S1, sheet S1a_unique_records): DOI, then PMID, then title + year
  4. parent gates G1 (India, >= 2 domains), G2 (core nexus link), G3 (named off-topic classes), G3b (repository records)
  5. parent stage-2 deterministic rule S2_source_type; S2_duplicate against the parent evidence map and within the new set

Outputs
  data_local/update/raw/*.json                API responses (contain abstracts; local only)
  data_local/update/new_gate_passing.csv      new records passing every rule, with abstracts, for the first screen
  search/update_yields.csv                    hits and retrievals per query
  search/update_new_records.csv               every new record: identifiers, title, year, gate / rule outcome (no abstracts)
  search/update_flow.json                     counts for the flow diagram

Usage:  python -X utf8 -I src/01_update_search.py
"""
import csv
import difflib
import importlib.util
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
JC = os.path.join(REPO, "search", "jhsr_code")
UPD = os.path.join(REPO, "data_local", "update")
PARENT = os.path.join(REPO, "data_raw", "JHSR_Data_File_S1.xlsx")   # public Data File S1 of the parent review
sys.path.insert(0, JC)


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(JC, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sb = load("search_blocks")
rs = load("run_search")
sc = load("screen")
s2 = load("stage2_prepare")
rs.MAIL = ""                                                      # never send a personal address
rs.UA = {"User-Agent": "india-one-health-evidence-deserts/0.1 (update search)"}
sys.path.insert(0, HERE)
from oa_keys import KeyRing, open_url                           # noqa: E402  author's OpenAlex keys, used in order, never printed
KEYS = KeyRing()                                  # never put into rs.UA: that header set also goes to NCBI and EBI
rs.RAW = os.path.join(UPD, "raw")
rs.REFRESH = False
_get = rs.get


def get_complete(url, tries=3):
    """The parent fetch retries network errors but not truncated bodies; large OpenAlex pages sometimes arrive cut
    off, so retry until the body parses as JSON (the parent functions then parse it again, unchanged)."""
    import time
    import urllib.error
    for k in range(6):
        try:
            body = (open_url(url, rs.UA, KEYS).decode("utf-8", "replace")      # key only to api.openalex.org
                    if "api.openalex.org" in url else _get(url, tries))
        except urllib.error.HTTPError as e:                # keyless OpenAlex throttles long bursts (401/429/503)
            body_ = e.read()[:600]
            print(f"      HTTP {e.code} body: {body_!r} | url: {url[:60]}...{url[-80:]}")
            if e.code == 401:
                raise SystemExit("OpenAlex refused the request (401); see the body above")
            if e.code == 429 and b"budget" in body_.lower() and KEYS.header():
                if KEYS.rotate():                          # first key spent: switch to the next account's key
                    print("      " + KEYS.status())
                    continue
            if e.code not in (429, 503) or k == 5:
                raise
            print(f"      HTTP {e.code}, backing off {30 * (k + 1)} s")
            time.sleep(30 * (k + 1))
            continue
        try:
            json.loads(body)
            return body
        except json.JSONDecodeError:
            print(f"      truncated response, retry {k + 1}")
            time.sleep(3 + 3 * k)
    raise SystemExit("OpenAlex returned truncated JSON six times: " + url[:120])


rs.get = get_complete


def openalex_paged(qid, phrase):
    """The parent openalex() pages with cursor=, which OpenAlex now allows only with an API key (since late 2026).
    Without a key, page=1, 2, ... reaches the first 10,000 results, more than any parent query returns. Same query,
    same filter, same record fields (built exactly as in the parent function); only the paging mechanism differs
    (docs/DEVIATIONS.md, N2)."""
    import urllib.parse

    def fetch():
        recs, total, page = [], None, 1
        while True:
            url = ("https://api.openalex.org/works?per-page=200&page=" + str(page)
                   + "&select=ids,doi,title,abstract_inverted_index,publication_year,primary_location,authorships,type"
                   + "&filter=" + urllib.parse.quote(
                       f"from_publication_date:{sb.YEAR_FROM}-01-01,to_publication_date:{sb.YEAR_TO}-12-31,"
                       f"title_and_abstract.search:{phrase}"))
            pc = os.path.join(rs.RAW, f"openalex_{qid}_page{page:03d}.json")   # page cache: OpenAlex budget is daily
            if os.path.exists(pc):
                j = json.load(open(pc, encoding="utf-8"))
            else:
                j = json.loads(rs.get(url))
                json.dump(j, open(pc, "w", encoding="utf-8"))
            total = j["meta"]["count"] if total is None else total
            if total > 10000:
                raise SystemExit(f"{qid}: {total} results exceed the 10,000 reachable without a key")
            for w in j.get("results", []):
                recs.append({
                    "pmid": (w.get("ids", {}).get("pmid", "") or "").rsplit("/", 1)[-1],
                    "doi": (w.get("doi") or "").replace("https://doi.org/", "").lower(),
                    "title": w.get("title") or "",
                    "abstract": rs.invert(w.get("abstract_inverted_index")),
                    "year": str(w.get("publication_year") or ""),
                    "journal": ((w.get("primary_location") or {}).get("source") or {}).get("display_name", "") or "",
                    "authors": "; ".join((a.get("author") or {}).get("display_name", "") for a in (w.get("authorships") or [])[:8]),
                    "ptype": w.get("type", "") or "",
                })
            if not j.get("results") or len(recs) >= total:
                break
            page += 1
            import time
            time.sleep(rs.PAUSE)
        return {"count": total, "retrieved": len(recs), "records": recs}
    return rs.cached("openalex_" + qid, fetch)
rs.PAUSE = 1.0                                                     # gentler pacing than the parent's 0.34 s


def ntitle(t):
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def main():
    os.makedirs(rs.RAW, exist_ok=True)
    plans = [("pubmed", {k: v for k, v in sb.PUBMED_QUERIES.items() if not k.startswith("P5")}, rs.pubmed),
             ("europepmc", sb.EPMC_QUERIES, rs.epmc),
             ("openalex", sb.OPENALEX_QUERIES, openalex_paged)]
    yields, pool = [], []
    for src, queries, fn in plans:
        for qid, term in queries.items():
            res = fn(qid, term)
            print(f"{src:9s} {qid}: hits {res.get('count')}, retrieved {res.get('retrieved')}")
            yields.append({"database": src, "query_id": qid, "hits": res.get("count"), "retrieved": res.get("retrieved")})
            for r in res.get("records", []):
                pool.append(dict(r, database=src, query_id=qid))
    pd.DataFrame(yields).to_csv(os.path.join(REPO, "search", "update_yields.csv"), index=False)

    # parent review's deduplication rule
    seen, dedup = {}, []
    for r in pool:
        key = ("doi:" + r["doi"]) if r["doi"] else ("pmid:" + r["pmid"]) if r["pmid"] else ("ti:" + rs.norm_title(r["title"]))
        if key in seen:
            p = seen[key]
            p["found_in"] = "; ".join(sorted(set(p["found_in"].split("; ") + [r["database"]])))
            p["queries"] = "; ".join(sorted(set(p["queries"].split("; ") + [r["query_id"]])))
            if len(r.get("abstract") or "") > len(p.get("abstract") or ""):
                p["abstract"] = r["abstract"]
            continue
        r = dict(r, dedup_key=key, found_in=r["database"], queries=r["query_id"])
        seen[key] = r
        dedup.append(r)
    for r in dedup:
        b = sb.blocks_present((r["title"] or "") + " " + (r["abstract"] or ""))
        r["blocks"], r["n_domains"], r["india"] = "+".join(sorted(b)), len(b & {"NUT", "ZOO", "AMR"}), "Y" if "IND" in b else "N"

    # NEW = not in the parent pool
    P = pd.read_excel(PARENT, sheet_name="S1a_unique_records", header=1, dtype=str, keep_default_na=False).fillna("")
    pdoi = set(P["doi"].str.lower().str.strip()) - {""}
    ppmid = set(P["pmid"].str.strip()) - {""}
    pty = {(ntitle(t), y) for t, y in zip(P["title"], P["year"])}
    new = [r for r in dedup if not ((r["doi"] and r["doi"].strip() in pdoi) or (r["pmid"] and r["pmid"].strip() in ppmid)
                                    or (ntitle(r["title"]), r["year"]) in pty)]

    # parent gates (screen.py logic, unchanged) and stage-2 deterministic rules
    M = pd.read_excel(PARENT, sheet_name="S1f_evidence_map", header=1, dtype=str, keep_default_na=False).fillna("")
    map_titles = [ntitle(t) for t in M["title"]]
    kept_titles = []
    for r in new:
        text = (r["title"] or "") + " " + (r["abstract"] or "")
        out = ""
        if r["india"] != "Y":
            out = "G1_not_India"
        elif int(r["n_domains"]) < 2:
            out = "G1_fewer_than_two_domains"
        else:
            links = sc.nexus_links(text)
            hit = next((k for k, rx in sc.EXCLUDE_RX.items() if rx.search(text)), None)
            if not links:
                out = "G2_no_core_nexus_link"
            elif hit:
                out = "G3_" + hit
            elif sc.REPOSITORY_RX.search(r.get("journal") or "") or (r.get("ptype") or "").lower() in ("dataset", "peer-review", "paratext"):
                out = "G3b_repository_or_dataset_record"
            else:
                r["nexus_links"] = ",".join(sorted(links))
                bad = s2.source_type_rule(r)                      # parent rule: ptype, erratum titles, preprint DOIs
                t = ntitle(r["title"])
                dup_map = next((1 for m in map_titles if m and difflib.SequenceMatcher(None, t, m).ratio() >= 0.90), None)
                dup_new = next((1 for m in kept_titles if difflib.SequenceMatcher(None, t, m).ratio() >= 0.90), None)
                if bad:
                    out = "S2_source_type: " + bad
                elif dup_map:
                    out = "S2_duplicate_of_parent_map_record"
                elif dup_new:
                    out = "S2_duplicate_within_update"
                else:
                    out = "pass"
                    kept_titles.append(t)
        r["outcome"] = out

    os.makedirs(UPD, exist_ok=True)
    passing = [r for r in new if r["outcome"] == "pass"]
    cols = ["dedup_key", "found_in", "queries", "pmid", "doi", "year", "journal", "authors", "ptype", "nexus_links", "title", "abstract"]
    pd.DataFrame(passing).reindex(columns=cols).to_csv(os.path.join(UPD, "new_gate_passing.csv"), index=False)
    pd.DataFrame(new).reindex(columns=["dedup_key", "found_in", "queries", "pmid", "doi", "year", "journal", "ptype",
                                       "title", "outcome"]).to_csv(os.path.join(REPO, "search", "update_new_records.csv"), index=False)
    oc = pd.Series([r["outcome"].split(":")[0] for r in new]).value_counts().to_dict()
    flow = {"run_date": pd.Timestamp.today().strftime("%Y-%m-%d"), "retrieved_rows": len(pool), "unique": len(dedup),
            "already_in_parent_pool": len(dedup) - len(new), "new": len(new), "outcomes": oc,
            "to_first_screen": len(passing)}
    json.dump(flow, open(os.path.join(REPO, "search", "update_flow.json"), "w"), indent=1)
    print(json.dumps(flow, indent=1))


if __name__ == "__main__":
    main()
