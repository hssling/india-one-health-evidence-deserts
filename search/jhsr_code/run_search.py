"""
Execute the multi-database search and build the deduplicated record pool.

Databases queried programmatically
----------------------------------
  PubMed/MEDLINE   NCBI E-utilities            full MeSH + field-tagged Boolean
  Europe PMC       REST articles endpoint      MEDLINE + Agricola + preprints + book chapters
  OpenAlex         /works                      broad index incl. veterinary and agricultural titles
  AGRIS (FAO)      OpenSearch endpoint         agricultural and veterinary grey/primary literature
  Crossref         /works                      DOI-level backstop for records missing elsewhere

Outputs (search/)
  raw/<source>_<queryid>.json   cached API responses, one file per query
  pool_raw.csv                  every retrieved record, one row per retrieval
  pool_dedup.csv                deduplicated pool with concept-block annotation
  yields.csv                    hits per query per database

Usage:  python run_search.py [--refresh]
"""
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_blocks import (  # noqa: E402
    PUBMED_QUERIES, EPMC_QUERIES, OPENALEX_QUERIES, AGRIS_QUERIES,
    blocks_present, YEAR_FROM, YEAR_TO,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SEARCH = os.path.abspath(os.path.join(HERE, "..", "search"))
RAW = os.path.join(SEARCH, "raw")
MAIL = "your.address@example.org"  # contact address requested by NCBI and OpenAlex
UA = {"User-Agent": f"nutrition-amr-scoping-review/2.0 (mailto:{MAIL})"}
PAUSE = 0.34
REFRESH = "--refresh" in sys.argv


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=90).read().decode("utf-8", "replace")
        except Exception as exc:
            if i == tries - 1:
                raise
            print(f"      retry {i + 1} after {type(exc).__name__}")
            time.sleep(2 + 3 * i)


def cached(name, fn):
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, name + ".json")
    if os.path.exists(path) and not REFRESH:
        return json.load(open(path, encoding="utf-8"))
    data = fn()
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return data


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())[:90]


# ------------------------------------------------------------------- PubMed
EUT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def post(url, fields):
    """POST form-encoded — E-utilities queries exceed the GET URI length limit."""
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, headers=UA)
    for i in range(3):
        try:
            return urllib.request.urlopen(req, timeout=120).read().decode("utf-8", "replace")
        except Exception:
            if i == 2:
                raise
            time.sleep(2 + 3 * i)


def pubmed(qid, term):
    def fetch():
        ids, total, start = [], None, 0
        while True:  # paginate: a single esearch returns at most retmax records
            res = json.loads(post(EUT + "esearch.fcgi", {
                "db": "pubmed", "retmode": "json", "retmax": "10000",
                "retstart": str(start), "term": term}))["esearchresult"]
            total = int(res.get("count", 0)) if total is None else total
            batch = res.get("idlist", [])
            ids.extend(batch)
            start += len(batch)
            if not batch or start >= total:
                break
            time.sleep(PAUSE)
        recs = []
        for i in range(0, len(ids), 200):
            xml = post(EUT + "efetch.fcgi", {"db": "pubmed", "retmode": "xml",
                                             "id": ",".join(ids[i:i + 200])})
            recs.extend(parse_pubmed_xml(xml))
            time.sleep(PAUSE)
        return {"count": total, "retrieved": len(recs), "records": recs}
    return cached("pubmed_" + qid, fetch)


