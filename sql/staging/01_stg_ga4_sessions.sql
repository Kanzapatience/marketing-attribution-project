-- One row per GA4 session. Raw traffic fields are kept; the UTM overrides from the
-- generator (relabelled paid sessions) are layered on top without touching raw data.
CREATE OR REPLACE TABLE stg_ga4_sessions AS
WITH raw AS (
    SELECT * FROM read_csv('data/raw/ga4_sessions.csv', header = true, all_varchar = true)
),
ov AS (
    SELECT * FROM read_csv('data/generated/ga4_session_utm_overrides.csv', header = true, all_varchar = true)
)
SELECT
    r.session_id,
    r.user_pseudo_id,
    CAST(r.ga_session_id AS BIGINT)                                   AS ga_session_id,
    CAST(r.session_date AS DATE)                                      AS session_date,
    CAST(replace(r.session_start_ts, ' UTC', '') AS TIMESTAMP)        AS session_start_ts,
    -- raw GA4 values (as exported)
    r.source                                                          AS raw_source,
    r.medium                                                          AS raw_medium,
    r.campaign                                                        AS raw_campaign,
    -- effective values after UTM overrides
    ov.session_id IS NOT NULL                                         AS has_utm_override,
    coalesce(ov.utm_source,   r.source)                               AS source_in,
    coalesce(ov.utm_medium,   r.medium)                               AS medium_in,
    coalesce(ov.utm_campaign, r.campaign)                             AS campaign_in,
    is_placeholder(r.source) OR is_placeholder(r.medium)              AS raw_is_obfuscated,
    r.device_category,
    r.country,
    r.first_user_source,
    r.first_user_medium,
    CAST(r.events AS INTEGER)                                         AS events,
    CAST(r.pageviews AS INTEGER)                                      AS pageviews,
    CAST(r.is_engaged AS INTEGER)                                     AS is_engaged,
    CAST(r.viewed_item AS INTEGER)                                    AS viewed_item,
    CAST(r.added_to_cart AS INTEGER)                                  AS added_to_cart,
    CAST(r.began_checkout AS INTEGER)                                 AS began_checkout
FROM raw r
LEFT JOIN ov USING (session_id);
