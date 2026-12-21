-- A day may miss at most one hour: RTE leaves out the repeated hour when clocks go back
-- and sometimes publishes an empty point. The first and last days loaded can be partial.
with bounds as (select min(day) as first_day, max(day) as last_day from {{ ref('fct_energy_daily') }})
select day, nb_points, expected_points
from {{ ref('fct_energy_daily') }}, bounds
where day not in (first_day, last_day)
  and expected_points - nb_points > case when source_dataset = 'consolidated' then 2 else 4 end
