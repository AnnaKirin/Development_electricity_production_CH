"""B.1 Visual data exploration: electricity production in Switzerland.

Run:  .venv/bin/python exploration.py
Output: figures/*.html (and *.png if the package vl-convert-python is installed)
"""
import importlib.util
import json
from pathlib import Path

import altair as alt
import pandas as pd

BASE = Path(__file__).parent
DATA = BASE / "cleaned_data"
OUT = BASE / "figures"

FIRST_YEAR = 1900          # figure A starts here
SHARES_FROM = 1960         # first year of the electricity statistics
LAST_STAT_YEAR = 2025      # the statistics end here

# Technology = shared link between the two files (my own grouping, see README of the figures)
HYDRO = "Hydroelectric power"
HYDRO_STORAGE_PLANTS = ("Storage power plant", "Pumped storage power plant")
OTHER_TECH = {"Nuclear energy": "Nuclear", "Photovoltaic": "Photovoltaic",
              "Wind energy": "Wind", "Biomass": "Biomass (wood, biogas)"}

TECH_COLORS = {
    "Hydro run-of-river": "#1f77b4",
    "Hydro storage": "#17becf",
    "Nuclear": "#7f7f7f",
    "Photovoltaic": "#ff7f0e",
    "Wind": "#2ca02c",
    "Biomass (wood, biogas)": "#8c564b",
}
TECH_ORDER = list(TECH_COLORS)

PROD_COLS = {
    "Hydro run-of-river": ["Production_run_of_river_GWh"],
    "Hydro storage": ["Production_storage_GWh"],
    "Nuclear": ["Production_nuclear_GWh"],
    "Photovoltaic": ["Production_photovoltaics_GWh"],
    "Wind": ["Production_wind_GWh"],
    "Biomass (wood, biogas)": ["Production_wood_GWh", "Production_biogas_GWh"],
}

# BFS canton number -> abbreviation (official numbering)
NUM2ABBR = dict(enumerate(
    "ZH BE LU UR SZ OW NW GL ZG FR SO BS BL SH AR AI SG GR AG TG TI VD VS NE GE JU".split(), start=1))
ABBR2NUM = {abbr: num for num, abbr in NUM2ABBR.items()}

# Figure D: all generation in the statistics. Before 1970 hydropower is not split, so it is
# net production + storage pumps - nuclear - other. "Other" holds fossil and waste, and before
# 1990 also biomass, solar and wind (they get their own columns from 1990).
GEN_COLORS = {
    "Hydro (not split)": "#aec7e8",
    "Hydro run-of-river": TECH_COLORS["Hydro run-of-river"],
    "Hydro storage": TECH_COLORS["Hydro storage"],
    "Nuclear": TECH_COLORS["Nuclear"],
    "Fossil + waste": "#9467bd",
    "Biomass (wood, biogas)": TECH_COLORS["Biomass (wood, biogas)"],
    "Wind": TECH_COLORS["Wind"],
    "Photovoltaic": TECH_COLORS["Photovoltaic"],
}
GEN_COLS = PROD_COLS | {"Fossil + waste": ["Production_other_total_GWh"]}
GROSS_PRODUCTION = ["Production_net_GWh", "Consumption_storage_pumps_GWh"]  # net + pumps = all generation

D1_Y_VALUES = [0, 20, 40, 60, 80]    # TWh
D2_Y_VALUES = [0.25, 0.5, 0.75]      # share of the yearly total

SHARE_COLS = ["Share of capacity", "Share of production"]
MW_TOOLTIP = alt.Tooltip("Power_MW:Q", format=",.0f")


# ---------------------------------------------------------------- LOAD + PREPARE
def load_data():
    """Return the plant register, the electricity statistics and the canton shapes."""
    plants = pd.read_csv(DATA / "Plants_cleaned.csv")
    stats = pd.read_csv(DATA / "Electricity_statistics.csv")  # "NA" -> NaN
    cantons = json.loads((DATA / "swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson").read_text())
    return plants, stats, cantons


def print_data_overview(plants, stats):
    print("Plants:", len(plants), "| years", plants.BeginningOfOperation.min(), "-", plants.BeginningOfOperation.max())
    print("Statistics years:", stats.Year.min(), "-", stats.Year.max())
    print("Empty values in plants:\n",
          plants[["Canton", "BeginningOfOperation", "TotalPower", "SubCategory"]].isna().sum())


