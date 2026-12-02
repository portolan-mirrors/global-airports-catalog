#!/usr/bin/env python3
"""Build `derived/airport-access`: distance from every land cell to the nearest airport.

    python tools/collections/build_airport-access.py

An H3 resolution 5 grid (cells of about 250 km²) over Natural Earth 1:50m
land. For each cell centre, the great-circle distance to the nearest
OurAirports airport of four kinds, and how many open land airports lie within
50 and 100 km. Inputs are public domain only (OurAirports, Natural Earth), so
the output is too.

Reads staging/publish/ourairports/airports/airports.parquet (run
build_airports.py first) and writes:

  staging/publish/derived/airport-access/airport-access.{parquet,pmtiles}
  catalog/derived/airport-access/{collection.json,README.md,AGENTS.md,styles/}
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import h3
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
from shapely.geometry import Polygon, box
from sklearn.neighbors import BallTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    BIN, PUBLIC_BASE, PUBLISH, browser_url, catalog_dir, coll_path, download, gpio_sort,
    log as _log, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo,
    write_collection, write_readme, write_style_files,
)

ID = "airport-access"
RES = 5
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
AIRPORTS = PUBLISH / "ourairports" / "airports" / "airports.parquet"
LAND_URL = "https://naciscdn.org/naturalearth/50m/physical/ne_50m_land.zip"
ATTRIBUTION = "Derived from OurAirports and Natural Earth (public domain)"
EARTH_R_KM = 6371.0088

# The four target sets. Each is a filter on the OurAirports airports collection.
TARGETS = {
    "any": ("any open land airport",
            "type IN ('large_airport','medium_airport','small_airport')",
            "an open land airport of any size: OurAirports type large_airport, medium_airport or small_airport, whether or not OurAirports lists its runways (heliports, seaplane bases, balloonports and closed fields excluded)"),
    "paved": ("paved runway of 1,500 m or more",
              "type IN ('large_airport','medium_airport','small_airport') AND best_surface = 'paved' AND longest_runway_ft >= 4921",
              "an open land airport whose longest open runway is at least 1,500 m (4,921 ft) and paved, from the airports collection's derived best_surface and longest_runway_ft (about the length a regional jet or a C-130 needs; this is a rule of thumb, not a published threshold)"),
    "scheduled": ("scheduled airline service",
                  "scheduled_service AND type <> 'closed'",
                  "an airport OurAirports flags with current scheduled airline service, of any type except closed (so it includes a few heliports and seaplane bases, and is not a subset of the 'any open land airport' set)"),
    "large": ("large airport",
              "type = 'large_airport'",
              "an OurAirports large_airport, defined in the OurAirports map legend as having scheduled major airline service with millions of passengers a year, or a major military base"),
}


def log(msg):
    _log(ID, msg)


def land_cells() -> list[str]:
    z = download(LAND_URL, source_dir(ID) / "ne_50m_land.zip")
    import geopandas as gpd
    with zipfile.ZipFile(z):
        pass
    land = gpd.read_file(f"zip://{z}!ne_50m_land.shp")
    cells: set[str] = set()
    for geom in land.geometry:
        for poly in getattr(geom, "geoms", [geom]):
            try:
                shape = h3.geo_to_h3shape(poly.__geo_interface__)
                cells.update(h3.h3shape_to_cells_experimental(shape, RES, contain="overlap"))
            except Exception:  # noqa: BLE001 - fall back to centre containment
                cells.update(h3.geo_to_cells(poly.__geo_interface__, RES))
    return sorted(cells)


def cell_polygon(c: str):
    pts = [(lng, lat) for lat, lng in h3.cell_to_boundary(c)]
    lons = [p[0] for p in pts]
    if max(lons) - min(lons) <= 180:
        return Polygon(pts)
    # Crosses the antimeridian: build in 0..360, split at 180, shift the east part back.
    shifted = Polygon([(x + 360 if x < 0 else x, y) for x, y in pts])
    west = shifted.intersection(box(0, -90, 180, 90))
    east = shapely.affinity.translate(shifted.intersection(box(180, -90, 360, 90)), xoff=-360)
    return shapely.union(west, east)


def build_parquet() -> dict:
    import duckdb
    OUT.mkdir(parents=True, exist_ok=True)
    if not AIRPORTS.exists():
        raise SystemExit(f"missing {AIRPORTS}; run tools/collections/build_airports.py first")
    con = duckdb.connect()
    con.execute("LOAD spatial")
    cells = land_cells()
    log(f"{len(cells):,} land cells at H3 resolution {RES}")
    lat = np.array([h3.cell_to_latlng(c)[0] for c in cells])
    lng = np.array([h3.cell_to_latlng(c)[1] for c in cells])
    q = np.radians(np.column_stack([lat, lng]))
    df = pd.DataFrame({"h3_cell": cells})
    df["cell_area_km2"] = [round(h3.cell_area(c, unit="km^2"), 1) for c in cells]
    counts = {}
    for key, (_, where, _) in TARGETS.items():
        pts = con.execute(f"""SELECT ident, iata_code, name, ST_Y(geometry) AS lat, ST_X(geometry) AS lon
                              FROM '{AIRPORTS}' WHERE {where}""").df()
        counts[key] = len(pts)
        tree = BallTree(np.radians(pts[["lat", "lon"]].to_numpy()), metric="haversine")
        dist, idx = tree.query(q, k=1)
        df[f"dist_{key}_km"] = np.round(dist[:, 0] * EARTH_R_KM, 1)
        df[f"nearest_{key}_ident"] = pts["ident"].to_numpy()[idx[:, 0]]
        if key == "scheduled":
            df["nearest_scheduled_iata"] = pts["iata_code"].to_numpy()[idx[:, 0]]
            df["nearest_scheduled_name"] = pts["name"].to_numpy()[idx[:, 0]]
        if key == "any":
            for km in (50, 100):
                df[f"airports_within_{km}km"] = tree.query_radius(q, r=km / EARTH_R_KM, count_only=True).astype("int32")
        log(f"{key}: {len(pts):,} target airports")
    geoms = [cell_polygon(c) for c in cells]
    tbl = pa.Table.from_pandas(df, preserve_index=False)
    tbl = tbl.append_column("geometry", pa.array(shapely.to_wkb(geoms), type=pa.binary()))
    tmp = TMP / "unsorted.parquet"
    pq.write_table(tbl, tmp, compression="zstd")
    tmp2 = TMP / "geo.parquet"
    con.execute(f"""COPY (SELECT * EXCLUDE geometry, ST_GeomFromWKB(geometry) AS geometry FROM '{tmp}')
                    TO '{tmp2}' (FORMAT parquet, COMPRESSION zstd)""")
    log("gpio check: " + gpio_sort(tmp2, PARQUET, row_group_size=65536))
    tmp.unlink()
    tmp2.unlink()
    return {"cells": len(cells), "targets": counts}


# Tiles carry the numbers the styles use and one label; idents and names stay in
# the GeoParquet (each string property costs ~30% more archive at this density).
TILE_PROPS = ["dist_any_km", "dist_paved_km", "dist_scheduled_km", "dist_large_km",
              "nearest_scheduled_iata", "airports_within_50km", "airports_within_100km"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Distance to the nearest airport (H3 r5)",
                 description="Great-circle distance from each land H3 cell to the nearest OurAirports airport of four kinds",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="6",
                 extra=["--coverage-fill", "--no-collapse"], memory="2500MB")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


DIST_EDGES = [25, 50, 100, 200, 400, 800]
# Viridis-like, reversed so near = bright: readable on light and dark basemaps.
PALETTES = {
    "scheduled": ["#fde725", "#a0da39", "#4ac16d", "#1fa187", "#277f8e", "#365c8d", "#46327e"],
    "paved": ["#fcfdbf", "#feb078", "#f1605d", "#c43c75", "#832681", "#451077", "#0b0924"],
    "any": ["#f7fcf0", "#ccebc5", "#a8ddb5", "#7bccc4", "#43a2ca", "#0868ac", "#08306b"],
    "large": ["#fff5eb", "#fdd0a2", "#fdae6b", "#fd8d3c", "#e6550d", "#a63603", "#5a1f00"],
}
COUNT_EDGES = [1, 2, 5, 10, 25, 50]
COUNT_COLORS = ["#f0f0f0", "#d4b9da", "#c994c7", "#df65b0", "#e7298a", "#ce1256", "#67001f"]


def fill(layer_id, color, opacity=0.78):
    return {"id": layer_id, "type": "fill", "source": ID, "source-layer": ID,
            "paint": {"fill-color": color, "fill-opacity": opacity, "fill-outline-color": "rgba(0,0,0,0)"}}


def band_text(edges):
    out = [f"under {edges[0]} km"]
    out += [f"{a}-{b} km" for a, b in zip(edges, edges[1:])]
    return ", ".join(out) + f", {edges[-1]} km or more"


STYLES = [
    {"file": "scheduled-service.json", "default": True, "title": "Distance to scheduled airline service",
     "description": f"Yellow cells are close to an airport with scheduled airline service, dark purple ones far from it: {band_text(DIST_EDGES)}."},
    {"file": "paved-runway.json", "default": False, "title": "Distance to a paved runway of 1,500 m or more",
     "description": f"Pale cells are close to an open airport with a paved runway of at least 1,500 m, dark ones far: {band_text(DIST_EDGES)}."},
    {"file": "any-airport.json", "default": False, "title": "Distance to any open land airport",
     "description": f"Pale green cells are close to an open land airport of any size (OurAirports large, medium or small airport), dark blue ones far: {band_text(DIST_EDGES)}."},
    {"file": "large-airport.json", "default": False, "title": "Distance to a large airport",
     "description": f"Pale orange cells are close to an OurAirports large airport, dark brown ones far: {band_text(DIST_EDGES)}."},
    {"file": "airports-within-50km.json", "default": False, "title": "Open land airports within 50 km",
     "description": "How many open land airports (large, medium or small) lie within 50 km of the cell centre: none (grey), 1, 2-4, 5-9, 10-24, 25-49, 50 or more (dark red)."},
]


def write_styles():
    s = {}
    for key, fn, name in [("scheduled", "scheduled-service.json", "Distance to scheduled service"),
                          ("paved", "paved-runway.json", "Distance to a paved 1,500 m runway"),
                          ("any", "any-airport.json", "Distance to any open land airport"),
                          ("large", "large-airport.json", "Distance to a large airport")]:
        pal = PALETTES[key]
        s[fn] = style_doc(ID, PMTILES.name, name, [
            fill("cells", step(f"dist_{key}_km", pal[0], list(zip(DIST_EDGES, pal[1:]))))], ATTRIBUTION)
    s["airports-within-50km.json"] = style_doc(ID, PMTILES.name, "Open land airports within 50 km", [
        fill("cells", step("airports_within_50km", COUNT_COLORS[0], list(zip(COUNT_EDGES, COUNT_COLORS[1:]))))],
        ATTRIBUTION)
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    f = {"n": con.execute(f"SELECT count(*) FROM '{p}'").fetchone()[0]}
    # Area shares exclude Antarctica (cell centre south of 60°S) so the figures speak of inhabited land.
    con.execute("LOAD spatial")
    for key in TARGETS:
        f[f"share_{key}"] = con.execute(f"""
            SELECT 100 * sum(cell_area_km2) FILTER (WHERE dist_{key}_km < 100) / sum(cell_area_km2)
            FROM '{p}' WHERE ST_Y(ST_Centroid(geometry)) > -60""").fetchone()[0]
        f[f"max_{key}"] = con.execute(f"SELECT max(dist_{key}_km) FROM '{p}' WHERE ST_Y(ST_Centroid(geometry)) > -60").fetchone()[0]
    f["area"] = con.execute(f"SELECT sum(cell_area_km2) FROM '{p}'").fetchone()[0]
    f["remote"] = con.execute(f"""SELECT h3_cell, dist_scheduled_km, nearest_scheduled_ident, nearest_scheduled_name
        FROM '{p}' WHERE ST_Y(ST_Centroid(geometry)) > -60 ORDER BY dist_scheduled_km DESC LIMIT 1""").fetchone()
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'").fetchone())
    return f


def columns(info) -> list[dict]:
    cols = [
        {"name": "h3_cell", "type": "string", "description": f"Derived. H3 cell index at resolution {RES} (average area about 253 km², see the [H3 resolution table](https://h3geo.org/docs/core-library/restable/)). A cell is included if it overlaps a Natural Earth 1:50m land polygon."},
        {"name": "cell_area_km2", "type": "float64", "description": "Derived. Area of the cell on the sphere, km² (h3.cell_area)."},
    ]
    for key, (label, where, desc) in TARGETS.items():
        cols.append({"name": f"dist_{key}_km", "type": "float64",
                     "description": f"Derived. Great-circle distance in km from the cell centre to the nearest {desc}. Filter used on the airports collection: `{where}`. Straight-line distance, not travel time."})
        cols.append({"name": f"nearest_{key}_ident", "type": "string",
                     "description": f"Derived. OurAirports ident of that nearest airport ({label}); joins to the airports collection's `ident`."})
        if key == "scheduled":
            cols.append({"name": "nearest_scheduled_iata", "type": "string", "description": "Derived. IATA code of the nearest airport with scheduled service, where it has one."})
            cols.append({"name": "nearest_scheduled_name", "type": "string", "description": "Derived. Name of the nearest airport with scheduled service."})
        if key == "any":
            for km in (50, 100):
                cols.append({"name": f"airports_within_{km}km", "type": "int32",
                             "description": f"Derived. Number of open land airports (large, medium or small) within {km} km of the cell centre."})
    cols.append({"name": "geometry", "type": "geometry", "description": "Derived. The H3 cell boundary as a polygon (OGC:CRS84). Cells that cross the antimeridian are split into a two-part MultiPolygon."})
    cols.append({"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column."})
    return cols


def description(f, info) -> str:
    return (
        "How far every piece of land is from an airport. An [H3](https://h3geo.org/) grid at resolution 5 "
        f"({f['n']:,} cells of about 250 km² each) covers the land, and each cell records the straight-line "
        "distance to the nearest airport of four kinds: any open land airport, one with a paved runway of at "
        "least 1,500 m, one with scheduled airline service, and a large airport, with the ident of that airport "
        "and the count of airports within 50 and 100 km. Computed from the [OurAirports airports]"
        "(../../ourairports/airports/README.md) collection, so it is public domain and inherits that "
        "collection's completeness: a remote strip missing from OurAirports makes its area look farther than it "
        "is. Distances are great-circle, not travel time. Read the [AGENTS.md](AGENTS.md) guide for recipes."
    )


def readme_body(f, info, tiles) -> str:
    targets = "\n".join(
        f"| {label} | {info['targets'][k]:,} | {f[f'share_{k}']:.1f}% | {f[f'max_{k}']:,.0f} km |"
        for k, (label, _, _) in TARGETS.items())
    r = f["remote"]
    return f"""
{description(f, info)}

