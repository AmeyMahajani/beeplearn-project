-- Date dimension covering every month in the observed calendar year(s)
-- Surrogate key: date_sk (YYYYMMDD integer for the first day of each month)

with date_bounds as (

    select
        make_date(min(arrival_year), 1, 1) as start_date,
        make_date(max(arrival_year), 12, 1) as end_date
    from {{ ref('stg_market_arrivals') }}

),

months as (

    select
        cast(unnest(generate_series(start_date, end_date, interval 1 month)) as date) as month_date
    from date_bounds

),

final as (

    select
        cast(strftime(month_date, '%Y%m%d') as integer) as date_sk,
        month_date,
        extract(year from month_date)::integer as year,
        extract(quarter from month_date)::integer as quarter,
        'Q' || extract(quarter from month_date)::varchar || ' ' || extract(year from month_date)::varchar as quarter_label,
        extract(month from month_date)::integer as month_num,
        strftime(month_date, '%B') as month_name,
        strftime(month_date, '%b') as month_short,
        day(last_day(month_date))::integer as days_in_month,
        -- Indian Financial Year runs April to March
        case
            when extract(month from month_date) >= 4
                then 'FY' || extract(year from month_date)::varchar || '-' || right((extract(year from month_date) + 1)::varchar, 2)
            else 'FY' || (extract(year from month_date) - 1)::varchar || '-' || right(extract(year from month_date)::varchar, 2)
        end as indian_fiscal_year,
        -- Major Indian agricultural cropping seasons
        case
            when extract(month from month_date) in (11, 12, 1, 2, 3) then 'Rabi'
            when extract(month from month_date) in (4, 5, 6) then 'Zaid'
            else 'Kharif'
        end as agri_season
    from months

)

select * from final
