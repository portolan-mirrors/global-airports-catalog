# Agent guide: Wikidata airports

One row per Wikidata item with an ICAO, FAA or (aerodrome) IATA airport code: 38,735 rows, 38,421 with geometry, queried 2026-12-02.
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), `bbox` covering column (null where geometry is null), Hilbert-sorted, zstd. CC0.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet`

## Keys

| Column | Use |
|---|---|
| `qid` | Wikidata item id; unique. Join to [natural-earth-airports](../natural-earth-airports/README.md) on `wikidataid`. |
| `ourairports_id` | Derived link to OurAirports `id` (35,317 rows; see the README for rules and rates). Filter `ourairports_match_confidence = 'high'` for a conservative join. |
| `icao`, `iata`, `faa` | First value of P239, P238, P240; extras in `other_codes`. |

## Quirks a query will hit

- 314 rows have a null `geometry`; `bbox` is null on them too. Use `WHERE geometry IS NOT NULL` before spatial functions.
- `patronage` is not one measure: sources and counting bases differ per item (see the README). Always read it with `patronage_year`.
- `class_group` is a derived precedence, `class_qids` holds all P31 values. Filter `is_aerodrome_class` to drop 68 rows with no aerodrome class.
- Most rows have no `operational_status`.
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Busiest items by latest figure, with the year and the OurAirports row:

```sql
SELECT w.label_en, w.iata, w.patronage, w.patronage_year, a.ident, a.type
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet') w
LEFT JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.id = w.ourairports_id
WHERE w.patronage IS NOT NULL
ORDER BY w.patronage DESC
LIMIT 10;
```

Items by class and whether they matched OurAirports:

```sql
SELECT class_group, count(*) AS items, count(ourairports_id) AS matched
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet')
GROUP BY ALL ORDER BY items DESC;
```

Items that are on Wikidata with an IATA code but not in OurAirports under that code (candidates for a gap report):

```sql
SELECT qid, label_en, iata, icao, country_iso2
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet')
WHERE iata IS NOT NULL AND ourairports_id IS NULL AND geometry IS NOT NULL AND class_group = 'airport'
ORDER BY country_iso2, iata
LIMIT 20;
```

Airports with a figure from 2019 or later, nearest to a point (DuckDB spatial's `ST_Distance_Sphere` takes (latitude, longitude), so flip the stored geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT label_en, iata, patronage, patronage_year,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet')
WHERE patronage_year >= 2019 AND geometry IS NOT NULL
ORDER BY km LIMIT 5;
```

Items with no coordinates:

```sql
SELECT qid, label_en, icao, iata, country_iso2
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet')
WHERE geometry IS NULL
LIMIT 10;
```

## How this file was built

`tools/collections/build_wikidata-airports.py` runs the SPARQL queries below against `https://query.wikidata.org/sparql` through `tools/wdqs.py`
(User-Agent `portolan-mirrors-global-airports (+https://github.com/portolan-mirrors/global-airports-catalog)`; the service allows about one request a minute for this client, so the queries are paced and a first
run takes about 15 minutes). Raw CSV results are kept in `sources/reference-wikidata/queries/` with a `manifest.json` that records each query's
text, run time, row count and checksum; the manifest date, 2026-12-02, is this collection's release. The queries are flat (one fact each) because
a single grouped query timed out. The builder merges them with DuckDB, matches to OurAirports with `tools/refmatch.py`, and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles wikidata-airports.parquet wikidata-airports.pmtiles --layer-name wikidata-airports --max-zoom 10 --name "Wikidata airports" --description "Wikidata items with an ICAO, IATA or FAA airport code, with latest annual patronage" --attribution "Wikidata (CC0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --min-zoom 0 --feature-order tile_rank:asc --entry-zoom tile_rank:6=0,5=2,4=4,3=5 --include-property qid --include-property label_en --include-property icao --include-property iata --include-property faa --include-property country_iso2 --include-property class_group --include-property code_class --include-property status_class --include-property patronage --include-property patronage_year --include-property tile_rank --include-property match_class --include-property ourairports_id --include-property ourairports_ident
```

Tiles cover z0-z10; the largest z0 tile is 484,940 bytes. Rows without geometry are not tiled.

Queries (`CODED` below stands for `{ ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] }`; it is already expanded in the text). `class_labels` is a `VALUES` query over the 229 class QIDs found by `class` and is not reproduced.

### `codes` (50,521 rows, run 2026-12-02T23:44:04Z)

```sparql
SELECT ?item ?p ?v WHERE { VALUES ?p { wdt:P239 wdt:P238 wdt:P240 } ?item ?p ?v }
```

### `coord` (58,190 rows, run 2026-12-02T23:47:11Z)

```sparql
SELECT ?item ?coord ?rank WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item p:P625 ?st . ?st ps:P625 ?coord ; wikibase:rank ?rank }
```

### `country` (50,603 rows, run 2026-12-02T23:48:13Z)

```sparql
SELECT ?item ?c ?iso ?cl WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item wdt:P17 ?c .
  OPTIONAL { ?c wdt:P297 ?iso } OPTIONAL { ?c rdfs:label ?cl FILTER(LANG(?cl) = 'en') } }
