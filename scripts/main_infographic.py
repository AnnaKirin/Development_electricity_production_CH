"""Main infographic (B.2): one A4 landscape page, static (refactored copy of infographic 5, same output).

01  Which technology leads each canton through time: 6 small maps in 2 rows (1970, 1980, 2000 | 2014, 2022, 2025).
    Colour = technology with the most installed MW in the canton, counting plants commissioned up to that year.
    Natural gas, crude oil and waste form one group "Fossil + waste". Wind is left out (0.2% of production).
    Black edge = the canton's leading technology changed since the previous map.
02  National production mix: 100% stacked area, share of each year's TWh by technology (1970-2025).
    Same groups and colours as the maps. Thin white lines mark the map years and 25% / 75%.

Run:    .venv/bin/python main_infographic.py
Output: figures/main_infographic.pdf and figures/main_infographic.png
Reads only cleaned_data/.
"""
import itertools
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import altair as alt
import vl_convert as vlc
import numpy as np
import pandas as pd

# ------------------------------------------------------------------ CONSTANTS
BASE = Path(__file__).resolve().parent     # scripts
DATA = BASE.parent / "cleaned_data"        # project folder / cleaned_data
OUT = BASE.parent / "figures"              # project folder / figures
OUT_NAME = "main_infographic"
PX_TO_PT = 0.75                            # 96 px per inch on screen, 72 pt per inch in a PDF

PAGE_W, PAGE_H = 1123, 794                 # A4 landscape at 96 dpi
PAD = 29
W = PAGE_W - 2 * PAD
TEXT_W = W - 44
INK, LINE = "#222222", "#bbbbbb"
TITLE_SIZE, HEADING_SIZE, BODY_SIZE = 20, 14, 11

YEARS = [1970, 1980, 2000, 2014, 2022, 2025]   # 2010 and 2018 dropped: fewest changes
ROWS = [YEARS[:3], YEARS[3:]]
START_YEAR = YEARS[0]                          # no hydro split in the statistics before 1970
N_CANTONS = 26

FW = "Fossil + waste"
NONE = "No recorded plants"
TECH = {"Hydroelectric power": "Hydropower", "Nuclear energy": "Nuclear", "Photovoltaic": "Solar PV",
        "Biomass": "Biomass", "Natural gas": FW, "Crude oil": FW, "Waste": FW}   # wind is not mapped
# One colour per group, shared by the maps and chart 02. Checked with cvd_check (colour-blind simulation):
# light hydro blue (not dominant), mid grey only for "no plants", dark brown differs from the grey in lightness.
COLOURS = {"Hydropower": "#73a9d8", "Nuclear": "#a64d8f", FW: "#6b4a2b",
           "Biomass": "#a6d96a", "Solar PV": "#ec7813", NONE: "#9e9e9e"}
GROUPS = ["Hydropower", "Nuclear", FW, "Biomass", "Solar PV"]       # chart 02, bottom -> top
MIX_COLUMNS = {"Hydropower": ["Production_run_of_river_GWh", "Production_storage_GWh"],
               "Nuclear": ["Production_nuclear_GWh"],
               FW: ["Production_other_total_GWh"],   # fossil and waste are only split from 1990
               "Biomass": ["Production_wood_GWh", "Production_biogas_GWh"],
               "Solar PV": ["Production_photovoltaics_GWh"]}

CANTON_ABBR = dict(enumerate("ZH BE LU UR SZ OW NW GL ZG FR SO BS BL SH AR AI SG GR AG TG TI VD VS NE GE JU".split(),
                             start=1))
CELL_GAP = 20
CELL_W = (W - 31 - 2 * CELL_GAP) // 3      # 3 maps fill the width (Vega adds 31 px to the page)
MAP_H = 182
NOTE_H = 15
ROW_GAP = 10
AREA_W, AREA_H = W - 134, 216
LABEL_GAP_PX = 13                          # min. vertical distance between chart 02 end labels
NO_FRAME = alt.ViewBackground(stroke=None)
TECH_SCALE = alt.Scale(domain=list(COLOURS), range=list(COLOURS.values()))
SHARE_SCALE = alt.Scale(domain=[0, 1], nice=False)

