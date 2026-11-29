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

## Deviations

**D1 (29 November 2026, before any location was coded or any burden layer obtained). Analysis units: 35, not 34.**
The plan (section 3, Units) says the 36 States and Union Territories are analysed as 34 units by combining Jammu and
Kashmir with Ladakh, and Dadra and Nagar Haveli with Daman and Diu. The second pair has been a single Union Territory
since 26 January 2020 and is already one of the 36, so only one combination is needed: the analysis uses 35 units
(Jammu and Kashmir with Ladakh as one unit). Sources that report Dadra and Nagar Haveli and Daman and Diu separately are
summed. The name-to-unit table is `data/state_units.csv`. The equal-share threshold of the evidence-desert definition
becomes 1/35.
