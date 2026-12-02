# Aerodrome areas of the Netherlands (PDOK / Kadaster)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

26 aerodrome-area polygons of the Netherlands from PDOK's INSPIRE 'Vervoersnetwerken' (transport networks) service, which Kadaster fills from TOP10NL, part of the national topographic register (BRT). Each row has only a name, an identifier and a version date, so airports are matched to OurAirports by position. It covers the larger Dutch airports and military airbases only. Public Domain Mark 1.0: no known copyright restrictions, no attribution duty.

Source: [PDOK OGC API collection `aerodromearea`](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea) (EPSG:4326 as served; the service's storage CRS is EPSG:4258).
The service describes itself as 'INSPIRE transportnetwerken, geharmoniseerd, gevuld met relevante objecten uit TOP10NL (onderdeel van de
Basisregistreatie Topografie BRT), geproduceerd en beheerd door het Kadaster', and its landing page links the licence 'Public Domain Mark 1.0'.

## What a row is

One row per `aerodromearea` object: a polygon with `geographical_name`, `local_id`, `namespace` and `begin_lifespan_version`. 26 rows,
26 with geometry, 26 in the tiles. The areas range from 3.9 to 1,740.5 ha (median 130.7). The version dates
(2021-09-01 to 2025-06-01) are all first-of-month; the count by year is
2021: 14, 2023: 3, 2024: 6, 2025: 3.

The collection description says an Aerodromearea is 'een luchthaven op een groter vliegveld dat ingericht is op de aankomst en het vertrek van passagiers
en goederen' (the part of a larger airfield set up for arrival and departure of passengers and goods). Whether every polygon is the whole airfield or only
that part is not documented; the match table below lets you judge by the areas.

## Coverage and completeness

OurAirports lists 41 land airports (plus closed fields) and 195 heliports in the Netherlands; this layer has 26 polygons, so it is a selection of
the larger airfields. PDOK does not state its selection rule. There is no ICAO or IATA code.

## Join to OurAirports

Derived by this catalog: the OurAirports land-airport or closed point inside the polygon, else the nearest within 5 km, best pair first, each OurAirports row once.
**26 of 26 polygons (100.0%) match.** Check each pair by name:

| `geographical_name` | OurAirports name | ident | type | rule | metres |
|---|---|---|---|---|---:|
| Ameland | Ameland Airport Ballum | EHAL | small_airport | inside polygon | 0 |
| Breda | Breda International Airport | EHSE | small_airport | inside polygon | 0 |
| De Kooy | De Kooy Airfield / Den Helder Naval Air Station | EHKD | medium_airport | inside polygon | 0 |
| De Peel | De Peel Air Base | NL-0146 | closed | inside polygon | 0 |
| Deelen | Deelen Air Base | EHDL | medium_airport | inside polygon | 0 |
| Drachten | Drachten Airfield | EHDR | small_airport | inside polygon | 0 |
| Eelde | Groningen Airport Eelde | EHGG | large_airport | inside polygon | 0 |
| Eindhoven | Eindhoven Airport | EHEH | large_airport | inside polygon | 0 |
| Gilze-Rijen | Gilze Rijen Air Base | EHGR | medium_airport | inside polygon | 0 |
| Hilversum | Hilversum Airfield | EHHV | small_airport | inside polygon | 0 |
| Hoogeveen | Hoogeveen Airfield | EHHO | small_airport | inside polygon | 0 |
| Kempen|Budel | Kempen Airport Budel | EHBD | medium_airport | inside polygon | 0 |
| Leeuwarden | Leeuwarden Air Base | EHLW | medium_airport | inside polygon | 0 |
| Lelystad | Lelystad Airport | EHLE | medium_airport | inside polygon | 0 |
| Maastricht Aachen | Maastricht Aachen Airport | EHBK | large_airport | inside polygon | 0 |
| Midden Zeeland | Midden-Zeeland Airfield | EHMZ | small_airport | inside polygon | 0 |
| Middenmeer | Middenmeer Airfield | NL-0024 | small_airport | inside polygon | 0 |
| Oostwold | Oostwold Airfield | EHOW | small_airport | inside polygon | 0 |
| Rotterdam | Rotterdam The Hague Airport | EHRD | large_airport | inside polygon | 0 |
| Schiphol | Amsterdam Airport Schiphol | EHAM | large_airport | inside polygon | 0 |
| Stadskanaal | Stadskanaal Airfield | EHST | small_airport | nearest within 5 km | 105 |
| Teuge | Teuge Airport | EHTE | small_airport | inside polygon | 0 |
| Texel | Texel International Airport | EHTX | small_airport | inside polygon | 0 |
| Twente | Twente Airport | EHTW | medium_airport | inside polygon | 0 |
| Volkel | Volkel Air Base | EHVK | medium_airport | inside polygon | 0 |
| Woensdrecht | Woensdrecht Air Base | EHWO | medium_airport | inside polygon | 0 |

## Fixing the data

Report errors to Kadaster, the producer, through [PDOK](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/). Do not file data corrections against this mirror.

## Further reading

- [PDOK Vervoersnetwerken landing page](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/) and [collection](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea)
- [Public Domain Mark 1.0](https://creativecommons.org/publicdomain/mark/1.0/deed.nl)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 7

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`nl-pdok-aerodromes.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet) | 0.1 MB |
| PMTiles | [`nl-pdok-aerodromes.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.pmtiles) | 0.0 MB |

Row count: 26 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Type of the matched OurAirports airport (default) | Colour is the OurAirports type of the airport each polygon was matched to by position: red large, orange medium, blue small, grey closed. Unmatched polygons are pale grey. PDOK itself gives no type. |
| Polygon area (hectares) | Light-to-dark red steps by polygon area: under 50 ha, 50-99, 100-199, 200-399, 400-999 and 1,000 ha or more. |
| Year of the object's current version | Colour by the year of `begin_lifespan_version`: pale green 2021, teal 2023, cyan 2024, dark blue 2025. |
| Match to OurAirports | Blue polygons contain an OurAirports airport point, orange ones were matched to the nearest within 5 km; grey ones have no counterpart. |

## Source and license

Producer: [Kadaster](https://www.kadaster.nl/).
Original source: [PDOK Vervoersnetwerken (INSPIRE geharmoniseerd), collection aerodromearea](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea).
Original files:

- [aerodromearea items, OGC API Features (original)](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea/items?f=json)
- [aerodromearea collection description](https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea?f=json)

Mirrored release: **PDOK brt-vervoersnetwerken aerodromearea, collection updated 2026-11-20**.

License: [Public Domain Mark 1.0](https://creativecommons.org/publicdomain/mark/1.0/). The OGC API landing page lists a license link titled 'Public Domain Mark 1.0' (https://creativecommons.org/publicdomain/mark/1.0/deed.nl). A Public Domain Mark labels a work as free of known copyright restrictions; it is not a licence grant and imposes no attribution duty. Kadaster is named as producer and manager in the service description.

Attribution: *Kadaster, BRT TOP10NL via PDOK (INSPIRE Vervoersnetwerken), Public Domain Mark 1.0*

Cite as: *Kadaster. INSPIRE Vervoersnetwerken (geharmoniseerd), collection aerodromearea, derived from TOP10NL (Basisregistratie Topografie). PDOK. https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
