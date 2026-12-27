# Karnataka APMC Market Arrivals Warehouse

A small dimensional data warehouse built on `data.gov.in` monthly APMC arrival data for Karnataka (2012), using DuckDB, dbt Core, and Python.

## Dataset

* Source: `data.gov.in` (Karnataka APMC commodity-wise monthly market arrivals, 2012)
* Raw file: `data/raw/2026-12-27/CommMktArrivals2012.xls` (unchanged, 3.54 MB, SHA-256 recorded in `manifest.json`)
* Coverage: 21,422 rows, Jan to Dec 2012 (12 months), 29 districts, 147 taluks, 148 APMC markets, 156 commodities
* Limitations: single calendar year of quantities only (no price columns). `address` and `telephone` do not change inside 2012, so `dim_market` tracks monthly changes in `activity_tier`, and `snp_market_directory` is set up as a dbt snapshot for future directory updates.

## Data Model

```mermaid
flowchart LR
    raw_file["data/raw/2026-12-27/\nCommMktArrivals2012.xls"] --> loader["load_raw_to_duckdb.py\nraw.raw_market_arrivals"]
    loader --> stg["stg_market_arrivals"]
    stg --> int["int_market_monthly_profile"]
    stg --> dd["dim_date"]
    stg --> dl["dim_location"]
    stg --> dc["dim_commodity"]
    stg --> snp["snp_market_directory"]
    int --> dm["dim_market (SCD2)"]
    stg --> fct["fct_market_arrivals"]
    dd --> fct
    dl --> fct
    dc --> fct
    dm --> fct
    fct --> q["analysis/*.sql & charts"]
```

