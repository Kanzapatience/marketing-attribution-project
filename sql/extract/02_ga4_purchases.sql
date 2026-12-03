-- =====================================================================
-- 02_ga4_purchases.sql
-- Raw purchase events from the GA4 obfuscated e-commerce sample.
-- Grain  : one row per purchase EVENT (duplicates included on purpose;
--          they are deduplicated by transaction_id in DuckDB, Phase 3)
-- Output : data/raw/ga4_purchases.csv  (small, so a direct CSV download is fine)
--
-- This table stands in for the store's order system ("actual orders")
-- and is the source of truth for order count and revenue.
-- =====================================================================

SELECT
  ecommerce.transaction_id,
  user_pseudo_id,
  (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS ga_session_id,
  TIMESTAMP_MICROS(event_timestamp)       AS purchase_ts,
  PARSE_DATE('%Y%m%d', event_date)        AS purchase_date,
  ecommerce.purchase_revenue_in_usd       AS revenue_usd,
  ecommerce.total_item_quantity           AS items,
  ecommerce.unique_items                  AS unique_items,
  device.category                         AS device_category,
  geo.country                             AS country
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
  AND event_name = 'purchase'
ORDER BY purchase_ts;
