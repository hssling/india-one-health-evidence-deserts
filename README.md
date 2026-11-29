# Where India's One Health antimicrobial resistance research is done, and where the burden lies

Analysis plan, search strategy and (later) code and outputs for a study by Siddalingaiah H S.

**Status:** analysis plan v1.0 (`docs/ANALYSIS_PLAN.md`) and search strategy (`docs/SEARCH_STRATEGY.md`) frozen on
29 November 2026, after a feasibility check that used coverage counts only (`docs/FEASIBILITY.md`). No research count
had been set against any burden measure. Released as v0.1.0 with a Zenodo DOI before any analysis. Departures from the
plan will be logged in `docs/DEVIATIONS.md` before the affected analysis is run.

**Archived:** analysis plan v0.1.0, doi:[10.5281/zenodo.24657913](https://doi.org/10.5281/zenodo.24657913) (concept DOI: [10.5281/zenodo.24657912](https://doi.org/10.5281/zenodo.24657912)).

## Design in brief

The study reuses the author-verified record set of the parent scoping review (Siddalingaiah and Masali, under review,
JHSR_59_2026; data at https://github.com/hssling/nutrition-amr-evidence-map-code), brings it up to date with the same
searches, locates each record by affiliation State and study-site State, and sets research against State human,
animal and food burden to identify evidence deserts, hubs and research flows.

## Data

Bibliographic records (identifiers and coded fields; abstracts are not redistributed), OpenAlex institution records,
public State aggregates (population projections, 20th Livestock Census, Basic Animal Husbandry Statistics 2023), and
State estimates computed from NFHS-5 microdata. Unit-level survey files are never redistributed; obtain them from the
DHS Program.

## Layout

| Folder | Content |
|---|---|
| `docs/` | Analysis plan, search strategy, feasibility check, deviations log |
| `search/` | The parent review's query definitions (verbatim copy) and, later, update-search logs |
| `src/` | Analysis code |
| `outputs/` | Aggregate results tables |
| `tests/` | Checks of the data build and of the results |

## Licence

Code: MIT (`LICENSE`). Data and outputs: CC BY 4.0 (`LICENSE-DATA`).

## Citation

See `CITATION.cff`.