def technology(plants):
    """Technology per plant; NaN for categories without a production column (fossil, waste, ...)."""
    tech = plants["SubCategory"].map(OTHER_TECH)
    hydro = plants["SubCategory"] == HYDRO
    storage = plants["PlantCategory"].isin(HYDRO_STORAGE_PLANTS)
    tech[hydro & storage] = "Hydro storage"
    tech[hydro & ~storage] = "Hydro run-of-river"
    return tech


def prepare_plants(plants):
    """Rename the year, convert kW to MW and add the technology (returns a new table)."""
    prepared = plants.rename(columns={"BeginningOfOperation": "Year"})
    prepared["Power_MW"] = prepared["TotalPower"] / 1000  # kW -> MW
    prepared["Technology"] = technology(prepared)
    return prepared


# ---------------------------------------------------------------- AGGREGATIONS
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


def capacity_by_canton(tech_plants):
    """Return MW per canton and technology, and MW per canton (with the BFS number for the map)."""
    by_canton = tech_plants.groupby(["Canton", "Technology"], as_index=False)["Power_MW"].sum()
    canton_total = by_canton.groupby("Canton", as_index=False)["Power_MW"].sum()
    canton_total["KANTONSNUM"] = canton_total["Canton"].map(ABBR2NUM)
    return by_canton, canton_total


def production_by_technology(stats):
    """Long table Year x Technology -> GWh; missing values count as 0."""
    prod = pd.DataFrame({"Year": stats.Year})
    for tech, cols in PROD_COLS.items():
        prod[tech] = stats[cols].sum(axis=1, min_count=1)  # NaN stays NaN unless one column has a value
    return prod.melt("Year", var_name="Technology", value_name="GWh").fillna({"GWh": 0})


def installed_capacity(tech_plants, last_year):
    """Running total of MW per year and technology from SHARES_FROM, including plants built earlier."""
    grid = pd.MultiIndex.from_product([range(SHARES_FROM, last_year + 1), TECH_ORDER], names=["Year", "Technology"])
    added = tech_plants.groupby(["Year", "Technology"])["Power_MW"].sum()
    cap_before = added[added.index.get_level_values("Year") < SHARES_FROM].groupby("Technology").sum()
    cap = added.reindex(grid, fill_value=0).reset_index()
    cap["Installed_MW"] = cap.groupby("Technology")["Power_MW"].cumsum() + cap["Technology"].map(cap_before).fillna(0)
    return cap


def share_of_total(values, years):
    return values / values.groupby(years).transform("sum") * 100


def capacity_vs_production(tech_plants, stats):
    """Per year and technology: share of installed capacity and share of production (%)."""
    cap = installed_capacity(tech_plants, int(stats.Year.max()))
    shares = cap.merge(production_by_technology(stats), on=["Year", "Technology"])
    shares["Share of capacity"] = share_of_total(shares["Installed_MW"], shares["Year"])
    shares["Share of production"] = share_of_total(shares["GWh"], shares["Year"])
    return shares


def generation_by_technology(stats):
    """Long table Year x Technology -> TWh for every year of the statistics."""
    gen = pd.DataFrame({"Year": stats.Year})
    for tech, cols in GEN_COLS.items():
        gen[tech] = stats[cols].sum(axis=1, min_count=1)
    hydro_split = gen[["Hydro run-of-river", "Hydro storage"]].notna().all(axis=1)
    hydro_total = stats[GROSS_PRODUCTION].sum(axis=1) - gen[["Nuclear", "Fossil + waste"]].fillna(0).sum(axis=1)
    gen["Hydro (not split)"] = hydro_total.where(~hydro_split)
    gen_long = gen.melt("Year", list(GEN_COLORS), var_name="Technology", value_name="GWh").fillna({"GWh": 0})
    gen_long["TWh"] = gen_long["GWh"] / 1000
    gen_long["Stack"] = gen_long["Technology"].map({tech: k for k, tech in enumerate(GEN_COLORS)})
    return gen_long


# ---------------------------------------------------------------- FIGURES
def tech_color():
    return alt.Color("Technology:N", scale=alt.Scale(domain=TECH_ORDER, range=list(TECH_COLORS.values())))


def figure_a(by_decade, total_year):
    """Time, capacity, technology: decade bars plus the running total."""
    bars = alt.Chart(by_decade).mark_bar().encode(
        x=alt.X("Decade:O", title="Decade of commissioning"),
        y=alt.Y("Power_MW:Q", title="Capacity added per decade (MW)"),
        color=tech_color(),
        tooltip=["Decade:O", "Technology:N", MW_TOOLTIP],
    )
    line = alt.Chart(total_year).mark_line(color="black").encode(
        x=alt.X("Year:Q", axis=None, scale=alt.Scale(zero=False)),
        y=alt.Y("Installed_MW:Q", title="Installed capacity, running total (MW)"),
    )
    return alt.layer(bars, line).resolve_scale(x="independent", y="independent").properties(
        width=700, height=300, title="A: per decade (bars) and running total (line)")


