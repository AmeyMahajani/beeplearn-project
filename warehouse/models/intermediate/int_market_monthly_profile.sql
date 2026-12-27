with stg as (

    select * from {{ ref('stg_market_arrivals') }}

),

monthly_profile as (

    select
        market_name as market_nk,
        market_name,
        district_name,
        taluk_name,
        address,
        telephone,
        month_date,
        count(distinct commodity_name) as active_commodity_count,
        sum(case when is_zero_arrival then 1 else 0 end) as zero_arrival_count,
        sum(case when unit_of_measure = 'Quintal' then arrival_qty else 0 end) as quintal_arrival_qty
    from stg
    group by
        market_name,
        district_name,
        taluk_name,
        address,
        telephone,
        month_date

),

tiered as (

    select
        market_nk,
        market_name,
        district_name,
        taluk_name,
        address,
        telephone,
        month_date,
        active_commodity_count,
        zero_arrival_count,
        quintal_arrival_qty,
        case
            when active_commodity_count <= 5 then 'Small'
            when active_commodity_count <= 15 then 'Medium'
            else 'Large'
        end as activity_tier
    from monthly_profile

)

select * from tiered
