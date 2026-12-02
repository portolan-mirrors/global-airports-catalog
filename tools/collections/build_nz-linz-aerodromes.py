#!/usr/bin/env python3
"""Build the `national/nz-linz-aerodromes` collection end to end.

    LINZ_API_KEY=... python tools/collections/build_nz-linz-aerodromes.py [--refresh] [--skip-tiles]

Downloads the LINZ Topo `airport_poly` and `helipad_pnt` layers for New Zealand and the four
territories LINZ maps (Chatham Islands, Niue, Cook Islands, Ross Dependency) into sources/nz-linz/,
counts the runways of each airport from the `runway_poly` layers, joins OurAirports by position
(the source carries no airport code) and writes

  staging/publish/national/nz-linz-aerodromes/nz-linz-aerodromes.{parquet,pmtiles}
  catalog/national/nz-linz-aerodromes/{collection.json,README.md,AGENTS.md,styles/*.json}

Attribute meanings come from the LINZ Topo data dictionary (object classes `airport_poly` and
`helipad_pnt`); every number in the docs is computed here. The API key is a credential: pass it in
the environment. See tools/collections/nz_linz.py.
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

ID = "nz-linz-aerodromes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = nz.ATTRIBUTION
WINDOW = "165.5,-47.5,179.5,-34.0"  # mainland New Zealand; the territories lie outside it
DICT_AIRPORT = f"{nz.DICT}/tdd-class-airport_poly.html"
DICT_HELIPAD = f"{nz.DICT}/tdd-class-helipad_pnt.html"


def log(msg):
    _log(ID, msg)


COLUMNS = [
    ("record_key", "string", "Derived. `<LINZ layer id>:<t50_fid>`, or `<layer id>:r<row>` for the territory layers that publish no identifier. Unique in this file and the key the catalog's crosswalk uses."),
    ("t50_fid", "int64", "Source column `t50_fid`. LINZ's identifier of the feature in the NZTopo database. Null on the {fid_null} rows whose layer does not publish it (Niue airports, Ross Dependency helipads)."),
    ("feature_type", "string", "Derived. `airport` for a row from an `airport_poly` layer, `helipad` for a row from a `helipad_pnt` layer. It is also the geometry: airports are polygons, helipads are points."),
    ("name", "string", "Source column `name`. The data dictionary says 'The name of the airport, where known', in UTF-8. Helipad rows carry no name: the `helipad_pnt` class has no attributes at all. Null on {name_null} rows."),
    ("name_ascii", "string", "Source column `name_ascii`. The same name with macronated vowels removed, for systems that are not UTF-8 clean."),
    ("macronated", "string", "Source column `macronated`. The dictionary describes it as a boolean that indicates whether `name` differs from `name_ascii`, served here as 'Y' or 'N'. Values in this file: {macron_values}. Null on the helipad rows."),
    ("territory", "string", "Derived. Which LINZ map series the row came from: {territories}. LINZ publishes one layer per territory."),
    ("map_scale", "string", "Derived. The map scale the layer title states, {scales}. A 1:25k layer is drawn at a finer scale than a 1:50k one."),
    ("source_layer_id", "int32", "Derived. The LINZ Data Service layer id the row was read from. Its page is `https://data.linz.govt.nz/layer/<id>`."),
    ("source_layer_title", "string", "Derived. The layer title as LINZ states it."),
    ("layer_published", "string", "Derived. The `published_at` date of the layer's catalogue record on the day of the build (ISO date). LINZ republishes each layer on its own cycle, so this differs by territory."),
    ("area_ha", "float64", "Derived. Polygon area in hectares on a local equirectangular projection (error well under 1 % at this size). Null on the helipad rows, which are points."),
    ("length_m", "float64", "Derived. Longer side of the polygon's minimum rotated rectangle, in metres. Null for points."),
    ("width_m", "float64", "Derived. Shorter side of the same rectangle, in metres. Null for points."),
    ("runway_count", "int32", "Derived by this catalog. How many `runway_poly` features of the same LINZ release fall inside the airport polygon. 0 for every helipad, and 0 for an airport whose runways LINZ holds outside the outline. The dictionary says large airport runways are held as `runway_poly` and the airport perimeter as `airport_poly`, so this links the two."),
    ("point_lon", "float64", "Derived. Longitude of a point guaranteed to lie on the geometry (shapely `representative_point`; the point itself for a helipad)."),
    ("point_lat", "float64", "Derived. Latitude of the same point."),
    ("ourairports_id", "int64", "Derived. `id` of the matched OurAirports airport, or null. The source has no ICAO, IATA or local code, so the match is positional: an OurAirports point inside the polygon (within 150 m for a helipad), else the nearest within 5 km. The larger OurAirports type wins ties and an OurAirports row is used once."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports airport."),
    ("ourairports_name", "string", "Derived. `name` of the matched OurAirports airport, so the match can be checked by eye."),
    ("ourairports_type", "string", "Derived. OurAirports `type` of the matched airport."),
    ("ourairports_match", "string", "Derived. Which rule matched: {match_rules}. Null where nothing matched."),
    ("ourairports_match_class", "string", "Derived. `ourairports_match`, with null written as 'no match', so a map legend has a class for every row."),
    ("ourairports_distance_m", "float64", "Derived. Distance in metres from the matched OurAirports point to this geometry (0 when the point is inside the polygon)."),
]

TERRITORY_COLORS = [("New Zealand", "#2166ac"), ("Chatham Islands", "#67a9cf"), ("Cook Islands", "#ef8a62"),
                    ("Niue", "#b2182b"), ("Ross Dependency", "#7b3294")]
# Only the types that occur: tests/test_styles.py refuses a legend class that no row holds.
TYPE_COLORS = [("large_airport", "#b2182b"), ("medium_airport", "#ef8a62"), ("small_airport", "#2166ac"),
               ("heliport", "#7b3294")]
KIND_COLORS = [("airport", "#1a6e8e"), ("helipad", "#d95f02")]
AREA_BANDS = [(25, "#fde0c5"), (75, "#facba6"), (150, "#f59e72"), (400, "#c0303f")]
RUNWAY_BANDS = [(1, "#c7e9b4"), (2, "#41b6c4"), (3, "#225ea8")]
MATCH_COLORS = [("inside polygon", "#1a9850"), ("within 150 m", "#91cf60"),
                ("nearest within 5 km", "#fc8d59"), ("no match", "#bdbdbd")]

STYLES = [
    {"file": "feature-type.json", "default": True, "title": "Airports and helipads",
     "description": "Teal polygons are airport outlines (`airport_poly`), orange dots are helipads (`helipad_pnt`). The two object classes answer different questions, so this style shows which is which."},
    {"file": "area.json", "default": False, "title": "Airport outline area (hectares)",
     "description": "Light-to-dark red steps by polygon area: under 25 ha, 25-74, 75-149, 150-399 and 400 ha or more. Helipads are points with no area and are drawn grey."},
    {"file": "runway-count.json", "default": False, "title": "Runways inside the outline",
     "description": "Green-to-blue steps by how many LINZ runway polygons fall inside the airport outline: none, one, two, three or more. Helipads always count none."},
    {"file": "ourairports-type.json", "default": False, "title": "Type of the matched OurAirports airport",
     "description": "Colour is the OurAirports type of the airport the row was matched to by position: red large, orange medium, blue small, purple heliport. Rows with no match are pale grey."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Dark green where an OurAirports point lies inside the outline, light green where one lies within 150 m of a helipad, orange where the nearest point within 5 km was taken, grey where nothing matched."},
    {"file": "territory.json", "default": False, "title": "Territory",
     "description": "One colour per LINZ map series: blue New Zealand, light blue Chatham Islands, orange Cook Islands, red Niue, purple Ross Dependency. LINZ publishes a separate layer for each."},
]


def build_parquet() -> dict:
    import duckdb
    import shapely

    OUT.mkdir(parents=True, exist_ok=True)
    g = nz.load(nz.AERODROME_LAYERS, force=ARGS.refresh)
    g["feature_type"] = g.object_class.map({"airport_poly": "airport", "helipad_pnt": "helipad"})
    log(f"read {len(g)} features: " + ", ".join(f"{k} {v}" for k, v in g.feature_type.value_counts().items()))
    for col in ("name", "name_ascii", "macronated"):
        if col not in g.columns:
            g[col] = None

    is_poly = g.geometry.geom_type.isin(("Polygon", "MultiPolygon"))
    metrics = [eunat.local_metrics(x) if p else (None, None, None) for x, p in zip(g.geometry, is_poly)]
    g["area_ha"] = [round(m[0] / 10_000, 2) if m[0] is not None else None for m in metrics]
    g["length_m"] = [round(m[1], 1) if m[1] is not None else None for m in metrics]
    g["width_m"] = [round(m[2], 1) if m[2] is not None else None for m in metrics]
    pts = g.geometry.representative_point()
    g["point_lon"], g["point_lat"] = pts.x.round(6), pts.y.round(6)

    # Runways inside each outline, from the same release of the runway layers.
    rw = nz.load(nz.RUNWAY_LAYERS, force=ARGS.refresh)
    tree = shapely.STRtree(rw.geometry.to_numpy())
    counts = []
    for geom, poly in zip(g.geometry, is_poly):
        if not poly:
            counts.append(0)
            continue
        hits = tree.query(geom)
        counts.append(int(sum(1 for j in hits if geom.intersects(rw.geometry.iat[j].representative_point()))))
    g["runway_count"] = counts
    log(f"runways inside an outline: {sum(counts)} of {len(rw)}")

    oa_df = eunat.load_oa()
    m = eunat.match_oa(g, oa_df, icao_col=None, iata_col=None,
                       compat=lambda row, t: t in ("large_airport", "medium_airport", "small_airport", "closed")
                       if row.feature_type == "airport" else t in ("heliport", "small_airport", "closed"))
    g = g.join(m)
    g["ourairports_type"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_type)))
    g["ourairports_name"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_name)))
    g["ourairports_match_class"] = g.ourairports_match.fillna("no match")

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


TILE_PROPS = ["record_key", "t50_fid", "feature_type", "name", "territory", "map_scale", "area_ha",
              "runway_count", "ourairports_id", "ourairports_ident", "ourairports_type",
              "ourairports_match", "ourairports_match_class"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="LINZ airports and helipads (New Zealand)",
                 description="Airport outlines and helipad points from LINZ NZ Topo, for New Zealand, the Chatham "
                             "Islands, Niue, the Cook Islands and the Ross Dependency",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14", extra=["--min-zoom", "0"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


def circle(layer_id, color, *, flt=None, radius=None, opacity=0.9):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-opacity": opacity,
                       "circle-radius": radius or ["interpolate", ["linear"], ["zoom"], 4, 2.5, 9, 5, 13, 8]}}
    if flt:
        layer["filter"] = flt
    return layer


IS_POLY = ["==", ["get", "feature_type"], "airport"]
IS_PT = ["==", ["get", "feature_type"], "helipad"]


def write_styles() -> None:
    """Every style carries a fill layer for the airport polygons and a circle layer for the
    helipad points. The legend comes from whichever of the two carries the match or step."""
    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)
    P = eunat.poly_layers
    s = {}
    s["feature-type.json"] = doc("LINZ airports and helipads", [
        *P(ID, match("feature_type", KIND_COLORS), layer_id="kind", flt=IS_POLY, opacity=0.85),
        circle("helipads", match("feature_type", KIND_COLORS), flt=IS_PT)])
    s["area.json"] = doc("LINZ airport outlines by area", [
        *P(ID, step("area_ha", "#fff5eb", AREA_BANDS), layer_id="area", flt=IS_POLY, opacity=0.85),
        circle("helipads", "#bdbdbd", flt=IS_PT, radius=["interpolate", ["linear"], ["zoom"], 4, 2, 9, 4, 13, 6])])
    s["runway-count.json"] = doc("LINZ airport outlines by runway count", [
        *P(ID, step("runway_count", "#ffffd9", RUNWAY_BANDS), layer_id="runways", flt=IS_POLY, opacity=0.85),
        circle("helipads", step("runway_count", "#ffffd9", RUNWAY_BANDS), flt=IS_PT)])
    has_t = ["has", "ourairports_type"]
    s["ourairports-type.json"] = doc("LINZ aerodromes by OurAirports type", [
        *P(ID, "#d0d0d0", layer_id="unmatched", flt=["all", IS_POLY, ["!", has_t]], opacity=0.8),
        *P(ID, match("ourairports_type", TYPE_COLORS), layer_id="type", flt=["all", IS_POLY, has_t], opacity=0.85),
        circle("helipads", match("ourairports_type", TYPE_COLORS), flt=IS_PT)])
    s["ourairports-match.json"] = doc("LINZ aerodromes matched to OurAirports", [
        *P(ID, match("ourairports_match_class", MATCH_COLORS), layer_id="match", flt=IS_POLY, opacity=0.85),
        circle("helipads", match("ourairports_match_class", MATCH_COLORS), flt=IS_PT)])
    s["territory.json"] = doc("LINZ aerodromes by territory", [
        *P(ID, match("territory", TERRITORY_COLORS), layer_id="territory", flt=IS_POLY, opacity=0.85),
        circle("helipads", match("territory", TERRITORY_COLORS), flt=IS_PT)])
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    one = lambda sql: rows(sql)[0][0]
    f = {"n": one(f"SELECT count(*) FROM '{p}'"),
         "geom": one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL"),
         "airports": one(f"SELECT count(*) FROM '{p}' WHERE feature_type = 'airport'"),
         "helipads": one(f"SELECT count(*) FROM '{p}' WHERE feature_type = 'helipad'"),
         "fid_null": one(f"SELECT count(*) FROM '{p}' WHERE t50_fid IS NULL"),
         "name_null": one(f"SELECT count(*) FROM '{p}' WHERE name IS NULL"),
         "oa": one(f"SELECT count(ourairports_id) FROM '{p}'"),
         "oa_air": one(f"SELECT count(ourairports_id) FROM '{p}' WHERE feature_type = 'airport'"),
         "oa_heli": one(f"SELECT count(ourairports_id) FROM '{p}' WHERE feature_type = 'helipad'"),
         "rw_in": one(f"SELECT sum(runway_count) FROM '{p}'"),
         "no_rw": one(f"SELECT count(*) FROM '{p}' WHERE feature_type = 'airport' AND runway_count = 0")}
    f["by_territory"] = rows(f"SELECT territory, feature_type, count(*) FROM '{p}' GROUP BY 1, 2 ORDER BY 1, 2")
    f["by_match"] = dict(rows(f"SELECT ourairports_match_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_type"] = dict(rows(f"SELECT coalesce(ourairports_type, 'no match'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["macron_values"] = [r[0] for r in rows(f"SELECT DISTINCT macronated FROM '{p}' WHERE macronated IS NOT NULL ORDER BY 1")]
    f["territories"] = [r[0] for r in rows(f"SELECT DISTINCT territory FROM '{p}' ORDER BY 1")]
    f["scales"] = [r[0] for r in rows(f"SELECT DISTINCT map_scale FROM '{p}' ORDER BY 1")]
    f["match_rules"] = [r[0] for r in rows(f"SELECT DISTINCT ourairports_match FROM '{p}' WHERE ourairports_match IS NOT NULL ORDER BY 1")]
    f["area"] = rows(f"SELECT min(area_ha), max(area_ha), round(median(area_ha), 1) FROM '{p}' WHERE area_ha IS NOT NULL")[0]
    f["biggest"] = rows(f"SELECT name, territory, area_ha, runway_count, ourairports_ident, ourairports_name FROM '{p}' WHERE feature_type = 'airport' ORDER BY area_ha DESC LIMIT 12")
    f["unmatched"] = rows(f"SELECT name, territory, area_ha, runway_count FROM '{p}' WHERE feature_type = 'airport' AND ourairports_id IS NULL ORDER BY area_ha DESC")
    f["published"] = dict(rows(f"SELECT layer_published, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1"))
    f["pub_range"] = rows(f"SELECT min(layer_published), max(layer_published) FROM '{p}'")[0]
    f["layers"] = rows(f"SELECT source_layer_id, source_layer_title, count(*) FROM '{p}' GROUP BY 1, 2 ORDER BY 1")
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    return f


def oa_nz_counts() -> tuple[int, int]:
    import oacommon as oa
    con = oa.connect()
    return con.execute("""SELECT count(*) FILTER (WHERE type IN ('large_airport','medium_airport','small_airport')),
                          count(*) FILTER (WHERE type='heliport') FROM airports_raw WHERE iso_country = 'NZ'""").fetchone()


def description(f) -> str:
    return (f"{f['airports']:,} airport outlines and {f['helipads']:,} helipad points from the New Zealand topographic "
            f"database (NZTopo), published by Land Information New Zealand. Covers New Zealand and the four territories "
            f"LINZ maps: the Chatham Islands, Niue, the Cook Islands and the Ross Dependency in Antarctica. An airport "
            f"outline is the perimeter of the facility, not its runways, which LINZ holds separately and this catalog "
            f"publishes as nz-linz-runways. The source has no ICAO or IATA code, so rows are matched to OurAirports by "
            f"position. CC BY 4.0.")


def readme_body(f, tiles) -> str:
    land, heli = oa_nz_counts()
    terr = "\n".join(f"| {t} | {k} | {n:,} |" for t, k, n in f["by_territory"])
    layers = "\n".join(f"| [{i}]({nz.LAYER_PAGE.format(id=i)}) | {t} | {n:,} |" for i, t, n in f["layers"])
    big = "\n".join(f"| {a or ''} | {b} | {c:,.1f} | {d} | {e or ''} | {g or ''} |" for a, b, c, d, e, g in f["biggest"])
    un = "\n".join(f"| {a or '(no name)'} | {b} | {c:,.1f} | {d} |" for a, b, c, d in f["unmatched"]) or "| (none) | | | |"
    return f"""
{description(f)}

