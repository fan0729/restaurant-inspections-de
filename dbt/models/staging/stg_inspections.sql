-- 1:1 cleanup of Bronze: snake_case names, types, trimmed strings, nulls for
-- placeholders. One row per Bronze row version (no dedup here).

with source as (
    select * from {{ source('bronze', 'inspections_raw') }}
),

cleaned as (
    select
        _row_hash as row_hash,
        _row_id as source_row_id,
        _load_id as load_id,
        _loaded_at as loaded_at,
        try_cast(_source_updated_at as timestamp) as source_updated_at,

        nullif(trim(camis), '') as camis,
        nullif(trim(dba), '') as restaurant_name,
        case
            when trim(boro) in ('Manhattan', 'Brooklyn', 'Queens', 'Bronx', 'Staten Island')
                then trim(boro)
        end as borough,
        nullif(trim(building), '') as building,
        nullif(trim(street), '') as street,
        case when trim(zipcode) rlike '^[0-9]{5}$' then trim(zipcode) end as zipcode,
        nullif(trim(phone), '') as phone,
        nullif(trim(cuisine_description), '') as cuisine,

        -- 1900-01-01 is the source's "not inspected yet" placeholder
        case
            when to_date(inspection_date) > date '1900-01-01' then to_date(inspection_date)
        end as inspection_date,
        nullif(trim(inspection_type), '') as inspection_type,
        nullif(trim(action), '') as action,
        nullif(trim(violation_code), '') as violation_code,
        nullif(trim(violation_description), '') as violation_description,
        nullif(trim(critical_flag), '') as critical_flag,
        try_cast(score as int) as score,
        nullif(trim(grade), '') as grade,
        to_date(grade_date) as grade_date,
        try_cast(record_date as timestamp) as record_date,

        -- coordinates outside the NYC bounding box (including 0) are invalid
        case
            when
                try_cast(latitude as double) between 40.4 and 41.0
                and try_cast(longitude as double) between -74.3 and -73.6
                then try_cast(latitude as double)
        end as latitude,
        case
            when
                try_cast(latitude as double) between 40.4 and 41.0
                and try_cast(longitude as double) between -74.3 and -73.6
                then try_cast(longitude as double)
        end as longitude,
        nullif(trim(community_board), '') as community_board,
        nullif(trim(council_district), '') as council_district,
        nullif(trim(census_tract), '') as census_tract,
        nullif(trim(bin), '') as bin,
        nullif(trim(bbl), '') as bbl,
        nullif(trim(nta), '') as nta
    from source
)

select * from cleaned
