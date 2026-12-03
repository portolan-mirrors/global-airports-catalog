# Agent guide: OurAirports frequencies

One row per OurAirports radio frequency (30,403 rows, snapshot 2026-12-02), at 11,227 airports. GeoParquet 1.1, WKB point geometry
in OGC:CRS84 (longitude, latitude), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet`

**The point is the airport's position, repeated on every row of that airport** (30,403 rows, 11,225 distinct points). Do not read it as the
location of a transmitter.

## Keys

| Column | Use |
|---|---|
| `id` | Key of the frequency. |
| `airport_ref` | Join to airports on `airport_ref = airports.id` (stable; 0 orphans). |
| `airport_ident` | Join to airports `ident`; can change when codes change. |

## Quirks a query will hit

- `type` is free text (574 strings; case variants such as `Info` and `INFO`). Group on `type_group` or `type_norm`, and keep `type` for the raw text.
- `type_group` is this catalog's reading of `type` (first token wins; see the column description). `other` holds 24.4% of rows, including `MISC`, `RDO` and `INFO`.
- The same frequency can occur twice at one airport with different functions: 1,315 airport and frequency pairs repeat.
- `frequency_mhz` has 8 rows at 0 or below and 2,613 rows outside 118 to 137 MHz; filter before treating it as a VHF voice frequency.
- `description` is null on 1,114 rows.
- `airport_service_class` says what OurAirports lists for the airport (tower, advisory only, neither), not what the airport operates.
- Points repeat per airport, so a count of points is a count of airports only after `count(DISTINCT airport_ref)`.

## Recipes (all tested against this release)

Count by group:

```sql
SELECT type_group, count(*) AS n, count(DISTINCT airport_ref) AS airports
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet')
GROUP BY type_group ORDER BY n DESC;
```

Tower frequencies of the large airports in one country:

```sql
SELECT airport_ident, airport_name, frequency_mhz, description
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet')
WHERE iso_country = 'NL' AND type_group = 'tower' AND airport_type = 'large_airport'
ORDER BY airport_ident, frequency_mhz;
```

Airports that list a CTAF, UNICOM or advisory frequency but no tower:

```sql
SELECT airport_ident, airport_name, string_agg(DISTINCT type_norm, ', ') AS types
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet')
WHERE airport_service_class = 'advisory frequency, no tower' AND type_group = 'CTAF/UNICOM/advisory' AND iso_country = 'US'
GROUP BY ALL
ORDER BY airport_ident
LIMIT 10;
```

Which raw `type` strings sit in `other`:

```sql
SELECT type_norm, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet')
WHERE type_group = 'other'
GROUP BY 1 ORDER BY n DESC
LIMIT 15;
```

Frequencies near a point (bbox first; the haversine is spelled out because DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT airport_ident, airport_name, type_group, frequency_mhz,
       round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(bbox.ymin - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(bbox.ymin)) * pow(sin(radians(bbox.xmin - 4.76) / 2), 2))), 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet')
WHERE bbox.xmin BETWEEN 3.5 AND 6.0 AND bbox.ymin BETWEEN 51.5 AND 53.0
ORDER BY km, type_group
LIMIT 12;
```

All frequencies of one airport, joined to the airport point:

```sql
SELECT a.ident, a.name, f.type, f.type_group, f.description, f.frequency_mhz
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet') f ON f.airport_ref = a.id
WHERE a.ident = 'EHAM'
ORDER BY f.type_group, f.frequency_mhz;
```

## How this file was built

`tools/collections/build_frequencies.py` reads the nightly CSV with DuckDB (types forced as listed in `tools/oacommon.py`), joins each row to
its airport for the name, type, country and point, derives `type_group` from `type` by the rule in the column description, counts
frequencies per airport, writes points with `ST_Point(longitude_deg, latitude_deg)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles frequencies.parquet frequencies.pmtiles --layer-name frequencies --max-zoom 10 --name "OurAirports frequencies" --description "Radio frequencies of OurAirports airports, drawn at their airport's position" --attribution "OurAirports (public domain)" --spill-dir <tmp dir> --memory-limit 1500MB -f --class-rank "type_group:tower=8,ground=7,approach/departure=6,clearance delivery=5,area control=4,ATIS/weather=3,CTAF/UNICOM/advisory=2,other=1" --feature-order group_rank:asc --min-zoom 0 --point-thinning 4 --include-property id --include-property airport_ident --include-property airport_name --include-property airport_type --include-property iso_country --include-property type --include-property type_group --include-property description --include-property frequency_mhz --include-property airport_service_class --include-property airport_frequency_count --include-property group_rank
```

Tiles cover z0-z10.
