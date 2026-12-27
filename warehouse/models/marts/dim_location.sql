-- Geographic location dimension (Karnataka District -> Taluk hierarchy)
-- Grain: 1 row per unique (district_name, taluk_name)

with locations as (

    select distinct
        district_name,
        taluk_name
    from {{ ref('stg_market_arrivals') }}

),

final as (

    select
        md5(concat_ws('|', district_name, taluk_name)) as location_sk,
        district_name,
        taluk_name,
        'Karnataka' as state_name
    from locations

)

select * from final
