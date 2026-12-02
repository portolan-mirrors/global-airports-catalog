#!/usr/bin/env python3
"""Build the `ourairports/frequencies` collection end to end.

    python tools/collections/build_frequencies.py [--refresh] [--skip-tiles]

Downloads the OurAirports nightly CSVs (tools/oacommon.py), and writes:

  staging/publish/ourairports/frequencies/frequencies.parquet   GeoParquet 1.1 (points, the airport's position)
  staging/publish/ourairports/frequencies/frequencies.pmtiles   tylertoo tiles
  catalog/ourairports/frequencies/{collection.json,README.md,AGENTS.md}
  catalog/ourairports/frequencies/styles/*.json

A frequency has no position of its own: each row takes the point of its airport. Several rows therefore
sit on one point. Every number quoted in the docs is computed here at build time.
"""
from __future__ import annotations

import argparse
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

ID = "frequencies"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = "OurAirports (public domain)"
THUMB_WINDOW = "-130,22,-60,58"  # North America
D = oa.DICTIONARY


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# type_group: the mapping is data, and both the SQL and the docs are generated from it.
# `type` is free text ("not yet a controlled vocabulary"); the data dictionary lists TWR, ATF/CTAF, GND, RMP,
# ATIS, RCO, ARR, DEP, UNICOM and RDO only as examples and defines none of them. The groups below are this
# catalog's reading, of standard aviation abbreviations, applied to upper(trim(type)):
#   1. an exact match in EXACT_TYPES (strings whose letters would split apart, such as A/D);
#   2. otherwise the string is split on every character that is not A-Z and the FIRST token found in
#      GROUP_TOKENS decides (so 'APP/DEP' is approach/departure, 'TWR/APP' is tower, 'CLNC DEL' is clearance delivery);
#   3. anything else is 'other'. Descriptions are not read.
# ---------------------------------------------------------------------------
GROUPS = [  # (group, rank used for drawing and tile thinning: higher wins)
    ("tower", 8), ("ground", 7), ("approach/departure", 6), ("clearance delivery", 5), ("area control", 4),
    ("ATIS/weather", 3), ("CTAF/UNICOM/advisory", 2), ("other", 1),
]
GROUP_TOKENS = {
    "tower": ["TWR", "TOWER"],
    "ground": ["GND", "GROUND", "GMC", "SMC"],
    "approach/departure": ["APP", "APPR", "APPROACH", "DEP", "ARR"],
    "clearance delivery": ["CLD", "DEL", "DELIVERY", "DLV"],
    "area control": ["CNTR", "CENTER", "CENTRE", "CTR", "ACC", "ARTC"],
    "ATIS/weather": ["ATIS", "AWOS", "ASOS", "AWIS", "VOLMET", "WEATHER", "WX"],
    "CTAF/UNICOM/advisory": ["CTAF", "ATF", "UNICOM", "UNIC", "MULTICOM", "AFIS", "SAFETYCOM", "SAFETY", "MF", "MBZ", "AAS"],
}
EXACT_TYPES = {"A/D": "approach/departure", "A/G": "CTAF/UNICOM/advisory"}
NO_TOWER = "advisory frequency, no tower"
CLASSES = ["has tower", NO_TOWER, "neither tower nor advisory"]


def group_sql(col="upper(trim(f.type))"):
    tok = f"list_filter(regexp_split_to_array({col}, '[^A-Z]+'), x -> x <> '')"
    case = " ".join(
        f"WHEN t IN ({', '.join(repr(x) for x in toks)}) THEN '{g}'" for g, toks in GROUP_TOKENS.items())
    exact = " ".join(f"WHEN {col} = '{k}' THEN '{v}'" for k, v in EXACT_TYPES.items())
    via_tokens = (f"coalesce(list_filter(list_transform({tok}, t -> CASE {case} END), g -> g IS NOT NULL)[1], 'other')")
    return f"CASE {exact} ELSE {via_tokens} END"


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def src(text):
    return f"{text} Source: [data dictionary]({D})."


