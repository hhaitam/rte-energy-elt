-- One row per French local day. Energy = average power x length of the day, which stays
-- right whatever the step between measures (15 or 30 minutes) and on clock-change days.
with points as (
    select
        *,
        nuclear_mw + wind_mw + solar_mw + hydro_mw + bioenergy_mw
            + gas_mw + coal_mw + oil_mw                       as production_mw
    from {{ ref('stg_eco2mix') }}
),

days as (
    select
        day,
        {{ hours_in_day('day') }}                             as hours,
        count(*)                                              as nb_points,
        case when bool_and(source_dataset = 'consolidated') then 'consolidated'
             when bool_and(source_dataset = 'realtime') then 'realtime'
             else 'mixed' end                                 as source_dataset,
        bool_and(source_dataset = 'consolidated')             as is_half_hourly,
        avg(consumption_mw)                                   as consumption_mw,
        avg(production_mw)                                    as production_mw,
        avg(nuclear_mw)                                       as nuclear_mw,
        avg(wind_mw)                                          as wind_mw,
        avg(solar_mw)                                         as solar_mw,
        avg(hydro_mw)                                         as hydro_mw,
        avg(bioenergy_mw)                                     as bioenergy_mw,
        avg(gas_mw + coal_mw + oil_mw)                        as fossil_mw,
        avg(pumping_mw)                                       as pumping_mw,
        avg(net_exchange_mw)                                  as net_exchange_mw,
        -- CO2 intensity of production, weighted by how much is produced at each point.
        sum(co2_g_per_kwh * production_mw) / nullif(sum(production_mw), 0) as co2_g_per_kwh,
        max(consumption_mw)                                   as peak_consumption_mw,
        (array_agg(measured_at order by consumption_mw desc))[1] as peak_at
    from points
    group by day
)

select
    day,
    source_dataset,
    hours,
    nb_points,
    hours * case when is_half_hourly then 2 else 4 end        as expected_points,
    nb_points = hours * case when is_half_hourly then 2 else 4 end as is_complete,
    round(consumption_mw * hours / 1000, 1)                   as consumption_gwh,
    round(production_mw * hours / 1000, 1)                    as production_gwh,
    round(nuclear_mw * hours / 1000, 1)                       as nuclear_gwh,
    round(wind_mw * hours / 1000, 1)                          as wind_gwh,
    round(solar_mw * hours / 1000, 1)                         as solar_gwh,
    round(hydro_mw * hours / 1000, 1)                         as hydro_gwh,
    round(bioenergy_mw * hours / 1000, 1)                     as bioenergy_gwh,
    round(fossil_mw * hours / 1000, 1)                        as fossil_gwh,
    round(pumping_mw * hours / 1000, 1)                       as pumping_gwh,
    -- Negative when France exports more than it imports.
    round(net_exchange_mw * hours / 1000, 1)                  as net_exchange_gwh,
    round((production_mw - fossil_mw) / production_mw, 4)     as low_carbon_share,
    round(co2_g_per_kwh, 1)                                   as co2_g_per_kwh,
    peak_consumption_mw,
    peak_at
from days
