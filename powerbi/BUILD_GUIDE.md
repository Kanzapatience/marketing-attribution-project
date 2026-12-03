# Power BI Build Guide: Northpeak Attribution Report

Time needed: **about 2–3 hours** in Power BI Desktop. Every number the report shows already exists in `data/processed/`, so this guide is only assembly.

**Files in this folder**

| File | What it is |
|---|---|
| `power_query.m` | One query per table (loads the Parquet files) |
| `measures.dax` | Every measure, pasted once into DAX query view |
| `northpeak_theme.json` | Colours and fonts (colour-blind-safe palette) |
| `BUILD_GUIDE.md` | This guide |

---

## Step 1: Refresh the data (optional)

If you changed anything upstream, run this first:

```bash
.venv/Scripts/python pipeline/build.py
.venv/Scripts/python pipeline/attribution.py
.venv/Scripts/python pipeline/response_curves.py
```

## Step 2: Load the tables

1. Open Power BI Desktop and start a **Blank report**.
2. **View → Themes → Browse for themes** → pick `northpeak_theme.json`.
3. **Home → Transform data** opens the Power Query editor.
4. **Manage Parameters → New Parameter**
   - Name: `DataFolder`
   - Type: Text
   - Value: the full path to `data\processed\`, including the trailing `\`
5. For each table in `power_query.m`: **New Source → Blank Query → Advanced Editor**, paste the query, and rename it to the exact table name (`dim_date`, `fct_orders`, …). That's 15 tables.
6. **Close & Apply**.

## Step 3: Model view (relationships and settings)

Create these relationships. All are **many-to-one, single direction**, with the dimension on the "one" side.

| Fact column (many) | → | Dimension (one) |
|---|---|---|
| `fct_ad_daily[date]` | → | `dim_date[date]` |
| `fct_ad_daily[campaign_key]` | → | `dim_campaign[campaign_key]` |
| `fct_ad_daily[channel]` | → | `dim_channel[channel]` |
| `fct_ad_daily[ad_group_id]` | → | `dim_ad_group[ad_group_id]` |
| `fct_orders[date]` | → | `dim_date[date]` |
| `fct_orders[attributed_channel]` | → | `dim_channel[channel]` |
| `fct_orders[attributed_campaign_key]` | → | `dim_campaign[campaign_key]` |
| `fct_sessions[date]` | → | `dim_date[date]` |
| `fct_sessions[attributed_channel]` | → | `dim_channel[channel]` |
| `fct_sessions[attributed_campaign_key]` | → | `dim_campaign[campaign_key]` |
| `fct_attribution_credit[date]` | → | `dim_date[date]` |
| `fct_attribution_credit[channel]` | → | `dim_channel[channel]` |
| `fct_attribution_credit[campaign_key]` | → | `dim_campaign[campaign_key]` |
| `fct_attribution_credit[model]` | → | `dim_model[model]` |
| `mart_campaign_daily[date]` | → | `dim_date[date]` |
| `mart_campaign_daily[campaign_key]` | → | `dim_campaign[campaign_key]` |
| `mart_campaign_daily[channel]` | → | `dim_channel[channel]` |
| `mart_channel_assists[channel]` | → | `dim_channel[channel]` |
| `mart_markov_removal[channel]` | → | `dim_channel[channel]` |
| `mart_response_curves[campaign_key]` | → | `dim_campaign[campaign_key]` |
| `mart_response_curve_points[campaign_key]` | → | `dim_campaign[campaign_key]` |
| `mart_budget_scenarios[campaign_key]` | → | `dim_campaign[campaign_key]` |

> ⚠️ **Don't** relate `dim_ad_group` to `dim_campaign`, or two facts to each other. Either creates two filter paths, and Power BI will refuse or produce wrong totals. Power BI may auto-detect some relationships on load: delete any that aren't in this table.

**Settings:**
- `dim_date`: **Mark as date table** using the `date` column.
- Sort-by-column:
  - `dim_channel[channel]` by `sort_order`
  - `dim_model[model_label]` by `sort_order`
  - `dim_date[month_label]` by `year_month`
- Hide all key columns on the fact side (`campaign_key`, `ad_group_id`, `channel` in the facts, `model`), so people slice with the dimensions.

## Step 4: Measure table

**Home → Enter data** → leave one empty column → name the table `_Measures` → Load. You can hide the column after Step 6.

## Step 5: What-if parameters (budget sliders)

Create each with **Modeling → New parameter → Numeric range**, using **exactly** these names (the measures refer to them). Leave "Add slicer to this page" ticked; you'll move the slicers to page 5 later.

| Name | Min | Max | Increment | Default |
|---|---:|---:|---:|---:|
| `Chg Search Shopping` | -100 | 100 | 5 | 0 |
| `Chg Retargeting` | -100 | 100 | 5 | 0 |
| `Chg Prospecting` | -100 | 100 | 5 | 0 |
| `Chg Awareness Promo` | -100 | 100 | 5 | 0 |
| `Gross Margin %` | 20 | 80 | 5 | 50 |

## Step 6: Measures

1. Open **DAX query view** (the fourth icon on the left rail).
2. Paste all of `measures.dax`.
3. Click **Update model with changes** (above `DEFINE`). This adds all ~70 measures to `_Measures`.
4. Click **Run**. The result row must match:

**Check numbers**

| Measure | Expected |
|---|---:|
| Spend | 45,000 |
| Claimed Orders | 3,477 |
| Claimed ROAS | 5.13 |
| Orders | 5,357 |
| Revenue | 339,457 |
| MER | 7.54 |
| Paid Attributed Orders (Markov) | 1,655 |
| Paid ROAS (Markov) | 2.41 |
| Current Profit (50%) | 8,430 |

If any differ, a relationship is missing or points the wrong way.

5. **Format strings** (select a measure, then set it in the Measure tools ribbon):
   - `$ #,0`: Spend, Revenue, Claimed Revenue, Attributed Revenue, every *Profit*, *Spend*, *Revenue* measure, Break-even Revenue
   - `$ #,0.00`: CPC, AOV, Blended CPA, Claimed CPA, Attributed CPA
   - `0.00"x"`: every *ROAS*, MER, Over-reporting x, Assist Ratio, Spend Elasticity
   - `0.0%`: CTR, Conversion Rate, Paid Share of Orders, Markov vs Last-click %, Orders Missing ID %, Unassigned Session %, Removal Effect
   - `#,0`: Orders, Sessions, Claimed Orders, Attributed Orders, Clicks, Impressions

