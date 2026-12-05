"""B.1 exploration figures on two A4 landscape pages.

Page 1: Figure 1, canton maps of new capacity per period (whole page).
Page 2: Figure 2, capacity added per decade and running total (top half; figure A of the exploration),
        Figure 3, electricity generation by technology (bottom half).

Uses the data and drawing helpers of fig1_capacity_maps.py, fig2_capacity_by_decade.py and
fig3_generation_by_technology.py (same folder).

Run:  .venv/bin/python scripts/build_exploration_pages.py
Output: figures/B1_page1_figure1.pdf and B1_page2_figures2_3.pdf, plus a .png of each
Reads only cleaned_data/.
"""
import json
import re
import textwrap
from pathlib import Path

import altair as alt
import pandas as pd
import vl_convert as vlc

import fig3_generation_by_technology as gen_fig   # Figure 3: generation area chart
import fig2_capacity_by_decade as decade_fig     # Figure 2: figure A of the exploration
import fig1_capacity_maps as cap_fig            # Figure 1: canton maps

SCRIPTS = Path(__file__).resolve().parent
DATA = SCRIPTS.parent / "cleaned_data"
OUT = SCRIPTS.parent / "figures"
PLANTS_FILE = DATA / "Plants_cleaned.csv"
CANTONS_FILE = DATA / "swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson"
STATS_FILE = DATA / "Electricity_statistics.csv"

# ------------------------------------------------------------------ PAGE (A4 landscape)
A4_W_PT, A4_H_PT = 841.89, 595.28          # exact A4 landscape in PDF points
PX_TO_PT = 0.75                            # 96 px per inch on screen, 72 pt per inch in a PDF
PAGE_W, PAGE_H = A4_W_PT / PX_TO_PT, A4_H_PT / PX_TO_PT     # 1122.5 x 793.7 px
# Page 2: a fixed white gap between the two figures; each figure gets half of the rest.
FIGURE_GAP = 40
BLOCK_H = (PAGE_H - FIGURE_GAP) / 2
PAD_TOP_BLOCK = {"left": 30, "right": 30, "top": 24, "bottom": 0}
PAD_BOTTOM_BLOCK = {"left": 30, "right": 30, "top": 0, "bottom": 20}
PAD = {"left": 30, "right": 30, "top": 24, "bottom": 20}
W = int(PAGE_W - PAD["left"] - PAD["right"])   # content width; whole px, as Vega rounds widths up
INK, GREY = cap_fig.INK, cap_fig.GREY
TITLE_SIZE, HEADING_SIZE, NOTE_SIZE = 22, 13, 11

# Figure 1: 4 x 2 maps. Switzerland is wide, so the page width sets the map size;
# the height left over is shared out as equal gaps between the parts.
MAPS_PER_ROW, MAP_GAP = 4, 10
MAP_OVERFLOW = 2                           # measured: each map's drawn bounds are 2 px wider than its box
MAP_W = (W - (MAPS_PER_ROW - 1) * MAP_GAP) // MAPS_PER_ROW - MAP_OVERFLOW
MAP_H = MAP_W * 0.65                       # box only; the shape keeps its true proportions
AREA_LEGEND_ROOM = gen_fig.LEGEND_ROOM
DECADE_LABEL_ANGLE = -45                   # Figure 2 x labels, slanted

TITLES = {
    1: "Figure 1: The Development of Electricity Infrastructure in Switzerland (1900–2026)",
    2: "Figure 2: Two building waves: hydropower in the 1960s, Solar PV in the 2020s",
    3: "Figure 3: Generation grew from {first:.0f} to {last:.0f} TWh, led by hydropower and nuclear",
}
MAPS_SUBTITLE = "New capacity (MW) by canton and period. The named canton built the most in that period."
PERIODS_NOTE = "Periods differ in length (20, 10 or 7 years). Longer periods add more MW."
REGISTER_NOTE = ("The register lists only plants operating today, closed plants are missing. "
                 "Plants built before 1900 are not shown.")
