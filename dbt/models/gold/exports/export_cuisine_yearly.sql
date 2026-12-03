-- App export: inspection KPIs by cuisine, borough and year (for the cuisine ranking).

select
    coalesce(r.cuisine, 'Unknown') as cuisine,
    l.borough,
    d.year,
    count(distinct f.restaurant_key) as restaurants,
    count(*) as inspections,
    count(f.score) as scored_inspections,
    sum(f.score) as total_score,
    count_if(f.grade in ('A', 'B', 'C')) as graded_inspections,
    count_if(f.grade = 'A') as grade_a_inspections,
    sum(f.violation_count) as violations,
    sum(f.critical_violation_count) as critical_violations
from {{ ref('fct_inspections') }} as f
inner join {{ ref('dim_restaurant') }} as r on f.restaurant_key = r.restaurant_key
inner join {{ ref('dim_date') }} as d on f.inspection_date_key = d.date_key
inner join {{ ref('dim_location') }} as l on f.location_key = l.location_key
group by coalesce(r.cuisine, 'Unknown'), l.borough, d.year
