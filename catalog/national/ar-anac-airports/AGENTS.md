# Agent guide: Argentina Lista de Aeropuertos

Points, one per row of the Secretaría de Transporte's `aeropuertos_detalle.csv`
(693 rows, all with geometry, all in the tiles). File last modified 2022-06-15.
GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, attribution: Secretaría de Transporte, Ministerio de Transporte de la Nación Argentina. Lista de Aeropuertos. CC BY 4.0.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet`

## Keys and CRS

| Column | Use |
|---|---|
| `local` | Row key, unique, three characters. Equals OurAirports `local_code` for most rows. |
| `oaci` | ICAO code, 124 rows. |
| `iata` | IATA code, 90 rows. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection (682 rows). |

Coordinates are WGS 84 by assumption (the source states no datum).

## Quirks a query will hit

- **The source columns `latitud` and `longitud` are swapped.** This file stores the corrected `latitude` and
  `longitude` and does not carry the originals. If you join back to the source CSV, swap them yourself. Median offset to
  OurAirports on code-matched rows: 3,646 km as published, 0.045 km after swapping.
- The data is 4.5 years old (last modified 2022-06-15).
- The coded columns (`condicion`, `control`, `region`, `fir`, `uso`, `trafico`, `sna`, `concesionado`, `inhab`) have no
  published definition. Do not decode them in your answer without saying so.
- `elev` is in `uom_elev` units (two rows are in feet); use `elevation_m`.
- Antarctic stations are in the file (latitude down to -64.2).
- `ourairports_match` is a code pair or a distance rule; `ourairports_distance_km` above 5 km on a code match
  means one side has a coordinate error (5 such pairs).

## Recipes (all tested against this release)

Count by `condicion` and `tipo`:

```sql
SELECT condicion, tipo, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet')
GROUP BY ALL ORDER BY n DESC;
```

Rows that are not in OurAirports (candidates to add there):

```sql
SELECT local, oaci, iata, denominacion, provincia, latitude, longitude
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet')
WHERE ourairports_id IS NULL
ORDER BY provincia, local;
```

Compare each row with its OurAirports record:

```sql
SELECT a.local, a.denominacion, o.name AS ourairports_name, o.type AS ourairports_type,
       a.elevation_m, o.elevation_m AS ourairports_elevation_m, a.ourairports_distance_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Aerodromes within 100 km of Buenos Aires (filter on the bbox first so only nearby row groups are read):

```sql
INSTALL spatial; LOAD spatial;
SELECT local, denominacion, tipo,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-34.6, -58.38)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet')
WHERE bbox.xmin BETWEEN -60 AND -57 AND bbox.ymin BETWEEN -36 AND -33
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-34.6, -58.38)) < 100000
ORDER BY km;
```

## How this file was built

`tools/collections/build_ar-anac-airports.py` downloads the CSV with `aircommon.download`, reads it as text,
detects the swap, builds points, matches OurAirports with `tools/collections/ao_national.py` and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles ar-anac-airports.parquet ar-anac-airports.pmtiles --layer-name ar-anac-airports --max-zoom 9 --name "Argentina aerodromes and heliports (Lista de Aeropuertos)" --description "693 aerodromes and heliports from the Secretaría de Transporte's Lista de Aeropuertos" --attribution "Secretaría de Transporte, Argentina (CC BY 4.0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --feature-order tile_rank:asc --min-zoom 0 --entry-zoom tile_rank:3=0,2=2 --include-property local --include-property oaci --include-property iata --include-property tipo --include-property denominacion --include-property condicion --include-property control --include-property region --include-property fir --include-property uso --include-property trafico --include-property sna --include-property concesionado --include-property provincia --include-property ref --include-property elevation_m --include-property tile_rank --include-property ourairports_id --include-property ourairports_status
```

Tiles cover z0-z9.
