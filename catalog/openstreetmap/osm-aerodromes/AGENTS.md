# Agent guide: OpenStreetMap aerodromes

52,487 rows, mixed Polygon/MultiPolygon/Point (and a few LineString) geometry, GeoParquet 1.1,
CRS84, bbox column, Hilbert-sorted. **ODbL 1.0**: attribute "© OpenStreetMap contributors"; a
derivative database made from it is subject to the ODbL's share-alike terms; see the
[OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines) for what counts as one (not legal advice).

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet`

## Keys

| Column | Use |
|---|---|
| `osm_type`, `osm_id` | The OSM element. Stable in OSM; use these, not `id`. |
| `icao`, `iata`, `faa` | OSM tags, upper case not enforced. Compare with `upper()`. |
| `wikidata` | Wikidata QID. |
| `ourairports_id` | Derived link to OurAirports `id`; `ourairports_match` says how. |
| `centroid_lon`, `centroid_lat` | A point on the feature, for point joins. |

## Recipes (tested)

Unmatched international or regional airports (likely gaps in OurAirports, or tagging errors):

```sql
SELECT osm_url, name, class, icao, iata
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet')
WHERE ourairports_match = 'none' AND class IN ('international_airport', 'regional_airport')
ORDER BY name
LIMIT 20;
```

OSM outline area next to the OurAirports record:

```sql
SELECT o.name, o.area_km2, a.ident, a.type, a.longest_runway_ft
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet') o
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.id = o.ourairports_id
WHERE o.geometry_kind = 'outline'
ORDER BY o.area_km2 DESC
LIMIT 10;
```

Raw OSM tags are in the `source_tags` map:

```sql
SELECT source_tags['aerodrome:type'] AS t, count(*) AS n
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet')
GROUP BY t ORDER BY n DESC
LIMIT 10;
```

## How this file was built

`tools/osmcommon.py` extracts `subtype = 'airport'` from Overture
`s3://overturemaps-us-west-2/release/2026-11-18.0/theme=base/type=infrastructure/*`;
`tools/collections/build_osm-aerodromes.py` keeps the aerodrome classes, flattens tags, matches
OurAirports, and runs `gpio sort hilbert --add-bbox`. Tiles:

```
tylertoo tiles osm-aerodromes.parquet osm-aerodromes.pmtiles --layer-name osm-aerodromes --max-zoom 12 --name "OpenStreetMap aerodromes" --description "Aerodromes, airstrips and heliports mapped in OpenStreetMap, via Overture" --attribution "© OpenStreetMap contributors (ODbL), via Overture Maps" --spill-dir <tmp dir> --memory-limit 1500MB -f --no-density-drop --point-thinning 1 --collapse --drop-polygons --sort-key class_rank --entry-zoom class_rank:9=0,8=3 --include-property osm_type --include-property osm_id --include-property class --include-property name --include-property icao --include-property iata --include-property faa --include-property aerodrome_type --include-property geometry_kind --include-property code_class --include-property edit_year --include-property ourairports_id --include-property ourairports_match --include-property class_rank
```
