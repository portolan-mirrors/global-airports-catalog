# OpenStreetMap

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/catalog.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Aviation features mapped in [OpenStreetMap](https://www.openstreetmap.org/), taken from the [Overture Maps](https://overturemaps.org/) base theme, which republishes OSM in GeoParquet. OSM adds what point lists cannot: aerodrome outlines, runway and taxiway geometry, helipads, aprons and terminals, and many remote strips that are in no other open dataset. All of it is under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/), which requires attribution and share-alike for derived databases. That is why it is a subcatalog of its own.

## Collections

| Collection | Source | License | Rows | Docs |
|---|---|---|---:|---|
| [Aerodromes (OpenStreetMap)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) | [Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap)](https://docs.overturemaps.org/guides/base/infrastructure/) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | 52,487 | [README](osm-aerodromes/README.md) · [agent guide](osm-aerodromes/AGENTS.md) |
| [Runways, taxiways and aprons (OpenStreetMap)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) | [Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap)](https://docs.overturemaps.org/guides/base/infrastructure/) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | 527,293 | [README](osm-airfield-features/README.md) · [agent guide](osm-airfield-features/AGENTS.md) |

Each collection has a GeoParquet file you can query in place over HTTP, a PMTiles
file for maps, and several map styles. Open one in the
[data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/catalog.json) to see the styles and download the files.

## The other groups

- [OurAirports](../ourairports/README.md), 4 collections
- [National aviation authorities](../national/README.md), 12 collections
- [Reference and traffic](../reference/README.md), 3 collections
- [Derived: cross-source products](../derived/README.md), 2 collections

See the [catalog README](../README.md) for the licenses across the catalog.
