-- One row per measured quarter (or half) hour, in MW, with the best version available:
-- consolidated data beats real-time data, and the latest load beats earlier ones.
with measured as (
    select *
    from {{ source('raw', 'raw_eco2mix') }}
    -- Rows without consumption are placeholders (consolidated :15 and :45) or forecasts.
    where payload ->> 'consommation' is not null
),

ranked as (
    select
        *,
        row_number() over (
            partition by date_heure
            order by case dataset when 'consolidated' then 1 else 2 end, id desc
        ) as version_rank
    from measured
)

select
    date_heure                                         as measured_at,
    (date_heure at time zone 'Europe/Paris')::date     as day,
    dataset                                            as source_dataset,
    payload ->> 'nature'                               as data_status,
    {{ json_number('consommation') }}                  as consumption_mw,
    {{ json_number('nucleaire') }}                     as nuclear_mw,
    {{ json_number('eolien') }}                        as wind_mw,
    {{ json_number('solaire') }}                       as solar_mw,
    {{ json_number('hydraulique') }}                   as hydro_mw,
    {{ json_number('bioenergies') }}                   as bioenergy_mw,
    {{ json_number('gaz') }}                           as gas_mw,
    {{ json_number('charbon') }}                       as coal_mw,
    {{ json_number('fioul') }}                         as oil_mw,
    {{ json_number('pompage') }}                       as pumping_mw,
    {{ json_number('ech_physiques') }}                 as net_exchange_mw,
    {{ json_number('taux_co2') }}                      as co2_g_per_kwh
from ranked
-- Also removes the spring clock-change duplicates, which share their UTC time.
where version_rank = 1
