#!/usr/bin/env python3
"""Build the `ourairports/runways` collection end to end.

    python tools/collections/build_runways.py [--refresh] [--skip-tiles]

Downloads the OurAirports nightly CSVs (tools/oacommon.py), and writes:

  staging/publish/ourairports/runways/runways.parquet   GeoParquet 1.1 (LineString, NULL where an end is missing)
  staging/publish/ourairports/runways/runways.pmtiles   tylertoo tiles (lines)
  catalog/ourairports/runways/{collection.json,README.md,AGENTS.md}
  catalog/ourairports/runways/styles/*.json

Every number quoted in the docs is computed here at build time. Facts about the
source are cited from docs/research/ourairports.md.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    BIN, PUBLIC_BASE, browser_url, catalog_dir, coll_path, gpio_sort, log as _log, match,
    publish_dir, run, step, style_doc, tmp_dir, tylertoo, write_collection, write_readme,
    write_style_files,
)
import oacommon as oa  # noqa: E402

ID = "runways"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = "OurAirports (public domain)"
EARTH_R_M = 6371008.8  # mean Earth radius used for every great-circle length in this file
THUMB_WINDOW = "-89,39,-83,43"  # Illinois, Indiana and western Ohio: the densest 6 by 4 degrees of drawn lines in the data
MAX_END_GAP_M = 20000  # ends further apart than this are not drawn: the longest stated runway is about 9 km


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
D = oa.DICTIONARY


def src(text: str) -> str:
    return f"{text} Source: [data dictionary]({D})."


# {placeholders} are filled from facts() at build time.
COLUMNS = [
    ("id", "int64", src("OurAirports internal integer id of the runway. It stays the same even if the runway numbering changes, so it is the key of this table.")),
    ("airport_ref", "int64", src("Foreign key to the airports collection `id`. Every row matches an airport (0 orphans in this snapshot).")),
    ("airport_ident", "string", src("Foreign key to the airports collection `ident`, the text identifier used in the OurAirports URL. `ident` can change when an airport's codes change, so prefer `airport_ref` for joins.")),
    ("length_ft", "int32", src("Length of the full runway surface in feet, including displaced thresholds and overrun areas. Null for {length_null} rows; 0 for {length_zero}.")),
    ("width_ft", "int32", src("Width of the runway surface in feet. Null for {width_null} rows.")),
    ("surface", "string", src("Code for the runway surface type, as typed by OurAirports contributors. OurAirports says this is 'not yet a controlled vocabulary' and lists ASP, TURF, CON, GRS, GRE, WATER and UNK as examples without defining them. This file keeps the raw text ({surface_distinct} distinct strings, mixed case and languages); see `surface_class` for a normalised reading.")),
    ("lighted", "boolean", src("True if the runway is lighted at night. Stored as boolean; the source is 1/0 (the data dictionary notes that airports use yes/no where runways use 1/0).")),
    ("closed", "boolean", src("True if the runway is currently closed. Stored as boolean; the source is 1/0. A closed runway can belong to an airport that is open.")),
    ("le_ident", "string", src("Identifier of the low-numbered end of the runway, for example `09` or `H1` for a helipad. OurAirports does not say how identifiers are formed; the data also holds values such as `N` and `S`.")),
    ("le_latitude_deg", "float64", src("Latitude of the centre of the low-numbered end of the runway, in decimal degrees, if available. Null for {le_lat_null} rows.")),
    ("le_longitude_deg", "float64", src("Longitude of the centre of the low-numbered end of the runway, in decimal degrees, if available. Null for {le_lon_null} rows.")),
    ("le_elevation_ft", "int32", src("Elevation above mean sea level of the low-numbered end, in feet. Null for {le_elev_null} rows.")),
    ("le_heading_degt", "float64", src("Heading of the low-numbered end in degrees true, not magnetic. Renamed from the source column `le_heading_degT` (lower case; the T means true). Null for {le_head_null} rows.")),
    ("le_displaced_threshold_ft", "int32", src("Length of the displaced threshold at the low-numbered end, in feet, if any. Null for {le_disp_null} rows.")),
    ("he_ident", "string", src("Identifier of the high-numbered end of the runway, for example `27`.")),
    ("he_latitude_deg", "float64", src("Latitude of the centre of the high-numbered end of the runway, in decimal degrees, if available. Null for {he_lat_null} rows.")),
    ("he_longitude_deg", "float64", src("Longitude of the centre of the high-numbered end of the runway, in decimal degrees, if available. Null for {he_lon_null} rows.")),
    ("he_elevation_ft", "int32", src("Elevation above mean sea level of the high-numbered end, in feet. Null for {he_elev_null} rows.")),
    ("he_heading_degt", "float64", src("Heading of the high-numbered end in degrees true, not magnetic. Renamed from the source column `he_heading_degT`. Null for {he_head_null} rows.")),
    ("he_displaced_threshold_ft", "int32", src("Length of the displaced threshold at the high-numbered end, in feet, if any. Null for {he_disp_null} rows.")),
]
DERIVED = [
    ("airport_name", "string", "Derived. Joined from the airports collection: the `name` of the airport this runway belongs to (airports.id = airport_ref)."),
    ("airport_type", "string", "Derived. Joined from the airports collection: the OurAirports `type` of the airport (large_airport, medium_airport, small_airport, heliport, seaplane_base, balloonport or closed). It is the type of the airport, not of the runway."),
    ("iso_country", "string", "Derived. Joined from the airports collection: the ISO 3166-1 alpha-2 country code of the airport."),
    ("surface_class", "string", oa.SURFACE_DOC),
    ("surface_class_basis", "string", oa.SURFACE_BASIS_DOC),
    ("length_m", "float64", "Derived. length_ft × 0.3048, rounded to 1 m. Null where length_ft is null."),
    ("width_m", "float64", "Derived. width_ft × 0.3048, rounded to 0.1 m. Null where width_ft is null."),
    ("length_from_ends_m", "float64", f"Derived, for quality control. The great-circle (haversine) distance in metres between the two runway-end points, on a sphere of radius {EARTH_R_M:,} m, rounded to 1 m. Null where either end has no coordinates (it is still given where the ends are too far apart to draw). It measures the drawn line, so it is the length between the end centres, which can legitimately differ from length_ft (displaced thresholds and overruns are in length_ft)."),
    ("length_mismatch", "boolean", "Derived, for quality control. True where length_ft is above 0, the line exists, and length_from_ends_m is more than 2 times or less than 0.5 times length_ft × 0.3048; false where both exist and the ratio is inside that range; null otherwise. The thresholds are this catalog's choice, not OurAirports'. A mismatch points at a wrong length or wrong end coordinates, but this file cannot say which."),
    ("lighting", "string", "Derived. 'lit' where lighted is true, 'unlit' where false. A text form of lighted so map legends carry readable class names."),
    ("status", "string", "Derived. 'closed' where closed is true, 'open' where false. A text form of closed so map legends carry readable class names."),
    ("orientation_sector", "string", "Derived. The runway axis in eight compass sectors, from the heading in degrees true: the axis is coalesce(le_heading_degt, he_heading_degt) modulo 180, rounded to the nearest 22.5 degrees. Values: 'N-S' (axis within 11.25 degrees of 0/180), 'NNE-SSW', 'NE-SW', 'ENE-WSW', 'E-W', 'ESE-WNW', 'SE-NW', 'SSE-NNW'. A runway is bidirectional, so the two ends share one axis. Null where neither heading is given. True north, not magnetic."),
    ("geometry_source", "string", "Derived. 'runway end coordinates' where the geometry was built from both ends' latitude and longitude; null where the geometry is null."),
    ("geometry", "geometry", "Derived. LineString (WKB, OGC:CRS84) from (le_longitude_deg, le_latitude_deg) to (he_longitude_deg, he_latitude_deg). Null for {geom_null} of {n} rows: where either end has no coordinates, and where the two ends are more than 20 km apart ({implausible} rows), which no runway is (the longest stated length is about 9 km), so those coordinates are wrong; they stay in the le_/he_ columns. The four end columns are kept as plain attributes."),
    ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax). Null where the geometry is null."),
]
ORIENTATION = ["N-S", "NNE-SSW", "NE-SW", "ENE-WSW", "E-W", "ESE-WNW", "SE-NW", "SSE-NNW"]


def connect():
    con = oa.connect()
    # Haversine on a sphere. DuckDB spatial's ST_Distance_Sphere reads POINT_2D as (latitude, longitude),
    # the opposite of the longitude, latitude order used everywhere else, so the formula is spelled out.
    con.execute(f"""CREATE OR REPLACE TEMP MACRO hav_m(lat1, lon1, lat2, lon2) AS
        2 * {EARTH_R_M} * asin(sqrt(least(1.0,
          pow(sin(radians(lat2 - lat1) / 2), 2) +
          cos(radians(lat1)) * cos(radians(lat2)) * pow(sin(radians(lon2 - lon1) / 2), 2))))""")
    return con


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect()
    has_ends = ("r.le_latitude_deg IS NOT NULL AND r.le_longitude_deg IS NOT NULL AND "
                "r.he_latitude_deg IS NOT NULL AND r.he_longitude_deg IS NOT NULL")
    orient = ", ".join(f"'{s}'" for s in ORIENTATION)
    sql = f"""
    WITH j AS (
      SELECT r.*, a.name AS airport_name, a.type AS airport_type, a.iso_country AS iso_country,
             CASE WHEN {has_ends} THEN round(hav_m(r.le_latitude_deg, r.le_longitude_deg,
                                                   r.he_latitude_deg, r.he_longitude_deg)) END AS length_from_ends_m,
             coalesce(r.le_heading_degT, r.he_heading_degT) AS _head
      FROM runway_surface r LEFT JOIN airports_raw a ON a.id = r.airport_ref)
    SELECT r.id, r.airport_ref, r.airport_ident, r.length_ft, r.width_ft, r.surface,
           (r.lighted = 1) AS lighted, (r.closed = 1) AS closed,
           r.le_ident, r.le_latitude_deg, r.le_longitude_deg, r.le_elevation_ft,
           r.le_heading_degT AS le_heading_degt, r.le_displaced_threshold_ft,
           r.he_ident, r.he_latitude_deg, r.he_longitude_deg, r.he_elevation_ft,
           r.he_heading_degT AS he_heading_degt, r.he_displaced_threshold_ft,
           r.airport_name, r.airport_type, r.iso_country,
           r.surface_class, r.surface_class_basis,
           round(r.length_ft * 0.3048)::DOUBLE AS length_m,
           round(r.width_ft * 0.3048, 1) AS width_m,
           r.length_from_ends_m,
           CASE WHEN r.length_from_ends_m IS NOT NULL AND r.length_ft > 0
                THEN (r.length_from_ends_m / (r.length_ft * 0.3048) > 2
                      OR r.length_from_ends_m / (r.length_ft * 0.3048) < 0.5) END AS length_mismatch,
           CASE WHEN r.lighted = 1 THEN 'lit' WHEN r.lighted = 0 THEN 'unlit' END AS lighting,
           CASE WHEN r.closed = 1 THEN 'closed' WHEN r.closed = 0 THEN 'open' END AS status,
           CASE WHEN r._head IS NULL THEN NULL
                ELSE list_extract([{orient}], (round((r._head % 180) / 22.5)::INTEGER % 8) + 1) END AS orientation_sector,
           CASE WHEN {has_ends} AND r.length_from_ends_m <= {MAX_END_GAP_M} THEN 'runway end coordinates' END AS geometry_source,
           CASE WHEN {has_ends} AND r.length_from_ends_m <= {MAX_END_GAP_M}
                THEN ST_AsWKB(ST_MakeLine(ST_Point(r.le_longitude_deg, r.le_latitude_deg),
                                          ST_Point(r.he_longitude_deg, r.he_latitude_deg))) END AS geometry
    FROM j r
    """
    n_raw = con.execute("SELECT count(*) FROM runways_raw").fetchone()[0]
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in csv {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["id", "airport_ident", "airport_name", "airport_type", "iso_country", "le_ident", "he_ident",
              "length_m", "width_m", "surface", "surface_class", "lighting", "status", "orientation_sector",
              "length_mismatch"]


def build_tiles() -> dict:
    # Runways are metres to kilometres long: they are below one pixel until about z6 and tylertoo's
    # line-visibility rule (drop lines shorter than 2 GSDs) removes them level by level. Line
    # coalescing would merge touching runways of one class into one stroke and lose their attributes.
    extra = ["--no-coalesce-lines", "--min-zoom", "3"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OurAirports runways",
                 description="Runways, helipads and water lanes of OurAirports that have coordinates for both ends, as lines",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="12")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, max tile {t['max_tile_bytes']:,} B")
    return t


def tile_feature_count() -> dict:
    """Distinct runway ids in the finest zoom of the PMTiles, found by decoding that zoom back to GeoParquet.

    A line that crosses a tile edge is stored in each tile it touches, so features are counted by `id`.
    """
    import duckdb
    stats = json.loads(run([BIN / "tylertoo", "stats", "--json", PMTILES]).stdout)
    zmax = max(r["z"] for r in stats["per_zoom"])
    out = {}
    for z in sorted({zmax, 6, 8}):
        if z > zmax:
            continue
        dec = TMP / f"decoded_z{z}.parquet"
        run([BIN / "tylertoo", "decode", "--zoom", str(z), "-f", PMTILES, dec])
        out[z] = duckdb.connect().execute(f"SELECT count(DISTINCT id) FROM '{dec.as_posix()}'").fetchone()[0]
        dec.unlink()
    return out


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
SURFACE_COLORS = [("paved", "#2b2d42"), ("unpaved", "#7cb518"), ("water", "#00b4d8"),
                  ("mixed", "#f2a541"), ("unmapped", "#b56576"), ("unknown", "#ced4da")]
LEN_BANDS = [(500, "#c7e9b4"), (1000, "#7fcdbb"), (1500, "#41b6c4"), (2000, "#1d91c0"),
             (3000, "#225ea8"), (4000, "#0c2c84")]
LEN_BASE = "#edf8b1"
WIDTH_BANDS = [(10, "#fa9fb5"), (20, "#f768a1"), (30, "#c51b8a"), (45, "#7a0177"), (60, "#49006a")]
WIDTH_BASE = "#fcc5c0"
TYPE_COLORS = [("large_airport", "#d55e00"), ("medium_airport", "#e69f00"), ("small_airport", "#0072b2"),
               ("seaplane_base", "#009e73"), ("heliport", "#cc79a7"), ("balloonport", "#56b4e9"),
               ("closed", "#8d99ae")]
LIGHT_COLORS = [("lit", "#ffb703"), ("unlit", "#4a6670")]
STATUS_COLORS = [("open", "#2a9d8f"), ("closed", "#d00000")]


def _hex(h, s=0.78, v=0.88):
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


# Cyclic hues: the axis N-S wraps round to N-S, so the eight sectors sit on a colour wheel.
ORIENT_COLORS = [(s, _hex(i / 8)) for i, s in enumerate(ORIENTATION)]

LINE_WIDTH = ["interpolate", ["linear"], ["zoom"], 3, 0.6, 8, 1.2, 11, 2.2, 14, 4, 17, 8]
NO_DATA = "#c4c4c4"


def legend_carrier(colour):
    """First layer of every style: a `fill` layer that draws nothing.

    portolan-browser builds its legend only from the `fill-color` or `circle-color` of a layer
    (src/utils/portolanStyles.js, LEGEND_COLOR_PROPERTIES = {fill, circle}); a `line-color` expression
    gets no legend. The tiles hold only lines, so this fill layer is filtered to polygons (there are
    none) and has opacity 0, which makes it invisible, but it hands the browser the same match/step
    expression the line layer uses, and the browser shows that as the legend.
    """
    return {"id": "legend", "type": "fill", "source": ID, "source-layer": ID,
            "filter": ["==", ["geometry-type"], "Polygon"],
            "metadata": {"portolan:note": "Draws nothing. Carries the colour classes so the browser can build a legend; line layers get none."},
            "paint": {"fill-color": colour, "fill-opacity": 0}}


def line(layer_id, colour, *, width=None, opacity=0.9, flt=None, dash=None, minzoom=None):
    layer = {"id": layer_id, "type": "line", "source": ID, "source-layer": ID,
             "layout": {"line-cap": "round", "line-join": "round"},
             "paint": {"line-color": colour, "line-width": width or LINE_WIDTH, "line-opacity": opacity}}
    if flt:
        layer["filter"] = flt
    if dash:
        layer["paint"]["line-dasharray"] = dash
        layer["layout"]["line-cap"] = "butt"
    if minzoom is not None:
        layer["minzoom"] = minzoom
    return layer


def context(flt):
    return line("no-data", NO_DATA, opacity=0.6, flt=flt)


STYLES = [
    {"file": "runway-surface.json", "default": True, "title": "Runway surface class",
     "description": "Dark navy paved runways, green unpaved (turf, grass, gravel, dirt, sand), cyan water lanes, amber mixed surfaces, rose surfaces the catalog could not classify and light grey where no surface is given. The class is derived from free text and partly inferred from the abbreviations ASP and CON, which OurAirports does not define. The browser legend comes from an invisible helper layer, because it builds none from line colours."},
    {"file": "length.json", "default": False, "title": "Runway length (metres)",
     "description": "Yellow-to-navy steps by runway length: under 500 m, 500-999, 1,000-1,499, 1,500-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more, with longer runways drawn thicker. Lines with no stated length are thin grey."},
    {"file": "lighting.json", "default": False, "title": "Lit and unlit runways",
     "description": "Amber lines are runways OurAirports flags as lighted for night use, slate lines are unlit. Lit runways are drawn on top."},
    {"file": "closed.json", "default": False, "title": "Open and closed runways",
     "description": "Teal solid lines are open runways; red dashed lines are runways OurAirports flags as currently closed, including closed runways at airports that are still open."},
    {"file": "orientation.json", "default": False, "title": "Runway orientation (true heading)",
     "description": "Eight hues round a colour wheel, one per compass sector of the runway axis from N-S to SSE-NNW, from the true heading OurAirports gives for either end. Runways with no heading are thin grey."},
    {"file": "width.json", "default": False, "title": "Runway width (metres)",
     "description": "Pink-to-purple steps by runway width: under 10 m, 10-19, 20-29, 30-44, 45-59 and 60 m or more, with wider runways drawn thicker. Lines with no width are thin grey."},
    {"file": "airport-type.json", "default": False, "title": "Type of the parent airport",
     "description": "Each runway coloured by the OurAirports type of its airport: vermilion large airports, orange medium, blue small, green seaplane bases, pink heliports, sky blue balloonports and grey closed airports."},
]


def write_styles() -> None:
    s = {}
    has = lambda f: ["has", f]  # noqa: E731

    def style(fn, name, colour, **kw):
        layers = [legend_carrier(colour), line(kw.pop("lid", "runways"), colour, **kw)]
        s[fn] = style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    style("runway-surface.json", "OurAirports runways by surface class", match("surface_class", SURFACE_COLORS))

    len_col = step("length_m", LEN_BASE, LEN_BANDS)
    len_w = ["interpolate", ["linear"], ["zoom"], 3, 0.6, 8, ["step", ["get", "length_m"], 1, 2000, 1.6, 3000, 2.2],
             12, ["step", ["get", "length_m"], 2.2, 2000, 3.5, 3000, 5], 16, ["step", ["get", "length_m"], 5, 2000, 8, 3000, 11]]
    s["length.json"] = style_doc(ID, PMTILES.name, "Runway length", [
        legend_carrier(len_col), line("length", len_col, width=len_w, flt=has("length_m")), context(["!", has("length_m")])],
        ATTRIBUTION)

    s["lighting.json"] = style_doc(ID, PMTILES.name, "Lit and unlit runways", [
        legend_carrier(match("lighting", LIGHT_COLORS)),
        line("unlit", "#4a6670", flt=["==", ["get", "lighting"], "unlit"]),
        line("lit", "#ffb703", flt=["==", ["get", "lighting"], "lit"])], ATTRIBUTION)

    s["closed.json"] = style_doc(ID, PMTILES.name, "Open and closed runways", [
        legend_carrier(match("status", STATUS_COLORS)),
        line("open", "#2a9d8f", flt=["==", ["get", "status"], "open"]),
        line("closed", "#d00000", flt=["==", ["get", "status"], "closed"], dash=[2, 1.5], opacity=1)], ATTRIBUTION)

    ori = match("orientation_sector", ORIENT_COLORS)
    s["orientation.json"] = style_doc(ID, PMTILES.name, "Runway orientation", [
        legend_carrier(ori), line("orientation", ori, flt=has("orientation_sector")),
        context(["!", has("orientation_sector")])], ATTRIBUTION)

    wid = step("width_m", WIDTH_BASE, WIDTH_BANDS)
    wid_w = ["interpolate", ["linear"], ["zoom"], 3, 0.6, 8, ["step", ["get", "width_m"], 1, 45, 1.8],
             12, ["step", ["get", "width_m"], 2, 30, 3.5, 45, 5], 16, ["step", ["get", "width_m"], 4, 30, 8, 45, 12]]
    s["width.json"] = style_doc(ID, PMTILES.name, "Runway width", [
        legend_carrier(wid), line("width", wid, width=wid_w, flt=has("width_m")), context(["!", has("width_m")])],
        ATTRIBUTION)

    typ = match("airport_type", TYPE_COLORS)
    s["airport-type.json"] = style_doc(ID, PMTILES.name, "Runways by airport type", [
        legend_carrier(typ), line("airport-type", typ)], ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts, docs
# ---------------------------------------------------------------------------
def facts(tiles) -> dict:
    con = connect()
    p = PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def one(sql):
        return con.execute(sql).fetchone()

    f = {}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["geom"] = one(f"SELECT count(geometry) FROM '{p}'")[0]
    f["geom_null"] = f["n"] - f["geom"]
    f["tile_by_zoom"] = tile_feature_count()
    f["tile_features"] = f["tile_by_zoom"][max(f["tile_by_zoom"])]
    f["airports_with_rwy"] = one(f"SELECT count(DISTINCT airport_ref) FROM '{p}'")[0]
    f["airports_with_line"] = one(f"SELECT count(DISTINCT airport_ref) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["one_end"] = one(f"""SELECT count(*) FROM '{p}' WHERE geometry IS NULL AND
        ((le_latitude_deg IS NOT NULL AND le_longitude_deg IS NOT NULL) <> (he_latitude_deg IS NOT NULL AND he_longitude_deg IS NOT NULL))""")[0]
    f["implausible"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NULL AND length_from_ends_m IS NOT NULL")[0]
    f["no_end"] = f["geom_null"] - f["one_end"] - f["implausible"]
    f["degenerate"] = one(f"SELECT count(*) FROM '{p}' WHERE length_from_ends_m = 0")[0]
    f["mismatch"], f["mism_long"], f["mism_short"], f["compared"] = one(f"""SELECT count(*) FILTER (WHERE length_mismatch),
        count(*) FILTER (WHERE length_mismatch AND length_from_ends_m > 2 * length_ft * 0.3048),
        count(*) FILTER (WHERE length_mismatch AND length_from_ends_m < 0.5 * length_ft * 0.3048),
        count(length_mismatch) FROM '{p}'""")
    f["median_ratio"] = one(f"""SELECT round(median(length_from_ends_m / (length_ft * 0.3048)), 3) FROM '{p}'
        WHERE length_mismatch IS NOT NULL""")[0]
    f["within20"] = one(f"""SELECT count(*) FROM '{p}' WHERE length_mismatch IS NOT NULL
        AND abs(length_from_ends_m / (length_ft * 0.3048) - 1) <= 0.2""")[0]
    f["max_line_km"] = one(f"SELECT round(max(length_from_ends_m) / 1000, 1) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["over_5km"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL AND length_from_ends_m > 5000")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["surface_all"] = dict(rows(f"SELECT surface_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["surface_line"] = dict(rows(f"SELECT surface_class, count(*) FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"))
    f["basis"] = dict(rows(f"""SELECT surface_class || ' / ' || surface_class_basis, count(*) FROM '{p}'
        WHERE surface_class IN ('paved','unpaved','water','mixed') GROUP BY 1 ORDER BY 1"""))
    f["paved_inferred"], f["paved_all"] = one(f"""SELECT count(*) FILTER (WHERE surface_class_basis = 'inferred abbreviation'),
        count(*) FROM '{p}' WHERE surface_class = 'paved'""")
    f["surface_distinct"] = one(f"SELECT count(DISTINCT surface) FROM '{p}'")[0]
    f["by_type"] = dict(rows(f"SELECT airport_type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_type_line"] = dict(rows(f"SELECT airport_type, count(*) FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"))
    f["lit"], f["lit_line"] = one(f"SELECT count(*) FILTER (WHERE lighted), count(*) FILTER (WHERE lighted AND geometry IS NOT NULL) FROM '{p}'")
    f["closed"], f["closed_line"] = one(f"SELECT count(*) FILTER (WHERE closed), count(*) FILTER (WHERE closed AND geometry IS NOT NULL) FROM '{p}'")
    f["closed_open_airport"] = one(f"SELECT count(*) FILTER (WHERE closed AND airport_type <> 'closed') FROM '{p}'")[0]
    f["orient"] = dict(rows(f"SELECT coalesce(orientation_sector, 'none'), count(*) FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"))
    f["orient_known"] = one(f"SELECT count(orientation_sector) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["both_heads"], f["heads_disagree"] = one(f"""SELECT count(*), count(*) FILTER (WHERE
        least(abs(le_heading_degt % 180 - he_heading_degt % 180), 180 - abs(le_heading_degt % 180 - he_heading_degt % 180)) > 10)
        FROM '{p}' WHERE le_heading_degt IS NOT NULL AND he_heading_degt IS NOT NULL""")
    f["len_bands"] = rows(f"""SELECT CASE WHEN length_m IS NULL THEN 'none' WHEN length_m < 500 THEN '<500'
        WHEN length_m < 1000 THEN '500-999' WHEN length_m < 1500 THEN '1000-1499' WHEN length_m < 2000 THEN '1500-1999'
        WHEN length_m < 3000 THEN '2000-2999' WHEN length_m < 4000 THEN '3000-3999' ELSE '4000+' END b, count(*)
        FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 1""")
    f["countries"] = one(f"SELECT count(DISTINCT iso_country) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["top_countries"] = rows(f"""SELECT iso_country, count(*) FILTER (WHERE geometry IS NOT NULL) lines, count(*) n
        FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 8""")
    f["share_us"] = one(f"SELECT round(100.0 * count(*) FILTER (WHERE iso_country = 'US') / count(*), 1) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["longest"] = rows(f"""SELECT airport_ident, airport_name, le_ident || '/' || he_ident, length_ft, length_m FROM '{p}'
        WHERE NOT coalesce(closed, false) ORDER BY length_ft DESC NULLS LAST LIMIT 3""")
    f["length_zero"] = one(f"SELECT count(*) FILTER (WHERE length_ft = 0) FROM '{p}'")[0]
    for k, col in {"length_null": "length_ft", "width_null": "width_ft", "le_lat_null": "le_latitude_deg",
                   "le_lon_null": "le_longitude_deg", "le_elev_null": "le_elevation_ft", "le_head_null": "le_heading_degt",
                   "le_disp_null": "le_displaced_threshold_ft", "he_lat_null": "he_latitude_deg",
                   "he_lon_null": "he_longitude_deg", "he_elev_null": "he_elevation_ft", "he_head_null": "he_heading_degt",
                   "he_disp_null": "he_displaced_threshold_ft"}.items():
        f[k] = one(f"SELECT count(*) - count({col}) FROM '{p}'")[0]
    f["tiles"] = tiles
    return f


def fill(text: str, f: dict) -> str:
    for k, v in f.items():
        if isinstance(v, (int, float)):
            text = text.replace("{" + k + "}", f"{v:,}")
    return text


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def table(d: dict, label="Value", total=None) -> str:
    out = [f"| {label} | Rows |", "|---|---:|"]
    out += [f"| {k} | {v:,} |" for k, v in d.items()]
    return "\n".join(out)


def description(f) -> str:
    return (
        f"The {f['n']:,} runways, helipads and water lanes in [OurAirports](https://ourairports.com/), "
        f"one row each, with the {f['geom']:,} that have coordinates for both ends (no more than 20 km apart) drawn as lines "
        f"({pct(f['geom'], f['n'])}); the other {f['geom_null']:,} rows are kept with a null geometry. "
        f"OurAirports is a community-edited database run by David Megginson and released to the public domain; "
        f"it is rebuilt every night. Each row has the stated length, width and surface, whether the runway is "
        f"lit or closed, and per-end identifiers, elevations, headings and displaced thresholds. This catalog adds "
        f"the airport's name, type and country, metric lengths and widths, a normalised surface class "
        f"(derived from free text, partly inferred), the length measured between the end points for quality control, "
        f"and a compass sector for the runway axis. Join to the [airports](../airports/README.md) collection on "
        f"`airport_ref = id`. Read the [AGENTS.md](AGENTS.md) guide for quirks and tested queries."
    )


def readme_body(f, tiles) -> str:
    surf_rows = "\n".join(
        f"| {k} | {f['surface_all'].get(k, 0):,} | {f['surface_line'].get(k, 0):,} |"
        for k in [c for c, _ in SURFACE_COLORS])
    type_rows = "\n".join(
        f"| `{t}` | {f['by_type'].get(t, 0):,} | {f['by_type_line'].get(t, 0):,} |" for t in oa.TYPE_ORDER)
    top = "\n".join(f"| {c} | {l:,} | {n:,} |" for c, l, n in f["top_countries"])
    orient = "\n".join(f"| {s} | {f['orient'].get(s, 0):,} |" for s in ORIENTATION)
    longest = "\n".join(f"- `{a}` {nm}, {ends}: {ft:,} ft ({m:,.0f} m)" for a, nm, ends, ft, m in f["longest"])
    tf = f["tile_features"]
    tz = f["tile_by_zoom"]
    tile_txt = f"{tf:,} of the {f['geom']:,} lines are present at z{tiles['zmax']}, " + ", ".join(
        f"{n:,} at z{z}" for z, n in sorted(tz.items()) if z != tiles['zmax'])
    return f"""
{description(f)}

