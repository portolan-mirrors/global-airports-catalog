# AGENTS.md — Reference and traffic

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/catalog.json`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `reference/natural-earth-airports` | Natural Earth airports (1:10m) | other | 893 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet` |
| `reference/wikidata-airports` | Wikidata airports | CC0-1.0 | 38,735 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet` |
| `reference/passenger-traffic` | Airport passenger traffic (Eurostat, FAA, Statistics Canada, BITRE) | other | 44,109 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `reference/natural-earth-airports`, not `natural-earth-airports`.
