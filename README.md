# Marketing Performance & Attribution Dashboard

> Google Ads says 120 sales. Meta says 150. The store made 170 in total. **What's actually working, and where should the next $5k go?**

A portfolio project that reconciles ad-platform data with GA4 to find the true CPA and ROAS for each channel, compares attribution models, and recommends a budget reallocation. The results are presented in a Power BI report.

**Status:** 🚧 Phase 7 complete: see the [client memo](reports/client_memo.md) and [case study](reports/case_study.md). Power BI report assembly in progress.

## Project structure

```
├── docs/                 Project brief, metric definitions, data dictionary, profiles
├── data/
│   ├── raw/              GA4 sample extracts (CSV from BigQuery), not committed
│   ├── generated/        Synthetic Google Ads & Meta Ads exports + UTM overrides
│   └── processed/        Parquet marts read by Power BI (rebuilt by the pipeline)
├── generator/            Python generator for ad-platform data
├── sql/
│   ├── extract/          BigQuery extraction queries
│   ├── staging/          Parse & clean raw files
│   ├── intermediate/     Campaign lookup, channel grouping, last-non-direct attribution
│   ├── marts/            Star schema (dims, facts, reconciliation mart)
│   ├── seeds/            Hand-maintained mapping tables (UTM slug -> campaign)
│   └── tests/            Data tests run on every build
├── pipeline/             build.py (SQL → DuckDB → tests → Parquet), attribution.py (5 models), response_curves.py (budget)
├── notebooks/            Profiling, attribution and response-curve analysis
├── powerbi/              Build guide, theme, Power Query, DAX measures, .pbix, screenshots
└── reports/              Client recommendations memo and case study
```

## Roadmap

| Phase | Description | Status |
|---|---|---|
| 0 | Scope & framing | ✅ |
| 1 | Extract GA4 sample data | ✅ |
| 2 | Synthetic ad-platform data generator | ✅ |
| 3 | Clean & model (DuckDB) | ✅ |
| 4 | Reconciliation & attribution | ✅ |
| 5 | Budget response curves & simulator | ✅ |
| 6 | Power BI dashboard | 🟡 build kit ready, see [powerbi/BUILD_GUIDE.md](powerbi/BUILD_GUIDE.md) |
| 7 | Insights memo & case study | ✅ [memo](reports/client_memo.md) · [case study](reports/case_study.md) |
| 8 | Package & promote | ⬜ |

## How to rebuild

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
# 1. Run sql/extract/*.sql in BigQuery, save results to data/raw/ga4_sessions.csv and ga4_purchases.csv
.venv/Scripts/python generator/generate_ad_data.py   # 2. synthetic ad data (seeded, reproducible)
.venv/Scripts/python pipeline/build.py               # 3. warehouse + tests + Parquet marts
.venv/Scripts/python pipeline/attribution.py         # 4. multi-touch attribution + findings
.venv/Scripts/python pipeline/response_curves.py     # 5. response curves + budget scenarios
```

## Data sources

- **GA4 obfuscated e-commerce sample** (Google Merchandise Store), from BigQuery public datasets, used for real sessions, traffic sources and purchases.
- **Synthetic Google Ads & Meta Ads exports**: generated in Python with realistic seasonality, diminishing returns, platform over-reporting and messy naming. See `generator/README.md`.

The client, *Northpeak Supply Co.*, is made up. See [docs/project_brief.md](docs/project_brief.md).
