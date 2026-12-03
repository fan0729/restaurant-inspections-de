-- One row per calendar day, from the earliest inspection or grade date to the
-- end of the current year.

with bounds as (
    select
        least(min(inspection_date), min(grade_date)) as start_date,
        make_date(year(current_date()), 12, 31) as end_date
    from {{ ref('silver_violations') }}
),

days as (
    select explode(sequence(start_date, end_date, interval 1 day)) as calendar_date
    from bounds
)

select
    {{ date_key('calendar_date') }} as date_key,
    calendar_date,
    year(calendar_date) as year,
    quarter(calendar_date) as quarter,
    month(calendar_date) as month,
    date_format(calendar_date, 'MMMM') as month_name,
    date_format(calendar_date, 'yyyy-MM') as year_month,
    weekofyear(calendar_date) as week_of_year,
    dayofweek(calendar_date) as day_of_week,
    date_format(calendar_date, 'EEEE') as day_name,
    dayofweek(calendar_date) in (1, 7) as is_weekend
from days
