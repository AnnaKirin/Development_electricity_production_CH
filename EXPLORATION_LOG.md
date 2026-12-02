# Exploration log (B.1)

## 2026-11-23 - exploration.py created

**What was done**
- Created `exploration.py`. It reads `cleaned_data/Plants_cleaned.csv`, `cleaned_data/Electricity_statistics.csv` and `cleaned_data/swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson`.
- Output goes to `figures/` as HTML. PNG was not saved: package `vl-convert-python` is not installed.
- Run: `.venv/bin/python exploration.py`
- No existing file was changed. The original CSV files stay as they were.

**Figures**
| Figure | Content | Dimensions |
|---|---|---|
| A | Capacity added per year, by technology (from 1900) | time, capacity, technology |
| B | Same per decade (bars) + running total (line). Second level of detail | time, capacity, technology |
| C | Map of capacity per canton + bars per canton and technology | space, capacity, technology |
| D | Share of installed capacity vs share of production, 1960-2025, per technology | time, capacity, production, technology |

**Decisions**
1. Plants and statistics files are not joined by year. Plant year = commissioning year. Statistics year = calendar year of production. Instead: running total of capacity per year, compared with production of the same year, as shares.
2. kW is converted to MW. kW and GWh are never compared directly, only shares.
3. Technology mapping:
   - Hydro run-of-river = all hydro except storage and pumped storage -> `Production_run_of_river_GWh`
   - Hydro storage = Storage + Pumped storage power plant -> `Production_storage_GWh`
   - Nuclear -> `Production_nuclear_GWh`
   - Photovoltaic -> `Production_photovoltaics_GWh`
   - Wind -> `Production_wind_GWh`
   - Biomass = SubCategory Biomass -> `Production_wood_GWh` + `Production_biogas_GWh` (cannot be split in the register)
4. Left out: fossil fuel and waste incineration (217 plants without a match; waste has no clean production column).
5. Years before 1900 are left out of figure A and B bars. Their capacity is still counted in totals and running totals.
6. Figure C: the map is a choropleth of total capacity per canton. Canton number -> abbreviation uses the official BFS numbering (1 = ZH ... 26 = JU). The geojson has 51 shapes (lake parts); all of a canton share one colour.
7. One colour per technology in all figures.
8. Production `NA` is treated as 0 in the shares. In early years no mapped production exists, so the production share is empty there.

**Checks (all passed)**
1. Total MW by year equals total MW by canton.
2. Running total never decreases.
3. Shares sum to 100% in every year (capacity and production; years without mapped production skipped).
4. Every canton in the data has a map shape.
5. 7365 plants have year 2026. They are in figures A and B, not in D (statistics end in 2025).

**Result for 2025 (share of capacity / share of production)**
- Photovoltaic: 34.6% / 12.2%
- Nuclear: 12.1% / 28.3%
- Hydro run-of-river: 15.0% / 25.1%
- Hydro storage: 36.8% / 32.5%
- Wind: 0.4% / 0.2%
- Biomass: 1.0% / 1.7%

**Known limits (for the text of B.1)**
- The register holds only plants that exist today. Closed plants are missing, so capacity in earlier years is too low.

**Open**
- PNG export: install `vl-convert-python`.

## 2026-11-25 - Data description (cleaned_data)

**1. `Plants_cleaned.csv`**: one row per plant, 339,499 rows, 11 columns.

| Column | Type | Empty | Values | Dimension |
|---|---|---|---|---|
| xtf_id | number (id) | 0 | unique per plant | key |
| PostCode | number (id) | 0 | 3,161 codes | space |
| Municipality | text | 0 | 3,903 names | space |
| Canton | text | 0 | 26 cantons | space |
| BeginningOfOperation | year | 0 | 1863 .. 2026 | time |
| TotalPower | kW | 0 | 0.2 .. 1,526,000 | capacity |
| MainCategory | text | 0 | 4 types | technology |
| SubCategory | text | 0 | 8 types | technology |
| PlantCategory | text | 10,529 | 13 types (hydro kinds) | technology |
| _x, _y | coordinates (LV95) | 2,514 | Swiss grid | space |

Plants per SubCategory:

