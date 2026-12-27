"""
Download every input of the Cairo accessibility analysis into data/.

    python fetch_data.py

Sources
-------
- OpenStreetMap, via the Overpass API (ODbL 1.0).
- WorldPop 2020, Egypt, 100 m, constrained, UN-adjusted (CC BY 4.0).
- Natural Earth admin-1 boundaries, public domain.
"""

import json
import os
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

# The governorate bounding box, with a margin for facilities just outside it
BBOX = "29.74,31.20,30.36,31.96"

OVERPASS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

QUERIES = {
    "cairo_top": ('way["highway"~"^(motorway|trunk|primary|motorway_link|'
                  'trunk_link|primary_link)$"]({bbox});'),
    "cairo_sec": 'way["highway"~"^(secondary|secondary_link)$"]({bbox});',
    "cairo_ter": 'way["highway"~"^(tertiary|tertiary_link)$"]({bbox});',
    "cairo_health": ('(node["amenity"~"^(hospital|clinic|doctors|pharmacy|'
                     'health_post|dentist)$"]({bbox});'
                     'way["amenity"~"^(hospital|clinic|doctors|pharmacy|'
                     'health_post|dentist)$"]({bbox});'
                     'node["healthcare"]({bbox});way["healthcare"]({bbox}););'),
    "cairo_water": ('(way["natural"="water"]({bbox});'
                    'relation["natural"="water"]({bbox});'
                    'way["waterway"~"^(river|canal)$"]({bbox}););'),
    "cairo_places": ('(node["place"~"^(suburb|neighbourhood|quarter|town|'
                     'village|city_district|borough)$"]({bbox}););'),
}

NE_URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
          "master/geojson/ne_10m_admin_1_states_provinces.geojson")
WORLDPOP_URL = ("https://data.worldpop.org/GIS/Population/"
                "Global_2000_2020_Constrained/2020/BSGM/EGY/"
                "egy_ppp_2020_UNadj_constrained.tif")


def overpass(name, body):
    path = os.path.join(DATA, name + ".json")
    if os.path.exists(path):
        print("cached", name)
        return
    query = "[out:json][timeout:300];" + body.format(bbox=BBOX) + "out geom;"
    for endpoint in OVERPASS:
        try:
            response = requests.post(endpoint, data={"data": query}, timeout=600)
            if response.status_code == 200 and response.content[:2] == b"{\"":
                with open(path, "wb") as handle:
                    handle.write(response.content)
                print("saved", name, len(response.content) // 1024, "kB")
                return
            print("  {} answered {}".format(endpoint, response.status_code))
        except requests.RequestException as exc:
            print("  {} failed: {}".format(endpoint, exc))
        time.sleep(5)
    raise RuntimeError("could not download " + name)


def main():
    for name, body in QUERIES.items():
        overpass(name, body)

    locator = os.path.join(DATA, "ne_egypt.json")
    if not os.path.exists(locator):
        print("downloading Natural Earth admin-1 boundaries")
        everything = requests.get(NE_URL, timeout=600).json()
        egypt = {"type": "FeatureCollection",
                 "features": [f for f in everything["features"]
                              if f["properties"].get("admin") == "Egypt"]}
        with open(locator, "w") as handle:
            json.dump(egypt, handle)
        print("saved ne_egypt.json")

    pop = os.path.join(DATA, "egy_ppp_2020_100m.tif")
    if not os.path.exists(pop):
        print("downloading WorldPop 2020 (about 10 MB)")
        response = requests.get(WORLDPOP_URL, timeout=900)
        response.raise_for_status()
        with open(pop, "wb") as handle:
            handle.write(response.content)
        print("saved egy_ppp_2020_100m.tif")


if __name__ == "__main__":
    main()
