# Development of Electricity Production in Switzerland

**Author:** Anna Król · MSE Business Engineering · Information Visualisation module

How Switzerland built its power plants, across cantons and technologies, and how
this relates to the electricity actually produced.

![Main infographic](figures/main_infographic.png)

**Insight:** Solar PV now has the most capacity in many cantons, but not the most
production. In 2025 it held 34.6% of installed capacity but 12.2% of production.
Each MW of Solar PV ran 924 full-power hours, against 6,097 for nuclear
(generation ÷ installed MW). Hydropower and nuclear still make 83% of the electricity.


## Research questions

1. How is production capacity spread across Switzerland, and which cantons hold
   the most capacity, in which technologies?
2. How has the technology mix changed over time? Does the fast growth in Solar PV
   capacity give a similar share of the electricity produced?

## Data

| # | Dataset | Content | Years |
|---|---|---|---|
| 1 | Plant register (BFE / Pronovo) | one row per plant: canton, commissioning year, capacity (kW), technology. 339,499 plants | 1863-2026 |
| 2 | Swiss electricity balance, annual values (BFE, OGD32) | production per technology (GWh/year), imports, exports, use, losses | 1960-2025 |
| 3 | Canton borders (swisstopo swissBOUNDARIES3D) | one polygon per canton | - |

**Four data dimensions**
- **Space:** canton of each plant [1, 3].
- **Time:** commissioning year [1] and production year [2].
- **Capacity / production:** installed kW [1] and produced GWh [2].
- **Technology:** hydropower, nuclear, Solar PV, wind, biomass, fossil + waste.
  It is the shared link between [1] and [2].

The register and the statistics are not joined by year. A plant's year is when it
opened. A statistics year is when power was produced.

## 1. Visual exploration

**Figure 1: canton maps.** Each map shows the MW commissioned in one period and
canton, not total capacity. A map of total capacity would mostly show old dams and
hide where new building happened. Few plants were built early on, so the first
periods are 20 years long, and the later ones 10. The last period, 2020-2026, has
only 7 years. Five MW classes cover values from a few MW to over 1,000 MW.

![Main infographic](figures/B1_page1_figure1.png)

**Figure 2: capacity per decade.** The register summed for all of Switzerland, in
equal decades, with a running total line. Equal steps fix the uneven periods of
Figure 1, and the line shows each decade's building against the whole system.

**Figure 3: generation by technology.** The national statistics in TWh, not shares,
so the growth of total production stays visible. Total generation is net production
plus storage pumping. The statistics split hydropower into run-of-river and storage
only from 1970, and list biomass, wind and Solar PV only from 1990. Before 1970,
hydropower is total production minus nuclear and "other". Thin lines mark both years.

![Main infographic](figures/B1_page2_figures2_3.png)

**Aggregation levels**

| | Figure 1 | Figure 2 | Figure 3 |
|---|---|---|---|
| Time | periods (20, 10, 7 years) | decades + yearly total | every year |
| Space | cantons | Switzerland | Switzerland |

Together the three figures led to the insight above.

## 2. Main graphic

**Data decisions**
- **Each part has its own unit.** The capacity maps colour each canton by the
  technology with the most MW commissioned up to the map year. The generation chart
  shows yearly production shares. MW and TWh cannot be converted, so the parts are
  not merged.
- **1970 to 2025.** The register goes back to 1863, but the statistics start in 1960
  and split hydropower only from 1970.
- **Six map years.** Every year (56 maps) is too many, and decades spend maps on quiet
  years. The years with the most changes in leading technology were kept; 2010 and
  2018 were dropped.
- **Fossil + waste** is one group. It uses the "other" production column, which
  covers every year.
- **Wind is left out.** It made 0.2% of 2025 production and leads no canton.

**Limitations**
- *Closed plants are missing.* The register lists only plants operating today, so
  older maps miss for example Mühleberg (BE, nuclear, closed 2019).
- *Area bias.* Large cantons (GR, VS) make hydropower look bigger, and a 51% lead
  looks like a 99% lead.
- *Shares hide growth* in total production.

**Verification**
- Each map year counts 26 cantons.
- The chart groups plus wind equal net production plus storage pumping
  (67,522 GWh in 2025).
- Title numbers are computed from the data: 15 of 26 cantons led by Solar PV, and
  83% = hydropower 37.5 + nuclear 18.4 of 67.5 TWh. The Federal Statistical Office
  gives 81% (51.8% + 29.5%), because it subtracts storage pumping.
- Rounded end labels add up to 100%.

**Design**
- *Small multiples:* six maps share one projection and one colour set. A black edge
  marks a canton whose leading technology changed.
- *Gestalt:* each technology has one colour in both parts, map years return as lines
  in the chart, and direct labels replace the legend.
- *Data-ink:* no frames, three font sizes, y-axis lines only at 25 / 50 / 75%.
- *Colour:* checked with a colour-blindness simulation (Machado 2009); smallest
  colour distance 23.0.

## Repository

| Folder / file | Content |
|---|---|
| `data/` | raw downloads + their README (sources, download date) |
| `cleaned_data/` | cleaned files used by all scripts |
| `scripts/plants_dataset_etl.ipynb` | cleans the plant register |
| `scripts/fig1_capacity_maps.py` | Figure 1 |
| `scripts/fig2_capacity_by_decade.py` | Figure 2 |
| `scripts/fig3_generation_by_technology.py` | Figure 3 |
| `scripts/build_exploration_pages.py` | Figures 1-3 on two A4 pages |
| `scripts/main_infographic.py` | main graphic |
| `figures/` | final PNG and PDF |
| `requirements.txt` | Python packages |

**Run** (from the project folder, Python 3.13):

    pip install -r requirements.txt
    python scripts/build_exploration_pages.py
    python scripts/main_infographic.py

Each script prints its checks and writes to `figures/`.

## Sources

- [1] BFE / Pronovo, *Elektrizitätsproduktionsanlagen*, [opendata.swiss](https://opendata.swiss/en/dataset/elektrizitatsproduktionsanlagen).
  Files: `ElectricityProductionPlant.csv`, `MainCategoryCatalogue.csv`,
  `SubCategoryCatalogue.csv`, `PlantCategoryCatalogue.csv`.
- [2] BFE, *Elektrizitätsbilanz der Schweiz – Jahreswerte* (OGD32),
  [opendata.swiss](https://opendata.swiss/en/dataset/enstat-elektrizitatsbilanz-der-schweiz-jahreswerte).
  File: `ogd32_elektrizitaetbilanz_jahreswerte.csv`.
- [3] swisstopo, [swissBOUNDARIES3D](https://www.swisstopo.admin.ch/en/landscape-model-swissboundaries3d).
  File: `swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson`.

Open Government Data, free use with source attribution (BFE, swisstopo).
