"""
Structured charting of the included records into the evidence map.

Every record included at stage 2 (search/included_records.csv) is charted on the dimensions the
review reports. The rules are deterministic and declared here; their agreement with reference
coding by reading is measured on a random sample (validate_charting.py) and reported.

  setting      Indian record, or non-India mechanism-arm record (low- and middle-income setting)
  arm          nexus link(s) the record addresses: NZ nutrition-zoonoses/food safety,
               NA nutrition-AMR, ZA zoonoses/food safety-AMR. A record may carry several.
  design       study design from publication type and abstract cues, with analytical designs
               (trial, cohort, case-control, analytical cross-sectional, modeling or time-series)
               separated from descriptive ones
  compartment  biological compartment(s) the record addresses: human, animal, food, environment.
               Policy or governance focus is charted separately and is not a compartment.
  pathogen     priority organisms named in the title or abstract
  state        Indian state or union territory named in the title or abstract
  era          2010-2017 or 2018-2026

Usage:  python chart.py
"""
import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
SEARCH = os.path.abspath(os.path.join(HERE, "..", "search"))
BUILD = os.path.abspath(os.path.join(HERE, "..", "build"))


def rx(*pats):
    return re.compile("|".join(pats), re.I)


# ------------------------------------------------------------------ nexus domains (for arms)
# Stricter than the screening terms: a domain is credited only by a term that makes it a subject
# of the record. Anaemia counts as nutrition only when nutritional or iron-deficiency anaemia is
# meant; the gut microbiome counts only alongside early-life, diet, growth or nutrition content;
# "One Health" alone does not credit the zoonoses/food-safety domain.
NUT_STRONG = rx(r"\bmalnutrition", r"\bmalnourish", r"\bundernutrition", r"\bunder-nutrition",
                r"\bundernourish", r"\bstunt", r"\bwasting\b", r"\bunderweight", r"\bmicronutrient",
                r"\bnutritional status", r"\bgrowth faltering", r"environmental enteric dysfunction",
                r"environmental enteropathy", r"\bcomplementary feeding", r"\bdietary diversity",
                r"\bchild growth", r"\blinear growth", r"weight[- ]for[- ]age",
                r"(height|length)[- ]for[- ]age", r"\banthropometr", r"severe acute malnutrition",
                r"\bchild nutrition", r"\bmaternal nutrition", r"\bnutritional (support|deficien)",
                r"iron[- ]deficiency", r"nutritional an(a)?emia", r"\bbreastfe", r"\bdiet(ary)?\b",
                r"\bnutrition\b", r"\bfood insecurity", r"\bfortif", r"\bBMI\b|body mass index",
                r"\bweight gain\b", r"\bgrowth (outcome|velocity|trajector)",
                r"\bvitamin [A-Z0-9]+ deficiency")
MICROBIOME = rx(r"\bgut microbio", r"\bintestinal microbio", r"\bresistome", r"\bmicrobiome")
EARLY_LIFE = rx(r"\binfant", r"\bchild", r"\bneonat", r"\bnewborn", r"\bpreschool", r"\bdiet",
                r"\bgrowth\b", r"\bnutrition", r"\bbreast")
ZOO = rx(r"\bzoono", r"\bfood[- ]?borne", r"\bfood safety", r"\bfood chain", r"\bfood[- ]producing",
         r"\bfood animal", r"\b(antibiotic|antimicrobial|drug|veterinary drug) residue",
         r"maximum residue limit", r"\bfood contamination", r"\benteric (infection|pathogen|fever)",
         r"\benteropathogen", r"\bdiarrh(o)?e", r"\bdysenter", r"human[- ]animal",
         r"\bsalmonell", r"\bcampylobacter", r"\bbrucell", r"\bleptospir", r"\blisteri",
         r"\bshig", r"\bvibrio", r"\bcholera", r"\baeromonas", r"\btyph", r"\bshiga toxin",
         r"\bO157", r"\bcryptosporid", r"\bgiardi", r"\btoxoplasm", r"\bcysticerc",
         r"\bwaterborne", r"\bstreet food", r"\bready[- ]to[- ]eat", r"\bmeat\b", r"\bmilk\b",
         r"\begg(s)?\b", r"\bseafood", r"\bfish\b")