# Helvetica character widths (per 1000 em), to place text pieces next to each other
_LOWER = "abcdefghijklmnopqrstuvwxyz"
HELVETICA = dict(zip(" (),./:;3BDEFNOPRSU", [278, 333, 333, 278, 278, 278, 278, 278, 556, 667, 722, 667, 611,
                                             722, 778, 667, 722, 667, 722]))
HELVETICA.update(zip(_LOWER, [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833,
                              556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]))
HELVETICA_BOLD = dict(zip(" +;ABCDEFGHINPRSV", [278, 584, 333, 722, 722, 722, 722, 667, 611, 778, 722, 278,
                                                722, 667, 722, 667, 667]))
HELVETICA_BOLD.update(zip(_LOWER, [556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889,
                                   611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500]))


def text_width(text, size=BODY_SIZE, bold=True):
    """Width of Helvetica text in px."""
    widths = HELVETICA_BOLD if bold else HELVETICA
    return sum(widths.get(ch, 600) for ch in text) * size / 1000


# ------------------------------------------------------------------ LOAD
def load_plants():
    plants = pd.read_csv(DATA / "Plants_cleaned.csv",
                         usecols=["Canton", "BeginningOfOperation", "TotalPower", "SubCategory"],
                         dtype={"Canton": "category", "SubCategory": "category"}
                         ).rename(columns={"BeginningOfOperation": "Year"})
    return plants.assign(MW=plants["TotalPower"] / 1000,                       # register gives kW
                         Tech=plants["SubCategory"].astype(str).map(TECH))     # wind -> NaN, dropped later


def load_stats():
    return pd.read_csv(DATA / "Electricity_statistics.csv")


def load_canton_features():
    """Canton shapes, simplified, with only the canton number kept."""
    with open(DATA / "swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson") as fh:
        raw = json.load(fh)
    features = []
    for f in raw["features"]:
        geometry = simplify_geometry(f["geometry"])
        if geometry:
            features.append({"type": "Feature", "geometry": geometry,
                             "properties": {"KANTONSNUM": f["properties"]["KANTONSNUM"]}})
    return features


# ------------------------------------------------------------------ GEOMETRY
def simplify_geometry(geom, decimals=2):
    """Round lon/lat (0.01° ≈ 1 km, under 1 px here) and drop repeated points.
    The full file has ~194,000 points; drawn 12 times it made rendering very slow."""
    def ring(points):
        out = []
        for x, y, *_ in points:
            p = [round(x, decimals), round(y, decimals)]
            if not out or p != out[-1]:
                out.append(p)
        if out and out[0] != out[-1]:
            out.append(out[0])
        return out if len(out) >= 4 else None

    def polygon(rings):
        kept = [ring(r) for r in rings]
        return [r for r in kept if r] if kept[0] else None

    if geom["type"] == "Polygon":
        p = polygon(geom["coordinates"])
        return {"type": "Polygon", "coordinates": p} if p else None
    parts = [q for q in (polygon(p) for p in geom["coordinates"]) if q]
    return {"type": "MultiPolygon", "coordinates": parts} if parts else None


def polygons(feature):
    """The feature's polygons (each a list of rings), for Polygon and MultiPolygon alike."""
    geom = feature["geometry"]
    return geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]


def _mercator(lon, lat):
    return math.radians(lon), -math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


