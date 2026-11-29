"""
Reproducible title-and-abstract screening of the deduplicated record pool.

Three sequential, fully deterministic gates are applied before any human judgement, so that the
volume presented for dual human screening is defensible and the exclusion reasons are auditable.

  Gate 1  CONCEPT      India, and at least two of the nutrition / zoonoses / AMR blocks
                       (computed in run_search.py, carried in pool_dedup.csv)
  Gate 2  SPECIFICITY  at least two domains evidenced by a *core* term, not an incidental one.
                       "milk", "meat" and "growth" are informative only alongside a core term,
                       so they no longer carry a domain on their own.
  Gate 3  EXCLUSION    named off-topic classes that survive gates 1-2: animal-production
                       zootechnics, crop and soil science, non-bacterial resistance, oncology
                       chemoresistance, and non-antimicrobial contaminants.

Records passing all three gates form the set carried to dual independent human screening
(screening_workbook.csv). Every excluded record keeps a machine-readable reason, so the PRISMA-ScR
exclusion counts are generated rather than asserted.

Usage:  python screen.py
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
SEARCH = os.path.abspath(os.path.join(HERE, "..", "search"))

# --------------------------------------------------------------------- core domain terms
NUT_CORE = [
    "malnutrition", "malnourish", "undernutrition", "under-nutrition", "undernourish",
    "stunting", "stunted", "wasting", "underweight", "anaemia", "anemia", "micronutrient",
    "nutritional status", "growth faltering", "environmental enteric dysfunction",
    "environmental enteropathy", "gut microbiome", "gut microbiota", "intestinal microbiota",
    "infant microbiome", "food insecurity", "food security", "complementary feeding",
    "dietary diversity", "child growth", "linear growth", "nutrient absorption",
    "severe acute malnutrition", "child nutrition", "maternal nutrition", "weight-for-age",
    "height-for-age", "anthropometr",
]
# The zoonoses block is split. Food-animal *production* terms alone are enough to place a record
# on the AMR-zoonoses arm (AMR in poultry or dairy is squarely within scope), but they are not
# enough to place one on the nutrition-zoonoses arm, where an infection, food-safety or residue
# term is required. Without this split, dairy economics and fodder-production papers pass.
ZOO_INFECTION = [
    "zoonos", "zoonotic", "foodborne", "food-borne", "food borne", "food safety", "food chain",
    "antibiotic residue", "antimicrobial residue", "drug residue", "veterinary drug residue",
    "maximum residue limit", "food contamination", "enteric infection", "enteropathogen",
    "diarrhoeal disease", "diarrheal disease", "human-animal interface", "one health",
    "salmonella", "campylobacter", "brucell", "leptospir", "cysticerc", "listeria",
    "shiga toxin", "escherichia coli o157", "cryptosporid", "giardia", "toxoplasm",
    "food-producing animal", "food animal",
]
ZOO_PRODUCTION = [
    "poultry", "broiler", "livestock", "dairy", "backyard poultry", "animal husbandry",
    "veterinary", "farm animal", "swine", "piggery", "slaughterhouse", "abattoir",
    "cattle", "buffalo", "goat farm", "layer bird",
]
ZOO_CORE = ZOO_INFECTION + ZOO_PRODUCTION
AMR_CORE = [
    "antimicrobial resistance", "antibiotic resistance", "antibacterial resistance",
    "multidrug-resistant", "multidrug resistant", "multi-drug resistant", "multidrug resistance",
    "esbl", "extended-spectrum beta-lactamase", "extended spectrum beta lactamase",
    "carbapenem", "colistin", "methicillin-resistant", "resistome", "resistance gene",
    "antimicrobial use", "antibiotic use", "antimicrobial consumption", "antibiotic consumption",
    "growth promoter", "antimicrobial stewardship", "antibiotic stewardship",
    "antimicrobial residue", "beta-lactamase", "antibiotic exposure", "antibiotic prescri",
]
# Terms that must not be matched as substrings. Bare "amr" matched Amravati, Amrita and Amreli;
# bare "bla" matched Blanco and black. Both are kept, but only as whole tokens or gene prefixes.
AMR_CORE_STRICT = [r"\bAMR\b", r"\bmcr-1\b", r"\bbla(TEM|CTX|SHV|NDM|OXA|KPC|IMP|VIM|CMY)"]

# --------------------------------------------------------------------- exclusion classes
EXCLUDE = {
    "animal_production": [
        r"growth performance", r"feed conversion", r"carcass (trait|characteristic|quality|yield)",
        r"body weight gain", r"feed (additive|efficiency|intake|supplement)",
        r"egg (production|quality)", r"milk yield", r"laying hen", r"weaned (pig|piglet|calf)",
        r"phytogenic", r"probiotic supplementation in (broiler|chick|pig|calf|fish)",
        r"aquaculture", r"shrimp", r"fingerling", r"rumen fermentation", r"silage",
        r"dietary (inclusion|supplementation) of .{0,40}(broiler|chick|pig|calf|fish|goat|sheep)",
    ],
    "plant_soil_science": [
        r"soil (health|quality|microb|amendment|fertil)", r"crop (yield|residue|productivity)",
        r"plant growth[- ]promoting", r"fertilizer", r"phytoremediat", r"agronom",
        r"rhizospher", r"germination", r"cultivar", r"post-?harvest loss",
        r"first report of .{0,60}virus", r"crop weather", r"irrigation", r"mulch",
        r"yield and (its )?(quality|attributes)", r"intercrop", r"kharif", r"horticultur",
    ],
    "agri_economics_marketing": [
        r"buying behaviou?r", r"marketing practice", r"customer awareness", r"consumer preference",
        r"food price report", r"market (report|assessment|linkage)", r"value chain analysis",
        r"willingness to pay", r"cost of cultivation", r"benefit[- ]cost ratio",
        r"subsistence farming", r"household baseline", r"renewable energy",
    ],
    "non_bacterial_resistance": [
        r"insecticide resistance", r"anthelmintic resistance", r"acaricide resistance",
        r"antifungal resistance", r"antiviral resistance", r"antiretroviral resistance",
        r"artemisinin resistance", r"herbicide resistance", r"fungicide resistance",
    ],
    "oncology_chemoresistance": [
        r"chemoresistan", r"chemotherapy resistance", r"tumou?r cell", r"cancer cell line",
        r"apoptosis", r"cytotoxicity against .{0,30}cancer",
    ],
    "non_antimicrobial_contaminant": [
        r"heavy metal", r"microplastic", r"pesticide residue", r"aflatoxin",
        r"lead (exposure|level)", r"arsenic", r"cadmium", r"melamine adulterat",
    ],
    "insulin_metabolic_resistance": [
        r"insulin resistance", r"antimicrobial peptide activity", r"drug resistance in epilepsy",
    ],
}
EXCLUDE_RX = {k: re.compile("|".join(v), re.I) for k, v in EXCLUDE.items()}

# Generic repositories and preprint/dataset hosts indexed by OpenAlex alongside journal articles.
REPOSITORY_RX = re.compile(
    r"zenodo|figshare|researchgate|SSRN|Preprints\.org|Authorea|bioRxiv|medRxiv|"
    r"Research Square|OSF Preprints|Dryad|Mendeley Data|SocArXiv|EarthArXiv", re.I)


def _rx(terms, extra=()):
    """Word-boundary-anchored alternation. Terms are stems, so only the left edge is anchored:
    'zoonos' must still match 'zoonoses' and 'zoonosis', but 'amr' must not match 'Amravati'."""
    pat = [r"\b" + re.escape(t).replace(r"\ ", r"[\s\-]") for t in terms]
    return re.compile("|".join(pat + list(extra)), re.I)


CORE_RX = {"NUT": _rx(NUT_CORE), "AMR": _rx(AMR_CORE, AMR_CORE_STRICT),
           "ZOO_INF": _rx(ZOO_INFECTION), "ZOO_PROD": _rx(ZOO_PRODUCTION)}


def nexus_links(text):
    """Return the set of nexus arms a record can support.

    NZ  nutrition <-> zoonoses/food safety   needs an infection/food-safety/residue term
    NA  nutrition <-> AMR
    ZA  zoonoses  <-> AMR                    food-animal production terms suffice here
    """
    h = {d: bool(rx.search(text or "")) for d, rx in CORE_RX.items()}
    links = set()
    if h["NUT"] and h["ZOO_INF"]:
        links.add("NZ")
    if h["NUT"] and h["AMR"]:
        links.add("NA")
    if h["AMR"] and (h["ZOO_INF"] or h["ZOO_PROD"]):
        links.add("ZA")
    return links


def main():
    rows = list(csv.DictReader(open(os.path.join(SEARCH, "pool_dedup.csv"), encoding="utf-8")))
    kept, excluded, counts = [], [], {}

    def drop(r, reason):
        r = dict(r)
        r["exclusion_reason"] = reason
        excluded.append(r)
        counts[reason] = counts.get(reason, 0) + 1

    for r in rows:
        text = (r["title"] or "") + " " + (r["abstract"] or "")

        # Gate 1 - concept. The mechanism arm is exempt from the India criterion: the protocol
        # admits non-India evidence solely to substantiate the nutrition-AMR biological pathway,
        # so those records are held to the nutrition-AMR link instead.
        mechanism = "P5_mechanism_nonindia_nutrition_amr" in (r.get("queries") or "")
        if r["india"] != "Y" and not mechanism:
            drop(r, "G1_not_India")
            continue
        if int(r["n_domains"]) < 2 and not mechanism:
            drop(r, "G1_fewer_than_two_domains")
            continue

        # Gate 2 - specificity: at least one nexus arm evidenced by core terms
        links = nexus_links(text)
        if mechanism and "NA" not in links:
            drop(r, "G2_mechanism_arm_without_nutrition_AMR_link")
            continue
        if not links:
            drop(r, "G2_no_core_nexus_link")
            continue

        # Gate 3 - named off-topic classes
        hit = next((k for k, rx in EXCLUDE_RX.items() if rx.search(text)), None)
        if hit:
            drop(r, "G3_" + hit)
            continue

        # Gate 3b - publication vehicle. The protocol admits peer-reviewed literature and the
        # designated policy/surveillance documents retrieved by hand; generic repository deposits,
        # dataset records and conference abstracts indexed by OpenAlex are not eligible.
        if REPOSITORY_RX.search(r.get("journal") or "") or \
                (r.get("ptype") or "").lower() in ("dataset", "peer-review", "paratext"):
            drop(r, "G3b_repository_or_dataset_record")
            continue

        r = dict(r)
        r["nexus_links"] = ",".join(sorted(links))
        r["screen_A"] = ""   # to be completed by author 1
        r["screen_B"] = ""   # to be completed by author 2
        r["screen_note"] = ""
        kept.append(r)

    out_cols = ["dedup_key", "found_in", "pmid", "doi", "year", "journal", "authors", "title",
                "nexus_links", "blocks", "ptype", "screen_A", "screen_B", "screen_note",
                "abstract"]
    with open(os.path.join(SEARCH, "screening_workbook.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=out_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(kept)

    with open(os.path.join(SEARCH, "excluded_records.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["exclusion_reason", "pmid", "doi", "year", "journal",
                                          "title"], extrasaction="ignore")
        w.writeheader()
        w.writerows(excluded)

    total = len(rows)
    print(f"records screened          : {total}")
    for k in sorted(counts):
        print(f"  excluded {k:34s}: {counts[k]}")
    print(f"carried to human screening: {len(kept)}")

    with open(os.path.join(SEARCH, "screen_counts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["stage", "n"])
        w.writerow(["unique_records_screened", total])
        for k in sorted(counts):
            w.writerow(["excluded_" + k, counts[k]])
        w.writerow(["carried_to_human_screening", len(kept)])


if __name__ == "__main__":
    main()
