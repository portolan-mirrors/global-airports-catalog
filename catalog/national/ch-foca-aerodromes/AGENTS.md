# Agent guide: FOCA aerodromes (Switzerland)

Points, one per aerodrome or heliport (87 rows, 87 with geometry, all tiled). GeoParquet 1.1, WKB point in OGC:CRS84,
reprojected from the source's EPSG:2056 (LV95) because tiles and most readers need lon/lat; the original LV95 coordinates are kept in
`arp_east`, `arp_north`. Licence: opendata.swiss 'Open use. Must provide the source.'

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet`

## Keys

| Column | Use |
|---|---|
| `icao` | Unique, always filled; also for private fields and heliports. Join to OurAirports `ident` or `gps_code` (not always present there). |
| `ourairports_id` | Derived join to `ourairports/airports` (`id`); 80 rows. |

## Quirks a query will hit

- Types are free-text categories in four languages; `type_class`, `runway_surface` and `access` are this catalog's readings of `type_e`.
- No documented dictionary: `elevation` has no stated unit.
- `canton` is a two-letter code; names with a space in `location` are as published.
- The layer is not an official aeronautical publication.

## Recipes (tested against this release)

Count by type and surface:

```sql
SELECT type_class, runway_surface, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet')
GROUP BY ALL ORDER BY n DESC;
```

Aerodromes within 50 km of Zurich (DuckDB spatial; `ST_Distance_Sphere` takes latitude first):

```sql
INSTALL spatial; LOAD spatial;
SELECT icao, name, type_class,
       round(ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(47.37, 8.54)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet')
WHERE bbox.xmin BETWEEN 7.8 AND 9.3 AND bbox.ymin BETWEEN 46.9 AND 47.8
  AND ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(47.37, 8.54)) < 50000
ORDER BY km;
```

Rows with no OurAirports counterpart:

```sql
SELECT icao, name, type_e FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet') WHERE ourairports_id IS NULL ORDER BY icao;
```

## How this file was built

`tools/collections/build_ch-foca-aerodromes.py` downloads the GeoPackage with `aircommon.download`, reads it with geopandas, lower-cases the
column names, reprojects to EPSG:4326, joins OurAirports (`tools/eunat.py: match_oa`), derives the classes in SQL, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles ch-foca-aerodromes.parquet ch-foca-aerodromes.pmtiles --layer-name ch-foca-aerodromes --max-zoom 10 --name "FOCA civil and military aerodromes" --description "Swiss aerodromes and heliports from FOCA (BAZL)" --attribution "Federal Office of Civil Aviation FOCA (BAZL), Civil and military aerodromes" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --min-zoom 0 --include-property icao --include-property name --include-property type_e --include-property type_class --include-property runway_surface --include-property access --include-property canton --include-property location --include-property elevation --include-property ourairports_id --include-property ourairports_match
```
