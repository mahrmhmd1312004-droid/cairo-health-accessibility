"""
Cairo health-accessibility map sheet
====================================

Reference-style map sheet (A4 landscape, 300 dpi) for the analysis in
analyze_cairo.py: population beyond 3 km and 5 km from the nearest mapped
hospital, along the road network, in Cairo Governorate.

    main map   accessibility surface, 500 m cells, hospitals, underserved areas
    panel A    locator: Egypt, Cairo highlighted
    panel B    context: Greater Cairo and the neighbouring governorates
    panel C    population by distance class
    panel D    the key finding and the worst-served areas
    legend     class keys + statistics table

Data: (c) OpenStreetMap contributors (ODbL 1.0); population WorldPop 2020
(CC BY 4.0); boundaries Natural Earth admin-1 (public domain).
"""

import json
import os

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
from shapely.geometry import box

from matplotlib.font_manager import FontProperties
from matplotlib.patches import Polygon as MplPolygon
from matplotlib import patheffects

try:  # Arabic shaping: matplotlib alone does not join Arabic letters
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:
    arabic_reshaper = None
    get_display = None

# --- page ------------------------------------------------------------------
PAGE_W, PAGE_H = 297.0, 210.0
DPI = 300

# --- palette ---------------------------------------------------------------
C_PAGE = "#ffffff"
C_TEXT = "#1a1a1a"
C_TEXT_SOFT = "#4a4a4a"
C_TEXT_DIM = "#6b6b6b"
C_RULE = "#1a1a1a"
C_WATER = "#b6d9ee"
C_WATER_EDGE = "#5d97bd"
C_CANAL = "#63a8cc"
C_HEALTH = "#6a1b9a"

F_TITLE = FontProperties(family="Noto Sans", size=13.5, weight="bold")
F_EYEBROW = FontProperties(family="Noto Sans", size=6.0, weight="bold")
F_SUB = FontProperties(family="Noto Sans", size=7.0)
F_HEAD = FontProperties(family="Noto Sans", size=6.2, weight="bold")
F_BODY = FontProperties(family="Noto Sans", size=5.2)
F_SMALL = FontProperties(family="Noto Sans", size=4.9)
F_TINY = FontProperties(family="Noto Sans", size=4.4)
F_PLACE = FontProperties(family="Noto Sans", size=5.8, weight="bold")
F_PLACE_SMALL = FontProperties(family="Noto Sans", size=5.0, weight="bold")


def ar(text):
    """Shape Arabic so matplotlib draws joined letters right to left."""
    if arabic_reshaper is None or get_display is None:
        return text
    return get_display(arabic_reshaper.reshape(text))


def arabic_font(size, weight="normal"):
    return FontProperties(family="Noto Naskh Arabic", size=size, weight=weight)


def fx(mm):
    return mm / PAGE_W


def fy(mm):
    return mm / PAGE_H


def fw(mm):
    return mm / PAGE_W


def fh(mm):
    return mm / PAGE_H


def add_panel(fig, left, bottom, width, height):
    """One framed panel, in millimetres from the bottom-left of the page."""
    return fig.add_axes([fx(left), fy(bottom), fw(width), fh(height)])


def panel_frame(ax, linewidth=0.7):
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(linewidth)
        spine.set_color(C_RULE)
        spine.set_zorder(60)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.tick_params(length=0)


def halo(width=2.2, colour=None):
    return [patheffects.withStroke(linewidth=width,
                                   foreground=colour or "#ffffff")]


def draw_scalebar(ax, x0, y0, length_m=10000, height_m=300):
    """Alternating black and white bar with kilometre labels."""
    segments = 4
    seg = length_m / segments
    for i in range(segments):
        face = C_RULE if i % 2 == 0 else C_PAGE
        ax.add_patch(MplPolygon([(x0 + i * seg, y0), (x0 + (i + 1) * seg, y0),
                                 (x0 + (i + 1) * seg, y0 + height_m),
                                 (x0 + i * seg, y0 + height_m)],
                                closed=True, facecolor=face, edgecolor=C_RULE,
                                linewidth=0.5, zorder=40))
    for i in range(segments + 1):
        ax.annotate("{:g}".format(length_m * i / segments / 1000.0),
                    (x0 + i * seg, y0 + height_m), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom",
                    fontproperties=F_TINY, color=C_TEXT, zorder=41)


