#!/usr/bin/env python3
"""Build the `national/ch-foca-aerodromes` collection end to end.

    python tools/collections/build_ch-foca-aerodromes.py [--refresh] [--skip-tiles]

Downloads FOCA's GeoPackage from geo.admin.ch into sources/ch-foca/, reprojects EPSG:2056 to
CRS84, derives type classes from the English type text, joins OurAirports and writes

  staging/publish/national/ch-foca-aerodromes/ch-foca-aerodromes.{parquet,pmtiles}
  catalog/national/ch-foca-aerodromes/{collection.json,README.md,AGENTS.md,styles/*.json}

FOCA documents no attribute meanings (see the dossier, section 5): every description says
what is observed in the data and marks derived columns as such.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, entry, gpio_sort, log as _log, match, publish_dir,
    source_dir, step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "ch-foca-aerodromes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
GPKG_URL = "https://data.geo.admin.ch/ch.bazl.flugplaetze-heliports/flugplaetze-heliports/flugplaetze-heliports_2056.gpkg"
PAGE = "https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze"
ATTRIBUTION = "Federal Office of Civil Aviation FOCA (BAZL), Civil and military aerodromes"
WINDOW = "5.8,45.7,10.6,47.9"
NODOC = "FOCA publishes no data dictionary for this layer; the meaning is read from the values."


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("icao", "string", "Source column `ICAO`. Four-letter location code, filled for every row and unique. Includes private fields and heliports, which OurAirports often lists under other codes. " + NODOC),
    ("name", "string", "Source column `NAME`. Name of the aerodrome or heliport. " + NODOC),
    ("type_d", "string", "Source column `TYPE_D`. Type in German. " + NODOC),
    ("type_f", "string", "Source column `TYPE_F`. Type in French. " + NODOC),
    ("type_i", "string", "Source column `TYPE_I`. Type in Italian. " + NODOC),
    ("type_e", "string", "Source column `TYPE_E`. Type in English, e.g. 'Airfield (private); Paved runway'. A category, then after a semicolon a runway surface where one is given. " + NODOC),
    ("location", "string", "Source column `LOCATION`. Place name associated with the aerodrome. " + NODOC),
    ("canton", "string", "Source column `CANTON`. Two-letter canton abbreviation. " + NODOC),
    ("elevation", "float64", "Source column `ELEVATION`. Elevation; null for some rows. The unit is not documented; values (197 to 2,230) read as metres above sea level. " + NODOC),
    ("arp_east", "float64", "Source column `ARP_EAST`. Easting in the Swiss LV95 grid (EPSG:2056); the name suggests the aerodrome reference point. " + NODOC),
    ("arp_north", "float64", "Source column `ARP_NORTH`. Northing in LV95 (EPSG:2056). " + NODOC),
    ("type_class", "string", "Derived. The part of `type_e` before the first semicolon: Heliport, 'Airfield (private)', 'Aerodrome, available for public use', Military, 'Civil and military, joint', 'Civil and military, joint, available for public use' or Wateraerodrome."),
    ("runway_surface", "string", "Derived. 'Paved' or 'Unpaved' from the text after the semicolon in `type_e` ('Paved runway', 'Unpaved runway'); 'Not stated' where there is none (heliports, public-use aerodromes)."),
    ("access", "string", "Derived from `type_e` wording: 'Available for public use' (text contains 'available for public use'), 'Private' ('private'), 'Military' (starts with 'Military'), 'Civil and military (joint)', or 'Not stated' (heliports and water aerodromes)."),
    ("is_heliport", "boolean", "Derived. True where `type_e` is 'Heliport'."),
    ("point_lon", "float64", "Derived. Longitude (CRS84) of the point, from the layer's EPSG:2056 geometry."),
    ("point_lat", "float64", "Derived. Latitude (CRS84) of the point."),
    ("ourairports_id", "int64", "Derived. `id` of the matched OurAirports airport, or null. Rule: `icao` equals the OurAirports ident, icao_code or gps_code; else an OurAirports point of a compatible type (heliport with heliport, anything else with non-heliports) within 150 m; else the nearest compatible point within 5 km. An OurAirports row is used once by the position rules."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports airport."),
    ("ourairports_match", "string", "Derived. Which rule matched: 'icao code', 'within 150 m', 'nearest within 5 km', or null."),
    ("ourairports_distance_m", "float64", "Derived. Distance in metres from the matched OurAirports point (for code matches, how far the two sources put the same code apart)."),
    ("ourairports_type", "string", "Derived. OurAirports `type` of the matched airport."),
]


def build_parquet() -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    gpkg = download(GPKG_URL, source_dir(ID) / "flugplaetze-heliports_2056.gpkg", force=ARGS.refresh)
    g = gpd.read_file(gpkg)
    log(f"read {len(g)} rows, crs {g.crs.to_epsg()}")
    g = g.rename(columns=str.lower).to_crs(4326)
    g["point_lon"] = g.geometry.x.round(6)
    g["point_lat"] = g.geometry.y.round(6)
    oa_df = eunat.load_oa()
    m = eunat.match_oa(g, oa_df, icao_col="icao", iata_col=None,
                       compat=lambda row, t: t == "closed" or (t == "heliport") == (row.type_e == "Heliport"))
    g = g.join(m)
    g["ourairports_type"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_type)))
    g["ourairports_id"] = g["ourairports_id"].astype("Int64")
    tmp = TMP / "stage.parquet"
    g.to_parquet(tmp, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    derived = {
        "type_class": "trim(split_part(type_e, ';', 1))",
        "runway_surface": ("CASE WHEN type_e ILIKE '%unpaved runway%' THEN 'Unpaved' WHEN type_e ILIKE '%paved runway%' THEN 'Paved' ELSE 'Not stated' END"),
        "access": ("CASE WHEN type_e ILIKE '%available for public use%' THEN 'Available for public use' "
                   "WHEN type_e ILIKE '%private%' THEN 'Private' WHEN type_e ILIKE 'Military%' THEN 'Military' "
                   "WHEN type_e ILIKE 'Civil and military%' THEN 'Civil and military (joint)' ELSE 'Not stated' END"),
        "is_heliport": "type_e = 'Heliport'",
    }
    sel = ", ".join(derived.get(c, f'"{c}"') + f' AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(geometry) AS geometry FROM read_parquet('{tmp}')) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    tmp.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])
    return {}


TILE_PROPS = ["icao", "name", "type_e", "type_class", "runway_surface", "access", "canton", "location",
              "elevation", "ourairports_id", "ourairports_match"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="FOCA civil and military aerodromes",
                 description="Swiss aerodromes and heliports from FOCA (BAZL)", attribution=ATTRIBUTION,
                 include=TILE_PROPS, max_zoom="10", extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


TYPE_COLORS = [("Heliport", "#7b3294"), ("Airfield (private)", "#2166ac"), ("Aerodrome, available for public use", "#d6604d"),
               ("Military", "#4d4d4d"), ("Civil and military, joint", "#e08a00"),
               ("Civil and military, joint, available for public use", "#b8860b"), ("Wateraerodrome", "#1b9e77")]
SURFACE_COLORS = [("Paved", "#3d3d8f"), ("Unpaved", "#8c6d31"), ("Not stated", "#c8c8c8")]
ACCESS_COLORS = [("Available for public use", "#c0392b"), ("Private", "#2e86c1"), ("Military", "#4d4d4d"),
                 ("Civil and military (joint)", "#e08a00"), ("Not stated", "#c8c8c8")]
ELEV_BANDS = [(400, "#c7e9c0"), (600, "#a1d99b"), (900, "#d9c38c"), (1300, "#b5835a"), (1800, "#8c510a")]
OA_COLORS = [("icao code", "#1b7837"), ("within 150 m", "#67a9cf"), ("nearest within 5 km", "#ef8a62")]

STYLES = [
    {"file": "type.json", "default": True, "title": "Type of aerodrome",
     "description": "FOCA's English type: purple heliports, blue private airfields, red aerodromes available for public use, dark grey military, orange civil-military joint, dark gold joint and public, green water aerodrome."},
    {"file": "runway-surface.json", "default": False, "title": "Runway surface",
     "description": "Indigo aerodromes have a paved runway, brown an unpaved one; grey rows state no surface (heliports and public-use aerodromes)."},
    {"file": "access.json", "default": False, "title": "Public, private or military",
     "description": "Red aerodromes are available for public use, blue are private, dark grey military, orange civil-military joint; grey rows (heliports, water aerodrome) say nothing about access."},
    {"file": "elevation.json", "default": False, "title": "Elevation (metres, unit undocumented)",
     "description": "Green-to-brown steps by `elevation`: below 400, 400-599, 600-899, 900-1,299, 1,300-1,799 and 1,800 or more. Rows with no elevation are grey."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Green where the FOCA ICAO code is also an OurAirports code, light blue matched by position within 150 m, orange nearest within 5 km; grey rows have no OurAirports counterpart."},
]


def circle(layer_id, color, flt=None, radius=None):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-opacity": 0.9,
                       "circle-radius": radius or ["interpolate", ["linear"], ["zoom"], 5, 3, 9, 6, 13, 9]}}
    if flt:
        layer["filter"] = flt
    return layer


def write_styles() -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    s = {}
    s["type.json"] = doc("Swiss aerodromes by type", [circle("type", match("type_class", TYPE_COLORS))])
    s["runway-surface.json"] = doc("Swiss aerodromes by runway surface", [circle("surface", match("runway_surface", SURFACE_COLORS))])
    s["access.json"] = doc("Swiss aerodromes by access", [circle("access", match("access", ACCESS_COLORS))])
    has_e = ["has", "elevation"]
    s["elevation.json"] = doc("Swiss aerodromes by elevation", [
        circle("no-elevation", "#c8c8c8", flt=["!", has_e]),
        circle("elevation", step("elevation", "#4eb3d3", [(0, "#e5f5e0")] + ELEV_BANDS), flt=has_e)])
    has_m = ["has", "ourairports_match"]
    s["ourairports-match.json"] = doc("Swiss aerodromes matched to OurAirports", [
        circle("unmatched", "#c8c8c8", flt=["!", has_m]),
        circle("matched", match("ourairports_match", OA_COLORS), flt=has_m)])
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    vc = lambda c: dict(rows(f"SELECT coalesce(CAST({c} AS VARCHAR),'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f = {"n": rows(f"SELECT count(*) FROM '{p}'")[0][0], "geom": rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]}
    for c in ("type_e", "type_class", "runway_surface", "access", "ourairports_match", "canton"):
        f[c] = vc(c)
    f["elev"] = rows(f"SELECT count(elevation) FROM '{p}'")[0][0]
    f["elev_range"] = rows(f"SELECT min(elevation), max(elevation) FROM '{p}'")[0]
    f["oa"] = rows(f"SELECT count(ourairports_id) FROM '{p}'")[0][0]
    f["oa_code"] = rows(f"SELECT count(*) FROM '{p}' WHERE ourairports_match = 'icao code'")[0][0]
    f["unmatched"] = rows(f"SELECT icao, name, type_class FROM '{p}' WHERE ourairports_id IS NULL ORDER BY icao")
    f["far"] = rows(f"SELECT icao, name, round(ourairports_distance_m/1000,1) FROM '{p}' WHERE ourairports_match='icao code' AND ourairports_distance_m > 2000 ORDER BY 3 DESC")
    f["heli"] = rows(f"SELECT count(*) FROM '{p}' WHERE is_heliport")[0][0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    return f


def description(f) -> str:
    return (f"The {f['n']:,} aerodromes and heliports of Switzerland in the Federal Office of Civil Aviation's (FOCA, BAZL) layer "
            f"'Civil and military aerodromes', as points. FOCA classifies each in four languages (public-use aerodrome, private airfield, "
            f"military, joint civil-military, water aerodrome, heliport) and, for airfields, says whether the runway is paved. "
            f"This catalog adds English-derived classes for type, surface and access, and a join to OurAirports. FOCA states that "
            f"the layer is not an official aeronautical data publication. Open use, source must be provided.")


def readme_body(f, tiles) -> str:
    T = eunat.md_table
    te = T(list(f["type_e"].items()), ("`type_e`", "Rows"))
    mm = T(list(f["ourairports_match"].items()), ("`ourairports_match`", "Rows"))
    un = "; ".join(f"{a} {b} ({c})" for a, b, c in f["unmatched"]) or "none"
    far = "; ".join(f"{a} {b}: {c} km" for a, b, c in f["far"]) or "none"
    return f"""
{description(f)}