---

## Step 7: Build the pages

Design rules (from the colour-safe palette the theme uses):
- **One measure per axis.** Never use a secondary y-axis; use two charts instead.
- **Single-series charts use blue** (slot 1).
- **Claimed numbers use grey `#a3a29b`** and **real numbers use blue `#2a78d6`**, the same on every page, so "grey = what platforms say, blue = what happened" becomes a habit for the reader.
- **Verdict colours** are always paired with the verdict word: Scale `#0ca30c`, Hold (no fill), Reduce `#ec835a`, Cut `#d03b3b`.
- **Legends:** charts with 2+ series always get a legend, plus data labels on the last point or bar only.
- **Canvas:** 1280 × 720 (16:9). Filters/slicers sit in one row along the top.

### Page 1: Executive Summary

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ NORTHPEAK · Paid media performance · Nov 2020 – Jan 2021      [Season ▾] [Month ▾] │
├────────────┬────────────┬────────────┬────────────┬──────────────┬─────────────────┤
│ Revenue    │ Orders     │ Ad spend   │ MER        │ Paid ROAS    │ Claimed ROAS    │
│ $339.5k    │ 5,357      │ $45.0k     │ 7.54x      │ 2.41x        │ 5.13x  (grey)   │
│            │            │            │            │ data-driven  │ platforms say   │
├────────────┴────────────┴────────────┴───────┬────┴──────────────┴─────────────────┤
│ Revenue per day                    (line)    │ Revenue by channel, data-driven     │
│  ╱╲    ╱╲╱╲                                  │ Organic Search ███████████  $156k   │
│ ╱  ╲__╱    ╲__ BF spike, Dec peak, Jan dip   │ Referral       ████          $41k   │
├──────────────────────────────────────────────┤ Paid Search    ███           $36k   │
│ Ad spend per day                   (line)    │ Paid Shopping  ███           $34k   │
│  ▁▂▅█▅▃▃▃▂▂▁▁▁▂▂                             │ Paid Social    ██            $32k   │
│                                              │ …    (bar, blue, sorted by value)   │
├──────────────────────────────────────────────┴─────────────────────────────────────┤
│ KEY TAKEAWAYS (text box)                                                           │
│ 1. Platforms claim 2.1x more orders than paid media actually drove.                │
│ 2. 3 campaigns ($5.4k) return less than $1 per $1: YouTube, Meta Interests, NY.    │
│ 3. Re-allocating the same $45k adds ≈ +$14k revenue / +$7k profit.                 │
└────────────────────────────────────────────────────────────────────────────────────┘
```

| Visual | Fields |
|---|---|
| 6 × Card (new) | Revenue, Orders, Spend, MER, Paid ROAS (attributed), Claimed ROAS (grey callout) |
| Line chart | X `dim_date[date]`, Y `Revenue` |
| Line chart | X `dim_date[date]`, Y `Spend` (separate chart, *not* a second axis) |
| Bar chart (horizontal) | Y `dim_channel[channel]`, X `Attributed Revenue`, sort descending |
| Slicers | `dim_date[season_period]`, `dim_date[month_label]` |

### Page 2: Reconciliation ("Who's telling the truth?")

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ WHO'S TELLING THE TRUTH?                      [Attribution model: Data-driven ▾]   │
│ "Platforms claim 3,477 orders; the store data credits paid media with 1,655        │
│  (2.1x over-reported)"           ← card showing [Headline Over-reporting]          │
├──────────────────────────────────────┬─────────────────────────────────────────────┤
│ Claimed vs real orders by platform   │ Claimed vs real orders per week   (line)    │
│ Google  ▓▓▓▓▓▓▓▓▓▓▓ 2,221 (grey)     │  ── claimed (grey)                          │
│         ████████    1,193 (blue)     │  ── real (blue)                             │
│ Meta    ▓▓▓▓▓▓      1,256            │  the gap widens at BFCM                     │
│         ███         462              │                                             │
│ (clustered bar, legend: Claimed/Real)│                                             │
├──────────────────────────────────────┴─────────────────────────────────────────────┤
│ By paid channel (table)                                                            │
│ Channel        Spend    Claimed ROAS   Real ROAS   Over-reporting                  │
│ Paid Search    $13.5k   …              …           …x                              │
│ Paid Social    $18.0k   4.81x          1.78x       2.72x                           │
├──────────────────────────────────┬─────────────────────────────────────────────────┤
│ Data quality: Unassigned sessions│ Orders with missing transaction ID              │
│ 42.5%   (card)                   │ 16.9%  (card)                                   │
└──────────────────────────────────┴─────────────────────────────────────────────────┘
```

