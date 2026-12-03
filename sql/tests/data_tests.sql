-- Each test returns ONE row: (test_name, failures). failures = 0 means pass.
-- Separate tests with a line containing only ";".
SELECT 'stg_ga4_sessions: session_id unique' AS test_name, count(*) - count(DISTINCT session_id) AS failures FROM stg_ga4_sessions
;
SELECT 'stg_ga4_orders: order_id unique', count(*) - count(DISTINCT order_id) FROM stg_ga4_orders
;
SELECT 'overrides: every override matched a session',
       (SELECT count(*) FROM read_csv('data/generated/ga4_session_utm_overrides.csv', header = true, all_varchar = true))
     - (SELECT count(*) FROM stg_ga4_sessions WHERE has_utm_override)
;
SELECT 'ads: total spend = $45,000 (+/- $1)', CASE WHEN abs(sum(spend) - 45000) <= 1 THEN 0 ELSE 1 END FROM fct_ad_daily
;
SELECT 'ads: no negative or null metrics', count(*) FROM fct_ad_daily
WHERE spend < 0 OR clicks < 0 OR impressions < 0 OR spend IS NULL OR clicks IS NULL OR platform_conversions IS NULL
;
SELECT 'ads: clicks <= impressions', count(*) FROM fct_ad_daily WHERE clicks > impressions
;
SELECT 'ads: date x ad group unique', count(*) - count(DISTINCT (date, ad_group_id)) FROM fct_ad_daily
;
SELECT 'ads: every campaign in dim_campaign', count(*) FROM fct_ad_daily a ANTI JOIN dim_campaign c USING (campaign_key)
;
SELECT 'lookup: utm_key maps to one campaign', count(*) FROM (
    SELECT utm_key FROM int_campaign_lookup GROUP BY utm_key HAVING count(DISTINCT campaign_id) > 1)
;
SELECT 'channels: every channel in dim_channel', count(*) FROM fct_sessions s
WHERE s.session_channel NOT IN (SELECT channel FROM dim_channel)
   OR s.attributed_channel NOT IN (SELECT channel FROM dim_channel)
;
SELECT 'sessions: every campaign key in dim_campaign', count(*) FROM fct_sessions s
WHERE s.session_campaign_key NOT IN (SELECT campaign_key FROM dim_campaign)
   OR s.attributed_campaign_key NOT IN (SELECT campaign_key FROM dim_campaign)
;
SELECT 'orders: every order has a session', count(*) FROM fct_orders WHERE attributed_channel IS NULL
;
SELECT 'orders: revenue ties out to staging', CASE WHEN abs((SELECT sum(revenue_usd) FROM fct_orders)
                                                     - (SELECT sum(revenue_usd) FROM stg_ga4_orders)) < 0.01 THEN 0 ELSE 1 END
;
SELECT 'mart: spend ties out to ad facts', CASE WHEN abs((SELECT sum(spend) FROM mart_campaign_daily)
                                                  - (SELECT sum(spend) FROM fct_ad_daily)) < 0.01 THEN 0 ELSE 1 END
;
SELECT 'mart: orders tie out to fct_orders', (SELECT count(*) FROM fct_orders) - (SELECT sum(ga4_orders) FROM mart_campaign_daily)
;
SELECT 'mart: sessions tie out to fct_sessions', (SELECT count(*) FROM fct_sessions) - (SELECT sum(sessions) FROM mart_campaign_daily)
;
SELECT 'dates: all facts inside dim_date', count(*) FROM (
    SELECT date FROM fct_ad_daily UNION ALL SELECT date FROM fct_sessions UNION ALL SELECT date FROM fct_orders)
WHERE date NOT IN (SELECT date FROM dim_date)
