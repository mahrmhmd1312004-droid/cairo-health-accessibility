# Data sources and licences

## Health facilities and road network

- Source: **OpenStreetMap**, downloaded from the Overpass API
  (mirror: maps.mail.ru/osm/tools/overpass/api/interpreter), 27 December 2026.
- Licence: **Open Database Licence (ODbL) 1.0** —
  https://opendatacommons.org/licenses/odbl/1-0/
- Attribution: © OpenStreetMap contributors. The ODbL requires this
  attribution to be kept on any map or product made from the data.

## Population

- Source: **WorldPop** Global 2000-2020, Egypt, 100 m, constrained,
  UN-adjusted, 2020 (`egy_ppp_2020_UNadj_constrained.tif`),
  https://www.worldpop.org
- Licence: **CC BY 4.0**.
- Note: WorldPop is a modelled population surface, not a census count.

## Boundaries

- **Natural Earth** admin-1 states and provinces (10 m), Egypt,
  https://www.naturalearthdata.com — **public domain**.
- Used for the Cairo governorate outline, the locator inset and the
  Greater Cairo context inset.

## Sources checked and not used

- **Egyptian official geoportal (egis.idsc.gov.eg)**: returned HTTP 503
  (Service Unavailable) when queried on 27 December 2026, so no official
  Egyptian layers were used.
- **HDX** (`hotosm_egy_health_facilities`, `egypt-healthsites`): available and
  OSM-derived; usable as a cross-check of the OSM facility counts.

## What the analysis does and does not show

- Distances are measured along the **mapped OSM road network** from motorway
  to tertiary roads. Local streets are not in the network, so real street
  distances are slightly shorter than the figures here.
- OSM coverage of health facilities in Egypt is **incomplete**. The counts
  describe what is mapped, not the real supply of hospitals.
- Cells with no mapped road within 1.5 km are shown as *no mapped road
  access* rather than being given a distance.

## No personal data

This project contains no personal data.
