{#- Length of a local French day: 23 hours when clocks go forward, 25 when they go back. -#}
{% macro hours_in_day(day) -%}
    (extract(epoch from (({{ day }} + 1)::timestamp at time zone 'Europe/Paris')
                     - ({{ day }}::timestamp at time zone 'Europe/Paris')) / 3600)::int
{%- endmacro %}
