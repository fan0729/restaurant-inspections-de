-- One row per inspection: camis + inspection_date + inspection_type.
-- Restaurants that have not been inspected yet (no date) are excluded here and
-- appear only in silver_restaurants.

with violations as (
    select * from {{ ref('silver_violations') }}
    where inspection_date is not null
)

select
    inspection_id,
    camis,
    inspection_date,
    inspection_type,
    max(score) as score,
    -- grade and grade_date are repeated on every violation row of the inspection
    max_by(grade, grade_date) as grade,
    max(grade_date) as grade_date,
    max(action) as action,
    count(violation_code) as violation_count,
    count_if(is_critical) as critical_violation_count,
    coalesce(bool_or(is_critical), false) as has_critical_violation,
    bool_or(is_active) as is_active,
    max(loaded_at) as loaded_at
from violations
group by inspection_id, camis, inspection_date, inspection_type
