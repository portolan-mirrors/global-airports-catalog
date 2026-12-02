# OurAirports

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The global spine of this catalog. [OurAirports](https://ourairports.com/) is a community-edited, public-domain database of every place a pilot can land: large and small airports, private strips, heliports, seaplane bases, balloonports and closed fields, with ICAO, IATA, GPS and local codes. It is rebuilt every night. This subcatalog mirrors all four spatial tables: [airports](airports/README.md), [runways](runways/README.md), [navaids](navaids/README.md) and [radio frequencies](frequencies/README.md). The OurAirports `id` and `ident` join all four. Because the data is public domain, these collections can be combined with anything else here without license friction.

## Collections

| Collection | Source | License | Rows | Docs |
|---|---|---|---:|---|
| [Airports (OurAirports)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/collection.json) | [OurAirports open data downloads](https://ourairports.com/data/) | [Public domain (OurAirports terms of use)](https://ourairports.com/data/) | 86,416 | [README](airports/README.md) · [agent guide](airports/AGENTS.md) |
| [Runways (OurAirports)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/collection.json) | [OurAirports open data downloads](https://ourairports.com/data/) | [Public domain (OurAirports terms of use)](https://ourairports.com/data/) | 49,928 | [README](runways/README.md) · [agent guide](runways/AGENTS.md) |
| [Navaids (OurAirports)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/collection.json) | [OurAirports open data downloads](https://ourairports.com/data/) | [Public domain (OurAirports terms of use)](https://ourairports.com/data/) | 11,008 | [README](navaids/README.md) · [agent guide](navaids/AGENTS.md) |
| [Frequencies (OurAirports)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/collection.json) | [OurAirports open data downloads](https://ourairports.com/data/) | [Public domain (OurAirports terms of use)](https://ourairports.com/data/) | 30,403 | [README](frequencies/README.md) · [agent guide](frequencies/AGENTS.md) |

Each collection has a GeoParquet file you can query in place over HTTP, a PMTiles
file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/catalog.json) to see the styles and download the files.

## The other groups

- [OpenStreetMap](../openstreetmap/README.md), 2 collections
- [National aviation authorities](../national/README.md), 12 collections
- [Reference and traffic](../reference/README.md), 3 collections
- [Derived: cross-source products](../derived/README.md), 3 collections

See the [catalog README](../README.md) for the licenses across the catalog.
