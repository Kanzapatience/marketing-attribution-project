# Synthetic Ad-Platform Data Generator

Creates Google Ads and Meta Ads exports for the fictional client *Northpeak Supply Co.* that line up, session by session, with the **real** GA4 obfuscated e-commerce sample.

```bash
.venv/Scripts/python generator/generate_ad_data.py      # ~40 s, fully reproducible (seed 20201101)
```

All settings live in [`config.py`](config.py). Each run writes a summary to [`data/generated/validation_report.md`](../data/generated/validation_report.md).

## Why synthetic data, and what is real

The GA4 sample comes from a store that hardly advertised: only 2.1% of sessions are `google / cpc`, and there is **no Meta traffic at all**. Building a paid-media dashboard on top of it needed some ad activity added.

| Real (unchanged GA4 data) | Synthetic (this generator) |
|---|---|
| Every session, user journey, funnel step and purchase | Ad spend, impressions, clicks, CPCs |
| Order values and timing | Campaign / ad group structure and names |
| Device, country, seasonality of demand | UTM tags on the sessions relabelled as paid |
| | Conversions the platforms *claim* |

**Relabelling rule:** only sessions whose real source is unknowable are eligible:
- `<Other>` source with `<Other>` or `referral` medium (obfuscated by Google)
- `(data deleted)` (privacy-deleted)
- self-referrals from the store's own domains (`shop.googlemerchandisestore.com / referral`, a classic tracking bug that overwrites the true source)

Real `google / cpc` sessions are always given to Google Search campaigns first. Sessions with known sources (organic, direct, genuine referrals) are never touched. The raw files stay unchanged: the tags are written to a separate overrides file that the pipeline layers on top.

## How it works

1. **Budgets.** Each campaign gets a fixed share of $45,000 (≈$15k/month), spread over the days using a seasonality curve (Black Friday ×2.2, holiday gifting ×1.35, January ×0.7), weekday effects, flight dates and ±8% daily noise.
2. **Diminishing returns.** On days with above-normal spend, CPC rises (`cpc ∝ budget^0.30`) and the extra traffic converts worse (`conv_bias ∝ budget^-0.35`). Phase 5 tries to recover these curves.
3. **Clicks to sessions.** Clicks ≈ budget ÷ CPC. Only 70–92% of clicks become tracked sessions (bounces before the tag fires, ad blockers), and Meta's rate is lower because of accidental mobile taps.
4. **Matching sessions to campaigns.** For each day and ad group, real sessions are drawn from the eligible pool, weighted by who that campaign type attracts:
   - Meta prospecting: new, mobile visitors
   - retargeting / remarketing: returning visitors, especially past cart-adders
   - Shopping: product viewers
   - Brand search: returning, desktop

   A campaign's `conv_bias` controls how strongly it attracts sessions that went on to buy. So campaign performance comes from **real** purchase behaviour, not invented conversion counts.
5. **What the platforms claim**, built to over-report the way real platforms do:
   - **Google:** credit split across every Google click in the previous 30 days (data-driven style, so conversions have decimals). YouTube also claims engaged-view conversions (2.5% of all orders). Display view-throughs appear only in the separate `View-through conv.` column.
   - **Meta:** the last Meta click in 7 days gets full credit, plus 1-day view-through on 10% of orders Meta didn't click-claim. Conversion value has ±3% pixel noise.
   - Both platforms claim the same order whenever a buyer touched both, which causes cross-platform double counting.

## Campaign design: the stories hidden in the data

| Campaign | Intended story |
|---|---|
| Search Brand, Shopping, Meta Cart-Abandoner retargeting | Strong true ROAS. But how much is incremental? (brand searchers may buy anyway) |
| **YouTube Brand Awareness** | Looks fine in Google Ads (≈4× ROAS from engaged-view conversions) but drives almost no real orders |
| **Meta Prospecting – Interests** | Cheapest clicks in the account, ≈2.5× claimed ROAS, near-zero true orders: a loser hiding inside a decent channel |
| Meta Prospecting Broad / LAL | Weak on last click, heavily over-reported. Do they *assist*? (tested in Phase 4) |
| Non-brand Search | Middling. Is there room to scale? (tested in Phase 5) |
| Meta Prospecting Broad, Jan 11–31 | Deliberate **+50% budget test** to measure diminishing returns |
| BFCM 2020 Sale, Holiday Gifts Shopping, New Year Clearance | Flighted seasonal campaigns |

## Realistic messiness (to be cleaned in Phase 3)

- Google export starts with 2 title rows and ends with a `Total: Account` row; numbers are formatted as text (`"1,234"`).
- Meta leaves `Purchases` empty instead of 0, and campaign names have trailing spaces.
- **Campaign renames mid-flight** (e.g. `NP_Meta_Prospecting_Broad` → `NP | META | Prospecting - Broad (Advantage+) ` on Dec 1). Campaign IDs stay stable.
- Meta UTM sources `facebook / fb / Facebook / instagram / ig`, mediums `paid_social / cpc / paid / Paid Social`.
- `utm_campaign` is sometimes the numeric campaign ID or the unresolved macro `{{campaign.name}}`, and sometimes in random casing.
- About 4% of Google and 8% of Meta clicks arrive **untagged**, and 4% of Meta clicks show up as `m.facebook.com / referral`.

## Outputs (`data/generated/`)

| File | Grain | Used by pipeline? |
|---|---|---|
| `google_ads_ad_group_report.csv` | day × ad group | ✅ |
| `meta_ads_ad_set_report.csv` | day × ad set | ✅ |
| `ga4_session_utm_overrides.csv` | session (relabelled & tagged only) | ✅ |
| `_answer_key_session_campaign.csv` | session → true campaign | ❌ validation only |
| `validation_report.md` | summary | ❌ documentation |

The **answer key** shows which campaign truly produced each relabelled session, including untagged ones. The pipeline never reads it. It exists only so the attribution in Phase 4 can be checked against a known answer.