REGISTER_SOURCE = "Source: BFE / Pronovo, Elektrizitaetsproduktionsanlagen (opendata.swiss)"
SOURCES = {
    1: [PERIODS_NOTE + " " + REGISTER_NOTE, REGISTER_SOURCE + "; canton borders: swisstopo swissBOUNDARIES3D."],
    2: [REGISTER_NOTE, REGISTER_SOURCE + "."],
    3: ["Total includes electricity used for storage pumping.", gen_fig.SOURCES],
}


# ------------------------------------------------------------------ LOAD
def load_plants():
    plants = pd.read_csv(PLANTS_FILE).rename(columns={"BeginningOfOperation": "Year"})
    return plants.assign(MW=plants["TotalPower"] / 1000)        # register gives kW


def load_cantons():
    return json.loads(CANTONS_FILE.read_text(encoding="utf-8"))


def load_stats():
    return pd.read_csv(STATS_FILE)


# ------------------------------------------------------------------ TEXT
def text_block(lines, size, color=INK, weight="normal", width=W, x=0):
    """Left-aligned lines, wrapped to the content width, starting `x` px from the plot's left edge."""
    chars = int(width / (size * 0.5))
    wrapped = [w for line in lines for w in (textwrap.wrap(line, chars) or [""])]
    df = pd.DataFrame({"i": range(len(wrapped)), "t": wrapped})
    return alt.Chart(df).mark_text(align="left", baseline="top", fontSize=size, color=color,
                                   fontWeight=weight).encode(
        x=alt.value(x), y=alt.Y("i:O", axis=None), text="t:N").properties(
        width=width + x, height=size * 1.4 * len(wrapped))


def title(n, x=0, **numbers):
    """Figure title; numbers in {braces} are filled in from the data."""
    return text_block([TITLES[n].format(**numbers)], TITLE_SIZE, weight="bold", x=x)


def sources(n, x=0):
    return text_block(SOURCES[n], NOTE_SIZE, color=INK, x=x)


# ------------------------------------------------------------------ FIGURE 1: MAPS
def one_map(i, period, summary, label, wide):
    shapes = alt.NamedData(name="cantons")
    fill = alt.Chart(shapes).mark_geoshape(stroke=cap_fig.BORDER, strokeWidth=0.4).transform_lookup(
        lookup="properties.KANTONSNUM", from_=alt.LookupData(wide, "KANTONSNUM", [f"b{i}"])).encode(
        color=alt.Color(f"b{i}:N", scale=cap_fig.class_scale(), legend=None))
    return alt.layer(fill, *cap_fig.haloed_text(label)).project("mercator").properties(
        width=MAP_W, height=MAP_H,
        title=alt.TitleParams(period, subtitle=summary, anchor="start", fontSize=15, fontWeight="bold",
                              subtitleFontSize=10, subtitleColor=GREY, offset=4))


def map_grid(wide, national, top, centres, row_gap):
    maps = [one_map(i, period,
                    f"{national.loc[period, 'MW']:,.0f} MW · {national.loc[period, 'Plants']:,.0f} plants",
                    cap_fig.top_label(top.loc[period], centres), wide)
            for i, period in enumerate(cap_fig.PERIOD_LABELS)]
    rows = [alt.hconcat(*maps[k:k + MAPS_PER_ROW], spacing=MAP_GAP) for k in range(0, len(maps), MAPS_PER_ROW)]
    return alt.vconcat(*rows, spacing=row_gap)


def class_legend():
    swatches = pd.DataFrame({"Bin": list(cap_fig.CLASS_COLOURS)})
    half = cap_fig.SWATCH_SIZE ** 0.5 / 2
    swatches["x"] = [x + half for x in cap_fig.LEGEND_X]
    x_scale = alt.Scale(domain=[0, W])
    squares = alt.Chart(swatches).mark_square(size=cap_fig.SWATCH_SIZE, stroke=cap_fig.BORDER, strokeWidth=0.4,
                                              opacity=1).encode(
        x=alt.X("x:Q", axis=None, scale=x_scale), y=alt.value(9),
        color=alt.Color("Bin:N", scale=cap_fig.class_scale(), legend=None))
    names = alt.Chart(swatches).mark_text(align="left", dx=half + 4, fontSize=NOTE_SIZE, color=INK).encode(
        x=alt.X("x:Q", scale=x_scale), y=alt.value(9), text="Bin:N")
    return alt.layer(squares, names).properties(width=W - 8, height=18)


