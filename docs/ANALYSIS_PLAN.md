# Analysis plan: where India's One Health antimicrobial resistance research is done, and where the burden lies

Version 1.0, frozen 29 November 2026. Author: Siddalingaiah H S (sole author).

Written after a feasibility check that used coverage counts only (`docs/FEASIBILITY.md`). No research count has been
set against any burden measure, no affiliation-based state has been tabulated, and no update-search record has been
screened. The one geographic table already seen by the author is the published count of States named in titles or
abstracts in the parent review (JHSR Supplementary S6d); it is stated here so that readers can judge it.
Every departure from this plan will be dated and justified in `docs/DEVIATIONS.md` before the affected analysis is run.

## 1. Background and aims

India's One Health antimicrobial resistance (AMR) research is unevenly spread, but no study has set where that
research is done, and where its samples come from, against where the human, animal and food burden lies. The parent
scoping review (Siddalingaiah and Masali, under review at the Journal of Health Science Research, JHSR_59_2026) mapped
934 records on links between nutrition, zoonoses and AMR, but could place only 43% of Indian records in a State,
using names in titles and abstracts. This study reuses that author-verified record set, brings it up to date, and adds
three things the parent review did not have: institutional affiliation as a second, more complete location; State
burden layers for people, animals and animal-source food; and pre-specified measures of mismatch.

Aims:
1. Locate each record by the State(s) where the research was done (affiliation) and where the samples or participants
   came from (study site).
2. Measure how research is distributed across States relative to human, animal and food burden.
3. Identify evidence deserts (States with a large share of burden and a small share of research) and evidence hubs.
4. Describe research flows: research about one State done by institutions in another.

## 2. Records

**Base set.** The 911 Indian records included in the parent review at revision 1 (27 November 2026), as frozen in
the parent review's public repository (https://github.com/hssling/nutrition-amr-evidence-map-code, `data/Data_File_S1.xlsx`, sheet S1f_evidence_map). The 23 non-Indian mechanism records are excluded.

**Update.** The parent review's PubMed, Europe PMC and OpenAlex queries for Indian records (P1-P4, E1-E4, O1-O4;
not the non-Indian mechanism query P5) are re-run on one day, unchanged except for dates (`docs/SEARCH_STRATEGY.md`).
A record is new if it was not in the parent review's deduplicated pool of 30 August 2026 (sheet S1a_unique_records,
8,286 records), matching on DOI, then PMID, then normalised title plus year. New records pass the parent review's automated gates unchanged; candidates then receive a
first screen by a large language model against the parent review's eligibility criteria. The author checks every
proposed inclusion and a seeded random 20% of proposed exclusions, and makes every full-text decision. Agreement and
Cohen's kappa are reported. Included new records are charted with the parent review's charting code, unchanged.

