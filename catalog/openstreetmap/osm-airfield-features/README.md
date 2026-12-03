# Runways, taxiways and aprons (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The inside of the world's airfields as mapped in [OpenStreetMap](https://www.openstreetmap.org/): 527,293 runways, taxiways, taxilanes, stopways, aprons, helipads, gates and launch pads, as lines, areas and points, from the [Overture Maps](https://overturemaps.org/) base theme. Each feature keeps its OSM tags (runway designator, surface, width), a derived paved/unpaved surface class and length, and a link to the [OSM aerodrome](../osm-aerodromes/README.md) outline it lies in, and through it to [OurAirports](../../ourairports/airports/README.md). © OpenStreetMap contributors, under the ODbL. Read the [AGENTS.md](AGENTS.md) guide before you query.

Mirrored release: Overture `2026-11-18.0` (OSM edits from 2007-04-14 to 2026-10-31).

## What a row is

One OpenStreetMap element with one of these aeroway tags, as Overture classifies it:

- `runway`: [aeroway=runway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Drunway): the strip aircraft take off from and land on; a line along the centreline, or an area.
- `stopway`: [aeroway=stopway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dstopway): the area beyond a runway end for an aborted take-off.
- `taxiway`: [aeroway=taxiway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxiway): the path between runways and aprons.
- `taxilane`: [aeroway=taxilane](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxilane): a taxi path inside an apron, leading to stands.
- `apron`: [aeroway=apron](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dapron): where aircraft park, load and refuel.
- `helipad`: [aeroway=helipad](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dhelipad): a landing area for helicopters.
- `airport_gate`: [aeroway=gate](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dgate): a boarding gate, usually a point.
- `launchpad`: A launch pad; Overture classifies these under airport infrastructure (OSM aeroway=launchpad or similar).

| Class | Features |
|---|---:|
| taxiway | 295,291 |
| helipad | 71,079 |
| runway | 66,758 |
| apron | 48,791 |
| airport_gate | 21,707 |
| taxilane | 19,725 |
| stopway | 3,864 |
| launchpad | 78 |

By class and geometry:

| Class (geometry) | Features |
|---|---:|
| taxiway (line) | 293,303 |
| runway (line) | 63,988 |
| helipad (area) | 61,344 |
| apron (area) | 48,791 |
| airport_gate (point) | 21,707 |
| taxilane (line) | 19,725 |
| helipad (point) | 9,735 |
| stopway (line) | 3,864 |
| runway (area) | 2,770 |
| taxiway (area) | 1,988 |
| launchpad (area) | 78 |

Runway lines add up to 64,702 km. 31,587 of 66,758 runways
(47.3%) lie inside a mapped aerodrome outline; the rest
belong to aerodromes mapped only as a point, or not mapped at all.

Runway surfaces:

| Surface class | Features |
|---|---:|
| unpaved | 31,326 |
| paved | 18,068 |
| not tagged | 16,793 |
| other | 486 |
| water | 85 |

## Quirks

- A runway is usually a centreline (LineString); some mappers draw it as an area too, so one physical
  runway can appear twice.
- `width`, `length` and `ele` are free text; cast with `try_cast(... AS DOUBLE)`.
- `surface_class` groups the OSM surface values; untagged surfaces are common.
- The tiles start at zoom 6: these features are too small to see below it.

## Fixing the data

Edit OpenStreetMap through each row's `osm_url`. The runway tagging page is
[Tag:aeroway=runway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Drunway).

## Further reading

- [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway) and the pages linked from it
- [Overture base theme guide](https://docs.overturemaps.org/guides/base/)
- This catalog's [research dossier on Overture and OSM](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`osm-airfield-features.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet) | 75.8 MB |
| PMTiles | [`osm-airfield-features.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.pmtiles) | 131.5 MB |

Row count: 527,293 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Feature type (default) | Black runways, grey stopways, amber taxiways and pale taxilanes, lavender aprons, magenta helipads, green gates and red launch pads. The legend lists every class; lines carry the same colours. |
| Surface (paved or unpaved) | Purple features are tagged with a paved surface (asphalt, concrete, ...), brown with an unpaved one (grass, gravel, dirt, ...), blue water; lilac is any other value and grey has no surface tag. |
| Runways only, by surface | Only runways and stopways, coloured by surface as in the surface style, so the paved and grass strips of an airfield stand out. |
| Inside a mapped aerodrome outline | Green features lie inside an OpenStreetMap aerodrome outline; red ones do not, which usually means the aerodrome is mapped only as a point, or not at all. |
| Year last edited in OpenStreetMap | Pale green to dark blue by the year of the latest edit: before 2014, 2014-2017, 2018-2020, 2021-2022, 2023-2024, 2025, 2026. |

## Source and license

Producer: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Original source: [Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap)](https://docs.overturemaps.org/guides/base/infrastructure/).
Original files:

- [Overture infrastructure schema reference](https://docs.overturemaps.org/schema/reference/base/infrastructure)

Mirrored release: **Overture 2026-11-18.0**.

License: [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). OpenStreetMap data is © OpenStreetMap contributors and available under the ODbL; Overture republishes it in its base theme under the same licence. The ODbL's share-alike applies to derivative databases: the parts that contain or are derived from OSM data. Whether a given combination with other data is a derivative database, a collective database or a produced work is set out in the OSMF [licence FAQ](https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ) and [community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines). This summary is not legal advice.

Attribution: *© OpenStreetMap contributors (ODbL), via Overture Maps Foundation*

Cite as: *OpenStreetMap contributors, via Overture Maps Foundation base theme release 2026-11-18.0, infrastructure features with subtype airport. https://www.openstreetmap.org/copyright*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
