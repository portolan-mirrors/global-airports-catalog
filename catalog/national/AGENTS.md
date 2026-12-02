# AGENTS.md — National aviation authorities

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/catalog.json`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
| `national/ar-anac-airports` | Argentina aerodromes and heliports (Lista de Aeropuertos) | CC-BY-4.0 | 693 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet` |
| `national/ca-bc-airports` | British Columbia airports (BC Airports) | other | 451 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet` |
| `national/au-wa-airstrips` | Western Australia community aerodromes and airstrips (DOT-039) | CC-BY-3.0-AU | 176 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet` |
| `national/fr-ign-aerodromes` | Aerodromes of France (IGN BD TOPO) | etalab-2.0 | 1,367 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet` |
| `national/fr-ign-runways` | Runway polygons of France (IGN BD TOPO) | etalab-2.0 | 2,031 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet` |
| `national/ch-foca-aerodromes` | Aerodromes of Switzerland (FOCA) | other | 87 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.parquet` |
| `national/nl-pdok-aerodromes` | Aerodrome areas of the Netherlands (PDOK / Kadaster) | other | 26 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nl-pdok-aerodromes/nl-pdok-aerodromes.parquet` |
| `national/humanitarian-airstrips` | Humanitarian airstrips (HDX: MAF, WFP, UNHAS, Logistics Cluster) | other | 3,208 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet` |
| `national/nz-linz-aerodromes` | Airports and helipads of New Zealand (LINZ NZ Topo) | CC-BY-4.0 | 136 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet` |
| `national/nz-linz-runways` | Runways and airstrips of New Zealand (LINZ NZ Topo) | CC-BY-4.0 | 3,057 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet` |
| `national/us-faa-airports` | Airports and landing facilities (FAA NASR) | other | 19,451 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet` |
| `national/us-faa-runways` | Runways (FAA NASR) | other | 23,215 | `https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet` |

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `national/ar-anac-airports`, not `ar-anac-airports`.
