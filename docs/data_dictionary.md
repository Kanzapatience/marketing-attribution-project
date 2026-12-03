# Data Dictionary

The tables Power BI loads from `data/processed/*.parquet`. To rebuild them, run `.venv/Scripts/python pipeline/build.py`.

## Model (star schema)

```
                 dim_date ──────────────┐
                    │                   │
dim_channel ── fct_sessions        fct_ad_daily ── dim_ad_group
                    │                   │
               fct_orders          dim_campaign
                    │                   │
                    └── mart_campaign_daily ──┘
```

Relationships (all single-direction, many-to-one):

| From (many) | To (one) |
|---|---|
| `fct_ad_daily.date`, `fct_sessions.date`, `fct_orders.date`, `mart_campaign_daily.date` | `dim_date.date` |
| `fct_ad_daily.campaign_key`, `mart_campaign_daily.campaign_key`, `fct_sessions.attributed_campaign_key`, `fct_orders.attributed_campaign_key` | `dim_campaign.campaign_key` |
| `fct_ad_daily.ad_group_id` | `dim_ad_group.ad_group_id` |
| `fct_sessions.attributed_channel`, `fct_orders.attributed_channel`, `mart_campaign_daily.channel` | `dim_channel.channel` |

## Dimensions

### `dim_date`: one row per day (92)
| Column | Description |
|---|---|
| date | Calendar date, Nov 1 2020 to Jan 31 2021 |
| year, month_num, month_label, year_month | Month attributes (`Nov 2020`, `2020-11`) |
| week_start | Monday of the week |
| weekday_num, weekday_name, is_weekend | 1 = Monday |
| season_period | `Pre-BFCM`, `BFCM`, `Holiday gifting`, `Post cut-off`, `January` |

### `dim_channel`: one row per channel (13)
| Column | Description |
|---|---|
| channel | Channel name, see grouping rules in [metric_definitions.md](metric_definitions.md) |
| channel_group | Paid / Organic / Owned / Partner / Direct / Unknown |
| ad_platform | Google Ads / Meta Ads for paid channels |
| is_paid | TRUE for paid channels |
| sort_order | Use as "Sort by column" in Power BI |

### `dim_campaign`: one row per campaign, plus 3 "unknown" members
| Column | Description |
|---|---|
| campaign_key | Join key. Real campaign ID, or **-1** non-paid traffic, **-2** Meta click with unmappable utm_campaign, **-3** Google click without campaign |
| campaign_id | Platform campaign ID (NULL for unknown members) |
| platform, platform_label | `google` / `meta` |
| campaign_name | Latest name |
| name_history, name_versions | All names seen (campaigns renamed mid-flight) |
| channel | Paid channel the campaign belongs to |
| tactic | Brand Search, Non-Brand Search, Shopping, Retargeting, Awareness, Prospecting, Promo / Seasonal |
| first_spend_date, last_spend_date | Active period |
| is_unknown_member | TRUE for keys -1/-2/-3 |

### `dim_ad_group`: one row per Google ad group / Meta ad set
`ad_group_id`, `ad_group_name` (latest), `campaign_key`.

## Facts

### `fct_ad_daily`: date × ad group: **what the platforms report**
| Column | Description |
|---|---|
| channel | Paid channel of the campaign, so `dim_channel` filters spend directly |
| spend, impressions, clicks, reach | Delivery (reach: Meta only) |
| platform_conversions | Conversions **claimed** by the platform (Google: data-driven, fractional, incl. YouTube engaged-view; Meta: 7-day click + 1-day view) |
| platform_conv_value | Revenue claimed |
| view_through_conversions | Google Display view-throughs (not included in platform_conversions) |

### `fct_sessions`: one row per GA4 session (360k)
| Column | Description |
|---|---|
| session_id, user_pseudo_id, session_start_ts, session_number, is_new_user | Identity and sequence |
| source, medium, campaign | Cleaned values (UTM overrides applied, placeholders → NULL, fb/ig normalised) |
| session_channel, session_campaign_key | Channel from this session's own source |
| attributed_channel, attributed_campaign_key | **Last non-direct click**: Direct/Unassigned sessions inherit the previous real channel within 30 days |
| attribution_rule | `own source` / `carried over` / `none available` |
| unassigned_reason | Why a session had no usable source: `no traffic source`, `self-referral`, `obfuscated by GA4 sample` |
| has_utm_override | TRUE if the session was relabelled as paid by the generator |
| pageviews, is_engaged, viewed_item, added_to_cart, began_checkout | Funnel flags (0/1) |
| orders, revenue | Orders placed in this session |

