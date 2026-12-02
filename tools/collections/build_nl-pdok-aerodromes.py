#!/usr/bin/env python3
"""Build the `national/nl-pdok-aerodromes` collection end to end.

    python tools/collections/build_nl-pdok-aerodromes.py [--refresh] [--skip-tiles]

Downloads the PDOK INSPIRE Vervoersnetwerken `aerodromearea` items (OGC API Features, Kadaster, filled from TOP10NL)
into sources/nl-pdok/, joins OurAirports by position (the source has no airport code) and writes

  staging/publish/national/nl-pdok-aerodromes/nl-pdok-aerodromes.{parquet,pmtiles}
  catalog/national/nl-pdok-aerodromes/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, entry, gpio_sort, log as _log, match, publish_dir,
    source_dir, step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "nl-pdok-aerodromes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
API = "https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1"
ITEMS = f"{API}/collections/aerodromearea/items?f=json&limit=1000"
ATTRIBUTION = "Kadaster, BRT TOP10NL via PDOK (Public Domain Mark 1.0)"
WINDOW = "3.2,50.7,7.3,53.6"
NODOC = "PDOK documents no meaning beyond the field name."


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("local_id", "int64", "Source column `local_id`. Local identifier of the object within its `namespace` (INSPIRE-style identifier). " + NODOC),
    ("namespace", "string", "Source column `namespace`. Identifier namespace; here always 'nl-top10nl-tn' (read as: TOP10NL transport network). " + NODOC),
    ("geographical_name", "string", "Source column `geographical_name`. Name of the aerodrome, e.g. 'Schiphol'. Two places can be joined with '|', as in 'Kempen|Budel'. " + NODOC),
    ("begin_lifespan_version", "timestamp", "Source column `begin_lifespan_version`. INSPIRE attribute for the date and time from which this version of the object exists in the data set; here always the first of a month. " + NODOC),
    ("edition_year", "string", "Derived. Calendar year of `begin_lifespan_version`, as text."),
    ("area_ha", "float64", "Derived. Polygon area in hectares on a local equirectangular projection (error well under 1 %)."),
    ("point_lon", "float64", "Derived. Longitude of a point guaranteed to lie on the polygon (shapely `representative_point`)."),
    ("point_lat", "float64", "Derived. Latitude of the same point."),
    ("ourairports_id", "int64", "Derived. `id` of the matched OurAirports airport, or null. The source has no code, so: an OurAirports land-airport or closed point inside the polygon, else the nearest within 5 km; the larger OurAirports type wins ties, and an OurAirports row is used once."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports airport."),
    ("ourairports_name", "string", "Derived. `name` of the matched OurAirports airport, for checking the match by eye."),
    ("ourairports_match", "string", "Derived. 'inside polygon' or 'nearest within 5 km', or null."),
    ("ourairports_distance_m", "float64", "Derived. Distance in metres from the matched OurAirports point to the polygon (0 when inside)."),
    ("ourairports_type", "string", "Derived. OurAirports `type` of the matched airport."),
]


def build_parquet() -> dict:
    import duckdb
    import geopandas as gpd
    import pandas as pd

    OUT.mkdir(parents=True, exist_ok=True)
    f = download(ITEMS, source_dir(ID) / "aerodromearea.geojson", force=ARGS.refresh)
    raw = json.loads(f.read_text())
    if any(l.get("rel") == "next" for l in raw.get("links", [])):
        raise SystemExit("more than 1000 features: add paging")
    g = gpd.read_file(f)
    g = g.set_crs(4326, allow_override=True)
    log(f"read {len(g)} features")
    g["begin_lifespan_version"] = pd.to_datetime(g["begin_lifespan_version"], utc=True).dt.tz_convert(None)
    g["area_ha"] = [round(eunat.local_metrics(x)[0] / 10_000, 2) for x in g.geometry]
    pts = g.geometry.representative_point()
    g["point_lon"], g["point_lat"] = pts.x.round(6), pts.y.round(6)
    oa_df = eunat.load_oa()
    m = eunat.match_oa(g, oa_df, icao_col=None, iata_col=None,
                       compat=lambda row, t: t in ("large_airport", "medium_airport", "small_airport", "closed"))
    g = g.join(m)
    g["ourairports_type"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_type)))
    g["ourairports_name"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_name)))
    g["ourairports_id"] = g["ourairports_id"].astype("Int64")
    tmp = TMP / "stage.parquet"
    g.to_parquet(tmp, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    derived = {"edition_year": "CAST(year(begin_lifespan_version) AS VARCHAR)"}
    sel = ", ".join(derived.get(c, f'"{c}"') + f' AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(geometry) AS geometry FROM read_parquet('{tmp}')) TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    tmp.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])
    return {}


TILE_PROPS = ["local_id", "geographical_name", "edition_year", "area_ha", "ourairports_id", "ourairports_ident",
              "ourairports_match", "ourairports_type"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="PDOK aerodrome areas",
                 description="Dutch aerodrome area polygons from PDOK INSPIRE Vervoersnetwerken (Kadaster TOP10NL)",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14", extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


TYPE_COLORS = [("large_airport", "#b2182b"), ("medium_airport", "#ef8a62"), ("small_airport", "#2166ac"), ("closed", "#9e9e9e")]
YEAR_COLORS = [("2021", "#c7e9b4"), ("2023", "#7fcdbb"), ("2024", "#41b6c4"), ("2025", "#225ea8")]
AREA_BANDS = [(50, "#fde0c5"), (100, "#facba6"), (200, "#f59e72"), (400, "#e8604b"), (1000, "#c0303f")]
OA_COLORS = [("inside polygon", "#2166ac"), ("nearest within 5 km", "#ef8a62")]

STYLES = [
    {"file": "ourairports-type.json", "default": True, "title": "Type of the matched OurAirports airport",
     "description": "Colour is the OurAirports type of the airport each polygon was matched to by position: red large, orange medium, blue small, grey closed. Unmatched polygons are pale grey. PDOK itself gives no type."},
    {"file": "area.json", "default": False, "title": "Polygon area (hectares)",
     "description": "Light-to-dark red steps by polygon area: under 50 ha, 50-99, 100-199, 200-399, 400-999 and 1,000 ha or more."},
    {"file": "edition-year.json", "default": False, "title": "Year of the object's current version",
     "description": "Colour by the year of `begin_lifespan_version`: pale green 2021, teal 2023, cyan 2024, dark blue 2025."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Blue polygons contain an OurAirports airport point, orange ones were matched to the nearest within 5 km; grey ones have no counterpart."},
]


def write_styles() -> None:
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    has_t = ["has", "ourairports_type"]
    s = {}
    s["ourairports-type.json"] = doc("Dutch aerodrome areas by OurAirports type", [
        *P(ID, match("ourairports_type", TYPE_COLORS), layer_id="type", flt=has_t, opacity=0.85),
        *P(ID, "#d0d0d0", layer_id="unmatched", flt=["!", has_t], opacity=0.8)])
    s["area.json"] = doc("Dutch aerodrome areas by size", P(ID, step("area_ha", "#fff5eb", AREA_BANDS), layer_id="area", opacity=0.85))
    s["edition-year.json"] = doc("Dutch aerodrome areas by version year", P(ID, match("edition_year", YEAR_COLORS), layer_id="year", opacity=0.85))
    has_m = ["has", "ourairports_match"]
    s["ourairports-match.json"] = doc("Dutch aerodrome areas matched to OurAirports", [
        *P(ID, "#d0d0d0", layer_id="unmatched", flt=["!", has_m], opacity=0.8),
        *P(ID, match("ourairports_match", OA_COLORS), layer_id="matched", flt=has_m, opacity=0.85)])
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    f = {"n": rows(f"SELECT count(*) FROM '{p}'")[0][0], "geom": rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]}
    f["oa"] = rows(f"SELECT count(ourairports_id) FROM '{p}'")[0][0]
    f["by_match"] = dict(rows(f"SELECT coalesce(ourairports_match,'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["pairs"] = rows(f"SELECT geographical_name, ourairports_name, ourairports_ident, ourairports_type, ourairports_match, round(ourairports_distance_m) FROM '{p}' ORDER BY 1")
    f["area"] = rows(f"SELECT min(area_ha), max(area_ha), round(median(area_ha),1) FROM '{p}'")[0]
    f["years"] = dict(rows(f"SELECT edition_year, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1"))
    f["t"] = rows(f"SELECT min(begin_lifespan_version), max(begin_lifespan_version) FROM '{p}'")[0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    return f


def oa_nl_counts() -> tuple[int, int]:
    import oacommon as oa
    con = oa.connect()
    return con.execute("""SELECT count(*) FILTER (WHERE type IN ('large_airport','medium_airport','small_airport')),
                          count(*) FILTER (WHERE type='heliport') FROM airports_raw WHERE iso_country='NL'""").fetchone()


def description(f) -> str:
    return (f"{f['n']:,} aerodrome-area polygons of the Netherlands from PDOK's INSPIRE 'Vervoersnetwerken' (transport networks) service, "
            f"which Kadaster fills from TOP10NL, part of the national topographic register (BRT). Each row has only a name, an identifier and a "
            f"version date, so airports are matched to OurAirports by position. It covers the larger Dutch airports and military airbases only. "
            f"Public Domain Mark 1.0: no known copyright restrictions, no attribution duty.")


def readme_body(f, tiles) -> str:
    land, heli = oa_nl_counts()
    pairs = "\n".join(f"| {a} | {b or ''} | {c or ''} | {d or ''} | {e or ''} | {'' if g is None else int(g)} |" for a, b, c, d, e, g in f["pairs"])
    return f"""
{description(f)}

