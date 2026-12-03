-- Inspections and grades are recorded after they happen, so no date can be in the future.
select
    row_hash,
    camis,
    inspection_date,
    grade_date
from {{ ref('silver_violations') }}
where inspection_date > current_date() or grade_date > current_date()
