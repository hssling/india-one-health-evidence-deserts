"""
Controlled-vocabulary and free-text term blocks for the nutrition-zoonoses-AMR scoping review.

One definition of the search concept, rendered into each database's native syntax and into a
local regular expression. The local regex is what makes cross-database screening uniform: records
retrieved from indexes that do not support full Boolean nesting (OpenAlex, AGRIS) are screened
against exactly the same concept definition as records retrieved from PubMed and Europe PMC.

Blocks
------
NUT  nutrition / growth / gut ecology
ZOO  zoonotic and food-borne disease, food safety, food-animal production, residues
AMR  antimicrobial resistance and antimicrobial use
IND  India

Concept = IND AND at least two of (NUT, ZOO, AMR)

A separate mechanism arm (MECH) retrieves non-India evidence for the nutrition-AMR biological
pathway only, because the review admits such studies solely to substantiate mechanism.
"""

# --------------------------------------------------------------------------- free text
NUT_TIAB = [
    "malnutrition", "undernutrition", "under-nutrition", "undernourish*", "stunting", "stunted",
    "wasting", "underweight", "anaemia", "anemia", "micronutrient*", "nutritional status",
    "growth faltering", "linear growth", "child growth", "environmental enteric dysfunction",
    "environmental enteropathy", "gut microbiome", "gut microbiota", "intestinal microbiota",
    "food security", "food insecurity", "complementary feeding", "infant feeding",
    "animal-source food*", "animal source food*", "dietary diversity", "nutrient absorption",
]
ZOO_TIAB = [
    "zoonos*", "zoonotic", "foodborne", "food-borne", "food borne", "food safety", "food chain",
    "antibiotic residue*", "antimicrobial residue*", "drug residue*", "maximum residue limit*",
    "veterinary drug residue*", "poultry", "broiler*", "livestock", "dairy", "dairying", "milk",
    "meat", "food animal*", "food-producing animal*", "abattoir", "slaughterhouse",
    "Salmonella", "Campylobacter", "Brucella", "Leptospira", "Coxiella", "human-animal interface",
]
AMR_TIAB = [
    "antimicrobial resistance", "antibiotic resistance", "antibacterial resistance",
    "drug resistance", "multidrug-resistant", "multidrug resistant", "multi-drug resistant",
    "ESBL", "extended-spectrum beta-lactamase*", "extended spectrum beta lactamase*",
    "carbapenem*", "colistin", "methicillin-resistant", "resistome", "resistance gene*",
    "antimicrobial use", "antibiotic use", "antimicrobial consumption", "antibiotic consumption",
    "growth promoter*", "antimicrobial stewardship", "antibiotic stewardship",
]
IND_TIAB = ["India", "Indian"]

# --------------------------------------------------------------------------- MeSH
NUT_MESH = [
    "Malnutrition", "Child Nutrition Disorders", "Growth Disorders", "Nutritional Status",
    "Gastrointestinal Microbiome", "Anemia, Iron-Deficiency", "Infant Nutrition Disorders",
    "Food Insecurity", "Thinness",
]
ZOO_MESH = [
    "Zoonoses", "Foodborne Diseases", "Food Safety", "Food Contamination", "Drug Residues",
    "Milk", "Poultry", "Livestock", "Dairying", "Meat", "Animal Husbandry", "One Health",
]
AMR_MESH = [
    "Drug Resistance, Bacterial", "Drug Resistance, Multiple, Bacterial", "Anti-Bacterial Agents",
    "Antimicrobial Stewardship", "beta-Lactamases", "Anti-Infective Agents",
]
IND_MESH = ["India"]

YEAR_FROM, YEAR_TO = 2010, 2026


# --------------------------------------------------------------------------- PubMed
def _pm(tiab, mesh):
    parts = ['"%s"[Mesh]' % m for m in mesh]
    parts += ['%s[tiab]' % t if ("*" in t or " " not in t) else '"%s"[tiab]' % t for t in tiab]
    return "(" + " OR ".join(parts) + ")"


PM_NUT, PM_ZOO = _pm(NUT_TIAB, NUT_MESH), _pm(ZOO_TIAB, ZOO_MESH)
PM_AMR, PM_IND = _pm(AMR_TIAB, AMR_MESH), _pm(IND_TIAB, IND_MESH)
PM_DATE = '("%d"[dp] : "%d"[dp])' % (YEAR_FROM, YEAR_TO)

PUBMED_QUERIES = {
    "P1_india_nutrition_AND_zoonoses":
        f"{PM_IND} AND {PM_NUT} AND {PM_ZOO} AND {PM_DATE}",
    "P2_india_nutrition_AND_amr":
        f"{PM_IND} AND {PM_NUT} AND {PM_AMR} AND {PM_DATE}",
    "P3_india_zoonoses_AND_amr":
        f"{PM_IND} AND {PM_ZOO} AND {PM_AMR} AND {PM_DATE}",
    "P4_india_onehealth_policy":
        f'{PM_IND} AND ("One Health"[Mesh] OR "one health"[tiab] OR "intersectoral"[tiab] OR '
        f'"inter-sectoral"[tiab] OR "national action plan"[tiab] OR "policy coherence"[tiab] OR '
        f'"health policy"[Mesh]) AND ({PM_AMR} OR {PM_NUT} OR {PM_ZOO}) AND {PM_DATE}',
    "P5_mechanism_nonindia_nutrition_amr":
        f'{PM_NUT} AND {PM_AMR} AND ("developing countries"[Mesh] OR "low-income"[tiab] OR '
        f'"middle-income"[tiab] OR LMIC*[tiab] OR "low- and middle-income"[tiab]) AND '
        f'(review[pt] OR "systematic review"[pt] OR meta-analysis[pt] OR "cohort studies"[Mesh]) '
        f'AND {PM_DATE}',
}