ZOO_PROD = rx(r"\bpoultry", r"\bbroiler", r"\blivestock", r"\bdairy", r"\bveterinar",
              r"\bfarm animal", r"\bswine\b", r"\bpig(s|let|gery)?\b", r"\bslaughter",
              r"\babattoir", r"\bcattle\b", r"\bbuffalo", r"\bgoat", r"\bsheep\b", r"\bduck",
              r"\bchicken", r"\blayer (bird|farm)", r"\bmastitis", r"\baquacultur", r"\bbovine",
              r"\bcalves\b", r"\bcamel")
AMR = rx(r"antimicrobial resistan", r"antibiotic resistan", r"antibacterial resistan",
         r"multi[- ]?drug[- ]resist", r"\bMDR\b", r"\bXDR\b", r"\bESBL", r"extended[- ]spectrum",
         r"\bcarbapenem", r"\bcolistin", r"\bmcr-\d", r"methicillin[- ]resistan", r"\bMRSA\b",
         r"\bresistome", r"resistance gene", r"\bARGs?\b", r"antimicrobial (use|usage|consumption)",
         r"antibiotic (use|usage|consumption|exposure|prescri|treatment|course|prophylaxis)",
         r"\bgrowth promoter", r"\bstewardship", r"\bresidue", r"\bbla[A-Z]{2,4}",
         r"\bAMR\b", r"susceptibility (pattern|profile|testing)", r"\bantibiogram",
         r"drug[- ]resistan", r"\bazithromycin\b", r"fluoroquinolone|ciprofloxacin",
         r"\bsusceptib\w* (strains?|isolates?|to|pattern|profile)", r"\bchloramphenicol")

# ------------------------------------------------------------------ compartments
COMPARTMENT = {
    # Sampling context only: generic mentions ("human health", "children are at risk") are
    # background in most abstracts and are not evidence that people were sampled.
    "human": rx(r"\bpatients?\b", r"\bclinical (isolates?|samples?|specimens?|cases?)",
                r"\bhospitali[sz]ed\b", r"\b(stool|faecal|fecal|blood|urine|sputum|nasal|hand) "
                r"(samples?|cultures?|isolates?|specimens?|swabs?)", r"\bblood ?stream infection",
                r"\bbacter(a)?emia", r"\bfarm ?workers?\b", r"\b(animal|food|meat) handlers?\b",
                r"\bparticipants\b", r"\bsubjects\b", r"\bcases? of\b", r"\bchildren (with|aged|admitted|presenting)",
                r"\btravell?ers\b", r"\bcase[- ]control\b", r"\bcohort\b"),
    "animal": rx(r"\bpoultry\b", r"\bbroiler", r"\bcattle\b", r"\bbuffalo", r"\bswine\b",
                 r"\bpig(s|let)?\b", r"\bgoat", r"\bsheep\b", r"\blivestock\b", r"\bdairy (cow|herd|farm|animal)",
                 r"\bveterinar", r"\banimal husbandry\b", r"\bfarm animal", r"\bmastitis\b",
                 r"\bcalves\b", r"\bduck", r"\bcamel", r"\bdogs?\b", r"\bcompanion animal",
                 r"\bcloacal\b", r"\bfaecal samples? (from|of) (animals|birds)"),
    "food": rx(r"\bmilk\b", r"\bmeat\b", r"\bfood samples?", r"\bretail\b", r"\bready[- ]to[- ]eat\b",
               r"\bfood chain\b", r"\bstreet food", r"\bfood products?", r"\begg(s)?\b",
               r"\bseafood", r"\bfish\b", r"\bvegetables?\b", r"\bfruits?\b", r"\bcheese\b",
               r"\bdairy products?", r"\bfoods of animal origin", r"\bsprouts\b", r"\bresidues? in (milk|meat|eggs?)"),
    "environment": rx(r"\bwater\b", r"\bsewage\b", r"\beffluent", r"\bsoil\b", r"\briver", r"\blake\b",
                      r"\bponds?\b", r"\bwastewater", r"\benvironmental samples?", r"\bmanure",
                      r"\blitter\b", r"\bslurry\b", r"\bsediment", r"\bwetland", r"\bfarm environment"),
}
GOVERNANCE = rx(r"\bpolic(y|ies)\b", r"national action plan", r"\bgovernance\b", r"\bregulat",
                r"\bstewardship programme?\b", r"surveillance (system|network|programme|program)\b",
                r"\bintersectoral\b", r"\binter-sectoral\b", r"\bNAP-AMR\b", r"\blegal framework",
                r"\bban on\b|\bprohibition\b")

