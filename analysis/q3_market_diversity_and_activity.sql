-- Q3: Which APMC markets have the broadest commodity diversity, how many changed SCD2 activity tier
--     during 2012, and which markets report the highest share of zero-arrival records?

with market_scd_summary as (
    select
        market_nk,
        max(version_num) as scd2_versions,
        min(case when version_num = 1 then activity_tier end) as starting_tier,
        max(case when is_current then activity_tier end) as current_tier
    from main_marts.dim_market
    group by market_nk
),

market_fact_stats as (
    select
        dm.market_nk,
        dm.district_name,
        count(distinct f.commodity_sk) as distinct_commodities_2012,
        count(distinct f.date_sk) as reporting_months,
        count(*) as total_records,
        sum(case when f.is_zero_arrival then 1 else 0 end) as zero_arrival_records,
        round(100.0 * sum(case when f.is_zero_arrival then 1 else 0 end) / count(*), 2) as zero_arrival_pct,
        round(sum(case when f.unit_of_measure = 'Quintal' then f.arrival_qty else 0 end), 2) as total_quintals
    from main_marts.fct_market_arrivals f
    inner join main_marts.dim_market dm on f.market_sk = dm.market_sk
    group by dm.market_nk, dm.district_name
)

select
    ms.market_nk as market_name,
    mf.district_name,
    mf.distinct_commodities_2012,
    mf.reporting_months,
    mf.total_records,
    mf.zero_arrival_records,
    mf.zero_arrival_pct,
    mf.total_quintals,
    ms.starting_tier,
    ms.current_tier,
    ms.scd2_versions
from market_fact_stats mf
inner join market_scd_summary ms on mf.market_nk = ms.market_nk
order by mf.distinct_commodities_2012 desc, mf.total_quintals desc;
