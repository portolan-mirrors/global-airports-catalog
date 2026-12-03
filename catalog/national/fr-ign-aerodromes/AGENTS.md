# Agent guide: IGN BD TOPO aerodromes (France)

Polygons, one per BD TOPO® `aerodrome` object (1,367 rows, 1,367 with geometry, all tiled).
GeoParquet 1.1, WKB polygon/multipolygon geometry in OGC:CRS84 (lon/lat; IGN's WFS was asked for EPSG:4326), a `bbox`
covering column, Hilbert-sorted, zstd. Licence Ouverte 2.0: credit "IGN – BD TOPO®" and the update date.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet`

## Keys

| Column | Use |
|---|---|
| `cleabs` | IGN's persistent object key; unique. `fr-ign-runways` does not reference it, join spatially or through `aerodrome_cleabs` there. |
| `code_icao` | ICAO code; 2 codes occur twice (LFBL, LFHH), so it is not a primary key. |
| `ourairports_id` | Derived join to `ourairports/airports` (`id`); 963 rows. `ourairports_match` says how reliable it is. |

## Quirks a query will hit

- `fictif = true` means a 5 m placeholder square, not a real outline (672 rows). Areas and polygon-based
  tests are meaningless for them.
- Text values are French with accents (`Aérodrome`, `Héliport`, `Privé`). `*_desc` columns carry English readings.
- `altitude` has no stated unit in the IGN documentation; the values read as metres.
- `date_creation` and `date_modification` are timestamps, the other two dates are dates. `date_modification` is
  a database date and can change without a real-world change.
- Private heliports and ULM strips are outside IGN's selection, so a missing airfield is not proof it does not exist.

## Recipes (tested against this release)

Airports with scheduled service, largest first:

```sql
SELECT toponyme, code_icao, code_iata, categorie, area_ha
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet')
WHERE categorie IN ('Internationale', 'Nationale') AND NOT fictif
ORDER BY area_ha DESC
LIMIT 10;
```

Count by kind and state:

```sql
SELECT nature, etat_de_l_objet, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet')
GROUP BY ALL ORDER BY n DESC;
```

Aerodromes within 30 km of a point (DuckDB spatial; bbox first so only nearby row groups are read; note `ST_Distance_Sphere` takes latitude first, so the points are built as `ST_Point(lat, lon)`):

```sql
INSTALL spatial; LOAD spatial;
SELECT toponyme, nature,
       round(ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(48.85, 2.35)) / 1000, 1) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet')
WHERE bbox.xmin BETWEEN 1.9 AND 2.8 AND bbox.ymin BETWEEN 48.5 AND 49.2
  AND ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(48.85, 2.35)) < 30000
ORDER BY km;
```

Runway polygons of one aerodrome (companion collection):

```sql
SELECT a.toponyme, r.nature, r.fonction, round(r.length_m) AS length_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet') r ON r.aerodrome_cleabs = a.cleabs
WHERE a.code_icao = 'LFPG'
ORDER BY r.length_m DESC;
```

## How this file was built

`tools/collections/build_fr-ign-aerodromes.py` pages `BDTOPO_V3:aerodrome` from `https://data.geopf.fr/wfs/ows` (WFS 2.0.0,
`OUTPUTFORMAT=application/json`, `SRSNAME=EPSG:4326`, `SORTBY=cleabs`, pages of 1,000) with `aircommon.download`, drops the WFS row id
and the Z coordinate, computes area and a representative point on a local projection, joins OurAirports
(`tools/eunat.py: match_oa`), decodes the code lists in SQL, then runs `gpio sort hilbert --add-bbox
--geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles fr-ign-aerodromes.parquet fr-ign-aerodromes.pmtiles --layer-name fr-ign-aerodromes --max-zoom auto:14 --name "IGN BD TOPO aerodromes" --description "Aerodrome, heliport, altiport and seaplane-base polygons of France from IGN BD TOPO V3" --attribution "IGN – BD TOPO® (Licence Ouverte 2.0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --collapse --polygon-visibility 0 --include-property cleabs --include-property toponyme --include-property categorie --include-property nature --include-property usage --include-property etat_de_l_objet --include-property fictif --include-property outline_kind --include-property code_icao --include-property code_iata --include-property code_class --include-property altitude --include-property area_ha --include-property ourairports_id --include-property ourairports_match --include-property ourairports_ident
```

Tiles cover z0-z14; tylertoo replaces polygons too small to see by placeholder squares at coarse zooms.