def figure1(m, gap):
    """Whole page: title, subtitle, legend, 8 maps, sources. `gap` spaces the parts to fill the page."""
    header = alt.vconcat(title(1), text_block([MAPS_SUBTITLE], HEADING_SIZE, weight="bold"),
                         class_legend(), spacing=12)
    page = alt.vconcat(header, map_grid(m["wide"], m["national"], m["top"], m["centres"], gap),
                       sources(1), spacing=gap)
    page = finish(page.resolve_scale(color="independent"))
    page.datasets = {"cantons": m["shapes"]}
    return page


# ------------------------------------------------------------------ FIGURE 3: AREA CHART
def y_axis_room(chart):
    """How far the y-axis (labels and title) sticks out left of the plot, in px."""
    svg = svg_of(finish(chart))
    return float(re.search(r'translate\(([\d.]+),', svg).group(1)) - PAD["left"]


# ------------------------------------------------------------------ FIGURE 2: FIGURE A OF THE EXPLORATION
def figure2(fig_a, chart_h, pad=PAD_TOP_BLOCK):
    """Decade bars and running total, from fig2_capacity_by_decade.py. The plot width is set so the chart,
    its right axis and its legend fill the page width; the left axis starts on the left line."""
    by_decade, total_year = fig_a
    chart = decade_fig.decade_chart(by_decade, total_year, width=W, height=chart_h, label_angle=DECADE_LABEL_ANGLE)
    over = svg_size(svg_of(finish(chart)))[0] - PAGE_W          # px too wide at plot width W
    chart = decade_fig.decade_chart(by_decade, total_year, width=W - over, height=chart_h,
                                 label_angle=DECADE_LABEL_ANGLE)
    room = y_axis_room(chart)
    return finish(alt.vconcat(title(2, -room), chart, sources(2, -room), spacing=12)
                  .resolve_legend(color="independent"), pad)


def figure3(gen, area_h, pad=PAD_BOTTOM_BLOCK):
    gen_fig.CHART_H = area_h
    gen_fig.CHART_W = W - AREA_LEGEND_ROOM
    room = y_axis_room(gen_fig.generation_chart(gen))
    # The y-axis starts on the page's left line, like the title and sources, so the plot is narrower.
    gen_fig.CHART_W = W - AREA_LEGEND_ROOM - room
    # The split-line notes sit in the blank space under the title line.
    totals = gen.groupby("Year")["TWh"].sum()          # first and last year of the statistics
    return finish(alt.vconcat(title(3, -room, first=totals.iloc[0], last=totals.iloc[-1]), gen_fig.generation_chart(gen), sources(3, -room), spacing=12)
                  .resolve_legend(color="independent"), pad)


# ------------------------------------------------------------------ PAGE BUILDING
def finish(chart, pad=PAD):
    """Page style; the legend stays next to its own chart, not beside the whole column."""
    return (chart.configure(background="white", font="Helvetica", view={"stroke": None})
            .configure_axis(labelColor=INK, titleColor=INK, domainColor="#999999",
                            labelFontSize=NOTE_SIZE, titleFontSize=NOTE_SIZE)
            .configure_legend(labelColor=INK)
            .configure_concat(spacing=12)
            .properties(padding=pad))


def svg_of(chart):
    return vlc.vegalite_to_svg(chart.to_dict())


def svg_size(svg):
    return tuple(float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())


def fit(build, target_h, start, per_unit):
    """Build the chart again so its height is `target_h`: `per_unit` px of height per unit of the knob."""
    svg = svg_of(build(start))
    knob = start + (target_h - svg_size(svg)[1]) / per_unit
    svg = svg_of(build(knob))
    return svg, knob


def prefix_ids(svg, prefix):
    """Two charts on one page must not share clip-path ids."""
    return re.sub(r'(id="|url\(#|href="#)', rf'\1{prefix}', svg)


