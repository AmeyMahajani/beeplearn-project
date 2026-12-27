with source as (

    select * from {{ source('raw_data_gov_in', 'raw_market_arrivals') }}

),

cleaned as (

    select
        -- Standardize text casing and strip stray source artifacts (e.g. 'Bangalore Urban•', 'MANDYA')
        case
            when upper(trim(regexp_replace(district_name, '[^A-Za-z0-9 &()./-]', '', 'g'))) = 'MANDYA'
                then 'Mandya'
            else trim(regexp_replace(district_name, '[^A-Za-z0-9 &()./-]', '', 'g'))
        end as district_name,

        trim(regexp_replace(taluk_name, '\s+', ' ', 'g')) as taluk_name,
        upper(trim(regexp_replace(market_name, '\s+', ' ', 'g'))) as market_name,
        trim(regexp_replace(address, '\s+', ' ', 'g')) as address,
        trim(regexp_replace(telephone, '\s+', '', 'g')) as telephone,
        trim(regexp_replace(commodity, '\s+', ' ', 'g')) as commodity_name,

        cast(trim(year) as integer) as arrival_year,
        trim(month) as month_short,

        case lower(trim(month))
            when 'jan' then 1
            when 'feb' then 2
            when 'mar' then 3
            when 'apr' then 4
            when 'may' then 5
            when 'jun' then 6
            when 'jul' then 7
            when 'aug' then 8
            when 'sep' then 9
            when 'oct' then 10
            when 'nov' then 11
            when 'dec' then 12
        end as month_num,

        cast(trim(arrival) as double) as arrival_qty,
        trim(unit) as unit_of_measure,

        -- Lineage columns
        _source_file,
        cast(_landing_date as date) as _landing_date,
        cast(_row_num as integer) as _row_num

    from source

),

final as (

    select
        md5(
            concat_ws(
                '|',
                market_name,
                commodity_name,
                cast(arrival_year as varchar),
                lpad(cast(month_num as varchar), 2, '0')
            )
        ) as stg_arrival_id,
        make_date(arrival_year, month_num, 1) as month_date,
        district_name,
        taluk_name,
        market_name,
        address,
        telephone,
        commodity_name,
        arrival_year,
        month_num,
        month_short,
        arrival_qty,
        unit_of_measure,
        (arrival_qty = 0) as is_zero_arrival,
        _source_file,
        _landing_date,
        _row_num
    from cleaned

)

select * from final