**Primary analysis set.** Records with an AMR link (arm ZA or NA in the parent review's coding): 869 of the base set
plus included update records. Secondary set: all Indian records, including nutrition-zoonoses records without AMR.

## 3. Locations

**L1, research-performing State (primary).** For each record, every author affiliation with an Indian institution in
OpenAlex is placed in a State from the institution's OpenAlex geographic record. A record counts fractionally: weight
1 is divided equally among the distinct States of its Indian institutions. Records with no Indian institution are
counted as unlocated (and, separately, as foreign-only if they have only non-Indian institutions).

**L2, study-site State.** States and Union Territories named in the title or abstract, with the parent review's exact
name-matching rule (old names mapped to current ones), counted fractionally in the same way. "India" alone, or more
than five States, counts as national or multi-State and is kept out of State shares but reported.

**Units.** The 36 States and Union Territories are analysed as 34 units, harmonised to the units for which every
burden source reports: Jammu and Kashmir with Ladakh as one unit, and Dadra and Nagar Haveli with Daman and Diu as
one unit. OpenAlex region names and older names (for example Orissa, Pondicherry, National Capital Territory of
Delhi) are mapped to current names with a fixed table released with the code. Telangana and Andhra
Pradesh are separate throughout; records from before June 2014 that name Andhra Pradesh are assigned by the named
district or city where one is given, and otherwise to Andhra Pradesh.

**Validation.** The author checks L1 and L2 for a seeded random sample of 60 records against the article's affiliations
and methods section; accuracy is reported for each, with 95% confidence intervals.

## 4. Burden layers

All are published State aggregates, or State estimates computed from survey microdata that are never redistributed.

| Domain | Primary measure | Source |
|---|---|---|
| Human (H) | Population, 2021 projection | Report of the Technical Group on Population Projections, 2011-2036 (MoHFW, 2020) |
| Animal (A) | Livestock units: cattle 0.5, buffalo 0.5, sheep 0.1, goats 0.1, pigs 0.2, poultry 0.01 (FAO coefficients for South Asia) | 20th Livestock Census, 2019 (DAHD) |
| Food (F) | Mean of the State's shares of national milk, meat and egg production | Basic Animal Husbandry Statistics 2023 (DAHD) |

The **composite burden share** of a State is the mean of its H, A and F shares. Secondary human measures, from the
NFHS-5 (2019-21) children's file with survey weights: children under five with diarrhoea in the past two weeks, and
children under five with diarrhoea or symptoms of acute respiratory infection who were given antibiotics, each
expressed as a State count (weighted prevalence multiplied by the projected under-five population). The pitfalls
recorded in earlier studies are applied: check every indicator's denominator, and drop the double-counted Jammu and
Kashmir composite unit.

**Research capacity (covariate, not burden).** Total research output of each State's institutions in OpenAlex,
2010-2026, all fields: works with at least one author affiliated with an institution in the State, counted once per
State. If OpenAlex cannot return year-restricted counts for every institution, each institution's all-years works
count is summed instead, and this is reported.

## 5. Measures and analysis

1. **Shares.** Each State's share of research (L1, and separately L2) and of each burden layer.
2. **Relative research intensity (RRI)** = research share / burden share, for the composite and for each domain.
   Compartment matching: records charted as human against H, animal against A, and food against F.
3. **Evidence desert** (primary definition): a State whose composite burden share is at least its equal share (1/N)
   and whose RRI for L1 is below 0.5. **Doubly neglected**: RRI below 0.5 for both L1 and L2. **Evidence hub**:
   RRI above 2. Each classification is reported with the probability that it holds across 2,000 bootstrap resamples
   of records.
4. **Concentration.** Gini coefficient of research shares; concentration curve and concentration index of research
   with States ranked by composite burden; share of research in the five States with most research against their
   share of burden. 95% confidence intervals by bootstrap over records.
5. **Association.** Spearman correlation between State research and composite burden. Quasi-Poisson regression of
   State research count (fractional) on log composite burden, then adding log research capacity; the burden
   coefficient (elasticity) with and without capacity shows how far research follows burden once capacity is
   accounted for.
6. **Flows.** Among records with both L1 and L2, the share whose study-site States lie outside every affiliated State;
   for each State, the share of research about it done only by institutions elsewhere; flow matrix of affiliation
   State by study-site State.
7. **Time.** Measures 1 and 4 for 2010-2017 against 2018-2026 (the parent review's eras).

**Sensitivity analyses** (specified now): whole instead of fractional counting; first Indian-affiliated author's State
only; NFHS-5 antibiotic exposure, and diarrhoea, in place of population for H; animal burden only; excluding Delhi
(seat of national institutes); excluding records naming more than two States; base set only (no update records);
the secondary record set; Northeastern States pooled as one unit.

**Exploratory** (labelled as such): specialisation (location quotient) = a State's share of One Health AMR research
divided by its share of all OpenAlex research output.

## 6. Outputs and data release

Record-level locations (record identifiers, L1 and L2 States, weights; no abstracts), the burden and capacity layers,
NFHS-5 State aggregates, and all result tables are released with the paper. Figures: State maps of research share and
RRI, concentration curves, and a flow matrix. Reporting follows the parent review's PRISMA-ScR record flow for the
update and a STROBE-style description of the ecological analysis.

## 7. Journal

A short report, chosen after the JHSR decision, with a preference for journals without publication fees. The paper
will cite the parent review, state that it reuses its record set, and acknowledge Preethi Ashok Masali, co-author of
the parent review, for her part in building that record set.
