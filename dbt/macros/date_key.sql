{# Integer yyyymmdd key for dim_date; null when the date is null. #}
{% macro date_key(col) %}
    cast(date_format({{ col }}, 'yyyyMMdd') as int)
{% endmacro %}
