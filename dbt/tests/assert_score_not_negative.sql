-- Inspection scores are penalty points, so they can never be negative.
select
    row_hash,
    camis,
    inspection_date,
    score
from {{ ref('silver_violations') }}
where score < 0