```mermaid
erDiagram
    dim_date ||--o{ fct_market_arrivals : date_sk
    dim_location ||--o{ fct_market_arrivals : location_sk
    dim_commodity ||--o{ fct_market_arrivals : commodity_sk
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

### Tables and Row Counts

| Table | Type | Rows |
|---|---|---:|
| `raw.raw_market_arrivals` | raw table | 21,422 |
| `main_staging.stg_market_arrivals` | view | 21,422 |
| `main_intermediate.int_market_monthly_profile` | view | 1,732 |
| `main_marts.dim_date` | table | 12 |
| `main_marts.dim_location` | table | 147 |
| `main_marts.dim_commodity` | table | 156 |
| `main_marts.dim_market` | SCD2 table | 374 |
| `main_marts.fct_market_arrivals` | fact table | 21,422 |
| `snapshots.snp_market_directory` | dbt snapshot | 148 |

### Fact Grain

Defined at the top of [`warehouse/models/marts/fct_market_arrivals.sql`](warehouse/models/marts/fct_market_arrivals.sql):

One row per **APMC market x commodity x month** (`market_name`, `commodity_name`, `month_date`), with zero duplicate rows.

Note on units: `arrival_qty` comes in three units (`Quintal`: 19,004 rows, `Numbers`: 2,166 rows, `Thousands`: 252 rows). Queries filter to `unit_of_measure = 'Quintal'` before summing so units are never mixed.

### Cleaning Done in Staging

* Removed trailing non-ASCII bullet from `Bangalore Urban•` -> `Bangalore Urban`
* Normalized `MANDYA` -> `Mandya`
* Trimmed trailing spaces in `Commodity` (2,156 rows) and `Unit` (21,170 rows)
* Cleaned `Telephone` formatting (149 raw strings -> 148 distinct values, 1 per market)

### SCD Type 2 (`dim_market` and `snp_market_directory`)

`dim_market` uses a SQL gaps-and-islands merge over `int_market_monthly_profile` to track each market's monthly `activity_tier`:
* `Small`: 5 or fewer distinct commodities reported in a month
* `Medium`: 6 to 15 commodities
* `Large`: 16 or more commodities

Across 2012, 76 of the 148 markets changed tier at least once (374 total versions, 226 transitions, 148 rows with `is_current = true`). `fct_market_arrivals` joins point-in-time using `month_date >= valid_from and (valid_to is null or month_date <= valid_to)`.

Sample history for `BADAMI`:

| market_nk | version_num | activity_tier | valid_from | valid_to | is_current |
|---|---:|---|---|---|---|
| BADAMI | 1 | Medium | 2012-01-01 | 2012-01-31 | false |
| BADAMI | 2 | Large | 2012-02-01 | 2012-04-30 | false |
| BADAMI | 3 | Medium | 2012-05-01 | 2012-10-31 | false |
| BADAMI | 4 | Large | 2012-11-01 | 2012-11-30 | false |
| BADAMI | 5 | Medium | 2012-12-01 | NULL | true |

`warehouse/snapshots/snp_market_directory.sql` is also included (`strategy='check'`) to capture future address or telephone changes when new files land.

## Three Questions Answered

1. **Which districts and commodities bring the highest arrival volume (in Quintals)?**
   [`analysis/q1_top_districts_commodities.sql`](analysis/q1_top_districts_commodities.sql)
   Bangalore Urban leads with 23.4M quintals (24.3% of state total), mostly Onion (6.6M), Rice (6.2M), and Potato (2.9M). Shimoga (7.9M, 8.2%) and Davanagere (6.6M, 6.9%) follow, led by Maize and Paddy.

   ![Top 10 districts by arrival volume in quintals](docs/charts/q1_top_districts_quintals.png)

2. **How do arrivals vary by month and Indian cropping season?**
   [`analysis/q2_seasonal_trends.sql`](analysis/q2_seasonal_trends.sql)
   Rabi (Nov to Mar) totals 45.4M quintals with peaks in Dec (10.9M) and Jan (10.1M). Kharif (Jul to Oct) totals 26.5M quintals with a dip in Aug (5.8M). Zaid (Apr to Jun) totals 24.4M quintals with a peak in May (9.4M).

   ![Monthly arrivals by agricultural season](docs/charts/q2_monthly_seasonal_arrivals.png)

3. **Which markets trade the widest mix of commodities, change tier, or report zero arrivals?**
   [`analysis/q3_market_diversity_and_activity.sql`](analysis/q3_market_diversity_and_activity.sql)
   Davanagere (83 commodities), Shimoga (82), and Mysore (72) have the widest mix and stayed `Large` all year. In the top 12, C.R.Nagar (3 versions) and Tirthahalli (4 versions) moved between `Medium` and `Large`. Among markets with at least 100 rows, Belthangadi (Dakshina Kannada) had the highest zero-arrival share at 35.64% (36 of 101 rows).

   ![Top 12 markets by commodity count and SCD2 versions](docs/charts/q3_market_diversity_scd2.png)

## Tests

There are 76 dbt data tests in total:
* `unique` and `not_null` on primary keys, surrogate keys, and required fields
* `relationships` on all four fact foreign keys (`date_sk`, `location_sk`, `commodity_sk`, `market_sk`)
* `accepted_values` on `unit_of_measure`, `month_num`, `activity_tier`, and `agri_season`
* 3 custom tests in `warehouse/tests/`:
  * `assert_no_negative_arrivals.sql` (`arrival_qty >= 0`)
  * `assert_valid_scd2_dates.sql` (`valid_to >= valid_from`, no overlapping ranges, one `is_current` row per market)
  * `assert_grain_unique_fact.sql` (no duplicate `(market_sk, commodity_sk, date_sk)`)

Clean build result: `PASS=84 WARN=0 ERROR=0 SKIP=0`.

To prove the tests catch bad data, `scripts/verify_bad_row.py` inserts a row with `arrival = '-999'` and `unit = 'Litres'`, runs `dbt build`, records the failure in [`docs/bad_row_test_evidence.txt`](docs/bad_row_test_evidence.txt), removes the row, and re-runs `dbt build` to confirm it passes again.

## How to Run

Needs `uv` (https://docs.astral.sh/uv/) or Python 3.11 to 3.13. Everything runs locally on DuckDB with no credentials.

```powershell
git clone https://github.com/AmeyMahajani/beeplearn-project.git
cd beeplearn-project
uv sync --python 3.12

# Load raw file from data/raw/YYYY-MM-DD/ into DuckDB
.venv\Scripts\python scripts\load_raw_to_duckdb.py

# Build models, snapshot, and run all tests
.venv\Scripts\dbt build --project-dir warehouse --profiles-dir warehouse

# Optional: run bad-row check (fails on purpose, then restores clean state)
.venv\Scripts\python scripts\verify_bad_row.py

# Export query CSVs and rebuild charts
.venv\Scripts\python scripts\generate_charts_and_exports.py

# Build and serve dbt docs + lineage graph
.venv\Scripts\dbt docs generate --project-dir warehouse --profiles-dir warehouse
.venv\Scripts\dbt docs serve --project-dir warehouse --profiles-dir warehouse
```

On macOS/Linux, swap `.venv\Scripts\` for `.venv/bin/`.

For Looker Studio or Metabase, upload [`data/exports/bi_market_arrivals_star.csv`](data/exports/bi_market_arrivals_star.csv), which joins the fact table with all four dimensions (including the point-in-time market tier).

## Layout

```text
data/raw/2026-12-27/   raw .xls file (unchanged) + manifest.json
data/exports/          CSV outputs from the 3 queries + BI extract
scripts/               raw landing, profiling, DuckDB load, bad-row check, charts
warehouse/             dbt Core project (staging, intermediate, marts, snapshots, tests)
analysis/              3 SQL queries answering the questions above
docs/                  bad-row test output and chart PNGs
```
