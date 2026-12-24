{{
    config(
        materialized='view',
        tags=['intermediate', 'fred']
    )
}}

-- Adds seven binary stress flags and a composite signal score.
-- recession_watch fires when 4+ of 7 flags are active simultaneously.
-- Backtested against every NBER recession since 1959 (the earliest point
-- all indicators overlap): catches all 9, with the housing/sentiment/
-- fed-funds/yield-curve flags below tuned to cut false positives without
-- losing any of the 9 hits. See the README's "Recession-risk signal"
-- section for the numbers.

with staged as (

    select * from {{ ref('stg_fred_indicators') }}

),

gdp_available as (

    -- A quarterly GDP print is dated the quarter's first month but published
    -- about a month after the quarter ends, so it only becomes usable three
    -- rows later (Q1: dated January, usable from the April row). Using it
    -- earlier would let the backtest see numbers nobody had at the time.
    select
        *,
        lag(gdp_mom_pct, 3) over (order by date) as gdp_qoq_pct_usable

    from staged

),

gap_filled as (

    -- BLS never published October 2025 CPI or unemployment (government
    -- shutdown). A null there silently switched flags off, both that autumn
    -- and a year later when October 2025 became the comparison month. For the
    -- flags only, bridge a single missing month with the midpoint of its
    -- neighbours; the published columns stay null, and a missing newest month
    -- stays null because it has no later neighbour.
    select
        *,
        coalesce(cpi, (lag(cpi) over (order by date) + lead(cpi) over (order by date)) / 2) as cpi_filled,
        coalesce(
            unemployment_rate,
            (lag(unemployment_rate) over (order by date) + lead(unemployment_rate) over (order by date)) / 2
        ) as unemployment_filled

    from gdp_available

),

flag_averages as (

    select
        *,
        case when count(cpi_filled) over last3 = 3
            then avg(cpi_filled) over last3 end as cpi_flag_avg,
        case when count(unemployment_filled) over last3 = 3
            then avg(unemployment_filled) over last3 end as unemployment_flag_avg

    from gap_filled
    window last3 as (order by date rows between 2 preceding and current row)

),

lagged as (

    select
        *,
        lag(unemployment_flag_avg, 3) over (order by date) as unemployment_flag_avg_lag3,
        lag(cpi_flag_avg, 12) over (order by date) as cpi_flag_avg_lag12,
        lag(housing_starts_3m_avg, 3) over (order by date) as housing_starts_3m_avg_lag3,
        lag(consumer_sentiment_3m_avg, 3) over (order by date) as consumer_sentiment_3m_avg_lag3,
        avg(fed_funds_rate) over (
            order by date rows between 35 preceding and current row
        ) as fed_funds_rate_36m_avg,

        -- carry the latest usable print forward until the next one, so the
        -- flag describes the whole quarter it applies to
        last_value(gdp_qoq_pct_usable ignore nulls) over (
            order by date rows between unbounded preceding and current row
        ) as gdp_qoq_pct_latest

    from flag_averages

),

flagged as (

    select
        date,

        cpi,
        unemployment_rate,
        u6_rate,
        gdp,
        fed_funds_rate,
        housing_starts,
        consumer_sentiment,

        cpi_mom_pct,
        unemployment_rate_mom_pct,
        u6_rate_mom_pct,
        gdp_mom_pct,
        fed_funds_rate_mom_pct,
        housing_starts_mom_pct,
        consumer_sentiment_mom_pct,

        cpi_3m_avg,
        unemployment_rate_3m_avg,
        u6_rate_3m_avg,
        gdp_3m_avg,
        fed_funds_rate_3m_avg,
        housing_starts_3m_avg,
        consumer_sentiment_3m_avg,

        treasury_10y,
        treasury_3m,
        yield_spread,

        case
            -- rounded so two equal averages never differ by float noise
            when round(unemployment_flag_avg, 6) > round(unemployment_flag_avg_lag3, 6)
            then true else false
        end as flag_unemployment_rising,

        case
            when gdp_qoq_pct_latest < 0 then true else false
        end as flag_gdp_contracting,

        -- 12-month change in the 3-month average of CPI
        case
            when (cpi_flag_avg / cpi_flag_avg_lag12 - 1) * 100 > 3
            then true else false
        end as flag_inflation_elevated,

        -- elevated relative to its own trailing 3-year average rather than a
        -- fixed level, since "high" for the fed funds rate has meant very
        -- different things across eras (double digits in the early 80s,
        -- near zero for most of the 2010s)
        case
            when fed_funds_rate > fed_funds_rate_36m_avg + 1.0 then true else false
        end as flag_fed_rate_elevated,

        -- 3-month trend rather than a single month's sign flip, same
        -- treatment as unemployment_rising -- housing starts and sentiment
        -- are both noisy enough that raw month-over-month direction isn't
        -- a meaningful stress signal on its own
        case
            when housing_starts_3m_avg < housing_starts_3m_avg_lag3
            then true else false
        end as flag_housing_declining,

        case
            when consumer_sentiment_3m_avg < consumer_sentiment_3m_avg_lag3
            then true else false
        end as flag_sentiment_falling,

        -- 10-year minus 3-month Treasury spread turning meaningfully
        -- negative, not just barely negative -- the single most
        -- established recession precursor in macro. -0.25pt tested
        -- against a raw <0 cutoff and a 3-month-average version; this
        -- gave the best precision of the three without losing recall
        case
            when yield_spread < -0.25 then true else false
        end as flag_yield_curve_inverted

    from lagged

)

select
    *,

    (
        cast(flag_unemployment_rising     as int)
        + cast(flag_gdp_contracting       as int)
        + cast(flag_inflation_elevated    as int)
        + cast(flag_fed_rate_elevated     as int)
        + cast(flag_housing_declining     as int)
        + cast(flag_sentiment_falling     as int)
        + cast(flag_yield_curve_inverted  as int)
    ) as signal_score,

    case
        when (
            cast(flag_unemployment_rising     as int)
            + cast(flag_gdp_contracting       as int)
            + cast(flag_inflation_elevated    as int)
            + cast(flag_fed_rate_elevated     as int)
            + cast(flag_housing_declining     as int)
            + cast(flag_sentiment_falling     as int)
            + cast(flag_yield_curve_inverted  as int)
        ) >= 4
        then true else false
    end as recession_watch

from flagged
order by date
