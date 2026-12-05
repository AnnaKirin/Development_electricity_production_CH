"""Figure 2 (B.1): electricity generation by technology in Switzerland, 1960-2025 (TWh).

One A4 landscape page, static. Chart at the top, white space below.
Stacked areas of yearly generation; thin lines mark where the statistics start a finer split.

Run:  .venv/bin/python fig3_generation_by_technology.py
Output: figures/fig3_generation_by_technology.pdf and .html
Reads only cleaned_data/Electricity_statistics.csv.
"""
import re
import textwrap
from pathlib import Path

import altair as alt
import pandas as pd
import vl_convert as vlc

BASE = Path(__file__).resolve().parent.parent   # project folder
DATA = BASE / "cleaned_data"
OUT = BASE / "figures"
OUT_NAME = "fig3_generation_by_technology"
STATS_FILE = DATA / "Electricity_statistics.csv"

# ------------------------------------------------------------------ PAGE (A4 landscape)
A4_W_PT, A4_H_PT = 841.89, 595.28          # exact A4 landscape in PDF points
PX_TO_PT = 0.75                            # 96 px per inch on screen, 72 pt per inch in a PDF
PAGE_W, PAGE_H = A4_W_PT / PX_TO_PT, A4_H_PT / PX_TO_PT     # 1122.5 x 793.7 px
PAD = 30                                   # same page margin as fig1_capacity_maps
LEGEND_ROOM = 191                          # space right of the chart for the legend (fills the page width)
CHART_W = PAGE_W - 2 * PAD - LEGEND_ROOM
CHART_H = 300
INK, GREY = "#222222", "#666666"
TITLE = "Figure 2: Electricity generation by technology"
SOURCES = "Source: BFE, Swiss electricity statistics (Schweizerische Elektrizitätsstatistik), 1960–2025."

# ------------------------------------------------------------------ DATA CATEGORIES
# All generation in the statistics. Before 1970 hydropower is not split, so it is
# net production + storage pumps - nuclear - other. "Other" holds fossil and waste, and before
# 1990 also biomass, solar and wind (they get their own columns from 1990).
GEN_COLORS = {
    "Hydro (not split)": "#aec7e8",
    "Hydro run-of-river": "#1f77b4",
    "Hydro storage": "#17becf",
    "Nuclear": "#7f7f7f",
    "Fossil + waste": "#9467bd",
    "Biomass (wood, biogas)": "#8c564b",
    "Wind": "#2ca02c",
    "Photovoltaic": "#ff7f0e",
}
GEN_COLS = {
    "Hydro run-of-river": ["Production_run_of_river_GWh"],
    "Hydro storage": ["Production_storage_GWh"],
    "Nuclear": ["Production_nuclear_GWh"],
    "Photovoltaic": ["Production_photovoltaics_GWh"],
    "Wind": ["Production_wind_GWh"],
    "Biomass (wood, biogas)": ["Production_wood_GWh", "Production_biogas_GWh"],
    "Fossil + waste": ["Production_other_total_GWh"],
}
GROSS_PRODUCTION = ["Production_net_GWh", "Consumption_storage_pumps_GWh"]  # net + pumps = all generation
Y_VALUES = [0, 20, 40, 60, 80]             # TWh


# ------------------------------------------------------------------ DATA
def load_stats():
    return pd.read_csv(STATS_FILE)         # "NA" -> NaN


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


def first_year(gen, techs):
    """First year in which any of `techs` has generation above 0."""
    return int(gen.loc[gen["Technology"].isin(techs) & (gen["TWh"] > 0), "Year"].min())


def year_ticks(gen):
    """Every 10 years plus the last year of the data."""
    first, last = int(gen["Year"].min()), int(gen["Year"].max())
    decades = list(range(first - first % 10, last + 1, 10))
    return decades + ([last] if last not in decades else [])


# ------------------------------------------------------------------ CHECKS
def run_checks(gen, stats):
    gen_total = gen.groupby("Year")["GWh"].sum()
    gross = stats.set_index("Year")[GROSS_PRODUCTION].sum(axis=1)
    print("Check 1: bands add up to net production + pumps (max gap, GWh):",
          float((gen_total - gross).abs().max()))
    print("Check 2: years", int(gen.Year.min()), "-", int(gen.Year.max()))


