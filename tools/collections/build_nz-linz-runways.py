#!/usr/bin/env python3
"""Build the `national/nz-linz-runways` collection end to end.

    LINZ_API_KEY=... python tools/collections/build_nz-linz-runways.py [--refresh] [--skip-tiles]

Downloads the LINZ Topo `runway_poly` layers for New Zealand and the five territories LINZ maps
(Chatham Islands, Kermadec Islands, Niue, Cook Islands, Ross Dependency) into sources/nz-linz/,
links each runway to its airport outline in the `nz-linz-aerodromes` collection (build that first:
this script reads its GeoParquet), matches OurAirports by position and writes

  staging/publish/national/nz-linz-runways/nz-linz-runways.{parquet,pmtiles}
  catalog/national/nz-linz-runways/{collection.json,README.md,AGENTS.md,styles/*.json}

Attribute meanings come from the LINZ Topo data dictionary (object class `runway_poly`); every
number in the docs is computed here. The API key is a credential: pass it in the environment. See
tools/collections/nz_linz.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
import nz_linz as nz  # noqa: E402
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, gpio_sort, log as _log, match, publish_dir, step,
    style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "nz-linz-runways"
AERO_ID = "nz-linz-aerodromes"
OUT = publish_dir(ID)
AERO_PARQUET = publish_dir(AERO_ID) / f"{AERO_ID}.parquet"
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = nz.ATTRIBUTION
WINDOW = "165.5,-47.5,179.5,-34.0"  # mainland New Zealand; the territories lie outside it
DICT_RUNWAY = f"{nz.DICT}/tdd-class-runway_poly.html"
AERO_MAX_M = 1000.0
OA_MAX_M = 2000.0


def log(msg):
    _log(ID, msg)


USE_DESC = {k: f"LINZ dictionary: {v}." for k, v in nz.RUNWAY_USE.items()}

COLUMNS = [
    ("record_key", "string", "Derived. `<LINZ layer id>:<t50_fid>`, or `<layer id>:r<row>` for the territory layers that publish no identifier. Unique in this file and the key the catalog's crosswalk uses."),
    ("t50_fid", "int64", "Source column `t50_fid`. LINZ's identifier of the feature in the NZTopo database. Null on the {fid_null} rows whose layer does not publish it (Niue, Cook Islands 1:50k, Ross Dependency)."),
    ("runway_use", "string", "Source column `runway_use`. The dictionary's three values and their definitions: {use_defs}. Null on {use_null} rows."),
    ("runway_use_desc", "string", "Derived. The dictionary's definition of `runway_use`, as a sentence."),
    ("runway_use_class", "string", "Derived. `runway_use`, with null written as 'not stated', so a map legend has a class for every row."),
    ("status", "string", "Source column `status`. The dictionary allows 'disused' or empty. {disused} of {n} rows are 'disused'; an empty value is served as null and means the runway is not recorded as disused."),
    ("status_class", "string", "Derived. 'disused' or 'in use', reading the dictionary's empty value as in use."),
    ("surface", "string", "Source column `surface`. The dictionary allows 'sealed' or empty, and defines empty as '" + nz.SURFACE_EMPTY + "'. {sealed} of {n} rows are 'sealed'."),
    ("surface_class", "string", "Derived. 'sealed' or 'not sealed', reading the dictionary's empty value as any surface other than sealed. It is not a claim that the surface is grass: LINZ records only the one distinction."),
    ("territory", "string", "Derived. Which LINZ map series the row came from: {territories}. LINZ publishes one layer per territory."),
    ("map_scale", "string", "Derived. The map scale the layer title states, {scales}."),
    ("source_layer_id", "int32", "Derived. The LINZ Data Service layer id the row was read from. Its page is `https://data.linz.govt.nz/layer/<id>`."),
    ("source_layer_title", "string", "Derived. The layer title as LINZ states it."),
    ("layer_published", "string", "Derived. The `published_at` date of the layer's catalogue record on the day of the build (ISO date). LINZ republishes each layer on its own cycle."),
    ("length_m", "float64", "Derived. Longer side of the polygon's minimum rotated rectangle, in metres, on a local equirectangular projection. A good length for a straight runway; a curved or branched polygon overstates it."),
    ("width_m", "float64", "Derived. Shorter side of the same rectangle, in metres."),
    ("area_ha", "float64", "Derived. Polygon area in hectares on the same projection."),
    ("point_lon", "float64", "Derived. Longitude of a point guaranteed to lie on the polygon (shapely `representative_point`)."),
    ("point_lat", "float64", "Derived. Latitude of the same point."),
    ("aerodrome_record_key", "string", "Derived. `record_key` of the airport outline in nz-linz-aerodromes this runway lies in or beside, or null. {in_outline} of {n} runways have one: LINZ holds only {n_outlines} airport outlines, and the rest of the runways stand alone in open country."),
    ("aerodrome_name", "string", "Derived. `name` of that airport outline."),
    ("aerodrome_link", "string", "Derived. How the outline was found: 'inside outline' or 'nearest within 1 km'. Null where there is none."),
    ("aerodrome_distance_m", "float64", "Derived. Distance in metres from the runway polygon to that outline (0 when the runway is inside it)."),
    ("ourairports_id", "int64", "Derived. `id` of the matched OurAirports airport, or null. The source has no code, so the match is positional: the match of the linked airport outline, else an OurAirports point inside the runway polygon, else the nearest within 2 km. Unlike the aerodrome collection, one OurAirports airport can match several runways, because an airport has several."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports airport."),
    ("ourairports_name", "string", "Derived. `name` of the matched OurAirports airport, so the match can be checked by eye."),
    ("ourairports_type", "string", "Derived. OurAirports `type` of the matched airport."),
    ("ourairports_match", "string", "Derived. Which rule matched: {match_rules}. Null where nothing matched."),
    ("ourairports_match_class", "string", "Derived. `ourairports_match`, with null written as 'no match', so a map legend has a class for every row."),
    ("ourairports_distance_m", "float64", "Derived. Distance in metres from the matched OurAirports point to the runway polygon (0 when the point is inside it)."),
]

USE_COLORS = [("airport", "#b2182b"), ("aerodrome", "#ef8a62"), ("airstrip", "#2166ac"), ("not stated", "#9e9e9e")]
SURFACE_COLORS = [("sealed", "#252525"), ("not sealed", "#8cb369")]
STATUS_COLORS = [("in use", "#1a9850"), ("disused", "#d73027")]
TERRITORY_COLORS = [("New Zealand", "#2166ac"), ("Chatham Islands", "#67a9cf"), ("Cook Islands", "#ef8a62"),
                    ("Kermadec Islands", "#fddbc7"), ("Niue", "#b2182b"), ("Ross Dependency", "#7b3294")]
LENGTH_BANDS = [(400, "#fde0c5"), (700, "#facba6"), (1000, "#f59e72"), (1800, "#e8604b"), (2500, "#c0303f")]
MATCH_COLORS = [("via airport outline", "#1a9850"), ("inside runway polygon", "#91cf60"),
                ("nearest within 2 km", "#fc8d59"), ("no match", "#bdbdbd")]

STYLES = [
    {"file": "runway-use.json", "default": True, "title": "What the runway is used for",
     "description": "LINZ's `runway_use`: red for an airport (scheduled air services), orange for an aerodrome (other CAA-licensed and military airfields), blue for an airstrip (a grass or limestone runway in a remote location). Grey where the layer states none."},
    {"file": "surface.json", "default": False, "title": "Sealed or not",
     "description": "Black where LINZ records the surface as sealed, green where it does not. The dictionary defines the empty value as any surface other than sealed, so green is not a claim that the surface is grass."},
    {"file": "status.json", "default": False, "title": "Disused runways",
     "description": "Red where LINZ records the runway as disused, green otherwise. The dictionary allows only those two states."},
    {"file": "length.json", "default": False, "title": "Runway length (metres)",
     "description": "Light-to-dark red steps by the longer side of the polygon's minimum rotated rectangle: under 400 m, 400-699, 700-999, 1,000-1,799, 1,800-2,499 and 2,500 m or more."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Dark green where the runway's airport outline carries the match, light green where an OurAirports point lies inside the runway polygon, orange where the nearest point within 2 km was taken, grey where nothing matched."},
    {"file": "territory.json", "default": False, "title": "Territory",
     "description": "One colour per LINZ map series: blue New Zealand, light blue Chatham Islands, orange Cook Islands, pink Kermadec Islands, red Niue, purple Ross Dependency."},
]


def build_parquet() -> dict:
    import duckdb
    import geopandas as gpd
    import numpy as np
    import shapely
    from shapely import STRtree

    if not AERO_PARQUET.exists():
        raise SystemExit(f"build {AERO_ID} first: {AERO_PARQUET} is missing")
    OUT.mkdir(parents=True, exist_ok=True)
    g = nz.load(nz.RUNWAY_LAYERS, force=ARGS.refresh)
    log(f"read {len(g)} runway polygons from {g.source_layer_id.nunique()} layers")
    for col in ("runway_use", "status", "surface"):
        if col not in g.columns:
            g[col] = None
    g["runway_use_desc"] = g.runway_use.map(USE_DESC)
    g["runway_use_class"] = g.runway_use.fillna("not stated")
    g["status_class"] = np.where(g.status.eq("disused"), "disused", "in use")
    g["surface_class"] = np.where(g.surface.eq("sealed"), "sealed", "not sealed")

    metrics = [eunat.local_metrics(x) for x in g.geometry]
    g["area_ha"] = [round(m[0] / 10_000, 3) for m in metrics]
    g["length_m"] = [round(m[1], 1) for m in metrics]
    g["width_m"] = [round(m[2], 1) for m in metrics]
    pts = g.geometry.representative_point()
    g["point_lon"], g["point_lat"] = pts.x.round(6), pts.y.round(6)

    # Link each runway to an airport outline: inside it, else the nearest within 1 km.
    aero = gpd.read_parquet(AERO_PARQUET)
    aero = aero[aero.feature_type == "airport"].reset_index(drop=True)
    tree = STRtree(aero.geometry.to_numpy())
    keys, names, links, dists = [], [], [], []
    for geom, rp in zip(g.geometry, pts):
        best = None
        dlat = AERO_MAX_M / 110_574.0
        dlon = AERO_MAX_M / (111_320.0 * max(np.cos(np.radians(rp.y)), 0.05))
        minx, miny, maxx, maxy = geom.bounds
        gl = eunat._local(geom, rp.y, rp.x)
        for j in tree.query(shapely.box(minx - dlon, miny - dlat, maxx + dlon, maxy + dlat)):
            d = gl.distance(eunat._local(aero.geometry.iat[j], rp.y, rp.x))
            label = "inside outline" if d == 0.0 else "nearest within 1 km"
            if d <= AERO_MAX_M and (best is None or d < best[0]):
                best = (d, j, label)
        if best is None:
            keys.append(None); names.append(None); links.append(None); dists.append(None)
        else:
            d, j, label = best
            keys.append(aero.record_key.iat[j]); names.append(aero.name.iat[j])
            links.append(label); dists.append(round(float(d), 1))
    g["aerodrome_record_key"], g["aerodrome_name"] = keys, names
    g["aerodrome_link"], g["aerodrome_distance_m"] = links, dists
    log(f"linked to an airport outline: {sum(k is not None for k in keys):,} of {len(g):,}")

    # OurAirports: the outline's match first, then this runway's own position. One OurAirports
    # airport may match several runways, because an airport has several runways.
    oa_df = eunat.load_oa()
    aero_oa = dict(zip(aero.record_key, aero.ourairports_id))
    oa_pts = shapely.points(oa_df.lon.to_numpy(), oa_df.lat.to_numpy())
    oa_tree = STRtree(oa_pts)
    land = {"large_airport", "medium_airport", "small_airport", "closed", "seaplane_base"}
    ids, rules, ds = [], [], []
    for geom, rp, akey in zip(g.geometry, pts, keys):
        oid = aero_oa.get(akey) if akey else None
        if oid is not None and oid == oid:  # not NaN
            ids.append(int(oid)); rules.append("via airport outline"); ds.append(None)
            continue
        gl = eunat._local(geom, rp.y, rp.x)
        dlat = OA_MAX_M / 110_574.0
        dlon = OA_MAX_M / (111_320.0 * max(np.cos(np.radians(rp.y)), 0.05))
        minx, miny, maxx, maxy = geom.bounds
        best = None
        for j in oa_tree.query(shapely.box(minx - dlon, miny - dlat, maxx + dlon, maxy + dlat)):
            if oa_df.oa_type.iat[j] not in land:
                continue
            d = gl.distance(eunat._local(oa_pts[j], rp.y, rp.x))
            if d <= OA_MAX_M and (best is None or d < best[0]):
                best = (d, j)
        if best is None:
            ids.append(None); rules.append(None); ds.append(None)
        else:
            d, j = best
            ids.append(int(oa_df.oa_id.iat[j]))
            rules.append("inside runway polygon" if d == 0.0 else "nearest within 2 km")
            ds.append(round(float(d), 1))
    import pandas as pd
    g["ourairports_id"] = pd.array(ids, dtype="Int64")
    g["ourairports_match"] = rules
    g["ourairports_match_class"] = pd.Series(rules).fillna("no match").to_numpy()
    g["ourairports_distance_m"] = ds
    g["ourairports_ident"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_ident)))
    g["ourairports_name"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_name)))
    g["ourairports_type"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_type)))
    log(f"matched to OurAirports: {sum(i is not None for i in ids):,} of {len(g):,}")

    tmp = TMP / "stage.parquet"
    TMP.mkdir(parents=True, exist_ok=True)
    g.to_parquet(tmp, index=False)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    sel = ", ".join(f'"{c}" AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(geometry) AS geometry FROM read_parquet('{tmp}')) "
                f"TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    tmp.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])
    return {}


TILE_PROPS = ["record_key", "t50_fid", "runway_use", "runway_use_class", "status_class", "surface_class",
              "territory", "map_scale", "length_m", "width_m", "aerodrome_record_key", "aerodrome_name",
              "ourairports_id", "ourairports_ident", "ourairports_type", "ourairports_match_class"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="LINZ runway polygons (New Zealand)",
                 description="Runway and airstrip polygons from LINZ NZ Topo, for New Zealand, the Chatham Islands, "
                             "the Kermadec Islands, Niue, the Cook Islands and the Ross Dependency",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14", extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


def write_styles() -> None:
    """A runway polygon is a few metres wide on the ground, so each style draws a fill and a
    matching outline (eunat.poly_layers): the outline keeps it visible at country scale, and the
    fill's match or step gives the browser its legend."""
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    wide = ["interpolate", ["linear"], ["zoom"], 4, 0.8, 10, 1.6, 14, 2.4]
    s = {}
    s["runway-use.json"] = doc("New Zealand runways by use", P(
        ID, match("runway_use_class", USE_COLORS), layer_id="use", opacity=0.9, line_width=wide))
    s["surface.json"] = doc("New Zealand runways by surface", P(
        ID, match("surface_class", SURFACE_COLORS), layer_id="surface", opacity=0.9, line_width=wide))
    s["status.json"] = doc("New Zealand runways by status", P(
        ID, match("status_class", STATUS_COLORS), layer_id="status", opacity=0.9, line_width=wide))
    s["length.json"] = doc("New Zealand runways by length", P(
        ID, step("length_m", "#fff5eb", LENGTH_BANDS), layer_id="length", opacity=0.9, line_width=wide))
    s["ourairports-match.json"] = doc("New Zealand runways matched to OurAirports", P(
        ID, match("ourairports_match_class", MATCH_COLORS), layer_id="match", opacity=0.9, line_width=wide))
    s["territory.json"] = doc("New Zealand runways by territory", P(
        ID, match("territory", TERRITORY_COLORS), layer_id="territory", opacity=0.9, line_width=wide))
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    a = AERO_PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    one = lambda sql: rows(sql)[0][0]
    f = {"n": one(f"SELECT count(*) FROM '{p}'"),
         "geom": one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL"),
         "fid_null": one(f"SELECT count(*) FROM '{p}' WHERE t50_fid IS NULL"),
         "use_null": one(f"SELECT count(*) FROM '{p}' WHERE runway_use IS NULL"),
         "disused": one(f"SELECT count(*) FROM '{p}' WHERE status = 'disused'"),
         "sealed": one(f"SELECT count(*) FROM '{p}' WHERE surface = 'sealed'"),
         "in_outline": one(f"SELECT count(aerodrome_record_key) FROM '{p}'"),
         "inside": one(f"SELECT count(*) FROM '{p}' WHERE aerodrome_link = 'inside outline'"),
         "oa": one(f"SELECT count(ourairports_id) FROM '{p}'"),
         "oa_distinct": one(f"SELECT count(DISTINCT ourairports_id) FROM '{p}'"),
         "n_outlines": one(f"SELECT count(*) FROM '{a}' WHERE feature_type = 'airport'")}
    f["by_use"] = dict(rows(f"SELECT runway_use_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_surface"] = dict(rows(f"SELECT surface_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_status"] = dict(rows(f"SELECT status_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_match"] = dict(rows(f"SELECT ourairports_match_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_territory"] = rows(f"SELECT territory, count(*), round(median(length_m)) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["use_len"] = rows(f"SELECT runway_use_class, count(*), round(min(length_m)), round(median(length_m)), round(max(length_m)), round(median(width_m), 1) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["len"] = rows(f"SELECT round(min(length_m)), round(median(length_m)), round(max(length_m)) FROM '{p}'")[0]
    f["longest"] = rows(f"SELECT round(length_m), round(width_m, 1), runway_use_class, surface_class, territory, aerodrome_name, ourairports_ident FROM '{p}' ORDER BY length_m DESC LIMIT 10")
    f["territories"] = [r[0] for r in rows(f"SELECT DISTINCT territory FROM '{p}' ORDER BY 1")]
    f["scales"] = [r[0] for r in rows(f"SELECT DISTINCT map_scale FROM '{p}' ORDER BY 1")]
    f["match_rules"] = [r[0] for r in rows(f"SELECT DISTINCT ourairports_match FROM '{p}' WHERE ourairports_match IS NOT NULL ORDER BY 1")]
    f["layers"] = rows(f"SELECT source_layer_id, source_layer_title, count(*) FROM '{p}' GROUP BY 1, 2 ORDER BY 3 DESC")
    f["pub_range"] = rows(f"SELECT min(layer_published), max(layer_published) FROM '{p}'")[0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    return f


def oa_nz_counts() -> tuple[int, int]:
    import oacommon as oa
    con = oa.connect()
    return con.execute("""SELECT count(*) FILTER (WHERE type IN ('large_airport','medium_airport','small_airport')),
                          count(*) FROM runways_raw r JOIN airports_raw a ON a.ident = r.airport_ident
                          WHERE a.iso_country = 'NZ'""").fetchone()


def description(f) -> str:
    return (f"{f['n']:,} runway and airstrip polygons from the New Zealand topographic database (NZTopo), published by "
            f"Land Information New Zealand. {f['by_use'].get('airstrip', 0):,} of them are airstrips: grass or limestone "
            f"strips in remote country that no aviation register lists. Covers New Zealand and the five territories LINZ "
            f"maps, including the Ross Dependency in Antarctica. The polygon is the usable landing surface, so it carries "
            f"a length and a width, not only a point. CC BY 4.0.")


def readme_body(f, tiles) -> str:
    land, rw = oa_nz_counts()
    layers = "\n".join(f"| [{i}]({nz.LAYER_PAGE.format(id=i)}) | {t} | {n:,} |" for i, t, n in f["layers"])
    terr = "\n".join(f"| {t} | {n:,} | {m:,.0f} |" for t, n, m in f["by_territory"])
    use = "\n".join(f"| {u} | {n:,} | {mn:,.0f} | {md:,.0f} | {mx:,.0f} | {w:,.1f} |" for u, n, mn, md, mx, w in f["use_len"])
    longest = "\n".join(f"| {a:,.0f} | {b:,.1f} | {c} | {d} | {e} | {g or ''} | {h or ''} |" for a, b, c, d, e, g, h in f["longest"])
    return f"""
{description(f)}

Source: the LINZ Data Service, {len(f['layers'])} vector layers read over WFS 2.0 ([layer pages](https://data.linz.govt.nz/data/category/aviation/)).
Downloads need a free [LINZ API key](https://data.linz.govt.nz/); the layer metadata is public. The layers were published
between {f['pub_range'][0]} and {f['pub_range'][1]}.

## What a row is

One row per feature in a LINZ `runway_poly` layer: a polygon of the landing surface. {f['n']:,} rows, {f['geom']:,} with
geometry, {f['n']:,} in the tiles. The [data dictionary]({DICT_RUNWAY}) defines the class as '{nz.RUNWAY_DESC}' and says
for Topo50: '{nz.RUNWAY_TOPO50}'.

Read that warning before you use the airstrips: LINZ is recording what is visible on the ground, not what a pilot may
land on. The dictionary also documents a `name` attribute for this class and notes that 'Runwaus [sic] within airports
are, currently, not named'; the published layers carry no `name` column at all, so this collection has none. Use
`aerodrome_name` instead, which this catalog derives from the airport outline.

Lengths run from {f['len'][0]:,.0f} to {f['len'][2]:,.0f} m (median {f['len'][1]:,.0f}).

| `runway_use` | Rows | Shortest m | Median m | Longest m | Median width m |
|---|---:|---:|---:|---:|---:|
{use}

`runway_use` carries LINZ's own definitions: {', '.join(f"**{k}** {v}" for k, v in nz.RUNWAY_USE.items())}.
`surface` is sealed on {f['sealed']:,} rows; the dictionary defines the empty value as '{nz.SURFACE_EMPTY}', which is why
this file writes `surface_class` as 'not sealed' and not as 'grass'. `status` records {f['disused']:,} rows as disused.

## Layers and territories

| Layer | Title | Rows |
|---|---|---:|
{layers}

| Territory | Runways | Median length m |
|---|---:|---:|
{terr}

## Link to the airport outlines

LINZ holds the perimeter of a large airport as `airport_poly` and its runways as `runway_poly`, so the two are linked
here: a runway is matched to the outline it lies inside, else to the nearest within 1 km.
**{f['in_outline']:,} of {f['n']:,} runways have an outline** ({f['inside']:,} of them inside it), because LINZ publishes
only {f['n_outlines']:,} outlines. The rest stand alone, which is what an airstrip in open country is. The outlines are
[nz-linz-aerodromes](../nz-linz-aerodromes/README.md).

## Join to OurAirports

Derived by this catalog, positional, because the source has no code: the match of the linked airport outline, else an
OurAirports point inside the runway polygon, else the nearest within 2 km. Several runways of one airport share its
OurAirports id, so **{f['oa']:,} of {f['n']:,} rows ({eunat.pct(f['oa'], f['n'])}) match, to {f['oa_distinct']:,} distinct
OurAirports airports**. By rule: {', '.join(f'{k} {v:,}' for k, v in f['by_match'].items())}.

For comparison, OurAirports lists {land:,} land airports in New Zealand and {rw:,} runway records for them, none with
geometry. That is the gap this collection fills: {f['n']:,} mapped surfaces against {rw:,} tabular records.

The longest runways here:

| Length m | Width m | Use | Surface | Territory | Airport outline | OurAirports |
|---:|---:|---|---|---|---|---|
{longest}

## Fixing the data

Report errors to LINZ, the producer, through the [LINZ Data Service]({nz.LAYER_PAGE.format(id=50333)}) or
[LINZ customer support](https://www.linz.govt.nz/contact-us). Do not file data corrections against this mirror.

## Further reading

- LINZ Topo data dictionary: [`runway_poly`]({DICT_RUNWAY})
- [LINZ Data Service aviation category](https://data.linz.govt.nz/data/category/aviation/)
- [CC BY 4.0 as LINZ states it]({nz.LICENSE_URL})
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 5
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    aero_url = f"{PUBLIC_BASE}/{coll_path(AERO_ID)}/{AERO_ID}.parquet"
    return f"""# Agent guide: LINZ runway polygons (New Zealand)

{f['n']:,} polygons of landing surfaces ({f['geom']:,} with geometry, all tiled), {f['by_use'].get('airstrip', 0):,} of
them remote airstrips. GeoParquet 1.1, WKB polygon in OGC:CRS84 (WFS delivered EPSG:4326), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0: attribute LINZ.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `record_key` | `<layer id>:<t50_fid>`; unique. Use it to join the catalog's crosswalk. |
| `t50_fid` | LINZ's own identifier. Null on {f['fid_null']} rows, so do not key on it. |
| `aerodrome_record_key` | Join to `national/nz-linz-aerodromes` (`record_key`); {f['in_outline']:,} rows. |
| `ourairports_id` | Positional join to `ourairports/airports` (`id`); {f['oa']:,} rows, {f['oa_distinct']:,} distinct airports. **Not unique**: an airport has several runways. |

## Quirks a query will hit

- `length_m` is the longer side of the minimum rotated rectangle. For a curved or branched polygon it overstates the
  runway. Check `width_m` before you trust a long value: a wide one is not a single strip.
- `surface_class` has two values only. 'not sealed' is the dictionary's empty value, which means any surface other
  than sealed, not specifically grass.
- There is no name column. LINZ's dictionary documents one for this class, but the published layers do not carry it.
- An airstrip is not a licensed aerodrome. LINZ warns that for airstrips 'the availability cannot be relied upon as
  farmers may graze the land and/or erect temporary fences'.
- {f['n'] - f['in_outline']:,} runways have no airport outline, which is normal: LINZ holds outlines for
  {f['n_outlines']:,} airports only.

## Recipes (tested against this release)

The ten longest sealed runways with their airport:

```sql
SELECT round(length_m) AS length_m, round(width_m, 1) AS width_m, aerodrome_name, ourairports_ident
FROM read_parquet('{url}')
WHERE surface_class = 'sealed'
ORDER BY length_m DESC LIMIT 10;
```

Remote airstrips: long enough to matter, no airport outline, no OurAirports counterpart:

```sql
SELECT record_key, territory, round(length_m) AS length_m, point_lon, point_lat
FROM read_parquet('{url}')
WHERE runway_use = 'airstrip' AND aerodrome_record_key IS NULL AND ourairports_id IS NULL
  AND length_m > 800
ORDER BY length_m DESC LIMIT 10;
```

Runways per airport outline, longest first:

```sql
SELECT a.name, count(*) AS runways, round(max(r.length_m)) AS longest_m
FROM read_parquet('{url}') r
JOIN read_parquet('{aero_url}') a ON a.record_key = r.aerodrome_record_key
GROUP BY 1 ORDER BY longest_m DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_nz-linz-runways.py` pages the {len(f['layers'])} LINZ layers over WFS 2.0 with
`tools/collections/nz_linz.py` (key from `LINZ_API_KEY`, never written down), measures each polygon on a local
equirectangular projection, links it to the airport outlines of `{AERO_ID}`, matches OurAirports by position, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```
"""


def fill(text: str, f: dict) -> str:
    rep = {"{fid_null}": f"{f['fid_null']:,}", "{use_null}": f"{f['use_null']:,}",
           "{disused}": f"{f['disused']:,}", "{sealed}": f"{f['sealed']:,}", "{n}": f"{f['n']:,}",
           "{in_outline}": f"{f['in_outline']:,}", "{n_outlines}": f"{f['n_outlines']:,}",
           "{territories}": ", ".join(f["territories"]), "{scales}": " and ".join(f["scales"]),
           "{match_rules}": ", ".join(f"'{v}'" for v in f["match_rules"]),
           "{use_defs}": "; ".join(f"`{k}` {v}" for k, v in nz.RUNWAY_USE.items())}
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the layers")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    build_parquet()
    tiles = build_tiles() if not ARGS.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 14}
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry",
              "description": "Derived. Polygon of the landing surface (WKB, OGC:CRS84), as LINZ served it in EPSG:4326."},
             {"name": "bbox", "type": "struct",
              "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Runways and airstrips of New Zealand (LINZ NZ Topo)", description=description(f),
        keywords=["runways", "airstrips", "aerodromes", "New Zealand", "Cook Islands", "Niue", "Chatham Islands",
                  "Kermadec Islands", "Ross Dependency", "Antarctica", "LINZ", "NZTopo", "polygons"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{f['pub_range'][0]}T00:00:00Z", f"{f['pub_range'][1]}T00:00:00Z"), row_count=f["n"],
        data_title="LINZ runway polygons, GeoParquet",
        pmtiles_title=f"LINZ runway polygons, PMTiles (layer: {ID})",
        window=WINDOW, marker=4,
        extra_fields={"airports:source_edition": f"LINZ layers published {f['pub_range'][0]} to {f['pub_range'][1]}"})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
