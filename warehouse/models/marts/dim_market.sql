-- SCD Type 2 Dimension: APMC Market
-- Grain: 1 row per market version (market_nk x valid_from)
-- Tracks historical changes in operational activity_tier (Small / Medium / Large),
-- plus directory attributes (address, telephone), across real monthly 2012 snapshots
-- using a deterministic gaps-and-islands SQL merge.
--   * valid_from: inclusive start date of this version
--   * valid_to:   inclusive end date of this version (NULL for current version)
--   * is_current: TRUE for the latest version of each market (exactly 1 per market_nk)

with monthly as (

    select * from {{ ref('int_market_monthly_profile') }}

),

with_prev as (

    select
        market_nk,
        market_name,
        district_name,
        taluk_name,
        address,
        telephone,
        month_date,
        activity_tier,
        lag(activity_tier) over (partition by market_nk order by month_date) as prev_tier,
        lag(address) over (partition by market_nk order by month_date) as prev_address,
        lag(telephone) over (partition by market_nk order by month_date) as prev_telephone
    from monthly

),

flagged as (

    select
        *,
        case
            when prev_tier is null then 1
            when activity_tier != prev_tier then 1
            when address != prev_address then 1
            when telephone != prev_telephone then 1
            else 0
        end as is_change
    from with_prev

),

versioned as (

    select
        *,
        sum(is_change) over (
            partition by market_nk
            order by month_date
            rows between unbounded preceding and current row
        ) as version_num
    from flagged

),

collapsed as (

    select
        market_nk,
        version_num::integer as version_num,
        min(market_name) as market_name,
        min(district_name) as district_name,
        min(taluk_name) as taluk_name,
        min(address) as address,
        min(telephone) as telephone,
        min(activity_tier) as activity_tier,
        min(month_date) as valid_from,
        max(month_date) as last_observed_month,
        count(*)::integer as months_in_version
    from versioned
    group by market_nk, version_num

),

final as (

    select
        md5(concat_ws('|', market_nk, cast(valid_from as varchar))) as market_sk,
        market_nk,
        market_name,
        district_name,
        taluk_name,
        address,
        telephone,
        activity_tier,
        version_num,
        valid_from,
        cast(
            lead(valid_from) over (partition by market_nk order by version_num) - interval 1 day
            as date
        ) as valid_to,
        (lead(valid_from) over (partition by market_nk order by version_num) is null) as is_current,
        last_observed_month,
        months_in_version
    from collapsed

)

select * from final
