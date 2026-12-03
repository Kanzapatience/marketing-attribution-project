-- Both ad platforms in one shape.
CREATE OR REPLACE TABLE int_ad_performance AS
SELECT * FROM stg_google_ads
UNION ALL BY NAME
SELECT * FROM stg_meta_ads;

-- One row per campaign: latest name, all historical names, active dates.
CREATE OR REPLACE TABLE int_campaigns AS
SELECT
    campaign_id,
    any_value(platform)                                    AS platform,
    arg_max(campaign_name, date)                           AS campaign_name,
    string_agg(DISTINCT campaign_name, ' | ')              AS name_history,
    count(DISTINCT campaign_name)                          AS name_versions,
    any_value(campaign_type)                               AS platform_campaign_type,
    min(date) FILTER (WHERE spend > 0)                     AS first_spend_date,
    max(date) FILTER (WHERE spend > 0)                     AS last_spend_date
FROM int_ad_performance
GROUP BY campaign_id;

-- Every value a session's utm_campaign might carry -> campaign_id.
--  1. any platform campaign name (current or historical; Google auto-tagging)
--  2. the numeric campaign ID (Meta {{campaign.id}} macro)
--  3. the marketing team's UTM slug sheet (seed)
CREATE OR REPLACE TABLE int_campaign_lookup AS
SELECT DISTINCT utm_key, campaign_id, source FROM (
    SELECT lower(trim(campaign_name)) AS utm_key, campaign_id, 'platform name' AS source FROM int_ad_performance
    UNION ALL
    SELECT CAST(campaign_id AS VARCHAR), campaign_id, 'campaign id' FROM int_campaigns
    UNION ALL
    SELECT lower(trim(utm_key)), CAST(campaign_id AS BIGINT), 'utm seed'
    FROM read_csv('sql/seeds/utm_campaign_map.csv', header = true, all_varchar = true)
);