class MercatorFit:
    """Pixel copy of Vega's mercator projection fitted to the shapes, so labels can use pixel positions."""

    def __init__(self, features, width, height):
        pts = [_mercator(x, y) for f in features for poly in polygons(f) for ring in poly for x, y in ring]
        self.x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        self.y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
        self.k = min(width / (x1 - self.x0), height / (y1 - self.y0))
        self.ox = (width - self.k * (x1 - self.x0)) / 2
        self.oy = (height - self.k * (y1 - self.y0)) / 2

    def to_px(self, lon, lat):
        x, y = _mercator(lon, lat)
        return self.ox + self.k * (x - self.x0), self.oy + self.k * (y - self.y0)


def canton_point(features, abbr):
    """Mean of the vertices of the canton's largest polygon part (a point inside most cantons)."""
    num = {v: k for k, v in CANTON_ABBR.items()}[abbr]
    outer_rings = [poly[0] for f in features if f["properties"]["KANTONSNUM"] == num for poly in polygons(f)]
    if not outer_rings:
        raise ValueError(f"no shape for canton {abbr}")
    ring = max(outer_rings, key=len)
    return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)


# ------------------------------------------------------------------ LEADING TECHNOLOGY PER CANTON
def canton_leaders(plants, years):
    """One row per canton. L{i}: technology with most MW up to years[i]; C{i}: 1 if it changed since years[i-1]."""
    wide = pd.DataFrame({"KANTONSNUM": list(CANTON_ABBR)})
    wide["Canton"] = wide["KANTONSNUM"].map(CANTON_ABBR)
    for i, year in enumerate(years):
        mw = (plants[plants["Year"] <= year].groupby(["Canton", "Tech"], observed=True)["MW"]
              .sum().unstack(fill_value=0))
        wide[f"L{i}"] = wide["Canton"].map(mw.idxmax(axis=1)).fillna(NONE)
        wide[f"C{i}"] = 0 if i == 0 else (wide[f"L{i}"] != wide[f"L{i - 1}"]).astype(int)
    return wide


def map_note(wide, i):
    """Short note under a map, worked out from the data ("" = no note)."""
    if YEARS[i] == 2014:
        return f"Solar PV leads {int((wide[f'L{i}'] == 'Solar PV').sum())} cantons"
    if i == len(YEARS) - 1:
        new_pv = int(((wide[f"C{i}"] == 1) & (wide[f"L{i}"] == "Solar PV")).sum())
        return f"+{new_pv} cantons led by Solar PV since {YEARS[i - 1]}"
    return ""


# ------------------------------------------------------------------ MAP ANNOTATIONS
@dataclass(frozen=True)
class Annotation:
    """Technology name on one map, with a line to a canton of that technology."""
    year: int
    label: str
    canton: str
    side: str        # "left": text starts at the cell's left edge; "right": text ends at its right edge
    y: float         # middle of the text, px from the top of the map


# Each technology is named once. Positions found by a search: every label is >= 6 px from the map.
ANNOTATIONS = [
    Annotation(1970, "Hydropower", "NE", "left", 36),
    Annotation(1970, NONE, "AR", "right", 162),        # south-east corner is empty
    Annotation(1980, "Nuclear", "AG", "left", 62),
    Annotation(2000, FW, "NE", "left", 36),
    Annotation(2014, "Solar PV", "TG", "right", 30),
]


def check_annotations(annotations, wide):
    """Every line must point at a canton of the named technology."""
    for a in annotations:
        leader = wide.loc[wide["Canton"] == a.canton, f"L{YEARS.index(a.year)}"].item()
        if leader != a.label:
            raise ValueError(f"{a.year}: {a.canton} is {leader}, not {a.label}")


def annotation_geometry(a, target):
    """Pixel positions of the text and of its line, which leaves from the text end facing the target."""
    tx, ty = target
    w = text_width(a.label)
    lx = 0 if a.side == "left" else CELL_W
    near = w + 3 if a.side == "left" else CELL_W - w - 3
    if abs(tx - near) > abs(ty - a.y):                 # target mostly sideways -> from the text end
        sx, sy = near, a.y
    else:                                              # otherwise from below / above the middle of the text
        sx, sy = (w / 2 if a.side == "left" else CELL_W - w / 2), a.y + (6 if a.y < ty else -6)
    return {"t": a.label, "lx": lx, "ly": a.y, "sx": sx, "sy": sy, "tx": tx, "ty": ty, "a": a.side}


