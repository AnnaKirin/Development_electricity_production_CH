"""Infographic 5 (draft): one A4 landscape page, static.

01  Which technology leads each canton, through time: 6 small maps in 2 rows (1970, 1980, 2000 | 2014, 2022, 2025).
    No row labels. Each chart has a heading (bold line + grey line). Wind is left out.
    Short annotations under the maps are worked out from the data.r
    Colour = technology with the most installed MW in the canton, counting plants commissioned up to that year.
    All technologies are included; natural gas, crude oil and waste form one group "Fossil + waste".
    Black edge = the canton's leading technology changed since the previous map.
02  How the national production mix changed: 100% stacked area, share of each year's TWh by technology
    (1970-2025). Same groups and colours as the maps. Year ticks, triangles and dashed lines mark the map years.
    Both charts start in 1970, the first year
    with hydro and nuclear in the statistics file. "Fossil + waste" = Production_other_total_GWh,
    because fossil and waste are only split from 1990.

Run:  .venv/bin/python infographic5.py
Output: figures/infographic5.pdf and figures/infographic5.png
Reads only cleaned_data/.
"""
import json
from pathlib import Path

import altair as alt
import pandas as pd

BASE = Path(__file__).parent
DATA = BASE / "cleaned_data"
OUT = BASE / "figures"
OUT.mkdir(exist_ok=True)
alt.data_transformers.disable_max_rows()

PAGE_W, PAGE_H = 1123, 794           # A4 landscape at 96 dpi
PAD = 29
W = PAGE_W - 2 * PAD
INK, GREY, LINE = "#222222", "#777777", "#bbbbbb"

# ------------------------------------------------------------------ LOAD
plants = pd.read_csv(DATA / "Plants_cleaned.csv",                      # only the 4 columns used
                     usecols=["Canton", "BeginningOfOperation", "TotalPower", "SubCategory"],
                     dtype={"Canton": "category", "SubCategory": "category"}
                     ).rename(columns={"BeginningOfOperation": "Year"})
stats = pd.read_csv(DATA / "Electricity_statistics.csv")
cantons = json.load(open(DATA / "swissBOUNDARIES3D_1_3_TLM_KANTONSGEBIET.geojson"))
plants["MW"] = plants["TotalPower"] / 1000           # register gives kW


def simplify(geom, nd=2):
    """Round lon/lat to nd decimals (0.01° ≈ 1 km, under 1 px on these small maps) and drop repeated points.
    The full file has ~194,000 points; drawn 12 times it made rendering very slow."""
    def ring(r):
        out = []
        for x, y, *_ in r:
            p = [round(x, nd), round(y, nd)]
            if not out or p != out[-1]:
                out.append(p)
        if out and out[0] != out[-1]:
            out.append(out[0])
        return out if len(out) >= 4 else None

    def poly(p):
        rings = [ring(r) for r in p]
        return [r for r in rings if r] if rings[0] else None

    if geom["type"] == "Polygon":
        p = poly(geom["coordinates"])
        return {"type": "Polygon", "coordinates": p} if p else None
    ps = [q for q in (poly(p) for p in geom["coordinates"]) if q]
    return {"type": "MultiPolygon", "coordinates": ps} if ps else None


for f in cantons["features"]:
    f["geometry"] = simplify(f["geometry"])
cantons["features"] = [{"type": "Feature", "geometry": f["geometry"],
                        "properties": {"KANTONSNUM": f["properties"]["KANTONSNUM"]}}
                       for f in cantons["features"] if f["geometry"]]


NUM2ABBR = dict(enumerate("ZH BE LU UR SZ OW NW GL ZG FR SO BS BL SH AR AI SG GR AG TG TI VD VS NE GE JU".split(), start=1))

# ------------------------------------------------------------------ 01  LEADING TECHNOLOGY PER CANTON, 8 YEARS
# 6 years: row 1 before solar, row 2 solar spreads (2010 and 2018 dropped: fewest changes).
YEARS = [1970, 1980, 2000, 2014, 2022, 2025]
ROWS = [YEARS[:3], YEARS[3:]]
FW = "Fossil + waste"
# Wind is left out on purpose (64 plants, 0.2% of production in 2025; it leads no canton on these maps).
TECH = {"Hydroelectric power": "Hydropower", "Nuclear energy": "Nuclear", "Photovoltaic": "Solar PV",
        "Biomass": "Biomass", "Natural gas": FW, "Crude oil": FW, "Waste": FW}
