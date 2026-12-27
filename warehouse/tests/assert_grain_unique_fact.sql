-- Custom singular test: verify fct_market_arrivals grain uniqueness
-- (1 row per market_sk x commodity_sk x date_sk — catches any SCD2 fanout).
select
    market_sk,
    commodity_sk,
    date_sk,
    count(*) as row_count
from {{ ref('fct_market_arrivals') }}
group by market_sk, commodity_sk, date_sk
having count(*) > 1