### `fct_orders`: one row per order (5,357): **the source of truth**
| Column | Description |
|---|---|
| order_id | Transaction ID, or a `NOID-…` surrogate when GA4 lost it |
| is_missing_transaction_id, purchase_events, is_zero_value | Data-quality flags |
| revenue_usd, items | Order value |
| attributed_channel, attributed_campaign_key, attribution_rule | GA4 last-non-direct-click credit, from the purchase session |
| purchase_session_number | Which visit the purchase happened on (journey length) |

### `mart_campaign_daily`: date × campaign × channel: **reconciliation table**
Platform claims next to GA4 reality, so one visual can compare them:

| Column | Description |
|---|---|
| spend, impressions, clicks | From ad platforms |
| platform_conversions, platform_conv_value, view_through_conversions | What platforms claim |
| sessions, new_user_sessions, add_to_cart_sessions | GA4 sessions credited to the campaign (last non-direct) |
| ga4_orders, ga4_revenue | Orders/revenue credited by GA4 last non-direct click |

Non-paid traffic sits on `campaign_key = -1` with zero spend, so totals across the table equal whole-site totals.

## Attribution tables (Phase 4, `pipeline/attribution.py`)

### `fct_attribution_credit`: order × touchpoint × model
Each order's credit sums to exactly **1.0 per model**. Put `model_label` in a slicer to switch models on any visual.

| Column | Description |
|---|---|
| order_id, date | Order and order date (relate `date` to `dim_date`) |
| model, model_label | `last_click`, `first_click`, `linear`, `position_based`, `markov` |
| touch_session_id, touch_date, touch_position, journey_touches | The touchpoint and where it sits in the journey (0 = first) |
| channel, campaign_key | The touch's own channel/campaign (relate to `dim_channel`, `dim_campaign`) |
| credit | Share of the order credited to this touch |
| revenue_credit | credit × order revenue |

Journey rules: sessions since the user's previous order, a 30-day lookback, and Direct/Unassigned touches ignored when any other touch exists.

### `dim_model`: one row per attribution model
`model`, `model_label`, `sort_order`, `is_default` (Markov). Drives the model slicer.

### `mart_attribution_summary`: model × campaign
`credited_orders`, `credited_revenue` per model, next to `spend`, `platform_conversions` and `platform_conv_value` (spend and claims repeat on every model row, so always filter to one model).

### `mart_channel_assists`: one row per channel
`orders_touched`, `last_touch_orders`, `first_touch_orders`, `assisted_orders` (appeared before the last touch), `assist_ratio` = assisted ÷ last-touch.

### `mart_markov_removal`: one row per channel
`removal_effect` (share of conversions lost if the channel were removed from all journeys), `markov_share` (normalised).

## Budget tables (Phase 5, `pipeline/response_curves.py`)

### `mart_response_curves`: one row per campaign
| Column | Description |
|---|---|
| spend, orders, revenue | 92-day totals (orders/revenue = data-driven credit, by touch date) |
| roas, cpa, aov | Average efficiency |
| beta, beta_se | Spend elasticity and its standard error. orders(m × spend) = orders × m^beta |
| gamma | Sensitivity to store-wide demand (seasonality control) |
| marginal_roas, marginal_cpa | Return on / cost of the *next* dollar (= beta × ROAS, CPA ÷ beta) |
| contribution_profit | revenue × 50% gross margin − spend |
| profit_max_spend | Spend where marginal ROAS = break-even (2.0), within cap |
| verdict | Scale / Hold / Reduce / Cut (see budget_findings.md) |
| budget_group | Search & Shopping / Retargeting / Prospecting / Awareness & Promo (one simulator slider each) |
| max_multiplier | Real-world ceiling used by the optimiser (brand 1.15×, retargeting & promos 1.5×, others 2×) |

**Power BI simulator:** use a what-if parameter `Budget change %` per campaign or channel, then
`Predicted revenue = revenue × (1 + change)^beta`.

### `mart_response_curve_points`: campaign × spend multiplier (0–250%, 5% steps)
`spend`, `predicted_orders`, `predicted_revenue`, `marginal_roas`, `is_current`. Use for line charts of each curve.

### `mart_budget_scenarios`: scenario × campaign
Scenarios: `1. Current`, `2. Cut losers`, `3. Optimised $45k`, `4. Optimised $50k`, `5. Optimised $40k`, `6. Profit-maximising`.
Columns: `spend`, `spend_change`, `predicted_orders`, `predicted_revenue`, `predicted_contribution_profit`.
