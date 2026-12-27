-- Checks that fct_market_arrivals stays unique on (market_sk, commodity_sk, date_sk)
-- so an SCD2 join can never fan out rows.
select
    market_sk,
    commodity_sk,
    date_sk,
    count(*) as row_count
from {{ ref('fct_market_arrivals') }}
group by market_sk, commodity_sk, date_sk
having count(*) > 1
