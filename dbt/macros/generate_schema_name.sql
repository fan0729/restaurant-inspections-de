{#
  prod target -> the layer schema as named (silver, gold).
  any other target -> prefixed with the target name (dev_silver, ci_silver),
  so local and CI builds never overwrite production tables.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif target.name == 'prod' -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.name }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
