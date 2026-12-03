# Agent guide: global airport crosswalk

103,950 rows (Point geometry, CRS84; GeoParquet 1.1 with bbox). ODbL.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet`

## Keys

- `entity_id`: `oa:<OurAirports id>` for OurAirports airports, `cand:<n>` for candidates.
  Candidate numbers are **not stable** between builds.
- `ourairports_id`, `icao_code`, `iata_code`, `faa_lid`, `wikidata_qids` (list), `osm_elements`
  (list of `node/<id>`, `way/<id>`, `relation/<id>`).
- `records`: list of struct(source, record_key, name). `source` is a collection id in this catalog;
  `record_key` is that collection's key (table in the README).

## Recipes (tested)

Every source record for one airport:

```sql
SELECT entity_id, name, unnest(records, recursive := true)
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet')
WHERE icao_code = 'LFPG';
```

OurAirports airports with the most linked sources:

```sql
SELECT ourairports_ident, name, source_count, linked_sources
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet')
WHERE ourairports_id IS NOT NULL
ORDER BY source_count DESC, name
LIMIT 10;
```

From a Wikidata QID to the OSM elements:

```sql
SELECT name, osm_elements
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet')
WHERE list_contains(wikidata_qids, 'Q9694');
```

## How this file was built

`tools/collections/build_airport-crosswalk.py`. Tiles:

```
tylertoo tiles airport-crosswalk.parquet airport-crosswalk.pmtiles --layer-name airport-crosswalk --max-zoom 10 --name "Global airport crosswalk" --description "One point per airport across all sources" --attribution "Portolan Mirrors; contains OurAirports, © OpenStreetMap contributors (ODbL) and others" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --sort-key source_count --include-property entity_id --include-property entity_kind --include-property name --include-property ourairports_ident --include-property ourairports_type --include-property icao_code --include-property iata_code --include-property source_count --include-property osm_linked --include-property wikidata_linked
```