def draw_north_arrow(ax, x, y, size_m=1600):
    ax.add_patch(MplPolygon([(x, y + size_m), (x - size_m * 0.36, y),
                             (x, y + size_m * 0.28)], closed=True,
                            facecolor=C_RULE, edgecolor=C_RULE,
                            linewidth=0.4, zorder=40))
    ax.add_patch(MplPolygon([(x, y + size_m), (x + size_m * 0.36, y),
                             (x, y + size_m * 0.28)], closed=True,
                            facecolor=C_PAGE, edgecolor=C_RULE,
                            linewidth=0.4, zorder=40))
    ax.annotate("N", (x, y + size_m), xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", color=C_TEXT, zorder=41,
                fontproperties=FontProperties(family="Noto Sans", size=9,
                                              weight="bold"))


HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
METRIC_CRS = "EPSG:32636"

# --- page layout (mm) ------------------------------------------------------
MAP_LEFT, MAP_BOTTOM, MAP_WIDTH, MAP_HEIGHT = 8.0, 57.0, 129.0, 119.9
COL_LEFT, COL_WIDTH = 148.5, 140.5
PANEL_A_TOP, PANEL_A_H = 184.0, 42.0
PANEL_B_TOP, PANEL_B_H = 133.0, 34.0
PANEL_C_TOP, PANEL_C_H = 90.0, 34.0
NOTE_TOP, NOTE_H = 47.0, 27.0
LEGEND_LEFT, LEGEND_BOTTOM = 8.0, 20.0
LEGEND_WIDTH, LEGEND_H = 129.0, 33.0

# --- distance classes ------------------------------------------------------
CLASSES = [
    (0.0, 1.0, "#ffffe5", "under 1 km"),
    (1.0, 3.0, "#fee391", "1 - 3 km"),
    (3.0, 5.0, "#fe9929", "3 - 5 km"),
    (5.0, 10.0, "#cc4c02", "5 - 10 km"),
    (10.0, 1e9, "#662506", "over 10 km"),
]
OFF_NETWORK = "#e6e6e6"


def draw_deg_bar(ax, x0, y0, km, height_deg=0.05, label="km"):
    """Scale bar for a panel whose axes are in degrees."""
    length = km / 111.32
    segments = 2
    seg = length / segments
    for i in range(segments):
        face = "#111111" if i % 2 == 0 else "white"
        ax.add_patch(Rectangle((x0 + i * seg, y0), seg, height_deg,
                               facecolor=face, edgecolor="#111111",
                               linewidth=0.4, zorder=20))
    for i in range(segments + 1):
        ax.annotate("{:g}".format(km * i / segments), (x0 + i * seg, y0 + height_deg),
                    xytext=(0, 2), textcoords="offset points", ha="center",
                    va="bottom", fontproperties=F_TINY, color=C_TEXT, zorder=21)


def mm_axes(fig, left, bottom, width, height):
    return add_panel(fig, left, bottom, width, height)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def load_all():
    cells = gpd.read_file(os.path.join(HERE, "cairo_cells.geojson"))
    with open(os.path.join(HERE, "cairo_summary.json")) as handle:
        summary = json.load(handle)

    with open(os.path.join(DATA_DIR, "ne_egypt.json")) as handle:
        raw = json.load(handle)
    governorates = gpd.GeoDataFrame.from_features(raw["features"], crs="EPSG:4326")
    governorates["label"] = governorates["name_en"].fillna(governorates["name"])
    cairo = governorates[governorates["iso_3166_2"] == "EG-C"].to_crs(METRIC_CRS)
    boundary = cairo.geometry.iloc[0]

    water = gpd.read_file(os.path.join(HERE, "cairo_water.geojson")) \
        if os.path.exists(os.path.join(HERE, "cairo_water.geojson")) else None
    return cells, summary, governorates, cairo, boundary, water


def load_water():
    import osm2geojson
    with open(os.path.join(DATA_DIR, "cairo_water.json")) as handle:
        raw = json.load(handle)
    geojson = osm2geojson.json2geojson(raw)
    features = [f for f in geojson["features"] if f.get("geometry")]
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    return gdf.to_crs(METRIC_CRS)


