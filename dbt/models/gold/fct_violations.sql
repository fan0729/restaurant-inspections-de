{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='violation_id',
        target_alias='tgt',
        source_alias='src',
        matched_condition='tgt.record_hash <> src.record_hash',
        not_matched_by_source_action='delete',
        on_schema_change='append_new_columns'
    )
}}

-- Grain: one cited violation (one Silver violation row with a violation code).
-- Inspections with no violations have no rows here; they live in fct_inspections.
-- Incremental MERGE on violation_id, same pattern as fct_inspections.

with violations as (
    select * from {{ ref('silver_violations') }}
    where violation_code is not null and inspection_date is not null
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
        v.row_hash as violation_id,
        v.inspection_id,
        v.camis as restaurant_key,
        {{ location_key('r.borough', 'r.zipcode') }} as location_key,
        {{ date_key('v.inspection_date') }} as inspection_date_key,
        v.violation_code,
        v.inspection_date,
        v.critical_flag,
        v.is_critical,
        v.is_active
    from violations as v
    inner join restaurants as r on v.camis = r.camis
)

select
    *,
    sha2(to_json(struct(*)), 256) as record_hash
from final