Source: the LINZ Data Service, {len(f['layers'])} vector layers read over WFS 2.0 ([layer pages](https://data.linz.govt.nz/data/category/aviation/)).
Downloads need a free [LINZ API key](https://data.linz.govt.nz/); the layer metadata is public. The layers were
published between {f['pub_range'][0]} and {f['pub_range'][1]}.

## What a row is

One row per feature in a LINZ `airport_poly` or `helipad_pnt` layer. {f['n']:,} rows, {f['geom']:,} with geometry,
{f['n']:,} in the tiles. {f['airports']:,} are airport polygons and {f['helipads']:,} are helipad points, so the
geometry column holds both polygons and points; `feature_type` says which.

The data dictionary defines an [`airport_poly`]({DICT_AIRPORT}) as '{nz.AIRPORT_DESC}', and adds for Topo50:
'{nz.AIRPORT_TOPO50}'. A [`helipad_pnt`]({DICT_HELIPAD}) is '{nz.HELIPAD_DESC}'; LINZ holds 'only those that are
permanent surface features/structures established specifically for the purpose of landing helicopters', and says
helipads on top of buildings are generally not held.

Airport outline areas run from {f['area'][0]:,.1f} to {f['area'][1]:,.1f} ha (median {f['area'][2]:,.1f}).

## Layers and territories

| Layer | Title | Rows |
|---|---|---:|
{layers}

| Territory | Feature type | Rows |
|---|---|---:|
{terr}

## Coverage and completeness

This is a topographic record, not an aviation register: LINZ maps what is visible on the ground. OurAirports lists
{land:,} land airports and {heli:,} heliports in New Zealand, against {f['airports']:,} airport outlines here, because
LINZ holds the remote strips as runway polygons instead. For those, use
[nz-linz-runways](../nz-linz-runways/README.md), which has {f['rw_in']:,} of its runways inside one of these outlines
and the rest standing alone. {f['no_rw']:,} of the {f['airports']:,} outlines contain no runway polygon at all.

There is no ICAO code, no IATA code and no CAA licence number. The New Zealand CAA aerodrome register and the
Airways AIP were not found as open data, so this is the best open national record of which aerodromes exist.

## Join to OurAirports

Derived by this catalog, positional, because the source has no code: an OurAirports point inside the polygon (within
150 m for a helipad), else the nearest within 5 km, best pair first, each OurAirports row used once.
**{f['oa']:,} of {f['n']:,} rows ({eunat.pct(f['oa'], f['n'])}) match**: {f['oa_air']:,} of {f['airports']:,} airports and
{f['oa_heli']:,} of {f['helipads']:,} helipads. By rule: {', '.join(f'{k} {v:,}' for k, v in f['by_match'].items())}.
By OurAirports type: {', '.join(f'{k} {v:,}' for k, v in f['by_type'].items())}.

A positional match can be wrong. Check it against the name before you rely on it; the largest outlines are:

| `name` | Territory | ha | Runways | OurAirports ident | OurAirports name |
|---|---|---:|---:|---|---|
{big}

Airport outlines with no OurAirports match:

| `name` | Territory | ha | Runways |
|---|---|---:|---:|
{un}

## Fixing the data

Report errors to LINZ, the producer, through the [LINZ Data Service]({nz.LAYER_PAGE.format(id=50237)}) or
[LINZ customer support](https://www.linz.govt.nz/contact-us). Do not file data corrections against this mirror.

## Further reading

- LINZ Topo data dictionary: [`airport_poly`]({DICT_AIRPORT}), [`helipad_pnt`]({DICT_HELIPAD})
- [LINZ Data Service aviation category](https://data.linz.govt.nz/data/category/aviation/)
- [CC BY 4.0 as LINZ states it]({nz.LICENSE_URL})
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 5
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: LINZ airports and helipads (New Zealand)

Mixed geometry: {f['airports']:,} airport polygons and {f['helipads']:,} helipad points ({f['n']:,} rows, all with
geometry, all tiled). GeoParquet 1.1, WKB in OGC:CRS84 (WFS delivered EPSG:4326), a `bbox` covering column,
Hilbert-sorted, zstd. CC BY 4.0: attribute LINZ.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `record_key` | `<layer id>:<t50_fid>`; unique. Use it to join the catalog's crosswalk. |
| `t50_fid` | LINZ's own identifier. Null on {f['fid_null']} rows, so do not key on it. |
| `ourairports_id` | Positional join to `ourairports/airports` (`id`); {f['oa']:,} rows. No code join exists. |

## Quirks a query will hit

- **Two geometry types in one column.** Filter `feature_type = 'airport'` before you treat the geometry as a polygon:
  `area_ha`, `length_m` and `width_m` are null on the {f['helipads']:,} helipad points.
- Helipad rows carry no attributes at all: the `helipad_pnt` object class has none, so `name` is null on
  {f['name_null']} rows.
- An airport outline is the perimeter, not the runway. Runway geometry is in `national/nz-linz-runways`.
- `runway_count` is 0 on {f['no_rw']} outlines, which does not mean the airport has no runway: LINZ may hold it
  outside the outline.
- `territory` separates five LINZ layer families. Niue and the Cook Islands are self-governing states in free
  association with New Zealand, and the Ross Dependency is in Antarctica; none of them is New Zealand.

## Recipes (tested against this release)

The airports, largest outline first, with their match:

```sql
SELECT name, territory, area_ha, runway_count, ourairports_ident, ourairports_name
FROM read_parquet('{url}')
WHERE feature_type = 'airport'
ORDER BY area_ha DESC LIMIT 10;
```

Helipads and the OurAirports heliport they sit on:

```sql
SELECT record_key, territory, point_lon, point_lat, ourairports_ident, ourairports_name, ourairports_distance_m
FROM read_parquet('{url}')
WHERE feature_type = 'helipad' AND ourairports_id IS NOT NULL
ORDER BY ourairports_distance_m LIMIT 10;
```

Rows per territory and feature type:

```sql
SELECT territory, feature_type, count(*) AS n
FROM read_parquet('{url}')
GROUP BY 1, 2 ORDER BY 1, 2;
```

## How this file was built

`tools/collections/build_nz-linz-aerodromes.py` pages the {len(f['layers'])} LINZ layers over WFS 2.0 with
`tools/collections/nz_linz.py` (key from `LINZ_API_KEY`, never written down), counts the `runway_poly` features inside
each outline, matches OurAirports by position (`tools/eunat.py: match_oa`), then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```
"""


def fill(text: str, f: dict) -> str:
    rep = {"{fid_null}": f"{f['fid_null']:,}", "{name_null}": f"{f['name_null']:,}",
           "{macron_values}": ", ".join(f"'{v}'" for v in f["macron_values"]),
           "{territories}": ", ".join(f["territories"]), "{scales}": " and ".join(f["scales"]),
           "{match_rules}": ", ".join(f"'{v}'" for v in f["match_rules"])}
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
              "description": "Derived. Polygon for an airport, point for a helipad (WKB, OGC:CRS84), as LINZ served it in EPSG:4326."},
             {"name": "bbox", "type": "struct",
              "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Airports and helipads of New Zealand (LINZ NZ Topo)", description=description(f),
        keywords=["airports", "aerodromes", "helipads", "New Zealand", "Cook Islands", "Niue", "Chatham Islands",
                  "Ross Dependency", "Antarctica", "LINZ", "NZTopo", "polygons"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{f['pub_range'][0]}T00:00:00Z", f"{f['pub_range'][1]}T00:00:00Z"), row_count=f["n"],
        data_title="LINZ airports and helipads, GeoParquet (polygons and points)",
        pmtiles_title=f"LINZ airports and helipads, PMTiles (layer: {ID})",
        window=WINDOW, marker=10,
        extra_fields={"airports:source_edition": f"LINZ layers published {f['pub_range'][0]} to {f['pub_range'][1]}"})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