NONE = "No recorded plants"
# one colour per group, shared by the maps and chart 02
ORDER = ["Hydropower", "Nuclear", FW, "Biomass", "Solar PV", NONE]
# Hydro blue and PV orange kept (orange slightly less saturated). Nuclear is no longer grey, so grey
# is not used; Fossil + waste is brown, far from orange in hue. Tested in Check 5 (CVD simulation).
# Hydro blue lightened so it does not dominate; nuclear and biomass adjusted to keep CVD distance >= 20.
# "No recorded plants" is mid grey (no other grey on the page); Fossil + waste is a darker brown,
# so the two differ in lightness (CVD distance 38.6 between them).
ORDER_COL = ["#73a9d8", "#a64d8f", "#6b4a2b", "#a6d96a", "#ec7813", "#9e9e9e"]
plants["Tech"] = plants["SubCategory"].astype(str).map(TECH)   # plain text (wind -> empty, dropped)

wide = pd.DataFrame({"KANTONSNUM": list(NUM2ABBR)})
wide["Canton"] = wide["KANTONSNUM"].map(NUM2ABBR)
for i, y in enumerate(YEARS):
    mw = plants[plants["Year"] <= y].groupby(["Canton", "Tech"], observed=True)["MW"].sum().unstack(fill_value=0)
    wide[f"L{i}"] = wide["Canton"].map(mw.idxmax(axis=1)).fillna(NONE)
    wide[f"C{i}"] = 0 if i == 0 else (wide[f"L{i}"] != wide[f"L{i - 1}"]).astype(int)
used = [t for t in ORDER if t != NONE or (wide[[f"L{i}" for i in range(len(YEARS))]] == t).any().any()]  # groups that appear (no legend now)
tech_map_scale = alt.Scale(domain=ORDER, range=ORDER_COL)

# Canton shapes are stored ONCE as a named dataset on the page (see PAGE). Inline values were
# deep-copied by Altair at every concat/properties call, which took most of the run time.
shapes = alt.NamedData(name="cantons")
CELL_GAP = 20
CELL_W = (W - 31 - 2 * CELL_GAP) // 3                          # 3 maps fill the page width (31 px: Vega adds this to the page)
MAP_H = 182                                                    # maps are limited by height
TOP_H, NOTE_H = 16, 15
ROW_GAP = 10
panel_view = alt.ViewBackground(stroke=None)                   # no panel fill (common region not used)


def note_for(i):
    """Short annotation, worked out from the data (empty when nothing to say)."""
    y = YEARS[i]
    if y == 2014:
        return f"Solar PV leads {int((wide[f'L{i}'] == 'Solar PV').sum())} cantons"
    if y == YEARS[-1]:
        new_pv = int(((wide[f"C{i}"] == 1) & (wide[f"L{i}"] == "Solar PV")).sum())
        return f"+{new_pv} cantons led by Solar PV since {YEARS[i - 1]}"
    return ""


def cell_text(left, right="", size=13, height=TOP_H, weight="bold", color=INK):
    d = pd.DataFrame({"l": [left], "r": [right]})
    base = alt.Chart(d)
    return alt.layer(
        base.mark_text(align="left", baseline="middle", fontSize=size, fontWeight=weight, color=color).encode(
            x=alt.value(0), y=alt.value(height / 2), text="l:N"),
        base.mark_text(align="right", baseline="middle", fontSize=11, fontStyle="italic", color=GREY).encode(
            x=alt.value(CELL_W - 8), y=alt.value(height / 2), text="r:N"),
    ).properties(width=CELL_W, height=height, view=panel_view)


# ---- arrow annotations: each technology is named ONCE, on the map where it first shows clearly.
# The map projection (mercator, fitted to the canton shapes) is repeated here in pixels, so the labels
# and lines can use plain pixel positions and do not change the map's fit.
import math


def _merc(lon, lat):
    return math.radians(lon), -math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


_pts = [_merc(x, y) for f in cantons["features"]
        for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon"
                     else [f["geometry"]["coordinates"]])
        for ring in poly for x, y in ring]
