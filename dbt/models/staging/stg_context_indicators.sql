{{
    config(
        materialized='view',
        tags=['staging', 'fred', 'context']
    )
}}

-- Cost-of-living and jobs series, long: one row per (series, observation date).

select
    cast(label as varchar) as label,
    cast(series_id as varchar) as series_id,
    cast(date as date) as date,
    cast(value as double) as value

from {{ source('fred_raw', 'context_indicators') }}
where date is not null and value is not null
