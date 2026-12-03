# Raw data profile (GA4 obfuscated sample)

## Sessions (`ga4_sessions.csv`)

- Rows: **360,129**; unique session_id: 360,129; users: 270,154
- Date range: 2020-11-01 to 2021-01-31 (92 days)
- Sessions with a transaction: 4,827
- Funnel rates: viewed_item 21.4%, add_to_cart 4.2%, begin_checkout 3.1%, engaged 88.9%

### Null / placeholder share by traffic field

| field               |   distinct | NULL   | <Other>   | (data deleted)   |
|:--------------------|-----------:|:-------|:----------|:-----------------|
| source              |        236 | 26.5%  | 14.1%     | 1.8%             |
| medium              |          9 | 26.3%  | 7.0%      | 1.8%             |
| campaign            |         13 | 26.3%  | 9.2%      | 1.8%             |
| first_user_source   |          5 | 0.0%   | 27.0%     | 6.2%             |
| first_user_medium   |          6 | 0.0%   | 14.5%     | 6.3%             |
| first_user_campaign |          5 | 0.0%   | 18.9%     | 6.2%             |

### Top 20 source / medium (session-level)

| sm                                         |   sessions |   transactions | share   |
|:-------------------------------------------|-----------:|---------------:|:--------|
| google / organic                           |      95244 |           1705 | 26.4%   |
| NULL / NULL                                |      94553 |              1 | 26.3%   |
| shop.googlemerchandisestore.com / referral |      52397 |           1478 | 14.5%   |
| (direct) / (none)                          |      37786 |            334 | 10.5%   |
| <Other> / <Other>                          |      25327 |            134 | 7.0%    |
| <Other> / referral                         |      20381 |           1040 | 5.7%    |
| google / cpc                               |       7672 |             48 | 2.1%    |
| (data deleted) / (data deleted)            |       6343 |            214 | 1.8%    |
| <Other> / organic                          |       4845 |             38 | 1.3%    |
| googlemerchandisestore.com / referral      |       4095 |             98 | 1.1%    |
| analytics.google.com / referral            |       3412 |              1 | 0.9%    |
| Partners / affiliate                       |       1329 |              2 | 0.4%    |
| shop.googlemerchandisestore.com / organic  |       1086 |             26 | 0.3%    |
| creatoracademy.youtube.com / referral      |        886 |              2 | 0.2%    |
| NULL / organic                             |        756 |              0 | 0.2%    |
| baidu / organic                            |        696 |              0 | 0.2%    |
| sites.google.com / referral                |        417 |             28 | 0.1%    |
| support.google.com / referral              |        360 |              4 | 0.1%    |
| perksatwork.com / referral                 |        226 |             11 | 0.1%    |
| coursera.org / referral                    |        207 |              0 | 0.1%    |

### Top 15 campaigns

| campaign         |   sessions |
|:-----------------|-----------:|
| (organic)        |     103039 |
| NULL             |      94570 |
| (referral)       |      83783 |
| (direct)         |      37786 |
| <Other>          |      33124 |
| (data deleted)   |       6314 |
| Data Share Promo |       1320 |
| NewYear_V1       |         67 |
| NewYear_V2       |         39 |
| Holiday_V2       |         38 |
| BlackFriday_V2   |         24 |
| Holiday_V1       |         17 |
| BlackFriday_V1   |          8 |

### Device split

| device_category   | share   |
|:------------------|:--------|
| desktop           | 58.0%   |
| mobile            | 39.8%   |
| tablet            | 2.2%    |

### Daily sessions: peak and low days

| session_date   |   sessions |   transactions |
|:---------------|-----------:|---------------:|
| 2020-12-08     |       7562 |            117 |
| 2020-12-09     |       6282 |            148 |
| 2021-01-06     |       5995 |             30 |
| 2020-12-10     |       5993 |            144 |
| 2020-12-15     |       5741 |            139 |
| 2020-11-08     |       2163 |             31 |
| 2020-11-15     |       2213 |             23 |
| 2020-11-07     |       2271 |             28 |

## Purchases (`ga4_purchases.csv`)

- Purchase events: **5,692**
- Blank / (not set) transaction_id: 906 (15.9%), revenue $31,817
- Distinct valid transaction_id: 4,451; events in duplicated IDs: 661
- Revenue: raw events $362,165; valid-ID events $330,348; deduped by ID $307,640
- Zero / null revenue events: 450
- Missing ga_session_id: 0
- AOV (deduped): $69.12; median $48.00; max $1,530

### Purchases by month

| month   |   events |   revenue |
|:--------|---------:|----------:|
| 2020-11 |     2054 |    144260 |
| 2020-12 |     2434 |    160555 |
| 2021-01 |     1204 |     57350 |

- Purchase events whose session exists in sessions table: 100.0%
- Sessions per user: mean 1.33; users with 2+ sessions 17.5%
- Sessions per **purchasing** user: mean 3.57; 2+ sessions 75.6%