# Search strategy: update of the parent review's searches

Frozen 29 November 2026 with the analysis plan. No update record had been retrieved for screening when this was frozen;
the feasibility check used hit counts only.

## Source of the queries

The queries are the parent review's, unchanged: `search/jhsr_search_blocks.py` is a verbatim copy of `code/search_blocks.py`
in https://github.com/hssling/nutrition-amr-evidence-map-code (the parent review searched on 30 August 2026, years
2010-2026). Used here: PubMed P1-P4, Europe PMC E1-E4 and OpenAlex O1-O4 (Indian records). Not used: P5 (non-Indian
mechanism records, outside this study's scope) and AGRIS (returned HTTP 403 to the parent review).

## Update rule

All twelve queries are run on a single day, with the parent review's own year limits (2010-2026). A retrieved record is
**new** if it does not match any record in the parent review's deduplicated pool (Data File S1, sheet S1a_unique_records,
8,286 records), matching on DOI, then PMID, then normalised title (lower case, letters and digits only) plus publication
year. Matching on the pool, rather than on a date window, catches records that were indexed late as well as records
published after 30 August 2026.

## Screening of new records

1. The parent review's three automated gates (G1 concept, G2 specificity, G3 named off-topic classes), unchanged.
2. A first screen by a large language model (Claude, Anthropic) against the parent review's eligibility criteria
   (E1 setting, E2 concept, E3 scope, E4 source type, E5 duplicate), with a reason for every decision.
3. Author verification in a workbook: every proposed inclusion and a seeded random 20% of proposed exclusions. The
   author's decision is final; the workbook is never filled on the author's behalf. Agreement and Cohen's kappa are
   reported; the one-sided 95% upper bound on missed eligible records among unchecked exclusions is reported.
4. Included records are charted with the parent review's charting code, unchanged.

## Feasibility counts (hit counts only, 29 November 2026; records indexed 30 August to 30 November 2026)

| Query | PubMed (Entrez date) | Europe PMC (creation date) |
|---|---|---|
| 1 nutrition AND zoonoses | 12 | 13 |
| 2 nutrition AND AMR | 11 | 7 |
| 3 zoonoses AND AMR | 28 | 24 |
| 4 One Health policy | 42 | 35 |

These windowed counts were used only to judge workload; the update itself uses the pool-matching rule above.
