# Aerodromes of Switzerland (FOCA)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 87 aerodromes and heliports of Switzerland in the Federal Office of Civil Aviation's (FOCA, BAZL) layer 'Civil and military aerodromes', as points. FOCA classifies each in four languages (public-use aerodrome, private airfield, military, joint civil-military, water aerodrome, heliport) and, for airfields, says whether the runway is paved. This catalog adds English-derived classes for type, surface and access, and a join to OurAirports. FOCA states that the layer is not an official aeronautical data publication. Open use, source must be provided.

Source: FOCA's GeoPackage `flugplaetze-heliports_2056.gpkg` on [geo.admin.ch](https://data.geo.admin.ch/ch.bazl.flugplaetze-heliports/flugplaetze-heliports/flugplaetze-heliports_2056.gpkg) (layer in EPSG:2056 / LV95), listed on
[opendata.swiss](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze). The release line below gives the date the producer's STAC record shows.

## What a row is

One row per aerodrome or heliport. 87 rows, 87 with geometry, 87 in the tiles. `icao` is filled and unique on every row.
FOCA's description says the 'official list of aerodromes and heliports authorized by the FOCA has been published under point AD 1.3 of the Swiss
Aeronautical Information Publication (AIP)' and 'This is not an official aeronautical data publication. The information provided does not necessarily
reflect the latest operational data.' For operations use the AIP.

| `type_e` | Rows |
|---|---:|
| Airfield (private); Unpaved runway | 24 |
| Heliport | 23 |
| Airfield (private); Paved runway | 19 |
| Aerodrome, available for public use | 12 |
| Military; Paved runway | 4 |
| Civil and military, joint; Paved runway | 3 |
| Wateraerodrome; Unpaved runway | 1 |
| Civil and military, joint, available for public use | 1 |

`type_class`, `runway_surface` and `access` are derived by this catalog by splitting and matching the English `type_e` text; FOCA documents no code
list or data dictionary, so these readings are of the wording only. The layer has no elevation unit documented: the
82 filled values run 197 to 2,230, which reads as metres.

## Coverage and completeness

- 23 of 87 rows are heliports; `canton` covers 24 values.
- The layer lists FOCA-recognised sites only, which is far fewer than OurAirports' Swiss records (private landing sites, mountain landing areas and many heliports are in OurAirports but not here).

## Join to OurAirports

Derived by this catalog: `icao` equal to an OurAirports `ident`, `icao_code` or `gps_code`; else a compatible-type point within 150 m; else the nearest
compatible point within 5 km. **80 of 87 rows (92.0%) match**, 75 by code.

| `ourairports_match` | Rows |
|---|---:|
| icao code | 75 |
| null | 7 |
| within 150 m | 3 |
| nearest within 5 km | 2 |

Unmatched: LSPW Wangen (Wateraerodrome); LSWB Blumental (Airfield (private)); LSWL Lauberhorn (Airfield (private)); LSWM Männlichen (Airfield (private)); LSWS Schwarzsee (Airfield (private)); LSXA Tavanasa (Heliport); LSXN Haltikon (Heliport). Code matches more than 2 km apart: none.

## Fixing the data

Report errors to FOCA, the producer ([FOCA page](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze)). Do not file data corrections against this mirror.

## Further reading

- [Dataset on opendata.swiss](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze) and [terms of use](https://opendata.swiss/en/terms-of-use/)
- [FOCA page on civil and military aerodromes](https://www.bazl.admin.ch/de/zivile-und-militaerische-flugplaetze) (German)
- [geo.admin.ch STAC collection](https://data.geo.admin.ch/api/stac/v1/collections/ch.bazl.flugplaetze-heliports)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 5

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`ch-foca-aerodromes.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet) | 0.0 MB |
| PMTiles | [`ch-foca-aerodromes.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.pmtiles) | 0.1 MB |

Row count: 87 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Type of aerodrome (default) | FOCA's English type: purple heliports, blue private airfields, red aerodromes available for public use, dark grey military, orange civil-military joint, dark gold joint and public, green water aerodrome. |
| Runway surface | Indigo aerodromes have a paved runway, brown an unpaved one; grey rows state no surface (heliports and public-use aerodromes). |
| Public, private or military | Red aerodromes are available for public use, blue are private, dark grey military, orange civil-military joint; grey rows (heliports, water aerodrome) say nothing about access. |
| Elevation (metres, unit undocumented) | Green-to-brown steps by `elevation`: below 400, 400-599, 600-899, 900-1,299, 1,300-1,799 and 1,800 or more. Rows with no elevation are grey. |
| Match to OurAirports | Green where the FOCA ICAO code is also an OurAirports code, light blue matched by position within 150 m, orange nearest within 5 km; grey rows have no OurAirports counterpart. |

## Source and license

Producer: [Federal Office of Civil Aviation FOCA (BAZL)](https://www.bazl.admin.ch/bazl/en/home.html).
Original source: [FOCA (BAZL) Civil and military aerodromes, geo.admin.ch](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze).
Original files:

- [flugplaetze-heliports_2056.gpkg (original, EPSG:2056)](https://data.geo.admin.ch/ch.bazl.flugplaetze-heliports/flugplaetze-heliports/flugplaetze-heliports_2056.gpkg)
- [geo.admin.ch STAC collection ch.bazl.flugplaetze-heliports](https://data.geo.admin.ch/api/stac/v1/collections/ch.bazl.flugplaetze-heliports)
- [geocat.ch metadata record (terms of use)](https://www.geocat.ch/geonetwork/srv/eng/catalog.search#/metadata/4fbaa79b-688f-4060-9afd-b1c5b2147ee2)

Mirrored release: **geo.admin.ch item flugplaetze-heliports, updated 2026-03-18 (STAC item datetime 2026-03-19)**.

License: [opendata.swiss terms of use: Open use. Must provide the source. (OPEN BY)](https://opendata.swiss/en/terms-of-use/). The geocat.ch metadata record of the dataset (https://www.geocat.ch/geonetwork/srv/eng/catalog.search#/metadata/4fbaa79b-688f-4060-9afd-b1c5b2147ee2) gives the terms as 'Opendata BY: Open use. Must provide the source.', and the STAC collection links to https://opendata.swiss/en/terms-of-use/#terms_by. The terms page says for that category: 'You may use this dataset for non-commercial purposes.', 'You may use this dataset for commercial purposes.' and 'You must provide the source (author, title and link to the dataset).' The opendata.swiss dataset page itself shows no licence field. The FOCA description adds: 'This is not an official aeronautical data publication.' The geo.admin.ch STAC collection lists `license: proprietary`, which is a placeholder, not a separate licence.

Attribution: *Federal Office of Civil Aviation FOCA (BAZL), 'Civil and military aerodromes', https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze*

Cite as: *Federal Office of Civil Aviation FOCA (BAZL). Civil and military aerodromes (ch.bazl.flugplaetze-heliports), geo.admin.ch / opendata.swiss. https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
