"""Phase 1 - profile the raw GA4 extracts.

Usage:  python notebooks/01_profile_raw.py
Writes: docs/data_profile.md (summary) and prints the same to stdout.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
out = []


def p(line=""):
    print(line)
    out.append(line)


def md(df):
    return df.to_markdown() if hasattr(df, "to_markdown") else df.to_string()


s = pd.read_csv(RAW / "ga4_sessions.csv", dtype={"user_pseudo_id": str, "session_id": str})
pu = pd.read_csv(RAW / "ga4_purchases.csv", dtype={"user_pseudo_id": str, "transaction_id": str})

# ---------------- Sessions ----------------
p("# Raw data profile (GA4 obfuscated sample)\n")
p("## Sessions (`ga4_sessions.csv`)\n")
p(f"- Rows: **{len(s):,}**; unique session_id: {s.session_id.nunique():,}; users: {s.user_pseudo_id.nunique():,}")
p(f"- Date range: {s.session_date.min()} to {s.session_date.max()} ({s.session_date.nunique()} days)")
p(f"- Sessions with a transaction: {(s.transactions > 0).sum():,}")
p(f"- Funnel rates: viewed_item {s.viewed_item.mean():.1%}, add_to_cart {s.added_to_cart.mean():.1%}, "
  f"begin_checkout {s.began_checkout.mean():.1%}, engaged {s.is_engaged.mean():.1%}")
p("\n### Null / placeholder share by traffic field\n")
rows = []
for c in ["source", "medium", "campaign", "first_user_source", "first_user_medium", "first_user_campaign"]:
    v = s[c].fillna("NULL")
    rows.append({
        "field": c,
        "distinct": v.nunique(),
        "NULL": f"{(v == 'NULL').mean():.1%}",
        "<Other>": f"{(v == '<Other>').mean():.1%}",
        "(data deleted)": f"{(v == '(data deleted)').mean():.1%}",
    })
p(md(pd.DataFrame(rows).set_index("field")))

p("\n### Top 20 source / medium (session-level)\n")
sm = (s.assign(sm=s.source.fillna("NULL") + " / " + s.medium.fillna("NULL"))
        .groupby("sm").agg(sessions=("session_id", "size"), transactions=("transactions", "sum"))
        .sort_values("sessions", ascending=False))
sm["share"] = (sm.sessions / sm.sessions.sum()).map("{:.1%}".format)
p(md(sm.head(20)))

p("\n### Top 15 campaigns\n")
p(md(s.campaign.fillna("NULL").value_counts().head(15).to_frame("sessions")))

p("\n### Device split\n")
p(md(s.device_category.value_counts(normalize=True).map("{:.1%}".format).to_frame("share")))

daily = s.groupby("session_date").agg(sessions=("session_id", "size"), transactions=("transactions", "sum"))
p("\n### Daily sessions: peak and low days\n")
p(md(pd.concat([daily.nlargest(5, "sessions"), daily.nsmallest(3, "sessions")])))

# ---------------- Purchases ----------------
p("\n## Purchases (`ga4_purchases.csv`)\n")
blank = pu.transaction_id.isna() | pu.transaction_id.isin(["(not set)", ""])
p(f"- Purchase events: **{len(pu):,}**")
p(f"- Blank / (not set) transaction_id: {blank.sum():,} ({blank.mean():.1%}), revenue ${pu.loc[blank,'revenue_usd'].sum():,.0f}")
valid = pu[~blank]
dup = valid.duplicated("transaction_id", keep=False)
p(f"- Distinct valid transaction_id: {valid.transaction_id.nunique():,}; events in duplicated IDs: {dup.sum():,}")
p(f"- Revenue: raw events ${pu.revenue_usd.sum():,.0f}; valid-ID events ${valid.revenue_usd.sum():,.0f}; "
  f"deduped by ID ${valid.drop_duplicates('transaction_id').revenue_usd.sum():,.0f}")
p(f"- Zero / null revenue events: {(pu.revenue_usd.fillna(0) <= 0).sum():,}")
p(f"- Missing ga_session_id: {pu.ga_session_id.isna().sum():,}")
dd = valid.drop_duplicates("transaction_id")
p(f"- AOV (deduped): ${dd.revenue_usd.mean():,.2f}; median ${dd.revenue_usd.median():,.2f}; max ${dd.revenue_usd.max():,.0f}")

pm = pu.assign(month=pu.purchase_date.str[:7]).groupby("month").agg(events=("revenue_usd", "size"), revenue=("revenue_usd", "sum"))
p("\n### Purchases by month\n")
p(md(pm))

# Join check: do purchase sessions exist in the sessions table?
pu["session_id"] = pu.user_pseudo_id + "-" + pu.ga_session_id.astype("Int64").astype(str)
p(f"\n- Purchase events whose session exists in sessions table: {pu.session_id.isin(s.session_id).mean():.1%}")

# Journey depth: sessions per user, for multi-touch attribution
spu = s.groupby("user_pseudo_id").size()
p(f"- Sessions per user: mean {spu.mean():.2f}; users with 2+ sessions {(spu >= 2).mean():.1%}")
buyers = set(pu.user_pseudo_id)
spb = spu[spu.index.isin(buyers)]
p(f"- Sessions per **purchasing** user: mean {spb.mean():.2f}; 2+ sessions {(spb >= 2).mean():.1%}")

(ROOT / "docs" / "data_profile.md").write_text("\n".join(out), encoding="utf-8")
