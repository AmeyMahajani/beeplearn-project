-- Q1: Which Karnataka districts and commodities drive the highest arrival volume (in Quintals)?
-- Note: Strictly filters unit_of_measure = 'Quintal' to avoid mixing incompatible units.

with district_totals as (
    select
        dl.district_name,
        dc.commodity_name,
        dc.commodity_group,
        sum(f.arrival_qty) as total_quintals,
        count(distinct dm.market_nk) as reporting_markets
    from main_marts.fct_market_arrivals f
    inner join main_marts.dim_location dl on f.location_sk = dl.location_sk
    inner join main_marts.dim_commodity dc on f.commodity_sk = dc.commodity_sk
    inner join main_marts.dim_market dm on f.market_sk = dm.market_sk
    where f.unit_of_measure = 'Quintal'
    group by dl.district_name, dc.commodity_name, dc.commodity_group
),

district_rank as (
    select
        district_name,
        sum(total_quintals) as district_total_quintals,
        round(100.0 * sum(total_quintals) / sum(sum(total_quintals)) over (), 2) as pct_of_state_quintals
    from district_totals
    group by district_name
)

select
    dt.district_name,
    dt.commodity_name,
    dt.commodity_group,
    round(dt.total_quintals, 2) as total_quintals,
    dt.reporting_markets,
    round(dr.district_total_quintals, 2) as district_total_quintals,
    dr.pct_of_state_quintals
from district_totals dt
inner join district_rank dr on dt.district_name = dr.district_name
order by dt.total_quintals desc
limit 20;
