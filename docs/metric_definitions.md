# Metric Definitions

One source of truth for every metric in the project. The Power BI DAX measures must match these definitions exactly.

## Conversion sources

| Term | Definition |
|---|---|
| **Actual orders** | Unique purchase transactions (`transaction_id`) in GA4 `purchase` events. Used as the source of truth for order count and revenue (stands in for the store's order system). |
| **GA4-attributed conversions** | Purchases credited to a channel using GA4's session source/medium (last non-direct click). |
| **Platform-reported conversions** | Conversions claimed by Google Ads or Meta Ads in their own exports, using each platform's attribution window, including view-through. These overlap and are inflated by design. |
| **Reconciled conversions** | Actual orders allocated to channels by the selected attribution model. These always sum to actual orders. |

## Attribution settings (defaults)

| Platform | Click window | View window |
|---|---|---|
| Google Ads | 30-day click | 1-day view (Display/YouTube only) |
| Meta Ads | 7-day click | 1-day view |
| GA4 / reconciled | 30-day lookback | none |

## Core metrics

| Metric | Formula | Notes |
|---|---|---|
| **Spend** | Σ cost | From ad platform exports. Only paid channels have spend. |
| **Impressions** | Σ impressions | |
| **Clicks** | Σ clicks | |
| **CTR** | Clicks ÷ Impressions | |
| **CPC** | Spend ÷ Clicks | |
| **CVR** | Conversions ÷ Clicks (platform) or Conversions ÷ Sessions (GA4) | Always state which one. |
| **Revenue** | Σ purchase value | Before tax and shipping; refunds ignored in v1. |
| **CPA** | Spend ÷ Conversions | Choose platform-reported or reconciled; the label must say which. |
| **ROAS** | Revenue ÷ Spend | Same rule as CPA. Shown as a multiple, e.g. 3.2×. |
| **AOV** | Revenue ÷ Orders | |

## Reconciliation metrics

| Metric | Formula | Interpretation |
|---|---|---|
| **Over-reporting factor** | Platform-reported conversions ÷ Reconciled conversions (same channel, same period) | 1.0 = honest; 1.6 = the platform claims 60% more than it delivered. |
| **Attribution overlap** | (Σ platform-reported conversions across platforms) − Actual paid-driven orders | Sales claimed by more than one platform. |
| **Blended CPA** | Total paid spend ÷ Total actual orders | The view from the business owner's bank account; can't be gamed. |
| **Blended ROAS (MER)** | Total revenue ÷ Total paid spend | Marketing efficiency ratio. |

## Attribution models

| Model | Credit rule |
|---|---|
| Last click | 100% to the final non-direct touchpoint |
| First click | 100% to the first touchpoint |
| Linear | Split equally across all touchpoints |
| Position-based (U-shaped) | 40% first, 40% last, 20% split across the middle |
| Markov chain (data-driven) | Credit proportional to each channel's **removal effect**: the drop in conversion probability when that channel is removed from the journey graph |

## Budget metrics

| Metric | Definition |
|---|---|
| **Response curve** | Fitted relationship between spend and conversions for each channel: `conversions = a × (1 − e^(−b × spend))` (saturating). Final functional form chosen in Phase 5. |
| **Marginal CPA** | Cost of the *next* conversion at the current spend level, i.e. 1 ÷ slope of the response curve. Budget should move from high marginal CPA to low. |
| **Scenario lift** | Predicted conversions after reallocation − Current conversions |

## Channel grouping

| Channel | Rule (applied to cleaned source / medium / campaign) |
|---|---|
| Paid Search | Google Ads, medium `cpc`/`ppc`, network Search or Shopping |
| Paid Display & Video | Google Ads, network Display or YouTube |
| Paid Social | Meta (facebook / instagram / fb / ig), medium `paid_social`/`cpc`/`paid` |
| Organic Search | medium `organic` |
| Email | medium `email` |
| Referral | medium `referral` |
| Direct | source `(direct)`, medium `(none)` |
| Unassigned | Anything else. Kept visible as a data-quality KPI. |
