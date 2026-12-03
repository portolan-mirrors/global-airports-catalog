# Agent guide: BC Airports

Points, one per row of the province's `GSR_AIRPORTS_SVW` layer (451 rows, all with geometry, all in the
tiles). GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
Open Government Licence - British Columbia. Required attribution: *Contains information licensed under the Open Government Licence – British Columbia.*

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet`

## Keys and CRS

| Column | Use |
|---|---|
| `sequence_id` | Row key, unique. |
| `icao_code`, `iata_code`, `tc_lid_code` | Codes; `tc_lid_code` equals OurAirports `local_code`. 157 rows have none. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection (371 rows). |

The source layer is EPSG:3005; this file is longitude/latitude (WFS asked for EPSG:4326).

## Quirks a query will hit

- **203 rows (45.0%) cite the Canadian Flight Supplement** (`cfs_sourced`). Filter on `NOT cfs_sourced` if you need
  rows whose provenance is not that publication. See the README for why this matters.
- `description`, `aerodrome_status` and `data_source` are decoded in `*_desc` columns from the producer's spreadsheet.
  `aerodrome_status` is null for 248 rows by design (neither certified nor registered).
- `elevation` and `max_runway_length` have no stated unit; they were checked against OurAirports and read as metres.
  `max_runway_length` is 0, not null, where there is no runway.
- `date_updated` is the same in every row.
- `airport_name` repeats (for example 'Landing Strip'); use `sequence_id`.
- The Y/N `*_ind` fields are undefined by the producer.

## Recipes (all tested against this release)

Count by kind and status:

```sql
SELECT description, aerodrome_status_class, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet')
GROUP BY ALL ORDER BY n DESC;
```

How much of the layer rests on the Canadian Flight Supplement, by kind:

```sql
SELECT description, count(*) AS rows, count(*) FILTER (WHERE cfs_sourced) AS cfs_rows,
       round(100.0 * count(*) FILTER (WHERE cfs_sourced) / count(*), 1) AS pct_cfs
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet')
GROUP BY ALL ORDER BY rows DESC;
```

Sites not in OurAirports:

```sql
SELECT sequence_id, airport_name, description, locality, latitude, longitude
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet')
WHERE ourairports_id IS NULL
ORDER BY description, airport_name
LIMIT 20;
```

Compare each row with OurAirports:

```sql
SELECT a.airport_name, o.name AS ourairports_name, o.type AS ourairports_type,
       a.elevation, o.elevation_m AS ourairports_elevation_m, a.ourairports_distance_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Water aerodromes within 50 km of Vancouver (bbox filter first):

```sql
INSTALL spatial; LOAD spatial;
SELECT airport_name, description,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(49.28, -123.12)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet')
WHERE bbox.xmin BETWEEN -124 AND -122 AND bbox.ymin BETWEEN 48.5 AND 50
  AND description = 'water aerodrome'
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(49.28, -123.12)) < 50000
ORDER BY km;
```

## How this file was built

`tools/collections/build_ca-bc-airports.py` downloads the WFS GeoJSON, the attribute-values spreadsheet and the
catalogue record with `aircommon.download`, decodes the coded columns from the spreadsheet, matches OurAirports with
`tools/collections/ao_national.py` and runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`.
Tiles:

```
tylertoo tiles ca-bc-airports.parquet ca-bc-airports.pmtiles --layer-name ca-bc-airports --max-zoom 10 --name "BC Airports" --description "Airports, aerodromes, water aerodromes, heliports and airstrips in British Columbia" --attribution "Contains information licensed under the Open Government Licence – British Columbia." --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --feature-order tile_rank:asc --min-zoom 0 --entry-zoom tile_rank:3=0,2=3 --include-property sequence_id --include-property airport_name --include-property description --include-property aerodrome_status --include-property aerodrome_status_class --include-property data_source --include-property data_source_group --include-property elevation --include-property max_runway_length --include-property number_of_runways --include-property runway_surface --include-property runway_surface_class --include-property access_class --include-property iata_code --include-property icao_code --include-property tc_lid_code --include-property locality --include-property tile_rank --include-property ourairports_id --include-property ourairports_status
```

Tiles cover z0-z10.
