-- One row per restaurant (camis), type 1: current attributes only.

with restaurants as (
    select * from {{ ref('silver_restaurants') }}
),

latest_graded as (
    select
        camis,
        max_by(grade, struct(inspection_date, grade_date)) as current_grade,
        max(inspection_date) as current_grade_inspection_date
    from {{ ref('silver_inspections') }}
    where grade is not null
    group by camis
),

latest_scored as (
    select
        camis,
        max_by(score, inspection_date) as latest_score
    from {{ ref('silver_inspections') }}
    where score is not null
    group by camis
)

select
    r.camis as restaurant_key,
    r.restaurant_name,
    r.cuisine,
    r.building,
    r.street,
    r.phone,
    r.borough,
    r.zipcode,
    {{ location_key('r.borough', 'r.zipcode') }} as location_key,
    r.latitude,
    r.longitude,
    r.nta,
    r.community_board,
    r.council_district,
    g.current_grade,
    g.current_grade_inspection_date,
    s.latest_score,
    r.first_inspection_date,
    r.last_inspection_date,
    r.inspection_count,
    r.is_not_yet_inspected,
    r.is_active
from restaurants as r
left join latest_graded as g on r.camis = g.camis
left join latest_scored as s on r.camis = s.camis
