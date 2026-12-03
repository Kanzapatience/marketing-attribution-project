# Generator validation report

Seed: `20201101`

## Spend by month

| m       |   google |   meta |
|:--------|---------:|-------:|
| 2020-11 |    10990 |   7564 |
| 2020-12 |    10320 |   5934 |
| 2021-01 |     5691 |   4502 |

- Total spend: **$45,000**
- Clicks: 55,885; sessions relabelled: 46,539 (target shortfall: 0)
- Sessions tagged with UTMs: 94.7%
- Real orders in GA4: 5,357; revenue $339,457
- Orders sitting on paid sessions (last click, true): 2,042 (38.1%); revenue $135,386
- Orders CLAIMED by platforms (sum of both): 3,477 (Google 2,221, Meta 1,256)
- Blended ROAS (all revenue / paid spend, MER): 7.54x
- True paid last-click ROAS: 3.01x | Claimed ROAS: 5.13x

## By platform

| platform   |   spend |   claimed_conv |   true_orders |   claimed_value |   true_revenue |   over_report_x |
|:-----------|--------:|---------------:|--------------:|----------------:|---------------:|----------------:|
| google     | 27000   |           2221 |          1487 |        144172   |          96055 |            1.49 |
| meta       | 17999.9 |           1256 |           555 |         86606.6 |          39331 |            2.26 |

## By campaign (true = last-click orders on relabelled sessions)

|                             | name                                         |   spend |   clicks |   sessions |   claimed_conv |   true_orders |   over_report_x |   claimed_ROAS |   true_ROAS |   true_CPA |
|:----------------------------|:---------------------------------------------|--------:|---------:|-----------:|---------------:|--------------:|----------------:|---------------:|------------:|-----------:|
| ('google', 11847200101)     | NP_Search_Brand_Exact                        | 5399.99 |    11911 |      10908 |         696.05 |           541 |            1.29 |           8.59 |        6.6  |       9.98 |
| ('google', 11847200102)     | NP | Search | NB | Apparel                   | 5400.04 |     3877 |       3380 |         148    |           107 |            1.38 |           1.53 |        0.94 |      50.47 |
| ('google', 11847200103)     | NP_Search_NonBrand_Drinkware                 | 2700.03 |     2446 |       2158 |          67.52 |            42 |            1.61 |           1.7  |        1.09 |      64.29 |
| ('google', 11847200104)     | NP_Shopping_AllProducts                      | 6749.98 |     8782 |       7885 |         573.05 |           398 |            1.44 |           5.35 |        3.66 |      16.96 |
| ('google', 11847200105)     | NP_Shopping_HolidayGifts_2020                | 2249.99 |     2665 |       2391 |         241.98 |           189 |            1.28 |           8.07 |        6.5  |      11.9  |
| ('google', 11847200106)     | NP_Display_Remarketing_30d                   | 2249.96 |     3979 |       3219 |         335.23 |           207 |            1.62 |           9.39 |        5.75 |      10.87 |
| ('google', 11847200107)     | NP_YouTube_BrandAwareness                    | 2249.96 |     1956 |       1366 |         159.17 |             3 |           53.06 |           4.24 |        0.07 |     749.99 |
| ('meta', 23846719020210001) | NP | META | Prospecting - Broad (Advantage+) | 5399.97 |     6332 |       4736 |         321    |            87 |            3.69 |           3.75 |        1.08 |      62.07 |
| ('meta', 23846719020210002) | NP_Meta_Prospecting_LAL1pct                  | 3600.01 |     3694 |       2766 |         202    |            89 |            2.27 |           3.2  |        1.23 |      40.45 |
| ('meta', 23846719020210003) | NP_Meta_Prospecting_Interests                | 2699.98 |     3874 |       2684 |         114    |             4 |           28.5  |           2.52 |        0.08 |     675    |
| ('meta', 23846719020210004) | NP_Meta_RT_CartAbandoners_7d                 | 2699.97 |     2151 |       1772 |         346    |           245 |            1.41 |          10.63 |        7.26 |      11.02 |
| ('meta', 23846719020210005) | NP_Meta_RT_SiteVisitors_30d                  | 1799.97 |     2003 |       1592 |         180    |            82 |            2.2  |           6.71 |        2.94 |      21.95 |
| ('meta', 23846719020210006) | BFCM 2020 - SALE                             | 1349.99 |     1626 |       1222 |          81    |            42 |            1.93 |           4.93 |        2.63 |      32.14 |
| ('meta', 23846719020210007) | np_newyear_clearance                         |  449.98 |      589 |        460 |          12    |             6 |            2    |           1.31 |        0.87 |      75    |
