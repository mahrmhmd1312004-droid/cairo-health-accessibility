"""
Health-service accessibility in Cairo Governorate
=================================================

Question: how many Cairo residents live more than 3 km and more than 5 km -
along the mapped road network - from the nearest hospital, and from the nearest
any-health-facility (clinic, pharmacy, doctor, dentist)?

Method
------
1. Study area: Cairo Governorate boundary (Natural Earth admin-1, public
   domain).
2. Road network: OSM motorway / trunk / primary / secondary / tertiary roads
   (with their links), turned into a graph; edge weight = length in metres.
3. Facilities: OSM health facilities, including those within 20 km of the
   governorate edge, because residents near the boundary use them.
4. Multi-source Dijkstra from the hospitals, and again from all health
   facilities: shortest network distance from every road node.
5. 500 m cells over the governorate: each takes the distance of its nearest
   road node. Cells further than 1.5 km from any mapped road, or in a part of
   the network with no route to a facility, are flagged, never given a number.
6. Population: WorldPop 2020, 100 m, constrained, UN-adjusted, summed per cell.
7. Cells are grouped by nearest OSM place name so the underserved areas can be
   named.

Outputs: cairo_cells.geojson, cairo_summary.json
"""

import json
import math
import os

import geopandas as gpd
import networkx as nx
import numpy as np
import osm2geojson
import rasterio
from pyproj import Transformer
from rasterio.windows import from_bounds
from scipy.spatial import cKDTree
from shapely.geometry import Point, box

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
METRIC_CRS = "EPSG:32636"
CELL_M = 500.0
MAX_SNAP_M = 1500.0
FACILITY_BUFFER_M = 20000.0
POP_RASTER = os.path.join(DATA_DIR, "egy_ppp_2020_100m.tif")
TO_UTM = Transformer.from_crs("EPSG:4326", METRIC_CRS, always_xy=True)

THRESHOLDS = (3.0, 5.0)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_geojson_layer(name):
    with open(os.path.join(DATA_DIR, name + ".json")) as handle:
        raw = json.load(handle)
    geojson = osm2geojson.json2geojson(raw)
    features = [f for f in geojson["features"] if f.get("geometry")]
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    tags = gdf["tags"].apply(lambda t: t if isinstance(t, dict) else {})
    for key in ("amenity", "healthcare", "highway", "name", "name:en",
                "place", "emergency"):
        gdf[key] = tags.apply(lambda t, k=key: t.get(k))
    return gdf.to_crs(METRIC_CRS)


def cairo_polygon():
    with open(os.path.join(DATA_DIR, "ne_egypt.json")) as handle:
        raw = json.load(handle)
    gdf = gpd.GeoDataFrame.from_features(raw["features"], crs="EPSG:4326")
    cairo = gdf[gdf["iso_3166_2"] == "EG-C"].to_crs(METRIC_CRS)
    return cairo.geometry.iloc[0], gdf, cairo.to_crs("EPSG:4326").geometry.iloc[0]


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

def build_graph(roads):
    graph = nx.Graph()
    for geom in roads.geometry:
        lines = geom.geoms if geom.geom_type == "MultiLineString" else [geom]
        for line in lines:
            coords = list(line.coords)
            keys = [(round(x, 1), round(y, 1)) for x, y in coords]
            for i in range(len(coords) - 1):
                k1, k2 = keys[i], keys[i + 1]
                if k1 == k2:
                    continue
                length = math.hypot(coords[i + 1][0] - coords[i][0],
                                    coords[i + 1][1] - coords[i][1])
                if graph.has_edge(k1, k2):
                    if graph[k1][k2]["weight"] > length:
                        graph[k1][k2]["weight"] = length
                else:
                    graph.add_edge(k1, k2, weight=length)
    return graph


def snap_sources(graph, facilities):
    nodes = np.array(list(graph.nodes))
    tree = cKDTree(nodes)
    sources = {}
    detail = []
    for _, row in facilities.iterrows():
        geom = row.geometry
        point = geom if geom.geom_type == "Point" else geom.representative_point()
        dist, index = tree.query([point.x, point.y])
        sources[tuple(nodes[index])] = 0.0
        detail.append({"name": row.get("name"), "snap_m": float(dist)})
    return sources, detail, nodes, tree


# ---------------------------------------------------------------------------
# Cells and population
# ---------------------------------------------------------------------------

