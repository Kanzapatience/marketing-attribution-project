-- Helper: campaign key for any session (real campaign or an unknown member).
CREATE OR REPLACE MACRO campaign_key_for(campaign_id, channel) AS
    coalesce(campaign_id,
             CASE WHEN channel = 'Paid Social' THEN -2
                  WHEN channel IN ('Paid Search', 'Paid Shopping', 'Paid Display', 'Paid Video') THEN -3
                  ELSE -1 END);

-- ------------------------------------------------------- fct_ad_daily
-- Grain: date x ad group. What each platform reports.
-- channel is carried so dim_channel can filter spend directly (Power BI star schema).
CREATE OR REPLACE TABLE fct_ad_daily AS
SELECT
    a.date, a.platform, a.campaign_id AS campaign_key, a.ad_group_id, c.channel,
    a.impressions, a.clicks, a.spend, a.reach,
    a.platform_conversions, a.platform_conv_value, a.view_through_conversions
FROM int_ad_performance a
JOIN dim_campaign c ON c.campaign_key = a.campaign_id;

-- ------------------------------------------------------- fct_sessions
-- Grain: session. Orders/revenue sit on the session where the purchase happened.
CREATE OR REPLACE TABLE fct_sessions AS
WITH o AS (
    SELECT session_id, count(*) AS orders, sum(revenue_usd) AS revenue
    FROM stg_ga4_orders GROUP BY session_id
)
SELECT
    s.session_id, s.user_pseudo_id, s.session_date AS date, s.session_start_ts, s.session_number,
    s.session_number = 1                                         AS is_new_user,
    s.source, s.medium, s.campaign,
    s.session_channel,
    campaign_key_for(s.campaign_id, s.session_channel)           AS session_campaign_key,
    s.attributed_channel,
    campaign_key_for(s.attributed_campaign_id, s.attributed_channel) AS attributed_campaign_key,
    s.attribution_rule,
    s.unassigned_reason,
    s.has_utm_override,
    s.device_category, s.country,
    s.pageviews, s.is_engaged, s.viewed_item, s.added_to_cart, s.began_checkout,
    coalesce(o.orders, 0)                                        AS orders,
    coalesce(o.revenue, 0)                                       AS revenue
FROM int_sessions_classified s
LEFT JOIN o USING (session_id);

-- ------------------------------------------------------- fct_orders
-- Grain: order. GA4 last-non-direct-click channel/campaign from the purchase session.
CREATE OR REPLACE TABLE fct_orders AS
SELECT
    o.order_id, o.is_missing_transaction_id, o.purchase_events, o.is_zero_value,
    o.user_pseudo_id, o.session_id, o.order_ts, o.order_date AS date,
    o.revenue_usd, o.items,
    s.session_channel,
    s.attributed_channel,
    s.attributed_campaign_key,
    s.attribution_rule,
    s.session_number                                              AS purchase_session_number,
    s.device_category, s.country
FROM stg_ga4_orders o
LEFT JOIN fct_sessions s USING (session_id);

-- ------------------------------------------------------- mart_campaign_daily
-- Grain: date x campaign_key x channel. Platform claims next to GA4 reality,
-- the main table behind the reconciliation pages in Power BI.
CREATE OR REPLACE TABLE mart_campaign_daily AS
WITH ads AS (
    SELECT a.date, a.campaign_key, c.channel,
        sum(spend) AS spend, sum(impressions) AS impressions, sum(clicks) AS clicks,
        sum(platform_conversions) AS platform_conversions, sum(platform_conv_value) AS platform_conv_value,
        sum(view_through_conversions) AS view_through_conversions
    FROM fct_ad_daily a JOIN dim_campaign c USING (campaign_key)
    GROUP BY ALL
),
ses AS (
    SELECT date, attributed_campaign_key AS campaign_key, attributed_channel AS channel,
        count(*) AS sessions, sum(is_new_user::INT) AS new_user_sessions,
        sum(added_to_cart) AS add_to_cart_sessions
    FROM fct_sessions GROUP BY ALL
),
ord AS (
    SELECT date, attributed_campaign_key AS campaign_key, attributed_channel AS channel,
        count(*) AS ga4_orders, sum(revenue_usd) AS ga4_revenue
    FROM fct_orders GROUP BY ALL
)
SELECT
    date, campaign_key, channel,
    coalesce(ads.spend, 0)                    AS spend,
    coalesce(ads.impressions, 0)              AS impressions,
    coalesce(ads.clicks, 0)                   AS clicks,
    coalesce(ads.platform_conversions, 0)     AS platform_conversions,
    coalesce(ads.platform_conv_value, 0)      AS platform_conv_value,
    coalesce(ads.view_through_conversions, 0) AS view_through_conversions,
    coalesce(ses.sessions, 0)                 AS sessions,
    coalesce(ses.new_user_sessions, 0)        AS new_user_sessions,
    coalesce(ses.add_to_cart_sessions, 0)     AS add_to_cart_sessions,
    coalesce(ord.ga4_orders, 0)               AS ga4_orders,
    coalesce(ord.ga4_revenue, 0)              AS ga4_revenue
FROM ads
FULL OUTER JOIN ses USING (date, campaign_key, channel)
FULL OUTER JOIN ord USING (date, campaign_key, channel);