_x0, _x1 = min(p[0] for p in _pts), max(p[0] for p in _pts)
_y0, _y1 = min(p[1] for p in _pts), max(p[1] for p in _pts)
_k = min(CELL_W / (_x1 - _x0), MAP_H / (_y1 - _y0))
_ox, _oy = (CELL_W - _k * (_x1 - _x0)) / 2, (MAP_H - _k * (_y1 - _y0)) / 2


def to_px(lon, lat):
    x, y = _merc(lon, lat)
    return _ox + _k * (x - _x0), _oy + _k * (y - _y0)


def canton_point(abbr):
    """Mean of the vertices of the canton's largest polygon part (a point inside most cantons)."""
    num = {v: k for k, v in NUM2ABBR.items()}[abbr]
    rings = [poly[0] for f in cantons["features"] if f["properties"]["KANTONSNUM"] == num
             for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon"
                          else [f["geometry"]["coordinates"]])]
    ring = max(rings, key=len)
    return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)


# (year, label, canton it points to, (cell edge the text starts/ends at, text middle y in px)).
# Positions found by a search: every label is at least 6 px away from the map.
FW_Y = 36
ANNOT = [
    (1970, "Hydropower", "NE", ("left", FW_Y)),     # left edge, below the year
    (1970, NONE, "AR", ("right", 162)),             # right edge, bottom (south-east corner is empty)
    (1980, "Nuclear", "AG", ("left", 62)),          # left edge, France side
    (2000, "Fossil + waste", "NE", ("left", FW_Y)), # left edge, below the year
    (2014, "Solar PV", "TG", ("right", 30)),        # right edge, top (Austria side), line to Thurgau
]
for _y, _lab, _c, _ in ANNOT:                       # the arrow must point at a canton of that type
    _row = wide.loc[wide["Canton"] == _c]
    assert _row[f"L{YEARS.index(_y)}"].item() == _lab, (_y, _lab, _c)


HB = dict(zip(" +ABCDEFGHINPRSV", [278, 584, 722, 722, 722, 722, 667, 611, 778, 722, 278, 722, 667, 722, 667, 667]))
HB.update(zip("abcdefghijklmnopqrstuvwxyz", [556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889,
                                             611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500]))


def text_w(t, size=11):
    """Width in px of bold Helvetica text."""
    return sum(HB.get(ch, 600) for ch in t) * size / 1000


# label text in the technology colour, as in chart 02
TEXT_COL = dict(zip(ORDER, ORDER_COL))


def annotations(year):
    rows_ = []
    for y, lab_, c, pos in ANNOT:
        if y != year:
            continue
        tx, ty = to_px(*canton_point(c))
        side, ly = pos
        w = text_w(lab_)
        lx = 0 if side == "left" else CELL_W           # text starts at the left edge / ends at the right edge
        near = w + 3 if side == "left" else CELL_W - w - 3   # x of the text end that faces the map
        if abs(tx - near) > abs(ty - ly):              # target mostly sideways -> line leaves from that end
            sx, sy = near, ly
        else:                                          # otherwise from below/above the middle of the text
            sx, sy = (w / 2 if side == "left" else CELL_W - w / 2), ly + (6 if ly < ty else -6)
        rows_.append({"t": lab_, "lx": lx, "ly": ly, "sx": sx, "sy": sy, "tx": tx, "ty": ty, "a": side})
    if not rows_:
        return []
    d = pd.DataFrame(rows_)
    line = alt.Chart(d).mark_rule(color=INK, strokeWidth=0.8).encode(
        x=alt.X("sx:Q", scale=None), y=alt.Y("sy:Q", scale=None), x2="tx:Q", y2="ty:Q")
    labels_ = [alt.Chart(d.iloc[[k]]).mark_text(align=r["a"], baseline="middle", fontSize=11, fontWeight="bold",
                                                color=TEXT_COL[r["t"]]).encode(
        x=alt.X("lx:Q", scale=None), y=alt.Y("ly:Q", scale=None), text="t:N") for k, r in d.iterrows()]
    return [line, *labels_]


def year_label(year):
    """Year in the empty top-left corner of the map (France side)."""
    return alt.Chart(pd.DataFrame({"t": [str(year)]})).mark_text(
        align="left", baseline="top", fontSize=14, fontWeight="bold", color=INK).encode(
        x=alt.value(0), y=alt.value(2), text="t:N")


