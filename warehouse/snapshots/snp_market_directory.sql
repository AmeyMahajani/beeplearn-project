{% snapshot snp_market_directory %}

{{
    config(
      target_schema='snapshots',
      unique_key='market_nk',
      strategy='check',
      check_cols=['district_name', 'taluk_name', 'address', 'telephone'],
      invalidate_hard_deletes=True
    )
}}

select distinct
    market_name as market_nk,
    market_name,
    district_name,
    taluk_name,
    address,
    telephone
from {{ ref('stg_market_arrivals') }}

{% endsnapshot %}
