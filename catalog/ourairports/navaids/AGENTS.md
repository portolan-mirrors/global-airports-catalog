# Agent guide: OurAirports navaids

Points, one per OurAirports navaid (11,008 rows, snapshot 2026-12-02). GeoParquet 1.1, WKB point geometry in
OGC:CRS84 (longitude, latitude), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

**OurAirports does not document these columns.** What each column means is whatever its name and observed values show; the
column descriptions in `collection.json` say so one by one.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet`

## Keys

| Column | Use |
|---|---|
| `id` | Key of the navaid. |
| `ident` | Not unique (4,986 rows repeat an identifier). Never use it alone as a key. |
| `associated_airport` | The airports `ident`; filled on 7,375 rows. Join with `airport_id = airports.id` (stable) or this column to `airports.ident`. |

## Quirks a query will hit

- `usage_type` is the source `usageType`, renamed. Its values (BOTH, TERMINAL, LO, HI, RNAV) and those of `power` are not defined by OurAirports.
- `frequency_khz` is kHz for every type, so NDB values are in the hundreds and the VHF types over 100,000. Use `frequency_mhz` for the VHF types; it is null for NDB and NDB-DME.
- 4 rows have `frequency_khz = -1`; check `frequency_flag` before averaging or sorting frequencies. 1 more row(s) sit outside the VHF band for their type.
- `type` uses `VOR-DME`, the AIM's "VOR/DME". There is no closed flag; 4 names say "(Closed ...)" in text.
- `magnetic_variation_deg` is negative west of the agonic line by the observed convention; OurAirports does not state it.
- Position columns `latitude_deg` and `longitude_deg` are folded into `geometry`; the DME's own position, where given, is in `dme_latitude_deg` and `dme_longitude_deg`.
- 33.0% of navaids have no associated airport. OurAirports does not say why.

## Recipes (all tested against this release)

Count by type:

```sql
SELECT type, count(*) AS n, count(frequency_mhz) AS with_mhz
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
GROUP BY type ORDER BY n DESC;
```

VOR-family aids within the Netherlands box, with frequency in MHz:

```sql
SELECT ident, name, type, frequency_mhz, associated_airport
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
WHERE bbox.xmin BETWEEN 3.2 AND 7.3 AND bbox.ymin BETWEEN 50.7 AND 53.6
  AND type IN ('VOR', 'VOR-DME', 'VORTAC')
ORDER BY frequency_mhz;
```

Navaids with their airport (point join):

```sql
SELECT n.ident, n.type, n.frequency_khz, n.frequency_mhz, a.ident AS airport, a.name AS airport_name
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet') n
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.id = n.airport_id
WHERE a.ident = 'EHAM'
ORDER BY n.type, n.ident;
```

Airports with the most navaids:

```sql
SELECT airport_name, associated_airport, count(*) AS navaids
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
WHERE has_associated_airport
GROUP BY ALL ORDER BY navaids DESC
LIMIT 10;
```

Placeholder and odd frequencies:

```sql
SELECT id, type, ident, name, frequency_khz, frequency_flag
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
WHERE frequency_flag IS NOT NULL
ORDER BY frequency_khz;
```

Navaids that carry DME fields, by type:

```sql
SELECT type, count(*) FILTER (WHERE has_dme_data) AS with_dme_fields, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
GROUP BY type ORDER BY n DESC;
```

Navaids within 100 km of a point (bbox first; the haversine is spelled out because DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT ident, name, type, round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(bbox.ymin - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(bbox.ymin)) * pow(sin(radians(bbox.xmin - 4.76) / 2), 2))), 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet')
WHERE bbox.xmin BETWEEN 3.0 AND 6.5 AND bbox.ymin BETWEEN 51.4 AND 53.2
ORDER BY km
LIMIT 10;
```

## How this file was built

`tools/collections/build_navaids.py` reads the nightly CSV with DuckDB (types forced as listed in `tools/oacommon.py`), joins the
associated airport on `ident`, renames `usageType` to `usage_type`, derives the frequency and flag columns, writes points with
`ST_Point(longitude_deg, latitude_deg)`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles navaids.parquet navaids.pmtiles --layer-name navaids --max-zoom 10 --name "OurAirports navaids" --description "Radio navigation aids (NDB, VOR, DME, TACAN and combinations) listed by OurAirports" --attribution "OurAirports (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --class-rank type:VOR-DME=7,VORTAC=6,VOR=5,TACAN=4,DME=3,NDB-DME=2,NDB=1 --entry-zoom type_rank:7=0,6=0,5=2,4=3 --feature-order type_rank:asc --min-zoom 0 --include-property id --include-property ident --include-property name --include-property type --include-property iso_country --include-property usage_type --include-property power --include-property frequency_khz --include-property frequency_mhz --include-property elevation_ft --include-property magnetic_variation_deg --include-property associated_airport --include-property airport_name --include-property airport_association --include-property dme_data --include-property type_rank
```

Tiles cover z0-z10. VOR-DME and VORTAC enter at z0, VOR and TACAN at z2 and z3; DMEs and NDBs are thinned at low zooms and complete at the highest.
