## B.1 - From exploration to insight

**Data.** Plant register (339,499 plants) and national electricity statistics (1960-2025). Four dimensions: space, time, technology, capacity/production.

### 1. Visual exploration

*Figure 1* maps the MW commissioned per period and canton, not total capacity, which would mostly show old dams. Five MW classes cover values from a few MW to over 1,000 MW. Few plants were built early on, that is first periods are longer. The last period, 2020-2026, is a part period.

*Figure 2* sums the register for Switzerland in equal decades, with a running total.

*Figure 3* shows the national statistics in TWh, so total growth stays visible. Total generation is net production plus storage pumping. The statistics split hydropower into run-of-river and storage only from 1970, and list biomass, wind and Solar PV only from 1990. Before 1970, hydropower is computed as total production minus nuclear and "other".

*Aggregation.* Time: periods, decades, years. Space: cantons, then Switzerland.

Together they gave the B.2 insight: Solar PV leads capacity, not production. In 2025 it held 34.6% of capacity but 12.2% of production, because each MW ran 924 full-power hours, against 6,097 for nuclear.

### 2. Main graphic (B.2)

**Data decisions**

- **Each part uses its own unit.** The capacity maps colour each canton by the technology with the most MW commissioned up to the map year. The generation chart shows yearly production shares. MW and TWh cannot be converted, so the parts are not merged.
- **1970 to 2025.** The register goes back to 1863, but the statistics start in 1960 and split hydropower only from 1970.
- **Six map years.** Every year (56 maps) is too many, and decades spend maps on quiet years. Years with the most changes in leading technology were kept; 2010 and 2018 were dropped.
- **"Fossil + waste"** is one group, using the "other" production column, which covers every year.
- **Wind is left out:** 0.2% of 2025 production; it leads no canton.

**Dataset limitations.** *Closed plants are missing:* the register lists only plants operating today, so older maps miss e.g. Mühleberg (BE, nuclear, closed 2019). *Area bias:* large cantons (GR, VS) make hydropower look bigger, and a 51% lead looks like a 99% lead. *Shares hide growth* in total production.

**Verification.** Each map year counts 26 cantons. The chart groups plus wind equal net production plus storage pumping (67,522 GWh in 2025). Title numbers are computed: 15 of 26 cantons led by Solar PV, and 83% = hydropower 37.5 + nuclear 18.4 of 67.5 TWh. The Federal Statistical Office gives 81%, because it subtracts storage pumping. Rounded end labels add up to 100%.

**Design for communication.** *Small multiples:* six maps share projection and colours; a black edge marks a change. *Gestalt:* each technology has one colour in both parts, map years return as lines in the chart, and direct labels replace the legend. *Data-ink:* no frames, three font sizes, y-axis only at 25/50/75%. *Colour:* colour-blindness simulation (Machado 2009), smallest distance 23.0.

**Sources**: BFE/Pronovo plant register; BFE Swiss electricity statistics; swisstopo swissBOUNDARIES3D.
