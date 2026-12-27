-- Commodity dimension with standardized unit of measure and commodity group
-- Grain: 1 row per unique commodity_name (verified 1:1 with unit_of_measure)

with commodities as (

    select distinct
        commodity_name,
        unit_of_measure
    from {{ ref('stg_market_arrivals') }}

),

grouped as (

    select
        commodity_name,
        unit_of_measure,
        case
            when unit_of_measure = 'Numbers'
                and lower(commodity_name) in ('bull', 'calf', 'cow', 'goat', 'he baffalo', 'ox', 'ram', 'she baffalo', 'she goat', 'sheep')
                then 'Livestock'
            when lower(commodity_name) in (
                'bajra', 'beaten rice', 'hybrid cumbu', 'jowar', 'maize',
                'navane', 'paddy', 'ragi', 'rice', 'sajje', 'same/savi',
                't. v. cumbu', 'wheat'
            ) then 'Cereals & Millets'
            when lower(commodity_name) in (
                'alasande gram', 'arhar', 'avare', 'avaredal', 'bengal gramdal',
                'bengalgram', 'black gramdal', 'blackgram', 'bullar', 'chennangi (w)',
                'chennangidal', 'cowpea', 'green avare (w)', 'green gramdal',
                'greengram', 'horse gram', 'mataki', 'moath', 'redgram', 'tur', 'tur dal'
            ) then 'Pulses & Grams'
            when lower(commodity_name) in (
                'castor seed', 'coconut', 'copra', 'cotton seed', 'gingelly',
                'groundnut', 'groundnut seed', 'gurellu', 'hippe seed', 'honge seed',
                'linseed', 'mustard', 'neem seed', 'niger seed', 'safflower',
                'sesamum', 'soyabeen', 'sunflower', 'tender coconut'
            ) then 'Oilseeds & Coconut'
            when lower(commodity_name) in (
                'arecanut', 'betal leaves', 'black pepper', 'cashewnut', 'chilly red',
                'coriander seed', 'dry chillies', 'garlic', 'ginger', 'green ginger',
                'jaggery', 'methi seeds', 'tamarind fruit', 'tamarind seed', 'turmeric'
            ) then 'Spices & Plantation'
            when lower(commodity_name) in (
                'apple', 'banana', 'borehannu', 'chikoos (sapota)', 'citrus fruit',
                'dry grapes', 'grapes', 'guava', 'jack fruit', 'karbuja', 'mango',
                'mango (raw-ripe)', 'marasebu', 'mousambi', 'orange', 'other fruits',
                'papaya', 'pine apple', 'pomagranate', 'seethaphal', 'sweet lime',
                'water melon'
            ) then 'Fruits'
            when lower(commodity_name) in (
                'all flowers', 'crysanthamum', 'kakada', 'kanakambara', 'marygold', 'rose'
            ) then 'Flowers'
            when lower(commodity_name) in (
                'cotton', 'jute', 'lint', 'bamboo', 'wood', 'skin and hide', 'soapnut', 'antawala'
            ) then 'Fibres, Forest & Industrial'
            else 'Vegetables & Others'
        end as commodity_group
    from commodities

),

final as (

    select
        md5(commodity_name) as commodity_sk,
        commodity_name,
        unit_of_measure,
        commodity_group
    from grouped

)

select * from final