# ------------------------------------------------------------------ CHART
def split_lines(gen):
    """Thin lines with a short note where the statistics start a finer split (the colours jump there)."""
    # The hydro line sits at the last year before the split (1969), where the "Hydro (not split)"
    # band starts to fall away, so the line marks the visible change.
    splits = pd.DataFrame({
        "Year": [first_year(gen, ["Hydro run-of-river", "Hydro storage"]) - 1,
                 first_year(gen, ["Biomass (wood, biogas)", "Wind", "Photovoltaic"])],
        "Note": ["hydro split from here", "biomass, wind, solar listed from here"],
    })
    # Each line runs from its note down to the top of the coloured areas, not through them.
    totals = gen.groupby("Year")["TWh"].sum()
    splits["Total"] = splits["Year"].map(totals)
    splits["Top"] = totals.max()                 # the y-axis ends at the highest yearly total
    rules = alt.Chart(splits).mark_rule(color=INK, strokeWidth=0.7, opacity=0.6).encode(
        x="Year:Q", y="Top:Q", y2="Total:Q")
    notes = alt.Chart(splits).mark_text(align="left", baseline="bottom", dx=3, fontSize=11, color=INK).encode(
        x="Year:Q", y=alt.value(-4), text="Note:N")
    return [rules, notes]


def generation_chart(gen):
    """Stacked area chart of generation in TWh, with the split years marked."""
    legend_order = list(GEN_COLORS)[::-1]   # legend top to bottom = bands top to bottom
    area = alt.Chart(gen).mark_area().encode(
        x=alt.X("Year:Q", title=None, scale=alt.Scale(zero=False),
                axis=alt.Axis(format="d", values=year_ticks(gen), zindex=1,
                              gridWidth=0.5, gridDash=[3, 3], gridColor="#dddddd")),
        # The axis ends at the highest yearly total (81 TWh in 2024), not rounded up to 90,
        # so the areas use the full height; the last label is 80.
        y=alt.Y("TWh:Q", stack="zero", title="Generation (TWh)",
                scale=alt.Scale(domain=[0, gen.groupby("Year")["TWh"].sum().max()], nice=False),
                axis=alt.Axis(format=",.0f", values=Y_VALUES, zindex=1, grid=False)),
        color=alt.Color("Technology:N", title=None,
                        scale=alt.Scale(domain=legend_order, range=[GEN_COLORS[t] for t in legend_order]),
                        legend=alt.Legend(labelFontSize=11, symbolType="square", symbolSize=150)),
        order=alt.Order("Stack:Q"),
        tooltip=["Year:Q", "Technology:N", alt.Tooltip("TWh:Q", format=",.1f")],
    )
    return alt.layer(area, *split_lines(gen)).properties(width=CHART_W, height=CHART_H)


def sources_line():
    lines = textwrap.wrap(SOURCES, 200)
    df = pd.DataFrame({"i": range(len(lines)), "t": lines})
    return alt.Chart(df).mark_text(align="left", baseline="top", fontSize=11, color=GREY).encode(
        x=alt.value(0), y=alt.Y("i:O", axis=None), text="t:N").properties(width=CHART_W, height=11 * 1.4 * len(lines))


# ------------------------------------------------------------------ PAGE
def build_page(gen):
    # Title in the same style as fig1_capacity_maps: 22 px, bold, dark ink, on the page's left line.
    title = alt.TitleParams(TITLE, anchor="start", frame="bounds", fontSize=22, fontWeight="bold",
                            color=INK, offset=34)        # room for the split-line notes
    return (alt.vconcat(generation_chart(gen), sources_line(), spacing=14, title=title)
            .configure(background="white", font="Helvetica", view={"stroke": None})
            .configure_axis(labelColor=INK, titleColor=INK, domainColor="#999999", labelFontSize=11,
                            titleFontSize=11)
            .configure_legend(labelColor=INK)
            .properties(padding={"left": PAD, "right": PAD, "top": 24, "bottom": 20}))


def a4_svg(chart):
    """SVG of the chart on an exact A4 landscape page: chart at the top left, white below and to the right."""
    svg = vlc.vegalite_to_svg(chart.to_dict())
    w, h = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    if w > PAGE_W + 0.5 or h > PAGE_H + 0.5:
        raise ValueError(f"chart {w:.0f} x {h:.0f} px is larger than A4 ({PAGE_W:.0f} x {PAGE_H:.0f} px)")
    svg = re.sub(r'width="[\d.]+" height="[\d.]+" viewBox="[^"]*"',
                 f'width="{A4_W_PT}" height="{A4_H_PT}" viewBox="0 0 {PAGE_W:.2f} {PAGE_H:.2f}"', svg, count=1)
    # White sheet behind the chart, so the space below it is white, not transparent.
    return re.sub(r'(<svg[^>]*>)', rf'\1<rect width="{PAGE_W:.2f}" height="{PAGE_H:.2f}" fill="white"/>',
                  svg, count=1)


def save(page):
    OUT.mkdir(exist_ok=True)
    page.save(OUT / f"{OUT_NAME}.html")
    (OUT / f"{OUT_NAME}.pdf").write_bytes(vlc.svg_to_pdf(a4_svg(page)))
    print(f"saved figures/{OUT_NAME}.pdf and .html")


def main():
    alt.data_transformers.disable_max_rows()
    stats = load_stats()
    gen = generation_by_technology(stats)
    run_checks(gen, stats)
    save(build_page(gen))


if __name__ == "__main__":
    main()
