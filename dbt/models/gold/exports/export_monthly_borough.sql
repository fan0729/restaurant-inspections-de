-- App export: inspection KPIs by month and borough. Sums and counts (not averages)
-- so the app can re-aggregate over any filter and still weight correctly.

select
    d.year_month,
    d.year,
    l.borough,
    count(*) as inspections,
    count(f.score) as scored_inspections,
    sum(f.score) as total_score,
    count_if(f.grade in ('A', 'B', 'C')) as graded_inspections,
    count_if(f.grade = 'A') as grade_a_inspections,
    sum(f.violation_count) as violations,
    sum(f.critical_violation_count) as critical_violations,
    count_if(f.has_critical_violation) as inspections_with_critical
from {{ ref('fct_inspections') }} as f
inner join {{ ref('dim_date') }} as d on f.inspection_date_key = d.date_key
inner join {{ ref('dim_location') }} as l on f.location_key = l.location_key
group by d.year_month, d.year, l.borough
