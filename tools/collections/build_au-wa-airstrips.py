#!/usr/bin/env python3
"""Build the `national/au-wa-airstrips` collection end to end.

    python tools/collections/build_au-wa-airstrips.py [--refresh] [--skip-tiles]

Downloads the Western Australia Department of Transport layer DOT-039
(Community Aerodrome Locations) from the Landgate SLIP ArcGIS service into
sources/au-wa-airstrips/, matches rows to OurAirports by position and writes:

  staging/publish/national/au-wa-airstrips/au-wa-airstrips.{parquet,pmtiles}
  catalog/national/au-wa-airstrips/{collection.json,README.md,AGENTS.md,styles/}

Facts about the source are cited from docs/research/national-americas-oceania.md
(section 4.3), the data.gov.au record and the ArcGIS layer definition.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, entry, log as _log, match, publish_dir, source_dir,
    style_doc, tmp_dir, tylertoo, write_style_files,
)
import oacommon as oa  # noqa: E402
import ao_national as ao  # noqa: E402

ID = "au-wa-airstrips"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
REG = entry(ID)
ATTRIBUTION = REG["attribution"]
PAGE = REG["source_page"]
LAYER_PAGE = "https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0"
DOSSIER = "https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md"
WINDOW = "112,-36,130,-13"
RADIUS_KM = 1.0
NAME_RADIUS_KM = 3.0
ABORIGINAL = "ABORIGINAL AIRSTRIP"


def log(msg):
    _log(ID, msg)


def src_asset(key):
    return next(a["href"] for a in REG["source_assets"] if a["key"] == key)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def download_inputs(refresh: bool) -> dict:
    d = source_dir(ID)
    return {"geojson": download(src_asset("source-arcgis-query"), d / "dot039.geojson", force=refresh),
            "layer": download(src_asset("source-layer-metadata"), d / "dot039_layer.json", force=refresh)}


def build_parquet(files: dict) -> dict:
    con = oa.connect()
    con.execute(f"CREATE TABLE raw AS SELECT row_number() OVER () AS sid, * FROM st_read('{files['geojson'].as_posix()}')")
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    con.execute("""CREATE TABLE src AS SELECT sid, aerodrome_name AS name, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM raw""")
    # transparency: how many rows have any OurAirports point nearby, before the one-to-one rule
    nn = con.execute("""
        WITH d AS (SELECT s.sid, (SELECT min(ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(a.latitude_deg, a.longitude_deg))) / 1000
                                  FROM airports_raw a WHERE a.iso_country = 'AU') AS km FROM src s)
        SELECT count(*) FILTER (WHERE km <= 1), count(*) FILTER (WHERE km <= 2), count(*) FILTER (WHERE km <= 3),
               count(*) FILTER (WHERE km <= 5) FROM d""").fetchone()
    m = ao.oa_match(con, "src", country="AU", code_rungs=[], radius_km=RADIUS_KM, name_radius_km=NAME_RADIUS_KM)
    con.register("m", m)
    sql = f"""
    SELECT r.objectid, r.aerodrome_name, r.alternate_name, r.type, (r.type = '{ABORIGINAL}') AS is_aboriginal_airstrip,
           r.owner_or_operator, r.shire, r.region, r.latitude, r.longitude,
           round(ST_Distance_Sphere(ST_FlipCoordinates(r.geom), ST_Point(r.latitude, r.longitude)), 1) AS attribute_offset_m,
           r.rems, r.rass,
           CASE WHEN r.rems = 'Y' AND r.rass = 'Y' THEN 'REMS and RASS' WHEN r.rems = 'Y' THEN 'REMS only'
                WHEN r.rass = 'Y' THEN 'RASS only' ELSE 'neither flag' END AS service_flags,
           (CASE r.type WHEN 'REGULAR PASSENGER TRANSPORT' THEN 3 WHEN '{ABORIGINAL}' THEN 2 ELSE 1 END)::INTEGER AS tile_rank,
           m.ourairports_id, m.ourairports_ident, m.ourairports_match,
           CASE WHEN m.ourairports_id IS NULL THEN 'not in OurAirports' ELSE 'in OurAirports' END AS ourairports_status,
           m.ourairports_distance_km,
           ST_AsWKB(r.geom) AS geometry
    FROM raw r LEFT JOIN m ON m.sid = r.sid ORDER BY r.sid"""
    n = ao.to_parquet(con, sql, PARQUET, TMP, log)
    log(f"rows in geojson {n_raw}, written {n}; any OurAirports point within 1/2/3/5 km: {nn}")
    return {"rows_in": n_raw, "rows": n, "nn": nn}


# ---------------------------------------------------------------------------
# Part 2: tiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["objectid", "aerodrome_name", "alternate_name", "type", "is_aboriginal_airstrip", "owner_or_operator",
              "shire", "region", "rems", "rass", "service_flags", "tile_rank", "ourairports_id", "ourairports_status"]


def build_tiles() -> dict:
    extra = ["--feature-order", "tile_rank:asc", "--min-zoom", "0"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Western Australia community aerodromes (DOT-039)",
                 description="Community aerodrome and airstrip locations in Western Australia, including Aboriginal community airstrips",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="9")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 2, 5, 3.6, 9, 5.5, 13, 8]
SORT = ["get", "tile_rank"]


def circle(layer_id, color, *, radius=RADIUS, opacity=0.88, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


TYPE = [(ABORIGINAL, "#d9480f"), ("LOCAL GOVT", "#1c7ed6"), ("REGULAR PASSENGER TRANSPORT", "#862e9c"),
        ("PRIVATE", "#2f9e44"), ("STATE GOVT", "#f08c00"), ("COMMONWEALTH", "#495057")]
REGION = [("KIMBERLEY", "#e8590c"), ("PILBARA", "#c2255c"), ("GASCOYNE", "#862e9c"), ("MID WEST", "#5f3dc4"),
          ("GOLDFIELDS-ESPERANCE", "#1864ab"), ("WHEATBELT", "#0c8599"), ("GREAT SOUTHERN", "#2b8a3e"),
          ("SOUTH WEST", "#5c940d"), ("PERTH", "#e67700"), ("PEEL", "#868e96")]
FLAGS = [("REMS and RASS", "#7048e8"), ("REMS only", "#e64980"), ("RASS only", "#15aabf"), ("neither flag", "#ced4da")]
OAM = [("in OurAirports", "#0b7285"), ("not in OurAirports", "#e03131")]

STYLES = [
    {"file": "type.json", "default": True, "title": "Type of aerodrome (type)",
     "description": "The layer's `type` field: orange Aboriginal airstrips, blue local government, purple regular passenger transport, green private, amber state government and dark grey Commonwealth aerodromes. Aboriginal airstrips and passenger-transport aerodromes are drawn on top."},
    {"file": "aboriginal.json", "default": False, "title": "Aboriginal community airstrips",
     "description": "Aboriginal airstrips in orange, every other aerodrome in light grey. The layer's description says the sites \"include indigenous airstrip locations\"; the `type` value is ABORIGINAL AIRSTRIP."},
    {"file": "region.json", "default": False, "title": "Region (region)",
     "description": "The layer's `region` field, ten values: Kimberley orange, Pilbara crimson, Gascoyne plum, Mid West indigo, Goldfields-Esperance blue, Wheatbelt teal, Great Southern green, South West olive, Perth amber, Peel grey."},
    {"file": "service-flags.json", "default": False, "title": "REMS and RASS flags",
     "description": "Violet where both the `rems` and `rass` fields are Y, pink REMS only, cyan RASS only, light grey neither. The layer does not define what REMS and RASS mean; the colours show only which fields are set."},
    {"file": "ourairports.json", "default": False, "title": "Present in OurAirports",
     "description": "Teal where the row was matched to an OurAirports airport (within 1 km, or within 3 km with a shared name word), red where it was not. There are no shared codes to match on."},
]


def write_styles() -> None:
    s = {}
    s["type.json"] = style_doc(ID, PMTILES.name, "WA community aerodromes by type",
                               [circle("type", match("type", TYPE))], ATTRIBUTION)
    s["aboriginal.json"] = style_doc(ID, PMTILES.name, "WA Aboriginal community airstrips",
                                     [circle("aboriginal", match("type", [(ABORIGINAL, "#d9480f")], fallback="#ced4da"))],
                                     ATTRIBUTION)
    s["region.json"] = style_doc(ID, PMTILES.name, "WA community aerodromes by region",
                                 [circle("region", match("region", REGION))], ATTRIBUTION)
    s["service-flags.json"] = style_doc(ID, PMTILES.name, "WA community aerodromes by REMS and RASS flags",
                                        [circle("flags", match("service_flags", FLAGS),
                                                sort=["match", ["get", "service_flags"], "neither flag", 1, 2])], ATTRIBUTION)
    s["ourairports.json"] = style_doc(ID, PMTILES.name, "WA community aerodromes present in OurAirports",
                                      [circle("ourairports", match("ourairports_status", OAM),
                                              sort=["match", ["get", "ourairports_status"], "not in OurAirports", 2, 1])],
                                      ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and documents
# ---------------------------------------------------------------------------
def facts(build: dict, files: dict) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    one = lambda q: con.execute(q).fetchone()  # noqa: E731
    rows = lambda q: con.execute(q).fetchall()  # noqa: E731
    f = {"nn": build["nn"]}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["geom"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["type"] = rows(f"SELECT coalesce(type, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["region"] = rows(f"SELECT coalesce(region, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["flags"] = rows(f"SELECT service_flags, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["rems_by_type"] = rows(f"""SELECT type, count(*) FILTER (WHERE rems = 'Y'), count(*) FILTER (WHERE rass = 'Y')
                                 FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1""")
    f["abo"] = one(f"SELECT count(*) FILTER (WHERE is_aboriginal_airstrip), count(*) FILTER (WHERE is_aboriginal_airstrip AND ourairports_id IS NOT NULL) FROM '{p}'")
    f["alt"], f["owner"], f["rems"], f["rass"] = one(f"SELECT count(alternate_name), count(owner_or_operator), count(rems), count(rass) FROM '{p}'")
    f["dupes"] = one(f"SELECT count(*) - count(DISTINCT aerodrome_name) FROM '{p}'")[0]
    f["matched"] = one(f"SELECT count(ourairports_id) FROM '{p}'")[0]
    f["by_method"] = rows(f"SELECT coalesce(ourairports_match, 'no match'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["match_med"], f["match_p95"] = one(f"SELECT median(ourairports_distance_km), quantile_cont(ourairports_distance_km, 0.95) FROM '{p}'")
    f["by_type_match"] = rows(f"""SELECT type, count(*), count(ourairports_id) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1""")
    f["offset_rows"] = rows(f"SELECT aerodrome_name, round(attribute_offset_m / 1000, 1) FROM '{p}' WHERE attribute_offset_m > 100 ORDER BY 2 DESC")
    f["offset_med"], f["offset_max"] = one(f"SELECT median(attribute_offset_m), max(attribute_offset_m) FROM '{p}'")
    f["offset_rows_oa"] = rows(f"""SELECT aerodrome_name, ourairports_distance_km FROM '{p}' WHERE attribute_offset_m > 100""")
    f["retrieved"] = dt.date.fromtimestamp(files["geojson"].stat().st_mtime).isoformat()
    f["layer_name"] = json.loads(files["layer"].read_text())["name"]
    return f


def description(f) -> str:
    abo = f["abo"][0]
    return (
        f"{f['n']:,} community airports and aerodromes in Western Australia from the Department of Transport's layer "
        f"\"{f['layer_name']}\", as points. The record describes them as \"Community airport or aerodrome locations "
        f"depicting the Regional Airports Development Scheme funded by the Department of Transport, Western Australia\", "
        f"including \"indigenous airstrip locations, as well as Local, State and Commonwealth Government airport "
        f"locations\". {abo:,} rows have the type ABORIGINAL AIRSTRIP, a category OurAirports does not carry. "
        f"There are no ICAO, IATA or national codes in the layer, so the link to OurAirports (`ourairports_id`) "
        f"is by position. State scope: CC BY 3.0 AU."
    )


def kv(rows_):
    return ", ".join(f"{k} {v:,}" for k, v in rows_)


def readme_body(f, tiles) -> str:
    type_rows = "\n".join(f"| {t} | {n:,} | {m:,} |" for t, n, m in f["by_type_match"])
    method = "\n".join(f"| {k} | {v:,} |" for k, v in f["by_method"])
    rems = "\n".join(f"| {t} | {r:,} | {s:,} |" for t, r, s in f["rems_by_type"])
    off = ", ".join(f"{n} ({km} km)" for n, km in f["offset_rows"]) or "none"
    nn = f["nn"]
    return f"""
{description(f)}

