-- ---------------------------------------------------------------- dim_date
CREATE OR REPLACE TABLE dim_date AS
SELECT
    CAST(d AS DATE)                                   AS date,
    year(d)                                           AS year,
    month(d)                                          AS month_num,
    strftime(d, '%b %Y')                              AS month_label,
    strftime(d, '%Y-%m')                              AS year_month,
    CAST(date_trunc('week', d) AS DATE)               AS week_start,
    isodow(d)                                         AS weekday_num,      -- 1 = Monday
    strftime(d, '%a')                                 AS weekday_name,
    isodow(d) >= 6                                    AS is_weekend,
    CASE
        WHEN d BETWEEN DATE '2020-11-20' AND DATE '2020-11-30' THEN 'BFCM'
        WHEN d BETWEEN DATE '2020-12-01' AND DATE '2020-12-17' THEN 'Holiday gifting'
        WHEN d BETWEEN DATE '2020-12-18' AND DATE '2020-12-31' THEN 'Post cut-off'
        WHEN d >= DATE '2021-01-01'                            THEN 'January'
        ELSE 'Pre-BFCM' END                           AS season_period
FROM generate_series(TIMESTAMP '2020-11-01', TIMESTAMP '2021-01-31', INTERVAL 1 DAY) t(d);

-- ------------------------------------------------------------- dim_channel
CREATE OR REPLACE TABLE dim_channel AS
SELECT * FROM (VALUES
    ('Paid Search',    'Paid',    'Google Ads', TRUE,  1),
    ('Paid Shopping',  'Paid',    'Google Ads', TRUE,  2),
    ('Paid Display',   'Paid',    'Google Ads', TRUE,  3),
    ('Paid Video',     'Paid',    'Google Ads', TRUE,  4),
    ('Paid Social',    'Paid',    'Meta Ads',   TRUE,  5),
    ('Paid Other',     'Paid',    'Other',      TRUE,  6),
    ('Organic Search', 'Organic', NULL,         FALSE, 7),
    ('Organic Social', 'Organic', NULL,         FALSE, 8),
    ('Referral',       'Organic', NULL,         FALSE, 9),
    ('Email',          'Owned',   NULL,         FALSE, 10),
    ('Affiliates',     'Partner', NULL,         FALSE, 11),
    ('Direct',         'Direct',  NULL,         FALSE, 12),
    ('Unassigned',     'Unknown', NULL,         FALSE, 13)
) t(channel, channel_group, ad_platform, is_paid, sort_order);

-- ------------------------------------------------------------ dim_campaign
-- Real campaigns plus three "unknown" members so every fact row has a key:
--   -1 non-paid traffic, -2 Meta click with unmappable utm_campaign, -3 Google click without campaign
CREATE OR REPLACE TABLE dim_campaign AS
SELECT
    campaign_id                                           AS campaign_key,
    campaign_id,
    platform,
    CASE platform WHEN 'google' THEN 'Google Ads' ELSE 'Meta Ads' END AS platform_label,
    campaign_name,
    name_history,
    name_versions,
    CASE
        WHEN platform = 'google' THEN CASE platform_campaign_type
            WHEN 'Shopping' THEN 'Paid Shopping' WHEN 'Display' THEN 'Paid Display'
            WHEN 'Video' THEN 'Paid Video' ELSE 'Paid Search' END
        ELSE 'Paid Social' END                            AS channel,
    CASE
        WHEN lower(campaign_name) LIKE '%brand_exact%'                                 THEN 'Brand Search'
        WHEN lower(campaign_name) LIKE '%nonbrand%' OR lower(campaign_name) LIKE '%| nb |%' THEN 'Non-Brand Search'
        WHEN platform_campaign_type = 'Shopping'                                         THEN 'Shopping'
        WHEN lower(campaign_name) LIKE '%remarketing%'
          OR lower(campaign_name) LIKE '%_rt_%'                                          THEN 'Retargeting'
        WHEN platform_campaign_type = 'Video'                                            THEN 'Awareness'
        WHEN lower(campaign_name) LIKE '%prospecting%'                                   THEN 'Prospecting'
        ELSE 'Promo / Seasonal' END                       AS tactic,
    first_spend_date,
    last_spend_date,
    FALSE                                                 AS is_unknown_member
FROM int_campaigns
UNION ALL BY NAME
SELECT * FROM (VALUES
    (-1, 'n/a',    'n/a',        'Non-paid traffic',          'Non-paid',         'n/a'),
    (-2, 'meta',   'Meta Ads',   'Meta - unmapped campaign',  'Paid Social',      'Unmapped'),
    (-3, 'google', 'Google Ads', 'Google - unmapped campaign','Paid Search',      'Unmapped')
) u(campaign_key, platform, platform_label, campaign_name, channel, tactic)
CROSS JOIN (SELECT TRUE AS is_unknown_member);

-- ------------------------------------------------------------ dim_ad_group
CREATE OR REPLACE TABLE dim_ad_group AS
SELECT ad_group_id, arg_max(ad_group_name, date) AS ad_group_name, any_value(campaign_id) AS campaign_key
FROM int_ad_performance
GROUP BY ad_group_id;
