# Agent guide: OurAirports airports

Points, one per OurAirports airport record (86,416 rows, snapshot 2026-12-03).
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. Public domain.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet`

## Keys

| Column | Use |
|---|---|
| `id` | Stable OurAirports key. Join runways and frequencies on `airport_ref = id`. |
| `ident` | URL key; navaids join on `associated_airport = ident`. Can change when codes change. |
| `icao_code` | ICAO location indicator. Unique where present in this snapshot. Join to Wikidata P239, OSM `icao`, national registers. |
| `iata_code` | IATA code. Unique where present. 4,921 airports have an IATA code but no scheduled service, so an IATA code is not a proxy for airline traffic. |
| `gps_code` | Usually equals `icao_code`; for many small fields it is the only code (for example US FAA LIDs with a K prefix dropped). Not guaranteed unique. |
| `local_code` | US: the FAA location identifier (NASR `ARPT_ID`). |

## Quirks a query will hit

- `type = 'closed'`, never `'closed_airport'`. Exclude closed fields with `type <> 'closed'`.
- `continent = 'NA'` is North America. Readers that treat `NA` as null will lose it; this file stores it as text.
- `scheduled_service` is boolean here (the CSV has yes/no).
- `elevation_ft` is feet; `elevation_m` is derived.
- `best_surface`, `longest_runway_*`, `has_lighted_runway` summarise OurAirports' own runway rows and are
  empty for the 43,940 airports with no runway rows. `best_surface` depends on a partly inferred
  reading of free-text surface codes; see `surface_class` in the runways collection.
- Many small airports share placeholder coordinates or have only approximate positions. Do not treat
  a position as surveyed.

## Recipes (all tested against this release)

Count by type:

```sql
SELECT type, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet')
GROUP BY type ORDER BY n DESC;
```

Busiest-looking airports in a country with a paved runway of at least 8,000 ft:

```sql
SELECT ident, iata_code, name, longest_runway_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet')
WHERE iso_country = 'BR' AND best_surface = 'paved' AND longest_runway_ft >= 8000
ORDER BY longest_runway_ft DESC
LIMIT 10;
```

Airports within 50 km of a point. DuckDB spatial's `ST_Distance_Sphere` takes points in (latitude, longitude) order, so flip the stored (longitude, latitude) geometry; filter on the bbox first so only nearby row groups are read:

```sql
INSTALL spatial; LOAD spatial;
SELECT ident, name, type,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet')
WHERE bbox.xmin BETWEEN 4.0 AND 5.5 AND bbox.ymin BETWEEN 51.8 AND 52.8
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) < 50000
ORDER BY km;
```

Join runways (lines) and frequencies to their airport:

```sql
SELECT a.ident, a.name, r.le_ident || '/' || r.he_ident AS runway, r.length_ft, r.surface
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet') r ON r.airport_ref = a.id
WHERE a.ident = 'EHAM';

SELECT a.ident, f.type, f.description, f.frequency_mhz
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet') f ON f.airport_ref = a.id
WHERE a.ident = 'EHAM';
```

## How this file was built

`tools/collections/build_airports.py` reads the nightly CSVs with DuckDB (types forced as listed
in `tools/oacommon.py`), joins country and region names, aggregates runways, frequencies and navaids,
writes points with `ST_Point(longitude_deg, latitude_deg)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles airports.parquet airports.pmtiles --layer-name airports --max-zoom 10 --name "OurAirports airports" --description "Every airport, heliport, seaplane base, balloonport and closed field in OurAirports" --attribution "OurAirports (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --class-rank type:large_airport=7,medium_airport=6,small_airport=5,seaplane_base=4,heliport=3,balloonport=2,closed=1 --entry-zoom type_rank:7=0,6=3 --feature-order type_rank:asc --min-zoom 0 --include-property id --include-property ident --include-property type --include-property name --include-property iso_country --include-property municipality --include-property scheduled_service --include-property icao_code --include-property iata_code --include-property elevation_m --include-property code_class --include-property runway_count --include-property longest_runway_ft --include-property longest_runway_m --include-property best_surface --include-property has_lighted_runway --include-property frequency_count --include-property type_rank --include-property continent
```

Tiles cover z0-z10. Large airports enter at z0 and medium airports at z3; small
fields, heliports and closed sites are thinned at low zooms and complete at the highest zooms.
