"""Infographic 2: where and when new electricity capacity was built in Switzerland (1900-2026).

One A4 landscape page, static. Small multiples: one canton map per period.
Colour = NEW capacity commissioned in that period (MW), not total operating capacity.

Run:  .venv/bin/python fig1_capacity_maps.py
Output: figures/fig1_capacity_maps.pdf and figures/fig1_capacity_maps.png
Reads only cleaned_data/.
"""
import bisect
import json
import math
import re
import textwrap
from pathlib import Path

import altair as alt
import vl_convert as vlc
import pandas as pd

BASE = Path(__file__).resolve().parent.parent   # project folder
DATA = BASE / "cleaned_data"
OUT = BASE / "figures"
PX_TO_PT = 0.75                            # 96 px per inch on screen, 72 pt per inch in a PDF
PLANTS_FILE = DATA / "Plants_cleaned.csv"
CANTONS_FILE = DATA / "swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson"

# ------------------------------------------------------------------ PAGE LAYOUT (A4 landscape at 96 dpi)
PAGE_W, PAGE_H = 1123, 794
PAD = 30
W = PAGE_W - 2 * PAD                 # content width
INK, GREY, BORDER = "#222222", "#666666", "#8a8a8a"

MAP_W, MAP_H = 248, 161
MAPS_PER_ROW = 4
MAP_GAP, MAP_ROW_GAP = 10, 14
LEGEND_X = [0, 120, 230, 330, 440]   # left edge of each colour swatch in the legend
SWATCH_SIZE = 170                    # square area in px²
BARS_H = 120
BAR_GAP = 0.5                        # gap between bars, as a share of one step; first bar starts at x = 0
BAR_LEGEND_ROOM = 117                # space on the right of the bars for the technology legend
# Border points closer than this to the line between their neighbours are dropped.
# 1 px on a map is about 0.02 degrees, so 0.002 degrees cannot be seen.
SIMPLIFY_DEG = 0.002
COORD_DECIMALS = 4                   # 4 decimals of a degree is about 10 m

# ------------------------------------------------------------------ DATA CATEGORIES
CANTON_BY_NUM = dict(enumerate(
    "ZH BE LU UR SZ OW NW GL ZG FR SO BS BL SH AR AI SG GR AG TG TI VD VS NE GE JU".split(), start=1))

PERIODS = [(1900, 1919), (1920, 1939), (1940, 1959), (1960, 1979),
           (1980, 1999), (2000, 2009), (2010, 2019), (2020, 2026)]
PERIOD_LABELS = [f"{first}–{last}" for first, last in PERIODS]
# The bars use decades, labelled "1900s" so the labels fit inside the bars; the 2020s run to 2026.
DECADE_LABELS = [f"{start}s" for start in range(PERIODS[0][0], PERIODS[-1][1] + 1, 10)]

OTHER = "Other"
TECH_BY_SUBCATEGORY = {"Hydroelectric power": "Hydro", "Nuclear energy": "Nuclear",
                       "Photovoltaic": "Solar", "Wind energy": "Wind"}
TECH_COLOURS = {"Hydro": "#1f77b4", "Nuclear": "#7f7f7f", "Solar": "#e8b500", "Wind": "#2ca02c",
                OTHER: "#8c564b"}

# A canton with no plant in a period is "No new plants", kept apart from small values.
NO_NEW = "No new plants"
CLASS_COLOURS = {NO_NEW: "#e9e9e9", "under 10 MW": "#fff1bf", "10–100 MW": "#fdbb6c",
                 "100–500 MW": "#f17c25", "500 MW or more": "#b54708"}
CLASS_LIMITS_MW = [10, 100, 500]     # lower limits of the 3 highest classes
MW_CLASSES = list(CLASS_COLOURS)[1:]


# ------------------------------------------------------------------ LOAD
def load_plants():
    plants = pd.read_csv(PLANTS_FILE).rename(columns={"BeginningOfOperation": "Year"})
    return plants.assign(MW=plants["TotalPower"] / 1000)        # register gives kW


