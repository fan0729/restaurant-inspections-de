{# Surrogate key for dim_location. Missing borough / zip map to an 'Unknown' member. #}
{% macro location_key(borough, zipcode) %}
    sha2(concat_ws('|', coalesce({{ borough }}, 'Unknown'), coalesce({{ zipcode }}, 'Unknown')), 256)
{% endmacro %}
