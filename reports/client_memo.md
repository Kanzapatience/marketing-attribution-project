# Memo: Where your ad money is working, and where it isn't

**To:** Founder, Northpeak Supply Co.
**From:** Marketing analytics
**Re:** Paid media review, Nov 2020 – Jan 2021 ($45,000 spend)

---

## The short version

1. **Google and Meta are taking credit for about twice as many sales as they drove.** Together they claim 3,477 orders. Your store data shows paid ads drove about 1,655. Budget decisions based on their dashboards will overspend.
2. **Three campaigns lost money outright.** YouTube, Meta "Interests" and the New Year Clearance cost $5,400 and brought in about $2,200 of sales.
3. **You don't need the extra $5k.** Moving the money you already spend would have earned **about $14,000 more revenue** over the quarter. A slightly *smaller* budget of $40k, spent well, would have made **about $9,800 more profit** than what you did.

---

## What we found

**Each platform grades its own homework.** Both count a sale if a buyer *ever* saw or clicked an ad, so a sale gets counted twice when someone touched both. We matched every one of your 5,357 real orders to the visits that led to it, then shared out the credit fairly across those visits.

| | You spent | Platform says each $1 returned | Store data says each $1 returned |
|---|---:|---:|---:|
| Google Ads | $27,000 | $5.34 | **$2.83** |
| Meta Ads | $18,000 | $4.81 | **$1.78** |
| **Total** | **$45,000** | **$5.13** | **$2.41** |

With roughly 50% gross margin, **each ad dollar has to bring back $2 in sales just to break even.** Google clears that bar. Meta, as a whole, does not.

**Some campaigns look good in the platforms but aren't.**

| Campaign | Platform says | Store data says | Why |
|---|---:|---:|---|
| YouTube Brand Awareness | $4.24 | **$0.11** | YouTube counts anyone who *watched* an ad and later bought. Only 3 orders came from someone clicking through. |
| Meta Prospecting: Interests | $2.52 | **$0.65** | Cheapest clicks in the account, but they rarely buy |
| Meta Retargeting: Cart Abandoners | $10.63 | **$3.58** | Good, but most of these people were about to buy anyway |

**Your winners:** Google Shopping ($3.25 back per $1), Holiday Gifts Shopping ($5.16), Brand search ($4.97), and retargeting people who already visited ($2.65–$3.58).

**What extra money buys.** Every campaign gets less efficient as you spend more. We measured how quickly each one levels off. Brand search, for example, is limited by how many people search your name, and retargeting by how many recent visitors you have. This is why "just add $5k" is a poor deal: the extra $5k would bring in about $3,800 of sales, which loses money at your margin.

---

## What to do next quarter

### 1. Turn off three campaigns (saves $5,400, costs about $2,200 of sales)
YouTube Brand Awareness, Meta Prospecting: Interests, and any clearance promo built like the New Year one. **Net gain: about +$4,300 profit.**

### 2. Move money from prospecting and non-brand search into what works

**Recommended budget for next Nov–Jan:**

| Campaign | Last year | Next year | Change |
|---|---:|---:|---:|
| Google Shopping: All Products | $6,750 | $10,900 | ▲ $4,150 |
| Google Shopping: Holiday Gifts *(mid-Nov to Dec 20)* | $2,250 | $4,500 | ▲ $2,250 |
| Google Search: Brand | $5,400 | $6,200 | ▲ $800 *(near search-volume ceiling)* |
| Meta Retargeting: Cart Abandoners | $2,700 | $4,050 | ▲ $1,350 |
| Google Display: Remarketing | $2,250 | $3,400 | ▲ $1,150 |
| Meta Retargeting: Site Visitors | $1,800 | $2,700 | ▲ $900 |
| Meta BFCM Sale | $1,350 | $2,000 | ▲ $650 |
| Meta Prospecting: Broad | $5,400 | $3,000 | ▼ $2,400 *(includes the test in step 4)* |
| Meta Prospecting: Lookalike | $3,600 | $1,400 | ▼ $2,200 |
| Google Search: Non-Brand Apparel | $5,400 | $1,000 | ▼ $4,400 |
| Google Search: Non-Brand Drinkware | $2,700 | $850 | ▼ $1,850 |
| YouTube / Meta Interests / New Year Clearance | $5,400 | $0 | ▼ $5,400 |
| **Total** | **$45,000** | **$40,000** | **▼ $5,000** |

**Expected result vs last year:** about **+$9,700 revenue on $5,000 less spend**. Profit after ad costs roughly **doubles, from about $8,400 to about $18,300.** If you'd rather keep spending $45k, put the extra $5k into Shopping and retargeting. That earns about +$14,300 revenue and +$7,100 profit vs last year.

### 3. Judge the platforms by your numbers, not theirs
Use the dashboard's "real" ROAS, with **$2.00 back per $1 as the line between profit and loss.** Check it monthly. Expect the platforms to keep reporting about 2× what the store sees. That gap is normal; what matters is whether it suddenly changes.

### 4. Run one proper test before cutting prospecting further
Meta prospecting returns $1.11–$1.30 per $1 on its own. But it does introduce new customers who come back and buy later, and they may buy again next year. Our January budget test was too small to measure this (it held only 2 orders before the change). **Run a 4–6 week regional test:** raise Meta prospecting by 50% in half your US regions and leave the rest unchanged. Then compare sales between the two groups. A similar test, pausing brand search in some regions, would show how many brand-search buyers would have found you anyway.

### 5. Fix four tracking leaks (about a day of developer time)
- **Your own website shows up as a "referrer"** on 37,000 visits. This wipes out where those visitors really came from. *Fix: add your domains to GA4's referral exclusion list.*
- **17% of orders have no order ID.** *Fix: make sure checkout always sends the transaction ID.*
- **Some Meta ads send the literal text `{{campaign.name}}`** instead of the campaign name. *Fix: correct the link template.*
- **About 2,500 ad clicks arrived with no tracking tags at all.** *Fix: turn on Meta's automatic URL parameters.*

---

## How sure are we?

- **Solid:** platforms over-reporting, the three losing campaigns, and Shopping/retargeting beating prospecting. These hold under all five credit-sharing methods we tested.
- **Directional:** the exact dollar forecasts. They come from one quarter of data, and assume a 50% margin. Tell us your real margin and we'll update every number in a minute.
- **Not yet known:** how many sales would have happened with no ads at all. Only the test in step 4 can answer that.

*The interactive dashboard behind this memo lets you move budget sliders and see the forecast update.*