| Visual | Fields |
|---|---|
| Card | `Headline Over-reporting` |
| Clustered bar | Y `dim_campaign[platform_label]` (filter: `is_unknown_member` = False *off*, so unmapped clicks count), X `Claimed Orders`, `Attributed Orders` |
| Line chart | X `dim_date[week_start]`, Y `Claimed Orders`, `Attributed Orders`, filtered to `dim_channel[is_paid]` = True |
| Table | `dim_channel[channel]` (filter `is_paid` = True), Spend, Claimed ROAS, Attributed ROAS, Over-reporting x |
| Slicer (dropdown, single select) | `dim_model[model_label]`, default **Data-driven (Markov)** |
| 2 × Card | Unassigned Session %, Orders Missing ID % |

### Page 3: Campaign Drilldown

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ WHICH CAMPAIGNS DESERVE BUDGET?        [Platform ▾] [Tactic ▾] [Model ▾]           │
├────────────────────────────────────────────────────────────────────────────────────┤
│ Platform / Campaign              Spend  Claimed ROAS  Real ROAS  Marginal  Verdict │
│ ▸ Google Ads                                                                       │
│     NP_Search_Brand_Exact        $5.4k   8.59x        4.97x      3.22x   [Scale]   │
│     NP_Shopping_HolidayGifts     $2.2k   8.07x        5.16x      3.15x   [Scale]   │
│     NP_Shopping_AllProducts      $6.7k   5.35x        3.25x      1.32x    Hold     │
│     NP_YouTube_BrandAwareness    $2.2k   4.24x        0.11x      0.05x   [Cut]     │
│ ▸ Meta Ads                                                                         │
│     NP_Meta_RT_CartAbandoners    $2.7k  10.63x        3.58x      1.69x    Hold     │
│     NP_Meta_Prospecting_Interests$2.7k   2.52x        0.65x      0.28x   [Cut]     │
│ (matrix; verdict cell background by Verdict Rank)                                  │
├──────────────────────────────────────────────┬─────────────────────────────────────┤
│ Spend vs real ROAS (scatter)                 │ Claimed − real ROAS gap (bar)       │
│ ROAS                                         │ Meta RT Cart     ██████ 7.0         │
│  6 ●Holiday ●Brand                           │ Display RT       █████  6.6         │
│  4      ●Shopping                            │ YouTube          ████   4.1         │
│  2 ─ ─ ─ ─ ─ ─ break-even (2.0) ─ ─ ─        │ …                                   │
│  0 ●YouTube ●Interests                       │                                     │
│      spend →        ● Google  ● Meta         │                                     │
└──────────────────────────────────────────────┴─────────────────────────────────────┘
```

| Visual | Fields |
|---|---|
| Matrix | Rows `dim_campaign[platform_label]` → `dim_campaign[campaign_name]` (filter `is_unknown_member` = False); values Spend, Claimed ROAS, Attributed ROAS, Marginal ROAS, Verdict |
| Conditional formatting | Verdict → Background color → *Rules* on `Verdict Rank`: =1 `#0ca30c`, =3 `#ec835a`, =4 `#d03b3b` (font white on those) |
| Scatter | X Spend, Y Attributed ROAS, Values `dim_campaign[campaign_name]`, Legend `dim_campaign[platform_label]`; Analytics → Y-axis constant line = 2 ("break-even at 50% margin"); data labels **on** (category) |
| Bar chart | Y campaign_name, X a quick measure `Claimed ROAS − Attributed ROAS` |
| Slicers | platform_label, tactic, model_label |

