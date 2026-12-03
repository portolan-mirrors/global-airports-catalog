# Agent guide: PDOK aerodrome areas (Netherlands)

Polygons, one per `aerodromearea` object (26 rows, 26 with geometry, all tiled). GeoParquet 1.1, WKB polygon in OGC:CRS84
(the service delivered EPSG:4326), a `bbox` covering column, Hilbert-sorted, zstd. Public Domain Mark 1.0.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet`

## Keys

| Column | Use |
|---|---|
| `local_id` | Source identifier within `namespace`; unique here. |
| `ourairports_id` | Derived position join to `ourairports/airports` (`id`); 26 rows. No code join exists: the source has none. |

## Quirks a query will hit

- Names can combine two places with '|' (for example `Kempen|Budel`).
- Only 26 features: a selection of larger airfields, not all Dutch aerodromes.
- Polygon semantics (whole airfield or terminal area) are not documented by PDOK.

## Recipes (tested against this release)

Largest areas with their OurAirports match:

```sql
SELECT geographical_name, area_ha, ourairports_ident, ourairports_name
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet')
ORDER BY area_ha DESC LIMIT 10;
```

Polygons with no OurAirports match (none in this release, so the query returns no rows):

<!-- empty-ok -->
```sql
SELECT geographical_name, area_ha FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet') WHERE ourairports_id IS NULL;
```

## How this file was built

`tools/collections/build_nl-pdok-aerodromes.py` downloads `https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/collections/aerodromearea/items?f=json&limit=1000` with `aircommon.download` (the service returns all features in one page and the
builder stops if a `next` link appears), computes area and a representative point, joins OurAirports by position (`tools/eunat.py: match_oa`),
then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles nl-pdok-aerodromes.parquet nl-pdok-aerodromes.pmtiles --layer-name nl-pdok-aerodromes --max-zoom auto:14 --name "PDOK aerodrome areas" --description "Dutch aerodrome area polygons from PDOK INSPIRE Vervoersnetwerken (Kadaster TOP10NL)" --attribution "Kadaster, BRT TOP10NL via PDOK (Public Domain Mark 1.0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --collapse --polygon-visibility 0 --min-zoom 0 --include-property local_id --include-property geographical_name --include-property edition_year --include-property area_ha --include-property ourairports_id --include-property ourairports_ident --include-property ourairports_match --include-property ourairports_type
```
