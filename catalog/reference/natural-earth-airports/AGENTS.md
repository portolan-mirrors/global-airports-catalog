# Agent guide: Natural Earth airports

Points, one per Natural Earth airport (893 rows, 893 with geometry, all of which reach the tiles).
Natural Earth 5.0.0, 1:10m cultural vectors. GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude; the
shapefile is EPSG:4326 lon/lat so no reprojection), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet`

## Keys

| Column | Use |
|---|---|
| `ne_id` | Natural Earth's stable id for features with a Wikidata concordance or translations; unique here. |
| `wikidataid` | Wikidata QID (892 rows). Join to the [wikidata-airports](../wikidata-airports/README.md) collection on `qid`. |
| `ourairports_id` | Derived link to OurAirports `id` (886 rows). See the rules in the README. |
| `gps_code`, `iata_code` | Codes as Natural Earth has them; `gps_code` is ICAO-style. |

## Quirks a query will hit

- `scalerank`, `natlscale`, `type`, `wdid_score` and `comments` are undocumented by the producer; do not build logic on a stated meaning.
- `type` is free text with 9 values ("mid and military", "military major"). `type_is_military` is a derived word test.
- 26 `name_xx` columns; `name_en` is null on 1 rows.
- `ourairports_match_confidence` is null for unmatched rows. Filter on `ourairports_match_confidence = 'high'` for a conservative join.
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Count by rank and OurAirports type:

```sql
SELECT scalerank, ourairports_type, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet')
GROUP BY ALL ORDER BY scalerank, n DESC;
```

The major airports, joined to the OurAirports row:

```sql
SELECT n.scalerank, n.name_en, n.iata_code, a.ident, a.type, a.iso_country, a.scheduled_service
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet') n
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.id = n.ourairports_id
WHERE n.scalerank <= 3
ORDER BY n.scalerank, n.name_en
LIMIT 20;
```

Natural Earth points more than 5 km from their OurAirports match (a QA list; each is a position that disagrees between the two sources):

```sql
SELECT name, iata_code, location, ourairports_ident, ourairports_match_km, ourairports_match_confidence
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet')
WHERE ourairports_match_km > 5
ORDER BY ourairports_match_km DESC
LIMIT 15;
```

Nearest Natural Earth airports to a point (DuckDB spatial's `ST_Distance_Sphere` takes (latitude, longitude), so flip the stored geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, iata_code,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet')
ORDER BY km LIMIT 5;
```

## How this file was built

`tools/collections/build_natural-earth-airports.py` downloads `https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_airports.zip`, reads the shapefile with DuckDB spatial, matches to OurAirports
with `tools/refmatch.py`, writes points with `ST_Point(lon, lat)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles natural-earth-airports.parquet natural-earth-airports.pmtiles --layer-name natural-earth-airports --max-zoom 8 --name "Natural Earth airports" --description "Natural Earth 1:10m airports: 893 curated points for small-scale maps" --attribution "Made with Natural Earth (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --min-zoom 0 --feature-order scalerank:desc --include-property ne_id --include-property scalerank --include-property draw_priority --include-property type --include-property name --include-property name_en --include-property abbrev --include-property location --include-property gps_code --include-property iata_code --include-property natlscale --include-property wikidataid --include-property ourairports_id --include-property ourairports_ident --include-property match_class --include-property military_class
```

Tiles cover z0-z8; the largest z0 tile is 58,574 bytes.
