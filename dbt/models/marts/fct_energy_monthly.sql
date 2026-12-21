-- Monthly totals from the daily table. Shares and CO2 are weighted by energy, not
-- averaged day by day.
select
    date_trunc('month', day)::date                            as month,
    count(*)                                                  as nb_days,
    round(sum(consumption_gwh) / 1000, 2)                     as consumption_twh,
    round(sum(production_gwh) / 1000, 2)                      as production_twh,
    round(sum(nuclear_gwh) / 1000, 2)                         as nuclear_twh,
    round(sum(wind_gwh) / 1000, 2)                            as wind_twh,
    round(sum(solar_gwh) / 1000, 2)                           as solar_twh,
    round(sum(hydro_gwh) / 1000, 2)                           as hydro_twh,
    round(sum(bioenergy_gwh) / 1000, 2)                       as bioenergy_twh,
    round(sum(fossil_gwh) / 1000, 2)                          as fossil_twh,
    round(sum(net_exchange_gwh) / 1000, 2)                    as net_exchange_twh,
    round(1 - sum(fossil_gwh) / sum(production_gwh), 4)       as low_carbon_share,
    round(sum(co2_g_per_kwh * production_gwh) / sum(production_gwh), 1) as co2_g_per_kwh,
    max(peak_consumption_mw)                                  as peak_consumption_mw
from {{ ref('fct_energy_daily') }}
group by 1