```

### `class` (69,687 rows, run 2026-12-02T23:49:15Z)

```sparql
SELECT ?item ?type WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item wdt:P31 ?type }
```

### `label` (49,433 rows, run 2026-12-03T21:53:25Z)

```sparql
SELECT ?item ?l WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item rdfs:label ?l FILTER(LANG(?l) = 'en') }
```

### `enwiki` (24,068 rows, run 2026-12-02T23:52:21Z)

```sparql
SELECT ?item ?a WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }
```

### `operator` (7,040 rows, run 2026-12-02T23:53:23Z)

```sparql
SELECT ?item ?op ?opl WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item wdt:P137 ?op .
  OPTIONAL { ?op rdfs:label ?opl FILTER(LANG(?opl) = 'en') } }
```

### `status` (8,158 rows, run 2026-12-02T23:54:25Z)

```sparql
SELECT ?item ?s ?sl WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item wdt:P5817 ?s .
  OPTIONAL { ?s rdfs:label ?sl FILTER(LANG(?sl) = 'en') } }
```

### `dates` (8,934 rows, run 2026-12-02T23:55:27Z)

```sparql
SELECT ?item ?p ?d WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } VALUES ?p { wdt:P1619 wdt:P571 wdt:P576 } ?item ?p ?d }
```

### `patronage` (326,680 rows, run 2026-12-03T21:56:14Z)

```sparql
SELECT ?item ?n ?t ?prec ?rank ?part ?pl WHERE { { ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] } ?item p:P3872 ?s .
  ?s ps:P3872 ?n ; wikibase:rank ?rank . OPTIONAL { ?s pq:P585 ?t }
  OPTIONAL { ?s pqv:P585 ?tv . ?tv wikibase:timePrecision ?prec } OPTIONAL { ?s pq:P518 ?part }
  OPTIONAL { ?s pq:P2348 ?per . ?per rdfs:label ?pl FILTER(LANG(?pl) = 'en') } }
```

### `property_labels` (16 rows, run 2026-12-03T00:02:14Z)

```sparql
SELECT ?p ?l ?d WHERE { VALUES ?p { wd:P239 wd:P238 wd:P240 wd:P625 wd:P3872 wd:P585 wd:P17 wd:P297 wd:P137
  wd:P31 wd:P5817 wd:P1619 wd:P571 wd:P576 wd:P518 wd:P2348 } ?p rdfs:label ?l FILTER(LANG(?l) = 'en')
  OPTIONAL { ?p schema:description ?d FILTER(LANG(?d) = 'en') } }
```

### `aerodrome_classes` (108 rows, run 2026-12-03T00:03:16Z)

```sparql
SELECT DISTINCT ?c WHERE { ?c wdt:P279* wd:Q62447 }
```