# --------------------------------------------------------------------------- Europe PMC
def _epmc(tiab):
    return "(" + " OR ".join('(TITLE_ABS:"%s")' % t.replace("*", "") for t in tiab) + ")"


EP_NUT, EP_ZOO, EP_AMR, EP_IND = (_epmc(NUT_TIAB), _epmc(ZOO_TIAB),
                                  _epmc(AMR_TIAB), _epmc(IND_TIAB))
EP_DATE = "(FIRST_PDATE:[%d-01-01 TO %d-12-31])" % (YEAR_FROM, YEAR_TO)

EPMC_QUERIES = {
    "E1_india_nutrition_AND_zoonoses": f"{EP_IND} AND {EP_NUT} AND {EP_ZOO} AND {EP_DATE}",
    "E2_india_nutrition_AND_amr":      f"{EP_IND} AND {EP_NUT} AND {EP_AMR} AND {EP_DATE}",
    "E3_india_zoonoses_AND_amr":       f"{EP_IND} AND {EP_ZOO} AND {EP_AMR} AND {EP_DATE}",
    "E4_india_onehealth_policy":
        f'{EP_IND} AND ((TITLE_ABS:"one health") OR (TITLE_ABS:"national action plan") OR '
        f'(TITLE_ABS:"intersectoral")) AND ({EP_AMR} OR {EP_NUT} OR {EP_ZOO}) AND {EP_DATE}',
}

# --------------------------------------------------------------------------- OpenAlex
# OpenAlex's title_and_abstract.search accepts parenthesised Boolean with quoted phrases, so the
# same three-block logic is reproduced. Phrase lists are trimmed to the highest-yield terms to keep
# the request URI within the service's limit; the identical local concept regex is applied to every
# returned record afterwards, so the effective eligibility rule is the same across all databases.
def _oa(terms):
    return "(" + " OR ".join('"%s"' % t for t in terms) + ")"


OA_NUT = _oa(["malnutrition", "undernutrition", "stunting", "wasting", "anaemia", "anemia",
              "micronutrient", "nutritional status", "environmental enteric dysfunction",
              "gut microbiome", "gut microbiota", "food security", "complementary feeding",
              "child growth"])
OA_ZOO = _oa(["zoonotic", "zoonoses", "foodborne", "food-borne", "food safety", "food chain",
              "antibiotic residues", "maximum residue limit", "poultry", "livestock", "dairy",
              "milk", "meat", "food animals", "Salmonella", "Campylobacter", "Brucella",
              "slaughterhouse"])
OA_AMR = _oa(["antimicrobial resistance", "antibiotic resistance", "multidrug-resistant", "ESBL",
              "extended-spectrum beta-lactamase", "carbapenem", "colistin", "resistome",
              "antimicrobial use", "antibiotic use", "antimicrobial stewardship",
              "growth promoter"])
OA_IND = _oa(["India", "Indian"])
OA_POL = _oa(["One Health", "national action plan", "intersectoral", "inter-sectoral",
              "policy coherence", "health policy", "surveillance system"])

OPENALEX_QUERIES = {
    "O1_india_nutrition_AND_zoonoses": f"{OA_IND} AND {OA_NUT} AND {OA_ZOO}",
    "O2_india_nutrition_AND_amr":      f"{OA_IND} AND {OA_NUT} AND {OA_AMR}",
    "O3_india_zoonoses_AND_amr":       f"{OA_IND} AND {OA_ZOO} AND {OA_AMR}",
    "O4_india_onehealth_policy":       f"{OA_IND} AND {OA_POL} AND {OA_AMR}",
}

# --------------------------------------------------------------------------- AGRIS / CABI probes
AGRIS_QUERIES = {
    "A1_india_amr_livestock": "antimicrobial resistance livestock India",
    "A2_india_antibiotic_residues": "antibiotic residues milk India",
    "A3_india_foodborne_zoonoses": "foodborne zoonoses India food safety",
}

# --------------------------------------------------------------------------- local screen regex
import re  # noqa: E402


def _rx(terms):
    pat = "|".join(re.escape(t.replace("*", "")).replace(r"\ ", r"[\s\-]") for t in terms)
    return re.compile(r"(?<![a-z])(" + pat + r")", re.I)


RX = {"NUT": _rx(NUT_TIAB + NUT_MESH), "ZOO": _rx(ZOO_TIAB + ZOO_MESH),
      "AMR": _rx(AMR_TIAB + AMR_MESH), "IND": _rx(IND_TIAB)}


def blocks_present(text):
    """Return the set of concept blocks matched in a title+abstract string."""
    return {name for name, rx in RX.items() if rx.search(text or "")}


def meets_concept(text):
    """India AND at least two of the three domain blocks."""
    b = blocks_present(text)
    return "IND" in b and len(b & {"NUT", "ZOO", "AMR"}) >= 2
