# Agent guide: LINZ runway polygons (New Zealand)

3,057 polygons of landing surfaces (3,057 with geometry, all tiled), 2,929 of
them remote airstrips. GeoParquet 1.1, WKB polygon in OGC:CRS84 (WFS delivered EPSG:4326), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0: attribute LINZ.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet`

## Keys

| Column | Use |
|---|---|
| `record_key` | `<layer id>:<t50_fid>`; unique. Use it to join the catalog's crosswalk. |
| `t50_fid` | LINZ's own identifier. Null on 5 rows, so do not key on it. |
| `aerodrome_record_key` | Join to `national/nz-linz-aerodromes` (`record_key`); 120 rows. |
| `ourairports_id` | Positional join to `ourairports/airports` (`id`); 259 rows, 219 distinct airports. **Not unique**: an airport has several runways. |

## Quirks a query will hit

- `length_m` is the longer side of the minimum rotated rectangle. For a curved or branched polygon it overstates the
  runway. Check `width_m` before you trust a long value: a wide one is not a single strip.
- `surface_class` has two values only. 'not sealed' is the dictionary's empty value, which means any surface other
  than sealed, not specifically grass.
- There is no name column. LINZ's dictionary documents one for this class, but the published layers do not carry it.
- An airstrip is not a licensed aerodrome. LINZ warns that for airstrips 'the availability cannot be relied upon as
  farmers may graze the land and/or erect temporary fences'.
- 2,937 runways have no airport outline, which is normal: LINZ holds outlines for
  87 airports only.

## Recipes (tested against this release)

The ten longest sealed runways with their airport:

```sql
SELECT round(length_m) AS length_m, round(width_m, 1) AS width_m, aerodrome_name, ourairports_ident
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet')
WHERE surface_class = 'sealed'
ORDER BY length_m DESC LIMIT 10;
```

Remote airstrips: long enough to matter, no airport outline, no OurAirports counterpart:

```sql
SELECT record_key, territory, round(length_m) AS length_m, point_lon, point_lat
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet')
WHERE runway_use = 'airstrip' AND aerodrome_record_key IS NULL AND ourairports_id IS NULL
  AND length_m > 800
ORDER BY length_m DESC LIMIT 10;
```

Runways per airport outline, longest first:

```sql
SELECT a.name, count(*) AS runways, round(max(r.length_m)) AS longest_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet') r
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet') a ON a.record_key = r.aerodrome_record_key
GROUP BY 1 ORDER BY longest_m DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_nz-linz-runways.py` pages the 8 LINZ layers over WFS 2.0 with
`tools/collections/nz_linz.py` (key from `LINZ_API_KEY`, never written down), measures each polygon on a local
equirectangular projection, links it to the airport outlines of `nz-linz-aerodromes`, matches OurAirports by position, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles nz-linz-runways.parquet nz-linz-runways.pmtiles --layer-name nz-linz-runways --max-zoom auto:14 --name "LINZ runway polygons (New Zealand)" --description "Runway and airstrip polygons from LINZ NZ Topo, for New Zealand, the Chatham Islands, the Kermadec Islands, Niue, the Cook Islands and the Ross Dependency" --attribution "Land Information New Zealand (LINZ), NZ Topo data. CC BY 4.0" --spill-dir <tmp dir> --memory-limit 1500MB -f --collapse --polygon-visibility 0 --min-zoom 0 --include-property record_key --include-property t50_fid --include-property runway_use --include-property runway_use_class --include-property status_class --include-property surface_class --include-property territory --include-property map_scale --include-property length_m --include-property width_m --include-property aerodrome_record_key --include-property aerodrome_name --include-property ourairports_id --include-property ourairports_ident --include-property ourairports_type --include-property ourairports_match_class
```
