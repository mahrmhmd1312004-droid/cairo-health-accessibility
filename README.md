# Health-service accessibility in Cairo Governorate

A GIS analysis of how far Cairo's residents live from health care, measured
along the road network rather than as a straight line, mapped as a printed map
sheet.

**The finding:** of Cairo Governorate's 9.64 million residents, **651,478
people (6.8%)** live more than 5 km by road from the nearest hospital mapped in
OpenStreetMap, and **1,529,237 (15.9%)** live more than 3 km away. For any
health facility (clinic, pharmacy, doctor, dentist) the figures are lower —
480,344 (5.0%) beyond 5 km and 1,153,848 (12.0%) beyond 3 km — so the gap is
specifically a hospital gap.

The worst-served areas are Salam City (228,895 residents, 6.5 km mean distance),
Nazlet Al-Jabriyah (91,470, 7.6 km), Al Maraziq (19,029, 5.9 km), Wadi Hof
(18,920, 7.3 km) and Madinaty (14,225, 11.2 km).

![The map sheet](cairo_map.png)

## What is in this repository

| File | What it is |
| --- | --- |
| `cairo_map.png` | the map sheet, A4 landscape, 300 dpi |
| `cairo_map.pdf` | the same sheet as a print-ready PDF |
| `fetch_data.py` | downloads every input (OSM, WorldPop, Natural Earth) into `data/` |
| `analyze_cairo.py` | the accessibility analysis: road graph, distances, population, statistics |
| `render_cairo.py` | draws the sheet from the analysis output |
| `DATA_LICENCE.md` | data sources, licences and limits |
| `cairo_summary.json`, `cairo_cells.geojson` | analysis results, written by `analyze_cairo.py`; not included in this repository |

`cairo_cells.geojson` and `cairo_summary.json` are not committed here: the
GeoJSON is about 7 MB. `analyze_cairo.py` writes both when it runs, and the
figures they hold are the ones in the text above and on the sheet.

## Method

1. **Study area** — the Cairo Governorate boundary from Natural Earth admin-1.
2. **Road network** — OpenStreetMap motorway, trunk, primary, secondary and
   tertiary roads, turned into a graph of 253,887 nodes; edge weight is length
   in metres.
3. **Facilities** — every health facility mapped in OSM inside the governorate
   plus a 20 km margin (residents near the boundary use hospitals outside it):
   230 hospitals and 603 health facilities in total.
4. **Distance** — a multi-source Dijkstra run from the hospitals, and again from
   all health facilities, gives the shortest network distance from every road
   node to the nearest facility.
5. **Cells** — the governorate is divided into 500 m cells. Each cell takes the
   distance of its nearest road node; cells further than 1.5 km from any mapped
   road, or with no route to a facility, are shown as *no mapped road access*
   and are never given a number.
6. **Population** — WorldPop 2020 (100 m, constrained, UN-adjusted) summed per
   cell; 9,640,579 people in the governorate.
7. **Naming** — each cell is assigned to its nearest OSM place name, so the
   underserved population can be reported by area.

Everything on the sheet is computed by the scripts: the class breaks, the
statistics table, the bar chart and the named areas.

## Data and licences

- Health facilities and roads: © OpenStreetMap contributors, **ODbL 1.0**.
- Population: **WorldPop 2020**, 100 m constrained, UN-adjusted, **CC BY 4.0**.
- Boundaries: **Natural Earth** admin-1, **public domain**.
- The Egyptian official geoportal (egis.idsc.gov.eg) returned HTTP 503 when
  queried, so no official Egyptian layers are used.

## Limits

- OSM coverage of health facilities in Egypt is incomplete. The figures describe
  **mapped provision**, not the real supply of hospitals.
- The network holds major roads only, so real street distances are slightly
  shorter than the figures here.
- WorldPop is a modelled population surface, not a census.
- The map shows 2026 OSM data and 2020 population in the same frame; it is a
  snapshot of provision, not a time series.

## Running it

```
python fetch_data.py     # about 30 MB of downloads
python analyze_cairo.py  # writes cairo_cells.geojson and cairo_summary.json
python render_cairo.py   # writes cairo_map.png and cairo_map.pdf
```

