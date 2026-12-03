{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='inspection_id',
        target_alias='tgt',
        source_alias='src',
        matched_condition='tgt.record_hash <> src.record_hash',
        not_matched_by_source_action='delete',
        on_schema_change='append_new_columns'
    )
}}

-- Grain: one inspection (camis + inspection_date + inspection_type).
-- Incremental MERGE on inspection_id: new inspections are inserted, re-scored or
-- re-graded ones are updated (only when record_hash changed), and inspections
-- gone from Silver are deleted. The source is always the full Silver set, which
-- is small; only changed rows are written.

with inspections as (
    select * from {{ ref('silver_inspections') }}
),

restaurants as (
    select
        camis,
        borough,
        zipcode
    from {{ ref('silver_restaurants') }}
),

final as (
    select
        i.inspection_id,
        i.camis as restaurant_key,
        {{ location_key('r.borough', 'r.zipcode') }} as location_key,
        {{ date_key('i.inspection_date') }} as inspection_date_key,
        i.inspection_date,
        i.inspection_type,
        i.inspection_type ilike '%re-inspection%' as is_reinspection,
        i.score,
        i.grade,
        i.grade_date,
        i.action,
        i.violation_count,
        i.critical_violation_count,
        i.has_critical_violation,
        i.is_active
    from inspections as i
    inner join restaurants as r on i.camis = r.camis
)

select
    *,
    sha2(to_json(struct(*)), 256) as record_hash
from final
