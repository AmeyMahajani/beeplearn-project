-- Custom singular test: arrival quantities must never be negative.
select
    arrival_sk,
    market_sk,
    commodity_sk,
    date_sk,
    arrival_qty,
    unit_of_measure
from {{ ref('fct_market_arrivals') }}
where arrival_qty < 0
