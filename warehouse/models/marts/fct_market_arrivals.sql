/*
Grain: 1 row per APMC market x commodity x month
       (natural key: market_name, commodity_name, month_date; PK: arrival_sk)

Note on units:
       arrival_qty is in unit_of_measure ('Quintal', 'Numbers', or 'Thousands').
       Filter by unit_of_measure before summing.

SCD2 join:
       Joins point-in-time to dim_market where month_date falls between
       valid_from and valid_to (or valid_to is null).
*/

with stg as (

    select * from {{ ref('stg_market_arrivals') }}

),

d_date as (

    select date_sk, month_date from {{ ref('dim_date') }}

),

d_loc as (

    select location_sk, district_name, taluk_name from {{ ref('dim_location') }}

),

d_comm as (

    select commodity_sk, commodity_name from {{ ref('dim_commodity') }}

),

d_mkt as (

    select market_sk, market_nk, valid_from, valid_to from {{ ref('dim_market') }}

),

final as (

    select
        stg.stg_arrival_id as arrival_sk,
        dd.date_sk,
        dl.location_sk,
        dc.commodity_sk,
        dm.market_sk,
        stg.month_date,
        stg.unit_of_measure,
        stg.arrival_qty,
        stg.is_zero_arrival,
        stg._source_file,
        stg._landing_date
    from stg
    inner join d_date dd
        on stg.month_date = dd.month_date
    inner join d_loc dl
        on stg.district_name = dl.district_name
        and stg.taluk_name = dl.taluk_name
    inner join d_comm dc
        on stg.commodity_name = dc.commodity_name
    inner join d_mkt dm
        on stg.market_name = dm.market_nk
        and stg.month_date >= dm.valid_from
        and (dm.valid_to is null or stg.month_date <= dm.valid_to)

)

select * from final
