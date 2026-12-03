# Agent guide: Western Australia community aerodromes (DOT-039)

Points, one per row of the Department of Transport layer (176 rows, all with geometry, all in the tiles).
GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
CC BY 3.0 AU, attribution: Department of Transport (Western Australia), Community Aerodrome Locations (DOT-039), via Landgate SLIP. CC BY 3.0 AU. Retrieved 2026-12-02.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet`

## Keys and CRS

| Column | Use |
|---|---|
| `objectid` | Row key. |
| `aerodrome_name` | Unique in this release (0 duplicates), but it is a name, not a key. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection (141 rows), by position. |

There are no ICAO, IATA or national codes in the layer.

## Quirks a query will hit

- State scope: community aerodromes funded under the Regional Airports Development Scheme, not all aerodromes in
  Western Australia.
- `type` = 'ABORIGINAL AIRSTRIP' (41 rows) is the category other open sources lack.
- `rems` and `rass` are Y or null and have no published meaning; do not expand the acronyms.
- `latitude` and `longitude` are attribute copies of the position; the geometry is authoritative. They differ by
  more than 100 m in 1 row(s).
- The match to OurAirports is by position: 141 of 176 rows.

## Recipes (all tested against this release)

Count by type and region:

```sql
SELECT type, region, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet')
GROUP BY ALL ORDER BY n DESC;
```

Aboriginal airstrips with no OurAirports match:

```sql
SELECT aerodrome_name, alternate_name, shire, region, round(latitude, 4) AS latitude, round(longitude, 4) AS longitude
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet')
WHERE is_aboriginal_airstrip AND ourairports_id IS NULL
ORDER BY region, aerodrome_name;
```

Compare each matched row with OurAirports:

```sql
SELECT a.aerodrome_name, a.type, o.ident, o.name AS ourairports_name, o.type AS ourairports_type, a.ourairports_distance_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Aerodromes within 200 km of Broome (bbox filter first):

```sql
INSTALL spatial; LOAD spatial;
SELECT aerodrome_name, type,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-17.95, 122.23)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet')
WHERE bbox.xmin BETWEEN 119 AND 126 AND bbox.ymin BETWEEN -20.5 AND -15.5
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-17.95, 122.23)) < 200000
ORDER BY km;
```

## How this file was built

`tools/collections/build_au-wa-airstrips.py` downloads the ArcGIS query result (GeoJSON, EPSG:4326) and the layer
definition with `aircommon.download`, matches OurAirports with `tools/collections/ao_national.py` and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles au-wa-airstrips.parquet au-wa-airstrips.pmtiles --layer-name au-wa-airstrips --max-zoom 9 --name "Western Australia community aerodromes (DOT-039)" --description "Community aerodrome and airstrip locations in Western Australia, including Aboriginal community airstrips" --attribution "Department of Transport (Western Australia), Community Aerodrome Locations (DOT-039), via Landgate SLIP. CC BY 3.0 AU" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --feature-order tile_rank:asc --min-zoom 0 --include-property objectid --include-property aerodrome_name --include-property alternate_name --include-property type --include-property is_aboriginal_airstrip --include-property owner_or_operator --include-property shire --include-property region --include-property rems --include-property rass --include-property service_flags --include-property tile_rank --include-property ourairports_id --include-property ourairports_status
```

Tiles cover z0-z9.