Requirements: `geopandas`, `shapely`, `pyproj`, `networkx`, `rasterio`,
`scipy`, `osm2geojson`, `requests`, `matplotlib`, `arabic-reshaper`,
`python-bidi`, and the Noto Sans / Noto Naskh Arabic fonts.

---

# إمكانية الوصول إلى الخدمات الصحية في محافظة القاهرة

تحليل مكاني لمدى بُعد سكان القاهرة عن الخدمات الصحية **على شبكة الطرق**، مش
بخط مستقيم، ومعروض في لوحة خرائط جاهزة للطبع.

**النتيجة:** من أصل ٩.٦٤ مليون نسمة في محافظة القاهرة، **٦٥١,٤٧٨ شخص (٦.٨٪)**
يبعدون أكثر من ٥ كم بالطريق عن أقرب مستشفى مسجّل في OpenStreetMap، و**١,٥٢٩,٢٣٧
(١٥.٩٪)** يبعدون أكثر من ٣ كم. أما بالنسبة لأي منشأة صحية (عيادة أو صيدلية أو
طبيب أو أسنان) فالأرقام أقل: ٤٨٠,٣٤٤ (٥.٠٪) أبعد من ٥ كم، و١,١٥٣,٨٤٨ (١٢.٠٪)
أبعد من ٣ كم — يعني الفجوة الحقيقية في **المستشفيات** بالتحديد.

أسوأ المناطق: مدينة السلام (٢٢٨,٨٩٥ نسمة، متوسط ٦.٥ كم)، نزلة الجبرية (٩١,٤٧٠،
٧.٦ كم)، المرازيق (١٩,٠٢٩، ٥.٩ كم)، وادي حوف (١٨,٩٢٠، ٧.٣ كم)، ومدينتي
(١٤,٢٢٥، ١١.٢ كم).

## الطريقة باختصار

1. حدود المحافظة من Natural Earth (ملكية عامة).
2. شبكة الطرق من OpenStreetMap: الطرق السريعة والرئيسية والثانوية والفرعية،
   اتحولت لشبكة فيها ٢٥٣,٨٨٧ عقدة، ووزن كل وصلة طولها بالمتر.
3. المنشآت الصحية المسجّلة في OSM داخل المحافظة وحولها ٢٠ كم: ٢٣٠ مستشفى و٦٠٣
   منشأة صحية.
4. حساب أقصر مسافة على الشبكة من كل عقدة لأقرب منشأة (خوارزمية Dijkstra من
   كل المصادر).
5. تقسيم المحافظة لخلايا ٥٠٠ متر، وكل خلية تاخد مسافة أقرب عقدة طريق ليها؛
   والخلايا اللي مفيش جنبها طريق مرسوم في حدود ١.٥ كم بتتعلّم «مفيش وصول
   بالطرق المرسومة» ومبتاخدش رقم.
6. السكان من WorldPop 2020 (دقة ١٠٠ متر) مجموعين على كل خلية: ٩,٦٤٠,٥٧٩ نسمة.

## المصادر والتراخيص

- المنشآت الصحية والطرق: © مساهمو OpenStreetMap، رخصة **ODbL 1.0**.
- السكان: **WorldPop 2020**، رخصة **CC BY 4.0**.
- الحدود الإدارية: **Natural Earth**، ملكية عامة (public domain).
- بوابة مصر الجغرافية الرسمية (egis.idsc.gov.eg) ردّت بخطأ 503 وقت المحاولة،
  فمفيش طبقات رسمية مصرية مستخدمة.

## الحدود والتحفظات

- تغطية OpenStreetMap للمنشآت الصحية في مصر ناقصة، فالأرقام بتوصف **المرسوم**،
  مش الإمداد الحقيقي بالمستشفيات.
- الشبكة فيها الطرق الرئيسية بس، فالمسافات الحقيقية في الشوارع أقل شوية.
- WorldPop سطح سكاني مُنمذج، مش تعداد.
- كل الأرقام على الخريطة متحسبة من السكربتات، مش مكتوبة بإيد.
