# Agent guide: passenger traffic

A long table: 44,109 rows, one per (source, airport, metric, year); 42,941 rows have a geometry (the matched OurAirports point).
Sources: Eurostat avia_paoa, FAA CY enplanements, Statistics Canada 23-10-0253-01, BITRE Australia. GeoParquet 1.1, WKB point geometry in OGC:CRS84
(longitude, latitude), `bbox` covering column (null where the geometry is null), Hilbert-sorted, zstd. The tiles hold only rows with `is_latest_year` and a geometry (4,755 rows).

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet`

## The rule that matters

**`value` is not one measure.** Always filter or group on `metric` (or `count_basis`). `enplanements` and `passengers_enplaned` are boardings (about half of a two-way count); `passengers_carried`, `passengers_enplaned_deplaned` and `passenger_movements_rpt` are arrivals plus departures (with differences listed in the README). No column adds or converts between them.

## Keys

| Column | Use |
|---|---|
| `source`, `source_airport_key`, `metric`, `year` | Natural key of a row. |
| `ourairports_id` | Derived link to OurAirports `id`; null on unmatched rows. Join to [airports](../../ourairports/airports/README.md). |
| `icao`, `faa` | Code as the source gives it (Eurostat, FAA); `iata` is always null. |
| `source_license`, `source_attribution` | Keep the attribution of every source whose rows you reuse. |

## Quirks a query will hit

- Series have different latest years: filter on `is_latest_year` for each series' last year, or on `year` for a fixed one.
- BITRE `year` is the year ended 30 June; the rest are calendar years (`period`).
- Geometry is the OurAirports point, so unmatched rows (`ourairports_id IS NULL`) have a null geometry and null `bbox`.
- `ourairports_match_confidence = 'unchecked'` marks code matches (no coordinates in the source to test).
- Two source keys can describe one airport (Eurostat lists EuroAirport Basel-Mulhouse under both `CH_LFSB` and `FR_LFSB` with the same name; Eurostat's documentation read here does not say whether the two are disjoint, so do not add them); where years overlap only the larger key is linked.
- There is no current UK data: Eurostat's UK series end in 2019 (see the README).
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Largest latest-year two-way figures, with the airport from OurAirports:

```sql
SELECT coalesce(ourairports_name, source_airport_name) AS airport, source_short, year, metric, value
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet')
WHERE is_latest_year AND count_basis = 'arrivals plus departures'
ORDER BY value DESC LIMIT 10;
```

One airport's series across sources (Frankfurt appears once, under Eurostat):

```sql
SELECT source, metric, year, value
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet')
WHERE ourairports_ident = 'EDDF'
ORDER BY metric, year;
```

Recovery against 2019 for two-way series, with the airport's OurAirports row:

```sql
SELECT t.label, t.source_short, t.year, t.value, t.value_2019, t.change_vs_2019_pct, a.iso_country
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet') t
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.id = t.ourairports_id
WHERE t.is_latest_year AND t.count_basis = 'arrivals plus departures' AND t.value_2019 >= 5000000
ORDER BY t.change_vs_2019_pct
LIMIT 10;
```

Match rate by source (airports and rows):

```sql
SELECT source, count(DISTINCT source_airport_key) AS airports,
       count(DISTINCT source_airport_key) FILTER (WHERE ourairports_id IS NOT NULL) AS matched
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet')
GROUP BY ALL ORDER BY source;
```

Boardings and two-way figures side by side for one Canadian airport (Statistics Canada publishes both):

```sql
SELECT year,
       max(value) FILTER (WHERE metric = 'passengers_enplaned') AS enplaned,
       max(value) FILTER (WHERE metric = 'passengers_enplaned_deplaned') AS enplaned_and_deplaned
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet')
WHERE ourairports_ident = 'CYYZ' AND year >= 2018
GROUP BY year ORDER BY year;
```

## How this file was built

`tools/collections/build_passenger-traffic.py` downloads each input into `sources/reference-traffic/`: Eurostat's avia_paoa bulk TSV and REP_AIRP code list (SDMX dissemination API), the FAA workbooks (links read from the FAA pages, years 2011 to 2025), Statistics Canada's full-table CSV zip, and BITRE's `yej_pax_web.csv` plus its annual notes (CKAN package `airport-traffic-data` on data.gov.au).
Eurostat rows kept: annual (`freq A`), unit `PAS` (passengers), `PAS_CRD` (passengers carried), schedule `TOTAL`, traffic coverage `TOTAL`. Statistics Canada rows kept: the two metrics named above for airports (a GEO with a province). BITRE rows kept: `Pax_Total`, excluding the national total row.
Matching is described in the README. The result is written with DuckDB, then `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles (latest-year rows with a geometry):

```
tylertoo tiles passenger-traffic.parquet (rows with is_latest_year and a geometry) passenger-traffic.pmtiles --layer-name passenger-traffic --max-zoom 9 --name "Passenger traffic, latest year" --description "Latest-year passenger figure per source series, drawn at the matched OurAirports point" --attribution "Eurostat (CC BY 4.0); FAA; Statistics Canada (Open Government Licence - Canada); BITRE (CC BY 3.0 AU)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --min-zoom 0 --feature-order tile_rank:asc --entry-zoom tile_rank:3=0,2=4 --include-property row_id --include-property source --include-property source_short --include-property metric --include-property count_basis --include-property basis_class --include-property year --include-property value --include-property label --include-property source_airport_key --include-property source_airport_name --include-property ourairports_id --include-property ourairports_ident --include-property ourairports_name --include-property ourairports_match_confidence --include-property value_2019 --include-property change_vs_2019_pct --include-property tile_rank
```

Tiles cover z0-z9; the largest z0 tile is 222,223 bytes.