# ------------------------------------------------------------------ designs
ANALYTIC_CUES = rx(r"risk factors?", r"odds ratio", r"\baOR\b", r"logistic regression",
                   r"multivariab", r"multivariate analys", r"determinants? of", r"predictors? of",
                   r"factors associated", r"association between", r"associated with (a )?(higher|lower|increased|reduced|greater|significant)",
                   r"\bp ?[<=] ?0\.0", r"relative risk", r"hazard ratio", r"prevalence ratio",
                   r"regression (model|analys)")
DESIGN = [
    ("systematic review or meta-analysis", rx(r"systematic review", r"meta-analys", r"scoping review",
                                              r"umbrella review")),
    ("narrative review or commentary", rx(r"^(a |an )?(narrative |mini[- ]|critical |comprehensive |brief )?review\b",
                                          r"\breview\b(?!ed)", r"\boverview\b", r"\bperspective\b",
                                          r"\bcommentary\b", r"\bviewpoint\b", r"\bopinion\b")),
    ("trial", rx(r"randomi[sz]ed", r"clinical trial", r"\bRCT\b", r"placebo[- ]controlled")),
    ("cohort or longitudinal study", rx(r"\bcohort\b", r"\blongitudinal", r"follow[- ]up study",
                                        r"birth cohort")),
    ("case-control study", rx(r"case[- ]control")),
    ("modeling, time-series or economic analysis", rx(r"\bmodell?ing\b", r"cost[- ]effective",
                                                       r"agent[- ]based", r"time[- ]series",
                                                       r"\bforecast", r"burden estimat", r"\bsimulat")),
    ("qualitative or knowledge-attitude-practice study", rx(r"knowledge,? attitudes?", r"\bKAP\b",
                                                           r"\bqualitative\b", r"focus group",
                                                           r"in-depth interview", r"\bperceptions?\b")),
    ("case report or case series", rx(r"case report", r"case series", r"\ba (rare )?case of\b",
                                      r"\bcase presentation")),
    ("surveillance or program report", rx(r"surveillance (report|data|network|study)",
                                            r"annual report", r"\bsentinel", r"programme data")),
]
DESCRIPTIVE_LAB = rx(r"whole[- ]genome", r"\bgenom", r"\bmetagenom", r"molecular characteri[sz]",
                     r"\bsequenc", r"\bPCR\b", r"\bplasmid", r"\bMLST\b", r"\btyping\b")
DESCRIPTIVE_PREV = rx(r"cross[- ]sectional", r"\bprevalence", r"\bisolat", r"susceptibility",
                      r"\bantibiogram", r"\boccurrence", r"\bdetection", r"\bsurvey")
ANALYTIC = {"trial", "cohort or longitudinal study", "case-control study",
            "analytical cross-sectional study", "modeling, time-series or economic analysis"}

PATHOGENS = ["Escherichia coli", "Klebsiella", "Salmonella", "Staphylococcus aureus",
             "Campylobacter", "Enterococcus", "Acinetobacter", "Pseudomonas", "Vibrio",
             "Shigella", "Listeria", "Brucella", "Leptospira", "Clostridium", "Proteus",
             "Aeromonas"]
TYPHOIDAL = rx(r"\btyphi\b", r"\bparatyphi", r"\btyphoid", r"enteric fever")

STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
          "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
          "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
          "Odisha", "Orissa", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Tamilnadu", "Telangana",
          "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Delhi", "Puducherry",
          "Pondicherry", "Jammu and Kashmir", "Ladakh", "Chandigarh", "Andaman"]
STATE_ALIAS = {"Orissa": "Odisha", "Tamilnadu": "Tamil Nadu", "Pondicherry": "Puducherry"}
ARM_LABEL = {"NZ": "nutrition-zoonoses", "NA": "nutrition-AMR", "ZA": "zoonoses-AMR"}


def clean(t):
    return re.sub(r"<[^>]+>|&#x?[0-9a-f]+;", " ", t or "")


def domains(text):
    nut = bool(NUT_STRONG.search(text)) or (bool(MICROBIOME.search(text)) and bool(EARLY_LIFE.search(text)))
    zoo = bool(ZOO.search(text))
    prod = bool(ZOO_PROD.search(text))
    amr = bool(AMR.search(text))
    return nut, zoo, prod, amr


def arms_for(text):
    nut, zoo, prod, amr = domains(text)
    a = set()
    if nut and (zoo or prod):
        a.add("NZ")
    if nut and amr:
        a.add("NA")
    if amr and (zoo or prod):
        a.add("ZA")
    return a


def design_for(text, ptype):
    pt = (ptype or "").lower()
    title = text.split(". ", 1)[0]
    if "systematic review" in pt or "meta-analysis" in pt or "scoping review" in pt:
        return "systematic review or meta-analysis"
    if "randomized controlled trial" in pt or "clinical trial" in pt:
        return "trial"
    if "case reports" in pt:
        return "case report or case series"
    for name, pat in DESIGN:
        target = title if name == "narrative review or commentary" else text
        if name == "narrative review or commentary" and ("review" in pt and "systematic" not in pt):
            return name
        if pat.search(target):
            return name
    if DESCRIPTIVE_PREV.search(text) and ANALYTIC_CUES.search(text):
        return "analytical cross-sectional study"
    if DESCRIPTIVE_LAB.search(text):
        return "genomic or molecular characterization"
    if DESCRIPTIVE_PREV.search(text):
        return "descriptive prevalence or cross-sectional study"
    return "other or unclear"


def chart_record(r, mechanism_only):
    text = clean(r["title"]) + ". " + clean(r["abstract"])
    arms = arms_for(text)
    if not arms:                              # every included record carries at least one arm;
        arms = set(a for a in (r.get("nexus_links") or "").split(",") if a)   # fall back to screening
    if not arms:                              # recovered records carry no screening codes
        from screen import nexus_links
        arms = nexus_links(text)
    comp = [c for c, pat in COMPARTMENT.items() if pat.search(text)]
    design = design_for(text, r.get("ptype"))
    paths = [p for p in PATHOGENS if re.search(re.escape(p), text, re.I)]
    states = sorted({STATE_ALIAS.get(s, s) for s in STATES
                     if re.search(r"\b" + re.escape(s) + r"\b", text, re.I)})
    year = r.get("year") or ""
    return {
        "dedup_key": r["dedup_key"], "pmid": r.get("pmid", ""), "doi": r.get("doi", ""),
        "year": year, "era": "2010-2017" if year and year < "2018" else "2018-2026",
        "journal": r.get("journal", ""), "title": r.get("title", ""),
        "setting": "non-India mechanism arm" if mechanism_only else "India",
        "arms": ",".join(sorted(arms)), "n_arms": len(arms),
        "compartments": "; ".join(comp) or "unspecified", "n_compartments": len(comp),
        "governance_focus": "yes" if GOVERNANCE.search(text) else "no",
        "design": design, "analytic": "yes" if design in ANALYTIC else "no",
        "pathogens": "; ".join(paths),
        "typhoidal": "yes" if TYPHOIDAL.search(text) else "no",
        "states": "; ".join(states),
    }


