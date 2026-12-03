# Agent guide: OpenStreetMap airfield features

527,293 rows, mixed LineString/Polygon/Point geometry, GeoParquet 1.1, CRS84, bbox column,
Hilbert-sorted. **ODbL 1.0** ("© OpenStreetMap contributors"); share-alike applies to derivative databases; see the
[OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines) (not legal advice).

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet`

## Keys

- `osm_type`, `osm_id`: the OSM element.
- `aerodrome_osm_type`, `aerodrome_osm_id`: the aerodrome outline it lies in (osm-aerodromes).
- `ourairports_id`: that aerodrome's OurAirports id, where one was matched.

## Recipes (tested)

Runways of one airport with designator, surface and length:

```sql
SELECT ref, surface, round(length_m) AS length_m
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet')
WHERE class = 'runway' AND aerodrome_name ILIKE '%Schiphol%'
ORDER BY length_m DESC;
```

Total mapped runway length per surface class:

```sql
SELECT surface_class, count(*) AS runways, round(sum(length_m) / 1000) AS km
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet')
WHERE class = 'runway' AND geometry_kind = 'line'
GROUP BY surface_class ORDER BY km DESC;
```

## How this file was built

`tools/collections/build_osm-airfield-features.py` keeps the non-aerodrome classes of the Overture
extract made by `tools/osmcommon.py`, measures lengths and areas on the ellipsoid, joins each feature
to the smallest osm-aerodromes outline it intersects, then `gpio sort hilbert --add-bbox`. Tiles:

```
tylertoo tiles osm-airfield-features.parquet osm-airfield-features.pmtiles --layer-name osm-airfield-features --max-zoom 13 --name "OpenStreetMap airfield features" --description "Runways, taxiways, aprons, helipads and gates mapped in OpenStreetMap, via Overture" --attribution "© OpenStreetMap contributors (ODbL), via Overture Maps" --spill-dir <tmp dir> --memory-limit 2500MB -f --no-density-drop --point-thinning 1 --collapse --polygon-visibility 0 --min-zoom 6 --sort-key class_rank --feature-order class_rank:asc --include-property osm_id --include-property class --include-property ref --include-property surface_class --include-property edit_year --include-property aerodrome_osm_id --include-property class_rank
```
