# AGENTS.md — Derived: cross-source products

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/catalog.json`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `derived/airport-access` | Distance to the nearest airport (H3 grid) | other | 590,432 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet` |
| `derived/airport-crosswalk` | Every airport, every source: one row each | ODbL-1.0 | 103,950 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet` |
| `derived/source-gaps` | Source gaps: airports missing from OurAirports or OpenStreetMap | ODbL-1.0 | 52,143 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `derived/airport-access`, not `airport-access`.
