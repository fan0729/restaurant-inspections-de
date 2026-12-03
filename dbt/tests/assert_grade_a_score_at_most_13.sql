-- DOHMH gives an A only for 0-13 points. Reviewed exceptions live in the
-- known_data_exceptions seed; any other A above 13 fails the build.
with exceptions as (
    select
        camis,
        inspection_date,
        inspection_type
    from {{ ref('known_data_exceptions') }}
    where rule = 'grade_a_score_above_13'
)

select
    i.inspection_id,
    i.camis,
    i.inspection_date,
    i.inspection_type,
    i.score,
    i.grade
from {{ ref('silver_inspections') }} as i
left anti join exceptions as e
    on
        i.camis = e.camis
        and i.inspection_date = e.inspection_date
        and i.inspection_type = e.inspection_type
where i.grade = 'A' and i.score > 13
