"""Generate synthetic Google Ads and Meta Ads exports that line up with the
real GA4 obfuscated sample.

Usage:
    .venv/Scripts/python generator/generate_ad_data.py

Inputs  (data/raw/):        ga4_sessions.csv, ga4_purchases.csv
Outputs (data/generated/):
    google_ads_ad_group_report.csv   Google Ads UI-style export (title rows, totals row)
    meta_ads_ad_set_report.csv       Meta Ads Manager-style export
    ga4_session_utm_overrides.csv    UTM tags for the real sessions that were relabelled as paid
    _answer_key_session_campaign.csv Which campaign really produced each relabelled session
                                     (validation only: the pipeline must NOT read this)
    validation_report.md             Totals and sanity checks

How it works (details in generator/README.md):
 1. Build daily budgets per campaign/ad group (seasonality, weekdays, flights, tests).
 2. Turn budgets into impressions/clicks with CPCs that rise as spend rises.
 3. Pick real GA4 sessions whose source is hidden (obfuscated / self-referral) and
    hand them to campaigns, weighted by who each campaign realistically attracts.
 4. Compute what each platform would CLAIM: click windows, cross-platform
    double counting, view-through and engaged-view conversions.
 5. Write exports with realistic formatting and messiness.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "generated"
rng = np.random.default_rng(C.SEED)


# ---------------------------------------------------------------------------
# 1. Load real GA4 data
# ---------------------------------------------------------------------------
def load_ga4():
    s = pd.read_csv(RAW / "ga4_sessions.csv",
                    dtype={"session_id": str, "user_pseudo_id": str, "source": str, "medium": str, "campaign": str})
    s["ts"] = pd.to_datetime(s.session_start_ts.str.removesuffix(" UTC"), format="mixed")
    s["date"] = pd.to_datetime(s.session_date)
    s = s.sort_values(["user_pseudo_id", "ts"]).reset_index(drop=True)
    g = s.groupby("user_pseudo_id")
    s["session_number"] = g.cumcount() + 1
    s["prior_cart"] = (g.added_to_cart.cumsum() - s.added_to_cart) > 0
    s["prior_view"] = (g.viewed_item.cumsum() - s.viewed_item) > 0
    s["is_new"] = s.session_number == 1
    s["is_mobile"] = s.device_category.isin(["mobile", "tablet"])

    p = pd.read_csv(RAW / "ga4_purchases.csv", dtype={"transaction_id": str, "user_pseudo_id": str})
    p["ts"] = pd.to_datetime(p.purchase_ts.str.removesuffix(" UTC"), format="mixed")
    p["session_id"] = p.user_pseudo_id + "-" + p.ga_session_id.astype(str)
    p["revenue_usd"] = p.revenue_usd.fillna(0.0)
    blank = p.transaction_id.isna() | p.transaction_id.isin(["", "(not set)"])
    # Orders = valid IDs deduplicated + blank-ID events treated as separate orders
    orders = pd.concat([p[~blank].drop_duplicates("transaction_id"), p[blank]], ignore_index=True)
    orders = orders[["session_id", "user_pseudo_id", "ts", "revenue_usd"]].copy()
    orders["order_key"] = np.arange(len(orders))

    rev = orders.groupby("session_id").agg(order_count=("order_key", "size"), revenue=("revenue_usd", "sum"))
    s = s.merge(rev, left_on="session_id", right_index=True, how="left")
    s["order_count"] = s.order_count.fillna(0).astype(int)
    s["revenue"] = s.revenue.fillna(0.0)
    s["has_order"] = s.order_count > 0

    src, med = s.source.fillna(""), s.medium.fillna("")
    s["is_google_cpc"] = (src == "google") & (med == "cpc")
    s["in_pool"] = (
        ((src == "<Other>") & med.isin(["<Other>", "referral"]))
        | (src == "(data deleted)")
        | (src.isin(C.SELF_REFERRAL_DOMAINS) & (med == "referral"))
    )
    return s, orders


# ---------------------------------------------------------------------------
# 2. Budgets, CPCs, clicks, impressions
# ---------------------------------------------------------------------------
DATES = pd.date_range(C.START, C.END, freq="D")


def season_mult(d):
    m = 1.0
    for a, b, v in C.SEASON:
        if pd.Timestamp(a) <= d <= pd.Timestamp(b):
            m = v
    return m


def campaign_name_on(c, d):
    name = c["names"][0][1]
    for since, n in c["names"]:
        if d >= pd.Timestamp(since):
            name = n
    return name


def build_delivery():
    rows = []
    for c in C.CAMPAIGNS:
        raw = []
        for d in DATES:
            if c["flight"] and not (pd.Timestamp(c["flight"][0]) <= d <= pd.Timestamp(c["flight"][1])):
                raw.append(0.0)
                continue
            m = season_mult(d) * C.WEEKDAY[d.weekday()]
            for a, b, v in c["tests"]:
                if pd.Timestamp(a) <= d <= pd.Timestamp(b):
                    m *= v
            raw.append(m * rng.lognormal(0, C.DAILY_NOISE_SD))
        raw = np.array(raw)
        budget = c["share"] * C.TOTAL_SPEND * raw / raw.sum()
        for ag_id, ag_name, split, quality in c["ad_groups"]:
            b = budget * split
            typical = b[b > 0].mean()
            for d, bd in zip(DATES, b):
                if bd <= 0:
                    continue
                rel = bd / typical
                cpc = c["cpc"] * rel ** C.CPC_ELASTICITY * rng.lognormal(0, 0.06)
                clicks = max(int(rng.poisson(bd / cpc)), 1)
                impressions = int(clicks / (c["ctr"] * rng.lognormal(0, 0.10)))
                rows.append(dict(
                    date=d, platform=c["platform"], campaign_id=c["id"], campaign_type=c["type"],
                    kind=c["kind"], campaign_name=campaign_name_on(c, d),
                    ad_group_id=ag_id, ad_group_name=ag_name,
                    spend=round(bd, 2), clicks=clicks, impressions=impressions,
                    reach=int(impressions / rng.uniform(1.4, 2.6)) if c["platform"] == "meta" else None,
                    target_sessions=int(rng.binomial(clicks, c["sess_rate"])),
                    conv_bias=c["conv_bias"] * quality * rel ** (-C.CONV_DECAY),
                ))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 3. Hand real sessions to campaigns
# ---------------------------------------------------------------------------
def audience_weight(kind, f):
    """Relative likelihood that a session belongs to a campaign of this kind."""
    new, mob = f["is_new"].to_numpy(), f["is_mobile"].to_numpy()
    cart, view = f["prior_cart"].to_numpy(), f["prior_view"].to_numpy()
    returning = ~new
    if kind == "brand_search":
        w = np.where(returning, 3.0, 1.0) * np.where(mob, 0.9, 1.2)
    elif kind == "generic_search":
        w = np.where(new, 2.0, 1.0) * np.where(mob, 0.9, 1.2)
    elif kind == "shopping":
        w = np.where(f["viewed_item"].to_numpy() == 1, 2.0, 1.0) * np.where(new, 1.5, 1.0)
    elif kind == "remarketing":
        w = np.where(returning, 4.0, 0.05) * np.where(view | cart, 2.0, 1.0)
    elif kind == "awareness":
        w = np.where(new, 3.0, 0.5) * np.where(mob, 1.4, 1.0)
    elif kind == "prospecting":
        w = np.where(new, 3.0, 0.6) * np.where(mob, 3.0, 1.0)
    elif kind == "retargeting":
        w = np.where(returning, 4.0, 0.02) * np.where(cart, 3.0, 1.0) * np.where(mob, 2.5, 1.0)
    else:
        raise ValueError(kind)
    return w


def assign_sessions(sessions, delivery):
    used = np.zeros(len(sessions), dtype=bool)
    out = []
    shortfall = 0
    by_date = {d: g.index.to_numpy() for d, g in sessions.groupby("date")}
    for d, day in delivery.groupby("date"):
        idx_day = by_date.get(d, np.array([], dtype=int))
        day = day.sample(frac=1, random_state=int(rng.integers(1e9)))   # random order each day
        for _, ag in day.iterrows():
            n = ag.target_sessions
            picked = []
            # Real google/cpc sessions go to Google Search ad groups first
            if ag.platform == "google" and ag.campaign_type == "Search":
                cand = idx_day[sessions.is_google_cpc.to_numpy()[idx_day] & ~used[idx_day]]
                if len(cand):
                    f = sessions.loc[cand]
                    w = audience_weight(ag.kind, f) * np.where(f.has_order, ag.conv_bias, 1.0)
                    k = min(n, len(cand))
                    picked = list(rng.choice(cand, size=k, replace=False, p=w / w.sum()))
                    used[picked] = True
                    n -= k
            if n > 0:
                cand = idx_day[sessions.in_pool.to_numpy()[idx_day] & ~used[idx_day]]
                if len(cand):
                    f = sessions.loc[cand]
                    w = audience_weight(ag.kind, f) * np.where(f.has_order, ag.conv_bias, 1.0)
                    k = min(n, len(cand))
                    more = rng.choice(cand, size=k, replace=False, p=w / w.sum())
                    used[more] = True
                    picked += list(more)
                    n -= k
            shortfall += n
            for i in picked:
                out.append((i, ag.platform, ag.campaign_id, ag.ad_group_id, ag.campaign_name))
    a = pd.DataFrame(out, columns=["row", "platform", "campaign_id", "ad_group_id", "campaign_name_on_day"])
    a = a.join(sessions[["session_id", "user_pseudo_id", "ts", "date", "has_order", "revenue", "order_count"]], on="row")
    return a.drop(columns="row"), shortfall


# ---------------------------------------------------------------------------
# 4. UTM tags written onto the relabelled sessions
# ---------------------------------------------------------------------------
def pick(options, n):
    vals, probs = zip(*options)
    return rng.choice(vals, size=n, p=np.array(probs) / sum(probs))


def case_variant(v):
    r = rng.random()
    return v.upper() if r < 0.5 else v.title()


def build_utms(assign):
    camp = {c["id"]: c for c in C.CAMPAIGNS}
    rows = []
    for r in assign.itertuples():
        u = rng.random()
        if r.platform == "google":
            if u < C.GOOGLE_UNTAGGED_RATE:
                tagged, src, med, cmp = False, None, None, None
            else:
                tagged, src, med, cmp = True, "google", "cpc", r.campaign_name_on_day.strip()
        else:
            c = camp[r.campaign_id]
            if u < C.META_UNTAGGED_RATE:
                tagged, src, med, cmp = False, None, None, None
            elif u < C.META_UNTAGGED_RATE + C.META_REFERRAL_RATE:
                tagged, src, med, cmp = True, "m.facebook.com", "referral", "(referral)"
            else:
                tagged = True
                src, med = pick(C.META_SOURCES, 1)[0], pick(C.META_MEDIUMS, 1)[0]
                v = rng.random()
                if v < C.META_UNRESOLVED_MACRO_RATE:
                    cmp = "{{campaign.name}}"
                elif v < C.META_UNRESOLVED_MACRO_RATE + C.META_ID_AS_CAMPAIGN_RATE:
                    cmp = str(c["id"])
                else:
                    cmp = c["utm"]
        if tagged and cmp and rng.random() < C.CASE_VARIANT_RATE and cmp[0] not in "{(0123456789":
            cmp = case_variant(cmp)
        rows.append((r.session_id, tagged, src, med, cmp))
    return pd.DataFrame(rows, columns=["session_id", "tagged", "utm_source", "utm_medium", "utm_campaign"])


# ---------------------------------------------------------------------------
# 5. What the platforms CLAIM
# ---------------------------------------------------------------------------
def platform_claims(assign, orders, delivery):
    touches = assign[["user_pseudo_id", "ts", "date", "platform", "campaign_id", "ad_group_id"]]
    m = orders.merge(touches, on="user_pseudo_id", suffixes=("_order", "_touch"))
    m = m[m.ts_touch <= m.ts_order]
    lag = (m.ts_order - m.ts_touch).dt.total_seconds() / 86400

    # Google: data-driven style, credit split across all Google clicks in 30 days
    g = m[(m.platform == "google") & (lag <= C.GOOGLE_CLICK_WINDOW_DAYS)].copy()
    g["credit"] = 1.0 / g.groupby("order_key").order_key.transform("size")
    g["value"] = g.credit * g.revenue_usd
    g_claims = g.groupby(["date", "ad_group_id"]).agg(conversions=("credit", "sum"), conv_value=("value", "sum"))

    # Meta: last Meta click within 7 days gets 100%
    mm = m[(m.platform == "meta") & (lag <= C.META_CLICK_WINDOW_DAYS)].sort_values("ts_touch")
    mm = mm.groupby("order_key").tail(1).copy()
    mm["credit"] = 1.0
    mm["value"] = mm.revenue_usd * rng.uniform(0.97, 1.03, len(mm))   # pixel value noise
    meta_click_orders = set(mm.order_key)

    orders = orders.assign(date=orders.ts.dt.normalize())
    meta_del = delivery[delivery.platform == "meta"]
    ggl_del = delivery[delivery.platform == "google"]

    def spread(pool_orders, rate, deliv, weight_col="impressions"):
        """Assign a share of orders to ad groups active that day, by impressions."""
        rows = []
        for d, od in pool_orders.groupby("date"):
            dd = deliv[deliv.date == d]
            if dd.empty:
                continue
            take = od[rng.random(len(od)) < rate]
            if take.empty:
                continue
            w = dd[weight_col].to_numpy(float)
            ags = rng.choice(dd.ad_group_id.to_numpy(), size=len(take), p=w / w.sum())
            rows += [(d, ag, 1.0, v) for ag, v in zip(ags, take.revenue_usd)]
        return pd.DataFrame(rows, columns=["date", "ad_group_id", "credit", "value"])

    # Meta 1-day view-through, included in Meta's "Purchases"
    vt = spread(orders[~orders.order_key.isin(meta_click_orders)], C.META_VIEW_THROUGH_RATE, meta_del)
    meta_all = pd.concat([mm[["date", "ad_group_id", "credit", "value"]], vt])
    meta_claims = meta_all.groupby(["date", "ad_group_id"]).agg(conversions=("credit", "sum"),
                                                               conv_value=("value", "sum"))
    # YouTube engaged-view conversions, counted inside Google "Conversions"
    yt = spread(orders, C.YOUTUBE_ENGAGED_VIEW_RATE, ggl_del[ggl_del.campaign_type == "Video"])
    yt_claims = yt.groupby(["date", "ad_group_id"]).agg(conversions=("credit", "sum"), conv_value=("value", "sum"))
    g_claims = g_claims.add(yt_claims, fill_value=0)
    # Display view-through: separate column, NOT in "Conversions"
    dv = spread(orders, C.DISPLAY_VIEW_THROUGH_RATE, ggl_del[ggl_del.campaign_type == "Display"])
    dv_claims = dv.groupby(["date", "ad_group_id"]).credit.sum().rename("view_through_conv")

    claims = pd.concat([g_claims, meta_claims]).join(dv_claims, how="outer").fillna(0)
    out = delivery.merge(claims, left_on=["date", "ad_group_id"], right_index=True, how="left")
    for col in ["conversions", "conv_value", "view_through_conv"]:
        out[col] = out[col].fillna(0.0)
    return out


# ---------------------------------------------------------------------------
# 6. Write exports in each platform's format
# ---------------------------------------------------------------------------
def fmt_int(x):
    return f"{int(round(x)):,}"


def write_google(df):
    g = df[df.platform == "google"].sort_values(["date", "campaign_id", "ad_group_id"])
    rows = pd.DataFrame({
        "Day": g.date.dt.strftime("%Y-%m-%d"),
        "Campaign ID": g.campaign_id,
        "Campaign": g.campaign_name,
        "Campaign type": g.campaign_type,
        "Ad group ID": g.ad_group_id,
        "Ad group": g.ad_group_name,
        "Currency code": "USD",
        "Impr.": g.impressions.map(fmt_int),
        "Clicks": g.clicks.map(fmt_int),
        "Cost": g.spend.map(lambda x: f"{x:,.2f}"),
        "Conversions": g.conversions.map(lambda x: f"{x:,.2f}"),
        "Conv. value": g.conv_value.map(lambda x: f"{x:,.2f}"),
        "View-through conv.": g.view_through_conv.map(fmt_int),
    })
    total = {c: "--" for c in rows.columns}
    total.update({"Day": "Total: Account", "Impr.": fmt_int(g.impressions.sum()), "Clicks": fmt_int(g.clicks.sum()),
                  "Cost": f"{g.spend.sum():,.2f}", "Conversions": f"{g.conversions.sum():,.2f}",
                  "Conv. value": f"{g.conv_value.sum():,.2f}", "View-through conv.": fmt_int(g.view_through_conv.sum())})
    rows = pd.concat([rows, pd.DataFrame([total])], ignore_index=True)
    path = OUT / "google_ads_ad_group_report.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write("Ad group report\n")
        fh.write("November 1, 2020 - January 31, 2021\n")
        rows.to_csv(fh, index=False, lineterminator="\n")   # consistent LF line endings on Windows too
    return path


def write_meta(df):
    m = df[df.platform == "meta"].sort_values(["date", "campaign_id", "ad_group_id"])
    d = m.date.dt.strftime("%Y-%m-%d")
    rows = pd.DataFrame({
        "Reporting starts": d,
        "Reporting ends": d,
        "Campaign name": m.campaign_name,
        "Campaign ID": m.campaign_id.astype(str),
        "Ad set name": m.ad_group_name,
        "Ad set ID": m.ad_group_id.astype(str),
        "Impressions": m.impressions,
        "Reach": m.reach.astype(int),
        "Link clicks": m.clicks,
        "Amount spent (USD)": m.spend.round(2),
        # Meta leaves the cell empty when there are no results
        "Purchases": m.conversions.round(0).astype(int).replace(0, pd.NA),
        "Purchases conversion value": m.conv_value.round(2).where(m.conversions > 0),
        "Attribution setting": "7-day click or 1-day view",
    })
    path = OUT / "meta_ads_ad_set_report.csv"
    rows.to_csv(path, index=False, lineterminator="\n")
    return path


# ---------------------------------------------------------------------------
# 7. Validation report
# ---------------------------------------------------------------------------
def validation(sessions, orders, assign, utms, final, shortfall):
    L = ["# Generator validation report\n", f"Seed: `{C.SEED}`\n"]
    # Truth: last-click orders/revenue sitting on relabelled sessions
    truth = assign.groupby(["platform", "campaign_id"]).agg(
        sessions=("session_id", "size"), true_orders=("order_count", "sum"), true_revenue=("revenue", "sum"))
    plat = final.groupby(["platform", "campaign_id"]).agg(
        name=("campaign_name", "last"), spend=("spend", "sum"), clicks=("clicks", "sum"),
        claimed_conv=("conversions", "sum"), claimed_value=("conv_value", "sum"))
    t = plat.join(truth).fillna(0)
    t["claimed_ROAS"] = t.claimed_value / t.spend
    t["true_ROAS"] = t.true_revenue / t.spend
    t["over_report_x"] = t.claimed_conv / t.true_orders.replace(0, np.nan)
    t["true_CPA"] = t.spend / t.true_orders.replace(0, np.nan)

    month = final.assign(m=final.date.dt.strftime("%Y-%m")).pivot_table(
        index="m", columns="platform", values="spend", aggfunc="sum")
    L += ["## Spend by month\n", month.round(0).to_markdown(), ""]
    L += [f"- Total spend: **${final.spend.sum():,.0f}**",
          f"- Clicks: {final.clicks.sum():,}; sessions relabelled: {len(assign):,} "
          f"(target shortfall: {shortfall:,})",
          f"- Sessions tagged with UTMs: {utms.tagged.mean():.1%}",
          f"- Real orders in GA4: {len(orders):,}; revenue ${orders.revenue_usd.sum():,.0f}",
          f"- Orders sitting on paid sessions (last click, true): {int(assign.order_count.sum()):,} "
          f"({assign.order_count.sum() / len(orders):.1%}); revenue ${assign.revenue.sum():,.0f}",
          f"- Orders CLAIMED by platforms (sum of both): {final.conversions.sum():,.0f} "
          f"(Google {final[final.platform == 'google'].conversions.sum():,.0f}, "
          f"Meta {final[final.platform == 'meta'].conversions.sum():,.0f})",
          f"- Blended ROAS (all revenue / paid spend, MER): {orders.revenue_usd.sum() / final.spend.sum():.2f}x",
          f"- True paid last-click ROAS: {assign.revenue.sum() / final.spend.sum():.2f}x | "
          f"Claimed ROAS: {final.conv_value.sum() / final.spend.sum():.2f}x", ""]
    by_plat = t.groupby(level=0)[["spend", "claimed_conv", "true_orders", "claimed_value", "true_revenue"]].sum()
    by_plat["over_report_x"] = by_plat.claimed_conv / by_plat.true_orders
    L += ["## By platform\n", by_plat.round(2).to_markdown(), ""]
    cols = ["name", "spend", "clicks", "sessions", "claimed_conv", "true_orders", "over_report_x",
            "claimed_ROAS", "true_ROAS", "true_CPA"]
    L += ["## By campaign (true = last-click orders on relabelled sessions)\n",
          t[cols].round(2).to_markdown(), ""]
    text = "\n".join(L)
    (OUT / "validation_report.md").write_text(text, encoding="utf-8")
    print(text)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sessions, orders = load_ga4()
    print(f"Loaded {len(sessions):,} sessions, {len(orders):,} orders; "
          f"pool {sessions.in_pool.sum():,}, google/cpc {sessions.is_google_cpc.sum():,}")
    delivery = build_delivery()
    assign, shortfall = assign_sessions(sessions, delivery)
    utms = build_utms(assign)
    final = platform_claims(assign, orders, delivery)

    write_google(final)
    write_meta(final)
    utms[utms.tagged].drop(columns="tagged").to_csv(OUT / "ga4_session_utm_overrides.csv", index=False)
    key = assign[["session_id", "platform", "campaign_id", "ad_group_id"]].merge(
        utms[["session_id", "tagged"]], on="session_id")
    key.to_csv(OUT / "_answer_key_session_campaign.csv", index=False)
    validation(sessions, orders, assign, utms, final, shortfall)


if __name__ == "__main__":
    main()