| SubCategory | Plants |
|---|---|
| Photovoltaic | 337,455 |
| Hydroelectric power | 1,325 |
| Biomass | 434 |
| Natural gas | 188 |
| Wind energy | 64 |
| Waste | 28 |
| Nuclear energy | 4 |
| Crude oil | 1 |

**2. `Electricity_statistics.csv`**: one row per year, 66 rows (1960-2025), 18 columns, all in GWh.

| Columns | Empty years | Data from |
|---|---|---|
| Production_run_of_river, _storage | 10 | 1970 |
| Production_nuclear | 9 | 1969 |
| Production_other_total | 0 | 1960 |
| Production_other_fossil, _renewables_waste, _wood, _biogas, _photovoltaics, _wind | 30 | 1990 |
| Consumption_storage_pumps, Production_net, Imports, Exports, Domestic_consumption, End_consumption | 0 | 1960 |
| Losses | 0 | 1960 |

Solar has only 30 years of production data, from 1990.

**3. `swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson`**: canton shapes.

| Item | Value |
|---|---|
| Shapes | 51 (26 cantons plus lake parts) |
| Key used | KANTONSNUM (1 = ZH ... 26 = JU) |
| Other fields | NAME, KANTONSFLA (area), EINWOHNERZ (people) |

## 2026-11-25 - infographic4.py: shares as the common unit

**Decision**
- Chart 01 (map) is in MW and chart 02 (production mix) is in TWh. These units cannot be converted into each other: MW is capacity (how much can be produced at once), TWh is energy (how much was produced in a year).
- Both charts therefore use shares (%) as the common unit:
  - 01: share of the canton's installed MW held by its dominant technology (plants commissioned up to 2025).
  - 02: share of each year's national TWh per technology (100% stacked area, 1970-2025).
- Both charts end in 2025, the last year of the statistics file.
- Alternatives rejected: both in MW (loses the production story), both in TWh (canton TWh would be an estimate from national full-load hours), keeping both units (reader must notice the unit change).
- Cost: chart 02 no longer shows that total production grew; it shows only the mix.


Methodological note: Historical capacity is reconstructed using the register of plants operating today. Decommissioned plants are not included. Historical distributions therefore represent the capacity evolution of currently operating plants, rather than the complete historical electricity-generation infrastructure of Switzerland. It is not a complete historical capacity of Switzerland.

## 2026-12-01 - infographic5.py / infographic6.py: final B.2 page

**Data decisions**
1. Both charts start in 1970: the statistics have no hydro split before 1970.
2. Natural gas, crude oil and waste are one group "Fossil + waste" (replaces decision 4).
   Chart 02 uses Production_other_total_GWh, because fossil and waste are only split from 1990.
3. Wind is left out: 0.2% of production in 2025, and it leads no canton.
4. Map years 1970, 1980, 2000, 2014, 2022, 2025. 2010 and 2018 were dropped (fewest changes).
5. Map colour = technology with most installed MW up to that year. Black edge = leader changed since last map.
6. Chart 02 end labels are whole % that add up to 100 (largest remainder rounding).

**Title numbers and checks (from the script output, added 2026-12-02)**
- Title: "Solar PV capacity leads in 15 of 26 cantons in 2025, but hydropower and nuclear still generate
  83% of Switzerland's electricity". 83% = hydropower 37.5 + nuclear 18.4 TWh of 67.5 TWh (2025).
- Cantons per leading technology (each map year sums to 26):

| | 1970 | 1980 | 2000 | 2014 | 2022 | 2025 |
|---|---|---|---|---|---|---|
| Hydropower | 24 | 22 | 21 | 16 | 14 | 9 |
| Nuclear | 0 | 2 | 2 | 2 | 2 | 2 |
| Fossil + waste | 1 | 1 | 3 | 2 | 1 | 0 |
| Solar PV | 0 | 0 | 0 | 6 | 9 | 15 |
| No recorded plants | 1 | 1 | 0 | 0 | 0 | 0 |

- Chart 02 groups + wind = net production + storage pumps: 67,522 = 67,522 GWh (2025).

**Design decisions (InfVis)**
7. Colours are checked with a colour-blind simulation (Machado 2009). The smallest distance is 23.0.
   Hydro #73a9d8, Nuclear #a64d8f, Fossil + waste #6b4a2b, Biomass #a6d96a, Solar PV #ec7813, No plants #9e9e9e.
