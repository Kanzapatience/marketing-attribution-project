"""Phase 5: response curves, budget optimisation and scenarios.

Usage:  .venv/Scripts/python pipeline/response_curves.py   (after build.py and attribution.py)

Model (one per campaign)
    orders_d ~ Poisson( exp(a) * spend_d^beta * demand_d^gamma )
  * orders_d : data-driven (Markov) orders credited to the campaign's touches on day d
  * spend_d  : the campaign's spend on day d
  * demand_d : store-wide demand index = 7-day centred average of orders from NON-paid
               channels, scaled to mean 1. Separates "it was Black Friday" from "we spent more".
  * beta     : spend elasticity. 1 = no diminishing returns; 0.5 = doubling spend gives
               +41% orders. Marginal ROAS = beta x average ROAS.

Daily orders per campaign are small and spend mostly moves with the season, so beta is
weakly identified from 92 days. Estimates are therefore shrunk toward a prior
(beta ~ Normal(0.5, 0.2), gamma ~ Normal(1, 0.5)): maximum a posteriori (MAP) with
standard errors from the Hessian. With the prior written down, the shrinkage can be checked.

Scaling every day's spend by m gives orders(m) = orders_now * m^beta, the formula used in
the Power BI simulator.

Outputs (DuckDB + data/processed/*.parquet):
  mart_response_curves        one row per campaign: beta, current & marginal ROAS, verdict
  mart_response_curve_points  campaign x spend multiplier (0-250%), for curve charts
  mart_budget_scenarios       scenario x campaign: spend, predicted orders & revenue
  docs/budget_findings.md
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
MODEL = "markov"
PRIOR_BETA = (0.5, 0.2)
PRIOR_GAMMA = (1.0, 0.5)
MAX_MULT = 2.0          # default: optimiser may at most double a campaign (no wild extrapolation)
# Real-world ceilings that a curve fitted on 92 days cannot see:
TACTIC_MAX_MULT = {
    "Brand Search": 1.15,      # capped by how many people search the brand (impression share ~90%+)
    "Retargeting": 1.5,        # capped by audience size; frequency fatigue beyond that
    "Promo / Seasonal": 1.5,   # limited by promo window and discount stock
}
GROSS_MARGIN = 0.50     # assumption: product gross margin. Break-even ROAS = 1 / margin = 2.0
CONTROL_CAMPAIGN = 23846719020210002   # Meta LAL prospecting: similar audience, no budget change in Jan
TEST_CAMPAIGN = 23846719020210001
TEST_START = pd.Timestamp("2021-01-11")


# ---------------------------------------------------------------------------
def load(con):
    daily = con.execute(f"""
        WITH sp AS (SELECT date, campaign_key, sum(spend) AS spend FROM fct_ad_daily GROUP BY ALL),
        cr AS (SELECT touch_date AS date, campaign_key, sum(credit) AS orders, sum(revenue_credit) AS revenue
               FROM fct_attribution_credit WHERE model = '{MODEL}' GROUP BY ALL)
        SELECT sp.date, sp.campaign_key, sp.spend, coalesce(cr.orders, 0) AS orders,
               coalesce(cr.revenue, 0) AS revenue
        FROM sp LEFT JOIN cr USING (date, campaign_key)
        WHERE sp.spend > 0 ORDER BY campaign_key, date""").df()
    demand = con.execute("""
        SELECT d.date, count(o.order_id) AS n
        FROM dim_date d LEFT JOIN fct_orders o
          ON o.date = d.date AND o.attributed_channel IN
             (SELECT channel FROM dim_channel WHERE NOT is_paid)
        GROUP BY 1 ORDER BY 1""").df()
    demand["demand"] = demand.n.rolling(7, center=True, min_periods=1).mean()
    demand["demand"] /= demand.demand.mean()
    camps = con.execute("""SELECT campaign_key, campaign_name, platform_label, channel, tactic
                           FROM dim_campaign WHERE campaign_key > 0""").df()
    return daily.merge(demand[["date", "demand"]], on="date"), camps, demand


# ---------------------------------------------------------------------------
def fit(df):
    """MAP Poisson regression; returns (a, beta, gamma, se_beta)."""
    x1 = np.log(df.spend.to_numpy() / df.spend.mean())       # centred: a = log orders at mean spend
    x2 = np.log(df.demand.to_numpy())
    y = df.orders.to_numpy()

    def nlp(p):
        a, b, g = p
        eta = a + b * x1 + g * x2
        ll = (y * eta - np.exp(eta)).sum()
        prior = ((b - PRIOR_BETA[0]) / PRIOR_BETA[1]) ** 2 / 2 + ((g - PRIOR_GAMMA[0]) / PRIOR_GAMMA[1]) ** 2 / 2
        return -ll + prior

    a0 = np.log(max(y.mean(), 1e-3))
    res = minimize(nlp, x0=[a0, PRIOR_BETA[0], 1.0], method="L-BFGS-B",
                   bounds=[(None, None), (0.05, 1.2), (-1.0, 3.0)])
    a, b, g = res.x
    # Hessian (analytic) for standard errors
    eta = a + b * x1 + g * x2
    mu = np.exp(eta)
    X = np.column_stack([np.ones_like(x1), x1, x2])
    H = X.T @ (X * mu[:, None])
    H[1, 1] += 1 / PRIOR_BETA[1] ** 2
    H[2, 2] += 1 / PRIOR_GAMMA[1] ** 2
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return a, b, g, se[1], df.spend.mean()


def predict(params, spend, demand):
    a, b, g, _, mean_spend = params
    return np.exp(a + b * np.log(spend / mean_spend) + g * np.log(demand))


# ---------------------------------------------------------------------------
def holdout_test(daily):
    """Fit Meta Broad on days before the +50% budget test, predict the test period."""
    d = daily[daily.campaign_key == TEST_CAMPAIGN]
    pre, test = d[d.date < TEST_START], d[d.date >= TEST_START]
    p = fit(pre)
    pred = predict(p, test.spend.to_numpy(), test.demand.to_numpy()).sum()
    # naive "no diminishing returns" forecast: orders scale 1:1 with spend (beta = 1)
    p_lin = (p[0], 1.0, p[2], 0, p[4])
    pred_lin = predict(p_lin, test.spend.to_numpy(), test.demand.to_numpy()).sum()
    jan_pre = d[(d.date >= "2021-01-01") & (d.date < TEST_START)]
    # Difference-in-differences vs a control campaign with flat budget (Jan 1-10 vs Jan 11-31)
    c = daily[daily.campaign_key == CONTROL_CAMPAIGN]
    c_pre = c[(c.date >= "2021-01-01") & (c.date < TEST_START)]
    c_test = c[c.date >= TEST_START]
    t_lift = test.orders.mean() / jan_pre.orders.mean()
    c_lift = c_test.orders.mean() / c_pre.orders.mean()
    s_lift_t = test.spend.mean() / jan_pre.spend.mean()
    s_lift_c = c_test.spend.mean() / c_pre.spend.mean()
    did_beta = np.log(t_lift / c_lift) / np.log(s_lift_t / s_lift_c)
    counts = dict(t_pre=jan_pre.orders.sum(), t_test=test.orders.sum(), c_pre=c_pre.orders.sum(),
                  c_test=c_test.orders.sum(), pre_days=len(jan_pre), test_days=len(test))
    return dict(**counts, beta_pre=p[1], actual=test.orders.sum(), predicted=pred, predicted_linear=pred_lin,
                spend_lift=s_lift_t - 1, test_order_lift=t_lift - 1, control_order_lift=c_lift - 1,
                control_spend_lift=s_lift_c - 1, did_beta=did_beta)


# ---------------------------------------------------------------------------
def optimise(cur, total, min_mult=None):
    """Maximise predicted revenue for a fixed total budget. revenue_i(s) = R_i * (s/S_i)^beta_i."""
    S, R, B = cur.spend.to_numpy(), cur.revenue.to_numpy(), cur.beta.to_numpy()
    lo = np.zeros_like(S) if min_mult is None else S * min_mult
    hi = S * cur.max_multiplier.to_numpy()

    def neg_rev(s):
        return -(R * (np.maximum(s, 1e-9) / S) ** B).sum()

    res = minimize(neg_rev, x0=np.clip(S * total / S.sum(), lo, hi), method="SLSQP",
                   bounds=list(zip(lo, hi)), constraints=[{"type": "eq", "fun": lambda s: s.sum() - total}],
                   options={"maxiter": 500, "ftol": 1e-10})
    return res.x


def scenario_rows(name, desc, cur, spend):
    m = spend / cur.spend.to_numpy()
    orders = cur.orders.to_numpy() * np.power(m, cur.beta.to_numpy())
    revenue = cur.revenue.to_numpy() * np.power(m, cur.beta.to_numpy())
    return pd.DataFrame({"scenario": name, "scenario_description": desc, "campaign_key": cur.campaign_key,
                         "spend": spend, "spend_change": spend - cur.spend.to_numpy(),
                         "predicted_orders": orders, "predicted_revenue": revenue})


# ---------------------------------------------------------------------------
def main():
    os.chdir(ROOT)
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"))
    daily, camps, demand = load(con)

    rows = []
    for key, d in daily.groupby("campaign_key"):
        a, b, g, se, ms = fit(d)
        rows.append(dict(campaign_key=key, beta=b, beta_se=se, gamma=g, active_days=len(d),
                         spend=d.spend.sum(), orders=d.orders.sum(), revenue=d.revenue.sum()))
    cur = camps.merge(pd.DataFrame(rows), on="campaign_key")
    cur["aov"] = cur.revenue / cur.orders.replace(0, np.nan)
    cur["roas"] = cur.revenue / cur.spend
    cur["cpa"] = cur.spend / cur.orders.replace(0, np.nan)
    cur["marginal_roas"] = cur.beta * cur.roas            # revenue from the next $1
    cur["marginal_cpa"] = cur.cpa / cur.beta
    be = 1 / GROSS_MARGIN                                 # break-even ROAS
    cur["contribution_profit"] = cur.revenue * GROSS_MARGIN - cur.spend
    cur["verdict"] = np.select(
        [cur.marginal_roas >= be, cur.roas >= be, cur.roas >= 1.0],
        ["Scale", "Hold", "Reduce"], default="Cut")
    cur["max_multiplier"] = cur.tactic.map(TACTIC_MAX_MULT).fillna(MAX_MULT)
    # 4 budget groups -> 4 sliders in the Power BI simulator
    cur["budget_group"] = cur.tactic.map({
        "Brand Search": "Search & Shopping", "Non-Brand Search": "Search & Shopping", "Shopping": "Search & Shopping",
        "Retargeting": "Retargeting", "Prospecting": "Prospecting",
        "Awareness": "Awareness & Promo", "Promo / Seasonal": "Awareness & Promo"})
    # spend at which the next dollar exactly breaks even (marginal ROAS = 1 / margin), within caps
    opt_m = (cur.beta * cur.roas * GROSS_MARGIN) ** (1 / (1 - cur.beta))
    cur["profit_max_spend"] = cur.spend * opt_m.clip(upper=cur.max_multiplier)
    cur = cur.sort_values("marginal_roas", ascending=False).reset_index(drop=True)

    # curve points for charts
    mults = np.round(np.arange(0, 2.501, 0.05), 2)
    pts = []
    for r in cur.itertuples():
        for m in mults:
            pts.append(dict(campaign_key=r.campaign_key, spend_multiplier=m, spend=r.spend * m,
                            predicted_orders=r.orders * m ** r.beta, predicted_revenue=r.revenue * m ** r.beta,
                            marginal_roas=(r.beta * r.roas * m ** (r.beta - 1)) if m > 0 else None,
                            is_current=bool(m == 1.0)))
    pts = pd.DataFrame(pts)

    total = cur.spend.sum()
    losers = cur.verdict.eq("Cut").to_numpy()
    s_cut = cur.spend.to_numpy().copy()
    freed = s_cut[losers].sum()
    s_cut[losers] = 0
    # freed money goes to "Scale"/"Hold" campaigns with headroom, pro rata, respecting caps
    room = (cur.spend * cur.max_multiplier - cur.spend).where(cur.verdict.isin(["Scale", "Hold"]), 0).to_numpy()
    s_cut += freed * room / room.sum()
    scen = pd.concat([
        scenario_rows("1. Current", "Spend as it was (Nov–Jan, $45k)", cur, cur.spend.to_numpy()),
        scenario_rows("2. Cut losers", "Turn off 'Cut' campaigns; move the money to Scale/Hold campaigns with headroom",
                      cur, s_cut),
        scenario_rows("3. Optimised $45k", "Same budget, re-allocated to equalise marginal ROAS (within each campaign's cap)",
                      cur, optimise(cur, total)),
        scenario_rows("4. Optimised $50k", "Where should the next $5k go? (+$5k, optimised)", cur,
                      optimise(cur, total + 5000)),
        scenario_rows("5. Optimised $40k", "Budget cut to $40k, optimised", cur, optimise(cur, total - 5000)),
        scenario_rows("6. Profit-maximising", f"Each campaign at the spend where the next $1 breaks even "
                      f"({GROSS_MARGIN:.0%} margin)", cur, cur.profit_max_spend.to_numpy()),
    ])
    scen["predicted_contribution_profit"] = scen.predicted_revenue * GROSS_MARGIN - scen.spend

    ho = holdout_test(daily)

    con.register("cur_df", cur)
    con.register("pts_df", pts)
    con.register("scen_df", scen)
    con.execute("CREATE OR REPLACE TABLE mart_response_curves AS SELECT * FROM cur_df")
    con.execute("CREATE OR REPLACE TABLE mart_response_curve_points AS SELECT * FROM pts_df")
    con.execute("CREATE OR REPLACE TABLE mart_budget_scenarios AS SELECT * FROM scen_df")
    for t in ["mart_response_curves", "mart_response_curve_points", "mart_budget_scenarios"]:
        con.execute(f"COPY {t} TO '{(ROOT / 'data/processed' / t).as_posix()}.parquet' (FORMAT parquet)")
    con.close()
    report(cur, scen, ho)


# ---------------------------------------------------------------------------
def report(cur, scen, ho):
    L = ["# Phase 5: Response Curves & Budget Findings\n",
         f"Generated by `pipeline/response_curves.py`. Outcome = data-driven (Markov) credited orders/revenue "
         f"on the day of the ad touch. Priors: beta ~ N{PRIOR_BETA}, gamma ~ N{PRIOR_GAMMA}.\n",
         "## 1. Diminishing returns by campaign\n",
         "`beta` = spend elasticity (1 = no saturation). `marginal_roas` = revenue from the next dollar "
         f"= beta × ROAS. Assuming a **{GROSS_MARGIN:.0%} gross margin**, ad spend breaks even at ROAS "
         f"{1 / GROSS_MARGIN:.1f}. Verdict: **Scale** = the next dollar is still profitable (marginal ROAS ≥ break-even); "
         "**Hold** = profitable on average but saturated at the margin; **Reduce** = covers its ad cost but not the "
         "product cost (ROAS between 1 and break-even); **Cut** = does not even return its ad spend (ROAS < 1). "
         "`max_multiplier` = real-world ceiling (brand search volume, audience size).\n"]
    cols = ["platform_label", "campaign_name", "spend", "orders", "roas", "beta", "beta_se", "marginal_roas",
            "cpa", "contribution_profit", "profit_max_spend", "verdict", "max_multiplier"]
    L += [cur[cols].round(2).to_markdown(index=False), ""]

    L += ["## 2. Validation: the Meta Broad +50% budget test (Jan 11–31)\n",
          f"Fitted on data **before** the test only (beta = {ho['beta_pre']:.2f}), then asked to predict the test "
          f"period, when average daily spend was {ho['spend_lift']:+.0%} vs early January.\n",
          "| Forecast | Orders (Jan 11–31) |", "|---|---:|",
          f"| Actual (data-driven credit) | {ho['actual']:.1f} |",
          f"| Response-curve forecast | {ho['predicted']:.1f} |",
          f"| Naive forecast (orders grow 1:1 with spend) | {ho['predicted_linear']:.1f} |", "",
          "Both forecasts undershoot: late January was stronger for this campaign than the demand index "
          "implied, so the *level* forecast misses. The level is the hardest thing to forecast; the question that "
          "matters for budgeting is the *slope*, i.e. how much extra orders the extra spend bought. "
          "Difference-in-differences compares the test campaign before and during the test against a similar "
          "campaign whose budget did not change:\n",
          "| | Test: Meta Broad | Control: Meta LAL 1% |", "|---|---:|---:|",
          f"| Spend change (Jan 11–31 vs Jan 1–10) | {ho['spend_lift']:+.0%} | {ho['control_spend_lift']:+.0%} |",
          f"| Orders, Jan 1–10 ({ho['pre_days']} days) | {ho['t_pre']:.1f} | {ho['c_pre']:.1f} |",
          f"| Orders, Jan 11–31 ({ho['test_days']} days) | {ho['t_test']:.1f} | {ho['c_test']:.1f} |",
          f"| Orders/day change | {ho['test_order_lift']:+.0%} | {ho['control_order_lift']:+.0%} |", "",
          f"Implied spend elasticity: **{ho['did_beta']:.2f}**, which is not plausible (above 1 would mean "
          f"increasing returns). The baseline window holds only **{ho['t_pre']:.0f}** credited orders, so one or two "
          "orders swing the result. **Verdict: the test was underpowered and is inconclusive.** It confirms the "
          "direction (the test campaign grew faster than the control) but cannot size the effect.", "",
          "**What a proper test needs:** at ~1 order/day, detecting a 25% lift at 80% power takes roughly "
          "**4–6 weeks per arm** with a pre-registered control (e.g. a geo split: half the US regions get +50% "
          "budget). That is a recommendation in the client memo.", ""]

    s = scen.groupby(["scenario", "scenario_description"]).agg(
        spend=("spend", "sum"), orders=("predicted_orders", "sum"), revenue=("predicted_revenue", "sum"),
        profit=("predicted_contribution_profit", "sum")).reset_index()
    base = s.iloc[0]
    s["ROAS"] = s.revenue / s.spend
    s["revenue_vs_current"] = s.revenue - base.revenue
    s["profit_vs_current"] = s.profit - base.profit
    L += ["## 3. Budget scenarios (92-day period, paid campaigns only)\n",
          "Scenarios replay Nov–Jan with the money allocated differently: the plan for next Q4. "
          f"Profit = revenue × {GROSS_MARGIN:.0%} margin − ad spend.\n",
          s.round(1).to_markdown(index=False), "",
          "**Reading the scenarios.** With the budget fixed, re-allocating (scenario 3) is the clear win. Adding "
          "$5k on top (scenario 4) brings back less than $5k in extra revenue, so it lowers profit. Scenario 6 is a "
          "*bounding case*, not a recommendation: it maximises 92-day profit only, so it ignores the lifetime value "
          "of new customers (which prospecting brings in), leans hard on curve shapes that are partly set by the "
          "prior, and treats data-driven credit as fully incremental. The recommendation sits between "
          "scenarios 3 and 5: move money out of losers first, then trim the total budget.", ""]
    n = cur.set_index("campaign_key").campaign_name
    for sc in ["3. Optimised $45k", "6. Profit-maximising"]:
        x = scen[scen.scenario == sc].copy()
        x["campaign"] = x.campaign_key.map(n)
        x = x.sort_values("spend_change")
        L += [f"### {sc}: spend changes\n",
              x[["campaign", "spend", "spend_change", "predicted_revenue"]].round(0).to_markdown(index=False), ""]
    (ROOT / "docs" / "budget_findings.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