def one_map(i, year, with_note=True):
    fill = alt.Chart(shapes).mark_geoshape(stroke="white", strokeWidth=0.5).transform_lookup(
        lookup="properties.KANTONSNUM", from_=alt.LookupData(wide, "KANTONSNUM", [f"L{i}"])).encode(
        color=alt.Color(f"L{i}:N", scale=tech_map_scale, legend=None))
    edge = alt.Chart(shapes).mark_geoshape(fill=None, stroke="black", strokeWidth=1).transform_lookup(
        lookup="properties.KANTONSNUM", from_=alt.LookupData(wide, "KANTONSNUM", [f"C{i}"])).transform_filter(
        f"datum.C{i} == 1")
    m = alt.layer(fill, edge, *annotations(year), year_label(year)).project("mercator").properties(
        width=CELL_W, height=MAP_H, view=panel_view)
    if not with_note:
        return m
    note = cell_text(note_for(i), size=11, height=NOTE_H, weight="normal", color=INK)
    return alt.vconcat(m, note, spacing=0)


rows = []
for ys in ROWS:
    has_note = any(note_for(YEARS.index(y)) for y in ys)
    cells = [one_map(YEARS.index(y), y, has_note) for y in ys]
    rows.append(alt.hconcat(*cells, spacing=CELL_GAP))
map_grid = alt.vconcat(*rows, spacing=ROW_GAP)

# ------------------------------------------------------------------ 02  NATIONAL PRODUCTION MIX
# Technology mapping and colours as in EXPLORATION_LOG.md (decisions 3, 4, 7) and infographic.py.
# Same groups and colours as the maps. Fossil + waste = Production_other_total_GWh
# (= Production_other_fossil_GWh + Production_other_renewables_waste_GWh; only split from 1990).
GROUPS = ["Hydropower", "Nuclear", FW, "Biomass", "Solar PV"]  # bottom -> top (wind left out)
cols = {"Hydropower": ["Production_run_of_river_GWh", "Production_storage_GWh"],
        "Nuclear": ["Production_nuclear_GWh"],
        FW: ["Production_other_total_GWh"],
        "Biomass": ["Production_wood_GWh", "Production_biogas_GWh"],
        "Solar PV": ["Production_photovoltaics_GWh"]}
s = stats[stats["Year"] >= 1970]                               # no hydro split before 1970
mix = pd.DataFrame({"Year": s["Year"]})
for g, c in cols.items():
    mix[g] = s[c].fillna(0).sum(axis=1) / 1000                 # GWh -> TWh; NA = not yet recorded
long = mix.melt("Year", var_name="Tech", value_name="TWh")
long["order"] = long["Tech"].map(GROUPS.index)

AREA_W, AREA_H = W - 134, 216
Y_MAX = 1                                                      # shares: 0 to 100% of each year's TWh

last = mix.iloc[-1]
ends = pd.DataFrame({"Tech": GROUPS, "TWh": [last[g] for g in GROUPS]})
ends["frac"] = ends["TWh"] / ends["TWh"].sum()
ends["start"] = ends["frac"].cumsum() - ends["frac"]          # lower edge of each band (where it begins)
# whole-number % that add up to exactly 100 (largest remainder rounding)
raw = ends["frac"] * 100
pct = raw.astype(int)
pct[(raw - pct).sort_values(ascending=False).index[:100 - pct.sum()]] += 1
ends["pct"] = pct
ends["t"] = ends["Tech"] + "  " + ends["pct"].astype(str) + "%"
# label sits at the middle of its band; thin bands at the top are pushed UP to keep 13 px apart
gap = 13 * Y_MAX / AREA_H
ends["pos"] = ends["start"] + ends["frac"] / 2
for k in range(1, len(ends)):
    ends.loc[k, "pos"] = max(ends.loc[k, "pos"], ends.loc[k - 1, "pos"] + gap)
x_area = alt.X("Year:Q", title=None, scale=alt.Scale(domain=[1970, 2025], nice=False),
               axis=alt.Axis(format="d", values=YEARS, grid=False, labelPadding=6, labelFlush=False,   # ticks = map years
                             labelFontSize=11, labelFontWeight="bold", ticks=False, domainColor=LINE))
