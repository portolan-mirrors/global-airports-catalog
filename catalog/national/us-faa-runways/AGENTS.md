# Agent guide: FAA runways

One row per FAA `APT_RWY` record (23,215 rows, cycle effective 2026-11-26); 8,888 have a LineString
geometry between the two runway ends and 14,327 have a null geometry. GeoParquet 1.1, OGC:CRS84, `bbox`
covering column, Hilbert-sorted, zstd. Public domain (US government work).

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet`

## Keys

| Column | Use |
|---|---|
| `site_no` + `site_type_code` | Join to the airports collection on both columns; `site_no` alone is not unique there (a value can be shared by facilities of different type). |
| `arpt_id` | FAA location identifier of the parent facility. |
| `site_no` + `site_type_code` + `rwy_id` | Unique key of a row. |

## Quirks a query will hit

- Filter `rwy_type = 'runway'` before ranking by length; helipad rows have pad sizes in `rwy_len`.
- `geometry` is null for 14,327 rows. Use `geometry IS NOT NULL` for map queries, or the `end*_lon`/`end*_lat` columns for the located ends.
  The `bbox` column is null for those rows too.
- Read `surface_class` as this catalog's reading, not an FAA field; `surface_type_code` is the published value.
- `cond` is null for 12,784 rows; null means not recorded.
- `rwy_len` is feet, `rwy_len_m` metres. Water runways such as `09W/27W` are rows with `surface_class = 'water'`.
- Per-end columns are numbered by position in `rwy_id`: `end1_*` is the part before the slash.

## Recipes (all tested against this release)

Count by surface class and whether a line exists:

```sql
SELECT surface_class, geometry IS NOT NULL AS has_line, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet')
WHERE rwy_type = 'runway'
GROUP BY ALL ORDER BY n DESC;
```

The ten longest runways with a line:

```sql
SELECT arpt_id, arpt_name, rwy_id, rwy_len, surface_type_desc
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet')
WHERE rwy_type = 'runway' AND geometry IS NOT NULL
ORDER BY rwy_len DESC LIMIT 10;
```

Runways of public-use airports longer than 8,000 ft in a bounding box, with the line length measured from the geometry (DuckDB spatial):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, rwy_id, rwy_len,
       round(ST_Length_Spheroid(ST_FlipCoordinates(geometry)) / 0.3048) AS measured_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet')
WHERE bbox.xmin BETWEEN -123 AND -121 AND bbox.ymin BETWEEN 36 AND 38.5
  AND facility_use_code = 'PU' AND rwy_len >= 8000 AND geometry IS NOT NULL
ORDER BY rwy_len DESC;
```

Turn helipads into points (the file stores them with a null geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, rwy_id, rwy_len AS pad_size_ft, ST_Point(end1_lon, end1_lat) AS pad_point
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet')
WHERE rwy_type = 'helipad' AND end1_lat IS NOT NULL
LIMIT 10;
```

Join to the airports collection: Part 139 airports and their longest runway:

```sql
SELECT a.arpt_id, a.arpt_name, a.far_139_type_desc, count(*) AS runways, max(r.rwy_len) AS longest_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet') r ON r.site_no = a.site_no AND r.site_type_code = a.site_type_code
WHERE a.far_139_certificate = 'Full' AND r.rwy_type = 'runway'
GROUP BY ALL ORDER BY longest_ft DESC LIMIT 10;
```

Paved runways with edge lighting and a published instrument approach:

```sql
SELECT arpt_id, rwy_id, rwy_lgt_desc, end1_ils_type, end2_ils_type
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet')
WHERE surface_class = 'paved' AND rwy_lgt_code IN ('HIGH', 'MED')
  AND (end1_ils_type IS NOT NULL OR end2_ils_type IS NOT NULL)
LIMIT 10;
```

## How this file was built

`tools/collections/build_us-faa-runways.py` downloads `26_Nov_2026_APT_CSV.zip` from the FAA (never extracting `APT_CON.csv`), reads
`APT_RWY.csv`, `APT_RWY_END.csv` and `APT_BASE.csv` with DuckDB (all columns text, then cast), joins each runway to its two
end records and its parent, decodes the code lists from the layout PDF, builds `ST_MakeLine` between the end points where both
exist, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles us-faa-runways.parquet us-faa-runways.pmtiles --layer-name us-faa-runways --max-zoom 12 --name "FAA runways" --description "Runway centrelines drawn between the two FAA-recorded runway-end coordinates, with surface, condition and lighting" --attribution "FAA NASR (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --entry-zoom len_rank:5=3,4=5,3=7,2=9,1=10 --feature-order len_rank:asc --min-zoom 0 --include-property site_no --include-property site_type_code --include-property arpt_id --include-property arpt_name --include-property state_code --include-property ownership_type_code --include-property facility_use_code --include-property arpt_status --include-property rwy_id --include-property rwy_len --include-property rwy_width --include-property surface_type_code --include-property surface_class --include-property cond --include-property rwy_lgt_code --include-property len_rank
```

Tiles cover z3-z12; runways of 8,000 ft or more enter at z3, 5,000 ft at z5, 3,000 ft at z7, 1,500 ft at z9 and shorter ones at z10.