Source: [PDOK OGC API collection `aerodromearea`]({API}/collections/aerodromearea) (EPSG:4326 as served; the service's storage CRS is EPSG:4258).
The service describes itself as 'INSPIRE transportnetwerken, geharmoniseerd, gevuld met relevante objecten uit TOP10NL (onderdeel van de
Basisregistreatie Topografie BRT), geproduceerd en beheerd door het Kadaster', and its landing page links the licence 'Public Domain Mark 1.0'.

## What a row is

One row per `aerodromearea` object: a polygon with `geographical_name`, `local_id`, `namespace` and `begin_lifespan_version`. {f['n']:,} rows,
{f['geom']:,} with geometry, {f['n']:,} in the tiles. The areas range from {f['area'][0]:,.1f} to {f['area'][1]:,.1f} ha (median {f['area'][2]:,.1f}). The version dates
({f['t'][0]:%Y-%m-%d} to {f['t'][1]:%Y-%m-%d}) are all first-of-month; the count by year is
{', '.join(f'{k}: {v}' for k, v in f['years'].items())}.

The collection description says an Aerodromearea is 'een luchthaven op een groter vliegveld dat ingericht is op de aankomst en het vertrek van passagiers
en goederen' (the part of a larger airfield set up for arrival and departure of passengers and goods). Whether every polygon is the whole airfield or only
that part is not documented; the match table below lets you judge by the areas.

