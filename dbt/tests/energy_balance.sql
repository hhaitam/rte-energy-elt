-- Each day, production plus exchanges plus pumping must match consumption: RTE's own
-- figures balance within 0.3%, so more than 1% means data was lost or double counted.
select day, consumption_gwh, production_gwh + net_exchange_gwh + pumping_gwh as supply_gwh
from {{ ref('fct_energy_daily') }}
where abs(production_gwh + net_exchange_gwh + pumping_gwh - consumption_gwh) > 0.01 * consumption_gwh
