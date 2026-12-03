"""Phase 4: multi-touch attribution and reconciliation.

Usage:  .venv/Scripts/python pipeline/attribution.py      (run after pipeline/build.py)

Reads the DuckDB warehouse and writes:
  fct_attribution_credit   order x touchpoint x model -> credit (sums to 1 per order per model)
  mart_attribution_summary model x campaign: credited orders/revenue next to spend and platform claims
  mart_channel_assists     how often each channel assists vs closes
  mart_markov_removal      Markov removal effect per channel
...exported to data/processed/*.parquet, plus docs/attribution_findings.md.

Journey rules
  * A journey is the user's sessions since their previous order (or first visit).
  * Converting journeys keep only touches within 30 days before the order (lookback).
  * Direct and Unassigned touches are ignored when the journey has any other touch
    ("non-direct" rule, as GA4 does); journeys with only Direct/Unassigned touches credit those.
  * Touch channel/campaign = the session's OWN source (no carry-over); carry-over is what
    attribution models replace.

Models
  last_click     100% to the last touch
  first_click    100% to the first touch
  linear         equal split
  position_based 40% first / 40% last / 20% shared by the middle (50/50 for two touches)
  markov         first-order Markov chain over ALL journeys (converting and not). Each channel's
                 removal effect = drop in conversion probability when the channel is removed.
                 Each order's credit is split across its touches in proportion to their channel's
                 removal effect, so credit is also available per campaign.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOOKBACK_DAYS = 30
WEAK = {"Direct", "Unassigned"}
MODELS = ["last_click", "first_click", "linear", "position_based", "markov"]
MODEL_LABELS = {"last_click": "Last click", "first_click": "First click", "linear": "Linear",
                "position_based": "Position-based (40/20/40)", "markov": "Data-driven (Markov)"}


# ---------------------------------------------------------------------------
def load(con):
    s = con.execute("""
        SELECT session_id, user_pseudo_id, session_start_ts AS ts, date, session_channel AS channel,
               session_campaign_key AS campaign_key, orders
        FROM fct_sessions ORDER BY user_pseudo_id, session_start_ts""").df()
    o = con.execute("""
        SELECT order_id, user_pseudo_id, session_id, order_ts, date AS order_date, revenue_usd
        FROM fct_orders""").df()
    # Journey index: increments on the session AFTER a session containing an order
    has_order = (s.orders > 0).astype(int)
    s["journey"] = has_order.groupby(s.user_pseudo_id).cumsum() - has_order
    s["converts"] = s.orders > 0
    return s, o


# ---------------------------------------------------------------------------
def build_touches(s, o):
    """One row per (order, touch) after lookback and non-direct rules."""
    s_ord = s[["session_id", "user_pseudo_id", "journey"]]
    o = o.merge(s_ord, on=["session_id", "user_pseudo_id"], how="left")
    t = o[["order_id", "user_pseudo_id", "journey", "order_ts", "order_date", "revenue_usd"]].merge(
        s[["user_pseudo_id", "journey", "session_id", "ts", "date", "channel", "campaign_key"]],
        on=["user_pseudo_id", "journey"])
    t = t[(t.ts <= t.order_ts) & (t.order_ts - t.ts <= pd.Timedelta(days=LOOKBACK_DAYS))]
    # purchase session always counts even if it started after order_ts rounding
    t["is_weak"] = t.channel.isin(WEAK)
    has_strong = (~t.is_weak).groupby(t.order_id).transform("any")
    t = t[~(has_strong & t.is_weak)].sort_values(["order_id", "ts"]).copy()
    t["pos"] = t.groupby("order_id").cumcount()
    t["n"] = t.groupby("order_id").order_id.transform("size")
    missing = set(o.order_id) - set(t.order_id)
    if missing:
        # orders whose purchase session falls outside the rules: credit the purchase session itself
        extra = o[o.order_id.isin(missing)].merge(
            s[["session_id", "ts", "date", "channel", "campaign_key"]], on="session_id")
        extra = extra.assign(pos=0, n=1, is_weak=extra.channel.isin(WEAK))
        t = pd.concat([t, extra[t.columns]], ignore_index=True)
    return t


# ---------------------------------------------------------------------------
def markov_removal(s, t):
    """Removal effects from a first-order Markov chain over all journeys."""
    # Converting journeys: use the lookback-filtered touches (one path per journey)
    conv = (t.drop_duplicates(["user_pseudo_id", "journey", "session_id"])
              .sort_values(["user_pseudo_id", "journey", "ts"])[["user_pseudo_id", "journey", "channel"]])
    conv_keys = conv[["user_pseudo_id", "journey"]].drop_duplicates()
    conv = conv.assign(end="(conversion)")
    # Non-converting journeys: all sessions of journeys with no order
    jconv = s.groupby(["user_pseudo_id", "journey"]).converts.any().rename("jc").reset_index()
    nc = s.merge(jconv, on=["user_pseudo_id", "journey"])
    nc = nc[~nc.jc][["user_pseudo_id", "journey", "channel"]].assign(end="(null)")
    paths = pd.concat([conv, nc], ignore_index=True)
    paths["jid"] = paths.groupby(["user_pseudo_id", "journey", "end"], sort=False).ngroup()
    # collapse consecutive repeats of the same channel
    prev = paths.groupby("jid").channel.shift()
    paths = paths[paths.channel != prev]
    paths["next"] = paths.groupby("jid").channel.shift(-1)
    paths["next"] = paths["next"].fillna(paths["end"])
    starts = paths.groupby("jid").head(1).assign(frm="(start)", next=lambda d: d.channel)[["frm", "next"]]
    trans = pd.concat([starts, paths.rename(columns={"channel": "frm"})[["frm", "next"]]])
    counts = trans.value_counts().rename("n").reset_index()

    channels = sorted(set(paths.channel))
    transient = ["(start)"] + channels
    idx = {c: i for i, c in enumerate(transient)}
    Q = np.zeros((len(transient), len(transient)))
    R = np.zeros((len(transient), 2))          # [conversion, null]
    for frm, nxt, n in counts.itertuples(index=False):
        if nxt == "(conversion)":
            R[idx[frm], 0] += n
        elif nxt == "(null)":
            R[idx[frm], 1] += n
        else:
            Q[idx[frm], idx[nxt]] += n
    tot = Q.sum(1) + R.sum(1)
    Q, R = Q / tot[:, None], R / tot[:, None]

    def p_conv(Qm, Rm):
        B = np.linalg.solve(np.eye(len(Qm)) - Qm, Rm)
        return B[0, 0]

    base = p_conv(Q, R)
    rows = []
    for c in channels:
        k = idx[c]
        Q2, R2 = Q.copy(), R.copy()
        R2[:, 1] += Q2[:, k]                    # anything that would go to c is lost
        Q2[:, k] = 0
        rows.append((c, 1 - p_conv(Q2, R2) / base))
    re = pd.DataFrame(rows, columns=["channel", "removal_effect"])
    re["markov_share"] = re.removal_effect / re.removal_effect.sum()
    meta = dict(base_conversion_prob=base, journeys=int(paths.jid.nunique()),
                converting_journeys=len(conv_keys))
    return re.sort_values("removal_effect", ascending=False), meta


# ---------------------------------------------------------------------------
def credit(t, re):
    t = t.copy()
    last, first = t.pos == t.n - 1, t.pos == 0
    t["last_click"] = last.astype(float)
    t["first_click"] = first.astype(float)
    t["linear"] = 1.0 / t.n
    mid = 0.2 / (t.n - 2).clip(lower=1)
    t["position_based"] = np.select(
        [t.n == 1, t.n == 2, first | last], [1.0, 0.5, 0.4], default=mid)
    w = t.channel.map(re.set_index("channel").removal_effect).fillna(0).clip(lower=0)
    wsum = w.groupby(t.order_id).transform("sum")
    t["markov"] = np.where(wsum > 0, w / wsum.replace(0, np.nan), 1.0 / t.n)
    long = t.melt(id_vars=["order_id", "order_date", "revenue_usd", "session_id", "date", "channel",
                           "campaign_key", "pos", "n"], value_vars=MODELS, var_name="model", value_name="credit")
    long = long[long.credit > 0].copy()
    long["revenue_credit"] = long.credit * long.revenue_usd
    long["model_label"] = long.model.map(MODEL_LABELS)
    long = long.rename(columns={"session_id": "touch_session_id", "date": "touch_date",
                                "pos": "touch_position", "n": "journey_touches", "order_date": "date"})
    return long[["order_id", "date", "model", "model_label", "touch_session_id", "touch_date", "touch_position",
                 "journey_touches", "channel", "campaign_key", "credit", "revenue_credit"]]


def assists(t):
    a = t.assign(is_last=t.pos == t.n - 1, is_first=t.pos == 0)
    g = a.groupby("channel").agg(
        orders_touched=("order_id", "nunique"),
        last_touch_orders=("is_last", "sum"),
        first_touch_orders=("is_first", "sum"))
    assisted = a[~a.is_last].groupby("channel").order_id.nunique()
    g["assisted_orders"] = assisted.reindex(g.index).fillna(0).astype(int)
    g["assist_ratio"] = g.assisted_orders / g.last_touch_orders.replace(0, np.nan)
    return g.reset_index().sort_values("orders_touched", ascending=False)


# ---------------------------------------------------------------------------
def main():
    os.chdir(ROOT)
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"))
    s, o = load(con)
    t = build_touches(s, o)
    re, meta = markov_removal(s, t)
    cred = credit(t, re)
    ast = assists(t)

    # Checks: every order gets exactly 1.0 credit per model
    chk = cred.groupby(["model", "order_id"]).credit.sum()
    bad = (chk.sub(1).abs() > 1e-9).sum()
    n_orders = cred.groupby("model").order_id.nunique()
    assert bad == 0, f"{bad} order/model credit sums != 1"
    assert (n_orders == len(o)).all(), n_orders

    con.register("cred_df", cred)
    con.register("re_df", re)
    con.register("ast_df", ast)
    con.execute("CREATE OR REPLACE TABLE fct_attribution_credit AS SELECT * FROM cred_df")
    con.execute("CREATE OR REPLACE TABLE mart_markov_removal AS SELECT * FROM re_df")
    con.execute("CREATE OR REPLACE TABLE mart_channel_assists AS SELECT * FROM ast_df")
    con.execute("""
        CREATE OR REPLACE TABLE mart_attribution_summary AS
        WITH m AS (SELECT DISTINCT model, model_label FROM fct_attribution_credit),
        cr AS (SELECT model, campaign_key, channel, sum(credit) AS credited_orders,
                      sum(revenue_credit) AS credited_revenue
               FROM fct_attribution_credit GROUP BY ALL),
        ads AS (SELECT campaign_key, sum(spend) AS spend, sum(clicks) AS clicks,
                       sum(platform_conversions) AS platform_conversions,
                       sum(platform_conv_value) AS platform_conv_value
                FROM fct_ad_daily GROUP BY ALL),
        keys AS (SELECT DISTINCT campaign_key, channel FROM cr
                 UNION SELECT campaign_key, channel FROM dim_campaign WHERE campaign_key > 0)
        SELECT m.model, m.model_label, k.campaign_key, k.channel,
               coalesce(cr.credited_orders, 0)  AS credited_orders,
               coalesce(cr.credited_revenue, 0) AS credited_revenue,
               coalesce(ads.spend, 0)           AS spend,
               coalesce(ads.platform_conversions, 0) AS platform_conversions,
               coalesce(ads.platform_conv_value, 0)  AS platform_conv_value
        FROM m CROSS JOIN keys k
        LEFT JOIN cr  ON cr.model = m.model AND cr.campaign_key = k.campaign_key AND cr.channel = k.channel
        LEFT JOIN ads ON ads.campaign_key = k.campaign_key AND k.channel = (SELECT channel FROM dim_campaign d WHERE d.campaign_key = k.campaign_key)
    """)
    # small dimension for the model slicer in Power BI (sorted, Markov as the default view)
    dim_model = pd.DataFrame({"model": MODELS, "model_label": [MODEL_LABELS[m] for m in MODELS],
                              "sort_order": range(1, len(MODELS) + 1),
                              "is_default": [m == "markov" for m in MODELS]})
    con.register("dim_model_df", dim_model)
    con.execute("CREATE OR REPLACE TABLE dim_model AS SELECT * FROM dim_model_df")
    out = ROOT / "data" / "processed"
    for tname in ["dim_model", "fct_attribution_credit", "mart_attribution_summary", "mart_channel_assists",
                  "mart_markov_removal"]:
        con.execute(f"COPY {tname} TO '{(out / tname).as_posix()}.parquet' (FORMAT parquet)")

    write_findings(con, re, meta, ast, t)
    con.close()


# ---------------------------------------------------------------------------
def write_findings(con, re, meta, ast, t):
    L = ["# Phase 4: Reconciliation & Attribution Findings\n",
         "Generated by `pipeline/attribution.py`. Orders are the store's real (deduplicated) orders; "
         "spend and platform claims come from the ad-platform exports.\n"]

    # 1. Reconciliation by platform
    plat = con.execute("""
        WITH ads AS (
            SELECT d.platform_label AS platform, sum(spend) AS spend,
                   sum(platform_conversions) AS claimed_orders, sum(platform_conv_value) AS claimed_revenue
            FROM fct_ad_daily a JOIN dim_campaign d USING (campaign_key) GROUP BY 1),
        cr AS (
            SELECT d.platform_label AS platform,
                   sum(credit) FILTER (WHERE model = 'last_click')         AS last_click_orders,
                   sum(credit) FILTER (WHERE model = 'markov')             AS markov_orders,
                   sum(revenue_credit) FILTER (WHERE model = 'markov')     AS markov_revenue
            FROM fct_attribution_credit c JOIN dim_campaign d USING (campaign_key)
            WHERE d.platform IN ('google', 'meta') GROUP BY 1)
        SELECT * FROM ads JOIN cr USING (platform) ORDER BY platform""").df()
    tot_orders = con.execute("SELECT count(*), sum(revenue_usd) FROM fct_orders").fetchone()
    plat["over_report_vs_markov"] = plat.claimed_orders / plat.markov_orders
    plat["claimed_ROAS"] = plat.claimed_revenue / plat.spend
    plat["markov_ROAS"] = plat.markov_revenue / plat.spend
    plat["markov_CPA"] = plat.spend / plat.markov_orders
    L += ["## 1. How much do the platforms over-report?\n",
          f"The store took **{tot_orders[0]:,} orders (${tot_orders[1]:,.0f})**. "
          f"Google and Meta together claim **{plat.claimed_orders.sum():,.0f}** orders, but the data-driven "
          f"model credits paid media with **{plat.markov_orders.sum():,.0f}**.\n",
          plat.round(2).to_markdown(index=False), ""]

    # 2. Campaign table under each model
    camp = con.execute("""
        SELECT d.platform_label AS platform, d.campaign_name AS campaign, d.tactic, s.model,
               max(s.spend) AS spend, max(s.platform_conversions) AS claimed,
               sum(s.credited_orders) AS orders, sum(s.credited_revenue) AS revenue
        FROM mart_attribution_summary s JOIN dim_campaign d USING (campaign_key)
        WHERE d.campaign_key > 0 GROUP BY ALL""").df()
    piv = camp.pivot_table(index=["platform", "campaign", "tactic", "spend", "claimed"], columns="model",
                           values="revenue", aggfunc="sum").reset_index()
    for m in MODELS:
        piv[m] = piv[m] / piv.spend
    piv = piv.rename(columns={m: f"ROAS {m}" for m in MODELS}).sort_values(["platform", "spend"], ascending=[True, False])
    claimed_roas = con.execute("""SELECT d.campaign_name, sum(platform_conv_value)/sum(spend) FROM fct_ad_daily
                                  JOIN dim_campaign d USING (campaign_key) GROUP BY 1""").df()
    piv = piv.merge(claimed_roas.rename(columns={"campaign_name": "campaign", claimed_roas.columns[1]: "ROAS claimed"}),
                    on="campaign")
    cols = ["platform", "campaign", "tactic", "spend", "ROAS claimed"] + [f"ROAS {m}" for m in MODELS]
    L += ["## 2. ROAS by campaign under each model\n",
          "Claimed = the platform's own number. The other columns credit the store's real orders.\n",
          piv[cols].round(2).to_markdown(index=False), ""]

    # 3. Channel credit by model
    ch = con.execute("""SELECT channel, model, sum(credit) AS orders FROM fct_attribution_credit GROUP BY ALL""").df()
    chp = ch.pivot_table(index="channel", columns="model", values="orders").reindex(columns=MODELS)
    chp["markov_vs_last"] = chp.markov / chp.last_click - 1
    L += ["## 3. Orders credited to each channel, by model\n",
          chp.sort_values("markov", ascending=False).round(1).to_markdown(), ""]

    # 4. Assists & Markov
    L += ["## 4. Who assists and who closes?\n",
          "`assist_ratio` = orders where the channel appeared earlier in the journey ÷ orders it closed. "
          "Above 1 means the channel mostly *opens* journeys that something else closes.\n",
          ast.round(2).to_markdown(index=False), "",
          "### Markov removal effects\n",
          f"Built from {meta['journeys']:,} journeys ({meta['converting_journeys']:,} converting); "
          f"baseline conversion probability {meta['base_conversion_prob']:.2%}. "
          "Removal effect = share of conversions lost if the channel disappeared.\n",
          re.round(4).to_markdown(index=False), ""]

    jl = t.groupby("order_id").n.first()
    L += ["## 5. Journey facts\n",
          f"- Orders with a single touch (after non-direct rule): {(jl == 1).mean():.1%}",
          f"- Average touches per order: {jl.mean():.2f}; 90th percentile: {jl.quantile(.9):.0f}", ""]
    (ROOT / "docs" / "attribution_findings.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    sys.exit(main())
