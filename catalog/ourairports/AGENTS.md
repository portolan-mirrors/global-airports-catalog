# AGENTS.md — OurAirports

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/catalog.json`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `ourairports/airports` | Airports (OurAirports) | other | 86,416 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet` |
| `ourairports/runways` | Runways (OurAirports) | other | 49,928 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet` |
| `ourairports/navaids` | Navaids (OurAirports) | other | 11,008 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet` |
| `ourairports/frequencies` | Frequencies (OurAirports) | other | 30,403 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `ourairports/airports`, not `airports`.