tech_scale = tech_map_scale                                    # one colour scale for both charts
area = alt.Chart(long).mark_area(opacity=0.95).encode(
    x=x_area,
    y=alt.Y("TWh:Q", title=None, stack="normalize",                # axis name is in the heading above
            scale=alt.Scale(domain=[0, Y_MAX], nice=False),
            axis=alt.Axis(format="%", values=[0.25, 0.5, 0.75], labelFontSize=11, titleFontSize=11, titleColor=GREY,
                          ticks=False, domain=False, gridColor="#eeeeee")),
    color=alt.Color("Tech:N", scale=tech_scale, legend=None),
    order=alt.Order("order:Q"))
labels = alt.Chart(ends).mark_text(align="left", baseline="middle", dx=8, fontSize=11, fontWeight="bold").encode(
    x=alt.value(AREA_W), y=alt.Y("pos:Q", scale=alt.Scale(domain=[0, Y_MAX], nice=False)), text="t:N",
    color=alt.Color("Tech:N", scale=tech_scale, legend=None))
# reference lines at the inner map years + markers on the axis: connect each map to its place in time
ref = pd.DataFrame({"Year": YEARS})
rules = alt.Chart(ref[~ref["Year"].isin([YEARS[0], YEARS[-1]])]).mark_rule(
    color="white", strokeWidth=0.7, opacity=0.6).encode(x="Year:Q")
# subtle gridlines at 25% and 75%, drawn on top of the bands (the axis grid would be hidden under them)
grid = alt.Chart(pd.DataFrame({"y": [0.25, 0.75]})).mark_rule(
    color="white", strokeWidth=0.7, opacity=0.6).encode(y=alt.Y("y:Q", scale=alt.Scale(domain=[0, Y_MAX], nice=False)))
mix_chart = (area + grid + rules + labels).properties(width=AREA_W, height=AREA_H)


# ------------------------------------------------------------------ TEXT
def text(t, size, color=INK, weight="normal", height=None, align="left", width=None):
    lines = t.split("\n")
    w = width or W - 44
    return alt.Chart(pd.DataFrame({"t": [lines]})).mark_text(
        align=align, baseline="top", fontSize=size, color=color, fontWeight=weight, lineHeight=size * 1.25).encode(
        x=alt.value(w / 2 if align == "center" else 0), y=alt.value(0), text="t:N").properties(
        width=w, height=height or size * 1.3 * len(lines))


_i_last = len(YEARS) - 1
_solar_n = int((wide[f"L{_i_last}"] == "Solar PV").sum())
_y = s.iloc[-1]                                                # 2025 row: share of ALL production
_hn = round((_y["Production_run_of_river_GWh"] + _y["Production_storage_GWh"] + _y["Production_nuclear_GWh"])
            / (_y["Production_net_GWh"] + _y["Consumption_storage_pumps_GWh"]) * 100)
title = text(f"Solar PV capacity leads in {_solar_n} of 26 cantons in {YEARS[-1]},\n"
             f"but hydropower and nuclear still generate {_hn}% of Switzerland's electricity", 20, weight="bold")
def heading(main, sub):
    """Section subtitle: one black line, the two parts divided by a dot."""
    return text(f"{main}. {sub}.", 14, color=INK)


subtitle = text("Largest installed electricity capacity (MW) by canton (selected snapshots). "
                "Black edge - technology leader changed since last map.", 14)
subtitle2 = heading("The electricity generation mix", "Share of annual electricity generation (%)")
subtitle2.height = subtitle2.height - 6                     # text may run into the 6 px; chart sits closer
HR = dict(zip(" (),./:;3BDEFNOPRSU", [278, 333, 333, 278, 278, 278, 278, 278, 556, 667, 722, 667, 611, 722, 778,
                                         667, 722, 667, 722]))
HR.update(zip("abcdefghijklmnopqrstuvwxyz", [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833,
                                             556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]))
HB.update({";": 333})


