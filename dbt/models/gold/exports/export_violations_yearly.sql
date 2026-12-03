-- App export: how often each violation code is cited, by borough and year.

select
    v.violation_code,
    v.violation_description,
    v.is_critical,
    l.borough,
    d.year,
    count(*) as citations
from {{ ref('fct_violations') }} as f
inner join {{ ref('dim_violation') }} as v on f.violation_code = v.violation_code
inner join {{ ref('dim_date') }} as d on f.inspection_date_key = d.date_key
inner join {{ ref('dim_location') }} as l on f.location_key = l.location_key
group by v.violation_code, v.violation_description, v.is_critical, l.borough, d.year