def summarize(charted):
    def count(key, split=None, rows=None):
        c = collections.Counter()
        for r in rows if rows is not None else charted:
            for item in (r[key].split(split) if split else [r[key]]):
                item = item.strip()
                if item:
                    c[item] += 1
        return c

    arm_single = collections.Counter()
    for r in charted:
        for a in (a for a in r["arms"].split(",") if a):
            arm_single[ARM_LABEL[a]] += 1
    za = [r for r in charted if "ZA" in r["arms"]]
    za_human_only = [r for r in za if r["compartments"] == "human"]
    return {
        "n_charted": len(charted),
        "by_arm": dict(arm_single),
        "records_spanning_all_three": sum(1 for r in charted if r["n_arms"] == 3),
        "by_arm_combination": dict(count("arms")),
        "by_era": dict(count("era")),
        "by_design": dict(count("design")),
        "n_analytic": sum(1 for r in charted if r["analytic"] == "yes"),
        "by_compartment": dict(count("compartments", ";")),
        "n_multicompartment": sum(1 for r in charted if r["n_compartments"] >= 2),
        "n_governance_focus": sum(1 for r in charted if r["governance_focus"] == "yes"),
        "by_pathogen": dict(count("pathogens", ";").most_common(12)),
        "n_typhoidal": sum(1 for r in charted if r["typhoidal"] == "yes"),
        "za_n": len(za),
        "za_with_animal_or_food": sum(1 for r in za if "animal" in r["compartments"]
                                      or "food" in r["compartments"]),
        "za_human_only": len(za_human_only),
        "za_human_only_typhoidal": sum(1 for r in za_human_only if r["typhoidal"] == "yes"),
        "by_state": dict(count("states", ";").most_common(15)),
        "n_states_named": len(count("states", ";")),
        "by_year": dict(sorted(count("year").items())),
        "n_with_state": sum(1 for r in charted if r["states"]),
    }


def main():
    os.makedirs(BUILD, exist_ok=True)
    pool = {r["dedup_key"]: r for r in csv.DictReader(
        open(os.path.join(SEARCH, "pool_dedup.csv"), encoding="utf-8"))}
    rows = list(csv.DictReader(open(os.path.join(SEARCH, "included_records.csv"),
                                    encoding="utf-8-sig")))
    charted = []
    for r in rows:
        p = pool[r["dedup_key"]]
        mech_only = "P5_mechanism" in (p.get("queries") or "") and p.get("india") != "Y"
        charted.append(chart_record(r, mech_only))

    with open(os.path.join(BUILD, "evidence_map.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(charted[0].keys()))
        w.writeheader()
        w.writerows(charted)

    india = [r for r in charted if r["setting"] == "India"]
    mech = [r for r in charted if r["setting"] != "India"]
    stats = summarize(india)
    stats["n_included_total"] = len(charted)
    stats["n_mechanism_arm"] = len(mech)
    stats["mechanism"] = summarize(mech) if mech else {}
    json.dump(stats, open(os.path.join(BUILD, "evidence_map_stats.json"), "w", encoding="utf-8"),
              indent=2)

    print("included records: %d (India %d, non-India mechanism arm %d)"
          % (len(charted), len(india), len(mech)))
    print("Indian records by arm:", stats["by_arm"], "| all three:",
          stats["records_spanning_all_three"])
    print("arm combinations:", stats["by_arm_combination"])
    print("designs:")
    for k, v in sorted(stats["by_design"].items(), key=lambda x: -x[1]):
        print("  %-50s %4d" % (k, v))
    print("analytic designs:", stats["n_analytic"])
    print("compartments:", stats["by_compartment"], "| >=2 biological:",
          stats["n_multicompartment"], "| governance focus:", stats["n_governance_focus"])
    print("ZA records %d: with animal/food %d, human-only %d (typhoidal %d)" % (
        stats["za_n"], stats["za_with_animal_or_food"], stats["za_human_only"],
        stats["za_human_only_typhoidal"]))
    print("state named:", stats["n_with_state"], "| distinct states:", stats["n_states_named"])
    print("era:", stats["by_era"])
    print("pathogens:", stats["by_pathogen"])


if __name__ == "__main__":
    main()