## What a row is

One H3 resolution {RES} cell that overlaps land in Natural Earth's 1:50m land polygons
({f['area']:,.0f} km² in all, Antarctica included). Distances are measured from the
cell centre with a haversine nearest-neighbour search on a sphere of radius
{EARTH_R_KM} km.

| Nearest… | Airports in the target set | Land within 100 km (excl. Antarctica) | Farthest cell (excl. Antarctica) |
|---|---:|---:|---:|
{targets}

The land cell farthest from scheduled airline service, outside Antarctica, is
`{r[0]}`, {r[1]:,.0f} km from {r[3]} (`{r[2]}`).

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
"""


def agents_md(f, info, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: distance to the nearest airport (H3 r{RES})

{f['n']:,} H3 resolution {RES} land cells as polygons (GeoParquet 1.1, CRS84, bbox column,
Hilbert-sorted). Public domain. Built from the OurAirports airports collection.

Data: `{url}`

## Keys

- `h3_cell`: H3 index (string). Join to any H3-indexed dataset at resolution {RES}, or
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
FROM read_parquet('{url}')
WHERE ST_Y(ST_Centroid(geometry)) > -60;
```

The ten most remote cells from a paved 1,500 m runway, with the airport that is nearest:

```sql
SELECT c.h3_cell, c.dist_paved_km, a.name, a.iso_country
FROM read_parquet('{url}') c
JOIN read_parquet('{ap}') a ON a.ident = c.nearest_paved_ident
ORDER BY c.dist_paved_km DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_airport-access.py`: H3 cells from Natural Earth land with
`h3.h3shape_to_cells_experimental(..., contain="overlap")`, nearest airports with a
scikit-learn `BallTree` (haversine), polygons from `h3.cell_to_boundary`, then
`gpio sort hilbert --add-bbox`. Tiles:

```
{tiles['command']}
```
"""


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--reuse-parquet", action="store_true", help="skip the grid computation if the parquet exists")
    args = ap.parse_args()
    if args.reuse_parquet and PARQUET.exists():
        import duckdb
        con = duckdb.connect()
        info = {"cells": None, "targets": {k: con.execute(
            f"SELECT count(*) FROM '{AIRPORTS}' WHERE {w}").fetchone()[0] for k, (_, w, _) in TARGETS.items()}}
    else:
        info = build_parquet()
    tiles = build_tiles()
    write_styles()
    f = facts()
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Distance to the nearest airport (H3 grid)",
            description=description(f, info),
            keywords=["airports", "accessibility", "remoteness", "H3", "distance", "derived"],
            bbox=f["bbox"], temporal=(None, None) if False else (f"{__import__('oacommon').snapshot_date()}T00:00:00Z", None),
            row_count=f["n"], columns=columns(info), data_path=PARQUET,
            data_title="Distance to nearest airport, H3 r5 land cells, GeoParquet (polygons)",
            pmtiles_path=PMTILES, pmtiles_title="Distance to nearest airport, PMTiles (layer: airport-access)",
            styles=STYLES)
        if attempt == 0:
            run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "0.2"])
    write_readme(ID, readme_body(f, info, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, info, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
