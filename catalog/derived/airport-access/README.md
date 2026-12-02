# Distance to the nearest airport (H3 grid)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

How far every piece of land is from an airport. An [H3](https://h3geo.org/) grid at resolution 5 (590,432 cells of about 250 km² each) covers the land, and each cell records the straight-line distance to the nearest airport of four kinds: any open land airport, one with a paved runway of at least 1,500 m, one with scheduled airline service, and a large airport, with the ident of that airport and the count of airports within 50 and 100 km. Computed from the [OurAirports airports](../../ourairports/airports/README.md) collection, so it is public domain and inherits that collection's completeness: a remote strip missing from OurAirports makes its area look farther than it is. Distances are great-circle, not travel time. Read the [AGENTS.md](AGENTS.md) guide for recipes.

## What a row is

One H3 resolution 5 cell that overlaps land in Natural Earth's 1:50m land polygons
(151,882,140 km² in all, Antarctica included). Distances are measured from the
cell centre with a haversine nearest-neighbour search on a sphere of radius
6371.0088 km.

| Nearest… | Airports in the target set | Land within 100 km (excl. Antarctica) | Farthest cell (excl. Antarctica) |
|---|---:|---:|---:|
| any open land airport | 48,072 | 81.6% | 2,771 km |
| paved runway of 1,500 m or more | 6,362 | 48.9% | 3,850 km |
| scheduled airline service | 4,328 | 44.4% | 3,825 km |
| large airport | 1,174 | 16.2% | 3,876 km |

The land cell farthest from scheduled airline service, outside Antarctica, is
`85e0b697fffffff`, 3,825 km from Sir Charles Gaetan Duval Airport (`FIMR`).

## How to read it

- **Not travel time.** Mountains, water and missing roads make real access far worse
  than these distances in many places.
- **Only as complete as OurAirports.** Small strips missing from OurAirports make
  their surroundings look more remote. The
  [source gaps](../source-gaps/README.md) collection shows where other sources know
  of airports OurAirports lacks.
- **"Scheduled service" is OurAirports' own flag**, which says whether an airport
  "currently has scheduled airline service"; OurAirports does not say how often it
  is checked.
- **The paved-runway set is derived** from OurAirports' free-text runway surface,
  partly by reading undocumented abbreviations. See `surface_class` in the
  [runways](../../ourairports/runways/README.md) collection.

## Further reading

- [H3 documentation](https://h3geo.org/docs/) and the [resolution table](https://h3geo.org/docs/core-library/restable/)
- [Natural Earth 1:50m land](https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/)
- [OurAirports data](https://ourairports.com/data/)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`airport-access.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet) | 49.4 MB |
| PMTiles | [`airport-access.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.pmtiles) | 68.7 MB |

Row count: 590,432 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Distance to scheduled airline service (default) | Yellow cells are close to an airport with scheduled airline service, dark purple ones far from it: under 25 km, 25-50 km, 50-100 km, 100-200 km, 200-400 km, 400-800 km, 800 km or more. |
| Distance to a paved runway of 1,500 m or more | Pale cells are close to an open airport with a paved runway of at least 1,500 m, dark ones far: under 25 km, 25-50 km, 50-100 km, 100-200 km, 200-400 km, 400-800 km, 800 km or more. |
| Distance to any open land airport | Pale green cells are close to an open land airport of any size (OurAirports large, medium or small airport), dark blue ones far: under 25 km, 25-50 km, 50-100 km, 100-200 km, 200-400 km, 400-800 km, 800 km or more. |
| Distance to a large airport | Pale orange cells are close to an OurAirports large airport, dark brown ones far: under 25 km, 25-50 km, 50-100 km, 100-200 km, 200-400 km, 400-800 km, 800 km or more. |
| Open land airports within 50 km | How many open land airports (large, medium or small) lie within 50 km of the cell centre: none (grey), 1, 2-4, 5-9, 10-24, 25-49, 50 or more (dark red). |

## Source and license

Producer: [OurAirports](https://ourairports.com/), [Natural Earth](https://www.naturalearthdata.com/).
Original source: [Computed from OurAirports airports (this catalog)](https://ourairports.com/data/).
Original files:

- [airports.csv, OurAirports nightly dump (input)](https://davidmegginson.github.io/ourairports-data/airports.csv)
- [Natural Earth 1:50m land polygons (input)](https://naciscdn.org/naturalearth/50m/physical/ne_50m_land.zip)

Mirrored release: **see collection.json `updated`**.

License: [Public domain (derived only from public-domain OurAirports data)](https://ourairports.com/data/). Computed by this catalog from OurAirports, which is public domain, and Natural Earth land polygons, which are public domain. No share-alike or attribution obligation is inherited; credit to OurAirports and Natural Earth is appreciated.

Attribution: *Derived from OurAirports (public domain) and Natural Earth (public domain) by Portolan Mirrors*

Cite as: *Portolan Mirrors. Distance to the nearest airport, H3 resolution 5 grid, derived from OurAirports. https://github.com/portolan-mirrors/global-airports-catalog*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