def load_roads():
    import osm2geojson
    frames = []
    for name in ("cairo_top", "cairo_sec", "cairo_ter"):
        with open(os.path.join(DATA_DIR, name + ".json")) as handle:
            raw = json.load(handle)
        geojson = osm2geojson.json2geojson(raw)
        features = [f for f in geojson["features"] if f.get("geometry")]
        gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
        tags = gdf["tags"].apply(lambda t: t if isinstance(t, dict) else {})
        gdf["highway"] = tags.apply(lambda t: t.get("highway"))
        frames.append(gdf.to_crs(METRIC_CRS))
    return gpd.GeoDataFrame(gpd.pd.concat(frames, ignore_index=True),
                            crs=METRIC_CRS)


def load_health():
    import osm2geojson
    with open(os.path.join(DATA_DIR, "cairo_health.json")) as handle:
        raw = json.load(handle)
    geojson = osm2geojson.json2geojson(raw)
    features = [f for f in geojson["features"] if f.get("geometry")]
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    tags = gdf["tags"].apply(lambda t: t if isinstance(t, dict) else {})
    for key in ("amenity", "healthcare", "name"):
        gdf[key] = tags.apply(lambda t, k=key: t.get(k))
    return gdf.to_crs(METRIC_CRS)


# ---------------------------------------------------------------------------
# Main map
# ---------------------------------------------------------------------------

def draw_graticule(ax, xmin, ymin, xmax, ymax):
    from pyproj import Transformer
    from shapely.geometry import LineString
    to_ll = Transformer.from_crs(METRIC_CRS, "EPSG:4326", always_xy=True)
    west, south = to_ll.transform(xmin, ymin)
    east, north = to_ll.transform(xmax, ymax)

    step = 0.1
    lon_ticks = np.arange(np.ceil(west / step) * step, east, step)
    lat_ticks = np.arange(np.ceil(south / step) * step, north, step)
    to_utm = Transformer.from_crs("EPSG:4326", METRIC_CRS, always_xy=True)

    for lon in lon_ticks:
        xs, ys = to_utm.transform([lon, lon], [south - 0.05, north + 0.05])
        ax.plot(xs, ys, color="#b9b9b9", linewidth=0.35, zorder=2)
        for y_edge, dy, va in ((ymin, -8, "top"), (ymax, 5, "bottom")):
            x_edge = to_utm.transform(lon, 0)[0]
            ax.annotate("{:.1f}°E".format(lon), (x_edge, y_edge), xytext=(0, dy),
                        textcoords="offset points", ha="center", va=va,
                        fontproperties=F_TINY, color=C_TEXT,
                        annotation_clip=False)
    for lat in lat_ticks:
        xs, ys = to_utm.transform([west - 0.05, east + 0.05], [lat, lat])
        ax.plot(xs, ys, color="#b9b9b9", linewidth=0.35, zorder=2)
        for x_edge, dx, ha in ((xmin, -6, "right"), (xmax, 6, "left")):
            y_edge = to_utm.transform(0, lat)[1]
            ax.annotate("{:.1f}°N".format(lat), (x_edge, y_edge), xytext=(dx, 0),
                        textcoords="offset points", ha=ha, va="center",
                        fontproperties=F_TINY, color=C_TEXT,
                        annotation_clip=False)


