-- Current state, one row per violation row (grain: row_hash).
--
-- The source is republished in full every day, so a row's identity is its content
-- fingerprint, not Socrata's :id. A row version is:
--   * active     - present in the latest complete snapshot, or loaded after it
--   * superseded - not active, but its natural key has an active version
--                  (e.g. the score changed after adjudication) -> dropped here,
--                  history stays in Bronze
--   * retired    - not active and no active version of its key (aged out of the
--                  3-year window) -> kept with is_active = false

with stg as (
    select * from {{ ref('stg_inspections') }}
),

snapshot_keys as (
    select distinct _row_hash from {{ source('bronze', '_snapshot_keys') }}
),

snapshot as (
    select max(_load_id) as snapshot_load_id
    from {{ source('bronze', '_snapshot_keys') }}
),

flagged as (
    select
        stg.*,
        (
            snapshot.snapshot_load_id is null
            or sk._row_hash is not null
            or stg.load_id > snapshot.snapshot_load_id
        ) as is_active,
        sha2(concat_ws(
            '|',
            stg.camis,
            coalesce(cast(stg.inspection_date as string), ''),
            coalesce(stg.inspection_type, ''),
            coalesce(stg.violation_code, '')
        ), 256) as violation_key
    from stg
    cross join snapshot
    left join snapshot_keys as sk
        on stg.row_hash = sk._row_hash
),

keys_with_active_version as (
    select distinct violation_key from flagged
    where is_active
)

select
    f.row_hash,
    f.violation_key,
    sha2(concat_ws(
        '|',
        f.camis,
        coalesce(cast(f.inspection_date as string), ''),
        coalesce(f.inspection_type, '')
    ), 256) as inspection_id,
    f.camis,
    f.restaurant_name,
    f.borough,
    f.building,
    f.street,
    f.zipcode,
    f.phone,
    f.cuisine,
    f.inspection_date,
    f.inspection_type,
    f.action,
    f.violation_code,
    f.violation_description,
    f.critical_flag,
    f.critical_flag = 'Critical' as is_critical,
    f.score,
    f.grade,
    f.grade_date,
    f.latitude,
    f.longitude,
    f.community_board,
    f.council_district,
    f.census_tract,
    f.bin,
    f.bbl,
    f.nta,
    f.is_active,
    f.load_id,
    f.loaded_at,
    f.record_date
from flagged as f
left join keys_with_active_version as k
    on f.violation_key = k.violation_key
where f.is_active or k.violation_key is null
