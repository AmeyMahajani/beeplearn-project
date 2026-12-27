-- Custom singular test: validate SCD Type 2 invariants on dim_market.
-- Checks:
--   1. valid_to is never earlier than valid_from
--   2. Every market_nk has exactly 1 row with is_current = true
--   3. No overlapping date intervals exist for the same market_nk

with bad_bounds as (
    select
        'invalid_date_bounds' as issue,
        market_nk,
        cast(valid_from as varchar) as detail
    from {{ ref('dim_market') }}
    where valid_to is not null
      and valid_to < valid_from
),

bad_current_count as (
    select
        'bad_current_flag_count' as issue,
        market_nk,
        cast(sum(case when is_current then 1 else 0 end) as varchar) as detail
    from {{ ref('dim_market') }}
    group by market_nk
    having sum(case when is_current then 1 else 0 end) != 1
),

overlapping_ranges as (
    select
        'overlapping_intervals' as issue,
        a.market_nk,
        concat(cast(a.valid_from as varchar), '..', coalesce(cast(a.valid_to as varchar), 'OPEN')) as detail
    from {{ ref('dim_market') }} a
    inner join {{ ref('dim_market') }} b
        on a.market_nk = b.market_nk
        and a.version_num < b.version_num
        and coalesce(a.valid_to, date '9999-12-31') >= b.valid_from
)

select * from bad_bounds
union all
select * from bad_current_count
union all
select * from overlapping_ranges