def load_cantons():
    return json.loads(CANTONS_FILE.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ PREPARE
def period_of(year):
    for (first, last), label in zip(PERIODS, PERIOD_LABELS):
        if first <= year <= last:
            return label
    return None


def split_by_period(plants):
    """Return (plants inside the periods, with Period and Group; plants outside the periods)."""
    dated = plants.assign(Period=plants["Year"].map(period_of))
    outside = dated[dated["Period"].isna()]
    inside = dated.dropna(subset=["Period"])
    return inside.assign(Group=inside["SubCategory"].map(TECH_BY_SUBCATEGORY).fillna(OTHER)), outside


def capacity_class(mw):
    if pd.isna(mw):
        return NO_NEW
    return MW_CLASSES[bisect.bisect_right(CLASS_LIMITS_MW, mw)]


def new_capacity(plants):
    """New MW and plant count per period and canton."""
    return plants.groupby(["Period", "Canton"]).agg(MW=("MW", "sum"), Plants=("MW", "size")).reset_index()


def canton_classes(new):
    """One row per canton: colour class b{i} and rounded MW mw{i} for each period i."""
    wide = pd.DataFrame({"KANTONSNUM": list(CANTON_BY_NUM)})
    wide["Canton"] = wide["KANTONSNUM"].map(CANTON_BY_NUM)
    for i, period in enumerate(PERIOD_LABELS):
        mw = wide["Canton"].map(new[new["Period"] == period].set_index("Canton")["MW"])
        wide[f"b{i}"] = mw.map(capacity_class)
        wide[f"mw{i}"] = mw.fillna(0).round(0)
    return wide


def decade_of(year):
    return f"{year - year % 10}s"


def national_totals(plants):
    return (plants.groupby("Period").agg(MW=("MW", "sum"), Plants=("MW", "size"))
            .reindex(PERIOD_LABELS))


def top_canton(new):
    """The canton with the most new MW in each period."""
    return new.loc[new.groupby("Period")["MW"].idxmax()].set_index("Period")


def outer_rings(geometry):
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    return [polygon[0] for polygon in polygons]


def box_centre(feature):
    """Centre of the bounding box of the largest ring, plus the ring size."""
    ring = max(outer_rings(feature["geometry"]), key=len)
    xs, ys = [pt[0] for pt in ring], [pt[1] for pt in ring]
    return {"lon": (min(xs) + max(xs)) / 2, "lat": (min(ys) + max(ys)) / 2, "n": len(ring)}


def simplify_line(points, tolerance):
    """Douglas-Peucker: keep only points further than `tolerance` from the line between kept neighbours."""
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        farthest, farthest_dist = None, tolerance
        for k in range(first + 1, last):
            x, y = points[k]
            dist = abs(dy * (x - x1) - dx * (y - y1)) / length if length else math.hypot(x - x1, y - y1)
            if dist > farthest_dist:
                farthest, farthest_dist = k, dist
        if farthest is not None:
            keep[farthest] = True
            stack += [(first, farthest), (farthest, last)]
    return [point for point, kept in zip(points, keep) if kept]


def simplify_ring(ring):
    """Simplified, rounded ring; a ring that would collapse below 4 points keeps all its points."""
    simple = simplify_line(ring, SIMPLIFY_DEG)
    return [[round(x, COORD_DECIMALS), round(y, COORD_DECIMALS)] for x, y in (simple if len(simple) >= 4 else ring)]


def light_shapes(cantons):
    """Canton features with lighter borders, for drawing only (centres and checks use the full shapes)."""
    def simplify(geometry):
        if geometry["type"] == "Polygon":
            return {"type": "Polygon", "coordinates": [simplify_ring(r) for r in geometry["coordinates"]]}
        return {"type": "MultiPolygon",
                "coordinates": [[simplify_ring(r) for r in polygon] for polygon in geometry["coordinates"]]}
    return [{**feature, "geometry": simplify(feature["geometry"])} for feature in cantons["features"]]


def canton_centres(cantons):
    """Label spot per canton; a canton in several parts uses its largest part."""
    rows = [{**box_centre(f), "Canton": CANTON_BY_NUM[f["properties"]["KANTONSNUM"]]}
            for f in cantons["features"]]
    return pd.DataFrame(rows).sort_values("n", ascending=False).drop_duplicates("Canton").set_index("Canton")


# ------------------------------------------------------------------ CHECKS
def run_checks(new, national, top, wide, outside, cantons):
    canton_sums = new.groupby("Period")["MW"].sum().reindex(national.index)
    print("Check 1: canton sums equal national sums per period:",
          bool((canton_sums - national["MW"]).abs().max() < 1e-6))
    shape_nums = {f["properties"]["KANTONSNUM"] for f in cantons["features"]}
    print("Check 2: every canton has a shape:", set(CANTON_BY_NUM) == shape_nums)
    print(f"Check 3: plants before 1900 left out: {len(outside)} ({outside.MW.sum():.0f} MW)")
    print("Check 4: cantons per colour class and period")
    counts = pd.DataFrame({period: wide[f"b{i}"].value_counts() for i, period in enumerate(PERIOD_LABELS)})
    print(counts.reindex(list(CLASS_COLOURS)).fillna(0).astype(int).to_string())
    print(national.assign(Top=top["Canton"], TopMW=top["MW"].round(0)).round(0).to_string())


# ------------------------------------------------------------------ MAPS (space x time x capacity)
def class_scale():
    return alt.Scale(domain=list(CLASS_COLOURS), range=list(CLASS_COLOURS.values()))


def haloed_text(data):
    """Bold label with a white halo under it, placed by lon/lat. Returns the two layers."""
    position = dict(longitude="lon:Q", latitude="lat:Q", text="t:N")
    halo = alt.Chart(data).mark_text(fontSize=10, fontWeight="bold", color="white", stroke="white",
                                     strokeWidth=3).encode(**position)
    text = alt.Chart(data).mark_text(fontSize=10, fontWeight="bold", color=INK).encode(**position)
    return [halo, text]


def top_label(top_row, centres):
    canton = top_row.Canton
    return pd.DataFrame([{"lon": centres.loc[canton, "lon"], "lat": centres.loc[canton, "lat"],
                          "t": f"{canton} {top_row.MW:,.0f}"}])


def one_map(i, period, shapes, wide, summary, label):
    fill = alt.Chart(shapes).mark_geoshape(stroke=BORDER, strokeWidth=0.4).transform_lookup(
        lookup="properties.KANTONSNUM", from_=alt.LookupData(wide, "KANTONSNUM", [f"b{i}", f"mw{i}"])).encode(
        color=alt.Color(f"b{i}:N", scale=class_scale(), legend=None))
    return alt.layer(fill, *haloed_text(label)).project("mercator").properties(
        width=MAP_W, height=MAP_H,
        title=alt.TitleParams(period, subtitle=summary, anchor="start", fontSize=15, fontWeight="bold",
                              subtitleFontSize=10, subtitleColor=GREY, offset=4))


def map_grid(cantons, wide, national, top, centres):
    shapes = alt.NamedData(name="cantons")          # the shapes are attached once, to the page
    maps = [one_map(i, period, shapes, wide,
                    f"{national.loc[period, 'MW']:,.0f} MW · {national.loc[period, 'Plants']:,.0f} plants",
                    top_label(top.loc[period], centres))
            for i, period in enumerate(PERIOD_LABELS)]
    rows = [alt.hconcat(*maps[k:k + MAPS_PER_ROW], spacing=MAP_GAP) for k in range(0, len(maps), MAPS_PER_ROW)]
    return alt.vconcat(*rows, spacing=MAP_ROW_GAP)


def legend():
    half = SWATCH_SIZE ** 0.5 / 2         # squares are drawn around x, so shift them to start at x
    swatches = pd.DataFrame({"Bin": list(CLASS_COLOURS), "x": [x + half for x in LEGEND_X]})
    x_scale = alt.Scale(domain=[0, W])
    squares = alt.Chart(swatches).mark_square(size=SWATCH_SIZE, stroke=BORDER, strokeWidth=0.4, opacity=1).encode(
        x=alt.X("x:Q", axis=None, scale=x_scale), y=alt.value(9),
        color=alt.Color("Bin:N", scale=class_scale(), legend=None))
    names = alt.Chart(swatches).mark_text(align="left", dx=half + 4, fontSize=11, color=INK).encode(
        x=alt.X("x:Q", scale=x_scale), y=alt.value(9), text="Bin:N")
    return alt.layer(squares, names).properties(width=W - 8, height=18)


# ------------------------------------------------------------------ NATIONAL BARS (time x capacity x technology)
def national_bars(plants):
    """New MW per decade and technology for all of Switzerland, with the decade total on top."""
    techs = list(TECH_COLOURS)
    plants = plants.assign(Decade=plants["Year"].map(decade_of))
    by_tech = plants.groupby(["Decade", "Group"], as_index=False)["MW"].sum()
    by_decade = plants.groupby("Decade", as_index=False)["MW"].sum()
    x = alt.X("Decade:N", sort=DECADE_LABELS, title=None,
              scale=alt.Scale(paddingInner=BAR_GAP, paddingOuter=0), axis=alt.Axis(labelAngle=0, labelFontSize=11, ticks=False))
    bars = alt.Chart(by_tech).mark_bar().encode(
        x=x,
        y=alt.Y("MW:Q", axis=None),
        color=alt.Color("Group:N", sort=techs, scale=alt.Scale(domain=techs, range=list(TECH_COLOURS.values())),
                        title=None,
                        legend=alt.Legend(orient="right", labelFontSize=11, symbolType="square", symbolSize=150)),
        order=alt.Order("order:Q")).transform_calculate(
        order="indexof(" + json.dumps(techs) + ", datum.Group)")
    totals = alt.Chart(by_decade).mark_text(dy=-6, baseline="bottom", fontSize=10, fontWeight="bold",
                                                         color=INK).encode(
        x=x, y="MW:Q", text=alt.Text("MW:Q", format=",.0f"))
    return (bars + totals).properties(
        width=W - BAR_LEGEND_ROOM, height=BARS_H,
        title=alt.TitleParams("New capacity (MW) added per decade in Switzerland, by technology.", anchor="start", fontSize=13,
                              fontWeight="bold"))


# ------------------------------------------------------------------ TEXT
def text_block(lines, chars, size=11, color=INK, weight="normal"):
    """Left-aligned text, each line wrapped at `chars` characters."""
    wrapped = [w for line in lines for w in (textwrap.wrap(line, chars) or [""])]
    df = pd.DataFrame({"i": range(len(wrapped)), "t": wrapped})
    return alt.Chart(df).mark_text(align="left", baseline="top", fontSize=size, color=color, fontWeight=weight).encode(
        x=alt.value(0), y=alt.Y("i:O", axis=None), text="t:N").properties(width=W, height=size * 1.4 * len(wrapped))


def title():
    return text_block(["Figure 1: The Development of Electricity Infrastructure in Switzerland (1900–2026)"],
                      120, size=22, weight="bold")


def maps_subtitle():
    return text_block(["New capacity (MW) by canton and period. The named canton built the most in that period."],
                      140, size=13, weight="bold")


def footer():
    return text_block([
        "The register lists only plants operating today, closed plants are missing. "
        "Plants built before 1900 are not shown.",
        "Sources: BFE / Pronovo, Elektrizitaetsproduktionsanlagen (opendata.swiss); "
        "canton borders: swisstopo swissBOUNDARIES3D."],
        200, size=11, color=GREY)


# ------------------------------------------------------------------ PAGE
def without_config(chart):
    """Copy of a chart with its config removed, so it can sit inside a concat."""
    chart = chart.copy()
    chart.config = alt.Undefined
    return chart


def build_page(parts):
    return (alt.vconcat(*parts, spacing=12).resolve_scale(color="independent")
            .configure(background="white", font="Helvetica", view={"stroke": None})
            .configure_axis(labelColor=INK, titleColor=INK, domainColor="#999999")
            .properties(padding={"left": PAD, "right": PAD, "top": 24, "bottom": 20}))


def save(page):
    OUT.mkdir(exist_ok=True)
    page.save(OUT / "fig1_capacity_maps.png", scale_factor=2)
    save_pdf(page, OUT / "fig1_capacity_maps.pdf")
    print("saved figures/fig1_capacity_maps.pdf and .png")


def save_pdf(chart, path):
    """PDF at true size: 1 px = 0.75 pt, so the page fits A4.
    Altair's scale_factor is ignored for PDF, so the SVG width/height are scaled instead."""
    svg = vlc.vegalite_to_svg(chart.to_dict())
    svg = re.sub(r'width="([\d.]+)" height="([\d.]+)"',
                 lambda m: f'width="{float(m[1]) * PX_TO_PT}" height="{float(m[2]) * PX_TO_PT}"', svg, count=1)
    path.write_bytes(vlc.svg_to_pdf(svg))


def main():
    alt.data_transformers.disable_max_rows()
    cantons = load_cantons()
    plants, outside = split_by_period(load_plants())
    new = new_capacity(plants)
    wide = canton_classes(new)
    national = national_totals(plants)
    top = top_canton(new)

    run_checks(new, national, top, wide, outside, cantons)

    page = build_page([
        without_config(title()),
        without_config(maps_subtitle()),
        legend(),
        map_grid(cantons, wide, national, top, canton_centres(cantons)),
        national_bars(plants),
        without_config(footer()),
    ])
    # Shapes stored once by name: inline copies made every chart step copy 7 MB (minutes to run).
    page.datasets = {"cantons": light_shapes(cantons)}
    save(page)


if __name__ == "__main__":
    main()
