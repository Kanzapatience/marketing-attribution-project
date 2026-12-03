"""Configuration for the synthetic ad-platform data generator.

Every number that shapes the synthetic data lives here, so assumptions are
visible and easy to change. See generator/README.md for the reasoning.
"""
from datetime import date

SEED = 20201101

START = date(2020, 11, 1)
END = date(2021, 1, 31)

# ~$15k/month average paid media budget over the 92-day window
TOTAL_SPEND = 45_000.0

# ---------------------------------------------------------------------------
# Demand shape (multiplies every campaign's daily budget)
# ---------------------------------------------------------------------------
# (start, end, multiplier); later rows override earlier rows
SEASON = [
    (date(2020, 11, 1),  date(2021, 1, 31),  1.00),
    (date(2020, 11, 20), date(2020, 11, 26), 1.50),   # BFCM ramp
    (date(2020, 11, 27), date(2020, 11, 27), 2.20),   # Black Friday
    (date(2020, 11, 28), date(2020, 11, 29), 1.70),
    (date(2020, 11, 30), date(2020, 11, 30), 2.00),   # Cyber Monday
    (date(2020, 12, 1),  date(2020, 12, 17), 1.35),   # holiday gifting
    (date(2020, 12, 18), date(2020, 12, 24), 0.90),   # shipping cut-off
    (date(2020, 12, 25), date(2020, 12, 31), 0.65),
    (date(2021, 1, 1),   date(2021, 1, 31),  0.70),   # January slump
]
# Monday=0 ... Sunday=6
WEEKDAY = [1.05, 1.05, 1.05, 1.00, 0.95, 0.85, 0.90]
DAILY_NOISE_SD = 0.08            # lognormal sd on daily budget

# ---------------------------------------------------------------------------
# Diminishing returns
# ---------------------------------------------------------------------------
# CPC rises with spend: cpc = base_cpc * (budget / typical_budget) ** CPC_ELASTICITY
CPC_ELASTICITY = 0.30
# Marginal traffic converts worse: conv_bias * (budget / typical_budget) ** -CONV_DECAY
CONV_DECAY = 0.35

# ---------------------------------------------------------------------------
# Attribution behaviour of the platforms (what they CLAIM, not what is true)
# ---------------------------------------------------------------------------
GOOGLE_CLICK_WINDOW_DAYS = 30     # credit split across Google clicks (data-driven style)
META_CLICK_WINDOW_DAYS = 7        # last Meta click gets credit
META_VIEW_THROUGH_RATE = 0.10     # share of non-Meta-clicked orders Meta claims via 1-day view
YOUTUBE_ENGAGED_VIEW_RATE = 0.025 # share of all orders YouTube claims as engaged-view conversions
DISPLAY_VIEW_THROUGH_RATE = 0.06  # reported in the separate "View-through conv." column only

# ---------------------------------------------------------------------------
# UTM tagging / messiness
# ---------------------------------------------------------------------------
GOOGLE_UNTAGGED_RATE = 0.04       # gclid stripped -> session keeps its original source
META_UNTAGGED_RATE = 0.08         # no UTMs at all
META_REFERRAL_RATE = 0.04         # shows as m.facebook.com / referral
META_UNRESOLVED_MACRO_RATE = 0.06 # utm_campaign literally "{{campaign.name}}"
META_ID_AS_CAMPAIGN_RATE = 0.14   # utm_campaign is the numeric campaign ID
CASE_VARIANT_RATE = 0.10          # random upper/title-casing of utm values
META_SOURCES = [("facebook", 0.45), ("fb", 0.15), ("instagram", 0.20), ("ig", 0.10), ("Facebook", 0.10)]
META_MEDIUMS = [("paid_social", 0.55), ("cpc", 0.20), ("paid", 0.15), ("Paid Social", 0.10)]