def parse_pubmed_xml(xml):
    out = []
    for art in re.findall(r"<PubmedArticle>.*?</PubmedArticle>", xml, re.S):
        pmid = (re.search(r"<PMID[^>]*>(\d+)</PMID>", art) or [None, ""])[1]
        title = re.sub(r"<[^>]+>", " ", (re.search(r"<ArticleTitle[^>]*>(.*?)</ArticleTitle>",
                                                   art, re.S) or [None, ""])[1])
        abst = " ".join(re.sub(r"<[^>]+>", " ", a) for a in
                        re.findall(r"<AbstractText[^>]*>(.*?)</AbstractText>", art, re.S))
        year = (re.search(r"<PubDate>.*?<Year>(\d{4})</Year>", art, re.S)
                or re.search(r"<ArticleDate[^>]*>\s*<Year>(\d{4})</Year>", art, re.S)
                or [None, ""])[1]
        jour = re.sub(r"<[^>]+>", "", (re.search(r"<Title>(.*?)</Title>", art, re.S)
                                       or [None, ""])[1])
        doi = (re.search(r'<ArticleId IdType="doi">([^<]+)</ArticleId>', art) or [None, ""])[1]
        auth = re.findall(r"<LastName>([^<]*)</LastName>", art)
        ptypes = "; ".join(re.findall(r"<PublicationType[^>]*>([^<]+)</PublicationType>", art))
        out.append({"pmid": pmid, "doi": doi.lower(), "title": " ".join(title.split()),
                    "abstract": " ".join(abst.split()), "year": year,
                    "journal": " ".join(jour.split()), "authors": "; ".join(auth[:8]),
                    "ptype": ptypes})
    return out


# ------------------------------------------------------------------- Europe PMC
def epmc(qid, term):
    def fetch():
        recs, cursor, total = [], "*", None
        while True:
            url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json"
                   "&pageSize=1000&resultType=core&cursorMark=" + urllib.parse.quote(cursor)
                   + "&query=" + urllib.parse.quote(term))
            j = json.loads(get(url))
            total = j.get("hitCount", 0) if total is None else total
            for r in j.get("resultList", {}).get("result", []):
                recs.append({
                    "pmid": r.get("pmid", ""), "doi": (r.get("doi") or "").lower(),
                    "title": r.get("title", ""), "abstract": r.get("abstractText", "") or "",
                    "year": str(r.get("pubYear", "")), "journal": r.get("journalTitle", "") or "",
                    "authors": r.get("authorString", "") or "", "ptype": r.get("pubType", "") or "",
                })
            nxt = j.get("nextCursorMark")
            if not nxt or nxt == cursor or len(recs) >= min(total, 3000):
                break
            cursor = nxt
            time.sleep(PAUSE)
        return {"count": total, "retrieved": len(recs), "records": recs}
    return cached("epmc_" + qid, fetch)


# ------------------------------------------------------------------- OpenAlex
def openalex(qid, phrase):
    def fetch():
        recs, cursor, total = [], "*", None
        while True:
            url = ("https://api.openalex.org/works?per-page=200&mailto=" + MAIL
                   + "&filter=" + urllib.parse.quote(
                       f"from_publication_date:{YEAR_FROM}-01-01,"
                       f"to_publication_date:{YEAR_TO}-12-31,"
                       f"title_and_abstract.search:{phrase}")
                   + "&cursor=" + urllib.parse.quote(cursor))
            j = json.loads(get(url))
            total = j["meta"]["count"] if total is None else total
            for w in j.get("results", []):
                recs.append({
                    "pmid": (w.get("ids", {}).get("pmid", "") or "").rsplit("/", 1)[-1],
                    "doi": (w.get("doi") or "").replace("https://doi.org/", "").lower(),
                    "title": w.get("title") or "",
                    "abstract": invert(w.get("abstract_inverted_index")),
                    "year": str(w.get("publication_year") or ""),
                    "journal": ((w.get("primary_location") or {}).get("source") or {}).get(
                        "display_name", "") or "",
                    "authors": "; ".join(
                        (a.get("author") or {}).get("display_name", "")
                        for a in (w.get("authorships") or [])[:8]),
                    "ptype": w.get("type", "") or "",
                })
            cursor = j["meta"].get("next_cursor")
            if not cursor or len(recs) >= total:
                break
            time.sleep(PAUSE)
        return {"count": total, "retrieved": len(recs), "records": recs}
    return cached("openalex_" + qid, fetch)


def invert(idx):
    if not idx:
        return ""
    pos = {}
    for word, places in idx.items():
        for p in places:
            pos[p] = word
    return " ".join(pos[k] for k in sorted(pos))[:4000]


