# Agent guide: OurAirports runways

One row per OurAirports runway, helipad or water lane (49,928 rows, snapshot 2026-12-02).
GeoParquet 1.1, WKB LineString geometry in OGC:CRS84 (longitude, latitude) for the 18,688 rows with both
end coordinates and **NULL geometry for the other 31,240**, a `bbox` covering column, Hilbert-sorted, zstd.
Public domain.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet`

## Keys

| Column | Use |
|---|---|
| `id` | Key of the runway. |
| `airport_ref` | Join to airports on `airport_ref = airports.id` (stable; 0 orphans). |
| `airport_ident` | Join to airports `ident`; can change when codes change. |

## Quirks a query will hit

- **Geometry is NULL for 62.6% of rows.** A row without a line is still a runway; count and filter
  on attributes, and use `geometry IS NOT NULL` only when you need a line. 143 rows have one end and no line.
- `lighted` and `closed` are boolean here; the CSV has 1/0. `lighting` and `status` repeat them as text for map legends.
- Lengths are feet in `length_ft` and derived metres in `length_m`. `length_ft` includes displaced thresholds and overruns, so
  `length_from_ends_m` (between the end centres) is usually a little shorter.
- `length_mismatch` is true on 62 rows; those lines have a wrong length or wrong end coordinates. Exclude them
  before measuring or routing.
- 18 lines have identical ends (zero length) and are in the file but never visible.
- `surface` is free text with 669 distinct strings. `surface_class` is derived and partly inferred:
  66.9% of `paved` rests on ASP and CON, which OurAirports does not define; check `surface_class_basis`.
- Helipads (`le_ident` like `H1`) and water lanes are in this table; filter on `surface_class <> 'water'` or `airport_type` as needed.
- `le_heading_degt` is the source `le_heading_degT`, lower-cased; degrees **true**.
- Runway end coordinates exist for 37.4% of rows, and 52.0% of the lines are in the United States.

## Recipes (all tested against this release)

Rows, lines and missing geometry:

```sql
SELECT count(*) AS rows, count(geometry) AS lines, count(*) - count(geometry) AS no_line
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet');
```

Longest open paved runways in a country:

```sql
SELECT airport_ident, airport_name, le_ident || '/' || he_ident AS runway, length_ft, length_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet')
WHERE iso_country = 'BR' AND surface_class = 'paved' AND NOT closed
ORDER BY length_ft DESC NULLS LAST
LIMIT 10;
```

High-confidence paved runways at least 3,000 m long (spelled-out surface words only):

```sql
SELECT airport_ident, airport_name, length_m, surface
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet')
WHERE surface_class = 'paved' AND surface_class_basis = 'spelled-out word' AND length_m >= 3000 AND NOT closed
ORDER BY length_m DESC;
```

Lines near a point (bbox first, so only nearby row groups are read; the haversine is spelled out because
DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT airport_ident, le_ident || '/' || he_ident AS runway, length_m,
       round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(le_latitude_deg - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(le_latitude_deg)) * pow(sin(radians(le_longitude_deg - 4.76) / 2), 2))), 1) AS km_from_point
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet')
WHERE bbox.xmin BETWEEN 4.0 AND 5.5 AND bbox.ymin BETWEEN 51.8 AND 52.8
ORDER BY km_from_point
LIMIT 10;
```

Runway counts by orientation sector (true heading):

```sql
SELECT orientation_sector, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet')
WHERE orientation_sector IS NOT NULL
GROUP BY 1 ORDER BY n DESC;
```

Find suspect lines to review:

```sql
SELECT airport_ident, le_ident || '/' || he_ident AS runway, length_ft, length_from_ends_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet')
WHERE length_mismatch
ORDER BY length_from_ends_m DESC
LIMIT 10;
```

Join to the airport (points):

```sql
SELECT a.ident, a.name, a.type, count(*) AS runways, max(r.length_ft) AS longest_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet') r ON r.airport_ref = a.id
WHERE a.ident = 'EHAM'
GROUP BY ALL;
```

## How this file was built

`tools/collections/build_runways.py` reads the nightly CSVs with DuckDB (types forced as listed in
`tools/oacommon.py`), joins the airport name, type and country, classifies `surface`, builds a LineString with
`ST_MakeLine(ST_Point(le_longitude_deg, le_latitude_deg), ST_Point(he_longitude_deg, he_latitude_deg))` where all four
coordinates exist, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles runways.parquet runways.pmtiles --layer-name runways --max-zoom 12 --name "OurAirports runways" --description "Runways, helipads and water lanes of OurAirports that have coordinates for both ends, as lines" --attribution "OurAirports (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-coalesce-lines --min-zoom 3 --include-property id --include-property airport_ident --include-property airport_name --include-property airport_type --include-property iso_country --include-property le_ident --include-property he_ident --include-property length_m --include-property width_m --include-property surface --include-property surface_class --include-property lighting --include-property status --include-property orientation_sector --include-property length_mismatch
```

Tiles cover z3-z12 and hold only rows that have a line.
