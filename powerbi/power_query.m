// =====================================================================
// Power Query (M) for the Northpeak attribution report.
//
// 1. Home > Transform data > Manage Parameters > New Parameter
//      Name: DataFolder   Type: Text
//      Current value: the full path to data\processed\ WITH a trailing backslash, e.g.
//      C:\Users\<you>\Downloads\Marketing Performance & Attribution\data\processed\
// 2. For EACH table below: Home > New Source > Blank Query > Advanced Editor,
//    paste the one-line body, then rename the query to the table name exactly.
//    (Or: create one query, then duplicate it and change the file name.)
// =====================================================================

// ---- Dimensions -------------------------------------------------------
// dim_date
let Source = Parquet.Document(File.Contents(DataFolder & "dim_date.parquet")) in Source
// dim_channel
let Source = Parquet.Document(File.Contents(DataFolder & "dim_channel.parquet")) in Source
// dim_campaign
let Source = Parquet.Document(File.Contents(DataFolder & "dim_campaign.parquet")) in Source
// dim_ad_group
let Source = Parquet.Document(File.Contents(DataFolder & "dim_ad_group.parquet")) in Source
// dim_model
let Source = Parquet.Document(File.Contents(DataFolder & "dim_model.parquet")) in Source

// ---- Facts --------------------------------------------------------------
// fct_ad_daily
let Source = Parquet.Document(File.Contents(DataFolder & "fct_ad_daily.parquet")) in Source
// fct_sessions  (360k rows; drop columns you don't need to keep the file small)
let
    Source = Parquet.Document(File.Contents(DataFolder & "fct_sessions.parquet")),
    Keep = Table.SelectColumns(Source, {"session_id", "date", "is_new_user", "session_channel",
        "attributed_channel", "attributed_campaign_key", "attribution_rule", "unassigned_reason",
        "device_category", "viewed_item", "added_to_cart", "began_checkout", "orders", "revenue"})
in
    Keep
// fct_orders
let Source = Parquet.Document(File.Contents(DataFolder & "fct_orders.parquet")) in Source
// fct_attribution_credit
let Source = Parquet.Document(File.Contents(DataFolder & "fct_attribution_credit.parquet")) in Source

// ---- Marts --------------------------------------------------------------
// mart_campaign_daily
let Source = Parquet.Document(File.Contents(DataFolder & "mart_campaign_daily.parquet")) in Source
// mart_channel_assists
let Source = Parquet.Document(File.Contents(DataFolder & "mart_channel_assists.parquet")) in Source
// mart_markov_removal
let Source = Parquet.Document(File.Contents(DataFolder & "mart_markov_removal.parquet")) in Source
// mart_response_curves
let Source = Parquet.Document(File.Contents(DataFolder & "mart_response_curves.parquet")) in Source
// mart_response_curve_points
let Source = Parquet.Document(File.Contents(DataFolder & "mart_response_curve_points.parquet")) in Source
// mart_budget_scenarios
let Source = Parquet.Document(File.Contents(DataFolder & "mart_budget_scenarios.parquet")) in Source

// Note: mart_attribution_summary is not needed in Power BI; fct_attribution_credit
// plus the measures cover the same numbers with full slicing.
