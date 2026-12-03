# Agent guide: humanitarian airstrips (HDX)

Points, one per facility in a source file (3,208 rows from 9 files of 8 HDX datasets,
3,207 with geometry, 3,207 in the tiles). GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude),
`bbox` covering column, Hilbert-sorted, zstd. Licence per row: `source_license` (CC BY or CC0/Public Domain on HDX); credit `source_org`.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet`

## Keys

| Column | Use |
|---|---|
| `source_dataset` + `source_resource` + `source_row` | Identify a row. No row is merged with another; datasets overlap. |
| `ourairports_id` | Join to `ourairports/airports` on `id` (`https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet`). NULL where the strip is not in OurAirports (snapshot 2026-12-02). |
| `icao_code`, `iata_code` | WFP/UNHAS-schema datasets only; unchecked codes as published. |
| `source_identifier` | PNG only (MAF `Identifier`, 3 or 4 letters, code system unstated). |

## Quirks a query will hit

- The WFP/UNHAS field meanings are undocumented (no dictionary on HDX or elsewhere found). Do not read more into `runway_paved`, `humanitarian_use` or `facility_type` than the plain value.
- Overlapping datasets: the UNHAS global list repeats strips of the country datasets. Group by `source_dataset` or filter before counting strips.
- `source_attributes` is JSON text: `json_extract_string(source_attributes, '$.rwlengthf')`. Values keep the source's types, so numbers are JSON numbers.
- Source coordinate attributes can disagree with the geometry (`attr_coord_offset_km`); `(0, 0)` attribute pairs are blanks.
- `in_ourairports` is False for a row without geometry unless a code matched; check `geometry IS NULL`.
- `status_class` only maps exact texts; `other` covers restricted and partial statuses.
- 1 row(s) without geometry: not in the tiles.

## Recipes (all tested against this build)

Rows and share in OurAirports per country:

```sql
SELECT country_iso3, count(*) AS rows, count(*) FILTER (WHERE NOT in_ourairports) AS not_in_ourairports,
       round(100.0 * count(*) FILTER (WHERE in_ourairports) / count(*), 1) AS pct_in_ourairports
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet')
GROUP BY country_iso3 ORDER BY rows DESC;
```

Strips with an ICAO code that OurAirports does not have (should be none: an ICAO code matches by code):

<!-- empty-ok -->
```sql
SELECT name, icao_code, source_dataset
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet')
WHERE icao_code IS NOT NULL AND NOT in_ourairports;
```

Open PNG strips missing from OurAirports:

```sql
SELECT name, source_identifier, status
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet')
WHERE source_dataset = 'papua-new-guinea-airports' AND status_class = 'open' AND NOT in_ourairports
ORDER BY name LIMIT 20;
```

Original attributes of a WFP/UNHAS-schema row (feet length and remarks are only in `source_attributes`):

```sql
SELECT name, runway_length_m, json_extract_string(source_attributes, '$.rwlengthf') AS length_ft,
       json_extract_string(source_attributes, '$.remarks') AS remarks
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet')
WHERE source_dataset = 'haiti_airports_updated' ORDER BY name;
```

Humanitarian strips within 100 km of a point that OurAirports lacks (filter on the bbox first; DuckDB's `ST_Distance_Sphere` wants (latitude, longitude), so flip the geometry and the point):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, source_dataset, round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(8.0, 30.0)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet')
WHERE bbox.xmin BETWEEN 28.5 AND 31.5 AND bbox.ymin BETWEEN 6.5 AND 9.5
  AND NOT in_ourairports AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(8.0, 30.0)) < 100000
ORDER BY km LIMIT 20;
```

Compare with OurAirports (types of the matched records):

```sql
SELECT o.type, count(*) AS rows
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet') h JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') o ON o.id = h.ourairports_id
GROUP BY o.type ORDER BY rows DESC;
```

## How this file was built

`tools/collections/build_humanitarian-airstrips.py` downloads each HDX resource named in its DATASETS table (and the dataset's
`package_show`, whose licence it checks), reads the files with GeoPandas/pandas, maps the fields as the column descriptions say,
matches rows to OurAirports with DuckDB (rules in `ourairports_id`), writes points with `ST_Point`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles humanitarian-airstrips.parquet humanitarian-airstrips.pmtiles --layer-name humanitarian-airstrips --max-zoom 10 --name "Humanitarian airstrips" --description "Airstrips and airports from open HDX humanitarian datasets (MAF, WFP, UNHAS, Logistics Cluster)" --attribution "Humanitarian Data Exchange: MAF, WFP, UNHAS, Logistics Cluster and partners (CC BY / CC0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --min-zoom 0 --include-property name --include-property source_dataset --include-property source_row --include-property country_iso3 --include-property facility_type --include-property icao_code --include-property iata_code --include-property source_identifier --include-property status --include-property status_class --include-property runway_paved --include-property runway_length_m --include-property humanitarian_use --include-property ourairports_class --include-property ourairports_id
```

Tiles cover z0-z10.