def draw_main_map(fig, cells, summary, boundary, roads, water, hospitals):
    ax = mm_axes(fig, MAP_LEFT, MAP_BOTTOM, MAP_WIDTH, MAP_HEIGHT)
    xmin, ymin, xmax, ymax = boundary.bounds
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_facecolor(C_PAGE)
    ax.set_aspect("equal")
    panel_frame(ax, linewidth=0.9)

    draw_graticule(ax, xmin, ymin, xmax, ymax)

    # accessibility surface
    empty = cells[cells["population"] < 50]
    if len(empty):
        empty.plot(ax=ax, facecolor="#f4f4f2", edgecolor="white",
                   linewidth=0.05, zorder=3)
    off = cells[(cells["dist_hospital_km"].isna()) & (cells["population"] >= 50)]
    if len(off):
        off.plot(ax=ax, facecolor=OFF_NETWORK, edgecolor="#cccccc",
                 linewidth=0.05, zorder=3.5, hatch="////")
    for low, high, colour, label in CLASSES:
        subset = cells[(cells["dist_hospital_km"] >= low) &
                       (cells["dist_hospital_km"] < high) &
                       (cells["population"] >= 50)]
        if len(subset):
            subset.plot(ax=ax, facecolor=colour, edgecolor="white",
                        linewidth=0.05, zorder=4)

    # water, roads, facilities
    if water is not None:
        polys = water[water.geometry.type.isin(["Polygon", "MultiPolygon"])]
        if len(polys):
            polys.plot(ax=ax, facecolor=C_WATER, edgecolor=C_WATER_EDGE,
                       linewidth=0.2, zorder=5)
        lines = water[water.geometry.type.isin(["LineString", "MultiLineString"])]
        if len(lines):
            lines.plot(ax=ax, color=C_CANAL, linewidth=0.6, zorder=5)

    minor = roads[roads["highway"].isin(["tertiary", "tertiary_link"])]
    major = roads[roads["highway"].isin(["motorway", "trunk", "primary",
                                         "motorway_link", "trunk_link",
                                         "primary_link"])]
    secondary = roads[roads["highway"].isin(["secondary", "secondary_link"])]
    if len(minor):
        minor.plot(ax=ax, color="#b0aca4", linewidth=0.25, zorder=6)
    if len(secondary):
        secondary.plot(ax=ax, color="#8d8880", linewidth=0.45, zorder=7)
    if len(major):
        major.plot(ax=ax, color="#4a4640", linewidth=0.8, zorder=8)

    hx = [g.representative_point().x for g in hospitals.geometry]
    hy = [g.representative_point().y for g in hospitals.geometry]
    ax.scatter(hx, hy, marker="P", s=9, facecolor=C_HEALTH,
               edgecolor="white", linewidth=0.3, zorder=10)

    boundary_gdf = gpd.GeoDataFrame(geometry=[boundary], crs=METRIC_CRS)
    boundary_gdf.boundary.plot(ax=ax, color="#111111", linewidth=1.0, zorder=11)

    # underserved areas, named
    labelled = []
    renderer = ax.figure.canvas.get_renderer()
    for entry in summary["named_areas"][1]["places"][:6]:
        name, pop, mean_km = entry
        subset = cells[(cells["dist_hospital_km"] > 5) & (cells["place"] == name)]
        if not len(subset):
            continue
        weights = subset["population"].to_numpy() + 1.0
        cx = float(np.average([g.centroid.x for g in subset.geometry], weights=weights))
        cy = float(np.average([g.centroid.y for g in subset.geometry], weights=weights))
        ax.plot([cx], [cy], marker="o", markersize=2.6, color="#111111",
                zorder=12)
        artist = ax.annotate("{}\n{:,.0f} people · {:.1f} km".format(
            name, pop, mean_km), (cx, cy), xytext=(8, 5),
            textcoords="offset points", ha="left", va="bottom",
            fontproperties=F_PLACE_SMALL, color="#3d1200", zorder=13,
            annotation_clip=True)
        artist.set_path_effects(halo(2.6, "white"))
        box_extent = artist.get_window_extent(renderer)
        if any(box_extent.overlaps(b) for b in labelled):
            artist.remove()
            continue
        labelled.append(box_extent)

    ax.annotate("Nile", (xmin + (xmax - xmin) * 0.30, ymin + (ymax - ymin) * 0.30),
                fontproperties=FontProperties(family="Noto Sans", size=6.5,
                                              style="italic"),
                color="#2f6f8f", zorder=14, rotation=72)

    pad_x = (xmax - xmin) * 0.02
    pad_y = (ymax - ymin) * 0.02
    draw_scalebar(ax, xmin + pad_x, ymin + pad_y, length_m=10000,
                  height_m=300)
    draw_north_arrow(ax, xmax - (xmax - xmin) * 0.05,
                     ymax - (ymax - ymin) * 0.13, size_m=1600)
    return ax


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def draw_locator(fig, governorates):
    ax = mm_axes(fig, COL_LEFT, PANEL_A_TOP - PANEL_A_H, COL_WIDTH, PANEL_A_H)
    ax.set_facecolor(C_PAGE)
    ax.set_xlim(24.4, 37.2)
    ax.set_ylim(21.4, 32.2)
    ax.set_aspect("equal")
    panel_frame(ax, linewidth=0.6)

    governorates.plot(ax=ax, facecolor="#f2f1ec", edgecolor="#c9c9c9",
                      linewidth=0.35, zorder=2)
    cairo = governorates[governorates["iso_3166_2"] == "EG-C"]
    cairo.plot(ax=ax, facecolor="#d94f4f", edgecolor="#7a1010", linewidth=0.6,
               zorder=3)
    ax.annotate("Cairo", (31.55, 30.55), ha="left", va="bottom",
                fontproperties=FontProperties(family="Noto Sans", size=5.0,
                                              weight="bold"), color="#7a1010",
                zorder=5)
    ax.annotate("EGYPT", (29.6, 22.4), ha="left", va="bottom",
                fontproperties=FontProperties(family="Noto Sans", size=7.5,
                                              weight="bold"), color=C_TEXT_SOFT)
    draw_deg_bar(ax, 33.4, 23.8, 300, height_deg=0.09)