def footer_text(parts, size=11):
    """One line of text, parts as (text, bold); each part starts where the previous one ends."""
    x, rows_ = 0, []
    for t, bold in parts:
        rows_.append({"t": t, "x": x, "b": bold})
        x += sum((HB if bold else HR).get(ch, 600) for ch in t) * size / 1000
    d = pd.DataFrame(rows_)
    return alt.layer(*[alt.Chart(d.iloc[[k]]).mark_text(
        align="left", baseline="top", fontSize=size, color=INK, fontWeight="bold" if r["b"] else "normal").encode(
        x=alt.X("x:Q", scale=None), y=alt.value(0), text="t:N") for k, r in d.iterrows()]).properties(
        width=W - 44, height=size * 1.3)


footer = footer_text([("Sources: BFE/Pronovo plant register (", False),
                      ("plants operating today; closed plants missing", True),
                      ("), BFE electricity statistics, swisstopo swissBOUNDARIES3D.", False)])


# ------------------------------------------------------------------ CHECKS
print("Check 1: every canton has a shape:",
      set(NUM2ABBR) == {f["properties"]["KANTONSNUM"] for f in cantons["features"]})
print("Check 2: every SubCategory except wind has a technology:",
      plants.loc[plants["SubCategory"] != "Wind energy", "Tech"].notna().all())
print("Check 4: chart 02 sum + wind equals net production + storage pumps (2025):",
      round(last[GROUPS].sum() * 1000 + s.iloc[-1]["Production_wind_GWh"]), "vs",
      int(s.iloc[-1]["Production_net_GWh"] + s.iloc[-1]["Consumption_storage_pumps_GWh"]))
print("Title numbers:", _solar_n, "cantons,", _hn, "%")
print(ends[["Tech", "TWh", "t"]].round(1).to_string(index=False))


def cvd_check(colours):
    """Simulate colour-vision deficiency (Machado et al. 2009, full severity) and return, per vision type,
    the smallest CIELAB distance (dE76) between any two palette colours. About 20+ is easy to tell apart."""
    import itertools
    import numpy as np
    sims = {"normal": np.eye(3),
            "protan": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
            "deutan": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
            "tritan": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]}
    to_xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])

    def lab(hexcol, m):
        c = np.array([int(hexcol[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        xyz = to_xyz @ np.clip(np.array(m) @ c, 0, 1) / np.array([0.95047, 1.0, 1.08883])
        f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
        return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])

    out = {}
    for kind, m in sims.items():
        labs = {k: lab(v, m) for k, v in colours.items()}
        out[kind] = min((round(float(np.linalg.norm(labs[a] - labs[b])), 1), a, b)
                        for a, b in itertools.combinations(colours, 2))
    return out


print("Check 5: smallest colour distance per vision type (dE, closest pair):")
for kind, (d, a, b) in cvd_check(dict(zip(ORDER, ORDER_COL))).items():
    print(f"  {kind:7s} {d:5.1f}  {a} / {b}")
print("Check 3: cantons per leading technology and year (each column sums to 26)")
counts = pd.DataFrame({y: wide[f"L{i}"].value_counts() for i, y in enumerate(YEARS)}).reindex(ORDER).fillna(0).astype(int)
print(counts.to_string())
print("  sums:", counts.sum().tolist())
print("Changed cantons per map:")
for i, y in enumerate(YEARS[1:], start=1):
    ch = wide[wide[f"C{i}"] == 1]
    print(f"  {y}:", ", ".join(f"{c} {a}->{b}" for c, a, b in zip(ch["Canton"], ch[f"L{i - 1}"], ch[f"L{i}"])) or "none")


# ------------------------------------------------------------------ PAGE
def strip(c):
    c = c.copy()
    c.config = alt.Undefined
    return c


page = alt.vconcat(
    strip(title), strip(subtitle), map_grid, strip(text("", 1, height=0.001)), strip(subtitle2), mix_chart,
    strip(text("", 1, height=8)), strip(footer),
    spacing=6
).resolve_scale(color="independent").configure(
    background="white", font="Helvetica", view={"stroke": None}).configure_axis(labelColor=INK)
page = page.properties(padding={"left": PAD, "right": PAD, "top": 10, "bottom": 6})
page.datasets = {"cantons": cantons["features"]}               # added last, so it is never copied

page.save(OUT / "infographic5.png", scale_factor=2)
page.save(OUT / "infographic5.pdf")
print("saved figures/infographic5.pdf and .png")