def annotation_layers(annotations, features, fit):
    if not annotations:
        return []
    d = pd.DataFrame([annotation_geometry(a, fit.to_px(*canton_point(features, a.canton))) for a in annotations])
    line = alt.Chart(d).mark_rule(color=INK, strokeWidth=0.8).encode(
        x=alt.X("sx:Q", scale=None), y=alt.Y("sy:Q", scale=None), x2="tx:Q", y2="ty:Q")
    labels = [alt.Chart(d.iloc[[k]]).mark_text(align=r["a"], baseline="middle", fontSize=BODY_SIZE,
                                               fontWeight="bold", color=COLOURS[r["t"]]).encode(
        x=alt.X("lx:Q", scale=None), y=alt.Y("ly:Q", scale=None), text="t:N") for k, r in d.iterrows()]
    return [line, *labels]


# ------------------------------------------------------------------ 01  MAPS
SHAPES = alt.NamedData(name="cantons")   # stored once on the page; inline values were copied at every concat


def year_label(year):
    """Year in the empty top-left corner of the map."""
    return alt.Chart(pd.DataFrame({"t": [str(year)]})).mark_text(
        align="left", baseline="top", fontSize=HEADING_SIZE, fontWeight="bold", color=INK).encode(
        x=alt.value(0), y=alt.value(2), text="t:N")


def note_row(note):
    return alt.Chart(pd.DataFrame({"l": [note]})).mark_text(
        align="left", baseline="middle", fontSize=BODY_SIZE, color=INK).encode(
        x=alt.value(0), y=alt.value(NOTE_H / 2), text="l:N").properties(width=CELL_W, height=NOTE_H, view=NO_FRAME)


def canton_map(wide, i, extra_layers):
    lookup = lambda col: alt.LookupData(wide, "KANTONSNUM", [col])
    fill = alt.Chart(SHAPES).mark_geoshape(stroke="white", strokeWidth=0.5).transform_lookup(
        lookup="properties.KANTONSNUM", from_=lookup(f"L{i}")).encode(
        color=alt.Color(f"L{i}:N", scale=TECH_SCALE, legend=None))
    # slight white edge under the black one, only on Fossil + waste cantons (dark fill hides the black edge)
    halo = alt.Chart(SHAPES).mark_geoshape(fill=None, stroke="white", strokeWidth=1.8).transform_lookup(
        lookup="properties.KANTONSNUM", from_=alt.LookupData(wide, "KANTONSNUM", [f"C{i}", f"L{i}"])
        ).transform_filter(f"datum.C{i} == 1 && datum.L{i} == '{FW}'")
    edge = alt.Chart(SHAPES).mark_geoshape(fill=None, stroke="black", strokeWidth=1).transform_lookup(
        lookup="properties.KANTONSNUM", from_=lookup(f"C{i}")).transform_filter(f"datum.C{i} == 1")
    return alt.layer(fill, halo, edge, *extra_layers, year_label(YEARS[i])).project("mercator").properties(
        width=CELL_W, height=MAP_H, view=NO_FRAME)


def map_grid(wide, features):
    fit = MercatorFit(features, CELL_W, MAP_H)
    rows = []
    for row_years in ROWS:
        idx = [YEARS.index(y) for y in row_years]
        notes = [map_note(wide, i) for i in idx]
        cells = []
        for i, note in zip(idx, notes):
            here = [a for a in ANNOTATIONS if a.year == YEARS[i]]
            m = canton_map(wide, i, annotation_layers(here, features, fit))
            cells.append(alt.vconcat(m, note_row(note), spacing=0) if any(notes) else m)   # no empty note row
        rows.append(alt.hconcat(*cells, spacing=CELL_GAP))
    return alt.vconcat(*rows, spacing=ROW_GAP)