def draw_context(fig, governorates):
    ax = mm_axes(fig, COL_LEFT, PANEL_B_TOP - PANEL_B_H, COL_WIDTH, PANEL_B_H)
    ax.set_facecolor(C_PAGE)
    ax.set_xlim(30.55, 32.25)
    ax.set_ylim(29.35, 30.65)
    ax.set_aspect("equal")
    panel_frame(ax, linewidth=0.6)

    near = governorates[governorates["iso_3166_2"].isin(
        ["EG-C", "EG-GZ", "EG-KB", "EG-SHR", "EG-MNF"])]
    near.plot(ax=ax, facecolor="#f4f3ee", edgecolor="#b9b9b9", linewidth=0.4,
              zorder=2)
    cairo = governorates[governorates["iso_3166_2"] == "EG-C"]
    cairo.plot(ax=ax, facecolor="#f2b3b3", edgecolor="#7a1010", linewidth=0.7,
               zorder=3)
    for _, row in near.iterrows():
        point = row.geometry.representative_point()
        if not (30.62 < point.x < 32.18 and 29.42 < point.y < 30.58):
            continue
        if row["iso_3166_2"] == "EG-C":
            continue
        ax.annotate(row["label"], (point.x, point.y), ha="center", va="center",
                    fontproperties=FontProperties(family="Noto Sans", size=4.8),
                    color="#5a5a5a", zorder=4, annotation_clip=True)
    ax.annotate("Cairo", (31.35, 30.05), ha="center", va="center",
                fontproperties=FontProperties(family="Noto Sans", size=5.4,
                                              weight="bold"), color="#7a1010",
                zorder=5)
    draw_deg_bar(ax, 30.62, 29.42, 20, height_deg=0.012)


def draw_bars(fig, cells):
    """Panel C: population by distance class."""
    ax = mm_axes(fig, COL_LEFT, PANEL_C_TOP - PANEL_C_H, COL_WIDTH, PANEL_C_H)
    ax.set_facecolor(C_PAGE)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.6)
        spine.set_color(C_RULE)
    ax.set_xticks([])
    ax.set_yticks([])

    values = []
    for low, high, colour, label in CLASSES:
        subset = cells[(cells["dist_hospital_km"] >= low) &
                       (cells["dist_hospital_km"] < high)]
        values.append((label, float(subset["population"].sum()), colour))

    total = sum(v[1] for v in values) or 1.0
    top = max(v[1] for v in values) or 1.0
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.text(0.03, 0.90, "Population by distance to the nearest hospital",
            fontproperties=F_HEAD, color=C_TEXT, va="center")
    y = 0.70
    for label, pop, colour in values:
        width = 0.40 * pop / top
        ax.text(0.03, y, label, fontproperties=F_TINY, va="center",
                color=C_TEXT_SOFT)
        ax.add_patch(Rectangle((0.22, y - 0.045), max(width, 0.002), 0.09,
                               facecolor=colour, edgecolor="#8a8a8a",
                               linewidth=0.3, transform=ax.transAxes,
                               clip_on=False))
        ax.text(0.23 + width, y, "{:,.0f}   {:.1%}".format(pop, pop / total),
                fontproperties=F_TINY, va="center", color=C_TEXT)
        y -= 0.135