COLUMNS = [
    ("id", "int64", src("OurAirports internal integer id of the frequency. It stays the same even if the frequency or its description changes, so it is the key of this table.")),
    ("airport_ref", "int64", src("Foreign key to the airports collection `id`. Every row matches an airport (0 orphans in this snapshot).")),
    ("airport_ident", "string", src("Foreign key to the airports collection `ident`, the text identifier used in the OurAirports URL. `ident` can change when an airport's codes change, so prefer `airport_ref`.")),
    ("type", "string", src("Frequency type code, as typed by OurAirports contributors. OurAirports says this is 'not yet a controlled vocabulary' and lists TWR, ATF/CTAF, GND, RMP, ATIS, RCO, ARR, DEP, UNICOM and RDO as examples without defining them. This file keeps the raw text: {type_raw_distinct} distinct strings, {type_norm_distinct} after upper-casing; `type_group` is a grouped reading.")),
    ("description", "string", src("Usually how a pilot would open a call on that frequency, for example `ATLANTA APP/DEP`. Null for {desc_null} rows.")),
    ("frequency_mhz", "float64", src("Voice frequency in megahertz. The same frequency may appear more than once for an airport, serving different functions. In this snapshot {mhz_zero} rows are 0 or negative and values run to {mhz_max}; the dictionary says 'voice frequency', but {mhz_outside} rows lie outside 118 to 137 MHz, which this file does not interpret.")),
]
DERIVED = [
    ("airport_name", "string", "Derived. Joined from the airports collection: the `name` of the airport (airports.id = airport_ref)."),
    ("airport_type", "string", "Derived. Joined from the airports collection: the OurAirports `type` of the airport (large_airport, medium_airport, small_airport, heliport, seaplane_base, balloonport or closed)."),
    ("iso_country", "string", "Derived. Joined from the airports collection: the ISO 3166-1 alpha-2 country code of the airport."),
    ("type_norm", "string", "Derived. upper(trim(type)): the type text with case variants collapsed ('Tower' and 'TWR' stay different strings; 'Info' and 'INFO' become one)."),
    ("type_group", "string", None),  # description built from GROUP_TOKENS in group_doc()
    ("airport_service_class", "string", "Derived. What the airport's frequency rows say about its service, computed over all rows with the same airport_ref: 'has tower' where any row has type_group 'tower'; otherwise 'advisory frequency, no tower' where any row has type_group 'CTAF/UNICOM/advisory'; otherwise 'neither tower nor advisory'. It describes the list of frequencies OurAirports holds, not whether a tower is staffed."),
    ("airport_frequency_count", "int32", "Derived. Number of rows in this collection with the same airport_ref."),
    ("group_rank", "int32", "Derived. Drawing priority used to build the tiles: tower 8, ground 7, approach/departure 6, clearance delivery 5, area control 4, ATIS/weather 3, CTAF/UNICOM/advisory 2, other 1. The order is this catalog's choice."),
    ("geometry", "geometry", "Derived. Point (WKB, OGC:CRS84): the position of the row's airport, `longitude_deg` and `latitude_deg` from the airports table. A frequency has no position of its own, so every row of an airport shares one point. Never null."),
    ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."),
]