def build_cells(governorate):
    xmin, ymin, xmax, ymax = governorate.bounds
    boxes = []
    for x in np.arange(xmin, xmax, CELL_M):
        for y in np.arange(ymin, ymax, CELL_M):
            cell = box(x, y, x + CELL_M, y + CELL_M)
            if governorate.contains(cell.centroid):
                boxes.append(cell)
    return gpd.GeoDataFrame({"cell_id": range(len(boxes))},
                            geometry=boxes, crs=METRIC_CRS)


def population_grid(cells, governorate, governorate_wgs):
    west, south, east, north = governorate_wgs.bounds
    with rasterio.open(POP_RASTER) as src:
        window = from_bounds(west, south, east, north, src.transform)
        data = src.read(1, window=window)
        transform = src.window_transform(window)
        nodata = src.nodata

    values = data.astype("float64")
    if nodata is not None:
        values[data == nodata] = np.nan
    values[values < 0] = np.nan

    rows, cols = data.shape
    rr, cc = np.mgrid[0:rows, 0:cols]
    xs, ys = rasterio.transform.xy(transform, rr, cc, offset="center")
    xs, ys = TO_UTM.transform(np.array(xs).ravel(), np.array(ys).ravel())

    xmin, ymin, _, _ = governorate.bounds
    col_index = np.floor((np.array(xs) - xmin) / CELL_M).astype(int)
    row_index = np.floor((np.array(ys) - ymin) / CELL_M).astype(int)
    vals = values.ravel()
    keep = np.isfinite(vals) & (vals > 0)
    key = row_index[keep] * 100000 + col_index[keep]

    order = np.argsort(key)
    key_sorted = key[order]
    vals_sorted = vals[keep][order]
    unique, start = np.unique(key_sorted, return_index=True)
    totals = np.add.reduceat(vals_sorted, start)
    lookup = dict(zip(unique.tolist(), totals.tolist()))

    pops = []
    for cell in cells.geometry:
        cx, cy = cell.centroid.x, cell.centroid.y
        ci = int(math.floor((cx - xmin) / CELL_M))
        ri = int(math.floor((cy - ymin) / CELL_M))
        pops.append(lookup.get(ri * 100000 + ci, 0.0))
    cells["population"] = pops
    return cells


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

def distance_field(cells, graph, facilities, label):
    sources, detail, nodes, tree = snap_sources(graph, facilities)
    dist = nx.multi_source_dijkstra_path_length(graph, sources, weight="weight")
    node_dist = np.array([dist.get(tuple(n), np.inf) for n in nodes])
    centres = np.array([[g.centroid.x, g.centroid.y] for g in cells.geometry])
    d, idx = tree.query(centres)
    node_km = np.where((d <= MAX_SNAP_M) & np.isfinite(node_dist[idx]),
                       node_dist[idx], np.nan) / 1000.0
    print("  [{}] {} facilities, {} graph nodes, {:.1%} reachable".format(
        label, len(sources), graph.number_of_nodes(),
        float(np.isfinite(node_dist).mean())))
    return node_km, (d > MAX_SNAP_M), len(sources), detail


def summarise(cells, column, label):
    total = float(cells["population"].sum())
    out = {"label": label, "population_total": total}
    for threshold in THRESHOLDS:
        beyond = cells[cells[column] > threshold]
        pop = float(beyond["population"].sum())
        out["beyond_{:g}_km".format(threshold)] = {
            "population": pop,
            "share": pop / total if total else 0.0,
            "cells": int(len(beyond)),
        }
    known = cells[cells[column].notna()]
    out["population_known"] = float(known["population"].sum())
    out["mean_km"] = float(np.average(known[column],
                                      weights=np.maximum(known["population"], 1e-9)))
    out["max_km"] = float(known[column].max())
    return out


