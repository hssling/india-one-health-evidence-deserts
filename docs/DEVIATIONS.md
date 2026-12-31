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

**N5 (30 November 2026). OpenAlex keys.** After N2 was written, the author supplied OpenAlex API keys (local file, never
committed or printed). The update search's final OpenAlex retrieval used numbered pages with the first key; the
location coding (src/03_locate.py) and the capacity covariate (src/burden/b3_capacity.py, which pages institutions with
cursors) used the keys. Keys are sent only to api.openalex.org.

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

**D7 (30 November 2026, found by the independent methods audit AFTER the first outputs were produced; logged before the
corrected analysis was run). Campus placement.** OpenAlex places multi-campus bodies at their headquarters: Central
Agricultural University (Imphal) for its Mizoram, Meghalaya and Tripura colleges; the Indian Council of Medical Research
(Delhi) for institutes in Kolkata and Bhubaneswar; the Indian Veterinary Research Institute (Uttar Pradesh) for its
Kolkata and Bengaluru stations. Where a single-institution authorship's own affiliation text names exactly one State,
Union Territory or mapped city that differs from the institution's OpenAlex region, that place is used (225 authorships
in 77 records). Effect: Manipur is no longer a hub and Mizoram becomes one; the desert list is unchanged; the share of
records studying only States outside their affiliation States falls from 13.1% to 9.6%. Both versions are reported. The
pre-2014 Andhra Pradesh rule is also applied to fallback affiliation text (one record moves to Telangana).

**D8 (same timing). 'Doubly neglected' read as a subset of deserts.** The plan defines doubly neglected as RRI below
0.5 for both L1 and L2, listed with the desert definition. Applied literally, without the desert's burden floor, it
labels near-zero-burden units with no L2 record. The primary reading is an evidence desert whose L2 RRI is also below
0.5; the literal version is reported alongside.

**D9 (same timing). 'Records naming more than two States'.** The plan's sensitivity analysis excluding records naming
more than two States was first implemented on affiliation States (L1). 'Naming' refers to the title and abstract, so the
specified analysis now excludes records with more than two study-site States (L2); the L1 version is kept as an
additional analysis. Other audit corrections with no effect on any classification: the desert threshold uses the number
of units in each re-unitised sensitivity analysis (34 excluding Delhi, 28 with the Northeast pooled); per-era shares and
bootstrap intervals are added; elasticity influence checks are added; a burden floor for hubs (composite share at least
0.5%) is reported as a post hoc check, because seven of the ten hubs are very small units.

**D10 (30 November 2026, after a review of the draft report; post hoc).** Two sensitivity analyses were added, each
using one burden domain alone as the burden measure: human (population) only, and food (milk, egg and meat production)
only, to show how far each desert depends on the domains (the plan specified animal burden only). Both are labelled
post hoc in every output.

**D11 (31 December 2026, logged before the second reading was compared with any code; post hoc).** The plan has one
person validate the locations. A second reading of the same 60 records was added, from a workbook that shows neither the
codes nor the first checker's answers. An AI tool (OpenAI Codex) filled the workbook; the second author (SD) reviewed it
and gave it as her final version. It is descriptive: agreement
is reported with the author's reading and with the final codes. It does not replace the author's validation, and no code
is changed on its evidence alone; a disagreement is settled by a person against the article.

**D12 (31 December 2026, after the second reading in D11 was compared with the codes; post hoc, and after a trial
version showed its likely effect: Delhi's share falls and Telangana moves to the desert threshold). L1 from the printed
address first.** The second reading showed that L1 often held a State no author's address names. OpenAlex matches an
address such as "ICAR-Indian Veterinary Research Institute, Kolkata" both to the institute and to its parent body, and
places the parent at its Delhi headquarters; D7 corrected authorships with one matched institution only. L1 is now read
address by address, for every record: (a) the State or Union Territory printed in the address; (b) failing that, a
listed city; (c) failing both, the OpenAlex location of the institutions matched to that address, leaving out any that
is the parent of another institution matched to the same address. Within one address the last State named is used (roads
and institutions can carry the name of another State), unless a department, institute, college, hospital or similar
stands between two State names, which marks two addresses. State names are matched in any case; e-mail addresses are
removed first; an address in another country is not placed ("Punjab, Pakistan"). The city list gains the towns found in
addresses that the earlier rule could not place. The rule was fixed from the address strings, without tabulating any
State's share, and replaces D7 and the text step of D2; it was not changed after the analysis was run. Results before
D12 are kept in outputs/before_D12/. Accuracy on the 60 validation records is optimistic for this rule, because the same
records prompted it.

**D11, addition (31 December 2026, after D12 was run; the analysis was not changed).** The two readings of L1 differed for
15 of the 60 records. D11 said a person would settle each difference against the article. Instead they were settled by a
further AI-assisted check of the articles (OpenAI Codex, two AI readings), which the first author accepted. Fourteen were
settled; in one of these (record 54) the two AI readings differed, and an author listed with a city but no institution was
not counted, following the plan's definition of L1. One (record 38) could not be verified and is counted as wrong under
both rules. The answers and their basis are in search/location_validation_settled.csv.

**D13 (31 December 2026; reporting only).** Section 7 of the plan said the paper would acknowledge the co-author of the
parent review. By the first author's decision the paper carries no such acknowledgement; it cites the parent review's
dataset and states that it reuses the record set. A second author (Sowjanya D) joined the study after the plan was
deposited.