## Coverage and completeness

OurAirports lists {land:,} land airports (plus closed fields) and {heli:,} heliports in the Netherlands; this layer has {f['n']:,} polygons, so it is a selection of
the larger airfields. PDOK does not state its selection rule. There is no ICAO or IATA code.

## Join to OurAirports

Derived by this catalog: the OurAirports land-airport or closed point inside the polygon, else the nearest within 5 km, best pair first, each OurAirports row once.
**{f['oa']:,} of {f['n']:,} polygons ({eunat.pct(f['oa'], f['n'])}) match.** Check each pair by name:

| `geographical_name` | OurAirports name | ident | type | rule | metres |
|---|---|---|---|---|---:|
{pairs}

## Fixing the data

Report errors to Kadaster, the producer, through [PDOK]({API}/). Do not file data corrections against this mirror.

## Further reading

- [PDOK Vervoersnetwerken landing page]({API}/) and [collection]({API}/collections/aerodromearea)
- [Public Domain Mark 1.0](https://creativecommons.org/publicdomain/mark/1.0/deed.nl)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 7
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: PDOK aerodrome areas (Netherlands)

Polygons, one per `aerodromearea` object ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled). GeoParquet 1.1, WKB polygon in OGC:CRS84
(the service delivered EPSG:4326), a `bbox` covering column, Hilbert-sorted, zstd. Public Domain Mark 1.0.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `local_id` | Source identifier within `namespace`; unique here. |
| `ourairports_id` | Derived position join to `ourairports/airports` (`id`); {f['oa']:,} rows. No code join exists: the source has none. |

## Quirks a query will hit

- Names can combine two places with '|' (for example `Kempen|Budel`).
- Only {f['n']:,} features: a selection of larger airfields, not all Dutch aerodromes.
- Polygon semantics (whole airfield or terminal area) are not documented by PDOK.

## Recipes (tested against this release)

Largest areas with their OurAirports match:

```sql
SELECT geographical_name, area_ha, ourairports_ident, ourairports_name
FROM read_parquet('{url}')
ORDER BY area_ha DESC LIMIT 10;
```

Polygons with no OurAirports match (none in this release, so the query returns no rows):

<!-- empty-ok -->
```sql
SELECT geographical_name, area_ha FROM read_parquet('{url}') WHERE ourairports_id IS NULL;
```

## How this file was built

`tools/collections/build_nl-pdok-aerodromes.py` downloads `{ITEMS}` with `aircommon.download` (the service returns all features in one page and the
builder stops if a `next` link appears), computes area and a representative point, joins OurAirports by position (`tools/eunat.py: match_oa`),
then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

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
    tiles = build_tiles() if not ARGS.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 14}
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Polygon (WKB, OGC:CRS84) as served by PDOK in EPSG:4326."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Aerodrome areas of the Netherlands (PDOK / Kadaster)", description=description(f),
        keywords=["airports", "aerodromes", "Netherlands", "PDOK", "Kadaster", "TOP10NL", "INSPIRE", "polygons"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{f['t'][0]:%Y-%m-%d}T00:00:00Z", f"{f['t'][1]:%Y-%m-%d}T00:00:00Z"), row_count=f["n"],
        data_title="PDOK aerodrome areas, GeoParquet (polygons)", pmtiles_title=f"PDOK aerodrome areas, PMTiles (layer: {ID})",
        window=WINDOW, marker=14, extra_fields={"airports:source_edition": entry(ID)["cycle"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