### Page 4: Attribution Comparison

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ DOES THE MODEL CHANGE THE STORY?                                                   │
│ [Last click] [First click] [Linear] [Position-based] [Data-driven]  ← tile slicer  │
├──────────────────────────────────────┬─────────────────────────────────────────────┤
│ "Orders credited to each channel:    │ Orders by channel × model (matrix heatmap)  │
│  Data-driven (Markov)"  (bar)        │            Last  First  Lin   Pos   Markov  │
│ Organic Search █████████████ 2,522   │ Organic    2079  2442   2254  2255  2522    │
│ Referral       ████          659     │ Paid Srch   737   474    596   603   560    │
│ Paid Search    ███           560     │ Display     223   107    181   172   107    │
│ …                                    │ Video         3    24     14    14     4    │
│                                      │ (single-hue blue background scale)          │
├──────────────────────────────────────┼─────────────────────────────────────────────┤
│ Assist ratio: opens vs closes (bar)  │ Markov removal effect (bar)                 │
│ Paid Video    ███████████████  9.3   │ Organic Search █████████████ 46%            │
│ Referral      ██  0.82               │ Paid Search    ████ 15%                     │
│ Paid Display  ██  0.79               │ Referral       ████ 14%                     │
│ ── reference line at 1.0 ──          │ …                                           │
└──────────────────────────────────────┴─────────────────────────────────────────────┘
```

| Visual | Fields |
|---|---|
| Slicer (Tile style, single select) | `dim_model[model_label]` |
| Bar chart | Y `dim_channel[channel]`, X `Attributed Orders`; title → *fx* → `Title Attribution` |
| Matrix | Rows `dim_channel[channel]`, Columns `dim_model[model_label]`, Values `Attributed Orders`; Cell elements → Background color → gradient, light `#cde2fb` → dark `#184f95`. **Format → Edit interactions: set the model slicer to *None* for this matrix** so all 5 columns stay visible |
| Bar chart | Y channel, X `Assist Ratio`; Analytics → constant line at 1 |
| Bar chart | Y channel, X `Removal Effect` |