def figure_b(by_canton, canton_total, cantons):
    """Space, capacity, technology: map of totals beside bars per technology."""
    map_chart = alt.Chart(alt.Data(values=cantons["features"])).mark_geoshape(stroke="white").transform_lookup(
        lookup="properties.KANTONSNUM",
        from_=alt.LookupData(canton_total, "KANTONSNUM", ["Canton", "Power_MW"]),
    ).encode(
        color=alt.Color("Power_MW:Q", title="Capacity (MW)", scale=alt.Scale(scheme="oranges")),
        tooltip=["Canton:N", MW_TOOLTIP],
    ).project("mercator").properties(width=420, height=300, title="B1: installed capacity per canton")

    order = canton_total.sort_values("Power_MW", ascending=False)["Canton"].tolist()
    bars = alt.Chart(by_canton).mark_bar().encode(
        y=alt.Y("Canton:N", sort=order, title=None),
        x=alt.X("Power_MW:Q", title="Capacity (MW)"),
        color=tech_color(),
        tooltip=["Canton:N", "Technology:N", MW_TOOLTIP],
    ).properties(width=380, height=420, title="B2: capacity per canton and technology")
    return map_chart | bars


def figure_c(shares):
    """Share of capacity vs share of production, one small chart per technology."""
    shares_long = shares.melt(["Year", "Technology"], SHARE_COLS, var_name="Measure", value_name="Share_percent")
    return alt.Chart(shares_long).mark_line().encode(
        x=alt.X("Year:Q", scale=alt.Scale(zero=False), axis=alt.Axis(format="d")),
        y=alt.Y("Share_percent:Q", title="Share of total (%)"),
        color=alt.Color("Measure:N", scale=alt.Scale(range=["#d62728", "#1f77b4"])),
        strokeDash="Measure:N",
        tooltip=["Year:Q", "Technology:N", "Measure:N", alt.Tooltip("Share_percent:Q", format=".1f")],
    ).properties(width=220, height=150).facet(facet=alt.Facet("Technology:N", sort=TECH_ORDER), columns=3,
                                              title="C: share of installed capacity vs share of production")


def first_year(gen, techs):
    """First year in which any of `techs` has generation above 0."""
    return int(gen.loc[gen["Technology"].isin(techs) & (gen["TWh"] > 0), "Year"].min())


def split_lines(gen):
    """Thin lines with a short note where the statistics start a finer split (the colours jump there)."""
    splits = pd.DataFrame({
        "Year": [first_year(gen, ["Hydro run-of-river", "Hydro storage"]),
                 first_year(gen, ["Biomass (wood, biogas)", "Wind", "Photovoltaic"])],
        "Note": ["hydro split from here", "biomass, wind, solar split from here"],
    })
    rules = alt.Chart(splits).mark_rule(color="#222222", strokeWidth=0.7, opacity=0.6).encode(x="Year:Q")
    notes = alt.Chart(splits).mark_text(align="left", baseline="bottom", dx=3, fontSize=11, color="#222222").encode(
        x="Year:Q", y=alt.value(-4), text="Note:N")
    return [rules, notes]


def year_ticks(gen):
    """Every 10 years plus the last year of the data."""
    first, last = int(gen["Year"].min()), int(gen["Year"].max())
    decades = list(range(first - first % 10, last + 1, 10))
    return decades + ([last] if last not in decades else [])


def generation_area(gen, stack, y_title, y_format, y_values, title):
    """One stacked area chart of generation by technology, with the split years marked."""
    techs = list(GEN_COLORS)
    # Legend lists the domain top to bottom, the stack is built bottom up: reverse the legend
    # so its order matches the bands.
    legend_order = techs[::-1]
    area = alt.Chart(gen).mark_area().encode(
        x=alt.X("Year:Q", title=None, scale=alt.Scale(zero=False),
                axis=alt.Axis(format="d", values=year_ticks(gen), zindex=1,
                              gridWidth=0.5, gridDash=[3, 3])),   # light grey, unlike the dark split lines
        y=alt.Y("TWh:Q", stack=stack, title=y_title,
                axis=alt.Axis(format=y_format, values=y_values, zindex=1, grid=False)),
        color=alt.Color("Technology:N",
                        scale=alt.Scale(domain=legend_order, range=[GEN_COLORS[t] for t in legend_order])),
        order=alt.Order("Stack:Q"),
        tooltip=["Year:Q", "Technology:N", alt.Tooltip("TWh:Q", format=",.1f")],
    )
    return alt.layer(area, *split_lines(gen)).properties(
        width=700, height=250, title=alt.TitleParams(title, offset=18))


