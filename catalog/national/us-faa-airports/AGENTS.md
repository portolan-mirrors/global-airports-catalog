# Agent guide: FAA airports and landing facilities

Points, one per FAA NASR landing facility (19,451 rows, cycle effective 2026-11-26).
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. Public domain (US government work, 17 U.S.C. 105) for FAA-authored data; the 147 non-US facilities are included by the FAA for cartography and are not official (filter `country_code = 'US'`).

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet`

## Keys

| Column | Use |
|---|---|
| `site_no` + `site_type_code` | Unique key (checked across all rows). `site_no` alone repeats for 1 value(s) (23747.31: 16XA (H, TX) and 9XS4 (A, TX)), so always join on both columns. Runways join on `site_no` and `site_type_code`. |
| `arpt_id` | FAA location identifier (LID), text. Unique in this file. Joins NPIAS, enplanements, OurAirports `local_code`. Not IATA, not ICAO. |
| `icao_id` | ICAO code where the FAA has one (14.0% of rows). |
| `ourairports_id` | Derived link to `id` in the OurAirports airports collection (98.2% matched). Check `ourairports_match_rule` and `ourairports_dist_km`. |

## Quirks a query will hit

- Read `site_no` and `arpt_id` as text; they have leading zeros and many are not numbers.
- Public use is `facility_use_code = 'PU'`, not ownership. Filter operational airports with `arpt_status = 'O'`.
  The file keeps closed facilities.
- `far_139_type_code` has a space (`I B`). `far_139_certificate` is the easy filter.
- Flags are booleans: `cust_flag`, `joint_use_flag`, `mil_lndg_flag`, `lndg_fee_flag`, `medical_use_flag`; null means the FAA left it blank.
- `cy2025_enplanements` is null, not 0, outside the FAA workbook.
- `npias_*` come from NPIAS 2025-2029 and are null for 16,168 facilities. `npias_hub` and `npias_role` are mutually exclusive.
- Longitude: 34 points have a positive longitude east of the antimeridian (Guam and others) and the rest negative. The STAC bbox is nearly worldwide; use the `bbox` column to filter a region.
- `elev` is feet.

## Recipes (all tested against this release)

Count by type and use:

```sql
SELECT site_type_desc, facility_use_desc, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet')
WHERE arpt_status = 'O'
GROUP BY ALL ORDER BY n DESC;
```

Ten busiest airports of 2025:

```sql
SELECT arpt_id, arpt_name, city, state_code, cy2025_enplanements, npias_category
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet')
WHERE cy2025_enplanements IS NOT NULL
ORDER BY cy2025_enplanements DESC
LIMIT 10;
```

Public-use airports within 50 km of a point (DuckDB spatial; filter on the bbox first so only nearby row groups are read):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, arpt_name, site_type_desc,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(37.62, -122.38)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet')
WHERE bbox.xmin BETWEEN -123.5 AND -121.2 AND bbox.ymin BETWEEN 36.9 AND 38.3
  AND facility_use_code = 'PU' AND arpt_status = 'O'
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(37.62, -122.38)) < 50000
ORDER BY km;
```

Pacific facilities east of the antimeridian:

```sql
SELECT arpt_id, arpt_name, state_code, round(bbox.xmin, 2) AS lon
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet')
WHERE bbox.xmin > 0 AND state_code IS NOT NULL
ORDER BY lon DESC;
```

Part 139 airports with the number of runways and the longest one (runways collection):

```sql
SELECT a.arpt_id, a.arpt_name, a.far_139_type_desc, count(r.rwy_id) AS runways, max(r.rwy_len) AS longest_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet') r ON r.site_no = a.site_no AND r.site_type_code = a.site_type_code
WHERE a.far_139_certificate = 'Full' AND r.rwy_id LIKE '%/%'
GROUP BY ALL ORDER BY longest_ft DESC
LIMIT 10;
```

Add the IATA code and wikipedia link from OurAirports:

```sql
SELECT f.arpt_id, f.arpt_name, o.iata_code, o.wikipedia_link, f.ourairports_dist_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet') f
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') o ON o.id = f.ourairports_id
WHERE f.cy2025_enplanements > 20000000
ORDER BY f.cy2025_enplanements DESC;
```

Check links that look wrong:

```sql
SELECT arpt_id, ourairports_ident, ourairports_match_rule, ourairports_dist_km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet')
WHERE ourairports_dist_km > 5 AND arpt_status = 'O'
ORDER BY ourairports_dist_km DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_us-faa-airports.py` downloads `26_Nov_2026_APT_CSV.zip` from the FAA, extracts everything
except `APT_CON.csv`, reads `APT_BASE.csv` with DuckDB (all columns text, then cast), decodes each code from the layout PDF,
joins the NPIAS and enplanement workbooks and the OurAirports snapshot, writes points with
`ST_Point(long_decimal, lat_decimal)`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`.
Tiles:

```
tylertoo tiles us-faa-airports.parquet us-faa-airports.pmtiles --layer-name us-faa-airports --max-zoom 11 --name "FAA airports and landing facilities" --description "Every landing facility in the FAA NASR airport file: airports, heliports, seaplane bases, gliderports, ultralight parks and balloonports" --attribution "FAA NASR (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --entry-zoom tile_rank:7=0,6=0,5=2,4=3,3=5,2=6 --feature-order tile_rank:asc --min-zoom 0 --include-property site_no --include-property site_type_code --include-property arpt_id --include-property icao_id --include-property arpt_name --include-property city --include-property state_code --include-property ownership_type_code --include-property facility_use_code --include-property arpt_status --include-property elev --include-property twr_type_code --include-property far_139_certificate --include-property far_139_class --include-property far_139_type_code --include-property npias_category --include-property npias_hub --include-property npias_role --include-property cy2025_enplanements --include-property ourairports_id --include-property tile_rank --include-property in_npias_list
```

Tiles cover z0-z11. Large and medium hubs enter at z0, small hubs at z2, nonhub primaries at z3, other NPIAS airports at z5
and other public-use facilities at z6; the rest complete at the highest zoom.