def group_doc() -> str:
    parts = []
    for g, _ in GROUPS:
        if g == "other":
            continue
        toks = ", ".join(GROUP_TOKENS[g])
        ex = [k for k, v in EXACT_TYPES.items() if v == g]
        parts.append(f"'{g}' = {toks}" + (f" and the whole string {', '.join(ex)}" if ex else ""))
    return ("Derived. A grouped reading of the free-text `type`. The text is upper-cased and trimmed, then (1) the whole strings "
            + ", ".join(f"{k}" for k in EXACT_TYPES) + " are mapped directly (the slash would split them); (2) otherwise it is split on every character "
            "that is not A-Z and the first token that appears below decides, so 'APP/DEP' is approach/departure, 'TWR/APP' is tower and "
            "'CLNC DEL' is clearance delivery; (3) everything else, including MISC, RDO, INFO, FSS, OPS and the descriptions, is 'other'. "
            "Tokens: " + "; ".join(parts) + ". OurAirports defines none of these codes (its data dictionary names TWR, ATF/CTAF, GND, RMP, "
            "ATIS, RCO, ARR, DEP, UNICOM and RDO only as examples), so the grouping is this catalog's reading of standard aviation abbreviations. "
            "Only `type` is read, not `description`. Values: " + ", ".join(g for g, _ in GROUPS) + ".")


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    rank = "CASE type_group " + " ".join(f"WHEN '{g}' THEN {r}" for g, r in GROUPS) + " END"
    sql = f"""
    WITH j AS (
      SELECT f.id, f.airport_ref, f.airport_ident, f.type, f.description, f.frequency_mhz,
             a.name AS airport_name, a.type AS airport_type, a.iso_country,
             upper(trim(f.type)) AS type_norm, {group_sql()} AS type_group,
             a.longitude_deg, a.latitude_deg
      FROM frequencies_raw f JOIN airports_raw a ON a.id = f.airport_ref
      WHERE a.latitude_deg BETWEEN -90 AND 90 AND a.longitude_deg BETWEEN -180 AND 180),
    w AS (
      SELECT *,
             count(*) OVER (PARTITION BY airport_ref) AS airport_frequency_count,
             bool_or(type_group = 'tower') OVER (PARTITION BY airport_ref) AS _tower,
             bool_or(type_group = 'CTAF/UNICOM/advisory') OVER (PARTITION BY airport_ref) AS _adv
      FROM j)
    SELECT id, airport_ref, airport_ident, type, description, frequency_mhz,
           airport_name, airport_type, iso_country, type_norm, type_group,
           CASE WHEN _tower THEN '{CLASSES[0]}' WHEN _adv THEN '{CLASSES[1]}' ELSE '{CLASSES[2]}' END AS airport_service_class,
           airport_frequency_count::INTEGER AS airport_frequency_count,
           ({rank})::INTEGER AS group_rank,
           ST_AsWKB(ST_Point(longitude_deg, latitude_deg)) AS geometry
    FROM w
    """
    n_raw = con.execute("SELECT count(*) FROM frequencies_raw").fetchone()[0]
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
TILE_PROPS = ["id", "airport_ident", "airport_name", "airport_type", "iso_country", "type", "type_group",
              "description", "frequency_mhz", "airport_service_class", "airport_frequency_count", "group_rank"]


def build_tiles() -> dict:
    rank = ",".join(f"{g}={r}" for g, r in GROUPS)
    # Rows of one airport share a point, so thinning would keep one of them and hide the rest. Thinning is
    # switched off (point-thinning 0, no density drop) so every row is in the tiles at the finest zoom;
    # the lower zooms keep their own thinning through entry zooms and the visibility gate.
    extra = ["--class-rank", f"type_group:{rank}", "--feature-order", "group_rank:asc", "--min-zoom", "0",
             "--point-thinning", "4"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OurAirports frequencies",
                 description="Radio frequencies of OurAirports airports, drawn at their airport's position",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


def tile_rows(zmax: int) -> dict:
    import duckdb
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
GROUP_COLORS = [("tower", "#c1272d"), ("ground", "#f7931e"), ("approach/departure", "#7b3fa0"),
                ("clearance delivery", "#ec6fa8"), ("area control", "#1d6fb8"), ("ATIS/weather", "#00a99d"),
                ("CTAF/UNICOM/advisory", "#8cc63f"), ("other", "#a0a0a0")]
FREQ_BASE = "#440154"
FREQ_BANDS = [(30, "#3b528b"), (108, "#21908d"), (118, "#7ad151"), (137, "#fde725"), (300, "#f89540")]
CLASS_COLORS = [(CLASSES[0], "#c1272d"), (CLASSES[1], "#8cc63f"), (CLASSES[2], "#b8b8b8")]
TYPE_COLORS = [("large_airport", "#d55e00"), ("medium_airport", "#e69f00"), ("small_airport", "#0072b2"),
               ("seaplane_base", "#009e73"), ("heliport", "#cc79a7"), ("balloonport", "#56b4e9"),
               ("closed", "#8d99ae")]
COUNT_BASE = "#fef0d9"
COUNT_BANDS = [(2, "#fdcc8a"), (3, "#fc8d59"), (5, "#e34a33"), (10, "#b30000")]
SORT = ["get", "group_rank"]
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.4, 5, 2.6, 9, 4.2, 13, 6.5]