Snapshot: OurAirports nightly dump downloaded **{oa.snapshot_date()}**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and which rows are lines

One row per OurAirports runway record: a runway, a helipad (such as `H1`) or a water lane
(the [data dictionary]({D}) says the table covers every landing surface of an airport). The
file keeps **all {f['n']:,} rows**.

| Measure | Rows |
|---|---:|
| Rows in the table | {f['n']:,} |
| Rows with a line (both ends have latitude and longitude, at most {MAX_END_GAP_M // 1000} km apart) | {f['geom']:,} ({pct(f['geom'], f['n'])}) |
| Rows with a null geometry | {f['geom_null']:,} |
| of which: exactly one end has coordinates | {f['one_end']:,} |
| of which: neither end has coordinates | {f['no_end']:,} |
| of which: both ends have coordinates more than {MAX_END_GAP_M // 1000} km apart (not drawn) | {f['implausible']:,} |
| Rows with a line whose two ends are the same point (zero length) | {f['degenerate']:,} |
| Distinct runways in the PMTiles at z{tiles['zmax']} | {tf:,} |
| Airports with at least one runway row | {f['airports_with_rwy']:,} |
| Airports with at least one drawn line | {f['airports_with_line']:,} |

The tiles hold only rows that have a line: {tile_txt}; lines too short to see at a zoom are dropped from it. Runways are metres to kilometres long, so at
world scale they are specks, so the map shows them only once you zoom in, and the thumbnail shows one region.
Tiles start at z{tiles['zmin']}. tylertoo drops a line shorter than two ground pixels at each zoom
(its `--line-visibility` default), so short strips appear at higher zooms than long runways.

Rows lack a line because OurAirports holds end coordinates for only {pct(f['geom'], f['n'])} of
runways; {f['share_us']}% of the drawn lines are in the United States, and {f['countries']} countries have at least one.

| Country | Rows with a line | All rows |
|---|---:|---:|
{top}

## Surface

`surface` is the raw text. `surface_class` is this catalog's reading of it and **partly inferred**:
OurAirports calls the field "not yet a controlled vocabulary" and does not define its codes. Of the
{f['paved_all']:,} runways classed `paved`, {f['paved_inferred']:,} ({pct(f['paved_inferred'], f['paved_all'])}) rest on the
undefined abbreviations ASP and CON (`surface_class_basis = 'inferred abbreviation'`). Filter on `surface_class_basis = 'spelled-out word'` for the high-confidence subset.

| surface_class | All rows | Rows with a line |
|---|---:|---:|
{surf_rows}

## Length, and the length check

`length_ft` is the stated surface length. `length_from_ends_m` is the great-circle distance between the two
end points. Across {f['compared']:,} lines with a stated length the median ratio of drawn to stated length is
{f['median_ratio']}, and {f['within20']:,} ({pct(f['within20'], f['compared'])}) are within 20% of it. `length_mismatch` is true on
{f['mismatch']:,} rows where the ratio is above 2 ({f['mism_long']:,}) or below 0.5 ({f['mism_short']:,}); the
longest drawn line is {f['max_line_km']:,} km and {f['over_5km']:,} drawn lines exceed 5 km, so some end coordinates are wrong.
The mismatched lines stay in the file and the tiles, flagged, and are not corrected. The {f['implausible']:,} rows whose ends are more than
{MAX_END_GAP_M // 1000} km apart are the exception: a line that long is certainly an error and would cross whole maps, so those rows have a null geometry.

Longest open runways by stated length:

{longest}

## Airport type of the runways

| Airport type | All rows | Rows with a line |
|---|---:|---:|
{type_rows}

## Orientation

`orientation_sector` is populated on {f['orient_known']:,} of the {f['geom']:,} lines; it is taken from `le_heading_degt` and
falls back to `he_heading_degt`.

| Sector | Lines |
|---|---:|
{orient}

Where both headings are given ({f['both_heads']:,} rows), their axes differ by more than
10 degrees on {f['heads_disagree']:,} rows. Headings are degrees true, not magnetic.

## Data quality in short

- OurAirports gives "no guarantee of accuracy or fitness for use"; positions and lengths are volunteer-entered.
- {f['closed']:,} runways are flagged closed, {f['closed_open_airport']:,} of them at airports that are not themselves typed `closed`.
- {f['lit']:,} runways are flagged lighted.
- {f['length_zero']:,} rows have `length_ft` 0 and {f['length_null']:,} have no length at all.

## Fixing the data

OurAirports is edited by its users. Open the airport's page (`https://ourairports.com/airports/<airport_ident>/`),
where anyone with a free account can edit runways, and use the problem-report button for what users cannot change.
Fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports {oa.source_links_markdown()}
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here

## About the map styles

The browser builds its legend only from a `match` or `step` expression on a `fill-color` or `circle-color`
([portolanStyles.js](https://github.com/portolan-sdi/portolan-browser/blob/main/src/utils/portolanStyles.js));
a `line-color` gets no legend. Every style here therefore starts with an invisible `fill` layer (filtered to
polygons, of which the tiles have none, with opacity 0) that holds the same colour expression as the line layers,
so the legend appears while only the lines are drawn.
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: OurAirports runways

One row per OurAirports runway, helipad or water lane ({f['n']:,} rows, snapshot {oa.snapshot_date()}).
GeoParquet 1.1, WKB LineString geometry in OGC:CRS84 (longitude, latitude) for the {f['geom']:,} rows with both
end coordinates and **NULL geometry for the other {f['geom_null']:,}**, a `bbox` covering column, Hilbert-sorted, zstd.
Public domain.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `id` | Key of the runway. |
| `airport_ref` | Join to airports on `airport_ref = airports.id` (stable; 0 orphans). |
| `airport_ident` | Join to airports `ident`; can change when codes change. |

## Quirks a query will hit

- **Geometry is NULL for {pct(f['geom_null'], f['n'])} of rows.** A row without a line is still a runway; count and filter
  on attributes, and use `geometry IS NOT NULL` only when you need a line. {f['one_end']:,} rows have one end and no line.
- `lighted` and `closed` are boolean here; the CSV has 1/0. `lighting` and `status` repeat them as text for map legends.
- Lengths are feet in `length_ft` and derived metres in `length_m`. `length_ft` includes displaced thresholds and overruns, so
  `length_from_ends_m` (between the end centres) is usually a little shorter.
- `length_mismatch` is true on {f['mismatch']:,} rows; those lines have a wrong length or wrong end coordinates. Exclude them
  before measuring or routing.
- {f['degenerate']:,} lines have identical ends (zero length) and are in the file but never visible.
- `surface` is free text with {f['surface_distinct']:,} distinct strings. `surface_class` is derived and partly inferred:
  {pct(f['paved_inferred'], f['paved_all'])} of `paved` rests on ASP and CON, which OurAirports does not define; check `surface_class_basis`.
- Helipads (`le_ident` like `H1`) and water lanes are in this table; filter on `surface_class <> 'water'` or `airport_type` as needed.
- `le_heading_degt` is the source `le_heading_degT`, lower-cased; degrees **true**.
- Runway end coordinates exist for {pct(f['geom'], f['n'])} of rows, and {f['share_us']}% of the lines are in the United States.

## Recipes (all tested against this release)

Rows, lines and missing geometry:

```sql
SELECT count(*) AS rows, count(geometry) AS lines, count(*) - count(geometry) AS no_line
FROM read_parquet('{url}');
```

Longest open paved runways in a country:

```sql
SELECT airport_ident, airport_name, le_ident || '/' || he_ident AS runway, length_ft, length_m
FROM read_parquet('{url}')
WHERE iso_country = 'BR' AND surface_class = 'paved' AND NOT closed
ORDER BY length_ft DESC NULLS LAST
LIMIT 10;
```

High-confidence paved runways at least 3,000 m long (spelled-out surface words only):

```sql
SELECT airport_ident, airport_name, length_m, surface
FROM read_parquet('{url}')
WHERE surface_class = 'paved' AND surface_class_basis = 'spelled-out word' AND length_m >= 3000 AND NOT closed
ORDER BY length_m DESC;
```

Lines near a point (bbox first, so only nearby row groups are read; the haversine is spelled out because
DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT airport_ident, le_ident || '/' || he_ident AS runway, length_m,
       round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(le_latitude_deg - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(le_latitude_deg)) * pow(sin(radians(le_longitude_deg - 4.76) / 2), 2))), 1) AS km_from_point
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 4.0 AND 5.5 AND bbox.ymin BETWEEN 51.8 AND 52.8
ORDER BY km_from_point
LIMIT 10;
```

Runway counts by orientation sector (true heading):

```sql
SELECT orientation_sector, count(*) AS n
FROM read_parquet('{url}')
WHERE orientation_sector IS NOT NULL
GROUP BY 1 ORDER BY n DESC;
```

Find suspect lines to review:

```sql
SELECT airport_ident, le_ident || '/' || he_ident AS runway, length_ft, length_from_ends_m
FROM read_parquet('{url}')
WHERE length_mismatch
ORDER BY length_from_ends_m DESC
LIMIT 10;
```

Join to the airport (points):

```sql
SELECT a.ident, a.name, a.type, count(*) AS runways, max(r.length_ft) AS longest_ft
FROM read_parquet('{ap}') a
JOIN read_parquet('{url}') r ON r.airport_ref = a.id
WHERE a.ident = 'EHAM'
GROUP BY ALL;
```

## How this file was built

`tools/collections/build_runways.py` reads the nightly CSVs with DuckDB (types forced as listed in
`tools/oacommon.py`), joins the airport name, type and country, classifies `surface`, builds a LineString with
`ST_MakeLine(ST_Point(le_longitude_deg, le_latitude_deg), ST_Point(he_longitude_deg, he_latitude_deg))` where all four
coordinates exist, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']} and hold only rows that have a line.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), f"--window={THUMB_WINDOW}", "--line-width", "1.0"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the CSVs")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    build_parquet()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 3, "zmax": 12}
    write_styles()
    f = facts(tiles)
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    snap = oa.snapshot_date()
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Runways (OurAirports)", description=description(f),
            keywords=["runways", "helipads", "airports", "airstrips", "aerodromes", "surface", "OurAirports",
                      "aviation", "public domain"],
            bbox=f["bbox"], temporal=(f"{snap}T00:00:00Z", f"{snap}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OurAirports runways, GeoParquet (lines; null geometry where an end has no coordinates)",
            pmtiles_path=PMTILES, pmtiles_title="OurAirports runways, PMTiles (layer: runways)",
            styles=STYLES,
            extra_fields={"airports:snapshot": snap},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
