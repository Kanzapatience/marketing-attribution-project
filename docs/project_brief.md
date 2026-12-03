# Project Brief: Marketing Performance & Attribution Dashboard

## 1. The client (fictional)

**Northpeak Supply Co.** is a small online retailer of branded apparel, drinkware and accessories.

| | |
|---|---|
| Business model | Direct-to-consumer e-commerce, single storefront |
| Paid channels | Google Ads (Search, Shopping, Display, YouTube), Meta Ads (Facebook, Instagram) |
| Other channels | Organic search, email, direct, referral |
| Paid media budget | ~$15k/month ($45k over the 92-day window; Nov $18.6k, Dec $16.3k, Jan $10.2k) |
| Analysis window | Nov 2020 to Jan 2021, including Black Friday, Cyber Monday and the holidays (matches the GA4 sample; confirm in Phase 1) |
| Team | Founder + 1 marketing generalist; no in-house analyst |
| Gross margin (assumed) | 50%, so ad spend breaks even at ROAS 2.0 |

> **Data note:** Northpeak is made up. Website behaviour and purchases come from Google's public **GA4 obfuscated e-commerce sample** (BigQuery). The Google Ads and Meta Ads exports are **synthetic**, produced by the generator in `generator/`. Every assumption behind them is documented there.

## 2. The problem

Each platform takes credit for the same sales:

| Source | Conversions claimed |
|---|---|
| Google Ads | ~120 |
| Meta Ads | ~150 |
| GA4 (all channels) | ~170 |
| Actual orders | ~170 |

Google and Meta together claim more paid sales than the business actually made from **every** channel combined. The founder can't tell what's working, so budget decisions come down to gut feel and whichever platform rep called last.

## 3. Business questions (each one maps to a dashboard page)

| # | Question | Dashboard page |
|---|---|---|
| Q1 | What is our **true** CPA and ROAS, overall and by channel? | Executive Summary |
| Q2 | By how much do the platforms **over-report** results? | Channel Performance (Reconciliation) |
| Q3 | Which **campaigns** should get more budget, and which should be cut? | Campaign Drilldown |
| Q4 | Do channels that look weak on last click actually **assist** conversions? | Attribution Comparison |
| Q5 | If we move **$X** from channel A to B, what do we expect to happen? | Budget Simulator |

## 4. Scope

**In scope**
- Paid media performance for Google Ads and Meta Ads, reconciled against GA4 and actual orders
- Channel grouping across all traffic sources (paid and unpaid)
- Rule-based multi-touch attribution plus Markov-chain (data-driven) attribution
- Diminishing-returns response curves and a budget reallocation simulator
- An interactive Power BI report and a short client-style recommendations memo

**Out of scope (possible later extensions)**
- Full Bayesian marketing mix model (MMM)
- Live API connections to ad platforms
- Customer lifetime value / cohort retention
- A Looker Studio version of the dashboard

## 5. Tech stack

| Layer | Tool |
|---|---|
| Extraction | BigQuery (SQL), exported to Parquet |
| Synthetic data | Python (pandas, NumPy) with a fixed random seed and a config file |
| Transformation | DuckDB + SQL (dbt optional later) |
| Analysis | Jupyter notebooks (attribution, response curves) |
| Dashboard | **Power BI Desktop** (reads Parquet/CSV marts from `data/processed/`) |
| Documentation | Markdown in `docs/`, memo in `reports/` |

## 6. Deliverables

1. Reproducible data pipeline: extraction SQL, generator, transformation SQL
2. Analytical marts: daily performance, conversions, attribution results, response curves
3. Power BI report (`.pbix`) with 5 pages, plus screenshots
4. Client recommendations memo (1–2 pages)
5. Portfolio case study and README, plus a 3–5 minute walkthrough video

## 7. What "done" looks like

- [ ] Someone can clone the repo and rebuild every dataset by following the README
- [ ] Reconciled conversions tie back to the actual order total (within a documented tolerance)
- [ ] Each of Q1–Q5 is answered on a dashboard page with a clear takeaway
- [ ] The memo contains at least 3 recommendations, each with an estimated $ impact
- [ ] Every synthetic-data assumption is written down