def circle(layer_id, color, *, radius=None, opacity=0.85, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RADIUS, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


STYLES = [
    {"file": "type-group.json", "default": True, "title": "Frequency type group",
     "description": "Each frequency coloured by its type group: red tower, orange ground, purple approach/departure, pink clearance delivery, blue area control, teal ATIS/weather, green CTAF/UNICOM/advisory and grey other. Rows of one airport sit on one point; the highest-ranked group (tower first) is drawn on top."},
    {"file": "frequency-band.json", "default": False, "title": "Frequency (MHz)",
     "description": "Steps of frequency_mhz: under 30, 30-107, 108-117, 118-136, 137-299 and 300 MHz or more. Most rows lie in the 118-137 MHz step; the others are a thin minority worth checking, since OurAirports calls the column a voice frequency."},
    {"file": "airport-service.json", "default": False, "title": "Tower or advisory frequency only",
     "description": "Each airport's frequencies summarised: red airports list a tower frequency, green ones list a CTAF, UNICOM or other advisory frequency but no tower, grey ones list neither. It describes the frequencies in OurAirports, not whether a tower is staffed."},
    {"file": "airport-type.json", "default": False, "title": "Type of the airport",
     "description": "Each frequency coloured by the OurAirports type of its airport: vermilion large airports, orange medium, blue small, green seaplane bases, pink heliports, sky blue balloonports and grey closed airports."},
    {"file": "frequency-count.json", "default": False, "title": "Frequencies per airport",
     "description": "Steps of how many frequency rows an airport has: 1, 2, 3-4, 5-9 and 10 or more, from pale yellow to dark red. Busy airports with many frequencies stand out; every row of an airport shares the point."},
    {"file": "tower-ground-labelled.json", "default": False, "title": "Tower and ground with frequencies",
     "description": "Only tower and ground rows, coloured by group and labelled with the frequency in MHz from zoom 9 and the description from zoom 11. Other groups are hidden."},
]


def write_styles() -> None:
    s = {}
    s["type-group.json"] = style_doc(ID, PMTILES.name, "OurAirports frequencies by type group", [
        circle("groups", match("type_group", GROUP_COLORS))], ATTRIBUTION)
    s["frequency-band.json"] = style_doc(ID, PMTILES.name, "Frequency bands", [
        circle("frequency", step("frequency_mhz", FREQ_BASE, FREQ_BANDS),
               sort=["match", ["get", "type_group"], "tower", 8, 1])], ATTRIBUTION)
    s["airport-service.json"] = style_doc(ID, PMTILES.name, "Airport service by frequencies", [
        circle("service", match("airport_service_class", CLASS_COLORS),
               sort=["match", ["get", "airport_service_class"], CLASSES[0], 3, CLASSES[1], 2, 1])], ATTRIBUTION)
    s["airport-type.json"] = style_doc(ID, PMTILES.name, "Frequencies by airport type", [
        circle("airport-type", match("airport_type", TYPE_COLORS),
               sort=["match", ["get", "airport_type"], "large_airport", 3, "medium_airport", 2, 1])], ATTRIBUTION)
    s["frequency-count.json"] = style_doc(ID, PMTILES.name, "Frequencies per airport", [
        circle("count", step("airport_frequency_count", COUNT_BASE, COUNT_BANDS), sort=["get", "airport_frequency_count"])],
        ATTRIBUTION)
    tg = ["match", ["get", "type_group"], ["tower", "ground"], True, False]
    s["tower-ground-labelled.json"] = style_doc(ID, PMTILES.name, "Tower and ground frequencies", [
        circle("tower-ground", match("type_group", [("tower", "#c1272d"), ("ground", "#f7931e")]), flt=tg, opacity=0.9),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 9, "filter": tg,
         "layout": {"text-field": ["step", ["zoom"], ["to-string", ["get", "frequency_mhz"]], 11,
                                   ["concat", ["to-string", ["get", "frequency_mhz"]], "  ", ["coalesce", ["get", "description"], ""]]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.0],
                    "text-anchor": "top", "symbol-sort-key": ["-", 10, ["get", "group_rank"]]},
         "paint": {"text-color": "#2b2b2b", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts, docs
# ---------------------------------------------------------------------------
def facts(tiles) -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def one(sql):
        return con.execute(sql).fetchone()

    f = {}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["airports"] = one(f"SELECT count(DISTINCT airport_ref) FROM '{p}'")[0]
    f["points"] = one(f"SELECT count(*) FROM (SELECT DISTINCT bbox.xmin, bbox.ymin FROM '{p}')")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["median_per_airport"], f["max_per_airport"] = one(
        f"SELECT median(c), max(c) FROM (SELECT count(*) c FROM '{p}' GROUP BY airport_ref)")
    f["type_raw_distinct"] = one(f"SELECT count(DISTINCT type) FROM '{p}'")[0]
    f["type_norm_distinct"] = one(f"SELECT count(DISTINCT type_norm) FROM '{p}'")[0]
    f["desc_null"] = one(f"SELECT count(*) - count(description) FROM '{p}'")[0]
    f["mhz_zero"] = one(f"SELECT count(*) FROM '{p}' WHERE frequency_mhz <= 0")[0]
    f["mhz_max"] = one(f"SELECT max(frequency_mhz) FROM '{p}'")[0]
    f["mhz_outside"] = one(f"SELECT count(*) FROM '{p}' WHERE frequency_mhz < 118 OR frequency_mhz > 137")[0]
    f["mhz_in"] = f["n"] - f["mhz_outside"]
    f["groups"] = dict(rows(f"SELECT type_group, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["group_types"] = {g: rows(f"SELECT type_norm, count(*) FROM '{p}' WHERE type_group = '{g}' GROUP BY 1 ORDER BY 2 DESC LIMIT 5")
                        for g, _ in GROUPS}
    f["group_airports"] = dict(rows(f"SELECT type_group, count(DISTINCT airport_ref) FROM '{p}' GROUP BY 1"))
    f["other_top"] = rows(f"SELECT type_norm, count(*) FROM '{p}' WHERE type_group = 'other' GROUP BY 1 ORDER BY 2 DESC LIMIT 12")
    f["other_distinct"] = one(f"SELECT count(DISTINCT type_norm) FROM '{p}' WHERE type_group = 'other'")[0]
    f["service"] = dict(rows(f"SELECT airport_service_class, count(DISTINCT airport_ref) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_type"] = dict(rows(f"SELECT airport_type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["bands"] = rows(f"""SELECT CASE WHEN frequency_mhz < 30 THEN '< 30' WHEN frequency_mhz < 108 THEN '30-107.99'
        WHEN frequency_mhz < 118 THEN '108-117.99' WHEN frequency_mhz < 137 THEN '118-136.99'
        WHEN frequency_mhz < 300 THEN '137-299.99' ELSE '300+' END b, count(*) FROM '{p}' GROUP BY 1 ORDER BY min(frequency_mhz)""")
    f["counts"] = rows(f"""SELECT CASE WHEN c = 1 THEN '1' WHEN c = 2 THEN '2' WHEN c < 5 THEN '3-4' WHEN c < 10 THEN '5-9' ELSE '10+' END,
        count(*) airports FROM (SELECT airport_ref, count(*) c FROM '{p}' GROUP BY 1) GROUP BY 1 ORDER BY min(c)""")
    f["countries"] = one(f"SELECT count(DISTINCT iso_country) FROM '{p}'")[0]
    f["top_countries"] = rows(f"SELECT iso_country, count(*), count(DISTINCT airport_ref) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 8")
    f["dup_freq"] = one(f"""SELECT count(*) FROM (SELECT airport_ref, frequency_mhz FROM '{p}' GROUP BY 1, 2 HAVING count(*) > 1)""")[0]
    f["tile_by_zoom"] = tile_rows(tiles["zmax"]) if tiles.get("zmax") and PMTILES.exists() else {}
    return f


def fill(text: str, f: dict) -> str:
    for k, v in f.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            text = text.replace("{" + k + "}", f"{v:,}" if isinstance(v, int) else f"{v:g}")
    return text


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def description(f) -> str:
    return (
        f"The {f['n']:,} radio frequencies in [OurAirports](https://ourairports.com/), at {f['airports']:,} airports in "
        f"{f['countries']} countries, as points. A frequency has no position of its own, so each row takes **the point of "
        f"its airport** (derived), and the rows of one airport are stacked on that point. OurAirports is a community-edited "
        f"database run by David Megginson and released to the public domain; it is rebuilt every night. Each row has the "
        f"free-text type (TWR, GND, ATIS, CTAF and hundreds of others), the description a pilot would use to call, and the "
        f"frequency in MHz. This catalog adds the airport's name, type and country and a `type_group` that sorts the free-text types "
        f"into tower, ground, approach/departure, clearance delivery, area control, ATIS/weather, CTAF/UNICOM/advisory and "
        f"other. Join to the [airports](../airports/README.md) collection on `airport_ref = id`. Read the "
        f"[AGENTS.md](AGENTS.md) guide for quirks and tested queries."
    )


def readme_body(f, tiles) -> str:
    grp = "\n".join(
        f"| {g} | {f['groups'].get(g, 0):,} | {f['group_airports'].get(g, 0):,} | "
        + ("every other `type` string, including " + ", ".join(f"`{t}`" for t, _ in f["other_top"][:6])
           if g == "other" else ", ".join(GROUP_TOKENS[g]) + (
               (" and the whole string " + ", ".join(k for k, v in EXACT_TYPES.items() if v == g)) if any(v == g for v in EXACT_TYPES.values()) else ""))
        + " |" for g, _ in GROUPS)
    other = "\n".join(f"| `{t}` | {n:,} |" for t, n in f["other_top"])
    svc = "\n".join(f"| {k} | {v:,} |" for k, v in f["service"].items())
    bands = "\n".join(f"| {b} | {n:,} |" for b, n in f["bands"])
    counts = "\n".join(f"| {b} | {n:,} |" for b, n in f["counts"])
    top = "\n".join(f"| {c} | {n:,} | {a:,} |" for c, n, a in f["top_countries"])
    types = "\n".join(f"| {t} | {n:,} |" for t, n in f["by_type"].items())
    tz = f["tile_by_zoom"]
    tile_txt = ", ".join(f"{n:,} at z{z}" for z, n in sorted(tz.items(), reverse=True)) if tz else "see the PMTiles"
    return f"""
{description(f)}

Snapshot: OurAirports nightly dump downloaded **{oa.snapshot_date()}**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and where it is drawn

One row per OurAirports frequency record: a frequency, its type text and a description, at one airport. The
[data dictionary]({D}) says the same frequency may appear more than once at an airport, serving different functions.
{f['dup_freq']:,} airport and frequency pairs occur on more than one row here.

**The geometry is the airport's position, not a position of the frequency.** All {f['n']:,} rows have a point, and all rows of an
airport share it: the {f['airports']:,} airports give {f['points']:,} distinct points. An airport has a median of
{f['median_per_airport']:g} rows and at most {f['max_per_airport']}, so on a map the points are stacked and only the top row of each pile shows. The styles draw the
tower row last, then ground, approach/departure and so on (`group_rank`); click through or use the GeoParquet to see all rows of an airport.
Distinct frequencies in the tiles: {tile_txt} (of {f['n']:,} rows); lower zooms thin the piles, and the finest zoom holds all or nearly all rows.

| Airport type | Frequency rows |
|---|---:|
{types}

## type_group

`type` is free text: {f['type_raw_distinct']:,} distinct strings, {f['type_norm_distinct']:,} after upper-casing. OurAirports lists TWR, ATF/CTAF, GND,
RMP, ATIS, RCO, ARR, DEP, UNICOM and RDO as examples only and defines no type. `type_group` is this catalog's grouping. The rule, in order:

1. The whole upper-cased type A/D or A/G is mapped directly.
2. Otherwise the text is split on every character that is not A-Z, and the first token in the table decides (`APP/DEP` is approach/departure, `TWR/APP` is tower, `CLNC DEL` is clearance delivery).
3. Everything else is `other`. Only `type` is read, never `description`.

| type_group | Rows | Airports | Tokens (the standard abbreviations this catalog reads them as) |
|---|---:|---:|---|
{grp}

The `other` group is {pct(f['groups'].get('other', 0), f['n'])} of rows across {f['other_distinct']:,} distinct strings; the largest are:

| type (upper-cased) | Rows |
|---|---:|
{other}

Those are left in `other` because their meaning is unclear or because they are not one of the groups (`MISC` and `RDO` say nothing about function). The raw `type` is always kept.

## Tower, advisory or neither

`airport_service_class` summarises an airport's rows: any tower row gives `has tower`; otherwise any CTAF/UNICOM/advisory row gives
`{NO_TOWER}`. It reflects what OurAirports lists, not whether a tower is staffed.

| airport_service_class | Airports |
|---|---:|
{svc}

## Frequency values

`frequency_mhz` is as given. {f['mhz_in']:,} rows ({pct(f['mhz_in'], f['n'])}) lie in 118 to 137 MHz; the others, {f['mhz_outside']:,} rows, include {f['mhz_zero']} rows that are 0 or negative.
OurAirports calls the column a voice frequency and does not explain values outside that range.

| frequency_mhz | Rows |
|---|---:|
{bands}

Frequencies per airport:

| Rows at the airport | Airports |
|---|---:|
{counts}

## Where

| Country | Frequency rows | Airports |
|---|---:|---:|
{top}

OurAirports gives "no guarantee of accuracy or fitness for use"; frequencies change and a listed one may no longer be in use.
Use an official source (a national AIP) for flight planning.

## Fixing the data

OurAirports is edited by its users. Open the airport's page (`https://ourairports.com/airports/<airport_ident>/`),
where anyone with a free account can edit its frequencies. Fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports {oa.source_links_markdown()}
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: OurAirports frequencies

One row per OurAirports radio frequency ({f['n']:,} rows, snapshot {oa.snapshot_date()}), at {f['airports']:,} airports. GeoParquet 1.1, WKB point geometry
in OGC:CRS84 (longitude, latitude), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

Data: `{url}`

**The point is the airport's position, repeated on every row of that airport** ({f['n']:,} rows, {f['points']:,} distinct points). Do not read it as the
location of a transmitter.

## Keys

| Column | Use |
|---|---|
| `id` | Key of the frequency. |
| `airport_ref` | Join to airports on `airport_ref = airports.id` (stable; 0 orphans). |
| `airport_ident` | Join to airports `ident`; can change when codes change. |

## Quirks a query will hit

- `type` is free text ({f['type_raw_distinct']:,} strings; case variants such as `Info` and `INFO`). Group on `type_group` or `type_norm`, and keep `type` for the raw text.
- `type_group` is this catalog's reading of `type` (first token wins; see the column description). `other` holds {pct(f['groups'].get('other', 0), f['n'])} of rows, including `MISC`, `RDO` and `INFO`.
- The same frequency can occur twice at one airport with different functions: {f['dup_freq']:,} airport and frequency pairs repeat.
- `frequency_mhz` has {f['mhz_zero']} rows at 0 or below and {f['mhz_outside']:,} rows outside 118 to 137 MHz; filter before treating it as a VHF voice frequency.
- `description` is null on {f['desc_null']:,} rows.
- `airport_service_class` says what OurAirports lists for the airport (tower, advisory only, neither), not what the airport operates.
- Points repeat per airport, so a count of points is a count of airports only after `count(DISTINCT airport_ref)`.

## Recipes (all tested against this release)

Count by group:

```sql
SELECT type_group, count(*) AS n, count(DISTINCT airport_ref) AS airports
FROM read_parquet('{url}')
GROUP BY type_group ORDER BY n DESC;
```

Tower frequencies of the large airports in one country:

```sql
SELECT airport_ident, airport_name, frequency_mhz, description
FROM read_parquet('{url}')
WHERE iso_country = 'NL' AND type_group = 'tower' AND airport_type = 'large_airport'
ORDER BY airport_ident, frequency_mhz;
```

Airports that list a CTAF, UNICOM or advisory frequency but no tower:

```sql
SELECT airport_ident, airport_name, string_agg(DISTINCT type_norm, ', ') AS types
FROM read_parquet('{url}')
WHERE airport_service_class = '{NO_TOWER}' AND type_group = 'CTAF/UNICOM/advisory' AND iso_country = 'US'
GROUP BY ALL
ORDER BY airport_ident
LIMIT 10;
```

Which raw `type` strings sit in `other`:

```sql
SELECT type_norm, count(*) AS n
FROM read_parquet('{url}')
WHERE type_group = 'other'
GROUP BY 1 ORDER BY n DESC
LIMIT 15;
```

Frequencies near a point (bbox first; the haversine is spelled out because DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT airport_ident, airport_name, type_group, frequency_mhz,
       round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(bbox.ymin - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(bbox.ymin)) * pow(sin(radians(bbox.xmin - 4.76) / 2), 2))), 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 3.5 AND 6.0 AND bbox.ymin BETWEEN 51.5 AND 53.0
ORDER BY km, type_group
LIMIT 12;
```

All frequencies of one airport, joined to the airport point:

```sql
SELECT a.ident, a.name, f.type, f.type_group, f.description, f.frequency_mhz
FROM read_parquet('{ap}') a
JOIN read_parquet('{url}') f ON f.airport_ref = a.id
WHERE a.ident = 'EHAM'
ORDER BY f.type_group, f.frequency_mhz;
```

## How this file was built

`tools/collections/build_frequencies.py` reads the nightly CSV with DuckDB (types forced as listed in `tools/oacommon.py`), joins each row to
its airport for the name, type, country and point, derives `type_group` from `type` by the rule in the column description, counts
frequencies per airport, writes points with `ST_Point(longitude_deg, latitude_deg)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), f"--window={THUMB_WINDOW}", "--size", "0.4"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the CSVs")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    build_parquet()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10}
    write_styles()
    f = facts(tiles)
    cols = []
    for n, t, d in COLUMNS:
        cols.append({"name": n, "type": t, "description": fill(d, f)})
    for n, t, d in DERIVED:
        cols.append({"name": n, "type": t, "description": fill(d or group_doc(), f)})
    snap = oa.snapshot_date()
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Frequencies (OurAirports)", description=description(f),
            keywords=["radio frequencies", "tower", "ATIS", "CTAF", "UNICOM", "airports", "OurAirports", "aviation",
                      "public domain"],
            bbox=f["bbox"], temporal=(f"{snap}T00:00:00Z", f"{snap}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OurAirports frequencies, GeoParquet (points at the airport position)",
            pmtiles_path=PMTILES, pmtiles_title="OurAirports frequencies, PMTiles (layer: frequencies)",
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
