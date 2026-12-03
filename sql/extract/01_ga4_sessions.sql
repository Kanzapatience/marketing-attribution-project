-- =====================================================================
-- 01_ga4_sessions.sql
-- Session-level extract from the GA4 obfuscated e-commerce sample.
-- Source : bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*
-- Window : 2020-11-01 to 2021-01-31 (whole dataset)
-- Grain  : one row per session (user_pseudo_id + ga_session_id)
-- Output : data/raw/ga4_sessions.csv  (export via Save results -> CSV (Google Drive))
--
-- Notes
--  * Session source/medium/campaign come from the first event in the session
--    that has them in event_params (GA4 export had no session-scoped
--    traffic fields in 2020).
--  * traffic_source.* is the USER's first-touch acquisition, kept so
--    first-click attribution can be compared later.
--  * Revenue is NOT summed here because purchase events can be duplicated.
--    Order truth comes from 02_ga4_purchases.sql (deduplicated in DuckDB).
--  * The obfuscated sample contains placeholders such as '<Other>',
--    '(data deleted)', NULL and ''. They are kept as-is and cleaned later.
-- =====================================================================

WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS ga_session_id,
    event_name,
    event_timestamp,
    PARSE_DATE('%Y%m%d', event_date)                                              AS event_date,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'source')   AS ep_source,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'medium')   AS ep_medium,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'campaign') AS ep_campaign,
    (SELECT COALESCE(value.string_value, CAST(value.int_value AS STRING))
       FROM UNNEST(event_params) WHERE key = 'session_engaged')                  AS session_engaged,
    device.category      AS device_category,
    geo.country          AS country,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    traffic_source.name   AS first_user_campaign,
    ecommerce.transaction_id
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)

SELECT
  CONCAT(user_pseudo_id, '-', CAST(ga_session_id AS STRING))                       AS session_id,
  user_pseudo_id,
  ga_session_id,
  MIN(event_date)                                                                  AS session_date,
  TIMESTAMP_MICROS(MIN(event_timestamp))                                           AS session_start_ts,
  ARRAY_AGG(ep_source   IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS source,
  ARRAY_AGG(ep_medium   IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS medium,
  ARRAY_AGG(ep_campaign IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS campaign,
  ANY_VALUE(device_category)                                                       AS device_category,
  ANY_VALUE(country)                                                               AS country,
  ANY_VALUE(first_user_source)                                                     AS first_user_source,
  ANY_VALUE(first_user_medium)                                                     AS first_user_medium,
  ANY_VALUE(first_user_campaign)                                                   AS first_user_campaign,
  COUNT(*)                                                                         AS events,
  COUNTIF(event_name = 'page_view')                                                AS pageviews,
  CAST(MAX(IF(session_engaged = '1', 1, 0)) AS INT64)                              AS is_engaged,
  CAST(COUNTIF(event_name = 'view_item')      > 0 AS INT64)                        AS viewed_item,
  CAST(COUNTIF(event_name = 'add_to_cart')    > 0 AS INT64)                        AS added_to_cart,
  CAST(COUNTIF(event_name = 'begin_checkout') > 0 AS INT64)                        AS began_checkout,
  COUNT(DISTINCT IF(event_name = 'purchase', transaction_id, NULL))                AS transactions
FROM events
WHERE ga_session_id IS NOT NULL
GROUP BY user_pseudo_id, ga_session_id
ORDER BY session_start_ts;
