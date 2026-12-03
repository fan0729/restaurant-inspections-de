-- One row per violation code. The source sometimes rewords a code's description
-- over time; the wording from the most recent inspection is used.

with violations as (
    select * from {{ ref('silver_violations') }}
    where violation_code is not null
)

select
    violation_code,
    max_by(violation_description, struct(inspection_date, loaded_at, row_hash))
        as violation_description,
    max_by(critical_flag, struct(inspection_date, loaded_at, row_hash)) as critical_flag,
    max_by(is_critical, struct(inspection_date, loaded_at, row_hash)) as is_critical,
    min(inspection_date) as first_cited_date,
    max(inspection_date) as last_cited_date,
    count(*) as times_cited
from violations
group by violation_code
