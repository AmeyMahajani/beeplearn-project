-- Q2: How do commodity arrivals shift by month and Indian agricultural season (Rabi / Zaid / Kharif)?
-- Note: Strictly filters unit_of_measure = 'Quintal'.

select
    dd.month_num,
    dd.month_short,
    dd.month_date,
    dd.agri_season,
    dc.commodity_group,
    round(sum(f.arrival_qty), 2) as total_quintals,
    count(*) as market_commodity_records
from main_marts.fct_market_arrivals f
inner join main_marts.dim_date dd on f.date_sk = dd.date_sk
inner join main_marts.dim_commodity dc on f.commodity_sk = dc.commodity_sk
where f.unit_of_measure = 'Quintal'
group by
    dd.month_num,
    dd.month_short,
    dd.month_date,
    dd.agri_season,
    dc.commodity_group
order by dd.month_num, total_quintals desc;
