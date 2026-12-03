-- Normalise source/medium, map campaigns, apply the channel grouping
-- (docs/metric_definitions.md), then GA4-style "last non-direct click" carry-over.
CREATE OR REPLACE TABLE int_sessions_classified AS
WITH base AS (
    SELECT *,
        clean_val(source_in) AS src0,
        clean_val(medium_in) AS med0
    FROM stg_ga4_sessions
),
norm AS (
    SELECT *,
        CASE
            WHEN src0 IN ('fb', 'facebook', 'm.facebook.com', 'l.facebook.com', 'lm.facebook.com') THEN 'facebook'
            WHEN src0 IN ('ig', 'instagram', 'l.instagram.com')                                     THEN 'instagram'
            ELSE src0 END                                                          AS source,
        CASE
            WHEN med0 IN ('paid social', 'paid_social', 'paid-social', 'paidsocial') THEN 'paid_social'
            WHEN med0 = 'ppc' THEN 'cpc'
            ELSE med0 END                                                          AS medium0
    FROM base
),
mapped AS (
    SELECT n.*,
        CASE WHEN n.source IN ('facebook', 'instagram') AND n.medium0 IN ('cpc', 'paid', 'paid_social')
             THEN 'paid_social' ELSE n.medium0 END                                 AS medium,
        lk.campaign_id,
        c.platform_campaign_type
    FROM norm n
    LEFT JOIN int_campaign_lookup lk ON lk.utm_key = lower(trim(n.campaign_in))
    LEFT JOIN int_campaigns c        ON c.campaign_id = lk.campaign_id
),
channel AS (
    SELECT *,
        CASE
            WHEN source IN ('shop.googlemerchandisestore.com', 'googlemerchandisestore.com')
                 AND medium = 'referral'                                   THEN 'Unassigned'
            WHEN source = 'google' AND medium = 'cpc' THEN
                CASE platform_campaign_type
                    WHEN 'Shopping' THEN 'Paid Shopping'
                    WHEN 'Display'  THEN 'Paid Display'
                    WHEN 'Video'    THEN 'Paid Video'
                    ELSE 'Paid Search' END
            WHEN medium = 'paid_social'                                     THEN 'Paid Social'
            WHEN medium IN ('cpc', 'paid', 'cpm')                           THEN 'Paid Other'
            WHEN source IN ('facebook', 'instagram', 't.co', 'twitter', 'linkedin', 'lnkd.in',
                            'reddit', 'pinterest', 'youtube', 'youtube.com')
                 OR source LIKE '%facebook.com'                             THEN 'Organic Social'
            WHEN medium = 'organic'                                         THEN 'Organic Search'
            WHEN medium = 'email'                                           THEN 'Email'
            WHEN medium = 'affiliate'                                       THEN 'Affiliates'
            WHEN medium = 'referral'                                        THEN 'Referral'
            WHEN source = '(direct)' AND medium = '(none)'                  THEN 'Direct'
            ELSE 'Unassigned' END                                          AS session_channel,
        CASE
            WHEN source IN ('shop.googlemerchandisestore.com', 'googlemerchandisestore.com')
                 AND medium = 'referral'                                   THEN 'self-referral'
            WHEN source_in IS NULL AND medium_in IS NULL                    THEN 'no traffic source'
            WHEN raw_is_obfuscated AND NOT has_utm_override                 THEN 'obfuscated by GA4 sample'
            ELSE NULL END                                                  AS unassigned_reason
    FROM mapped
),
seq AS (
    SELECT *,
        row_number() OVER (PARTITION BY user_pseudo_id ORDER BY session_start_ts) AS session_number,
        -- most recent earlier session with a "real" channel
        last_value(CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN session_channel END IGNORE NULLS)
            OVER w AS prev_channel,
        last_value(CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN campaign_id END IGNORE NULLS)
            OVER w AS prev_campaign_id,
        last_value(CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN session_start_ts END IGNORE NULLS)
            OVER w AS prev_channel_ts
    FROM channel
    WINDOW w AS (PARTITION BY user_pseudo_id ORDER BY session_start_ts
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
)
SELECT
    session_id, user_pseudo_id, ga_session_id, session_date, session_start_ts, session_number,
    raw_source, raw_medium, raw_campaign, has_utm_override, raw_is_obfuscated,
    source, medium, campaign_in AS campaign, campaign_id,
    session_channel,
    CASE WHEN session_channel = 'Unassigned' THEN coalesce(unassigned_reason, 'unrecognised source/medium') END
        AS unassigned_reason,
    -- Last non-direct click (30-day lookback): Direct/Unassigned sessions inherit the previous real channel
    CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN session_channel
         WHEN prev_channel IS NOT NULL AND session_start_ts - prev_channel_ts <= INTERVAL 30 DAY THEN prev_channel
         ELSE session_channel END                                                      AS attributed_channel,
    CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN campaign_id
         WHEN prev_channel IS NOT NULL AND session_start_ts - prev_channel_ts <= INTERVAL 30 DAY THEN prev_campaign_id
         END                                                                           AS attributed_campaign_id,
    CASE WHEN session_channel NOT IN ('Direct', 'Unassigned') THEN 'own source'
         WHEN prev_channel IS NOT NULL AND session_start_ts - prev_channel_ts <= INTERVAL 30 DAY THEN 'carried over'
         ELSE 'none available' END                                                     AS attribution_rule,
    device_category, country, first_user_source, first_user_medium,
    events, pageviews, is_engaged, viewed_item, added_to_cart, began_checkout
FROM seq;