def main():
    governorate, all_gov, governorate_wgs = cairo_polygon()
    print("Cairo governorate area {:,.0f} km2".format(governorate.area / 1e6))

    roads = gpd.GeoDataFrame(
        gpd.pd.concat([load_geojson_layer("cairo_top"),
                       load_geojson_layer("cairo_sec"),
                       load_geojson_layer("cairo_ter")], ignore_index=True),
        crs=METRIC_CRS)
    roads = roads[roads.geometry.notna()]
    # keep the network a little outside the boundary: trips leave the governorate
    roads = roads[roads.intersects(governorate.buffer(3000))]
    print("roads", len(roads))

    health = load_geojson_layer("cairo_health")
    health = health[health.intersects(governorate.buffer(FACILITY_BUFFER_M))]
    print("health features", len(health))

    hospitals = health[
        (health["amenity"] == "hospital") | (health["healthcare"] == "hospital")]
    print("hospitals", len(hospitals))

    graph = build_graph(roads)
    print("graph nodes", graph.number_of_nodes(), "edges", graph.number_of_edges())

    cells = build_cells(governorate)
    cells = population_grid(cells, governorate, governorate_wgs)
    print("cells", len(cells), "population {:,.0f}".format(
        cells["population"].sum()))

    hospital_km, hospital_off, n_hosp, hosp_detail = distance_field(
        cells, graph, hospitals, "hospitals")
    cells["dist_hospital_km"] = hospital_km
    cells["off_network_hospital"] = hospital_off

    any_km, any_off, n_any, any_detail = distance_field(
        cells, graph, health, "all health facilities")
    cells["dist_any_km"] = any_km
    cells["off_network_any"] = any_off

    hospital_stats = summarise(cells, "dist_hospital_km", "nearest hospital")
    any_stats = summarise(cells, "dist_any_km", "nearest any health facility")

    # --- name the underserved areas -------------------------------------
    places = load_geojson_layer("cairo_places")
    places = places[places["name"].notna()]
    place_points = np.array([[g.centroid.x, g.centroid.y] for g in places.geometry])
    place_tree = cKDTree(place_points)
    centres = np.array([[g.centroid.x, g.centroid.y] for g in cells.geometry])
    _, nearest = place_tree.query(centres)
    cells["place"] = [places.iloc[i].get("name:en") or places.iloc[i]["name"]
                      for i in nearest]

    import re
    junk = re.compile(r"^[A-Za-z]?\d+$|^\d+$|^[A-Z]\d+$")

    def good(name):
        if not isinstance(name, str):
            return False
        if junk.match(name.strip()):
            return False
        if len(name.strip()) < 3:
            return False
        return True

    cells["place"] = [p if good(p) else None for p in cells["place"]]

    named = []
    for threshold in THRESHOLDS:
        beyond = cells[(cells["dist_hospital_km"] > threshold) &
                       cells["dist_hospital_km"].notna()]
        grouped = (beyond.dropna(subset=["place"])
                   .groupby("place")
                   .agg(population=("population", "sum"),
                        mean_km=("dist_hospital_km", "mean"),
                        cells=("population", "size"))
                   .sort_values("population", ascending=False).head(12))
        named.append({"threshold_km": threshold,
                      "places": [[k, float(row.population), round(float(row.mean_km), 2)]
                                 for k, row in grouped.iterrows()]})

    summary = {
        "governorate": "Cairo (Al Qahirah), Egypt",
        "area_km2": float(governorate.area / 1e6),
        "cells": int(len(cells)),
        "cell_size_m": CELL_M,
        "population_total": float(cells["population"].sum()),
        "hospitals": int(n_hosp),
        "health_facilities": int(n_any),
        "graph_nodes": int(graph.number_of_nodes()),
        "hospital": hospital_stats,
        "any_facility": any_stats,
        "off_network_cells": int(cells["off_network_hospital"].sum()),
        "named_areas": named,
        "thresholds_km": list(THRESHOLDS),
        "hospital_detail": hosp_detail,
    }

    print("\n--- nearest hospital ---")
    print("  population {:,.0f}".format(hospital_stats["population_total"]))
    for threshold in THRESHOLDS:
        item = hospital_stats["beyond_{:g}_km".format(threshold)]
        print("  beyond {:g} km: {:,.0f} people ({:.1%}), {} cells".format(
            threshold, item["population"], item["share"], item["cells"]))
    print("--- nearest any health facility ---")
    for threshold in THRESHOLDS:
        item = any_stats["beyond_{:g}_km".format(threshold)]
        print("  beyond {:g} km: {:,.0f} people ({:.1%}), {} cells".format(
            threshold, item["population"], item["share"], item["cells"]))
    print("\ntop underserved places (hospitals, 5 km):")
    for name, pop, mean_km in named[1]["places"][:10]:
        print("   {:34s} {:>9,.0f}  mean {:4.1f} km".format(str(name), pop, mean_km))

    cells.drop(columns=["cell_id"]).to_file(
        os.path.join(HERE, "cairo_cells.geojson"), driver="GeoJSON")
    with open(os.path.join(HERE, "cairo_summary.json"), "w") as handle:
        json.dump(summary, handle, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
