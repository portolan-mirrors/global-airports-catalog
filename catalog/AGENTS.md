# AGENTS.md — Global airports and airstrips

Guidance for AI agents and automated clients. Each collection's own `AGENTS.md`
has the column-level detail, join keys and tested queries; read it before querying
that collection.

Root: `https://data.source.coop/portolan-mirrors/global-airports-catalog/catalog.json`

## Shape

One subcatalog per source group (`ourairports`, `openstreetmap`, `national`, `reference`, `derived`), and every
collection under its group. A collection id is its path from the root, for example
`ourairports/airports`.

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `ourairports/airports` | Airports (OurAirports) | other | 86,416 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet` |
| `ourairports/runways` | Runways (OurAirports) | other | 49,928 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet` |
| `ourairports/navaids` | Navaids (OurAirports) | other | 11,008 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet` |
| `ourairports/frequencies` | Frequencies (OurAirports) | other | 30,403 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet` |
| `openstreetmap/osm-aerodromes` | Aerodromes (OpenStreetMap) | ODbL-1.0 | 52,487 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet` |
| `openstreetmap/osm-airfield-features` | Runways, taxiways and aprons (OpenStreetMap) | ODbL-1.0 | 527,293 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet` |
| `national/ar-anac-airports` | Argentina aerodromes and heliports (Lista de Aeropuertos) | CC-BY-4.0 | 693 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet` |
| `national/ca-bc-airports` | British Columbia airports (BC Airports) | other | 451 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet` |
| `national/au-wa-airstrips` | Western Australia community aerodromes and airstrips (DOT-039) | CC-BY-3.0-AU | 176 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet` |
| `national/fr-ign-aerodromes` | Aerodromes of France (IGN BD TOPO) | etalab-2.0 | 1,367 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet` |
| `national/fr-ign-runways` | Runway polygons of France (IGN BD TOPO) | etalab-2.0 | 2,031 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet` |
| `national/ch-foca-aerodromes` | Aerodromes of Switzerland (FOCA) | other | 87 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet` |
| `national/nl-pdok-aerodromes` | Aerodrome areas of the Netherlands (PDOK / Kadaster) | other | 26 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet` |
| `national/humanitarian-airstrips` | Humanitarian airstrips (HDX: MAF, WFP, UNHAS, Logistics Cluster) | other | 3,208 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet` |
| `national/nz-linz-aerodromes` | Airports and helipads of New Zealand (LINZ NZ Topo) | CC-BY-4.0 | 136 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet` |
| `national/nz-linz-runways` | Runways and airstrips of New Zealand (LINZ NZ Topo) | CC-BY-4.0 | 3,057 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet` |
| `national/us-faa-airports` | Airports and landing facilities (FAA NASR) | other | 19,451 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet` |
| `national/us-faa-runways` | Runways (FAA NASR) | other | 23,215 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet` |
| `reference/natural-earth-airports` | Natural Earth airports (1:10m) | other | 893 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet` |
| `reference/wikidata-airports` | Wikidata airports | CC0-1.0 | 38,735 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet` |
| `reference/passenger-traffic` | Airport passenger traffic (Eurostat, FAA, Statistics Canada, BITRE) | other | 44,109 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet` |
| `derived/airport-access` | Distance to the nearest airport (H3 grid) | other | 590,432 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet` |
| `derived/airport-crosswalk` | Every airport, every source: one row each | ODbL-1.0 | 103,950 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet` |
| `derived/source-gaps` | Source gaps: airports missing from OurAirports or OpenStreetMap | ODbL-1.0 | 52,143 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet` |

## How to read it

GeoParquet 1.1, CRS84 (longitude, latitude), WKB `geometry` plus a `bbox` covering
struct, Hilbert-sorted, zstd. DuckDB reads it in place over HTTP range requests:

```sql
SELECT ident, name, type
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet')
WHERE bbox.xmin > 4 AND bbox.xmax < 6 AND bbox.ymin > 51.5 AND bbox.ymax < 53
LIMIT 10;
```

The PMTiles files are for maps and carry a subset of columns; query the GeoParquet.

## Rules that hold across the catalog

- **Licenses differ by collection.** Check `license` before you combine. Joining an
  ODbL collection (group `openstreetmap`, or any derived collection that says it uses
  OSM) with another table can make the result a derivative database subject to the ODbL's share-alike
  terms; see the [OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines). Not legal advice.
- **The same airport appears in several sources.** Do not union collections and count:
  use `derived/airport-crosswalk` (when present) to deduplicate, or pick one source.
- **Codes:** ICAO four-letter indicators and IATA three-letter codes are the common
  keys. OurAirports `gps_code` and `ident` are not ICAO codes for small fields. US
  airports use the FAA location identifier (OurAirports `local_code`, FAA `ARPT_ID`).
- **Types are source-specific.** An OurAirports `small_airport`, an OSM
  `aerodrome:type` and an FAA site type are different classifications; never compare
  the strings across sources.
- Columns marked *Derived.* in `table:columns` are computed by this catalog; all others
  are as published by the producer.
