{# Print row counts for every model table/view in the project's built schemas. #}
{% macro log_row_counts() %}
    {% set rels = [] %}
    {% for node in graph.nodes.values() if node.resource_type == 'model' %}
        {% do rels.append(node) %}
    {% endfor %}
    {% for node in rels | sort(attribute='name') %}
        {% set rel = adapter.get_relation(database=node.database, schema=node.schema, identifier=node.alias) %}
        {% if rel %}
            {% set n = run_query('select count(*) from ' ~ rel).columns[0].values()[0] %}
            {{ log(rel ~ ': ' ~ n ~ ' rows', info=True) }}
        {% endif %}
    {% endfor %}
{% endmacro %}
