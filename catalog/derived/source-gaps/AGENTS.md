# Agent guide: source gaps

52,143 rows (Point geometry, CRS84). ODbL. Built from the crosswalk.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet`

## Columns that matter

- `gap`: 'not in OurAirports' or 'not in OpenStreetMap'.
- `found_in` (list of source collections) and `found_in_count`.
- `records`: the source records behind the row (struct list, as in the crosswalk).

## Recipes (tested)

Corroborated gaps in OurAirports (two or more sources):

```sql
SELECT name, kind, found_in, ST_AsText(geometry) AS wkt
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet')
WHERE gap = 'not in OurAirports' AND found_in_count >= 2
ORDER BY found_in_count DESC, name
LIMIT 20;
```

Scheduled-service-size airports missing from OpenStreetMap:

```sql
SELECT ourairports_ident, name, iso_country, ourairports_type
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet')
WHERE gap = 'not in OpenStreetMap' AND ourairports_type IN ('large_airport', 'medium_airport')
ORDER BY iso_country, name;
```

## How this file was built

`tools/collections/build_airport-crosswalk.py`. Tiles:

```
tylertoo tiles source-gaps.parquet source-gaps.pmtiles --layer-name source-gaps --max-zoom 10 --name "Airport source gaps" --description "Airports missing from OurAirports or OpenStreetMap" --attribution "Portolan Mirrors; contains OurAirports, © OpenStreetMap contributors (ODbL) and others" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --sort-key found_in_count --include-property gap --include-property entity_id --include-property name --include-property kind --include-property ourairports_ident --include-property ourairports_type --include-property icao_code --include-property iata_code --include-property found_in_count --include-property first_source --include-property has_code
```
