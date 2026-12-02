# AGENTS.md — OpenStreetMap

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/catalog.json`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `openstreetmap/osm-aerodromes` | Aerodromes (OpenStreetMap) | ODbL-1.0 | 52,487 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.parquet` |
| `openstreetmap/osm-airfield-features` | Runways, taxiways and aprons (OpenStreetMap) | ODbL-1.0 | 527,293 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `openstreetmap/osm-aerodromes`, not `osm-aerodromes`.
