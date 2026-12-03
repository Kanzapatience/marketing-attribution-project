-- Meta Ads Manager export: trim names (trailing spaces), blank results -> 0.
-- Meta has no "campaign type" column; the tactic is derived from names in dim_campaign.
CREATE OR REPLACE TABLE stg_meta_ads AS
SELECT
    CAST("Reporting starts" AS DATE)                       AS date,
    'meta'                                                 AS platform,
    CAST("Campaign ID" AS BIGINT)                          AS campaign_id,
    trim("Campaign name")                                  AS campaign_name,
    CAST(NULL AS VARCHAR)                                  AS campaign_type,
    CAST("Ad set ID" AS BIGINT)                            AS ad_group_id,
    trim("Ad set name")                                    AS ad_group_name,
    to_num("Impressions")                                  AS impressions,
    to_num("Link clicks")                                  AS clicks,
    to_num("Amount spent (USD)")                           AS spend,
    coalesce(to_num("Purchases"), 0)                       AS platform_conversions,
    coalesce(to_num("Purchases conversion value"), 0)      AS platform_conv_value,
    CAST(0 AS DOUBLE)                                      AS view_through_conversions,  -- included in Purchases
    to_num("Reach")                                        AS reach
FROM read_csv('data/generated/meta_ads_ad_set_report.csv', header = true, all_varchar = true,
              delim = ',', quote = '"', escape = '"');
