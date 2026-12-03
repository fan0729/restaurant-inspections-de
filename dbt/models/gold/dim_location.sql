-- One row per borough + zip code a restaurant is located in. Missing values
-- become an explicit 'Unknown' member so every fact row has a location.

with locations as (
    select distinct
        borough,
        zipcode
    from {{ ref('silver_restaurants') }}
)

select
    {{ location_key('borough', 'zipcode') }} as location_key,
    coalesce(borough, 'Unknown') as borough,
    coalesce(zipcode, 'Unknown') as zipcode,
    borough is null as is_borough_unknown,
    zipcode is null as is_zipcode_unknown
from locations