# ---------------------------------------------------------------------------
# Which real GA4 sessions may be relabelled as paid
# ---------------------------------------------------------------------------
# Sessions whose true source is hidden by obfuscation or overwritten by
# self-referrals. Existing google/cpc sessions are always used by Google Search.
SELF_REFERRAL_DOMAINS = ["shop.googlemerchandisestore.com", "googlemerchandisestore.com"]

# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------
# kind controls which visitors a campaign attracts (see generate_ad_data.audience_weight)
# share       : share of TOTAL_SPEND
# cpc / ctr   : base cost per click, click-through rate
# sess_rate   : share of clicks that become a tracked session
# conv_bias   : how strongly the campaign attracts buyers (1 = random, <1 = weak)
# flight      : (start, end) or None for always-on
# tests       : [(start, end, budget multiplier)] deliberate budget changes
# names       : [(from_date, platform campaign name)] -> renames mid-flight
# utm         : utm_campaign slug used in landing-page URLs (Meta only; Google auto-tags)
# ad_groups   : [(id, name, budget split, quality multiplier)]
CAMPAIGNS = [
    # ------------------------------ GOOGLE ADS ------------------------------
    dict(id=11847200101, platform="google", type="Search", kind="brand_search",
         share=0.12, cpc=0.45, ctr=0.12, sess_rate=0.92, conv_bias=4.0, flight=None, tests=[],
         names=[(START, "NP_Search_Brand_Exact")],
         ad_groups=[(118472001011, "Brand - Exact", 0.75, 1.1), (118472001012, "Brand + Product", 0.25, 0.8)]),
    dict(id=11847200102, platform="google", type="Search", kind="generic_search",
         share=0.12, cpc=1.40, ctr=0.045, sess_rate=0.88, conv_bias=4.0, flight=None, tests=[],
         names=[(START, "NP_Search_NonBrand_Apparel"), (date(2020, 12, 7), "NP | Search | NB | Apparel")],
         ad_groups=[(118472001021, "Hoodies & Sweatshirts", 0.45, 1.2), (118472001022, "T-Shirts", 0.35, 1.0),
                    (118472001023, "Hats & Beanies", 0.20, 0.7)]),
    dict(id=11847200103, platform="google", type="Search", kind="generic_search",
         share=0.06, cpc=1.10, ctr=0.040, sess_rate=0.88, conv_bias=2.2, flight=None, tests=[],
         names=[(START, "NP_Search_NonBrand_Drinkware")],
         ad_groups=[(118472001031, "Mugs & Tumblers", 0.6, 1.0), (118472001032, "Water Bottles", 0.4, 0.8)]),
    dict(id=11847200104, platform="google", type="Shopping", kind="shopping",
         share=0.15, cpc=0.75, ctr=0.012, sess_rate=0.90, conv_bias=2.0, flight=None, tests=[],
         names=[(START, "NP_Shopping_AllProducts")],
         ad_groups=[(118472001041, "All Products - High Margin", 0.55, 1.2),
                    (118472001042, "All Products - Low Margin", 0.45, 0.8)]),
    dict(id=11847200105, platform="google", type="Shopping", kind="shopping",
         share=0.05, cpc=0.85, ctr=0.014, sess_rate=0.90, conv_bias=2.2,
         flight=(date(2020, 11, 16), date(2020, 12, 20)), tests=[],
         names=[(date(2020, 11, 16), "NP_Shopping_HolidayGifts_2020")],
         ad_groups=[(118472001051, "Gift Sets", 0.6, 1.1), (118472001052, "Stocking Stuffers", 0.4, 0.9)]),
    dict(id=11847200106, platform="google", type="Display", kind="remarketing",
         share=0.05, cpc=0.55, ctr=0.004, sess_rate=0.80, conv_bias=1.4, flight=None, tests=[],
         names=[(START, "NP_Display_Remarketing_30d")],
         ad_groups=[(118472001061, "Site Visitors 30d", 0.6, 1.0), (118472001062, "Cart Abandoners", 0.4, 1.4)]),
    dict(id=11847200107, platform="google", type="Video", kind="awareness",
         share=0.05, cpc=1.10, ctr=0.003, sess_rate=0.70, conv_bias=0.15, flight=None, tests=[],
         names=[(START, "NP_YouTube_BrandAwareness")],
         ad_groups=[(118472001071, "In-Stream - Lifestyle", 0.7, 1.0), (118472001072, "In-Feed - Gifting", 0.3, 1.0)]),
    # ------------------------------- META ADS -------------------------------
    dict(id=23846719020210001, platform="meta", type="Prospecting", kind="prospecting",
         share=0.12, cpc=0.85, ctr=0.011, sess_rate=0.75, conv_bias=1.5, flight=None,
         tests=[(date(2021, 1, 11), date(2021, 1, 31), 1.5)],    # budget scale-up test
         names=[(START, "NP_Meta_Prospecting_Broad"),
                (date(2020, 12, 1), "NP | META | Prospecting - Broad (Advantage+) ")],
         utm="prosp_broad",
         ad_groups=[(23846719020211001, "Broad US 18-65", 0.6, 1.0), (23846719020211002, "Broad Intl", 0.4, 0.8)]),
    dict(id=23846719020210002, platform="meta", type="Prospecting", kind="prospecting",
         share=0.08, cpc=0.95, ctr=0.012, sess_rate=0.75, conv_bias=2.0, flight=None, tests=[],
         names=[(START, "NP_Meta_Prospecting_LAL1pct")],
         utm="prosp_lal1",
         ad_groups=[(23846719020212001, "LAL 1% Purchasers", 0.65, 1.1), (23846719020212002, "LAL 1% ATC", 0.35, 0.9)]),
    dict(id=23846719020210003, platform="meta", type="Prospecting", kind="prospecting",
         share=0.06, cpc=0.70, ctr=0.014, sess_rate=0.70, conv_bias=0.20, flight=None, tests=[],
         names=[(START, "NP_Meta_Prospecting_Interests")],
         utm="prosp_interests",
         ad_groups=[(23846719020213001, "Interest - Tech Fans", 0.5, 1.0),
                    (23846719020213002, "Interest - Outdoor", 0.5, 1.0)]),
    dict(id=23846719020210004, platform="meta", type="Retargeting", kind="retargeting",
         share=0.06, cpc=1.20, ctr=0.018, sess_rate=0.82, conv_bias=3.5, flight=None, tests=[],
         names=[(START, "NP_Meta_RT_CartAbandoners_7d")],
         utm="rt_cart_7d",
         ad_groups=[(23846719020214001, "ATC no purchase 7d", 1.0, 1.0)]),
    dict(id=23846719020210005, platform="meta", type="Retargeting", kind="retargeting",
         share=0.04, cpc=0.90, ctr=0.015, sess_rate=0.80, conv_bias=1.2, flight=None, tests=[],
         names=[(START, "NP_Meta_RT_SiteVisitors_30d")],
         utm="rt_visitors_30d",
         ad_groups=[(23846719020215001, "All visitors 30d excl buyers", 1.0, 1.0)]),
    dict(id=23846719020210006, platform="meta", type="Promo", kind="prospecting",
         share=0.03, cpc=0.80, ctr=0.016, sess_rate=0.75, conv_bias=2.0,
         flight=(date(2020, 11, 20), date(2020, 12, 1)), tests=[],
         names=[(date(2020, 11, 20), "BFCM 2020 - SALE")],
         utm="bfcm2020",
         ad_groups=[(23846719020216001, "BFCM - Broad", 0.6, 1.0), (23846719020216002, "BFCM - Past Buyers", 0.4, 1.3)]),
    dict(id=23846719020210007, platform="meta", type="Promo", kind="prospecting",
         share=0.01, cpc=0.75, ctr=0.013, sess_rate=0.75, conv_bias=0.8,
         flight=(date(2021, 1, 2), date(2021, 1, 20)), tests=[],
         names=[(date(2021, 1, 2), "np_newyear_clearance")],
         utm="newyear_clearance",
         ad_groups=[(23846719020217001, "Clearance - Broad", 1.0, 1.0)]),
]