# ------------------------------------------------------------------ 02  NATIONAL PRODUCTION MIX
def generation_mix(stats):
    """TWh per year and technology group, from START_YEAR. NA = not yet recorded = 0."""
    s = stats[stats["Year"] >= START_YEAR]
    mix = pd.DataFrame({"Year": s["Year"]})
    for group, columns in MIX_COLUMNS.items():
        mix[group] = s[columns].fillna(0).sum(axis=1) / 1000
    return mix


def largest_remainder_percent(fractions):
    """Whole-number percentages that add up to exactly 100."""
    raw = fractions * 100
    pct = raw.astype(int)
    pct[(raw - pct).sort_values(ascending=False).index[:100 - pct.sum()]] += 1
    return pct


def end_labels(mix):
    """Last-year label per band, at the band's middle; thin top bands are pushed up to keep LABEL_GAP_PX apart."""
    last = mix.iloc[-1]
    ends = pd.DataFrame({"Tech": GROUPS, "TWh": [last[g] for g in GROUPS]})
    ends["frac"] = ends["TWh"] / ends["TWh"].sum()
    ends["pct"] = largest_remainder_percent(ends["frac"])
    ends["t"] = ends["Tech"] + "  " + ends["pct"].astype(str) + "%"
    ends["pos"] = ends["frac"].cumsum() - ends["frac"] / 2
    gap = LABEL_GAP_PX / AREA_H
    for k in range(1, len(ends)):
        ends.loc[k, "pos"] = max(ends.loc[k, "pos"], ends.loc[k - 1, "pos"] + gap)
    return ends


def white_lines(df, channel):
    """Thin half-white reference lines, drawn on top of the bands."""
    enc = {"x": "Year:Q"} if channel == "x" else {"y": alt.Y("y:Q", scale=SHARE_SCALE)}
    return alt.Chart(df).mark_rule(color="white", strokeWidth=0.7, opacity=0.6).encode(**enc)


def mix_chart(mix):
    long = mix.melt("Year", var_name="Tech", value_name="TWh")
    long["order"] = long["Tech"].map(GROUPS.index)
    x = alt.X("Year:Q", title=None, scale=alt.Scale(domain=[START_YEAR, YEARS[-1]], nice=False),
              axis=alt.Axis(format="d", values=YEARS, grid=False, labelPadding=6, labelFlush=False,
                            labelFontSize=BODY_SIZE, labelFontWeight="bold", ticks=False, domainColor=LINE))
    y = alt.Y("TWh:Q", title=None, stack="normalize", scale=SHARE_SCALE,
              axis=alt.Axis(format="%", values=[0.25, 0.5, 0.75], labelFontSize=BODY_SIZE,
                            ticks=False, domain=False, gridColor="#eeeeee"))
    area = alt.Chart(long).mark_area(opacity=0.95).encode(
        x=x, y=y, color=alt.Color("Tech:N", scale=TECH_SCALE, legend=None), order=alt.Order("order:Q"))
    grid = white_lines(pd.DataFrame({"y": [0.25, 0.75]}), "y")
    year_lines = white_lines(pd.DataFrame({"Year": YEARS[1:-1]}), "x")     # inner map years
    labels = alt.Chart(end_labels(mix)).mark_text(
        align="left", baseline="middle", dx=8, fontSize=BODY_SIZE, fontWeight="bold").encode(
        x=alt.value(AREA_W), y=alt.Y("pos:Q", scale=SHARE_SCALE), text="t:N",
        color=alt.Color("Tech:N", scale=TECH_SCALE, legend=None))
    return (area + grid + year_lines + labels).properties(width=AREA_W, height=AREA_H)