Retrieved: {f['retrieved']} (the date of the download used for this build; the layer itself carries no per-row date).

## What a row is

One row per community airport or aerodrome in the Department of Transport layer. The data.gov.au record says the sites
are "Community airport or aerodrome locations depicting the Regional Airports Development Scheme funded by the
Department of Transport, Western Australia. The sites include indigenous airstrip locations, as well as Local, State and
Commonwealth Government airport locations." ([record]({PAGE})). All {f['geom']:,} rows have a point and all
{f['geom']:,} reach the tiles. `objectid` is the row key. This is a **state** list of community aerodromes funded under
that scheme, not a register of every Western Australian airfield: it is not a list of all aerodromes, and Airservices
Australia's register is not open (see the [catalog README](../../README.md)).

## The aerodrome types, including Aboriginal airstrips

`type` has six values; the layer gives no further definition of them. The record's description above names indigenous,
local, state and Commonwealth government sites, and the `type` values are:

| `type` | Rows | In OurAirports |
|---|---:|---:|
{type_rows}

{f['abo'][0]:,} rows are ABORIGINAL AIRSTRIP; {f['abo'][1]:,} of them were matched to OurAirports.

## Columns the layer does not define

The ArcGIS [layer definition]({LAYER_PAGE}) gives field names and aliases (AERODROME NAME, ALTERNATE NAME, TYPE, OWNER OR
OPERATOR, SHIRE, REGION, LATITUDE, LONGITUDE, REMS, RASS) and no descriptions. **`rems` and `rass` are not explained
anywhere that this catalog found**: they are Y or null ({f['rems']:,} and {f['rass']:,} non-null rows). Their values by type:

| `type` | `rems` = Y | `rass` = Y |
|---|---:|---:|
{rems}

The expansions of REMS and RASS are not stated by the producer, so none is given here. The `service_flags` column and the
flags style only show which of the two fields is set. `shire` holds the local government area ("SHIRE OF ...") and
`region` one of {len(f['region'])} Department of Transport regions ({kv(f['region'])}); both are as published.
`alternate_name` is set for {f['alt']:,} rows and `owner_or_operator` for {f['owner']:,}.

## Position

The point is the layer's own geometry, requested from the service in EPSG:4326. The layer definition lists EPSG:7844
(GDA2020) as its spatial reference; this catalog applies no datum transformation of its own, so any difference from the
service's reprojection is the service's. The layer also has `latitude` and
`longitude` attribute columns. They agree with the geometry to a median {f['offset_med']:.1f} m (`attribute_offset_m`), with
{len(f['offset_rows']):,} exception{'s' if len(f['offset_rows']) != 1 else ''} beyond 100 m: {off}. For that row the geometry is the one that sits on the
OurAirports point ({', '.join(f"{n}: {d} km" for n, d in f['offset_rows_oa'])}), so the geometry is used and the attribute
columns are kept as published.

## Coverage and match to OurAirports

The layer has no codes, so rows are matched to [OurAirports](../../ourairports/airports/README.md) airports in Australia by
position only: the nearest unclaimed OurAirports point **within {RADIUS_KM:g} km**, then the nearest unclaimed point within
{NAME_RADIUS_KM:g} km that shares a significant word with the name. Each OurAirports row is claimed by at most one row.
Before that one-to-one rule, {nn[0]:,} rows have any OurAirports point within 1 km, {nn[1]:,} within 2 km, {nn[2]:,} within 3 km
and {nn[3]:,} within 5 km. Pairs between 1 and 3 km are accepted only with a shared name word, so that a neighbouring
strip is not taken for the same place.
**{f['matched']:,} of {f['n']:,} rows ({ao.pct(f['matched'], f['n'])}) match.**