8. No legend: technology names are shown once, as labels with lines on the maps, in the technology colour.
9. Only 3 font sizes (20 / 14 / 11 px). No grey panels (common region not used).
10. Y-axis shows only 25 / 50 / 75%; 0 and 100% are the chart edges (data-ink).

**Known limits (InfVis evaluation; for the report, not on the page)**
- Closed plants are missing (truthfulness, Cairo). The plant register lists only plants that operate today,
  so older maps are incomplete. Example: Mühleberg (BE, nuclear, closed 2019) does not appear on the
  1980-2014 maps. The sources line states this in bold; the page has no room for more.
- Area bias. Large cantons such as GR and VS fill much of the map, so hydropower looks more important
  than its share of cantons or capacity. The maps are kept as they are.
- Winner takes all. Each canton shows only its leading technology, so a lead of 51% and one of 99%
  look the same. This keeps the story simple but hides how strong the lead is.
- Shares hide growth. Chart 02 shows each year as 100%, so the large rise in total production since
  1970 is not visible (see also the 2026-11-25 entry).

**Code**
11. infographic6.py is a refactor of 5 with the same output (SVG compared): small functions, one main().

## 2026-12-02 - Final B.1 figures: infographic2.py and exploration.py D1

The two B.1 exploration graphics are in `final_exploration/`:
Figure 1 = `infographic2` (new capacity per canton and period), Figure 2 = `figD1_generation_twh` (generation in TWh).

**Figure 1 - infographic2.py**
- Eight canton maps, one per period: 1900-1919, 1920-1939, 1940-1959, 1960-1979, 1980-1999, 2000-2009,
  2010-2019, 2020-2026. Colour = MW of plants commissioned in that period (not total operating capacity),
  in 5 classes: no new plants, under 10, 10-100, 100-500, 500 MW or more. The canton with the most new MW is named.
- Bars below: national new MW per period, by technology (Hydro, Nuclear, Solar, Wind, Other).
- Periods differ in length; 2026 is a part year.

| Period | New MW | Plants | Top canton (MW) |
|---|---|---|---|
| 1900-1919 | 482 | 41 | AG (166) |
| 1960-1979 | 9,387 | 109 | GR (1,560) |
| 1980-1999 | 1,898 | 466 | AG (1,264) |
| 2000-2009 | 553 | 4,219 | VS (85) |
| 2010-2019 | 3,332 | 93,711 | BE (577) |
| 2020-2026 | 7,533 | 240,811 | VS (1,247) |

- Two building waves: dams and nuclear in 1960-1979, solar (many small plants) in 2010-2026.
- Checks: canton sums equal national sums in every period; every canton has a shape;
  17 plants built before 1900 (65 MW) are left out.
- Code: refactored into small functions with one main() (output compared before and after).
  Canton shapes are stored once by name (the run took minutes before, now about 5 s), and the
  border lines are simplified for drawing only (PDF 14.5 MB -> 0.37 MB).

**Figure 2 - exploration.py D1**
- exploration.py changes: old Figure A (capacity per year) removed; B, C, D renamed to A, B, C.
  New D1 (generation in TWh) and D2 (share in %), stacked areas, 1960-2025, saved as separate files.
- Bands: Hydro (not split, 1960-1969), Hydro run-of-river, Hydro storage, Nuclear, Fossil + waste
  (Production_other_total_GWh), Biomass, Wind, Photovoltaic.
  Before 1970 hydro = net production + storage pumps - nuclear - other.
  Before 1990 "Fossil + waste" also holds biomass, wind and solar.
- Total generation (net production + storage pumps): 20.7 TWh (1960), 34.9 (1970), 54.1 (1990), 67.5 (2025).
- Check 7: the bands add up to net production + storage pumps; largest gap 1 GWh (rounding).
- Design (InfVis): thin lines with notes at 1970 and 1990 mark the split years, so colour jumps
  are not read as real changes (truthfulness); legend order matches the band order; axes drawn
  above the areas; no y gridlines; thin dashed x gridlines; x labels every 10 years + 2025;
  y labels 0/20/40/60/80 TWh (D1) and 25/50/75% (D2); units only in the axis titles (redundancy).

**B.1 text**: `B1_TEXT.md` (454 words without sources).