# ------------------------------------------------------------------- AGRIS
def agris(qid, phrase):
    def fetch():
        url = ("https://agris.fao.org/agris-search/biblio.action?format=json&query="
               + urllib.parse.quote(phrase))
        try:
            txt = get(url, tries=1)
            j = json.loads(txt)
        except Exception as exc:
            return {"count": None, "retrieved": 0, "records": [],
                    "error": f"{type(exc).__name__}: {str(exc)[:120]}"}
        return {"count": len(j) if isinstance(j, list) else None,
                "retrieved": 0, "records": [], "note": "endpoint returned non-record payload"}
    return cached("agris_" + qid, fetch)


# ------------------------------------------------------------------- main
def main():
    os.makedirs(SEARCH, exist_ok=True)
    yields, pool = [], []

    plans = [("pubmed", PUBMED_QUERIES, pubmed),
             ("europepmc", EPMC_QUERIES, epmc),
             ("openalex", OPENALEX_QUERIES, openalex),
             ("agris", AGRIS_QUERIES, agris)]

    for src, queries, fn in plans:
        print(f"\n=== {src} ===")
        for qid, term in queries.items():
            try:
                res = fn(qid, term)
            except Exception as exc:
                print(f"  {qid}: FAILED {type(exc).__name__}: {str(exc)[:120]}")
                yields.append({"database": src, "query_id": qid, "query": term,
                               "hits": "", "retrieved": 0, "note": "query failed"})
                continue
            print(f"  {qid}: hits={res.get('count')} retrieved={res.get('retrieved')}"
                  + (f"  [{res['error']}]" if res.get("error") else ""))
            yields.append({"database": src, "query_id": qid, "query": term,
                           "hits": res.get("count"), "retrieved": res.get("retrieved"),
                           "note": res.get("error") or res.get("note") or ""})
            for r in res.get("records", []):
                r = dict(r)
                r["database"], r["query_id"] = src, qid
                pool.append(r)

    cols = ["database", "query_id", "pmid", "doi", "year", "journal", "authors",
            "title", "abstract", "ptype"]
    with open(os.path.join(SEARCH, "pool_raw.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(pool)
    with open(os.path.join(SEARCH, "yields.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["database", "query_id", "hits", "retrieved",
                                          "note", "query"])
        w.writeheader()
        w.writerows(yields)

    # ---- deduplicate: DOI, then PMID, then normalised title
    seen, dedup, dup_count = {}, [], 0
    for r in pool:
        key = ("doi:" + r["doi"]) if r["doi"] else \
              ("pmid:" + r["pmid"]) if r["pmid"] else ("ti:" + norm_title(r["title"]))
        if key in seen:
            dup_count += 1
            prev = seen[key]
            prev["found_in"] = "; ".join(sorted(set(prev["found_in"].split("; ") + [r["database"]])))
            prev["queries"] = "; ".join(sorted(set(prev["queries"].split("; ") + [r["query_id"]])))
            if len(r.get("abstract") or "") > len(prev.get("abstract") or ""):
                prev["abstract"] = r["abstract"]
            continue
        r = dict(r)
        r["dedup_key"] = key
        r["found_in"] = r["database"]
        r["queries"] = r["query_id"]
        seen[key] = r
        dedup.append(r)

    for r in dedup:
        b = blocks_present((r["title"] or "") + " " + (r["abstract"] or ""))
        r["blocks"] = "+".join(sorted(b))
        r["n_domains"] = len(b & {"NUT", "ZOO", "AMR"})
        r["india"] = "Y" if "IND" in b else "N"

    with open(os.path.join(SEARCH, "pool_dedup.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["dedup_key", "found_in", "queries", "pmid", "doi", "year",
                                          "journal", "authors", "title", "abstract", "ptype",
                                          "blocks", "n_domains", "india"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(dedup)

    print(f"\nretrieved rows      : {len(pool)}")
    print(f"duplicates removed  : {dup_count}")
    print(f"unique records      : {len(dedup)}")
    print(f"India + >=2 domains : {sum(1 for r in dedup if r['india'] == 'Y' and r['n_domains'] >= 2)}")


if __name__ == "__main__":
    main()
