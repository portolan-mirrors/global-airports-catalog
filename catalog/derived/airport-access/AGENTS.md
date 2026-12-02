# Agent guide: distance to the nearest airport (H3 r5)

590,432 H3 resolution 5 land cells as polygons (GeoParquet 1.1, CRS84, bbox column,
Hilbert-sorted). Public domain. Built from the OurAirports airports collection.

Data: `https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet`

## Keys

- `h3_cell`: H3 index (string). Join to any H3-indexed dataset at resolution 5, or
  aggregate finer data up with `h3_cell_to_parent` (DuckDB `h3` community extension).
- `nearest_*_ident`: joins to the airports collection's `ident`.

## Quirks

- Distances are from the cell centre, great-circle, in km.
- Cells crossing the antimeridian are MultiPolygons.
- Antarctica is included; exclude it with a latitude filter when summarising.

## Recipes (tested)

Share of land (outside Antarctica) within 100 km of scheduled service:

```sql
INSTALL spatial; LOAD spatial;
SELECT round(100 * sum(cell_area_km2) FILTER (WHERE dist_scheduled_km < 100) / sum(cell_area_km2), 1) AS pct
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet')
WHERE ST_Y(ST_Centroid(geometry)) > -60;
```

The ten most remote cells from a paved 1,500 m runway, with the airport that is nearest:

```sql
SELECT c.h3_cell, c.dist_paved_km, a.name, a.iso_country
FROM read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-access/airport-access.parquet') c
JOIN read_parquet('https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet') a ON a.ident = c.nearest_paved_ident
ORDER BY c.dist_paved_km DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_airport-access.py`: H3 cells from Natural Earth land with
`h3.h3shape_to_cells_experimental(..., contain="overlap")`, nearest airports with a
scikit-learn `BallTree` (haversine), polygons from `h3.cell_to_boundary`, then
`gpio sort hilbert --add-bbox`. Tiles:

```
tylertoo tiles airport-access.parquet airport-access.pmtiles --layer-name airport-access --max-zoom 6 --name "Distance to the nearest airport (H3 r5)" --description "Great-circle distance from each land H3 cell to the nearest OurAirports airport of four kinds" --attribution "Derived from OurAirports and Natural Earth (public domain)" --spill-dir <tmp dir> --memory-limit 2500MB -f --coverage-fill --no-collapse --include-property dist_any_km --include-property dist_paved_km --include-property dist_scheduled_km --include-property dist_large_km --include-property nearest_scheduled_iata --include-property airports_within_50km --include-property airports_within_100km
```
