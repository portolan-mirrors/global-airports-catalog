# Aerodromes (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Aerodromes, airstrips and heliports as mapped in [OpenStreetMap](https://www.openstreetmap.org/): 52,487 features, 25,092 of them with a drawn outline and the rest as points. Taken from the [Overture Maps](https://overturemaps.org/) base theme, which republishes OSM each month and classifies each aerodrome (international, regional, municipal, private, military, seaplane, airstrip, heliport). Each row keeps the OSM codes (icao, iata, faa), the wikidata link, the OSM element id and edit date, and a derived link to the matching [OurAirports](../../ourairports/airports/README.md) record. 12,976 features have no OurAirports record by code or within 2 km. Runways, taxiways, aprons and helipads are in [airfield features](../osm-airfield-features/README.md). © OpenStreetMap contributors, under the ODbL, whose share-alike terms can apply to databases derived from it (see the [OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines)). Read the [AGENTS.md](AGENTS.md) guide before you query.

Mirrored release: Overture `2026-11-18.0`. OSM edits in this release run from
2008-07-20 to 2026-10-31.

## What a row is

One OpenStreetMap element tagged `aeroway=aerodrome`, `aeroway=airstrip` or
`aeroway=heliport` (see [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway) and
[Tag:aeroway=aerodrome](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome)).
Overture assigns the `class`; the raw OSM tags are kept beside it.

| Overture class | Features |
|---|---:|
| airport | 38,119 |
| airstrip | 5,482 |
| military_airport | 2,115 |
| municipal_airport | 1,406 |
| international_airport | 1,336 |
| private_airport | 1,304 |
| regional_airport | 1,050 |
| heliport | 865 |
| seaplane_airport | 810 |

| Mapped as | Features |
|---|---:|
| point | 27,387 |
| outline | 25,092 |
| line | 8 |

## Codes and links

| Codes tagged | Features |
|---|---:|
| no code tagged | 26,284 |
| FAA or local code only | 9,491 |
| ICAO and IATA | 8,022 |
| ICAO only | 7,746 |
| IATA only | 944 |

24,295 features (46.3%) carry a `wikidata` tag.

## Against OurAirports

`ourairports_id` links 38,100 distinct OurAirports records. How each feature was matched:

| Match | Features |
|---|---:|
| within 2 km | 17,632 |
| icao | 14,627 |
| none | 12,976 |
| faa | 6,356 |
| iata | 896 |

The 12,976 unmatched features, by class — the first place to look for airports
OurAirports lacks (or for OSM features that are not really aerodromes):

| Class | Features |
|---|---:|
| airport | 8,464 |
| airstrip | 3,667 |
| military_airport | 306 |
| heliport | 224 |
| private_airport | 146 |
| seaplane_airport | 92 |
| municipal_airport | 37 |
| regional_airport | 23 |
| international_airport | 17 |

The [source gaps](../../derived/source-gaps/README.md) collection follows this up across every source.

## Quirks

- Overture's `class` is derived from OSM tags by Overture, not stated by a mapper, and Overture publishes
  no mapping table. `airport` is by far the largest class (38,119 rows); the
  [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)
  cross-tabulates class against the OSM tags.
- `aerodrome_type` and `aerodrome` are free text in practice; values such as `military/public` and
  `international;public` occur.
- `ele` is text. Cast with `try_cast(ele AS DOUBLE)`; units are metres by OSM convention, not enforced.
- An aerodrome can appear twice: once as an outline and once as a separate node. Both rows are kept, as in OSM.
- `id` is Overture's, and Overture does not yet keep base-theme ids stable across releases. Use `osm_type`/`osm_id`.

## Fixing the data

Edit OpenStreetMap. Each row's `osm_url` opens the element; the
[aerodrome tagging page](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome) says how to map one.
Fixes reach Overture within a monthly release or two, and this catalog on its next rebuild.

## Further reading

- [Overture base theme guide](https://docs.overturemaps.org/guides/base/) and [infrastructure schema](https://docs.overturemaps.org/schema/reference/base/infrastructure)
- [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright)
- Chen et al., [Assessing completeness of global airport data in OSM](https://ica-adv.copernicus.org/articles/4/3/2023/) (2023)
- This catalog's [research dossier on Overture and OSM](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`osm-aerodromes.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet) | 17.3 MB |
| PMTiles | [`osm-aerodromes.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.pmtiles) | 48.9 MB |

Row count: 52,487 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Overture aerodrome class (default) | Blues are international, regional and municipal airports, green general airports and pale green private ones, grey military, cyan seaplane bases, orange airstrips and magenta heliports. At low zooms an outline too small to see is drawn as a dot, and only the larger classes appear until zoom 5 or so. |
| Codes tagged in OpenStreetMap | Dark purple aerodromes carry both icao and iata tags, light purple icao only, orange iata only, lilac only an faa or local_ref code, grey no code at all. |
| Matched to OurAirports | Green aerodromes were linked to an OurAirports record by ICAO, IATA or FAA code, yellow only by being within 2 km of one, and red ones have no OurAirports record nearby: candidates missing from OurAirports. |
| Mapped as outline or point | Blue aerodromes have a drawn outline in OpenStreetMap, red ones are a single point that a mapper could improve. |
| Year last edited in OpenStreetMap | Pale to dark magenta by the year of the latest edit: before 2012, 2012-2015, 2016-2018, 2019-2021, 2022-2023, 2024-2025, 2026. |
| In OpenStreetMap but not in OurAirports | Only the aerodromes with no OurAirports record by code or within 2 km, coloured by Overture class. |

## Source and license

Producer: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Original source: [Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap)](https://docs.overturemaps.org/guides/base/infrastructure/).
Original files:

- [Overture getting-data guide (the base/infrastructure GeoParquet on S3 and Azure is the input)](https://docs.overturemaps.org/getting-data/)
- [Overture infrastructure schema reference](https://docs.overturemaps.org/schema/reference/base/infrastructure)

Mirrored release: **Overture 2026-11-18.0**.

License: [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). OpenStreetMap data is © OpenStreetMap contributors and available under the ODbL; Overture republishes it in its base theme under the same licence. The ODbL's share-alike applies to derivative databases: the parts that contain or are derived from OSM data. Whether a given combination with other data is a derivative database, a collective database or a produced work is set out in the OSMF [licence FAQ](https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ) and [community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines). This summary is not legal advice.

Attribution: *© OpenStreetMap contributors (ODbL), via Overture Maps Foundation*

Cite as: *OpenStreetMap contributors, via Overture Maps Foundation base theme release 2026-11-18.0, infrastructure features with subtype airport. https://www.openstreetmap.org/copyright*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
