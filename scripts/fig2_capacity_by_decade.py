"""Figure A of the exploration (exploration_stage/exploration.py): capacity added per decade (bars,
by technology) and the running total of installed capacity (line).

Only the code for this figure, taken from exploration.py. Data and chart are unchanged;
the size and title are set by the page that uses it (build_exploration_pages.py).
"""
import altair as alt
import pandas as pd

FIRST_YEAR = 1900          # figure A starts here

# Technology = shared link between the register and the statistics
HYDRO = "Hydroelectric power"
HYDRO_STORAGE_PLANTS = ("Storage power plant", "Pumped storage power plant")
OTHER_TECH = {"Nuclear energy": "Nuclear", "Photovoltaic": "Photovoltaic",
              "Wind energy": "Wind", "Biomass": "Biomass (wood, biogas)",
              "Natural gas": "Fossil + waste", "Crude oil": "Fossil + waste", "Waste": "Fossil + waste"}

TECH_COLORS = {
    "Hydro run-of-river": "#1f77b4",
    "Hydro storage": "#17becf",
    "Nuclear": "#7f7f7f",
    "Fossil + waste": "#9467bd",   # same as Figure 3
    "Photovoltaic": "#ff7f0e",
    "Wind": "#2ca02c",
    "Biomass (wood, biogas)": "#8c564b",
}
TECH_ORDER = list(TECH_COLORS)
MW_TOOLTIP = alt.Tooltip("Power_MW:Q", format=",.0f")


# ---------------------------------------------------------------- PREPARE
def technology(plants):
    """Technology per plant; NaN for categories with no group."""
    tech = plants["SubCategory"].map(OTHER_TECH)
    hydro = plants["SubCategory"] == HYDRO
    storage = plants["PlantCategory"].isin(HYDRO_STORAGE_PLANTS)
    tech[hydro & storage] = "Hydro storage"
    tech[hydro & ~storage] = "Hydro run-of-river"
    return tech


def prepare_plants(raw_plants):
    """Rename the year, convert kW to MW and add the technology (returns a new table)."""
    prepared = raw_plants.rename(columns={"BeginningOfOperation": "Year"})
    prepared["Power_MW"] = prepared["TotalPower"] / 1000  # kW -> MW
    prepared["Technology"] = technology(prepared)
    return prepared


def capacity_by_year(tech_plants):
    by_year = tech_plants.groupby(["Year", "Technology"], as_index=False)["Power_MW"].sum()
    return by_year[by_year.Year >= FIRST_YEAR]


def capacity_by_decade(by_year):
    decade = (by_year.Year // 10) * 10
    return by_year.assign(Decade=decade).groupby(["Decade", "Technology"], as_index=False)["Power_MW"].sum()


def running_total(by_year):
    total = by_year.groupby("Year", as_index=False)["Power_MW"].sum().sort_values("Year")
    total["Installed_MW"] = total["Power_MW"].cumsum()
    return total


def decade_data(raw_plants):
    """Return (MW per decade and technology, running total per year, plants left out)."""
    plants = prepare_plants(raw_plants)
    tech_plants = plants.dropna(subset=["Technology"])
    by_year = capacity_by_year(tech_plants)
    return capacity_by_decade(by_year), running_total(by_year), plants[plants["Technology"].isna()]


# ---------------------------------------------------------------- CHECKS
def run_checks(by_decade, total_year, left_out):
    print("Check A1: decade sums equal the running total:",
          abs(by_decade["Power_MW"].sum() - total_year["Installed_MW"].iloc[-1]) < 1e-6)
    print("Check A2: running total only grows:", bool(total_year["Installed_MW"].is_monotonic_increasing))
    print(f"Check A3: plants without a technology left out: {len(left_out)} ({left_out.Power_MW.sum():,.0f} MW)")


# ---------------------------------------------------------------- CHART
def tech_color():
    return alt.Color("Technology:N", scale=alt.Scale(domain=TECH_ORDER, range=list(TECH_COLORS.values())))


def decade_labels(by_decade, last_year):
    """Decade label per row: '1900' ... and '2020–26' for the last decade, which is not complete."""
    last = by_decade["Decade"].max()
    part = f"{last}–{str(last_year)[-2:]}" if last_year < last + 9 else str(last)
    return by_decade.assign(DecadeLabel=by_decade["Decade"].astype(str).where(by_decade["Decade"] != last, part))


def decade_chart(by_decade, total_year, width=700, height=300, label_angle=None):
    """Time, capacity, technology: decade bars plus the running total."""
    last_year = int(total_year["Year"].max())
    bars = alt.Chart(decade_labels(by_decade, last_year)).mark_bar().encode(
        x=alt.X("DecadeLabel:O", title="Decade of commissioning",
                axis=alt.Axis() if label_angle is None else alt.Axis(labelAngle=label_angle)),
        y=alt.Y("Power_MW:Q", title="Capacity added per decade (MW)"),
        color=tech_color(),
        tooltip=[alt.Tooltip("DecadeLabel:O", title="Decade"), "Technology:N", MW_TOOLTIP],
    )
    line = alt.Chart(total_year).mark_line(color="black").encode(
        x=alt.X("Year:Q", axis=None, scale=alt.Scale(zero=False)),
        y=alt.Y("Installed_MW:Q", title="Installed capacity, running total (MW)"),
    )
    # Direct label at the line's end, so the line needs no legend.
    end = total_year.tail(1).assign(
        Label=lambda d: d["Installed_MW"].map(lambda mw: f"Total installed: {mw:,.0f} MW"))
    label = alt.Chart(end).mark_text(align="right", dx=-4, dy=-10, fontSize=11, color="black").encode(
        x=alt.X("Year:Q", axis=None), y=alt.Y("Installed_MW:Q", axis=None), text="Label:N")
    return alt.layer(bars, alt.layer(line, label)).resolve_scale(x="independent", y="independent").properties(
        width=width, height=height)
