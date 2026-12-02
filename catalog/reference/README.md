# Reference and traffic

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Identifier and importance data that is not itself a list of aerodromes: [Wikidata](https://www.wikidata.org/) airport items with their codes and passenger counts, the curated [Natural Earth](https://www.naturalearthdata.com/) airports for small-scale maps, and open passenger statistics from statistical offices. Use these to label, rank and filter the other collections.

## Collections

| Collection | Source | License | Rows | Docs |
|---|---|---|---:|---|
| [Natural Earth airports (1:10m)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/collection.json) | [Natural Earth 1:10m Cultural Vectors, Airports (ne_10m_airports)](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/) | [Public domain (Natural Earth terms of use)](https://www.naturalearthdata.com/about/terms-of-use/) | 893 | [README](natural-earth-airports/README.md) · [agent guide](natural-earth-airports/AGENTS.md) |
| [Wikidata airports](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/collection.json) | [Wikidata Query Service (items with an ICAO, IATA or FAA airport code)](https://www.wikidata.org/wiki/Q1248784) | [Creative Commons CC0 1.0 Universal (Wikidata licensing)](https://www.wikidata.org/wiki/Wikidata:Licensing) | 38,735 | [README](wikidata-airports/README.md) · [agent guide](wikidata-airports/AGENTS.md) |
| [Airport passenger traffic (Eurostat, FAA, Statistics Canada, BITRE)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/collection.json) | [Eurostat avia_paoa; FAA CY enplanements; Statistics Canada 23-10-0253-01; BITRE Australia airport traffic data](https://ec.europa.eu/eurostat/databrowser/view/avia_paoa/default/table) | [Mixed: per-row `source_license` (CC BY 4.0, US public domain, Open Government Licence - Canada, CC BY 3.0 AU)](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/catalog/reference/passenger-traffic/README.md#source-and-license) | 44,109 | [README](passenger-traffic/README.md) · [agent guide](passenger-traffic/AGENTS.md) |

Each collection has a GeoParquet file you can query in place over HTTP, a PMTiles
file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/catalog.json) to see the styles and download the files.

## The other groups

- [OurAirports](../ourairports/README.md), 4 collections
- [OpenStreetMap](../openstreetmap/README.md), 2 collections
- [National aviation authorities](../national/README.md), 10 collections
- [Derived: cross-source products](../derived/README.md), 3 collections

See the [catalog README](../README.md) for the licenses across the catalog.
