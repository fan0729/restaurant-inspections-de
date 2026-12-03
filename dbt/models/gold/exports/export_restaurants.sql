-- App export: one summary row per active restaurant for the name lookup.
-- Only current attributes and inspection summaries; no violation-level rows.

select
    restaurant_key,
    restaurant_name,
    cuisine,
    borough,
    zipcode,
    building,
    street,
    current_grade,
    current_grade_inspection_date,
    latest_score,
    first_inspection_date,
    last_inspection_date,
    inspection_count
from {{ ref('dim_restaurant') }}
where is_active
