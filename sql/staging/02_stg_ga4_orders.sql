-- One row per ORDER (the store's source of truth).
--  * Valid transaction IDs: duplicated purchase events collapsed to the first one.
--  * Missing / "(not set)" IDs (16% of events): every such event is distinct, so each is
--    kept as its own order with a surrogate ID and flagged.
CREATE OR REPLACE TABLE stg_ga4_orders AS
WITH p AS (
    SELECT
        CASE WHEN trim(coalesce(transaction_id, '')) IN ('', '(not set)') THEN NULL
             ELSE trim(transaction_id) END                         AS transaction_id,
        user_pseudo_id,
        CAST(ga_session_id AS BIGINT)                              AS ga_session_id,
        CAST(replace(purchase_ts, ' UTC', '') AS TIMESTAMP)        AS order_ts,
        CAST(purchase_date AS DATE)                                AS order_date,
        coalesce(TRY_CAST(revenue_usd AS DOUBLE), 0)               AS revenue_usd,
        TRY_CAST(items AS INTEGER)                                 AS items,
        device_category,
        country
    FROM read_csv('data/raw/ga4_purchases.csv', header = true, all_varchar = true)
),
ranked AS (
    SELECT *,
        row_number() OVER (PARTITION BY transaction_id ORDER BY order_ts) AS rn,
        count(*)     OVER (PARTITION BY transaction_id)                   AS purchase_events
    FROM p
)
SELECT
    coalesce(transaction_id,
             'NOID-' || user_pseudo_id || '-' || ga_session_id || '-' || epoch_us(order_ts)) AS order_id,
    transaction_id IS NULL                                       AS is_missing_transaction_id,
    CASE WHEN transaction_id IS NULL THEN 1 ELSE purchase_events END AS purchase_events,
    user_pseudo_id,
    ga_session_id,
    user_pseudo_id || '-' || ga_session_id                       AS session_id,
    order_ts,
    order_date,
    revenue_usd,
    revenue_usd = 0                                              AS is_zero_value,
    items,
    device_category,
    country
FROM ranked
WHERE transaction_id IS NULL OR rn = 1;
