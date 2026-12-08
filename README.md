# Canada Fires Data Warehouse

Data warehouse and OLAP dashboard on the Canadian Large Fire Database (fires over 200 ha, 1959-1999).

**Stack:** Python, pandas, SQLite (star schema), Streamlit, Plotly, pytest, GitHub Actions.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Rebuild the warehouse
```bash
python etl/run_pipeline.py       # ETL -> enrichment -> summary tables -> generated docs
```
Optional second data source (climate by province and year):
```bash
python etl/add_climate_data.py climate.csv   # columns: province, year, mean_temp_c, total_precip_mm
python etl/generate_docs.py
```
The Insights page shows the climate analysis automatically once `Dim_Climate` exists.

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```
Checks row counts and total area against the source, key integrity, value ranges, the ecozone
mapping, summary tables, documentation completeness, every OLAP query, and that every app page runs.
GitHub Actions runs the same tests on each push and Pull Request.

## Repository layout
| Path | Content | Owner |
|---|---|---|
| `app.py` | Streamlit entry point (navigation) | Dashboard lead |
| `views/` | One file per page: home, dashboard, olap_queries, insights, data_quality, documentation | Dashboard lead |
| `lib/` | Database helpers, SQL file parser, data dictionary | Dashboard lead |
| `etl/` | `etl_fires.py`, `enrich_dimensions.py`, `build_summary_tables.py`, `generate_docs.py`, `add_climate_data.py`, `run_pipeline.py` | Data Engineer |
| `sql/01_schema.sql` | Star schema (Fact_Fire + 4 dimensions) | Data Modeler |
| `sql/02_summary_tables.sql` | Pre-aggregated tables (replace materialized views) | OLAP Analyst |
| `sql/olap/olap_queries.sql` | OLAP and KPI queries, shown automatically in the app | OLAP Analyst |
| `data/raw/` | Original dataset | |
| `data/fires_dw.db` | Built warehouse (SQLite) | |
| `docs/` | ETL log, generated data dictionary and ER diagram | |
| `tests/` | pytest suite | everyone |

## Team workflow
- `main` is always deployable. Nobody pushes to it directly: open a Pull Request.
- Branch names: `etl/<topic>`, `sql/<topic>`, `olap/<topic>`, `app/<topic>`, `docs/<topic>`.
- Commit messages: short, present tense, e.g. `Add decade filter to sidebar`.
- At least one teammate reviews each Pull Request, and the tests must pass.
- If the schema changes, run `python etl/run_pipeline.py`, commit the rebuilt `data/fires_dw.db` and tell the team in the PR description.
- Do not edit `docs/data_dictionary.md` by hand: edit `lib/dictionary.py` and regenerate.

## Deploy
Streamlit Community Cloud: connect the GitHub repo, main file `app.py`.
