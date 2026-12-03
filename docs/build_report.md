# Build report

## Data tests

| Test | Result |
|---|---|
| stg_ga4_sessions: session_id unique | ✅ pass |
| stg_ga4_orders: order_id unique | ✅ pass |
| overrides: every override matched a session | ✅ pass |
| ads: total spend = $45,000 (+/- $1) | ✅ pass |
| ads: no negative or null metrics | ✅ pass |
| ads: clicks <= impressions | ✅ pass |
| ads: date x ad group unique | ✅ pass |
| ads: every campaign in dim_campaign | ✅ pass |
| lookup: utm_key maps to one campaign | ✅ pass |
| channels: every channel in dim_channel | ✅ pass |
| sessions: every campaign key in dim_campaign | ✅ pass |
| orders: every order has a session | ✅ pass |
| orders: revenue ties out to staging | ✅ pass |
| mart: spend ties out to ad facts | ✅ pass |
| mart: orders tie out to fct_orders | ✅ pass |
| mart: sessions tie out to fct_sessions | ✅ pass |
| dates: all facts inside dim_date | ✅ pass |

## Table sizes

| Table | Rows |
|---|---|
| `dim_date` | 92 |
| `dim_channel` | 13 |
| `dim_campaign` | 17 |
| `dim_ad_group` | 26 |
| `fct_ad_daily` | 2,045 |
| `fct_sessions` | 360,129 |
| `fct_orders` | 5,357 |
| `mart_campaign_daily` | 2,852 |

## Channel mix (GA4 last non-direct click)

| Channel | Sessions | Orders | Revenue |
|---|---:|---:|---:|
| Unassigned | 129,554 | 257 | $16,330 |
| Organic Search | 117,136 | 2,106 | $126,760 |
| Direct | 33,459 | 172 | $11,136 |
| Referral | 23,860 | 600 | $35,469 |
| Paid Search | 19,082 | 742 | $47,202 |
| Paid Social | 16,185 | 551 | $42,525 |
| Paid Shopping | 12,149 | 636 | $41,637 |
| Paid Display | 4,278 | 226 | $14,275 |
| Affiliates | 1,604 | 2 | $167 |
| Paid Video | 1,546 | 3 | $139 |
| Organic Social | 1,044 | 38 | $2,112 |
| Email | 232 | 24 | $1,705 |

## Unassigned sessions (before carry-over)

| Reason | Sessions | Recovered by carry-over |
|---|---:|---:|
| no traffic source | 94,553 | 6,445 |
| self-referral | 36,782 | 13,294 |
| obfuscated by GA4 sample | 21,661 | 3,703 |
| unrecognised source/medium | 1 | 1 |

## UTM cleaning vs answer key (validation only)

- Tagged paid sessions: 44,073
- Campaign correctly recovered: **96.9%**
- Left unmapped (e.g. `{{campaign.name}}` macro): 3.1%
- Untagged paid clicks (invisible to GA4 as paid): 2,466