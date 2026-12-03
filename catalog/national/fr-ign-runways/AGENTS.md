# Agent guide: IGN BD TOPO runway polygons (France)

Polygons, one per BD TOPO® `piste_d_aerodrome` object (2,031 rows, 2,031 with geometry, all tiled).
GeoParquet 1.1, WKB polygon/multipolygon geometry in OGC:CRS84 (the WFS was asked for EPSG:4326), 2D, a `bbox` covering column,
Hilbert-sorted, zstd. Licence Ouverte 2.0: credit "IGN – BD TOPO®" and the update date.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet`

## Keys

| Column | Use |
|---|---|
| `cleabs` | IGN's persistent object key; unique. |
| `aerodrome_cleabs` | Derived spatial link to `cleabs` in `fr-ign-aerodromes` (1,751 rows); `aerodrome_link` says how. |
| `ourairports_id` | OurAirports `id` inherited from the aerodrome (1,653 rows). |

## Quirks a query will hit

- A row is a surface, not always a runway: `fonction` can be 'Aire de circulation' (taxiway) or 'Aire de stationnement' (apron),
  but is null for most rows. `length_m` of an apron is the extent of the apron.
- `length_m`, `width_m` and `area_m2` are derived from the polygon shape, not declared distances.
- Text values are French (`Piste en dur`, `Non exploité`). `*_desc` columns carry English readings.
- `elevation_m` is the mean of the source Z; null where the altimetric method is 'Pas de Z'. `precision_altimetrique` 9999.0 means no altimetry.
- Runways of ULM strips are not collected by IGN.

## Recipes (tested against this release)

Longest take-off or unspecified runways at international aerodromes:

```sql
SELECT aerodrome_name, aerodrome_code_icao, nature, round(length_m) AS length_m, round(width_m) AS width_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet')
WHERE aerodrome_categorie = 'Internationale' AND fonction_label <> 'Aire de stationnement'
ORDER BY length_m DESC
LIMIT 10;
```

Count by surface and function:

```sql
SELECT nature, fonction_label, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet')
GROUP BY ALL ORDER BY n DESC;
```

Runway polygons with the aerodrome's name and category (join to the companion collection):

```sql
SELECT a.toponyme, a.categorie, count(*) AS surfaces, round(max(r.length_m)) AS longest_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet') r
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet') a ON a.cleabs = r.aerodrome_cleabs
WHERE r.etat_de_l_objet = 'En service'
GROUP BY ALL ORDER BY longest_m DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_fr-ign-runways.py` pages `BDTOPO_V3:piste_d_aerodrome` from `https://data.geopf.fr/wfs/ows` (WFS 2.0.0, `OUTPUTFORMAT=application/json`,
`SRSNAME=EPSG:4326`, `SORTBY=cleabs`, pages of 1,000) with `aircommon.download`, takes the mean Z of each polygon, drops the Z, computes
shape measures on a local projection, links each polygon to the `fr-ign-aerodromes` GeoParquet by overlap then distance (it must be built
first), decodes the code lists in SQL, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
tylertoo tiles fr-ign-runways.parquet fr-ign-runways.pmtiles --layer-name fr-ign-runways --max-zoom auto:14 --name "IGN BD TOPO runway polygons" --description "Runway, taxiway and apron polygons of French aerodromes from IGN BD TOPO V3" --attribution "IGN – BD TOPO® (Licence Ouverte 2.0)" --spill-dir <tmp dir> --memory-limit 1500MB -f --collapse --polygon-visibility 0 --include-property cleabs --include-property nature --include-property fonction_label --include-property etat_de_l_objet --include-property methode_d_acquisition_planimetrique --include-property elevation_m --include-property length_m --include-property width_m --include-property area_m2 --include-property aerodrome_cleabs --include-property aerodrome_name --include-property aerodrome_categorie --include-property aerodrome_code_icao --include-property ourairports_id
```

Tiles cover z0-z11.
