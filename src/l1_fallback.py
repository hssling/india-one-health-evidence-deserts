"""Deviations D2 and D3 (docs/DEVIATIONS.md).

D2  L1 fallback for records without an Indian institution in OpenAlex: title lookup in OpenAlex for records not in
    OpenAlex; then State/UT names, else fixed city names, in OpenAlex raw affiliation strings and PubMed affiliations.
D3  L2: mask "New Delhi metallo" before State-name matching.
"""
import difflib
import re
import time
import urllib.parse

import pandas as pd

INDIA_RX = re.compile(r"\b[Ii][Nn][Dd][Ii][Aa]\b|\bIND\b")
NDM_RX = re.compile(r"new\s+delhi[\s-]+metallo", re.I)


def ntitle(t):
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


class Matcher:
    def __init__(self, state_units_csv, city_units_csv):
        su = pd.read_csv(state_units_csv)
        self.states = dict(zip(su["name"], su["unit"]))
        cu = pd.read_csv(city_units_csv)
        self.cities = dict(zip(cu["city"], cu["unit"]))
        # longest names first so "Srinagar Garhwal" or "New Delhi" win over shorter overlaps
        self.state_rx = [(re.compile(r"\b" + re.escape(n) + r"\b"), u) for n, u in sorted(self.states.items(), key=lambda x: -len(x[0]))]
        self.city_rx = [(re.compile(r"\b" + re.escape(n) + r"\b"), u) for n, u in sorted(self.cities.items(), key=lambda x: -len(x[0]))]

    def units_in_affiliation(self, aff):
        """Units named in one affiliation string; [] if the affiliation is not recognisably Indian."""
        hits = []
        for rx, u in self.state_rx:
            if rx.search(aff):
                hits.append(u)
        if not hits and not INDIA_RX.search(aff):
            return []                                     # not Indian (or not identifiable as Indian)
        if not hits:
            for rx, u in self.city_rx:
                if rx.search(aff):
                    hits.append(u)
                    break                                  # first (longest) city only
        return sorted(set(hits))

    def is_indian(self, aff):
        return bool(INDIA_RX.search(aff)) or any(rx.search(aff) for rx, _ in self.state_rx)


def raw_affiliations(work):
    return [s for a in (work or {}).get("authorships") or [] for s in (a.get("raw_affiliation_strings") or [])]


def pubmed_affiliations(pmids, post, pause=0.34):
    """{pmid: [affiliation strings]} from PubMed efetch XML (POST)."""
    out = {}
    pmids = [p for p in pmids if p]
    for i in range(0, len(pmids), 200):
        xml = post("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                   {"db": "pubmed", "retmode": "xml", "id": ",".join(pmids[i:i + 200])})
        for art in re.findall(r"<PubmedArticle>.*?</PubmedArticle>", xml, re.S):
            pm = (re.search(r"<PMID[^>]*>(\d+)</PMID>", art) or [None, ""])[1]
            out[pm] = [re.sub(r"<[^>]+>", "", a) for a in re.findall(r"<Affiliation>(.*?)</Affiliation>", art, re.S)]
        time.sleep(pause)
    return out


def title_lookup(title, year, oa_get):
    """OpenAlex work for a record not found by DOI/PMID: best title match >= 0.90 with year within one year."""
    if not title:
        return None
    q = re.sub(r"[^\w\s-]", " ", title)[:250]
    j = oa_get("https://api.openalex.org/works?per-page=5&select=id,doi,ids,title,authorships,publication_year&search="
               + urllib.parse.quote(q))
    best, score = None, 0.0
    for w in j.get("results", []):
        s = difflib.SequenceMatcher(None, ntitle(title), ntitle(w.get("title"))).ratio()
        yr_ok = not year or not w.get("publication_year") or abs(int(w["publication_year"]) - int(year)) <= 1
        if s >= 0.90 and yr_ok and s > score:
            best, score = w, s
    return best


def l2_units(text, chart, units):
    """Parent L2 rule (chart.STATES, exact word match, aliases) after masking 'New Delhi metallo' (D3)."""
    t = NDM_RX.sub(" ", text or "")
    names = {chart.STATE_ALIAS.get(s, s) for s in chart.STATES if re.search(r"\b" + re.escape(s) + r"\b", t, re.I)}
    return sorted({units.get(n, "?" + n) for n in names})


TELANGANA_PLACES = ["Hyderabad", "Secunderabad", "Warangal", "Karimnagar", "Rajendranagar", "Nalgonda", "Khammam",
                    "Nizamabad", "Mahbubnagar", "Mahabubnagar", "Medak", "Adilabad", "Ranga Reddy", "Rangareddy"]
ANDHRA_PLACES = ["Visakhapatnam", "Vijayawada", "Guntur", "Tirupati", "Nellore", "Kurnool", "Kakinada", "Anantapur",
                 "Rajahmundry", "Gannavaram", "Ongole", "Eluru", "Srikakulam", "Kadapa", "Chittoor", "Krishna district",
                 "Godavari"]


def split_old_andhra(text, l2u):
    """Records from before the June 2014 bifurcation that name Andhra Pradesh: assigned by the named district or
    city where one is given (Telangana places -> Telangana; both -> both), otherwise kept as Andhra Pradesh. Year is
    the only date available, so the rule applies to records published up to 2014."""
    tg = any(re.search(r"\b" + re.escape(p) + r"\b", text) for p in TELANGANA_PLACES)
    ap = any(re.search(r"\b" + re.escape(p) + r"\b", text) for p in ANDHRA_PLACES)
    if tg and not ap:
        return sorted((set(l2u) - {"Andhra Pradesh"}) | {"Telangana"})
    if tg and ap:
        return sorted(set(l2u) | {"Telangana"})
    return l2u