def figure_d1(gen):
    """Time, generation, technology: generation in TWh."""
    return generation_area(gen, "zero", "Generation (TWh)", ",.0f", D1_Y_VALUES,
                           "D1: electricity generation by technology")


def figure_d2(gen):
    """The same data as D1, as % of the yearly total. 0% and 100% are the chart edges, so not labelled."""
    return generation_area(gen, "normalize", "Share of generation (%)", "%", D2_Y_VALUES,
                           "D2: share of electricity generation by technology")


def save(chart, name):
    """Save as HTML, and as PNG when vl-convert-python is installed."""
    chart.save(OUT / f"{name}.html")
    if importlib.util.find_spec("vl_convert") is None:
        print(f"  (no PNG for {name}: vl-convert-python is not installed)")
    else:
        chart.save(OUT / f"{name}.png", scale_factor=2)
    print("saved", name)


# ---------------------------------------------------------------- CHECKS
def all_near_100(sums):
    return bool(((sums - 100).abs() < 1e-6).all())


def run_checks(plants, tech_plants, canton_total, total_year, shares, cantons, stats, gen):
    print("\n=== CHECKS ===")
    total_by_year = tech_plants.groupby("Year")["Power_MW"].sum().sum()
    print("1. total MW by year == by canton:", abs(total_by_year - canton_total.Power_MW.sum()) < 1e-6)

    odd_years = (plants.Year < FIRST_YEAR) | (plants.Year > LAST_STAT_YEAR)
    print(f"2. rows with year < {FIRST_YEAR} or > {LAST_STAT_YEAR}:", int(odd_years.sum()))

    print("3. running total only grows:", bool(total_year.Installed_MW.is_monotonic_increasing))

    sums = shares.groupby("Year")[SHARE_COLS].sum().round(6)
    has_production = shares.groupby("Year")["GWh"].sum() > 0
    print("4. shares sum to 100 in every year (capacity, production):",
          all_near_100(sums["Share of capacity"]), all_near_100(sums["Share of production"][has_production]),
          "(years without mapped production skipped)")

    mapped = {NUM2ABBR[f["properties"]["KANTONSNUM"]] for f in cantons["features"]}
    print("5. cantons in data without a map shape:", (set(canton_total.Canton) - mapped) or "none")

    last_year = shares.Year.max()
    last = shares[shares.Year == last_year].set_index("Technology")[SHARE_COLS].round(1)
    print("6. shares in", int(last_year), "(%):\n", last)

    gen_total = gen.groupby("Year")["GWh"].sum()
    gross = stats.set_index("Year")[GROSS_PRODUCTION].sum(axis=1)
    print("7. figure D bands add up to net production + pumps (max gap, GWh):",
          float((gen_total - gross).abs().max()))

    print("\nNote: the register holds only plants that exist today; closed plants are missing,")
    print("so capacity in earlier years is too low. kW and GWh are never compared directly, only shares.")


# ---------------------------------------------------------------- MAIN
def main():
    alt.data_transformers.disable_max_rows()
    OUT.mkdir(exist_ok=True)

    raw_plants, stats, cantons = load_data()
    print_data_overview(raw_plants, stats)

    plants = prepare_plants(raw_plants)
    print("Plants without a technology match (fossil, waste, ...):", plants.Technology.isna().sum())
    tech_plants = plants.dropna(subset=["Technology"])

    by_year = capacity_by_year(tech_plants)
    total_year = running_total(by_year)
    by_canton, canton_total = capacity_by_canton(tech_plants)
    shares = capacity_vs_production(tech_plants, stats)

    gen = generation_by_technology(stats)

    save(figure_a(capacity_by_decade(by_year), total_year), "figA_decade_and_running_total")
    save(figure_b(by_canton, canton_total, cantons), "figB_cantons")
    save(figure_c(shares), "figC_share_capacity_vs_production")
    save(figure_d1(gen), "figD1_generation_twh")
    save(figure_d2(gen), "figD2_generation_share")

    run_checks(plants, tech_plants, canton_total, total_year, shares, cantons, stats, gen)


if __name__ == "__main__":
    main()
