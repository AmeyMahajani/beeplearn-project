# Karnataka APMC Commodity Market Arrivals — Dimensional Data Warehouse

A production-style dimensional data warehouse over a **real, free Indian public dataset** from [data.gov.in](https://www.data.gov.in) (*Karnataka APMC Commodity-wise Monthly Market Arrivals, 2012*), built with **DuckDB**, **dbt Core**, Python (`uv`), and reproducible data-quality verification.

---

## Key Numbers at a Glance

| Layer / Table | Type | Rows | Purpose |
|---|---|---:|---|
| `data/raw/2026-12-27/CommMktArrivals2012.xls` | Immutable raw file | 21,422 | Original `data.gov.in` bytes + SHA-256 `manifest.json` |
| `raw.raw_market_arrivals` | Raw table (VARCHAR) | 21,422 | Verbatim EL load with lineage columns |
| `main_staging.stg_market_arrivals` | dbt view | 21,422 | Trimmed, casing/artifact-cleaned, type-cast |
| `main_intermediate.int_market_monthly_profile` | dbt view | 1,732 | Monthly market commodity counts & `activity_tier` |
| `main_marts.dim_date` | Dimension table | 12 | Calendar, quarter, Indian FY & cropping season |
| `main_marts.dim_location` | Dimension table | 147 | District → Taluk hierarchy (29 districts) |
| `main_marts.dim_commodity` | Dimension table | 156 | Commodity master, 1:1 unit, & analytical group |
| `main_marts.dim_market` | **SCD Type 2 dim** | 374 | 148 markets, **226 real transitions across 76 markets** |
| `main_marts.fct_market_arrivals` | **Star fact table** | 21,422 | Point-in-time joined to SCD2 `dim_market` |
| `snapshots.snp_market_directory` | dbt snapshot | 148 | Future directory change tracking (`address`, `telephone`) |

---

## Architecture & Lineage

```mermaid
flowchart LR
    A["data.gov.in (.xls)"] --> B["data/raw/2026-12-27/\n(unchanged + SHA-256 manifest)"]
    B --> C["scripts/load_raw_to_duckdb.py\nraw.raw_market_arrivals"]
    C --> D["stg_market_arrivals\n(clean, cast, normalize)"]
    D --> E["int_market_monthly_profile\n(activity_tier per market-month)"]
    D --> F1["dim_date"]
    D --> F2["dim_location"]
    D --> F3["dim_commodity"]
    D --> S["snp_market_directory\n(dbt snapshot)"]
    E --> F4["dim_market\n(SCD Type 2)"]
    D --> G["fct_market_arrivals\n(point-in-time SCD2 join)"]
    F1 --> G
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H["analysis/*.sql\nBI CSV exports & charts"]
```

## Star Schema Diagram

```mermaid
erDiagram
    dim_date ||--o{ fct_market_arrivals : "date_sk"
    dim_location ||--o{ fct_market_arrivals : "location_sk"
    dim_commodity ||--o{ fct_market_arrivals : "commodity_sk"
    dim_market ||--o{ fct_market_arrivals : "market_sk (point-in-time)"

    fct_market_arrivals {
        string arrival_sk PK
        int date_sk FK
        string location_sk FK
        string commodity_sk FK
        string market_sk FK
        date month_date
        string unit_of_measure
        double arrival_qty
        boolean is_zero_arrival
    }

    dim_date {
        int date_sk PK
        date month_date
        int year
        int quarter
        string quarter_label
        int month_num
        string month_short
        string indian_fiscal_year
        string agri_season
    }

    dim_location {
        string location_sk PK
        string district_name
        string taluk_name
        string state_name
    }

    dim_commodity {
        string commodity_sk PK
        string commodity_name
        string unit_of_measure
        string commodity_group
    }

    dim_market {
        string market_sk PK
        string market_nk
        string market_name
        string address
        string telephone
        string activity_tier
        int version_num
        date valid_from
        date valid_to
        boolean is_current
    }
```

---

## Fact Grain & Unit Integrity Rule

Written explicitly at the top of [`warehouse/models/marts/fct_market_arrivals.sql`](warehouse/models/marts/fct_market_arrivals.sql):

> **GRAIN:** One row per **APMC Market × Commodity × Reporting Month** (`market_name × commodity_name × month_date`, 21,422 rows, zero duplicates).

> **Unit rule:** `arrival_qty` mixes three incompatible units — `Quintal` (19,004 rows), `Numbers` (2,166 rows), and `Thousands` (252 rows). All analytical queries strictly filter `unit_of_measure = 'Quintal'` before summing quantities.

### Real Data Cleaning Performed in Staging
* Stripped stray non-ASCII bullet character in `'Bangalore Urban•'` → `'Bangalore Urban'`
* Normalized uppercase `'MANDYA'` → `'Mandya'`
* Trimmed trailing whitespace on **2,156** `Commodity` rows and **21,170** `Unit` rows
* Standardized `Telephone` formatting (resolved 149 raw distinct strings → 148 clean 1:1 market numbers)

---

## SCD Type 2 Design (`dim_market` + `snp_market_directory`)

1. **Historical SCD Type 2 Dimension (`dim_market`):** Built via a deterministic **gaps-and-islands SQL merge** over real monthly 2012 market profiles (`int_market_monthly_profile`). It tracks changes in operational `activity_tier` (`Small`: ≤ 5 commodities, `Medium`: 6–15, `Large`: ≥ 16) plus `address` and `telephone`:
   * **148** unique APMC markets → **374** versioned rows (**148** with `is_current = true`)
   * **76** markets genuinely changed tier across 2012 (**226** historical transitions)
   * Every fact row joins **point-in-time** (`month_date >= valid_from AND (valid_to IS NULL OR month_date <= valid_to)`)

   Example real history (`BADAMI` APMC):

   | `market_nk` | `version_num` | `activity_tier` | `valid_from` | `valid_to` | `is_current` |
   |---|---:|---|---|---|---|
   | `BADAMI` | 1 | `Medium` | `2012-01-01` | `2012-01-31` | `false` |
   | `BADAMI` | 2 | `Large` | `2012-02-01` | `2012-04-30` | `false` |
   | `BADAMI` | 3 | `Medium` | `2012-05-01` | `2012-10-31` | `false` |
   | `BADAMI` | 4 | `Large` | `2012-11-01` | `2012-11-30` | `false` |
   | `BADAMI` | 5 | `Medium` | `2012-12-01` | `NULL` | `true` |

2. **dbt Snapshot (`snp_market_directory`):** Configured with `strategy='check'` on `address`, `telephone`, `district_name`, and `taluk_name` so future `data.gov.in` drops automatically version directory edits as well.

---

## Three Business Questions Answered

### Q1. Which Karnataka districts and commodities drive arrival volume (`Quintal`)?
*Query:* [`analysis/q1_top_districts_commodities.sql`](analysis/q1_top_districts_commodities.sql)

* **Bangalore Urban** alone accounts for **23.4M quintals (24.3%)** of Karnataka's reported Quintal volume — led by **Onion (6.6M)**, **Rice (6.2M)**, and **Potato (2.9M)**.
* **Shimoga (7.9M, 8.2%)** and **Davanagere (6.6M, 6.9%)** follow, driven heavily by **Maize** and **Paddy**.

![Top 10 Karnataka Districts by APMC Arrivals](docs/charts/q1_top_districts_quintals.png)

### Q2. How do arrivals shift by Indian agricultural season (Rabi / Zaid / Kharif)?
*Query:* [`analysis/q2_seasonal_trends.sql`](analysis/q2_seasonal_trends.sql)

* **Rabi** (Nov–Mar, 5 months): **45.4M quintals** — peaks in **Dec (10.9M)** and **Jan (10.1M)**
* **Kharif** (Jul–Oct, 4 months): **26.5M quintals** — lowest month is **Aug (5.8M)** before rising into harvest
* **Zaid** (Apr–Jun, 3 months): **24.4M quintals** — secondary peak in **May (9.4M)**

![Monthly APMC Commodity Arrivals by Cropping Season](docs/charts/q2_monthly_seasonal_arrivals.png)

### Q3. Which APMC markets have the broadest commodity diversity, tier shifts, and zero-arrival rates?
*Query:* [`analysis/q3_market_diversity_and_activity.sql`](analysis/q3_market_diversity_and_activity.sql)

* Broadest commodity mix: **Davanagere (83)**, **Shimoga (82)**, and **Mysore (72)** — all remained stably in `Large` (`1` SCD2 version).
* Among the top 12 diverse markets, **C.R.Nagar (3 SCD2 versions)** and **Tirthahalli (4 SCD2 versions)** transitioned between `Medium` and `Large` during 2012.
* Highest zero-arrival rate (≥ 100 records): **Belthangadi (Dakshina Kannada)** reported **35.64% zero-arrival records (36 / 101)**, highlighting potential off-season or reporting-gap monitoring opportunities.

![Most Diverse Karnataka APMC Markets and SCD2 Tier Changes](docs/charts/q3_market_diversity_scd2.png)

---

## Data Quality Tests & Planted Bad-Row Check

All **76 dbt data tests** cover:
* **`unique` & `not_null`** on every surrogate key, natural key, and required column
* **`relationships`** on all 4 star-schema FKs (`date_sk`, `location_sk`, `commodity_sk`, `market_sk`)
* **`accepted_values`** on `unit_of_measure`, `month_num`, `activity_tier`, and `agri_season`
* **3 custom singular SQL tests** under [`warehouse/tests/`](warehouse/tests/):
  * `assert_no_negative_arrivals.sql` — ensures `arrival_qty >= 0`
  * `assert_valid_scd2_dates.sql` — validates `valid_to >= valid_from`, no overlapping ranges, and exactly 1 `is_current = true` row per market
  * `assert_grain_unique_fact.sql` — guarantees zero fanout across `(market_sk, commodity_sk, date_sk)`

**Clean run:** `PASS=84 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=84`

**Planted bad-row verification:** Run `scripts/verify_bad_row.py` to insert a corrupt row (`arrival='-999'`, `unit='Litres'`), prove dbt catches it and halts downstream marts, capture the failure log in [`docs/bad_row_test_evidence.txt`](docs/bad_row_test_evidence.txt), restore the clean raw table, and re-verify `PASS=84`.

---

## How to Run This Project Locally (100% Free, ~1 Minute)

Prerequisites: Python `uv` (https://docs.astral.sh/uv/) or Python 3.11–3.13. Zero cloud accounts or credentials required.

```powershell
# 1. Clone and install dependencies
git clone https://github.com/AmeyMahajani/beeplearn-project.git
cd beeplearn-project
uv sync --python 3.12

# 2. Load raw dated file unchanged into DuckDB
.venv\Scripts\python scripts\load_raw_to_duckdb.py

# 3. Build staging, intermediate, star schema, SCD2 dim, snapshot & all 76 tests
.venv\Scripts\dbt build --project-dir warehouse --profiles-dir warehouse

# 4. (Optional) Prove tests catch a planted bad row and auto-restore clean state
.venv\Scripts\python scripts\verify_bad_row.py

# 5. Export BI CSVs (for Looker Studio / Metabase) and regenerate charts
.venv\Scripts\python scripts\generate_charts_and_exports.py

# 6. Generate and view interactive dbt docs & lineage DAG
.venv\Scripts\dbt docs generate --project-dir warehouse --profiles-dir warehouse
.venv\Scripts\dbt docs serve --project-dir warehouse --profiles-dir warehouse
```

*(On macOS/Linux, replace `.venv\Scripts\` with `.venv/bin/`.)*

### Optional BI Dashboard (Looker Studio / Metabase)
Upload [`data/exports/bi_market_arrivals_star.csv`](data/exports/bi_market_arrivals_star.csv) (already joined across all 4 dimensions including point-in-time `market_activity_tier_at_time`) directly into **Looker Studio** or **Metabase** for interactive filtering.

---

## Repository Structure

```text
├── data/
│   ├── raw/2026-12-27/          # Unchanged source file + SHA-256 manifest.json
│   └── exports/                 # Query outputs + BI-ready flattened star CSV
├── scripts/
│   ├── ingest_raw.py            # Lands files from data/incoming/ into dated raw folders
│   ├── profile_data.py          # Data profiling utility
│   ├── load_raw_to_duckdb.py    # EL loader into raw.raw_market_arrivals
│   ├── verify_bad_row.py        # Planted bad-row test proof script
│   └── generate_charts_and_exports.py
├── warehouse/                   # dbt Core project (DuckDB)
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── models/staging/          # sources.yml, stg_market_arrivals, schema.yml
│   ├── models/intermediate/     # int_market_monthly_profile, schema.yml
│   ├── models/marts/            # dim_date, dim_location, dim_commodity, dim_market (SCD2), fct_market_arrivals
│   ├── snapshots/               # snp_market_directory (dbt snapshot)
│   └── tests/                   # 3 custom singular SQL tests
├── analysis/                    # 3 SQL queries answering business questions
└── docs/
    ├── bad_row_test_evidence.txt
    └── charts/                  # 3 PNG charts embedded above
```

---

## Data Source Note & Limitations
* **Source:** `data.gov.in` — *Karnataka APMC Commodity-wise Monthly Market Arrivals (2012)* (`CommMktArrivals2012.xls`, 3.54 MB, 21,422 rows).
* **Single-year extract:** Covers Jan–Dec 2012 (12 months, 4× the 3-month minimum). Market `address` and `telephone` remain constant inside 2012, so `dim_market` SCD Type 2 versions real month-to-month shifts in `activity_tier`, while `snp_market_directory` is pre-wired for future multi-year directory updates.
* **No price data:** This extract tracks arrival *quantities* only, not modal/min/max prices.
