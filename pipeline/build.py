"""Build the DuckDB warehouse, run data tests, export marts to Parquet.

Usage:  .venv/Scripts/python pipeline/build.py
Output: data/warehouse.duckdb, data/processed/*.parquet, docs/build_report.md
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ["sql/staging", "sql/intermediate", "sql/marts"]
EXPORTS = ["dim_date", "dim_channel", "dim_campaign", "dim_ad_group",
           "fct_ad_daily", "fct_sessions", "fct_orders", "mart_campaign_daily"]


def run_sql_files(con):
    for layer in LAYERS:
        for f in sorted((ROOT / layer).glob("*.sql")):
            t = time.perf_counter()
            con.execute(f.read_text(encoding="utf-8"))
            print(f"  built {f.relative_to(ROOT).as_posix():<55} {time.perf_counter() - t:5.1f}s")


def run_tests(con):
    sql = (ROOT / "sql/tests/data_tests.sql").read_text(encoding="utf-8")
    results = []
    for stmt in [s.strip() for s in sql.split("\n;") if s.strip()]:
        name, failures = con.execute(stmt).fetchone()
        results.append((name, int(failures)))
    return results


def answer_key_check(con):
    """Validation only: how often did UTM cleaning recover the campaign that really produced a session?"""
    key = ROOT / "data/generated/_answer_key_session_campaign.csv"
    if not key.exists():
        return None
    return con.execute(f"""
        WITH k AS (SELECT session_id, CAST(campaign_id AS BIGINT) AS true_campaign, tagged = 'True' AS tagged
                   FROM read_csv('{key.as_posix()}', header = true, all_varchar = true))
        SELECT
            count(*) FILTER (WHERE tagged)                                             AS tagged_sessions,
            avg((s.session_campaign_key = k.true_campaign)::INT) FILTER (WHERE tagged) AS campaign_match_rate,
            avg((s.session_campaign_key < 0)::INT) FILTER (WHERE tagged)               AS unmapped_rate,
            count(*) FILTER (WHERE NOT tagged)                                         AS untagged_paid_clicks
        FROM k JOIN fct_sessions s USING (session_id)
    """).fetchone()


def main():
    db = ROOT / "data" / "warehouse.duckdb"
    con = duckdb.connect(str(db))
    con.execute(f"SET file_search_path = '{ROOT.as_posix()}'")
    import os
    os.chdir(ROOT)

    print("Building warehouse...")
    run_sql_files(con)

    print("\nData tests:")
    results = run_tests(con)
    for name, fails in results:
        print(f"  {'PASS' if fails == 0 else 'FAIL'}  {name}" + ("" if fails == 0 else f"  ({fails})"))
    failed = [r for r in results if r[1] != 0]

    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    for t in EXPORTS:
        con.execute(f"COPY {t} TO '{(out / t).as_posix()}.parquet' (FORMAT parquet)")
    print(f"\nExported {len(EXPORTS)} tables to data/processed/")

    # ---- build report -------------------------------------------------------
    L = ["# Build report\n", "## Data tests\n", "| Test | Result |", "|---|---|"]
    L += [f"| {n} | {'✅ pass' if f == 0 else f'❌ {f} failures'} |" for n, f in results]
    L += ["", "## Table sizes\n", "| Table | Rows |", "|---|---|"]
    L += [f"| `{t}` | {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:,} |" for t in EXPORTS]

    ch = con.execute("""
        SELECT attributed_channel, count(*) AS sessions,
               (SELECT count(*) FROM fct_orders o WHERE o.attributed_channel = s.attributed_channel) AS orders,
               (SELECT round(sum(revenue_usd)) FROM fct_orders o WHERE o.attributed_channel = s.attributed_channel) AS revenue
        FROM fct_sessions s GROUP BY 1 ORDER BY sessions DESC""").fetchall()
    L += ["", "## Channel mix (GA4 last non-direct click)\n", "| Channel | Sessions | Orders | Revenue |", "|---|---:|---:|---:|"]
    L += [f"| {c} | {s:,} | {o:,} | ${(r or 0):,.0f} |" for c, s, o, r in ch]

    ua = con.execute("""SELECT coalesce(unassigned_reason, '-'), count(*),
                               sum((attribution_rule = 'carried over')::INT)
                        FROM fct_sessions WHERE session_channel = 'Unassigned' GROUP BY 1 ORDER BY 2 DESC""").fetchall()
    L += ["", "## Unassigned sessions (before carry-over)\n", "| Reason | Sessions | Recovered by carry-over |", "|---|---:|---:|"]
    L += [f"| {r} | {n:,} | {c:,} |" for r, n, c in ua]

    ak = answer_key_check(con)
    if ak:
        L += ["", "## UTM cleaning vs answer key (validation only)\n",
              f"- Tagged paid sessions: {ak[0]:,}",
              f"- Campaign correctly recovered: **{ak[1]:.1%}**",
              f"- Left unmapped (e.g. `{{{{campaign.name}}}}` macro): {ak[2]:.1%}",
              f"- Untagged paid clicks (invisible to GA4 as paid): {ak[3]:,}"]
    report = "\n".join(L)
    (ROOT / "docs" / "build_report.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    con.close()
    if failed:
        sys.exit(f"\n{len(failed)} data test(s) failed")


if __name__ == "__main__":
    main()