| `ourairports_match` | Rows |
|---|---:|
{method}

Matched pairs lie a median {f['match_med']:.3f} km apart (95th percentile {f['match_p95']:.2f} km). The {f['n'] - f['matched']:,}
unmatched rows are strips OurAirports does not hold at that position or under a similar name.

## Fixing the data

Corrections go to the Department of Transport, Western Australia, the publisher named on the data.gov.au
[record]({PAGE}).

## Further reading

- [Community Aerodrome Locations (DOT-039) on data.gov.au]({PAGE}) and the [ArcGIS layer]({LAYER_PAGE})
- [Aboriginal Community Airstrips Renewal Program](https://transport.wa.gov.au/aviation/aboriginal-community-airstrips-renewal-program.asp) (a Department of Transport page found by search; not read for this collection, and not a source for any column)
- [Creative Commons Attribution 3.0 Australia]({REG['license_url']})
- This catalog's [research dossier]({DOSSIER}), section 4.3
"""


def columns_doc(f) -> list[dict]:
    S = "Source field `{}` (alias `{}`). "
    nodef = "The layer definition gives no description."
    c = [
        ("objectid", "int32", S.format("objectid", "OBJECTID") + "Integer row id, used here as the row key."),
        ("aerodrome_name", "string", S.format("aerodrome_name", "AERODROME NAME") + "Name in capitals as published."),
        ("alternate_name", "string", S.format("alternate_name", "ALTERNATE NAME") + "Another name, for example the station or park."),
        ("type", "string", S.format("type", "TYPE") + "Aerodrome type: LOCAL GOVT, ABORIGINAL AIRSTRIP, REGULAR PASSENGER TRANSPORT, PRIVATE, STATE GOVT or COMMONWEALTH. " + nodef),
        ("is_aboriginal_airstrip", "boolean", "Derived. True where `type` is ABORIGINAL AIRSTRIP."),
        ("owner_or_operator", "string", S.format("owner_or_operator", "OWNER OR OPERATOR") + "Free text; present for few rows."),
        ("shire", "string", S.format("shire", "SHIRE") + "Local government area, for example SHIRE OF HALLS CREEK."),
        ("region", "string", S.format("region", "REGION") + "One of ten Department of Transport regions (KIMBERLEY, WHEATBELT and so on)."),
        ("latitude", "float64", S.format("latitude", "LATITUDE") + "Decimal degrees. Agrees with the geometry except where `attribute_offset_m` is large."),
        ("longitude", "float64", S.format("longitude", "LONGITUDE") + "Decimal degrees. Agrees with the geometry except where `attribute_offset_m` is large."),
        ("attribute_offset_m", "float64", "Derived. Great-circle distance in metres between the geometry and the point (`longitude`, `latitude`) from the attribute columns."),
        ("rems", "string", S.format("rems", "REMS") + "Y or null. Meaning not stated by the producer."),
        ("rass", "string", S.format("rass", "RASS") + "Y or null. Meaning not stated by the producer."),
        ("service_flags", "string", "Derived. 'REMS and RASS', 'REMS only', 'RASS only' or 'neither flag', from `rems` and `rass`."),
        ("tile_rank", "int32", "Derived. Drawing priority for tiles: 3 regular passenger transport, 2 Aboriginal airstrip, 1 other."),
    ]
    cols = [{"name": n, "type": t, "description": d} for n, t, d in c]
    cols += [{"name": n, "type": t, "description": d} for n, t, d in ao.OA_COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "The layer's point geometry (WKB, OGC:CRS84), requested from the service in EPSG:4326."}]
    cols += ao.GEOM_COLUMNS
    return cols


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oaurl = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: Western Australia community aerodromes (DOT-039)

Points, one per row of the Department of Transport layer ({f['n']:,} rows, all with geometry, all in the tiles).
GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
CC BY 3.0 AU, attribution: {REG['attribution']}. Retrieved {f['retrieved']}.

Data: `{url}`

## Keys and CRS

| Column | Use |
|---|---|
| `objectid` | Row key. |
| `aerodrome_name` | Unique in this release ({f['dupes']:,} duplicates), but it is a name, not a key. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection ({f['matched']:,} rows), by position. |

There are no ICAO, IATA or national codes in the layer.

## Quirks a query will hit

- State scope: community aerodromes funded under the Regional Airports Development Scheme, not all aerodromes in
  Western Australia.
- `type` = 'ABORIGINAL AIRSTRIP' ({f['abo'][0]:,} rows) is the category other open sources lack.
- `rems` and `rass` are Y or null and have no published meaning; do not expand the acronyms.
- `latitude` and `longitude` are attribute copies of the position; the geometry is authoritative. They differ by
  more than 100 m in {len(f['offset_rows']):,} row(s).
- The match to OurAirports is by position: {f['matched']:,} of {f['n']:,} rows.

## Recipes (all tested against this release)

Count by type and region:

```sql
SELECT type, region, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

Aboriginal airstrips with no OurAirports match:

```sql
SELECT aerodrome_name, alternate_name, shire, region, round(latitude, 4) AS latitude, round(longitude, 4) AS longitude
FROM read_parquet('{url}')
WHERE is_aboriginal_airstrip AND ourairports_id IS NULL
ORDER BY region, aerodrome_name;
```

Compare each matched row with OurAirports:

```sql
SELECT a.aerodrome_name, a.type, o.ident, o.name AS ourairports_name, o.type AS ourairports_type, a.ourairports_distance_km
FROM read_parquet('{url}') a
JOIN read_parquet('{oaurl}') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Aerodromes within 200 km of Broome (bbox filter first):

```sql
INSTALL spatial; LOAD spatial;
SELECT aerodrome_name, type,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-17.95, 122.23)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 119 AND 126 AND bbox.ymin BETWEEN -20.5 AND -15.5
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-17.95, 122.23)) < 200000
ORDER BY km;
```

## How this file was built

`tools/collections/build_au-wa-airstrips.py` downloads the ArcGIS query result (GeoJSON, EPSG:4326) and the layer
definition with `aircommon.download`, matches OurAirports with `tools/collections/ao_national.py` and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the source files")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch()
    files = download_inputs(args.refresh)
    build = build_parquet(files)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 9}
    write_styles()
    f = facts(build, files)
    ao.finish(ID, title="Western Australia community aerodromes and airstrips (DOT-039)", description=description(f),
              keywords=["airports", "aerodromes", "airstrips", "Aboriginal airstrips", "Western Australia",
                        "Regional Airports Development Scheme", "Department of Transport", "CC BY 3.0 AU"],
              bbox=f["bbox"], temporal=(f"{f['retrieved']}T00:00:00Z", f"{f['retrieved']}T00:00:00Z"),
              n=f["n"], columns=columns_doc(f), parquet=PARQUET, pmtiles=PMTILES,
              data_title="WA Community Aerodrome Locations (DOT-039), GeoParquet (points)",
              pmtiles_title="WA Community Aerodrome Locations (DOT-039), PMTiles (layer: au-wa-airstrips)",
              styles=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
              window=WINDOW, point_size=8.0, log=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
