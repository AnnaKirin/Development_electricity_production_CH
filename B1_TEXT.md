## B.1 - From exploration to insight

**Data.** Plant register (339,499 plants) and national electricity statistics (1960-2025, production per technology). Four dimensions: space, time, technology, capacity/production.

### 1. Visual exploration

*Figure 1* asks where and when new capacity was built: canton maps of MW commissioned per period, plus national bars by technology. Two building waves: hydropower and nuclear in 1960-1979 (9,387 MW) and solar in 2020-2026 (7,533 MW, small plants in most cantons). *Figure 2* asks how much each technology produces: yearly generation 1960-2025 by technology. Total generation grew from 20.7 to 67.5 TWh, yet hydropower and nuclear still produce most.

Together they gave the B.2 insight: solar PV leads installed capacity in many cantons, but not electricity production. In 2025, photovoltaics held 34.6% of capacity but 12.2% of production. Solar PV leads in capacity but not in generation because it runs fewer hours. In 2025, each MW of Solar PV ran 924 full-power hours and each MW of nuclear 6,097 (generation ÷ installed MW).

### 2. Main graphic (B.2)

**Data decisions**

- **Each part uses its own unit.** The capacity maps use the plant register: each canton takes the colour of the technology with the most MW commissioned up to the map year. The generation chart uses the national statistics: each year's production as shares of 100%. Capacity (MW) and generation (TWh) cannot be converted, so the parts are not merged.
- **1970 to 2025.** The register goes back to 1863, but the statistics start only in 1960 and split hydropower only from 1970. Both parts therefore start in 1970.
- **Six map years.** Every year (56 maps) is too many, and decades spend maps on years with little change. Years were picked by how many cantons changed leading technology; 2010 and 2018 were dropped.
- **"Fossil + waste" as one group.** Natural gas, crude oil and waste form one group, using the "other" production column, which covers every year.
- **Wind is left out.** It made 0.2% of production in 2025 and leads no canton.

**Dataset limitations.** *Closed plants are missing:* the register lists only plants operating today, so older maps miss e.g. Mühleberg (BE, nuclear, closed 2019) in 1980-2014. *Area bias:* large cantons (GR, VS) make hydropower look bigger than its share, and a 51% lead looks like a 99% lead. *Shares hide growth:* each year in the generation chart is 100%, so total growth is hidden.

**Verification.** Every technology has a colour, every canton has a shape, and each map year counts 26 cantons. The groups in the generation chart, plus wind, equal net production plus storage pumping: 67,522 = 67,522 GWh in 2025. The title numbers are computed, not typed: 15 of 26 cantons led by Solar PV, and 83% = hydropower 37.5 + nuclear 18.4 of 67.5 TWh. The Federal Statistical Office gives 81% (51.8% + 29.5%), because it subtracts storage pumping. Rounded end labels add up to 100%.

**Design for communication.** *Small multiples:* six maps share projection and colours; a black edge marks a change at a glance. *Gestalt:* each technology has one colour in both parts. The map years return as lines in the generation chart. Direct labels replace the legend. *Data-ink:* no frames, three font sizes, y-axis only at 25/50/75%. *Colour:* checked with a colour-blindness simulation (Machado 2009); smallest colour distance 23.0.

**Sources**: BFE/Pronovo plant register; BFE Swiss electricity statistics; swisstopo swissBOUNDARIES3D.
