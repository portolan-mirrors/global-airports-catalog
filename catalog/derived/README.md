# Derived: cross-source products

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Products this catalog computes by combining the other collections: a crosswalk that links the same airport across sources, the gaps where one source has an airport that another lacks, and an accessibility grid. Each collection states which inputs it uses and which license it therefore carries.

## Collections

| Collection | Source | License | Rows | Docs |
|---|---|---|---:|---|
| [Distance to the nearest airport (H3 grid)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/collection.json) | [Computed from OurAirports airports (this catalog)](https://ourairports.com/data/) | [Public domain (derived only from public-domain OurAirports data)](https://ourairports.com/data/) | 590,432 | [README](airport-access/README.md) · [agent guide](airport-access/AGENTS.md) |
| [Every airport, every source: one row each](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/collection.json) | [Computed from every source collection in this catalog](https://github.com/portolan-mirrors/global-airports-catalog) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | 103,950 | [README](airport-crosswalk/README.md) · [agent guide](airport-crosswalk/AGENTS.md) |
| [Source gaps: airports missing from OurAirports or OpenStreetMap](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/collection.json) | [Computed from every source collection in this catalog](https://github.com/portolan-mirrors/global-airports-catalog) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | 52,143 | [README](source-gaps/README.md) · [agent guide](source-gaps/AGENTS.md) |

Each collection has a GeoParquet file you can query in place over HTTP, a PMTiles
file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/catalog.json) to see the styles and download the files.

## The other groups

- [OurAirports](../ourairports/README.md), 4 collections
- [OpenStreetMap](../openstreetmap/README.md), 2 collections
- [National aviation authorities](../national/README.md), 12 collections
- [Reference and traffic](../reference/README.md), 3 collections

See the [catalog README](../README.md) for the licenses across the catalog.
