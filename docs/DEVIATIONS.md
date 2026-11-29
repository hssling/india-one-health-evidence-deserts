# Deviations from the analysis plan

Each departure from `docs/ANALYSIS_PLAN.md` (v1.0, frozen 29 November 2026) is recorded here, dated and justified,
before the analysis it affects is run.

## Administrative notes (no change to methods)

**N1 (29 November 2026, before the update search was run).** `docs/SEARCH_STRATEGY.md` names `search/jhsr_search_blocks.py`
as the copy of the parent review's queries. To reuse the parent review's fetch, gate and source-type code unchanged, all
of its public scripts were copied verbatim into `search/jhsr_code/` from https://github.com/hssling/nutrition-amr-evidence-map-code
(`code/`), and the earlier single-file copy was removed. `search/jhsr_code/search_blocks.py` is byte-identical to the
removed file. The only change at run time is that the contact address sent to the APIs is blanked
(`src/01_update_search.py`); the public scripts carry a placeholder address and no personal address is sent.

**N2 (29 November 2026, during the update search, before any new record was screened).** OpenAlex now requires an API key
for cursor paging (HTTP 401 "API key required for cursor paging"), which the parent review's `openalex()` function
uses. Without a key, numbered pages reach the first 10,000 results, more than any of the four queries returns. The
update therefore retrieves OpenAlex with numbered pages (`openalex_paged()` in `src/01_update_search.py`): same
query, same date filter and the same record fields as the parent function. No key was registered, because that
requires sending a personal e-mail address to OpenAlex.

**N3 (30 November 2026, before burden was set against research).** The 20th Livestock Census All India Report PDF is
image-only. Its State counts of cattle, buffaloes, sheep, goats, pigs and poultry are taken from the same department's
reprint in Basic Animal Husbandry Statistics 2023, Table 47 (text layer; every column matches the printed All India
total). Same figures, same source agency; no change to the measure. Data note: BAHS 2023 prints Delhi's egg production
as 0.00 for every year and its 2022-23 meat production as 0.00; these are used as printed, so Delhi's food share rests
on milk. Later BAHS editions (2024-2026) supplied by the author are image-only and are not used (the plan fixes 2023).

**N4 (30 November 2026, found while reconciling counts before the results were interpreted).** The plan and the
feasibility note give 869 Indian base-set records with an AMR link. That count was produced by software that read the
arm code "NA" (nutrition-AMR) as a missing value, dropping the 20 records coded "NA" only. With the code read as text,
889 of the 911 Indian base-set records have an AMR link (arm ZA or NA); the definition in the plan is unchanged. All
text inputs are now read with missing-value conversion switched off, and the primary analysis set is 889 + 97 = 986
records. The plan's rule for pre-2014 records naming Andhra Pradesh (assignment by named district or city) is
implemented with publication year up to 2014 (month is not available); no such record names Andhra Pradesh as a study
site, so the rule has no effect.

## Deviations

**D1 (29 November 2026, before any location was coded or any burden layer obtained). Analysis units: 35, not 34.**
The plan (section 3, Units) says the 36 States and Union Territories are analysed as 34 units by combining Jammu and
Kashmir with Ladakh, and Dadra and Nagar Haveli with Daman and Diu. The second pair has been a single Union Territory
since 26 January 2020 and is already one of the 36, so only one combination is needed: the analysis uses 35 units
(Jammu and Kashmir with Ladakh as one unit). Sources that report Dadra and Nagar Haveli and Daman and Diu separately are
summed. The name-to-unit table is `data/state_units.csv`. The equal-share threshold of the evidence-desert definition
becomes 1/35.

**D2 (30 November 2026, after the location validation and before any research share was computed or set against any
burden measure). L1 fallback for records without an Indian institution in OpenAlex.** In the author's validation of 60
records, L1 was correct for 51 (85%). Of the 9 errors, 8 were records left unlocated because OpenAlex held no matched
institution or no record, although the article named Indian affiliations. Such records come disproportionately from
smaller Indian journals, so leaving them out could bias research shares towards the established hubs. For records
without an Indian institution in OpenAlex, L1 is now completed in this order: (a) records not in OpenAlex are looked up
by title (normalised title similarity at least 0.90, publication year within one year); (b) the raw affiliation strings
in OpenAlex authorships and, for records with a PMID, the PubMed affiliation fields are read; an affiliation counts as
Indian only if it contains "India", "IND" or an Indian State or Union Territory name; within it, State and UT names
(`data/state_units.csv`) are matched first and, failing those, a fixed table of 235 cities and towns
(`data/city_units.csv`; names shared by several States left out). Fractional weights are unchanged. Records whose
affiliations are all non-Indian stay foreign-only. Accuracy is reported for the rule as planned (51/60) and, as a
diagnostic, for the completed rule on the same 60 records, labelled as optimistic because the sample informed the change.

**D3 (30 November 2026, same timing). L2: "New Delhi" in an enzyme name.** The validation found Delhi coded as a study
site because an abstract named the New Delhi metallo-beta-lactamase. Before name matching, "New Delhi metallo" (any
case, with or without hyphen) is masked. No other change to the L2 rule: the author judged one "South Andaman" abstract
as naming no State or UT, while the parent rule matches "Andaman"; the rule is kept as specified and the reported
L2 accuracy uses the author's stricter judgement.

**D4 (30 November 2026, before any burden layer was set against research). Secondary human measure: antibiotics for
diarrhoea only.** The plan's secondary measure counts children under five with diarrhoea or symptoms of acute
respiratory infection who were given antibiotics. In the NFHS-5 children's file the antibiotic items for fever or cough
(H37I pill or syrup, H37J injection) are labelled "na": they were not asked. The measure is therefore children under
five with diarrhoea in the past two weeks who were given an antibiotic pill, syrup or injection (H15 or H15B). The other
secondary measure (diarrhoea in the past two weeks) is unchanged.

**D5 (same timing). Under-five population for the NFHS-5 counts.** The plan multiplies each weighted NFHS-5 prevalence by
the projected under-five population. The age tables of the projections report (Table 18) do not extract reliably as
text, so the under-five population of each unit is taken as its projected 1 July 2021 population (Table 11, the
primary H layer) multiplied by the weighted share of de facto household members aged under five in the NFHS-5
household file (2019-21). Only State shares enter the analysis, so this affects the secondary measures only through
differences in age structure between States, which the NFHS-5 share measures directly.

**D6 (30 November 2026, before capacity was set against research). Research capacity counted in chunks.** The plan counts
works with at least one author at an institution in the State, once per State. OpenAlex accepts at most 100 institution
IDs in one filter, so each State's institutions (sorted by output, largest together) are queried in chunks of up to 100;
a work linking institutions in two chunks of the same State is counted twice. The per-institution sum of all-years works
(an upper bound) is kept for comparison. Capacity enters the analysis on the log scale as a covariate only.

