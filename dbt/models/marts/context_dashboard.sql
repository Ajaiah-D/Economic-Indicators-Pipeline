{{
    config(
        materialized='table',
        tags=['mart', 'dashboard', 'fred', 'context']
    )
}}

-- Each reading beside the one a year earlier, matched by DATE rather than by
-- counting rows, so a month that was never published cannot shift the
-- comparison. Weekly series rarely land on the same calendar day, so the base
-- is the latest reading at or up to 6 days before the anniversary. That
-- tolerance is under a month, so monthly series still need an exact match.

with readings as (

    select *, cast(date - interval 1 year as date) as year_ago
    from {{ ref('stg_context_indicators') }}

)

select
    r.label,
    r.series_id,
    r.date,
    r.value,
    base.value as value_year_ago,
    (r.value / base.value - 1) * 100 as yoy_pct,
    current_timestamp as dbt_updated_at

from readings as r
asof left join {{ ref('stg_context_indicators') }} as prior
    on r.label = prior.label and r.year_ago >= prior.date
left join {{ ref('stg_context_indicators') }} as base
    on base.label = prior.label
    and base.date = prior.date
    and r.year_ago - prior.date <= 6
order by r.label, r.date