def draw_note(fig, summary):
    ax = mm_axes(fig, COL_LEFT, NOTE_TOP - NOTE_H, COL_WIDTH, NOTE_H)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(Rectangle((0.001, 0.003), 0.998, 0.994, facecolor="#fdf6f2",
                           edgecolor="#7a1010", linewidth=0.8,
                           transform=ax.transAxes, clip_on=False))

    h = summary["hospital"]
    a = summary["any_facility"]
    pop5 = h["beyond_5_km"]["population"]
    pop3 = h["beyond_3_km"]["population"]
    share5 = h["beyond_5_km"]["share"]
    share3 = h["beyond_3_km"]["share"]

    ax.text(0.030, 0.90, "KEY FINDING", fontproperties=F_HEAD, color="#7a1010",
            va="center")
    ax.text(0.030, 0.78,
            "{:,.0f} people — {:.1%} of Cairo's {:.1f} million residents —".format(
                pop5, share5, h["population_total"] / 1e6),
            fontproperties=FontProperties(family="Noto Sans", size=4.8,
                                          weight="bold"), color=C_TEXT,
            va="center")
    ax.text(0.030, 0.70,
            "live more than 5 km by road from the nearest hospital mapped in "
            "OpenStreetMap;".format(),
            fontproperties=FontProperties(family="Noto Sans", size=4.6),
            color=C_TEXT, va="center")
    ax.text(0.030, 0.62,
            "{:,.0f} people ({:.1%}) live more than 3 km.".format(pop3, share3),
            fontproperties=FontProperties(family="Noto Sans", size=4.6),
            color=C_TEXT, va="center")

    lines = ["Worst-served areas, more than 5 km from a hospital"]
    for name, pop, mean_km in summary["named_areas"][1]["places"][:4]:
        lines.append("  {:<26s} {:>9,.0f}   {:.1f} km".format(name[:26], pop, mean_km))
    y = 0.47
    for i, line in enumerate(lines):
        ax.text(0.030, y, line, fontproperties=FontProperties(
            family="Noto Sans", size=4.6, weight="bold" if i == 0 else "normal"),
            color=C_TEXT, va="center")
        y -= 0.088
    return ax


# ---------------------------------------------------------------------------
# Legend + statistics
# ---------------------------------------------------------------------------

