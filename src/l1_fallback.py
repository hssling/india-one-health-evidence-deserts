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

EMAIL_RX = re.compile(r"\S+@\S+")
OTHER_COUNTRY_RX = re.compile(r"\b(Pakistan|Bangladesh|Nepal|Bhutan|Myanmar|Sri Lanka)\b", re.I)
NEW_ADDRESS_RX = re.compile(r"\b(Department|Dept|Division|Institutes?|College|Hospital|Laborator(?:y|ies)|Centre|Center|School)\b", re.I)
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

    def place(self, address, indian=False):
        """D12: ordered units printed in one address string. indian=True when OpenAlex matched it to an Indian institution."""
        text = EMAIL_RX.sub(" ", address or "")
        if OTHER_COUNTRY_RX.search(text) and not INDIA_RX.search(text):
            return []
        out = []
        for part in text.split(";"):
            found = []                                    # (start, end, unit), longest names first, no overlaps
            for name, u in sorted(self.states.items(), key=lambda x: -len(x[0])):
                for m in re.finditer(r"\b" + re.escape(name) + r"\b", part, re.I):
                    if all(m.end() <= s or m.start() >= e for s, e, _ in found):
                        found.append((m.start(), m.end(), u))
            found.sort()
            for i, (s, e, u) in enumerate(found):
                if i + 1 < len(found):                    # not the last State: kept only if a new address starts after it
                    between = re.sub(r"^\s+\w+", "", part[e:found[i + 1][0]])     # "Punjab University": part of a name
                    if not NEW_ADDRESS_RX.search(between):
                        continue
                out.append(u)
            if not found and (indian or INDIA_RX.search(text)):
                for name, u in sorted(self.cities.items(), key=lambda x: -len(x[0])):
                    if re.search(r"\b(?:" + re.escape(name) + "|" + re.escape(name.upper()) + r")\b", part):
                        out.append(u)
                        break
        return list(dict.fromkeys(out))

    def is_indian(self, aff):
        return bool(INDIA_RX.search(aff)) or any(rx.search(aff) for rx, _ in self.state_rx)


def locate_authorship(a, M, region_unit, year=None):
    """D12: ordered (unit, how) for one OpenAlex authorship; how is 'printed' or 'institution'."""
    ins = {i["id"]: i for i in a.get("institutions") or []}
    out = []
    for x in a.get("affiliations") or [{"raw_affiliation_string": "", "institution_ids": list(ins)}]:
        s = x.get("raw_affiliation_string") or ""
        here = [ins[i] for i in x.get("institution_ids") or [] if i in ins and ins[i].get("country_code") == "IN"]
        hit = M.place(s, indian=bool(here))
        if hit:
            if "Andhra Pradesh" in hit and year and int(year) <= 2014:           # plan s3
                hit = split_old_andhra(s, hit)
            out += [(u, "printed") for u in hit]
            continue
        parents = {p for i in here for p in i.get("lineage") or [] if p != i["id"]}
        out += [(region_unit(i["id"]), "institution") for i in here if i["id"] not in parents]
    return [(u, h) for u, h in out if u]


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
                    "Nizamabad", "Sanga Reddy", "Sangareddy", "Mahbubnagar", "Mahabubnagar", "Medak", "Adilabad", "Ranga Reddy", "Rangareddy"]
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

