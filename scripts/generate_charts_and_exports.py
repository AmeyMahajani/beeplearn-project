"""Run the 3 analysis queries, export CSVs for BI tools, and generate README charts."""

from __future__ import annotations

from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "warehouse.duckdb"
EXPORT_DIR = ROOT / "data" / "exports"
CHART_DIR = ROOT / "docs" / "charts"
ANALYSIS_DIR = ROOT / "analysis"

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "#F8FAFC",
    "axes.edgecolor": "#CBD5E1",
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.7,
    "font.family": "DejaVu Sans",
})


def main() -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        print("=== WAREHOUSE SUMMARY COUNTS ===")
        for tbl in [
            "raw.raw_market_arrivals",
            "main_staging.stg_market_arrivals",
            "main_intermediate.int_market_monthly_profile",
            "main_marts.dim_date",
            "main_marts.dim_location",
            "main_marts.dim_commodity",
            "main_marts.dim_market",
            "main_marts.fct_market_arrivals",
            "snapshots.snp_market_directory",
        ]:
            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            print(f"  {tbl:45s} : {cnt:>8,}")

        scd_stats = con.execute("""
            SELECT
                COUNT(DISTINCT market_nk) AS unique_markets,
                COUNT(*) AS total_versions,
                SUM(CASE WHEN is_current THEN 1 ELSE 0 END) AS current_rows,
                SUM(CASE WHEN version_num > 1 THEN 1 ELSE 0 END) AS historical_transitions,
                COUNT(DISTINCT CASE WHEN version_num > 1 THEN market_nk END) AS markets_with_changes
            FROM main_marts.dim_market
        """).df()
        print("\n=== SCD TYPE 2 STATS (dim_market) ===")
        print(scd_stats.to_string(index=False))

        print("\n=== SAMPLE SCD2 MARKET HISTORY (BADAMI) ===")
        sample_scd = con.execute("""
            SELECT market_nk, version_num, activity_tier, valid_from, valid_to, is_current, months_in_version
            FROM main_marts.dim_market
            WHERE market_nk = 'BADAMI'
            ORDER BY version_num
        """).df()
        print(sample_scd.to_string(index=False))

        # Run and export Q1, Q2, Q3
        q1 = con.execute((ANALYSIS_DIR / "q1_top_districts_commodities.sql").read_text(encoding="utf-8")).df()
        q2 = con.execute((ANALYSIS_DIR / "q2_seasonal_trends.sql").read_text(encoding="utf-8")).df()
        q3 = con.execute((ANALYSIS_DIR / "q3_market_diversity_and_activity.sql").read_text(encoding="utf-8")).df()

        # Also export a BI-ready flattened star-schema extract (Looker Studio / Metabase ready)
        bi_df = con.execute("""
            SELECT
                dd.month_date,
                dd.year,
                dd.quarter_label,
                dd.month_short,
                dd.agri_season,
                dl.district_name,
                dl.taluk_name,
                dm.market_name,
                dm.activity_tier AS market_activity_tier_at_time,
                dc.commodity_name,
                dc.commodity_group,
                f.unit_of_measure,
                f.arrival_qty,
                f.is_zero_arrival
            FROM main_marts.fct_market_arrivals f
            INNER JOIN main_marts.dim_date dd ON f.date_sk = dd.date_sk
            INNER JOIN main_marts.dim_location dl ON f.location_sk = dl.location_sk
            INNER JOIN main_marts.dim_commodity dc ON f.commodity_sk = dc.commodity_sk
            INNER JOIN main_marts.dim_market dm ON f.market_sk = dm.market_sk
        """).df()

        q1.to_csv(EXPORT_DIR / "q1_top_districts_commodities.csv", index=False)
        q2.to_csv(EXPORT_DIR / "q2_seasonal_trends.csv", index=False)
        q3.to_csv(EXPORT_DIR / "q3_market_diversity_and_activity.csv", index=False)
        bi_df.to_csv(EXPORT_DIR / "bi_market_arrivals_star.csv", index=False)
        print(f"\n[EXPORTED] CSVs written to {EXPORT_DIR}")

        # Print top insights for README accuracy
        print("\n=== Q1 TOP 10 DISTRICT-COMMODITY PAIRS (QUINTALS) ===")
        print(q1.head(10).to_string(index=False))

        print("\n=== Q1 TOP 10 DISTRICTS (QUINTALS) ===")
        dist_top = con.execute("""
            SELECT
                dl.district_name,
                ROUND(SUM(f.arrival_qty), 0) AS total_quintals,
                ROUND(100.0 * SUM(f.arrival_qty) / SUM(SUM(f.arrival_qty)) OVER (), 2) AS pct_share
            FROM main_marts.fct_market_arrivals f
            INNER JOIN main_marts.dim_location dl ON f.location_sk = dl.location_sk
            WHERE f.unit_of_measure = 'Quintal'
            GROUP BY dl.district_name
            ORDER BY total_quintals DESC
            LIMIT 10
        """).df()
        print(dist_top.to_string(index=False))

        print("\n=== Q2 SEASONAL TOTALS (QUINTALS) ===")
        season_tot = q2.groupby("agri_season")["total_quintals"].sum().sort_values(ascending=False)
        print(season_tot.to_string())

        print("\n=== Q3 TOP 10 MOST DIVERSE MARKETS ===")
        print(q3.head(10).to_string(index=False))

        print("\n=== Q3 MARKETS WITH HIGHEST ZERO-ARRIVAL RATE (>= 100 RECORDS) ===")
        z_top = q3[q3["total_records"] >= 100].sort_values("zero_arrival_pct", ascending=False).head(5)
        print(z_top[["market_name", "district_name", "total_records", "zero_arrival_records", "zero_arrival_pct"]].to_string(index=False))

        # --- CHART 1: Top 10 Districts by Arrival Volume (Quintals) ---
        fig, ax = plt.subplots(figsize=(9.5, 5.2))
        d_plot = dist_top.sort_values("total_quintals", ascending=True)
        bars = ax.barh(d_plot["district_name"], d_plot["total_quintals"] / 1e6, color="#0F766E")
        ax.set_xlabel("Total Arrivals (Million Quintals)")
        ax.set_title("Top 10 Karnataka Districts by APMC Arrivals (2012, Quintals)", fontsize=11.5, fontweight="bold", pad=10)
        ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1fM"))
        for bar, pct in zip(bars, d_plot["pct_share"]):
            w = bar.get_width()
            ax.text(w + 0.25, bar.get_y() + bar.get_height() / 2, f"{w:.1f}M ({pct:.1f}%)", va="center", fontsize=8.5, color="#1E293B")
        ax.set_xlim(0, d_plot["total_quintals"].max() / 1e6 * 1.24)
        ax.set_axisbelow(True)
        plt.tight_layout()
        fig.savefig(CHART_DIR / "q1_top_districts_quintals.png", dpi=150)
        plt.close(fig)

        # --- CHART 2: Monthly Arrivals by Indian Agricultural Season ---
        m_tot = q2.groupby(["month_num", "month_short", "agri_season"], as_index=False)["total_quintals"].sum().sort_values("month_num")
        season_colors = {"Rabi": "#2563EB", "Zaid": "#F59E0B", "Kharif": "#16A34A"}
        fig, ax = plt.subplots(figsize=(9.5, 5.0))
        colors = [season_colors[s] for s in m_tot["agri_season"]]
        bars = ax.bar(m_tot["month_short"], m_tot["total_quintals"] / 1e6, color=colors, edgecolor="white", linewidth=0.8)
        ax.set_ylabel("Total Arrivals (Million Quintals)")
        ax.set_title("Monthly APMC Commodity Arrivals by Cropping Season (2012)", fontsize=11.5, fontweight="bold", pad=10)
        ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1fM"))
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.35, f"{h:.1f}", ha="center", va="bottom", fontsize=8, color="#1E293B")
        from matplotlib.patches import Patch
        ax.legend(handles=[Patch(color=c, label=s) for s, c in season_colors.items()], title="Agri Season", ncol=3, loc="upper center", frameon=True)
        ax.set_ylim(0, m_tot["total_quintals"].max() / 1e6 * 1.18)
        ax.set_axisbelow(True)
        plt.tight_layout()
        fig.savefig(CHART_DIR / "q2_monthly_seasonal_arrivals.png", dpi=150)
        plt.close(fig)

        # --- CHART 3: Top 12 Markets by Commodity Diversity & SCD2 Version Count ---
        top_m = q3.head(12).sort_values("distinct_commodities_2012", ascending=True)
        fig, ax = plt.subplots(figsize=(9.5, 5.4))
        c_bars = ax.barh(
            top_m["market_name"] + " (" + top_m["district_name"] + ")",
            top_m["distinct_commodities_2012"],
            color=["#7C3AED" if v > 1 else "#0284C7" for v in top_m["scd2_versions"]],
        )
        ax.set_xlabel("Distinct Commodities Traded in 2012")
        ax.set_title("Top 12 APMC Markets by Commodity Diversity (2012)", fontsize=11.5, fontweight="bold", pad=10)
        for bar, vers in zip(c_bars, top_m["scd2_versions"]):
            w = bar.get_width()
            lbl = f"{int(w)} ({int(vers)} ver)" if int(vers) > 1 else f"{int(w)} (1 ver)"
            ax.text(w + 0.6, bar.get_y() + bar.get_height() / 2, lbl, va="center", fontsize=8, color="#1E293B")
        ax.set_xlim(0, top_m["distinct_commodities_2012"].max() * 1.24)
        ax.legend(
            handles=[
                Patch(color="#7C3AED", label="Changed activity_tier (>1 SCD2 version)"),
                Patch(color="#0284C7", label="Stable activity_tier (1 SCD2 version)"),
            ],
            loc="upper center",
            bbox_to_anchor=(0.5, -0.14),
            ncol=2,
            frameon=True,
        )
        ax.set_axisbelow(True)
        plt.tight_layout(rect=[0, 0.06, 1, 1])
        fig.savefig(CHART_DIR / "q3_market_diversity_scd2.png", dpi=150)
        plt.close(fig)
        print(f"[CHARTS] Saved 3 PNG charts to {CHART_DIR}")

    finally:
        con.close()


if __name__ == "__main__":
    main()