# ------------------------------------------------------------------ TEXT
def text_block(text, size, weight="normal", height=None):
    """Left-aligned text; '\\n' starts a new line."""
    lines = text.split("\n")
    return alt.Chart(pd.DataFrame({"t": [lines]})).mark_text(
        align="left", baseline="top", fontSize=size, color=INK, fontWeight=weight, lineHeight=size * 1.25).encode(
        x=alt.value(0), y=alt.value(0), text="t:N").properties(
        width=TEXT_W, height=height or size * 1.3 * len(lines))


def mixed_line(parts, size=BODY_SIZE):
    """One line of text from (text, bold) parts; each part starts where the previous one ends."""
    x, rows = 0, []
    for text, bold in parts:
        rows.append({"t": text, "x": x, "b": bold})
        x += text_width(text, size, bold)
    d = pd.DataFrame(rows)
    return alt.layer(*[alt.Chart(d.iloc[[k]]).mark_text(
        align="left", baseline="top", fontSize=size, color=INK, fontWeight="bold" if r["b"] else "normal").encode(
        x=alt.X("x:Q", scale=None), y=alt.value(0), text="t:N") for k, r in d.iterrows()]).properties(
        width=TEXT_W, height=size * 1.3)


def title_numbers(wide, stats):
    """Cantons led by solar PV in the last map year, and % of all production from hydro + nuclear."""
    solar = int((wide[f"L{len(YEARS) - 1}"] == "Solar PV").sum())
    row = stats[stats["Year"] == YEARS[-1]].iloc[0]
    hydro_nuclear = row["Production_run_of_river_GWh"] + row["Production_storage_GWh"] + row["Production_nuclear_GWh"]
    total = row["Production_net_GWh"] + row["Consumption_storage_pumps_GWh"]
    return solar, round(hydro_nuclear / total * 100)


def text_parts(wide, stats):
    solar, hydro_nuclear = title_numbers(wide, stats)
    title = text_block(f"Solar PV capacity leads in {solar} of {N_CANTONS} cantons in {YEARS[-1]},\n"
                       f"but hydropower and nuclear still generate {hydro_nuclear}% of Switzerland's electricity",
                       TITLE_SIZE, weight="bold")
    subtitle1 = text_block("Largest installed electricity capacity (MW) by canton (selected snapshots). "
                           "Black edge: the technology with most capacity changed since the last map.", HEADING_SIZE)
    subtitle2 = text_block("The electricity generation mix. Share of annual electricity generation (%).",
                           HEADING_SIZE, height=HEADING_SIZE * 1.3 - 6)      # 6 px closer to the chart
    footer = mixed_line([("Sources: BFE/Pronovo plant register (", False),
                         ("plants operating today; closed plants missing", True),
                         ("), BFE electricity statistics, swisstopo swissBOUNDARIES3D.", False)])
    return title, subtitle1, subtitle2, footer


# ------------------------------------------------------------------ CHECKS
CVD_MATRICES = {   # Machado et al. 2009, full severity
    "normal": np.eye(3),
    "protan": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deutan": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritan": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]}
_RGB_TO_XYZ = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])