### Page 5: Budget Simulator

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│ WHERE SHOULD THE MONEY GO?                                                         │
├──────────────────────┬──────────────┬──────────────┬──────────────┬────────────────┤
│ Budget change        │ Spend        │ Revenue      │ Profit       │ ROAS           │
│ Search & Shopping    │ $45.0k       │ $106.9k      │ $8.4k        │ 2.37x          │
│ ──────●────── +0%    │ Δ $0         │ Δ $0         │ Δ $0         │                │
│ Retargeting          ├──────────────┴──────────────┴──────────────┴────────────────┤
│ ──────●────── +0%    │ ⚠ / ✓  [Sim Cap Warning]                                    │
│ Prospecting          ├─────────────────────────────────────────────────────────────┤
│ ──────●────── +0%    │ Campaign            Group        Spend now   Sim spend  Verdict│
│ Awareness & Promo    │ NP_Search_Brand     Search&Shop  $5.4k       $5.4k      Scale │
│ ──────●────── +0%    │ … (table, 14 rows)                                          │
│ Gross margin         │                                                             │
│ ──────●────── 50%    │                                                             │
├──────────────────────┴───────────────────────────┬─────────────────────────────────┤
│ Pre-built scenarios: profit vs current (bar)      │ Response curve [Campaign ▾]     │
│ 2. Cut losers         ███ +$3.3k                  │ revenue                         │
│ 3. Optimised $45k     ███████ +$7.1k              │    ╭──────── predicted (blue)   │
│ 4. Optimised $50k     ████ +$4.0k                 │  ╭╯     ╱ break-even (grey)     │
│ 5. Optimised $40k     █████████ +$9.8k            │ ╭╯   ╱                          │
│ 6. Profit-maximising  (bounding case, note)       │ ╯ ╱        spend →              │
└───────────────────────────────────────────────────┴─────────────────────────────────┘
```

| Visual | Fields |
|---|---|
| 5 × Slicer (slider) | The what-if parameter columns created in Step 5 |
| 4 × Card | `Sim Spend`, `Sim Revenue`, `Sim Profit`, `Sim ROAS`, each with a reference label showing the matching *Change* measure |
| Card | `Sim Cap Warning` |
| Table | `dim_campaign[campaign_name]`, `mart_response_curves[budget_group]`, Current Spend, Sim Spend, Verdict |
| Bar chart | Y `mart_budget_scenarios[scenario]`, X `Scenario Profit vs Current` (filter out "1. Current") |
| Line chart | X `mart_response_curve_points[spend]` (set the axis type to **Continuous**), Y `Curve Revenue` (blue) and `Break-even Revenue` (grey); slicer `dim_campaign[campaign_name]` single select, default *NP_Shopping_AllProducts* |

**Try it (demo script for interviews):** set *Awareness & Promo* to −100%, *Prospecting* to −40% and *Search & Shopping* to +30%. Spend falls, profit rises, and the cap warning stays green. Then push *Retargeting* to +100% and watch the warning appear.

---

## Step 8: Finish

- **Page navigation:** add a row of buttons (Insert → Buttons → Navigator → Page navigator) at the top of every page.
- **Tooltips:** on each campaign visual, add a tooltip with `Over-reporting x`, `Spend Elasticity` and `Marginal ROAS`.
- **Accessibility:** give every visual an alt text (Format → General → Alt text) and keep data labels on the key bars, so nothing relies on colour alone.
- Save as `powerbi/Northpeak_Attribution.pbix`.
- Export one PNG per page into `powerbi/screenshots/` (File → Export → PDF, then screenshot, or use Windows Snipping Tool). They go in the README in Phase 8.
