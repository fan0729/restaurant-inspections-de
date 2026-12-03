-- One current row per restaurant (camis). Descriptive attributes come from the
-- most recent row (active rows first, then latest inspection, then latest load).

with violations as (
    select * from {{ ref('silver_violations') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by camis
            order by
                is_active desc,
                inspection_date desc nulls last,
                loaded_at desc,
                row_hash asc
        ) as rn
    from violations
),

stats as (
    select
        camis,
        min(inspection_date) as first_inspection_date,
        max(inspection_date) as last_inspection_date,
        count(distinct case when inspection_date is not null then inspection_id end)
            as inspection_count,
        bool_or(is_active) as is_active
    from violations
    group by camis
)

select
    r.camis,
    r.restaurant_name,
    r.borough,
    r.building,
    r.street,
    r.zipcode,
    r.phone,
    r.cuisine,
    r.latitude,
    r.longitude,
    r.community_board,
    r.council_district,
    r.census_tract,
    r.bin,
    r.bbl,
    r.nta,
    s.first_inspection_date,
    s.last_inspection_date,
    s.inspection_count,
    s.last_inspection_date is null as is_not_yet_inspected,
    s.is_active
from ranked as r
inner join stats as s on r.camis = s.camis
where r.rn = 1
