# Power BI dashboard

Three pages built on the dbt marts, saved as a Power BI project (PBIP) so every page,
visual and measure is a text file that Git can diff.

| Page | What it shows |
|------|---------------|
| Vue d’ensemble | Consumption, production, net exports, low-carbon share and CO₂ per kWh for the chosen year (2025 by default), the energy mix month by month and each source's share |
| Hiver et été | Daily consumption and solar output for each month, one line or bar per year; CO₂ per kWh by month; the 10 days of highest consumption |
| Trois constats | Record exports, solar nearly doubling, and three times more CO₂ per kWh in winter, each with its chart |

![Overview page](images/page-1.png)

## Open it

1. Export the data from the dbt tables (needs the `export` extra):

   ```bash
   pip install -e ".[export]"
   python -m rte_elt.export_dashboard --out dashboard/data
   ```

2. Open `rte-dashboard.pbip` in Power BI Desktop. If the repository is not in
   `C:\rte-energy-elt`, change the `DossierDonnees` parameter (Transform data → Manage
   parameters) to the full path of `dashboard/data`, then refresh.

## Model

A star schema with a calendar table:

- `jours`: one row per day (consumption, production, exchanges, CO₂ intensity, daily peak);
- `production`: one row per day and source (nuclear, wind, hydro, solar, fossil, bioenergy);
- `calendrier`: one row per day, linked to both.

11 DAX measures. Shares and CO₂ intensity are weighted by energy, and the charts by month
use a daily average, so a short or unfinished month is compared fairly.

The export leaves out the last day loaded, which RTE is still publishing. The figures
match the dbt marts exactly (checked with DAX queries against the model).

![Seasons page](images/page-2.png)
![Findings page](images/page-3.png)