def draw_legend(fig, summary):
    ax = mm_axes(fig, LEGEND_LEFT, LEGEND_BOTTOM, LEGEND_WIDTH, LEGEND_H)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(Rectangle((0.0005, 0.002), 0.999, 0.996, facecolor="white",
                           edgecolor="#5a5a5a", linewidth=0.5,
                           transform=ax.transAxes, clip_on=False))

    ax.text(0.012, 0.92, "LEGEND", fontproperties=F_HEAD, color=C_TEXT,
            va="center")
    ax.text(0.012, 0.845, "Distance to the nearest hospital, 500 m cells",
            fontproperties=F_TINY, color=C_TEXT_DIM, va="center")

    y = 0.70
    for low, high, colour, label in CLASSES:
        ax.add_patch(Rectangle((0.014, y - 0.040), 0.026, 0.080, facecolor=colour,
                               edgecolor="#8a8a8a", linewidth=0.3,
                               transform=ax.transAxes, clip_on=False))
        ax.text(0.048, y, label, fontproperties=F_SMALL, va="center",
                color=C_TEXT)
        y -= 0.108
    ax.add_patch(Rectangle((0.014, y - 0.040), 0.026, 0.080,
                           facecolor=OFF_NETWORK, edgecolor="#8a8a8a",
                           linewidth=0.3, hatch="////", transform=ax.transAxes,
                           clip_on=False))
    ax.text(0.048, y, "no mapped road access", fontproperties=F_SMALL,
            va="center", color=C_TEXT)

    ax.plot([0.175], [0.70], marker="P", markersize=4.2, color=C_HEALTH,
            markeredgecolor="white", markeredgewidth=0.4,
            transform=ax.transAxes, clip_on=False)
    ax.text(0.195, 0.70, "Hospital mapped in OSM", fontproperties=F_SMALL,
            va="center", color=C_TEXT)
    ax.plot([0.175, 0.210], [0.57, 0.57], color="#4a4640", linewidth=0.9,
            transform=ax.transAxes, clip_on=False)
    ax.text(0.220, 0.57, "Major road", fontproperties=F_SMALL, va="center",
            color=C_TEXT)
    ax.plot([0.175, 0.210], [0.44, 0.44], color="#8d8880", linewidth=0.6,
            transform=ax.transAxes, clip_on=False)
    ax.text(0.220, 0.44, "Secondary road", fontproperties=F_SMALL, va="center",
            color=C_TEXT)
    ax.plot([0.175, 0.210], [0.31, 0.31], color="#111111", linewidth=1.0,
            transform=ax.transAxes, clip_on=False)
    ax.text(0.220, 0.31, "Governorate boundary", fontproperties=F_SMALL,
            va="center", color=C_TEXT)

    # statistics
    ax.plot([0.455, 0.455], [0.05, 0.95], color="#b0b0b0", linewidth=0.4,
            transform=ax.transAxes, clip_on=False)
    ax.text(0.475, 0.92, "STATISTICS", fontproperties=F_HEAD, color=C_TEXT,
            va="center")
    ax.text(0.585, 0.92, "computed from the sources named below",
            fontproperties=F_TINY, color=C_TEXT_DIM, va="center")

    h = summary["hospital"]
    a = summary["any_facility"]
    rows = [
        ("Population, WorldPop 2020", "{:,.0f}".format(h["population_total"])),
        ("Hospitals mapped in OSM", "{:,.0f}".format(summary["hospitals"])),
        ("All health facilities mapped", "{:,.0f}".format(summary["health_facilities"])),
        ("Beyond 3 km, hospital", "{:,.0f}  ({:.1%})".format(
            h["beyond_3_km"]["population"], h["beyond_3_km"]["share"])),
        ("Beyond 5 km, hospital", "{:,.0f}  ({:.1%})".format(
            h["beyond_5_km"]["population"], h["beyond_5_km"]["share"])),
        ("Beyond 3 km, any facility", "{:,.0f}  ({:.1%})".format(
            a["beyond_3_km"]["population"], a["beyond_3_km"]["share"])),
        ("Beyond 5 km, any facility", "{:,.0f}  ({:.1%})".format(
            a["beyond_5_km"]["population"], a["beyond_5_km"]["share"])),
        ("Governorate area", "{:,.0f} km²".format(summary["area_km2"])),
    ]
    y = 0.80
    for label, value in rows:
        ax.text(0.475, y, label, fontproperties=F_SMALL, va="center",
                color=C_TEXT)
        ax.text(0.760, y, value, fontproperties=F_SMALL, va="center",
                color=C_TEXT)
        y -= 0.098


# ---------------------------------------------------------------------------
# Header / footer
# ---------------------------------------------------------------------------

def draw_header(fig):
    fig.text(fx(8), fy(199.4), "GIS PORTFOLIO  ·  SPATIAL ANALYSIS SHEET",
             fontproperties=F_EYEBROW, color=C_TEXT_DIM, va="center")
    fig.text(fx(8), fy(193.4), "HEALTH-SERVICE ACCESSIBILITY IN CAIRO GOVERNORATE",
             fontproperties=F_TITLE, color=C_TEXT, va="center")
    fig.text(fx(8), fy(188.0),
             "Population beyond 3 km and 5 km from the nearest mapped hospital, "
             "measured along the road network  ·  WorldPop 2020  ·  "
             "OpenStreetMap, December 2026",
             fontproperties=F_SUB, color=C_TEXT_SOFT, va="center")

    fig.text(fx(289), fy(193.4), ar("إمكانية الوصول إلى الخدمات الصحية في محافظة القاهرة"),
             fontproperties=arabic_font(10.5), color=C_TEXT, va="center",
             ha="right")
    fig.text(fx(289), fy(188.0),
             ar("نسبة السكان الذين يبعدون أكثر من ٣ كم و٥ كم عن أقرب مستشفى "
                "على شبكة الطرق"),
             fontproperties=arabic_font(6.8), color=C_TEXT_SOFT, va="center",
             ha="right")

    fig.add_artist(Line2D([fx(8), fx(289)], [fy(185.4), fy(185.4)],
                          color=C_RULE, linewidth=0.9))
    fig.add_artist(Line2D([fx(8), fx(289)], [fy(184.4), fy(184.4)],
                          color=C_RULE, linewidth=0.4))


