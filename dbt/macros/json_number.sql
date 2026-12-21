{#- A number from the raw JSON. Some values arrive as text ("5462"), one as "ND" (not
    available): text that is a number is converted, anything else becomes null. -#}
{% macro json_number(key) -%}
    case when (payload ->> '{{ key }}') ~ '^-?[0-9]+(\.[0-9]+)?$'
         then (payload ->> '{{ key }}')::numeric end
{%- endmacro %}