Source: FOCA's GeoPackage `flugplaetze-heliports_2056.gpkg` on [geo.admin.ch]({GPKG_URL}) (layer in EPSG:2056 / LV95), listed on
[opendata.swiss]({PAGE}). The release line below gives the date the producer's STAC record shows.

## What a row is

One row per aerodrome or heliport. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the tiles. `icao` is filled and unique on every row.
FOCA's description says the 'official list of aerodromes and heliports authorized by the FOCA has been published under point AD 1.3 of the Swiss
Aeronautical Information Publication (AIP)' and 'This is not an official aeronautical data publication. The information provided does not necessarily
reflect the latest operational data.' For operations use the AIP.

{te}

`type_class`, `runway_surface` and `access` are derived by this catalog by splitting and matching the English `type_e` text; FOCA documents no code
list or data dictionary, so these readings are of the wording only. The layer has no elevation unit documented: the
{f['elev']:,} filled values run {f['elev_range'][0]:,.0f} to {f['elev_range'][1]:,.0f}, which reads as metres.

## Coverage and completeness

- {f['heli']:,} of {f['n']:,} rows are heliports; `canton` covers {len(f['canton'])} values.
- The layer lists FOCA-recognised sites only, which is far fewer than OurAirports' Swiss records (private landing sites, mountain landing areas and many heliports are in OurAirports but not here).

