-- Google Ads UI export: skip the 2 title rows, drop the "Total: Account" footer,
-- parse text-formatted numbers.
CREATE OR REPLACE TABLE stg_google_ads AS
SELECT
    CAST("Day" AS DATE)                    AS date,
    'google'                               AS platform,
    CAST("Campaign ID" AS BIGINT)          AS campaign_id,
    trim("Campaign")                       AS campaign_name,
    "Campaign type"                        AS campaign_type,
    CAST("Ad group ID" AS BIGINT)          AS ad_group_id,
    trim("Ad group")                       AS ad_group_name,
    to_num("Impr.")                        AS impressions,
    to_num("Clicks")                       AS clicks,
    to_num("Cost")                         AS spend,
    to_num("Conversions")                  AS platform_conversions,
    to_num("Conv. value")                  AS platform_conv_value,
    to_num("View-through conv.")           AS view_through_conversions,
    CAST(NULL AS DOUBLE)                   AS reach
-- Column layout is declared explicitly: the 2 title rows break CSV auto-detection.
FROM read_csv('data/generated/google_ads_ad_group_report.csv',
              skip = 3, header = false, auto_detect = false, delim = ',', quote = '"', escape = '"',
              columns = {'Day': 'VARCHAR', 'Campaign ID': 'VARCHAR', 'Campaign': 'VARCHAR',
                         'Campaign type': 'VARCHAR', 'Ad group ID': 'VARCHAR', 'Ad group': 'VARCHAR',
                         'Currency code': 'VARCHAR', 'Impr.': 'VARCHAR', 'Clicks': 'VARCHAR',
                         'Cost': 'VARCHAR', 'Conversions': 'VARCHAR', 'Conv. value': 'VARCHAR',
                         'View-through conv.': 'VARCHAR'})
WHERE "Day" NOT LIKE 'Total%';
