# Agent guide: LINZ airports and helipads (New Zealand)

Mixed geometry: 87 airport polygons and 49 helipad points (136 rows, all with
geometry, all tiled). GeoParquet 1.1, WKB in OGC:CRS84 (WFS delivered EPSG:4326), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0: attribute LINZ.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet`

## Keys

| Column | Use |
|---|---|
| `record_key` | `<layer id>:<t50_fid>`; unique. Use it to join the catalog's crosswalk. |
| `t50_fid` | LINZ's own identifier. Null on 4 rows, so do not key on it. |
| `ourairports_id` | Positional join to `ourairports/airports` (`id`); 113 rows. No code join exists. |

## Quirks a query will hit

- **Two geometry types in one column.** Filter `feature_type = 'airport'` before you treat the geometry as a polygon:
  `area_ha`, `length_m` and `width_m` are null on the 49 helipad points.
- Helipad rows carry no attributes at all: the `helipad_pnt` object class has none, so `name` is null on
  50 rows.
- An airport outline is the perimeter, not the runway. Runway geometry is in `national/nz-linz-runways`.
- `runway_count` is 0 on 0 outlines, which does not mean the airport has no runway: LINZ may hold it
  outside the outline.
- `territory` separates five LINZ layer families. Niue and the Cook Islands are self-governing states in free
  association with New Zealand, and the Ross Dependency is in Antarctica; none of them is New Zealand.

## Recipes (tested against this release)

The airports, largest outline first, with their match:

```sql
SELECT name, territory, area_ha, runway_count, ourairports_ident, ourairports_name
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet')
WHERE feature_type = 'airport'
ORDER BY area_ha DESC LIMIT 10;
```

Helipads and the OurAirports heliport they sit on:

```sql
SELECT record_key, territory, point_lon, point_lat, ourairports_ident, ourairports_name, ourairports_distance_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet')
WHERE feature_type = 'helipad' AND ourairports_id IS NOT NULL
ORDER BY ourairports_distance_m LIMIT 10;
```

Rows per territory and feature type:

```sql
SELECT territory, feature_type, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet')
GROUP BY 1, 2 ORDER BY 1, 2;
```

## How this file was built

`tools/collections/build_nz-linz-aerodromes.py` pages the 6 LINZ layers over WFS 2.0 with
`tools/collections/nz_linz.py` (key from `LINZ_API_KEY`, never written down), counts the `runway_poly` features inside
each outline, matches OurAirports by position (`tools/eunat.py: match_oa`), then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles nz-linz-aerodromes.parquet nz-linz-aerodromes.pmtiles --layer-name nz-linz-aerodromes --max-zoom auto:14 --name "LINZ airports and helipads (New Zealand)" --description "Airport outlines and helipad points from LINZ NZ Topo, for New Zealand, the Chatham Islands, Niue, the Cook Islands and the Ross Dependency" --attribution "Land Information New Zealand (LINZ), NZ Topo data. CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --collapse --polygon-visibility 0 --min-zoom 0 --include-property record_key --include-property t50_fid --include-property feature_type --include-property name --include-property territory --include-property map_scale --include-property area_ha --include-property runway_count --include-property ourairports_id --include-property ourairports_ident --include-property ourairports_type --include-property ourairports_match --include-property ourairports_match_class
```