def _lab(hex_colour, matrix):
    c = np.array([int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = _RGB_TO_XYZ @ np.clip(np.array(matrix) @ c, 0, 1) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def cvd_check(colours):
    """Per vision type: (smallest CIELAB distance dE76, pair). About 20+ is easy to tell apart."""
    out = {}
    for kind, matrix in CVD_MATRICES.items():
        labs = {k: _lab(v, matrix) for k, v in colours.items()}
        out[kind] = min((round(float(np.linalg.norm(labs[a] - labs[b])), 1), a, b)
                        for a, b in itertools.combinations(colours, 2))
    return out


def run_checks(plants, stats, features, wide, mix):
    print("Check 1: every canton has a shape:",
          set(CANTON_ABBR) == {f["properties"]["KANTONSNUM"] for f in features})
    print("Check 2: every SubCategory except wind has a technology:",
          plants.loc[plants["SubCategory"] != "Wind energy", "Tech"].notna().all())
    row = stats[stats["Year"] == YEARS[-1]].iloc[0]
    print(f"Check 4: chart 02 sum + wind equals net production + storage pumps ({YEARS[-1]}):",
          round(mix.iloc[-1][GROUPS].sum() * 1000 + row["Production_wind_GWh"]), "vs",
          int(row["Production_net_GWh"] + row["Consumption_storage_pumps_GWh"]))
    print("Title numbers: %d cantons, %d %%" % title_numbers(wide, stats))
    print(end_labels(mix)[["Tech", "TWh", "t"]].round(1).to_string(index=False))
    print("Check 5: smallest colour distance per vision type (dE, closest pair):")
    for kind, (d, a, b) in cvd_check(COLOURS).items():
        print(f"  {kind:7s} {d:5.1f}  {a} / {b}")
    counts = (pd.DataFrame({y: wide[f"L{i}"].value_counts() for i, y in enumerate(YEARS)})
              .reindex(list(COLOURS)).fillna(0).astype(int))
    print(f"Check 3: cantons per leading technology and year (each column sums to {N_CANTONS})")
    print(counts.to_string())
    print("  sums:", counts.sum().tolist())
    print("Changed cantons per map:")
    for i, y in enumerate(YEARS[1:], start=1):
        ch = wide[wide[f"C{i}"] == 1]
        print(f"  {y}:", ", ".join(f"{c} {a}->{b}" for c, a, b in zip(ch["Canton"], ch[f"L{i - 1}"], ch[f"L{i}"]))
              or "none")


# ------------------------------------------------------------------ PAGE
def without_config(chart):
    c = chart.copy()
    c.config = alt.Undefined
    return c


def spacer(height):
    return without_config(text_block("", 1, height=height))


def build_page(plants, stats, features):
    wide = canton_leaders(plants, YEARS)
    check_annotations(ANNOTATIONS, wide)
    title, subtitle1, subtitle2, footer = (without_config(c) for c in text_parts(wide, stats))
    page = alt.vconcat(
        title, subtitle1, map_grid(wide, features), spacer(0.001), subtitle2, mix_chart(generation_mix(stats)),
        spacer(8), footer, spacing=6
    ).resolve_scale(color="independent").configure(
        background="white", font="Helvetica", view={"stroke": None}).configure_axis(labelColor=INK)
    page = page.properties(padding={"left": PAD, "right": PAD, "top": 10, "bottom": 6})
    page.datasets = {"cantons": features}          # added last, so it is never copied
    return page, wide


def main():
    alt.data_transformers.disable_max_rows()
    plants, stats, features = load_plants(), load_stats(), load_canton_features()
    page, wide = build_page(plants, stats, features)
    run_checks(plants, stats, features, wide, generation_mix(stats))
    OUT.mkdir(exist_ok=True)
    page.save(OUT / f"{OUT_NAME}.png", scale_factor=2)
    save_pdf(page, OUT / f"{OUT_NAME}.pdf")
    print(f"saved figures/{OUT_NAME}.pdf and .png")


def save_pdf(chart, path):
    """PDF at true size: 1 px = 0.75 pt, so the 1123 x 794 px page becomes A4 (842 x 595 pt).
    Altair's scale_factor is ignored for PDF, so the SVG width/height are scaled instead."""
    svg = vlc.vegalite_to_svg(chart.to_dict())
    svg = re.sub(r'width="([\d.]+)" height="([\d.]+)"',
                 lambda m: f'width="{float(m[1]) * PX_TO_PT}" height="{float(m[2]) * PX_TO_PT}"', svg, count=1)
    path.write_bytes(vlc.svg_to_pdf(svg))


if __name__ == "__main__":
    main()
