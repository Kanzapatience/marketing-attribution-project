# Case Study: Marketing Performance & Attribution

**Who's telling the truth: Google, Meta, or the till?**

| | |
|---|---|
| **Client** | Northpeak Supply Co. *(fictional)*, a small online store spending $15k/month on Google and Meta ads |
| **Question** | What is our real cost per sale, which campaigns deserve budget, and where should the next $5k go? |
| **Data** | 360,129 real GA4 sessions and 5,357 real orders (Google's public GA4 sample), plus Google and Meta ad exports I generated to match them |
| **Stack** | BigQuery · Python (pandas, NumPy, SciPy) · DuckDB + SQL · Power BI (DAX, Power Query) |
| **Deliverables** | Tested data pipeline · 5-model attribution · budget simulator · 5-page Power BI report · client memo |

---

## The result in one table

| | Platforms claim | Reality (store data) |
|---|---:|---:|
| Orders from paid ads | 3,477 | **1,655** |
| Return on ad spend (ROAS) | 5.13× | **2.41×** |
| Meta ROAS | 4.81× | **1.78×** (below the 2.0× break-even) |
| YouTube ROAS | 4.24× | **0.11×** |

**Recommendation:** turn off three campaigns, move budget from prospecting into Shopping and retargeting, and cut the total from $45k to $40k. The forecast is **+$9.7k revenue and about 2× profit after ad costs.** Adding the requested $5k would have *lowered* profit. → [Client memo](client_memo.md)

---

## Approach

```
BigQuery (GA4 sample) ──► sessions + orders (CSV)
                                   │
Python generator ──► Google Ads & Meta exports + UTM tags (seeded, documented)
                                   │
DuckDB + SQL:  staging → intermediate → marts   (17 data tests on every build)
                                   │
Python: 5 attribution models  ──►  response curves + budget optimiser
                                   │
Parquet ──► Power BI (star schema, ~70 DAX measures, what-if simulator)
```

### 1. The data problem, and being honest about it
Real client ad accounts aren't public. So I used real GA4 behaviour from Google's obfuscated e-commerce sample and generated the ad-platform side. The catch: the store barely advertised. Only 2.1% of sessions were paid, and none came from Meta.

The fix was to give paid-ad tags **only to sessions whose real source was unknowable**: Google's privacy placeholders (`<Other>`, `(data deleted)`) and self-referrals. Every visit, journey and purchase stayed real; only the "which ad" label was invented. Each campaign's results therefore come from real buying behaviour, not made-up conversion counts. I wrote down every assumption, and kept an **answer key** of which campaign truly drove each session so the pipeline could be checked against a known truth.

### 2. Cleaning what real marketing data looks like
The generator deliberately produced realistic mess:
- campaigns renamed partway through the quarter
- `fb` / `FB` / `ig` / `Paid Social` variants
- `utm_campaign` set to a numeric ID or to the broken `{{campaign.name}}` placeholder
- a Google export with title rows and numbers stored as text
- 16% of orders with no order ID and 661 duplicate purchase events

The SQL layer standardises all of it, maps campaigns by name history, ID or a maintained lookup table, and applies GA4's own "last non-direct click" rule to recover the source for 23,000 self-referral sessions. **Checked against the answer key, the cleaned data names the right campaign for 96.9% of tagged paid sessions.** The rest carry no usable campaign name.

### 3. Attribution: five models, one honest comparison
Every order's journey (the user's visits in the previous 30 days) is credited under five models: last click, first click, linear, position-based, and a **Markov chain built from 272,787 journeys**. That last model credits a channel by how many conversions would be lost if it were removed. Every order sums to exactly 1.0 credit under every model, and a test checks this on each run.

**Findings**
- Retargeting looks brilliant on last click and much less so with fairer credit: Meta cart-abandoners drop from **7.8× to 3.6×**, Google remarketing from **6.2× to 2.8×**. It mostly reaches people who were already going to buy.
- Meta "Interests" is a loser on last click (0.3×) but decent on first click (1.35×). It does bring in new visitors who later buy elsewhere, but it still doesn't earn back its spend.

### 4. From "what happened" to "what should we do"
For each campaign I fitted **spend → orders response curves**: Poisson regression controlling for store-wide demand, so Black Friday doesn't look like a budget effect. The curves give **marginal ROAS**, the return on the *next* dollar, which is what budgeting actually needs. A constrained optimiser then reallocates spend, with real-world ceilings: brand search is capped by search volume, retargeting by audience size.

---

## Decisions I'd defend in an interview

| Decision | Why |
|---|---|
| Shrink curve estimates toward a prior (β ~ N(0.5, 0.2)) | 92 days of single-digit daily orders can't pin down elasticity alone. A stated prior can be inspected; a hidden assumption can't. |
| Report the failed holdout test instead of hiding it | The January +50% budget test held only **2** baseline orders, so its implied elasticity (2.15) was nonsense. I called it **underpowered**, kept it in the report, and recommended a properly sized 4–6 week regional test. |
| Profit-based verdicts, not ROAS rankings | A 3× ROAS campaign can still be losing money at the margin. Verdicts use a stated 50% gross margin (break-even ROAS 2.0). |
| Flag the "profit-maximising" scenario as a bounding case | Mathematically it cuts spend to $19.8k, but it ignores customer lifetime value and leans on uncertain curves. Presenting it as the answer would be misleading. |
| Caps on the optimiser | The first run doubled brand search. No amount of money makes more people search your brand name. |
| Fixed seed, data tests, answer key | Anyone can rebuild every number with three commands and get identical results. |

## Limitations
- The ad data is synthetic. The *method* transfers to a real account; the *numbers* belong to this simulation.
- Attribution shares out credit; it doesn't prove cause. Brand search and retargeting likely include sales that would have happened anyway, and only a holdout test can measure that.
- Organic search touches over half of all orders, which pulls credit away from paid ads under the data-driven model. That's a real feature of this store's data.

## What I'd do with a real client next
1. Run the regional holdout test for Meta prospecting and brand search.
2. Add customer lifetime value, so prospecting is judged on repeat purchases, not just the first order.
3. Automate the pipeline with a weekly ad-platform API pull and scheduled Power BI refresh, plus alerts when the over-reporting gap shifts.

---

**Repository:** [README](../README.md) · [Generator assumptions](../generator/README.md) · [Attribution findings](../docs/attribution_findings.md) · [Budget findings](../docs/budget_findings.md) · [Data dictionary](../docs/data_dictionary.md) · [Power BI build guide](../powerbi/BUILD_GUIDE.md)