## Join to OurAirports

Derived by this catalog: `icao` equal to an OurAirports `ident`, `icao_code` or `gps_code`; else a compatible-type point within 150 m; else the nearest
compatible point within 5 km. **{f['oa']:,} of {f['n']:,} rows ({eunat.pct(f['oa'], f['n'])}) match**, {f['oa_code']:,} by code.

{mm}

Unmatched: {un}. Code matches more than 2 km apart: {far}.

## Fixing the data

Report errors to FOCA, the producer ([FOCA page]({PAGE})). Do not file data corrections against this mirror.

## Further reading

- [Dataset on opendata.swiss]({PAGE}) and [terms of use](https://opendata.swiss/en/terms-of-use/)
- [FOCA page on civil and military aerodromes](https://www.bazl.admin.ch/de/zivile-und-militaerische-flugplaetze) (German)
- [geo.admin.ch STAC collection](https://data.geo.admin.ch/api/stac/v1/collections/ch.bazl.flugplaetze-heliports)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 5
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: FOCA aerodromes (Switzerland)

Points, one per aerodrome or heliport ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled). GeoParquet 1.1, WKB point in OGC:CRS84,
reprojected from the source's EPSG:2056 (LV95) because tiles and most readers need lon/lat; the original LV95 coordinates are kept in
`arp_east`, `arp_north`. Licence: opendata.swiss 'Open use. Must provide the source.'

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `icao` | Unique, always filled; also for private fields and heliports. Join to OurAirports `ident` or `gps_code` (not always present there). |
| `ourairports_id` | Derived join to `ourairports/airports` (`id`); {f['oa']:,} rows. |

## Quirks a query will hit

- Types are free-text categories in four languages; `type_class`, `runway_surface` and `access` are this catalog's readings of `type_e`.
- No documented dictionary: `elevation` has no stated unit.
- `canton` is a two-letter code; names with a space in `location` are as published.
- The layer is not an official aeronautical publication.

## Recipes (tested against this release)

Count by type and surface:

```sql
SELECT type_class, runway_surface, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

Aerodromes within 50 km of Zurich (DuckDB spatial; `ST_Distance_Sphere` takes latitude first):

```sql
INSTALL spatial; LOAD spatial;
SELECT icao, name, type_class,
       round(ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(47.37, 8.54)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 7.8 AND 9.3 AND bbox.ymin BETWEEN 46.9 AND 47.8
  AND ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(47.37, 8.54)) < 50000
ORDER BY km;
```

Rows with no OurAirports counterpart:

```sql
SELECT icao, name, type_e FROM read_parquet('{url}') WHERE ourairports_id IS NULL ORDER BY icao;
```

## How this file was built

`tools/collections/build_ch-foca-aerodromes.py` downloads the GeoPackage with `aircommon.download`, reads it with geopandas, lower-cases the
column names, reprojects to EPSG:4326, joins OurAirports (`tools/eunat.py: match_oa`), derives the classes in SQL, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    build_parquet()
    tiles = build_tiles() if not ARGS.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10}
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84), the source EPSG:2056 point reprojected."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Aerodromes of Switzerland (FOCA)", description=description(f),
        keywords=["airports", "aerodromes", "heliports", "Switzerland", "FOCA", "BAZL", "ICAO", "opendata.swiss"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=("2026-03-19T00:00:00Z", "2026-03-19T00:00:00Z"), row_count=f["n"],
        data_title="FOCA aerodromes, GeoParquet (points)", pmtiles_title=f"FOCA aerodromes, PMTiles (layer: {ID})",
        window=WINDOW, marker=14,
        extra_fields={"airports:source_edition": entry(ID)["cycle"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