def draw_footer(fig):
    fig.add_artist(Line2D([fx(8), fx(289)], [fy(17.6), fy(17.6)],
                          color="#8a8a8a", linewidth=0.5))
    fig.text(fx(8), fy(14.6),
             "Sources: health facilities and road network © OpenStreetMap "
             "contributors, ODbL 1.0 (openstreetmap.org/copyright).  Population: "
             "WorldPop 2020, 100 m constrained, UN-adjusted (worldpop.org), "
             "CC BY 4.0.  Boundaries: Natural Earth admin-1, public domain.",
             fontproperties=F_TINY, color=C_TEXT_SOFT, va="center")
    fig.text(fx(8), fy(11.8),
             "Distances are measured along the mapped OSM road network "
             "(motorway to tertiary roads). OSM coverage of health facilities in "
             "Egypt is incomplete, so the figures describe mapped provision, not "
             "the real supply of hospitals.",
             fontproperties=F_TINY, color=C_TEXT_SOFT, va="center")
    fig.text(fx(8), fy(9.0),
             "Method: multi-source Dijkstra from every mapped hospital; 500 m "
             "cells; cells with no mapped road within 1.5 km are shown as "
             "no mapped road access; pale cells hold fewer than 50 residents.  "
             "Projection WGS 84 / UTM zone 36N.",
             fontproperties=F_TINY, color=C_TEXT_DIM, va="center")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def main():
    cells, summary, governorates, cairo, boundary, _ = load_all()
    water = load_water()
    roads = load_roads()
    health = load_health()
    hospitals = health[(health["amenity"] == "hospital") |
                       (health["healthcare"] == "hospital")]

    fig = plt.figure(figsize=(PAGE_W / 25.4, PAGE_H / 25.4), dpi=DPI)
    fig.patch.set_facecolor(C_PAGE)

    draw_main_map(fig, cells, summary, boundary, roads, water, hospitals)

    draw_locator(fig, governorates)
    fig.text(fx(COL_LEFT), fy(PANEL_A_TOP - PANEL_A_H - 4.2),
             "A.  Cairo governorate in Egypt", fontproperties=F_SMALL,
             color=C_TEXT, va="center")
    fig.text(fx(COL_LEFT + COL_WIDTH), fy(PANEL_A_TOP - PANEL_A_H - 4.2),
             ar("موقع محافظة القاهرة في مصر"), fontproperties=arabic_font(6.4),
             color=C_TEXT_SOFT, va="center", ha="right")

    draw_context(fig, governorates)
    fig.text(fx(COL_LEFT), fy(PANEL_B_TOP - PANEL_B_H - 4.2),
             "B.  Greater Cairo and the neighbouring governorates",
             fontproperties=F_SMALL, color=C_TEXT, va="center")
    fig.text(fx(COL_LEFT + COL_WIDTH), fy(PANEL_B_TOP - PANEL_B_H - 4.2),
             ar("القاهرة الكبرى والمحافظات المجاورة"),
             fontproperties=arabic_font(6.4), color=C_TEXT_SOFT, va="center",
             ha="right")

    draw_bars(fig, cells)
    fig.text(fx(COL_LEFT), fy(PANEL_C_TOP - PANEL_C_H - 4.2),
             "C.  Population by distance class", fontproperties=F_SMALL,
             color=C_TEXT, va="center")

    draw_note(fig, summary)
    draw_legend(fig, summary)
    draw_header(fig)
    draw_footer(fig)

    png = os.path.join(HERE, "cairo_map.png")
    pdf = os.path.join(HERE, "cairo_map.pdf")
    fig.savefig(png, dpi=DPI, facecolor=C_PAGE)
    fig.savefig(pdf, dpi=DPI, facecolor=C_PAGE)
    print("wrote", png)
    print("wrote", pdf)


if __name__ == "__main__":
    main()