def a4_page(parts, width, height):
    """Place SVG parts (svg, top y in px) on one A4 landscape page with a white sheet.
    width and height set the output size: points for the PDF, pixels for the PNG."""
    inner = []
    for k, (svg, y) in enumerate(parts):
        w, h = svg_size(svg)
        if w > PAGE_W + 0.5:
            raise ValueError(f"part {k + 1} is {w:.0f} px wide, wider than A4 ({PAGE_W:.0f} px)")
        body = prefix_ids(re.sub(r"^<\?xml[^>]*>\s*", "", svg), f"p{k}_")
        inner.append(re.sub(r"<svg", f'<svg x="0" y="{y:.2f}"', body, count=1))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{width}" height="{height}" viewBox="0 0 {PAGE_W:.2f} {PAGE_H:.2f}">'
            f'<rect width="{PAGE_W:.2f}" height="{PAGE_H:.2f}" fill="white"/>{"".join(inner)}</svg>')


def a4_pdf(parts, path):
    """Exact A4 landscape PDF page."""
    path.write_bytes(vlc.svg_to_pdf(a4_page(parts, A4_W_PT, A4_H_PT)))


def a4_png(parts, path, scale=2):
    """PNG of the same page, 1123 x 794 px times scale (same as the other figure PNGs)."""
    path.write_bytes(vlc.svg_to_png(a4_page(parts, f"{PAGE_W:.2f}", f"{PAGE_H:.2f}"), scale=scale))


def page_box(path):
    """Width and height of each PDF page in points, read from its MediaBox."""
    return [tuple(float(v) for v in box.split()[2:])
            for box in re.findall(rb"/MediaBox\s*\[([^\]]*)\]", path.read_bytes())]


def check_a4_landscape(path):
    boxes = page_box(path)
    ok = bool(boxes) and all(abs(w - A4_W_PT) < 0.5 and abs(h - A4_H_PT) < 0.5 for w, h in boxes)
    print(f"Check A4: {path.name}: {len(boxes)} page(s), {boxes[0][0]:.2f} x {boxes[0][1]:.2f} pt,",
          "A4 landscape" if ok else "NOT A4 landscape")
    return ok


# ------------------------------------------------------------------ MAIN
def main():
    alt.data_transformers.disable_max_rows()
    OUT.mkdir(exist_ok=True)

    cantons = load_cantons()
    plants, outside = cap_fig.split_by_period(load_plants())
    new = cap_fig.new_capacity(plants)
    maps = {"wide": cap_fig.canton_classes(new), "national": cap_fig.national_totals(plants),
            "top": cap_fig.top_canton(new), "centres": cap_fig.canton_centres(cantons),
            "shapes": cap_fig.light_shapes(cantons)}
    cap_fig.run_checks(new, maps["national"], maps["top"], maps["wide"], outside, cantons)
    raw_plants = pd.read_csv(PLANTS_FILE)
    by_decade, total_year, left_out = decade_fig.decade_data(raw_plants)
    decade_fig.run_checks(by_decade, total_year, left_out)
    gen = gen_fig.generation_by_technology(load_stats())
    gen_fig.run_checks(gen, load_stats())

    # Page 1: the map row gap and the 2 part gaps grow together (3 px of height per px of gap).
    page1, _ = fit(lambda gap: figure1(maps, gap), PAGE_H, 12, 3)
    parts1 = [(page1, 0)]
    path1 = OUT / "B1_page1_figure1.pdf"
    a4_pdf(parts1, path1)
    a4_png(parts1, path1.with_suffix(".png"))

    # Page 2: each figure fills its block; the chart height is the knob.
    top_half, _ = fit(lambda h: figure2((by_decade, total_year), h), BLOCK_H, 200, 1)
    bottom_half, _ = fit(lambda h: figure3(gen, h), BLOCK_H, 200, 1)
    parts2 = [(top_half, 0), (bottom_half, BLOCK_H + FIGURE_GAP)]
    path2 = OUT / "B1_page2_figures2_3.pdf"
    a4_pdf(parts2, path2)
    a4_png(parts2, path2.with_suffix(".png"))

    for path in (path1, path2):
        check_a4_landscape(path)
    print("saved", path1.name, "and", path2.name, "(+ .png)")


if __name__ == "__main__":
    main()
